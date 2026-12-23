"""Fresh full-stream confirmation of the frozen stride shortlist."""

import hashlib
import json

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read
import creature_stride_segments as previous
import creature_stride_sweep as base
import creature_stride_repeat_action as policy
from creature_stride_repeat_action import Batch, Cell, SELECTED, STEPS

STUDY = "stride_repeat_v1"
PLAN = "creature_stride_repeat_design_v1.json"
PLAN_SHA = "cacc68b9212e5c524ac76daa29a7a380b11a596a847fd77ed1c4c4e663a7684f"
ROUTE = "creature_stride_repeat_route_v1.json"
ORDER = ((2, 0), (4, 0), (4, 1), (2, 1), (2, 2), (4, 2))
FILES = {f"creature_stride_repeat_b{b}_r{r}_s{k}_v1.json": (b, r, k) for b, r in ORDER for k in range(2)}
TESTS = [("stride-repeat", "test_creature_stride_repeat", 17),
         ("stride-retention", "test_creature_stride_retention", 24)]
GATES = [*previous.GATES, *TESTS]
# The same local slots see identical signed starts for the fixed and repeated controls.
PILOT = ((2, 0, "r0"), (2, 1, "r0"), (2, 0, "r1"), (2, 1, "r1"), (2, 1, "r7"), (2, 1, "v187"),
         (4, 0, "r2"), (4, 1, "r3"), (4, 0, "r5"), (4, 0, "v002"), (4, 1, "r7"), (4, 1, "v109"))


def design():
    require(base.digest(HERE / PLAN) == PLAN_SHA, "Changed full repeat design")
    return read(PLAN)


def layout(file):
    if file == ROUTE:
        for i, (body, sign, code) in enumerate(PILOT):
            yield body, sign, 3, i, code
        return
    require(file in FILES, "Unknown full repeat owner")
    body, cycle, part = FILES[file]
    # Rotate seven programs around two pairs of fresh return controls.
    programs = ("r0", "v187", "r2", "v109", "r3", "v002", "r1")
    offset = (2*cycle + (body == 4)) % 7
    rotated = programs[offset:] + programs[:offset]
    block = ("r5", *rotated[:2], "r7", *rotated[2:4], "r7", *rotated[4:6], "r5", rotated[6])
    for pos in (range(6) if part == 0 else range(6, 11)):
        first = (pos+cycle+(body == 4)) % 2
        for slot in range(2):
            yield body, first ^ slot, cycle, 2*pos+slot, block[pos]


def panel(file):
    spec = read(base.source.source.SOURCE)["population_spec"]
    choices = base.source.proposals(spec, base.source.donors(read(base.source.PREVIOUS)))
    cells, speeds, roles = [], [], []
    for body, side, cycle, pos, tag in layout(file):
        index = int(tag[1:]) if tag.startswith("v") else None
        start = base.policy.FACTORS[index][0] if index is not None else int(tag[1:])
        name = f"repeat_{body}_{side}_{cycle}_{tag}_{pos:02d}"
        require(policy.parse(name) == (start, index), "Crossed confirmation role")
        profile = choices[{0: 0, 1: 1, 2: 2, 3: 4, 5: 0, 7: 0}[start]][1]
        require(profile["id"] == base.amplitude.PROFILES[start], "Changed provider")
        cells.append(dict(cell_id=name, profile=profile, descriptor=spec["descriptors"][body],
                          motor_effectiveness=spec["conditions"][1]["motor_effectiveness"]))
        speeds.append((-.0045, .0045)[side])
        roles.append(dict(cell_id=name, body=body, condition=1, start=side, group=cycle, slot=pos,
                          arm=base.amplitude.ARMS[start] if index is None else "candidate",
                          opening=start, index=index, profile_id=profile["id"], seed=base.SEED))
    require(len(cells) == len({r["cell_id"] for r in roles}) == (12 if file == ROUTE or FILES[file][2] == 0 else 10),
            "Missing full repeat cell")
    return cells, speeds, roles


def population_pin(file):
    data = panel(file)
    blob = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    return dict(cells=len(data[0]), sha256=hashlib.sha256(blob).hexdigest())


def dependencies():
    names = [PLAN, ROUTE, *FILES, "creature_stride_repeat.py", "creature_stride_repeat_action.py",
             "creature_stride_retention.py", "check_creature_stride_repeat.py", *(m + ".py" for _, m, _ in TESTS)]
    inputs = [HERE.parent.parent / x["path"] for x in design()["sources"]]
    return list(dict.fromkeys([*previous.dependencies(), *inputs, *(HERE / f for f in names)]))


def declaration(file):
    from creature_native import gates
    plan = design()
    pilot = file == ROUTE
    c = base.declaration(base.ROUTE)
    if not pilot:
        c["ledger_scope"].update(authority_mode="development_discovery", question_class="finite decision")
    c.update(study=STUDY, campaign_id=file[:-5], purpose=plan["question"], predecessor=plan["predecessor"],
             mode="route_ghost" if pilot else "development_discovery", outer_steps=STEPS,
             stride_inputs=population_pin(file), stride_repeat=dict(plan=PLAN, sha256=PLAN_SHA),
             readback=dict(mode="shared_snapshot", reference_check=pilot),
             minimum_free_storage_bytes=384 * 2**30,
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             coverage=plan["pilot" if pilot else "discovery"], covered_code_path_risks=plan["risks"],
             not_covered=plan["excluded"])
    c["production_entrypoints"].extend("sdk/discovery/" + name + ".py" for name in
                                       ("creature_stride_repeat_action", "creature_stride_repeat", "creature_stride_retention"))
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    c["gate_images"] = base.gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    plan = design()
    previous.validate(previous.declaration(previous.ROUTE))
    require(same_bits(c, declaration(file)) and c["capture_mode"] == "full" and "capture_reference" not in c
            and plan["files"] == [ROUTE, *FILES] and plan["selected"] == list(SELECTED)
            and plan["body_order"] == [b for b, _ in ORDER] and plan["steps"] == STEPS
            and plan["factors"] == [list(base.policy.FACTORS[i]) for i in SELECTED]
            and plan["probes"] == list(policy.PROBES) and plan["worlds"] == [12, 132]
            and plan["seed"] == base.SEED and plan["window_bounds"] == [1200, 2600, 7200]
            and plan["batch_counts"] == [6, 5] and plan["rounds"] == 3 and plan["repeat_controls"] == 6,
            "Full repeat population, budget or rules changed")
    original = base.design()
    require(all(same_bits(original[k], plan[k]) for k in ("body_identity", "controls", "joint_rule",
                "core_sha256", "prior_core_sha256", "ordinary_core_sha256")), "Changed control, body or image")
    for item in plan["sources"]:
        path = HERE.parent.parent / item["path"]
        require(path.stat().st_size == item["byte_length"] and base.digest(path) == item["sha256"],
                "Changed confirmation source")
    result = read(plan["predecessor"]["path"].split("/")[-1])
    require(result["ranking"][:3] == result["prioritized"] == list(SELECTED)
            and same_bits(result["selection"], plan["selection"]) and result["verified_main_worlds"] == 1008
            and not result["confirmed_gain"], "Changed selection")


def expand(c):
    validate(c)
    cells, speeds, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=speeds)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"]) * c["naconmax_per_world"]
    return c


def coverage(folder, c, audit):
    require(same_bits(c, expanded(ROUTE)), "Full repeat pilot contract")
    return base.verify_full(folder, c, audit, panel(ROUTE), policy, STEPS, [(0, 2), (1, 3)], 3)
