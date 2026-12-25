"""Measure persistence on the same exposed placements over six more cycles."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
from creature_contact_reactions import POLICY
import creature_end_pitch as previous
from creature_end_pitch import assignments, reset, CODES, ORDER, EPS
from creature_tuck_motion import admit, coverage, same


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE/"creature_pitch_duration_design_v1.json"
PLAN_SHA = "e1aa6653a07cc523539ce09d646675cca2ea868d7c80b61b6b9cf15ace77e55e"
STUDY = "pitch_duration_v1"
ROLES = ("route", "main")
ROUTE = "creature_pitch_duration_route_v1.json"
REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review(duration=True)"
REVIEW_GLOB = "sdk2-pitch-duration-review-route-v1-verification-*"
SEED = 1062550
GATES = [*previous.GATES, ("pitch-duration", "test_creature_pitch_duration", 81)]


def premise(motion, axes, timing):
    base = previous.assess(motion["scored_rows"])
    steep = timing["decision"]["steep_active"]
    require(motion["independent_agreement"] and axes["independent_agreement"] and timing["independent_agreement"]
            and same(base, motion["decision"]) and not base["pitch_leads"]
            and motion["technical_refusals"] == motion["withheld"] == 0 and motion["main"]["worlds"] == 128
            and [arm["code"] for arm in base["arms"] if arm["sustained"]] == list(CODES[1:])
            and axes["decision"]["starts"] == timing["decision"]["starts"] == 128
            and steep["total"] == steep["increasing"] == 48 and steep["events"]["shallow"]["continuous"] == 24
            and steep["events"]["shallow"]["common"] == 168, "Unverified rise or changed old decision")


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Changed duration design")
    spec = json.loads(raw)
    records = []
    for item in spec["antecedents"]:
        data = (ROOT/item["path"]).read_bytes()
        require(len(data) == item["byte_length"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "Changed duration predecessor")
        records.append(json.loads(data))
    prior, closed, sample, axes, timing, baseline = records
    require(prior["schema_version"] == "locolemotion_creature_comparison_component_v49"
            and closed["closed_comparisons"] == dict(zip(("end_pitch", "pitch_turn", "pitch_crossing"),
                                                        spec["antecedents"][2:5], strict=True))
            and sample["design"] == spec["antecedents"][-1] and same(baseline, previous.design()),
            "Unreviewed duration predecessor")
    premise(sample, axes, timing)
    require(spec["seed"] == SEED and spec["budget"]["per_world_commands"] == 264
            and all(same(spec[k], baseline[k]) for k in
                    ("cases", "codes", "pose_order", "pitches_degrees", "assignment", "exposure", "sequence", "repetitions")),
            "Changed duration schedule")
    return spec


def file(role):
    require(role in ROLES, "Unknown duration role")
    return f"creature_pitch_duration_{role}_v1.json"


def dependencies():
    files = [*previous.dependencies(), PLAN, *(HERE/file(k) for k in ROLES),
             *(ROOT/item["path"] for item in design()["antecedents"]),
             *(HERE/s for s in ("creature_pitch_duration.py", "check_creature_pitch_duration.py",
                                "test_creature_pitch_duration.py"))]
    return list(dict.fromkeys(files))


def declaration_for(role, pose, slot, code):
    v = previous.declaration_for(role, pose, slot, code)
    return dict(v, cell_id=f"duration_{role}_{pose}_{slot:03d}")


def checked(cell):
    role, p, s = cell["role"], cell["pose"], cell["slot"]
    width = 4 if role == "route" else 16
    require(role in ROLES and type(p) is int and p in ORDER and type(s) is int and 0 <= s < width,
            "Invalid duration slot")
    item = assignments(role)[ORDER.index(p)*width+s]
    require(same(cell, declaration_for(role, *item)), "Unbound duration case")
    return previous.checked(previous.declaration_for(role, *item))


def declaration(role):
    spec = design()
    base = previous.declaration(role)
    key, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=key, module=module, count=count))
    base["production_entrypoints"].extend(["sdk/discovery/creature_pitch_duration.py",
                                            "sdk/discovery/check_creature_pitch_duration.py"])
    base.update(campaign_id=Path(file(role)).stem, purpose=spec["question"]+" Group "+role, study=STUDY,
                seed=SEED, decision=spec, predecessor=spec["antecedents"][0], outer_steps=264,
                coverage=["both original pitches and eight prepared drops", "six additional cycles at 120 Hz",
                          "one full pilot batch per pose" if role == "route" else "four balanced rotations"],
                covered_code_path_risks=["all 1320 solves and 264 commands", "joint and stance timing",
                                         "two separate windows and vetoes", "full contact and control delivery"])
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4
            and c["batch_partition"] in ("single", "body_shape") and c["outer_steps"] == 264
            and same(c["tuck_reactions"], POLICY) and c["seed"] == SEED
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Changed duration capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Changed duration declaration")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate prepared pitch assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])



def initial_arrays(creatures, c):
    inputs = [reset(b, checked(d)) for b, d in zip(creatures, c["cells"], strict=True)]
    return tuple(np.asarray(items, np.float32) for items in zip(*inputs, strict=True))


class Cell(previous.Cell):
    expected_seed = SEED
    check_cell = staticmethod(checked)


class Batch(previous.Batch):
    Controller = Cell


def coverage_metrics(rows, route):
    report = previous.coverage_metrics(rows, route)
    require(all(r["prefix"]["cell_id"] == r["cell_id"] and r["duration"]["cycle_ends"][-1] == r["final_gain"]
                and r["duration"]["at_240"] == r["prefix"]["final_gain"] for r in rows), "Incomplete recorded prefix")
    early = previous.coverage_metrics([r["prefix"] for r in rows], route)
    return dict(report, commands=264*len(rows), steps=1320*len(rows), prefix=early)


def metrics(initial, gains, stance, closest):
    require(len(gains) == 1320 and all(math.isfinite(x) for x in [initial, *gains])
            and all(type(k) is int and 0 <= k < 264 for k in stance)
            and stance == sorted(set(stance)), "Incomplete timing or alignment")
    absolute = [v+initial for v in gains]
    end = gains[239]
    peak = max(gains[239:])
    at = gains.index(peak, 239)
    after = min(gains[at:])

    def first(test):
        return next((t+1 for t in range(240, len(gains)) if test(gains[t])), None)

    def crossing(level):
        start = last = held = None
        for t, value in enumerate(absolute, 1):
            if value-level > EPS:
                if start is None:
                    start = t
                if held is None:
                    held = t
                last = t
            else:
                held = None
        return [start, last, held]

    transitions = [[t, t in stance] for t in range(264) if t == 0 or (t in stance) != (t-1 in stance)]
    return dict(closest=list(closest), at_240=end, cycle_ends=gains[419::180], final_floor=min(gains[1139:]),
                peak_step=at+1, peak=peak, subsequent_step=gains.index(after, at)+1, subsequent=after,
                drawdown=peak-after, first_below_240=first(lambda value: end-value > EPS),
                first_loss=first(lambda value: value <= EPS),
                absolute_events=[crossing(v) for v in (.25, .50, .75, .90)], stance_changes=transitions,
                first_stance=min(stance, default=None), last_stance=max(stance, default=None), stance_commands=len(stance))


def validate_row(r):
    short, more = r["prefix"], r["duration"]
    require(all(same(short[k], r[k]) for k in ("cell_id", "pose", "slot", "code", "seed", "pitch_degrees", "initial_up",
                "gain_79", "gain_120", "target_contact", "first"))
            and more["at_240"] == short["final_gain"] and len(more["cycle_ends"]) == 6
            and more["cycle_ends"][-1] == r["final_gain"] and 120 <= short["minimum_step"] <= 240
            and 240 <= r["minimum_step"] <= 1320
            and r["minimum"] <= more["final_floor"] <= min(more["cycle_ends"][-2:])
            and r["minimum"] <= more["at_240"] <= more["peak"]
            and 240 <= more["peak_step"] <= more["subsequent_step"] <= 1320
            and more["peak"] >= r["final_gain"] >= more["subsequent"] >= r["minimum"]
            and math.isfinite(more["closest"][0]) and (more["closest"][0] < 0) == ("joint" in r["vetoes"])
            and set(short["vetoes"]).difference({"unchanged"}) <= set(r["vetoes"]), "Invalid duration metrics")


def assess(rows):
    for row in rows:
        validate_row(row)
    prefix = previous.compare([r["prefix"] for r in rows], "duration", SEED)
    long = previous.compare(rows, "duration", SEED, continuation=True)
    margins = {r["cell_id"]: r["duration"]["final_floor"]-r["duration"]["at_240"] for r in rows}
    improved = [arm["code"] for arm in long["arms"] if arm["lead"] and all(margins[c] > EPS for c in arm["cells"])]
    return dict(prefix=prefix, followup=long, persistent=long["pitch_leads"], progress=improved, final_cycle=margins,
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
