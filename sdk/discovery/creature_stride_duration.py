"""Keep the stride and the early clocks fixed while observing two more seconds."""

import hashlib
import json
import math
import sys

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read
import creature_stride_breadth as prior
import creature_stride_repeat_action as action
import creature_stride_sweep as base

STUDY = "stride_duration_v1"
PLAN = "creature_stride_duration_design_v1.json"
PLAN_SHA = "710f819a5f8b270d717d64324e8e7c5dab4c31d98ff4da276df7eba4faeab397"
ROUTE = "creature_stride_duration_route_v1.json"
BODIES = (0, 1, 12, 23)
FILES = {f"creature_stride_duration_b{i}_v1.json": i for i in BODIES}
STEPS = 1680
PROBES = (*action.PROBES, 1440, 1500, 1560, 1620, 1679)
GATES = [*prior.GATES, ("stride-duration", "test_creature_stride_duration", 32)]
PILOT = ((0, None), (0, None), (0, 187), (1, 187))


def design():
    require(base.digest(HERE / PLAN) == PLAN_SHA, "Changed duration plan")
    return read(PLAN)


def layout(file):
    if file == ROUTE:
        for pair, (body, code) in enumerate(PILOT):
            for sign in (0, 1):
                yield body, sign, 3, 2*pair + sign, code
        return
    require(file in FILES, "Unassigned duration role")
    for pair, code in enumerate((None, 187, None)*3):
        for offset in (0, 1):
            yield FILES[file], (pair+offset) % 2, pair//3, 2*pair+offset, code


def identity(body, sign, group, slot, code):
    arm = "r7" if code is None else "v187"
    return f"duration_{body}_1_{sign}_{group}_{arm}_{slot:02d}"


ROSTER = {identity(*role): (7, role[-1]) for file in (ROUTE, *FILES) for role in layout(file)}


def parse(name):
    require(type(name) is str and name in ROSTER, "Unknown duration cell")
    return ROSTER[name]


def command(opening, index, tick):
    require(type(tick) is int and 0 <= tick < STEPS and type(opening) is int and opening == 7
            and (index is None or type(index) is int and index == 187), "Invalid extended command")
    if tick < 1440:
        return action.command(opening, index, tick)
    # The family and unit amplitude are constant after the opening.
    # The observation and the phase integrator keep the true, unwrapped clock.
    return ("lateral_wave" if index is None else "discovery_stride_260_420_9"), 1.


class Cell(action.Cell):
    parse_role = staticmethod(parse)
    select_command = staticmethod(command)
    probes = PROBES


class Batch(action.Batch):
    Controller = Cell


def panel(file):
    pool = read("creature_breadth_v1.json")["population_spec"]
    profile, = [p for p in pool["profiles"] if p["id"] == "joint_population_27"]
    cells, speeds, roles = [], [], []
    for role in layout(file):
        b, sign, g, pos, code = role
        name = identity(*role)
        cells.append(dict(cell_id=name, profile=profile, descriptor=pool["descriptors"][b],
                          motor_effectiveness=pool["conditions"][1]["motor_effectiveness"]))
        speeds.append((-.0045, .0045)[sign])
        roles.append(dict(cell_id=name, body=b, condition=1, start=sign, group=g, slot=pos,
                          arm="rise_mid" if code is None else "candidate", opening=7, index=code,
                          profile_id=profile["id"], seed=base.SEED))
    return cells, speeds, roles


def dependencies():
    names = [PLAN, ROUTE, *FILES, "creature_stride_duration.py", "creature_duration_score.py",
             "check_creature_stride_duration.py", "test_creature_stride_duration.py"]
    inputs = [HERE.parent.parent / p["path"] for p in design()["sources"]]
    return list(dict.fromkeys([*prior.dependencies(), *inputs, *(HERE / f for f in names)]))


