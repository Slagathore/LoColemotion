"""Frozen out-of-selection stride panel on six already exposed development bodies."""

import hashlib
import json
import sys

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read
import creature_stride_repeat as prior
import creature_stride_sweep as base
import creature_stride_repeat_action as action

STUDY = "stride_breadth_v1"
PLAN = "creature_stride_breadth_design_v1.json"
PLAN_SHA = "640af54e00fc69e78c3dae54993a7f75cd79547cafeee0e15506cdf9f0a9a7e8"
ROUTE = "creature_stride_breadth_route_v1.json"
BODIES = (0, 1, 12, 19, 21, 23)
FILES = {f"creature_stride_breadth_b{b}_c{c}_v1.json": (b, c)
         for c, order in ((1, BODIES), (0, BODIES[::-1])) for b in order}
GATES = [*prior.GATES, ("stride-breadth", "test_creature_stride_breadth", 24)]
STEPS, PROBES = action.STEPS, action.PROBES
command = action.command
PILOT = ((0, 1, "r7"), (0, 1, "r7"), (0, 1, "v187"), (1, 0, "r0"), (1, 0, "v187"))


def design():
    require(base.digest(HERE / PLAN) == PLAN_SHA, "Changed breadth design")
    return read(PLAN)


def layout(file):
    if file == ROUTE:
        for pos, (body, condition, tag) in enumerate(PILOT):
            for sign in (0, 1):
                yield body, condition, sign, 3, pos*2 + sign, tag
        return
    require(file in FILES, "Unknown breadth role")
    body, condition = FILES[file]
    # The two fixed controls bracket three triplets. Both returns in a
    # triplet count towards the six fresh controls for each signed start.
    sequence = ["r0"] + ["r7", "v187", "r7"]*3 + ["r0"]
    for pos, tag in enumerate(sequence):
        group = (pos-1)//3 if 0 < pos < 10 else pos//10
        for offset in (0, 1):
            yield body, condition, (pos+offset) % 2, group, 2*pos+offset, tag


def identity(b, c, side, group, slot, tag):
    return f"breadth_{b}_{c}_{side}_{group}_{tag}_{slot:02d}"


def roster():
    entries = {}
    for file in (ROUTE, *FILES):
        for role in layout(file):
            tag = role[-1]
            name = identity(*role)
            require(name not in entries, "Overlapping breadth slots")
            entries[name] = (7, 187) if tag == "v187" else (int(tag[1:]), None)
    return entries


ROSTER = roster()


def parse(name):
    require(type(name) is str and name in ROSTER, "Unassigned breadth cell")
    return ROSTER[name]


class Cell(action.Cell):
    parse_role = staticmethod(parse)


class Batch(action.Batch):
    Controller = Cell


def panel(file):
    pool = read("creature_breadth_v1.json")["population_spec"]
    profile, = [p for p in pool["profiles"] if p["id"] == "joint_population_27"]
    cells, speeds, roles = [], [], []
    for role in layout(file):
        body, condition, side, group, pos, _ = role
        name = identity(*role)
        start, index = parse(name)
        cells.append(dict(cell_id=name, profile=profile, descriptor=pool["descriptors"][body],
                          motor_effectiveness=pool["conditions"][condition]["motor_effectiveness"]))
        speeds.append((-.0045, .0045)[side])
        roles.append(dict(cell_id=name, body=body, condition=condition, start=side, group=group, slot=pos,
                          arm=base.amplitude.ARMS[start] if index is None else "candidate",
                          opening=start, index=index, profile_id=profile["id"], seed=base.SEED))
    return cells, speeds, roles


def dependencies():
    names = [PLAN, ROUTE, *FILES, "creature_stride_breadth.py", "check_creature_stride_breadth.py",
             "test_creature_stride_breadth.py"]
    inputs = [HERE.parent.parent / p["path"] for p in design()["sources"]]
    return list(dict.fromkeys([*prior.dependencies(), *inputs, *(HERE / f for f in names)]))


