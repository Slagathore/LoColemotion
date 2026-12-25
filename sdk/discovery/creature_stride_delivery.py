"""Verify command delivery against the same saved controller inputs, with zero new worlds."""
import copy

from audit_gpu_batch_execution import same_bits
from audit_gpu_portable_search import validate_observation
from creature_batch import bridge, require
import creature_stride_action as action
import creature_support_delivery as delivery
from gpu_quadruped_model import f32

INPUTS = ("request", "native_observation", "stability", "kinematics", "stride_prior")


def schedule(name):
    if isinstance(name, str) and name.startswith("duration_"):
        import creature_stride_duration
        return creature_stride_duration
    if isinstance(name, str) and name.startswith("breadth_"):
        import creature_stride_breadth
        return creature_stride_breadth
    if isinstance(name, str) and name.startswith("repeat_"):
        import creature_stride_repeat_action
        return creature_stride_repeat_action
    return action


def project(control):
    program = schedule(control["binding"]["cell_id"])
    tick = control["outer_step"]
    request = control["request"]
    cmd = request["command"]
    require(request["state"]["semantic_step"] == tick and ("stride_prior" in control) == (tick in program.PROBES),
            "Missing or extra stride check")
    expected = bridge._motion_command(tick, "clocked")
    expected["gait_family_id"], expected["gait_amplitude"] = program.command(
        *program.parse(control["binding"]["cell_id"]), tick)
    require(same_bits(cmd, expected), "Stride command changed")
    return dict(family=cmd["gait_family_id"], amplitude=cmd["gait_amplitude"],
                inputs={k: control[k] for k in INPUTS} if tick in program.PROBES else None)


def verify(row, previous):
    program = schedule(row["binding"]["cell_id"])
    value, tick = row["stride"], row["outer_step"]
    opening, index = program.parse(row["binding"]["cell_id"])
    family, level = program.command(opening, index, tick)
    require(type(value) is dict and set(value) == {"family", "amplitude", "inputs"}
            and value["family"] == family and same_bits(value["amplitude"], level), "Wrong stride program")
    inputs = value["inputs"]
    if tick not in program.PROBES:
        require(inputs is None, "Unexpected stride snapshot")
        return
    require(type(inputs) is dict and set(inputs) == set(INPUTS), "Missing stride input")
    n, prior = inputs["native_observation"], inputs["stride_prior"]
    command = bridge._motion_command(tick, "clocked")
    command.update(gait_family_id=family, gait_amplitude=level)
    require(inputs["request"]["state"]["semantic_step"] == tick and same_bits(inputs["request"]["command"], command)
            and same_bits(n["qpos"], row["prepared_qpos"]) and same_bits(n["qvel"], row["prepared_qvel"])
            and same_bits(n["time_s"], row["prepared_time_s"]) and set(prior) == {"provider", "composition", "previous"}
            and same_bits(prior["previous"], previous), "Stride snapshot disagrees with trace")


class Delivery:
    """Restore the same prior memory before each question. Never advance the live controller."""

    program = action

    def __init__(self, core, cell, seed, metadata, stack):
        self.program = schedule(cell["cell_id"])
        self.controller = self.program.Cell(core, cell, seed=seed)
        self.steps = self.program.STEPS if self.program is not action else 520
        stack.callback(self.controller.close)
        self.metadata = metadata
        self.candidate = self.controller.variant
        self.read = []
        self.changed = []
        joints = self.controller.creature["compiled"]["morphology"]["morphology_spec"]["joints"]
        self.bounds = [(j["lower_limit_rad"], j["upper_limit_rad"]) for j in joints]
        require(len(self.bounds) == 8 and all(lo < hi for lo, hi in self.bounds), "Stride joint bounds")
        self.n = 0
        self.crossed = 0
        self.peak_excess = 0.
        self.first_crossing = None
        self.monitor = self.program.Monitor() if self.steps == 1680 else None
        self.post_start = self.post_end = None

    def _apply(self, row, variant):
        c = self.controller
        c.variant = variant
        values = row["stride"]["inputs"]
        prior, request = values["stride_prior"], values["request"]
        c.memory = copy.deepcopy(request["memory"])
        c.previous = prior["previous"].copy()
        c.composition_memory = bridge.CompositionMemory(**copy.deepcopy(prior["composition"]))
        c.provider_memory = copy.deepcopy(prior["provider"])
        observation = dict(cell_id=c.cell_id, descriptor_sha256=c.binding["descriptor_sha256"],
                           model_xml_sha256=c.binding["model_xml_sha256"], state=request["state"],
                           stability=values["stability"], kinematics=values["kinematics"])
        return c.step(observation)

    def check(self, row):
        tick = row["outer_step"]
        require(self.n == 5*tick, "Stride input chronology")
        if self.monitor is not None:
            self.monitor.observe(row)
        for sample in row["samples"]:
            self.n += 1
            q = sample["qpos"]
            excess = max(max(lo-value, value-hi) for value, (lo, hi) in zip(q[7:], self.bounds, strict=True))
            if excess > 0.:
                self.crossed += 1
                self.peak_excess = max(self.peak_excess, excess)
                if self.first_crossing is None:
                    self.first_crossing = self.n
            if self.n == 1200:
                self.post_start = q[:2]
            if self.n == 2600 and self.steps in (1440, 1680):
                self.screen_end = q[:2]
            if self.n == 5*self.steps:
                self.post_end = q[:2]
        if tick not in self.program.PROBES:
            return
        require(same_bits(row["binding"], self.controller.binding), "Wrong stride episode")
        inputs = row["stride"]["inputs"]
        validate_observation(dict(inputs, outer_step=tick), self.metadata, self.controller.creature["compiled"])
        replay = self._apply(row, self.candidate)
        replay.update(outer_step=tick, native_observation=inputs["native_observation"])
        words = [f32(v) for v in replay["native_targets"]]
        require(same_bits(words, row["native_targets"]) and same_bits(replay["request"], inputs["request"])
                and same_bits(project(replay), row["stride"]) and same_bits(delivery.project(replay), row["delivery"])
                and replay["resolution"]["safe_no_actuation"] is row["safe_no_actuation"], "Stride replay failed")
        comparison = self._apply(row, None) if self.candidate is not None else replay
        stock = [f32(v) for v in comparison["native_targets"]]
        if words != stock:
            require(tick > 180 and self.candidate is not None, "Pre-switch movement")
            self.changed.append(tick)
        self.read.append(tick)

    def finish(self):
        require(tuple(self.read) == self.program.PROBES, "Incomplete stride delivery checks")
        require(self.n == 5*self.steps and self.post_start and self.post_end, "Stride checkpoint count")
        extra = dict(screen_end=self.screen_end) if self.steps in (1440, 1680) else {}
        if self.monitor is not None:
            extra.update(self.monitor.finish())
        return dict(**extra, cell_id=self.controller.cell_id, checked=self.read, changed=self.changed,
                    start=self.post_start, end=self.post_end, first_crossing=self.first_crossing,
                    crossed_samples=self.crossed, peak_excess=self.peak_excess)