def declaration(file):
    from creature_native import gates
    plan = design()
    pilot = file == ROUTE
    blob = json.dumps(panel(file), sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    c = prior.declaration(prior.ROUTE)
    del c["stride_breadth"]
    if not pilot:
        c["ledger_scope"] = plan["ledger_scope"]
    c.update(study=STUDY, campaign_id=file[:-5], purpose=plan["question"], predecessor=plan["predecessor"],
             mode="route_ghost" if pilot else "development_discovery", outer_steps=STEPS,
             stride_inputs=dict(cells=8 if pilot else 18, sha256=hashlib.sha256(blob).hexdigest()),
             stride_duration=dict(plan=PLAN, sha256=PLAN_SHA),
             readback=dict(mode="shared_snapshot", reference_check=pilot),
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             coverage=plan["pilot" if pilot else "discovery"], covered_code_path_risks=plan["risks"],
             not_covered=plan["excluded"])
    c["production_entrypoints"] += ["sdk/discovery/creature_stride_duration.py",
                                    "sdk/discovery/creature_duration_score.py"]
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    c["gate_images"] = base.gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    spec = design()
    require(same_bits(c, declaration(file)) and c["capture_mode"] == "full"
            and spec["files"] == [ROUTE, *FILES] and spec["bodies"] == list(BODIES)
            and spec["worlds"] == [8, 72] and spec["steps"] == STEPS and spec["seed"] == base.SEED
            and spec["probes"] == list(PROBES) and spec["factors"] == list(base.policy.FACTORS[187])
            and spec["windows"] == [1200, 2600, 7200, 8400] and spec["budget"]["worlds"] == len(ROSTER) == 80
            and spec["core_sha256"] == c["core_sha256"] and spec["rounds"] == 3
            and spec["repeat_controls"] == 6, "Duration protocol drift")
    for item in spec["sources"]:
        path = HERE.parent.parent / item["path"]
        require(path.stat().st_size == item["byte_length"] and base.digest(path) == item["sha256"],
                "Duration predecessor drift")
    earlier = read("creature_stride_breadth_result_v1.json")
    require(earlier["protected"] == [0, 12, 23] and earlier["verified_decisions"] == 394560
            and sorted(r["warning"] for r in earlier["warning_diagnosis"]["signal_or_loss"]
                       if r["outcome"] == "extra") == [1410, 1421], "Unverified prior alerts")


def expand(c):
    validate(c)
    cells, speeds, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=speeds)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"])*c["naconmax_per_world"]
    return c


def validate_bindings(bindings, roles):
    require(len(bindings) == len(roles), "Duration binding count")
    ids = design()["body_identity"]
    for b, r in zip(bindings, roles, strict=True):
        require(b["cell_id"] == r["cell_id"] and b["candidate_id"] == r["profile_id"]
                and all(b[k] == v for k, v in ids[str(r["body"])].items()), "Duration binding drift")


def coverage(folder, c, audit):
    out = base.verify_full(folder, c, audit, panel(ROUTE), sys.modules[__name__], STEPS, [(0, 2), (1, 3)], 4)
    for i in range(4, 8):
        ticks = out["stride_delivery"][str(i)]
        require(all(any(lo <= t < hi for t in ticks) for lo, hi in ((181,520), (520,1440), (1440,1680))),
                "Pilot missed a delivery interval")
    return out


class Monitor:
    """This observer runs during replay only. It cannot change a live command."""

    def __init__(self):
        self.tick = self.run = 0
        self.warning = None
        self.events = {}
        self.reference = None

    def observe(self, row):
        t = row["outer_step"]
        require(type(t) is int and t == self.tick < STEPS and len(row["samples"]) == 5, "Duration chronology")
        self.tick += 1
        q = row["prepared_qpos"][3:7]
        require(len(q) == 4 and all(type(x) in (float, int) and math.isfinite(x) for x in q)
                and abs(sum(x*x for x in q)-1) < .0001, "Duration rotation")
        lean = math.acos(max(-1., min(1., 1.-2.*(q[1]*q[1]+q[2]*q[2]))))
        self.run = self.run+1 if t >= 182 and lean > .2 else 0
        if self.warning is None and self.run == 3:
            self.warning = t
        if row["safe_no_actuation"]:
            self.events.setdefault("safe_no_actuation", 5*t+1)
        for j, sample in enumerate(row["samples"], 1):
            p = sample["qpos"]
            tilt = math.acos(max(-1., min(1., 1.-2.*(p[4]**2+p[5]**2))))
            for code, hit in (("height",p[2]<.25), ("tilt",tilt>.6),
                              ("torso_contact",any(1 in contact["geom"] for contact in sample["contacts"]))):
                if hit:
                    self.events.setdefault(code, 5*t+j)
        if t == 1439:
            self.reference = row["samples"][-1]["qpos"][:2]

    def finish(self):
        require(self.tick == STEPS and self.reference is not None, "Truncated duration probe")
        return dict(reference_end=self.reference, warning=self.warning, events=self.events)
