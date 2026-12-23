"""Inverted placement comparison with an unchanged counterstroke and fresh starts."""

import copy
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_rocking_drive as rocking
import creature_braced_evidence as evidence
from run_creature_host_caps import ROOT, sha

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_leverage_pitch_design_v1.json"
DESIGN_SHA = "95aa9f8f714d7988e0bbd392144a075ef827166d43b63a7042ec67a8c4d51c8f"
PLAN = HERE / "creature_leverage_pitch_v1.json"
ANCHORS = evidence.NAMES
PLACEMENTS = ANCHORS + evidence.COUPLED
validate_report = rocking.validate_report


def design():
    require(sha(DESIGN) == DESIGN_SHA, "Inverted placement design")
    spec = json.loads(DESIGN.read_bytes())
    for ref in spec["antecedents"]:
        path = ROOT / ref["path"]
        require(path.is_file() and path.stat().st_size == ref["byte_length"] and sha(path) == ref["sha256"],
                "Changed basis for inverted placement")
    require(spec["bodies"] == list(BODIES) and spec["signs"] == list(SIGNS)
            and spec["arms"] == list(PLACEMENTS) and spec["anchors"] == list(ANCHORS)
            and spec["seed"] == SEED and spec["angles"] == [1.44, .9] and spec["clearance_m"] == .005
            and spec["horizon"] == STEPS and spec["windows"] == [120, 600] and spec["pilot_body"] == 2
            and spec["route_worlds"] == 26 and spec["main_worlds"] == 48
            and spec["coupled_mrad"] == [1540, 720, -1200, 0]
            and spec["score_floor_deg"] == 5 and spec["boundary_deg"] == 1e-8 and spec["boundary_share"] == 1e-9,
            "Changed placement population or evaluator")
    return spec


def labels(route):
    require(type(route) is bool, "Unregistered placement role")
    # Reuse the prospectively recorded counterstroke, never the observed motion.
    seeds = {(r["body"], r["sign"]): r for r in rocking.schedule(route)
             if r["timing"] == "counter" and not r["repeat"] and r["start"] == "inverted"}
    cases = (2,) if route else BODIES
    require(set(seeds) == {(b, s) for b in cases for s in SIGNS}, "Missing start program")
    for i, body in enumerate(cases):
        def make(mode, sign, *, repeat=False, guard=None):
            role = copy.deepcopy(seeds[body, sign])
            d = role["declaration"]
            place = guard or "leverage_" + mode
            code = "p" if sign > 0 else "n"
            again = "_again" if repeat else ""
            d["cell_id"] = f"lever_{body}_{mode}{again}_{code}_{place}"
            require(d["profile"]["phases"] == rocking.phases(sign, "counter"), "Changed counterstroke")
            return dict(role, timing=mode, start=place, repeat=repeat, decisions=18 if guard else STEPS)

        if route:
            yield make("neutral", 1, guard="upright")
            yield make("neutral", -1, guard="upper")
        for repeat in ([False, True] if route else [False]):
            for mode in PLACEMENTS[i:] + PLACEMENTS[:i]:
                for sign in SIGNS:
                    yield make(mode, sign, repeat=repeat)


def schedule(route):
    trials = list(labels(route))
    n, steps = (26, 11556) if route else (48, 23040)
    require(len(trials) == len({x["declaration"]["cell_id"] for x in trials}) == n
            and sum(x["decisions"] for x in trials) == steps
            and content_digest(trials) == design()["input_digests"]["route" if route else "main"],
            "Placement manifest changed")
    return trials


def execute(route, run):
    specs = schedule(route)
    rows = [run(v) for v in specs]
    validate_report(specs, rows)
    return dict(reports=rows, route=route, design_sha256=DESIGN_SHA)


def contrasts(specs, root):
    readings = []
    for spec in specs:
        if spec["start"] in ("upper", "upright"):
            require(spec["decisions"] == 18, "Leverage guard")
            continue
        path = root / spec["declaration"]["cell_id"]
        require(path.name.startswith("lever_") and path.parent == root and spec["timing"] in PLACEMENTS
                and spec["start"] == "leverage_" + spec["timing"] and spec["decisions"] == STEPS,
                "Incorrect leverage placement")
        readings.append(evidence.measure_signals(path))
    return readings


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True), leverage=True)


def outcome(worker, clocks):
    require(worker["route"] is False and worker["design_sha256"] == DESIGN_SHA, "Changed placement worker")
    records = schedule(False)
    validate_report(records, worker["reports"])
    return evidence.decide(worker["reports"], clocks, records, leverage=True)