def declaration(file):
    from creature_native import gates
    plan = design()
    pilot = file == ROUTE
    blob = json.dumps(panel(file), sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    c = prior.declaration(prior.ROUTE)
    del c["stride_repeat"]
    if not pilot:
        c["ledger_scope"].update(authority_mode="development_discovery", question_class="finite decision")
    c.update(study=STUDY, campaign_id=file[:-5], purpose=plan["question"], predecessor=plan["predecessor"],
             mode="route_ghost" if pilot else "development_discovery",
             stride_inputs=dict(cells=10 if pilot else 22, sha256=hashlib.sha256(blob).hexdigest()),
             stride_breadth=dict(plan=PLAN, sha256=PLAN_SHA),
             readback=dict(mode="shared_snapshot", reference_check=pilot),
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             coverage=plan["pilot" if pilot else "discovery"], covered_code_path_risks=plan["risks"],
             not_covered=plan["excluded"])
    c["production_entrypoints"].append("sdk/discovery/creature_stride_breadth.py")
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    c["gate_images"] = base.gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    spec = design()
    require(same_bits(c, declaration(file)) and c["capture_mode"] == "full"
            and spec["files"] == [ROUTE, *FILES] and spec["bodies"] == list(BODIES)
            and spec["worlds"] == [10, 264] and spec["steps"] == STEPS and spec["seed"] == base.SEED
            and spec["probes"] == list(PROBES) and spec["factors"] == list(base.policy.FACTORS[187])
            and spec["core_sha256"] == c["core_sha256"] and spec["rounds"] == 3
            and spec["repeat_controls"] == 6 and len(ROSTER) == 274, "Breadth protocol drift")
    for item in spec["sources"]:
        path = HERE.parent.parent / item["path"]
        require(path.stat().st_size == item["byte_length"] and base.digest(path) == item["sha256"],
                "Breadth predecessor drift")
    result = read("creature_stride_repeat_result_v1.json")
    require(result["survivors"] == [187] and result["verified_main_worlds"] == 132,
            "No unique full-length predecessor")


def expand(c):
    validate(c)
    cells, speeds, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=speeds)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"]) * c["naconmax_per_world"]
    return c


def validate_bindings(bindings, roles):
    ids = design()["body_identity"]
    require(len(bindings) == len(roles), "Breadth binding count")
    for value, role in zip(bindings, roles, strict=True):
        require(value["cell_id"] == role["cell_id"] and value["candidate_id"] == role["profile_id"]
                and all(value[k] == v for k, v in ids[str(role["body"])].items()), "Breadth binding mismatch")


def coverage(folder, c, audit):
    return base.verify_full(folder, c, audit, panel(ROUTE), sys.modules[__name__], STEPS,
                            [(0, 2), (1, 3)], 4)


def assess(rows):
    """Score a complete body/condition owner. No other role supplies a control."""
    from creature_stride_retention import compare
    require(len(rows) == 22, "Incomplete breadth owner")
    body, condition = rows[0]["body"], rows[0]["condition"]
    file = f"creature_stride_breadth_b{body}_c{condition}_v1.json"
    for r, role in zip(rows, panel(file)[2], strict=True):
        require(same_bits({k: r[k] for k in role}, role), "Crossed breadth owner")
    cases = []
    for sign in (0, 1):
        group = [r for r in rows if r["start"] == sign]
        candidates = [r for r in group if r["arm"] == "candidate"]
        controls = [r for r in group if r["arm"] == "rise_mid"]
        decisions = [compare(r, controls) for r in candidates]
        counts = {}
        for arm in ("rise_mid", "fixed27", "candidate"):
            def walks(r):
                for w in (r["screen"]["window"], r["window"]):
                    if not (w["safe"] and w["moving"] and (arm != "candidate" or w["delivered"])):
                        return False
                return True
            counts[arm] = sum(walks(r) for r in group if r["arm"] == arm)
        walking = counts["candidate"] == 3
        cases.append(dict(sign=sign, counts=counts, comparisons=decisions,
                          gain=all(d["passed"] for d in decisions), walking=walking,
                          loss=not walking and bool(counts["rise_mid"] or counts["fixed27"]),
                          added=walking and not (counts["rise_mid"] or counts["fixed27"])))
    return dict(body=body, condition=condition, cases=cases,
                gain=all(x["gain"] for x in cases), walking=all(x["walking"] for x in cases))


def summarize(groups):
    from creature_stride_retention import measure
    require(list(groups) == list(FILES), "Missing or reordered breadth panel")
    decisions = []
    for file, rows in groups.items():
        bindings = [dict(cell_id=r["cell_id"], candidate_id=r["profile_id"],
                         descriptor_sha256=r["descriptor_sha256"], body_shape_sha256=r["body_shape_sha256"])
                    for r in rows]
        replayed = measure(file, [r["metrics"] for r in rows], [r["screen"]["metrics"] for r in rows],
                           bindings, [r["proof"] for r in rows])
        require(same_bits(replayed, rows), "Changed breadth scores")
        decisions.append(assess(rows))
    return dict(decisions=decisions, protected=[b for b in BODIES if all(
        d["gain"] if d["condition"] else d["walking"] for d in decisions if d["body"] == b)])
