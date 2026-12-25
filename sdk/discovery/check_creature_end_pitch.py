"""Independent matched-pitch allocation, reset geometry and vertical comparisons."""

from collections import deque
from itertools import combinations, product
import math

import numpy as np

from creature_batch import require
import creature_cpu_impact_readback as analytic
from check_creature_tuck_motion import cases, policy, strict


def placements():
    return [dict(case, pitch_degrees=angle) for angle in [20, 80] for case in cases()]


def slots(role):
    require(role in ("route", "main"), "No other pitch allocation")
    for i in range(4):
        for p in ((i+4, i) if i%2 else (i, i+4)):
            order = deque([None, 141, 135, 222])
            for copy in range(1 if role == "route" else 4):
                for j, label in enumerate(order, 4*copy):
                    yield p, j, label
                order.rotate(-1)


def crosscheck(c, bindings):
    role, poses = c["tuck_role"], placements()
    require(c["study"] == "end_pitch_v1" and c["seed"] == 1062545
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["readback"]["reference_check"] is (role == "route")
            and (c["outer_steps"], c["internal_steps_per_outer"], c["timestep_s"]) == (48, 5, 1/600)
            and c["capture_mode"] == "full" and "post_worker" not in c, "Pitch schedule clock or role")
    for (p, slot, code), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        case = poses[p]
        profile = policy(case, code)
        label = "pitch_%s_%d_%03d" % (role, p, slot)
        expected = dict(cell_id=label, code=code, slot=slot, pose=p, role=role, profile=profile,
                        motor_effectiveness=[1]*8, descriptor=case["declaration"]["descriptor"])
        require(strict(expected, cell) and strict(bound, dict(case["binding"], cell_id=label, candidate_id=profile["id"])),
                "Pitch nominal pose, command or slot mismatch")


def separation(tree, angles):
    # Rigid rotation and translation of the whole creature preserve this separation.
    data = tree.kinematics([0., 0., 0.], [0., 0., 0., 1.], angles)
    intervals = []
    for item, p, frame in zip(tree.bodies, data["positions"], data["rotations"], strict=True):
        shape = item["collision"]
        if shape["kind"] == "box":
            r = abs(frame) @ np.asarray([shape["size_m"][k]/2 for k in "xyz"])
        else:
            require(shape["kind"] == "capsule", "Unknown prepared geometry")
            r = abs(frame[:, 1]) * (shape["length_m"]/2) + shape["radius_m"]
        intervals.append((p-r, p+r))
    gaps = []
    for i, j in combinations(range(len(intervals)), 2):
        if tree.bodies[j]["parent_body_id"] == tree.body_ids[i]:
            continue
        lo, hi = intervals[i]
        left, right = intervals[j]
        gaps.append(max(float(max(lo-right)), float(max(left-hi))))
    require(len(gaps) == 28 and all(math.isfinite(v) and v > 1.e-8 for v in gaps),
            "Pitched nonadjacent clearance not established")
    return min(gaps)


