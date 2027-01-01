"""Respond once to rising torso tilt without changing the controller clock."""

import math
from copy import deepcopy

from creature_batch import require, PROVIDER_VERSION
from creature_command_packet import encode
from creature_feedback_session import Session as Original
from creature_gait_action import MOTORS
import creature_stride_transfer_inputs as base
from creature_stride_repeat_action import Cell
from run_creature_host_caps import load, D

SCHEMA = "locolemotion_jolt_lean_input_v1"
PROJECTS = ("godot_jolt", "godot_jolt_metered")
EARLY_END = 300
ACTIONS = ("keep", "plant", "brace")
FAMILY = {"r7": "lateral_wave", "v187": "discovery_stride_260_420_9"}
VERSION = "untrained_knee_brace_v1"
MODEL = "support_brace_27"
KNEES = {"front_left_knee_motor": .25, "front_right_knee_motor": -.25,
         "rear_left_knee_motor": .25, "rear_right_knee_motor": -.25}


def schedule(route):
    require(type(route) is bool, "Jolt response role")
    for entry in base.schedule(route):
        if entry[0] in PROJECTS:
            for action in ACTIONS if entry[4] == 0 else ACTIONS[::-1]:
                yield (*entry, action)


def label(image, body, side, program, repeat, action):
    return base.label(image, body, side, program, repeat) + "_" + action


def response(action, cue, tick):
    """A 48-command neutral interval and a smooth 64-command return."""
    require(action in ACTIONS and type(tick) is int and 0 <= tick < 1440
            and (cue is None or type(cue) is int and 184 <= cue <= min(299, tick)),
            "Invalid support response or clock")
    if cue is None or action == "keep" or tick >= cue + 112:
        return None, False
    elapsed = tick - cue
    fraction = max(0, elapsed - 47) / 64
    # The discovery stride permits full amplitude only. Use the standard
    # lateral wave while settling and rising, then resume the original clock.
    return fraction * fraction * (3. - 2. * fraction), action == "brace" and elapsed < 48


def previous(p):
    spec = p["continuation"]
    name = p["cell_id"]
    suffix = "_" + spec["action"]
    require(p["schema_version"] == SCHEMA and p["host"] == PROJECTS[0] and name.endswith(suffix)
            and spec["action"] in ACTIONS and type(p["decisions"]) is int
            and p["decisions"] in (EARLY_END, 1440)
            and encode(spec) == encode(dict(base.continuation(spec["program"], spec["repetition"]),
                                            action=spec["action"])), "Crossed Jolt response")
    # This projection checks the signed preparation only. Run the new packet with
    # its declared duration, ID and action throughout the actual session.
    return dict(p, cell_id=name[:-len(suffix)], schema_version=base.SCHEMA,
                decisions=209 if p["decisions"] == EARLY_END else 1440,
                continuation=base.continuation(spec["program"], spec["repetition"]))


def build_packets(plan, rev, route, attempt, core):
    frozen = load(D / "creature_stride_transfer_v1.json")
    require(plan["hosts"] == list(PROJECTS) and plan["controller_sha256"] == base.IMAGE
            and (plan["route_steps"], plan["steps"], plan["seed"]) == (300, 1440, 1062259),
            "Unregistered Jolt horizon")
    source = base.build_packets(frozen, rev, route, attempt, core)
    old = {p["cell_id"]: p for p in source}
    packets = []
    for case in schedule(route):
        prior = old[base.label(*case[:-1])]
        p = dict(deepcopy(prior), schema_version=SCHEMA, cell_id=label(*case),
                 decisions=EARLY_END if route else 1440,
                 continuation=dict(prior["continuation"], action=case[-1]))
        require(encode(previous(p)) == encode(prior), "Changed Jolt preparation")
        packets.append(p)
    require(len(packets) == len({p["cell_id"] for p in packets}) == (24 if route else 96),
            "Missing or duplicate Jolt response")
    return packets


def angle(snapshot):
    torso, = [r for r in snapshot["segments"] if r["id"] == "torso"]
    q = torso["q"]
    x, y, z, w = [q[k] for k in "xyzw"] if type(q) is dict else q
    require(all(type(u) in (int, float) and math.isfinite(u) for u in (x,y,z,w))
            and abs(x*x + y*y + z*z + w*w - 1.) < .0001, "Invalid Jolt orientation")
    return math.acos(min(1., max(-1., 1. - 2. * (x*x + z*z))))


class Watch:
    def __init__(self):
        self.tick = 0
        self.run = 0
        self.history = []
        self.cue = None

    def accept(self, tick, tilt):
        require(type(tick) is int and tick == self.tick and 0 <= tick < 1440
                and type(tilt) in (int, float) and 0 <= tilt <= math.pi, "Invalid Jolt command boundary")
        self.tick += 1
        if tick < EARLY_END:
            self.history.append(tilt)
        if 182 <= tick < EARLY_END and self.cue is None:
            forecast = tilt + 2. * (tilt - self.history[tick - 12])
            self.run = self.run + 1 if tilt > .05 and forecast > .20 else 0
            if self.run == 3:
                self.cue = tick
        return self.cue


def model_hash(core, sha):
    return core.canonicalize_json(dict(kind="bounded_knee_brace_v1", base_sha256=sha,
                                       knee_rad_s=KNEES, trained=False))["sha256"]


