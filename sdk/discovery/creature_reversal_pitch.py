"""Test a signed opening on the two coupled placements against six fresh references."""

import copy
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_leverage_pitch as prior
import creature_braced_evidence as evidence
from run_creature_host_caps import ROOT, sha

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_reversal_pitch_design_v2.json"
DESIGN_SHA = "96e8fe70d7ea70d36079cc169c03a13b655e365abdba2917adb4739697dd0d5e"
PLAN = HERE / "creature_reversal_pitch_v2.json"
ANCHORS = prior.PLACEMENTS
PLACEMENTS = ANCHORS + evidence.REVERSALS
validate_report = prior.validate_report


def design():
    require(sha(DESIGN) == DESIGN_SHA, "Opening reversal design")
    spec = json.loads(DESIGN.read_bytes())
    for ref in spec["antecedents"]:
        path = ROOT / ref["path"]
        require(path.is_file() and path.stat().st_size == ref["byte_length"] and sha(path) == ref["sha256"],
                "Changed basis for opening reversal")
    require(spec["bodies"] == list(BODIES) and spec["signs"] == list(SIGNS)
            and spec["arms"] == list(PLACEMENTS) and spec["anchors"] == list(ANCHORS)
            and spec["seed"] == SEED and spec["angles"] == [1.44, .9] and spec["clearance_m"] == .005
            and spec["horizon"] == STEPS and spec["windows"] == [120, 600] and spec["pilot_body"] == 2
            and spec["route_worlds"] == 34 and spec["main_worlds"] == 64
            and spec["coupled_mrad"] == [1540, 720, -1200, 0]
            and spec["gather_targets"] == {"reverse_front": [.9]*8, "reverse_rear": [-.9]*8}
            and spec["score_floor_deg"] == 5 and spec["boundary_deg"] == 1e-8 and spec["boundary_share"] == 1e-9,
            "Changed reversal population or evaluator")
    return spec


def labels(route):
    require(type(route) is bool, "Unregistered reversal role")
    # Reuse complete input programs. Every role still constructs a fresh body.
    seeds = {(r["body"], r["sign"], r["timing"]): r for r in prior.schedule(route)
             if not r["repeat"] and r["start"].startswith("leverage_")}
    bodies = (2,) if route else BODIES
    require(set(seeds) == {(b, s, a) for b in bodies for s in SIGNS for a in ANCHORS}, "Missing reference program")
    for i, body in enumerate(bodies):
        def make(mode, sign, *, repeat=False, guard=None):
            base = mode.replace("reverse_", "coupled_")
            role = copy.deepcopy(seeds[body, sign, base])
            d = role["declaration"]
            place = guard or "reversal_" + mode
            code = "p" if sign > 0 else "n"
            again = "_again" if repeat else ""
            d["cell_id"] = f"rev_{body}_{mode}{again}_{code}_{place}"
            if mode in evidence.REVERSALS:
                first = d["profile"]["phases"][0]
                require(first["id"] == "gather" and first["pose"] == [.825]*4 + [-.825]*4, "Changed gather")
                first["pose"] = ([.9] if mode == "reverse_front" else [-.9])*8
                require(original.righting.profile(d["profile"]) == d["profile"], "Rejected opening")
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
    n, steps = (34, 15396) if route else (64, 30720)
    require(len(trials) == len({x["declaration"]["cell_id"] for x in trials}) == n
            and sum(x["decisions"] for x in trials) == steps
            and content_digest(trials) == design()["input_digests"]["route" if route else "main"],
            "Reversal manifest changed")
    return trials


def execute(route, run):
    specs = schedule(route)
    rows = [run(v) for v in specs]
    validate_report(specs, rows)
    return dict(reports=rows, route=route, design_sha256=DESIGN_SHA)


def delivered(path):
    # Use the actuator values retained on the first solve, after slew and protection.
    with (path / "solves.jsonl").open("rb") as lines:
        first = json.loads(next(lines))
    with (path / "control.jsonl").open("rb") as lines:
        command = json.loads(next(lines))
    require(first["step"] == 1 and command["outer_step"] == 0 and command["skill"] == "active"
            and first["ctrl"] == command["command"]["native_targets"], "Opening delivery mismatch")
    return dict(initial=first["before_qpos"], velocity=first["ctrl"])


def contrasts(specs, root):
    readings = []
    for spec in specs:
        if spec["start"] in ("upper", "upright"):
            require(spec["decisions"] == 18, "Reversal guard")
            continue
        path = root / spec["declaration"]["cell_id"]
        require(path.name.startswith("rev_") and path.parent == root and spec["timing"] in PLACEMENTS
                and spec["start"] == "reversal_" + spec["timing"] and spec["decisions"] == STEPS,
                "Incorrect reversal placement")
        readings.append(dict(evidence.measure_signals(path), opening=delivered(path)))
    return readings


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True), reversal=True)


def outcome(worker, clocks):
    require(worker["route"] is False and worker["design_sha256"] == DESIGN_SHA, "Changed reversal worker")
    records = schedule(False)
    validate_report(records, worker["reports"])
    return evidence.decide(worker["reports"], clocks, records, reversal=True)
