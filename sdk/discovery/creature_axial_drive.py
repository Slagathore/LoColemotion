"""Follow a shared counterstroke with either endward stroke and two knee timings."""

import collections
import copy
import hashlib
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_rocking_drive as prior
import creature_axial_evidence as evidence

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_axial_drive_design_v1.json"
DESIGN_SHA = "a02d635c44bd9fd10e5360a89f02fdb8cb76459a2f9059137810dc1e6a76af38"
PLAN = HERE / "creature_axial_drive_v1.json"
FRACTION = .825
ARMS = ("front", "front_lag", "rear", "rear_lag")
validate_report = prior.validate_report


def design():
    require(hashlib.sha256(DESIGN.read_bytes()).hexdigest() == DESIGN_SHA, "Axial drive design changed")
    spec = json.loads(DESIGN.read_bytes())
    for entry in spec["antecedents"]:
        path = HERE.parent.parent / entry["path"]
        require(path.stat().st_size == entry["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], "Axial drive basis")
    require(spec["programs"] == prior.design()["programs"] and spec["fraction"] == FRACTION
            and spec["arms"] == list(ARMS) and spec["bodies"] == list(BODIES) and spec["seed"] == SEED
            and spec["signs"] == list(SIGNS) and spec["anchors"] == list(ANCHORS) and spec["pilot_body"] == 2
            and spec["route_worlds"] == 59 and spec["main_worlds"] == 160
            and spec["clock"] == [120, 144, 168, 276, 336, 360, 480], "Axial drive roles")
    return spec


def phases(sign, arm):
    require(type(sign) is int and sign in SIGNS and arm in ARMS, "Axial direction or delay")
    steps = prior.phases(sign, "counter")
    target = [.9 if arm.startswith("front") else -.9] * 8
    lead = target[:]
    if arm.endswith("_lag"):
        lead[1::2] = steps[1]["pose"][1::2]
    else:
        lead = dict(steps[2], id="lead", pose=target, minimum_hold_steps=131, maximum_hold_steps=132)
        return [*steps[:2], lead, steps[-1]]
    steps[2] = dict(steps[2], id="lead", pose=lead, minimum_hold_steps=23, maximum_hold_steps=24)
    steps[3] = dict(steps[3], id="drive", pose=target, minimum_hold_steps=107, maximum_hold_steps=108)
    return steps


def labels(route):
    require(type(route) is bool, "Unregistered axial role")
    controls = prior.schedule(route)
    # Keep all original assignments in their original order under the new owner.
    yield from controls
    for i, body in enumerate((2,) if route else BODIES):
        seeds = {q["sign"]: q for q in controls if q["body"] == body and q["timing"] == "counter"
                 and q["start"] == "inverted" and not q["repeat"]}
        require(set(seeds) == set(SIGNS), "Missing matched base")

        def fresh(name, side, start="inverted", repeat=False):
            row = copy.deepcopy(seeds[side])
            d = row["declaration"]
            suffix = "_again" if repeat else ""
            tag = "p" if side == 1 else "n"
            d["cell_id"] = f"axial_{body}_{name}{suffix}_{tag}_{start}"
            d["profile"]["phases"] = phases(side, name)
            require(original.righting.profile(d["profile"]) == d["profile"], "Illegal endward profile")
            return dict(row, timing=name, start=start, decisions=STEPS if start == "inverted" else 18,
                        repeat=repeat, program=content_digest(phases(1, name)))

        if route:
            yield fresh("front_lag", 1, "upright")
            yield fresh("front_lag", -1, "upper")
        cut = i % len(ARMS)
        for arm in ARMS[cut:] + ARMS[:cut]:
            for s in SIGNS:
                yield fresh(arm, s)
        if route:
            for a in ARMS:
                for s in SIGNS:
                    yield fresh(a, s, repeat=True)


def schedule(route):
    rows = list(labels(route))
    size, commands = (59, 22314) if route else (160, 76800)
    require(len(rows) == len({v["declaration"]["cell_id"] for v in rows}) == size
            and sum(v["decisions"] for v in rows) == commands
            and content_digest(rows) == design()["input_digests"]["route" if route else "main"],
            "Axial drive assignment drift")
    return rows


def execute(route, run):
    specs = schedule(route)
    rows = [run(spec) for spec in specs]
    validate_report(specs, rows)
    return dict(reports=rows, route=route, design_sha256=DESIGN_SHA)


def contrasts(specs, root):
    bank = collections.defaultdict(dict)
    for spec in specs:
        arm = spec["timing"]
        if arm in evidence.ORDER and not spec["repeat"] and spec["start"] == "inverted":
            block = bank[spec["body"], spec["sign"]]
            require(arm not in block, "Duplicate signed arm")
            block[arm] = root / spec["declaration"]["cell_id"]
    expected = design()["command_effects"]
    return [evidence.observe(b, s, locations, expected) for (b, s), locations in sorted(bank.items())]


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True), design()["command_effects"])


def outcome(worker, clocks):
    return evidence.reduce(worker, clocks, schedule(False), DESIGN_SHA, design()["command_effects"])