def brace_packet(core, packet):
    # Keep ownership and previous corrections. Bind a distinct, untrained
    # model before asking the standard resolver to apply the usual limits.
    rows = packet["safety_envelope"]["ordered_actuator_limits"]
    require(packet["expected_model_id"] == "joint_population_27"
            and packet["expected_provider_version"] == PROVIDER_VERSION
            and [row["actuator_id"] for row in rows] == MOTORS
            and all(row["maximum_absolute_correction_rad_s"] == .25
                    and row["maximum_slew_per_step_rad_s"] == .02 for row in rows),
            "Unexpected base model or correction limits")
    return dict(packet, expected_provider_version=VERSION, expected_model_id=MODEL,
                expected_model_sha256=model_hash(core, packet["expected_model_sha256"]))


class Support(Cell):
    def check_observation(self, observation):
        request = super().check_observation(observation)
        tick = request["state"]["semantic_step"]
        amplitude, self.brace = response(self.action, self.cue, tick)
        if amplitude is not None:
            request["command"].update(gait_family_id="lateral_wave", gait_amplitude=amplitude)
        return request

    def proposal_input(self, core, request, baseline):
        packet = super().proposal_input(core, request, baseline)
        if self.brace:
            self.base_packet = packet
            return brace_packet(core, packet)
        return packet

    def proposal_output(self, core, packet):
        if not self.brace:
            return super().proposal_output(core, packet)
        require(encode(packet) == encode(brace_packet(core, self.base_packet)), "Unbound knee rule")
        proposal = super().proposal_output(core, self.base_packet)
        corrections = proposal["ordered_corrections"]
        require([row["actuator_id"] for row in corrections] == MOTORS, "Unexpected correction order")
        for row in corrections:
            if row["actuator_id"] in KNEES:
                row["canonical_velocity_delta_rad_s"] = KNEES[row["actuator_id"]]
        proposal["request_sha256"] = core.canonicalize_json(packet)["sha256"]
        proposal["provenance"].update(provider_version=VERSION, model_id=MODEL,
                                      model_sha256=packet["expected_model_sha256"])
        proposal["diagnostics"] = ["untrained signed knee brace on the neutral wave"]
        return proposal


class LeanSession(Original):
    def __init__(self, core, packet):
        p = previous(packet)
        self.core, self.packet, self.index = core, packet, 0
        self.watch = Watch()
        self.controller = Support(core, base.policy(p), seed=packet["seed"])
        try:
            base.check_packet(p, self.controller.creature)
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        cue = self.watch.accept(s["tick"], angle(s))
        spec = self.packet["continuation"]
        self.controller.cue = cue
        self.controller.action = spec["action"]
        return super().respond(s, ticket)


def support_window(samples, cue):
    if cue is None:
        return None
    # Command t uses boundary t. Count the next 60 boundaries, including
    # the terminal one if this is a truncated pilot response.
    section = samples[cue+1:cue+61]
    masks = []
    for row in section:
        flags = [foot["controller"]["bears_support"] for foot in row["feedback"]]
        require(len(flags) == 4 and all(type(b) is bool for b in flags), "Expected four support flags")
        masks.append(sum(1 << i for i, b in enumerate(flags) if b))
    return dict(count=len(section), masks=masks, feet=[sum(bool(v & (1<<j)) for v in masks) for j in range(4)],
                cue_tilt=angle(samples[cue]), end_tilt=angle(section[-1]), peak_tilt=max(map(angle, section)))


def activation(p, samples, controls):
    n = p["decisions"]
    spec = p["continuation"]
    old, action = spec["program"], spec["action"]
    watch = Watch()
    require(len(samples) == n + 1 and len(controls) == n and n in (300, 1440),
            "Incomplete early Jolt stream")
    first = None
    neutral = rise = braced = 0
    for k, c in enumerate(controls):
        cue = watch.accept(samples[k]["tick"], angle(samples[k]))
        amplitude, pulse = response(action, cue, k)
        expected, level = Cell.select_command(7, 187 if old == "v187" else None, k)
        if amplitude is not None:
            expected, level = "lateral_wave", amplitude
            if first is None:
                first = k
            neutral += int(amplitude == 0.)
            rise += int(amplitude > 0.)
        cmd = c["command"]
        command = cmd["request"]
        motion = command["command"]
        packet = cmd["resolution_request"]["provider_request"]
        require(command["state"]["semantic_step"] == k and c["reply"]["tick"] == k
                and motion["gait_family_id"] == expected and motion["gait_amplitude"] == level
                and packet["expected_provider_version"] == (VERSION if pulse else PROVIDER_VERSION)
                and packet["expected_model_id"] == (MODEL if pulse else "joint_population_27"),
                "Wrong Jolt action, model or clock")
        if pulse:
            braced += 1
            values = cmd["resolution_request"]["provider_response"]["ordered_corrections"]
            require([r["actuator_id"] for r in values] == MOTORS
                    and {r["actuator_id"]:r["canonical_velocity_delta_rad_s"] for r in values[1::2]} == KNEES,
                    "Wrong knee direction")
    require(old in FAMILY and samples[-1]["tick"] == n and first == (None if action == "keep" else watch.cue),
            "Missing final Jolt step or wrong response")
    return dict(cue=watch.cue, first=first, initial=old, action=action, terminal=expected,
                neutral=neutral, rise=rise, braced=braced, support=support_window(samples, watch.cue))