def check_reset(body, case, q, v):
    angle = case["pitch_degrees"]
    require(type(angle) is int and angle in (20, 80) and case["arm"] == "tuck" and case["index"] == 1
            and (case["body"], case["limb"]) in ((19, 0), (1, 3)), "Unexpected pitch case")
    # Each unit in check_placement is pi/9. Body indices exclude the plane.
    lowest = 0 if angle == 80 and case["limb"] == 0 else 1+2*case["limb"]
    tree, levels = analytic.check_placement(body, case, q, v, angle//20, lowest)
    require(all(levels[i] > levels[lowest]+1e-8 for i in range(9) if i != lowest),
            "Ambiguous lowest solid")
    return dict(geometry=lowest+1, clearance=float(min(levels)+q[2]), gap=separation(tree, q[7:]))


def box_error(body, q, points):
    shape = body["compiled"]["morphology"]["morphology_spec"]["bodies"][0]["collision"]
    require(shape["kind"] == "box", "Expected nominal box")
    size = [shape["size_m"][axis]/2 for axis in "xzy"]
    w, spin = q[3], np.asarray(q[4:7])
    corners = []
    for signs in product((-1, 1), repeat=3):
        v = np.multiply(size, signs)
        rotated = v + 2*np.cross(spin, w*v+np.cross(spin, v))
        corners.append([q[0]+rotated[0], q[1]+rotated[1]])
    return round(max(min(math.hypot(x-u, y-v) for u, v in corners) for x, y, _ in points), 10)


def independent_assessment(rows):
    return compare(rows, "pitch", 1062545)


def compare(rows, prefix, seed, *, continuation=False):
    by_slot = {}
    for r, (p, slot, code) in zip(rows, slots("main"), strict=True):
        hit = "initial_load" not in r["vetoes"]
        chest = p in [4, 5]
        require(strict([r["pose"], r["slot"], r["code"]], [p, slot, code])
                and r["cell_id"] == "%s_main_%d_%03d" % (prefix, p, slot) and r["seed"] == seed
                and r["pitch_degrees"] == [20, 80][p//4] and r["admissible"] is (len(r["vetoes"]) == 0)
                and r["target_contact"] is hit and r["torso_contact"] is (chest and hit)
                and r["hip_contact"] is (not chest and hit)
                and ("joint" in r["vetoes"]) == (r["first_joint_veto"] is not None), "Pitch record disagrees")
        for key in ("minimum", "gain_79", "gain_120", "initial_up", "final_gain"):
            require(type(r[key]) in (int, float) and math.isfinite(r[key]), "Pitch score is invalid")
        left = r["duration"]["at_240"] if continuation else r["gain_120"]
        require(left >= r["minimum"] <= r["final_gain"], "Pitch score outside late bounds")
        by_slot[p, slot//4, code] = r
    require(len(by_slot) == 128, "Incomplete pitch panel")
    best, intervals, arms, leads = [], [], [], []
    codes = [None, 141, 135, 222]
    for p, k in product(range(8), codes):
        copies = [by_slot[p, i, k] for i in range(4)]
        deltas = sorted(x["minimum"] for x in copies)
        if k is None:
            best.append(deltas[3])
        intervals.append(dict(pose=p, code=k, low=deltas[0], high=deltas[-1], spread=deltas[-1]-deltas[0],
                              best_floor=max(x["initial_up"]+x["minimum"] for x in copies),
                              best_start=max(x["initial_up"] for x in copies),
                              admissible=sum(not x["vetoes"] for x in copies)))
    for angle, code in product((20, 80), codes):
        values, absolute, gaps, tests, ends, names = [], [], [], [], [], []
        valid = 0
        for i, copy in product(range(4), repeat=2):
            p = i+(4 if angle == 80 else 0)
            row = by_slot[p, copy, code]
            valid += not row["vetoes"]
            names.append(row["cell_id"])
            values.append(row["minimum"])
            ends.append(row["final_gain"])
            lowest = row["initial_up"] + row["minimum"]
            absolute.append(lowest)
            gaps.append(min(row["minimum"]-by_slot[p, a, None]["minimum"] for a in range(4)))
            if angle == 80:
                refs = [by_slot[i, a, code] for a in range(4)]
                tests.append([min(lowest-(x["initial_up"]+x["minimum"]) for x in refs),
                              min(lowest-x["initial_up"] for x in refs)])
        won = code is not None and valid == len(names) and all(x > 1e-5 for x in gaps)
        gained = won and all(x > 1e-5 for x in values)
        higher = angle == 80 and all(d > 1e-5 for pair in tests for d in pair)
        if gained and higher:
            leads.append(code)
        arms.append(dict(code=code, pitch_degrees=angle, cells=names, admissible=valid, gains=values, floors=absolute,
                         margins=gaps, contrasts=tests, worst_gain=min(values), worst_floor=min(absolute),
                         worst_margin=min(gaps), worst_terminal=min(ends), repeated_margin=won, sustained=gained,
                         absolute_advantage=higher, lead=gained and higher))
    return dict(strongest_raw_brake=best, ranges=intervals, arms=arms, pitch_leads=leads,
                qualification_authority=False, physical_acceptance_authority=False, release_authority=False,
                automatic_adoption=False, training_data_authority=False)
