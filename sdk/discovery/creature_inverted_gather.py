"""Gather from neutral before returning either one bank or both toward neutral."""

import collections
import copy
import hashlib
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_drive_delay as timing
import creature_drive_easing as previous
import creature_gather_evidence as evidence

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_inverted_gather_design_v1.json"
DESIGN_SHA = "d0fc9dc655dfc19b24a5dcd9a0cf6a0192af7e645a19273e7708415ccd46a1bd"
PLAN = HERE / "creature_inverted_gather_v1.json"
ARMS = ("direct", "together", "transfer")
validate_report = timing.validate_report


def design():
    require(hashlib.sha256(DESIGN.read_bytes()).hexdigest() == DESIGN_SHA, "Gather design drift")
    doc = json.loads(DESIGN.read_bytes())
    for item in doc["antecedents"]:
        path = HERE.parent.parent / item["path"]
        require(path.stat().st_size == item["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"], "Gather basis")
    require(doc["programs"] == previous.design()["programs"] and list(ARMS) == doc["arms"]
            and doc["anchors"] == list(ANCHORS) and doc["bodies"] == list(BODIES)
            and doc["seed"] == SEED and doc["signs"] == list(SIGNS)
            and doc["clock"] == [120, 216, 276, 336, 360, 480]
            and doc["route_worlds"] == 17 and doc["main_worlds"] == 80, "Gather panel")
    return doc


def pose(s, left, right):
    require(type(s) is int and s in SIGNS, "Gather direction")
    values = [left, left, right, right]
    if s == -1:
        values = values[2:] + values[:2]
    return values + [-v for v in values]


def phases(s, arm):
    require(arm in ARMS, "Unknown gather program")

    def phase(name, low, high, length):
        return dict(id=name, pose=pose(s, low, high), limb_delay_steps=[0]*4,
                    minimum_hold_steps=length-1, maximum_hold_steps=length,
                    advance_when="progress", threshold=170)

    # The original controller keeps responsibility for every command,
    # including slew, the response screen, pauses and early upright resets.
    if arm == "direct":
        stages = [phase("direct", .9, 0., 216)]
    else:
        stages = [phase("gather", .9, .9, 120),
                  phase("unload", .9 if arm == "transfer" else 0., 0., 96)]
    return stages + [phase("bend", .25, .25, 60), phase("neutral", 0., 0., 240)]


def labels(route):
    require(type(route) is bool, "Gather role")
    prior = previous.schedule(route)
    for offset, b in enumerate((2,) if route else BODIES):
        relevant = [v for v in prior if v["body"] == b and not v["repeat"]]
        sample = {}
        for v in relevant:
            d = v["declaration"]
            if v["timing"] in ("anchor", "immediate"):
                d["cell_id"] = d["cell_id"].replace("easing_", "gather_", 1)
                yield v
                if v["timing"] == "immediate":
                    sample.setdefault(v["sign"], v)
        require(set(sample) == set(SIGNS), "Missing signed precursor")

        def variant(arm, sign, start="inverted", again=False):
            out = copy.deepcopy(sample[sign])
            desc = out["declaration"]
            side = "p" if sign == 1 else "n"
            repeat = "_again" if again else ""
            desc["cell_id"] = f"gather_{b}_{arm}{repeat}_{side}_{start}"
            p = desc["profile"]
            p["phases"] = phases(sign, arm)
            require(original.righting.profile(p) == p, "Gather profile")
            return dict(out, start=start, timing=arm, index=None, points=None, precursor=None,
                        program=content_digest(phases(1, arm)), repeat=again,
                        decisions=STEPS if start == "inverted" else 18)

        if route:
            yield variant("transfer", 1, "upright")
            yield variant("transfer", -1, "upper")
        cut = offset % len(ARMS)
        for name in ARMS[cut:] + ARMS[:cut]:
            for side in SIGNS:
                yield variant(name, side)
        if route:
            for side in SIGNS:
                yield variant("transfer", side, again=True)


def schedule(route):
    rows = list(labels(route))
    n = 17 if route else 80
    require(len(rows) == len({v["declaration"]["cell_id"] for v in rows}) == n
            and sum(v["decisions"] for v in rows) == (4926 if route else 38400)
            and content_digest(rows) == design()["input_digests"]["route" if route else "main"],
            "Gather assignment drift")
    return rows


def execute(route, run):
    specs = schedule(route)
    rows = [run(s) for s in specs]
    validate_report(specs, rows)
    return dict(reports=rows, route=route, design_sha256=DESIGN_SHA)


def contrasts(specs, root):
    groups = collections.defaultdict(dict)
    for s in specs:
        if s["timing"] in ARMS and s["start"] == "inverted" and not s["repeat"]:
            by_arm = groups[s["body"], s["sign"]]
            require(s["timing"] not in by_arm, "Repeated gather arm")
            by_arm[s["timing"]] = root / s["declaration"]["cell_id"]
    return [evidence.observe(b, s, roles) for (b, s), roles in sorted(groups.items())]


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True))


def outcome(worker, clocks):
    return evidence.reduce(worker, clocks, schedule(False), DESIGN_SHA)
