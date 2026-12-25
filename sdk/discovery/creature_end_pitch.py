"""Fresh matched end-pitch comparison on two exposed nominal bodies."""

import hashlib
from itertools import product
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from creature_batch import require
from creature_contact_reactions import POLICY
import creature_cpu_impact as impact
from creature_point_history import quat_vector
import creature_tuck_motion as original
from creature_tuck_motion import admit, coverage, same
import creature_tuck_repeat as previous


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE/"creature_end_pitch_design_v1.json"
PLAN_SHA = "9e9d8137848173d5cd2e499ef6ea1df26a58507a7ee8edf599668a8461afa643"
STUDY = "end_pitch_v1"
ROLES = ("route", "main")
ROUTE = "creature_end_pitch_route_v1.json"
REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review(pitch=True)"
REVIEW_GLOB = "sdk2-end-pitch-review-route-v1-verification-*"
SEED = 1062545
ORDER = (0, 4, 5, 1, 2, 6, 7, 3)
CODES = (None, 141, 135, 222)
GATES = [*previous.GATES, ("end-pitch", "test_creature_end_pitch", 80)]
FRONT_BOX = (.23109434349604285, .17486719978574367, .06)
EPS = .00001


def precedents(repeats, geometry):
    scores = previous.assess(repeats["scored_rows"])
    require(same(scores, repeats["decision"]) and repeats["independent_agreement"] is True
            and repeats["main"]["worlds"] == 64 and repeats["technical_refusals"] == repeats["withheld"] == 0
            and [x["code"] for x in scores["strokes"] if x["repeated_margin"]] == list(CODES[1:])
            and scores["joint_pattern"] and not scores["sustained_codes"], "Changed repeated movements")
    decision = geometry["decision"]
    require(geometry["independent_agreement"] is True and geometry["world_build_count"] == 0
            and decision["nominated"] == 80 and decision["active"] == 48
            and decision["baseline"] == 43 and decision["primary"][-1]["angle"] == 80
            and decision["primary"][-1]["prefix"] == 233, "Changed pitch nomination")


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Changed pitch design")
    spec = json.loads(raw)
    for item in spec["antecedents"]:
        data = (ROOT/item["path"]).read_bytes()
        require(len(data) == item["byte_length"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "Changed pitch predecessor")
    precedents(json.loads((HERE/"creature_tuck_repeat_result_v1.json").read_bytes()),
               json.loads((HERE/"creature_end_support_result_v1.json").read_bytes()))
    require(spec["cases"] == list(map(list, original.CASES)) and spec["seed"] == SEED
            and spec["sequence"] == list(ROLES) and spec["repetitions"] == 4
            and spec["codes"] == list(CODES[1:]) and spec["pitches_degrees"] == [20, 80]
            and spec["pose_order"] == list(ORDER), "Changed end pitch schedule")
    return spec


def file(role):
    require(role in ROLES, "Unknown pitch role")
    return f"creature_end_pitch_{role}_v1.json"


def dependencies():
    files = [*previous.dependencies(), PLAN, *(HERE/file(k) for k in ROLES),
             *(ROOT/item["path"] for item in design()["antecedents"]),
             *(HERE/name for name in ("creature_end_pitch.py", "check_creature_end_pitch.py",
                                       "test_creature_end_pitch.py", "creature_cpu_impact.py",
                                       "creature_cpu_impact_readback.py", "creature_point_history.py"))]
    return list(dict.fromkeys(files))


def assignments(role):
    file(role)
    return [(p, s, CODES[(s%4 + s//4)%4]) for p in ORDER for s in range(4 if role == "route" else 16)]


def declaration_for(role, pose, slot, code):
    cell = original.declaration_for(role, pose%4, slot, code)
    cell.update(cell_id=f"pitch_{role}_{pose}_{slot:03d}", pose=pose)
    return cell


def checked(cell):
    role, p, slot = cell["role"], cell["pose"], cell["slot"]
    width = 4 if role == "route" else 16
    require(role in ROLES and type(p) is int and p in ORDER and type(slot) is int and 0 <= slot < width,
            "Invalid pitch slot")
    item = assignments(role)[ORDER.index(p)*width + slot]
    require(same(cell, declaration_for(role, *item)), "Changed pitch input or assignment")
    return dict(original.prepared()[p%4], pitch_degrees=20 if p < 4 else 80)


def declaration(role):
    spec = design()
    base = previous.declaration(role)
    key, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=key, module=module, count=count))
    base["production_entrypoints"].extend(["sdk/discovery/creature_end_pitch.py",
                                            "sdk/discovery/check_creature_end_pitch.py"])
    base.update(campaign_id=Path(file(role)).stem, purpose=spec["question"]+" Group "+role, study=STUDY,
                seed=SEED, decision=spec, predecessor=spec["antecedents"][0], tuck_role=role,
                coverage=["two signed pitch magnitudes on four original poses", "three strokes and fresh brake",
                          "one batch per pose" if role == "route" else "four balanced rotations"],
                covered_code_path_risks=["exact placement and separation", "full native delivery",
                                         "upper capsule and box loading", "all 240 solve limits",
                                         "command continuity and complete force streams"],
                not_covered=["standing", "push entry", "learning", "transfer", "new bodies"]
                            + (["repeat consistency", "motion decisions"] if role == "route" else []))
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4
            and c["batch_partition"] in ("single", "body_shape") and c["outer_steps"] == 48
            and same(c["tuck_reactions"], POLICY) and c["seed"] == SEED
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Changed pitch capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Changed pitch declaration")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate prepared pitch assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])


def reset(creature, role):
    pitch = role["pitch_degrees"]
    require((role["body"], role["tilt"], role["limb"]) in original.CASES and role["arm"] == "tuck"
            and role["index"] == 1 and role["repeat"] is False, "Invalid pitch placement")
    if role["body"] == 19:
        box = ET.fromstring(creature["model_xml"]).find("worldbody/body/geom")
        require(box.get("type") == "box" and impact.vector(box, "size") == FRONT_BOX, "Pitch box size")
    return impact.placed(creature, role, pitch)


def initial_arrays(creatures, c):
    states = [reset(body, checked(cell)) for body, cell in zip(creatures, c["cells"], strict=True)]
    return tuple(np.asarray(items, np.float32) for items in zip(*states, strict=True))


class Cell(original.Cell):
    expected_seed = SEED
    check_cell = staticmethod(checked)


class Batch(original.Batch):
    Controller = Cell


def corner_error(q, points):
    # An exactly side-on box may bear on both corners of the bottom edge.
    corners = [(quat_vector(q[3:7], p)+q[:3])[:2] for p in product(*[(-v, v) for v in FRONT_BOX])]
    return max(min(math.dist(x[:2], v) for v in corners) for x, _ in points)


def contact_grade(role, first):
    box = role["body"] == 19 and role["pitch_degrees"] == 80
    target = 1 if box else 2+2*role["limb"]
    hit = bool(first and first["bodies"] == [target] and first["error_m"] <= .00005
               and first["signed_arm_m"] > 1.e-8)
    return hit, dict(pitch_degrees=role["pitch_degrees"], target_contact=hit,
                     hip_contact=hit and not box, torso_contact=hit and box)


def coverage_metrics(rows, route):
    order = assignments("route" if route else "main")
    require(len(rows) == len(order) and same([[x["pose"], x["slot"], x["code"]] for x in rows], order),
            "Incomplete pitch group")
    brakes = [r for r in rows if r["code"] is None]
    active = [r for r in rows if r["code"] is not None]
    require(all(r["first_command_change"] is None for r in brakes), "Pitch brake acted")
    changes = sum(r["first_command_change"] is not None for r in active)
    hip = sum(r["hip_contact"] for r in brakes)
    box = sum(r["torso_contact"] for r in brakes)
    count = sum(r["target_contact"] for r in brakes)
    if route:
        require(count == 8 and hip == 6 and box == 2 and changes == 24, "Pitch route coverage missing")
    return dict(complete=True, route=route, worlds=len(rows), commands=48*len(rows), steps=240*len(rows),
                brakes=len(brakes), active=len(active), brakes_at_hip=hip, brakes_at_torso=box,
                brakes_at_target=count, changed_active=changes, physical_acceptance_authority=False,
                release_authority=False)


def assess(rows):
    return compare(rows, "pitch", SEED)


def compare(rows, prefix, seed, *, continuation=False):
    """Compare raw gains within pitch and absolute vertical floors across pitch."""
    groups = {(p, code): [] for p in range(8) for code in CODES}
    require(len(rows) == 128, "Missing pitched start")
    for row, item in zip(rows, assignments("main"), strict=True):
        p, s, code = item
        require(same([row["pose"], row["slot"], row["code"]], item)
                and row["cell_id"] == f"{prefix}_main_{p}_{s:03d}" and row["seed"] == seed
                and row["pitch_degrees"] == (20 if p < 4 else 80)
                and row["admissible"] is (not row["vetoes"])
                and (row["first_joint_veto"] is not None) == ("joint" in row["vetoes"])
                and row["target_contact"] is ("initial_load" not in row["vetoes"])
                and row["torso_contact"] is (row["target_contact"] and p in (4, 5))
                and row["hip_contact"] is (row["target_contact"] and p not in (4, 5))
                and all(type(row[k]) in (int, float) and math.isfinite(row[k])
                        for k in ("initial_up", "minimum", "gain_79", "gain_120", "final_gain"))
                and row["minimum"] <= min(row["duration"]["at_240"] if continuation else row["gain_120"],
                                      row["final_gain"]), "Invalid pitch record")
        groups[p, code].append(row)

    def floor(row):
        return row["minimum"] + row["initial_up"]

    strongest, ranges = [], []
    for p in range(8):
        for code in CODES:
            selected = groups[p, code]
            gains = [r["minimum"] for r in selected]
            ranges.append(dict(pose=p, code=code, low=min(gains), high=max(gains), spread=max(gains)-min(gains),
                               best_floor=max(map(floor, selected)), best_start=max(r["initial_up"] for r in selected),
                               admissible=sum(r["admissible"] for r in selected)))
            if code is None:
                strongest.append(max(gains))
    outcomes = []
    for shift in (0, 4):
        for code in CODES:
            sample = [row for p in range(shift, shift+4) for row in groups[p, code]]
            gains = [r["minimum"] for r in sample]
            floors = list(map(floor, sample))
            margins = [r["minimum"] - strongest[r["pose"]] for r in sample]
            tests = []
            if shift:
                for row in sample:
                    shallow = groups[row["pose"]-4, code]
                    tests.append([floor(row)-max(map(floor, shallow)),
                                  floor(row)-max(r["initial_up"] for r in shallow)])
            count = sum(r["admissible"] for r in sample)
            relative = code is not None and count == 16 and min(margins) > EPS
            sustained = relative and min(gains) > EPS
            absolute = bool(tests) and all(min(d) > EPS for d in tests)
            outcomes.append(dict(code=code, pitch_degrees=80 if shift else 20, cells=[r["cell_id"] for r in sample],
                                 admissible=count, gains=gains, floors=floors, margins=margins, contrasts=tests,
                                 worst_gain=min(gains), worst_floor=min(floors), worst_margin=min(margins),
                                 worst_terminal=min(r["final_gain"] for r in sample), repeated_margin=relative,
                                 sustained=sustained, absolute_advantage=absolute, lead=sustained and absolute))
    return dict(strongest_raw_brake=strongest, ranges=ranges, arms=outcomes,
                pitch_leads=[o["code"] for o in outcomes if o["lead"]],
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
