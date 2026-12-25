"""Independent slot expansion and per-program decision on the repeated starts."""

from collections import deque
import math

from creature_batch import require
from check_creature_tuck_motion import cases, policy, strict


def slots(role):
    require(role in ("route", "main"), "No other repeat allocation")
    for p in range(4):
        labels = deque([None, 141, 135, 222])
        for rotation in range(1 if role == "route" else 4):
            for index, code in enumerate(labels, rotation*4):
                yield p, index, code
            labels.rotate(-1)


def crosscheck(c, bindings):
    role, original = c["tuck_role"], cases()
    require(c["study"] == "tuck_repeat_v1" and c["seed"] == 1062543
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["readback"]["reference_check"] is (role == "route")
            and (c["outer_steps"], c["internal_steps_per_outer"], c["timestep_s"]) == (48, 5, 1/600)
            and c["capture_mode"] == "full" and "post_worker" not in c, "Repeat schedule clock or role")
    for (p, slot, code), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        case = original[p]
        profile = policy(case, code)
        label = "repeat_%s_%d_%03d" % (role, p, slot)
        expected = dict(cell_id=label, code=code, slot=slot, pose=p, role=role, profile=profile,
                        motor_effectiveness=[1]*8, descriptor=case["declaration"]["descriptor"])
        require(strict(expected, cell) and strict(bound, dict(case["binding"], cell_id=label, candidate_id=profile["id"])),
                "Repeat nominal pose, command or slot mismatch")


def independent_assessment(rows):
    """Rebuild by repetition and batch position, independent of the owner's grouping."""
    found, pattern = {}, True
    for item, (p, s, code) in zip(rows, slots("main"), strict=True):
        require(strict([item["pose"], item["slot"], item["code"]], [p, s, code])
                and item["cell_id"] == "repeat_main_%d_%03d" % (p, s) and item["seed"] == 1062543
                and item["admissible"] is (len(item["vetoes"]) == 0), "Repeat record identity")
        for k in ("gain_79", "gain_120", "minimum", "final_gain"):
            require(type(item[k]) in (float, int) and math.isfinite(item[k]), "Invalid repeat number")
        require(item["gain_120"] >= item["minimum"] <= item["final_gain"], "Impossible late minimum")
        mark = item["first_joint_veto"]
        require(("joint" in item["vetoes"]) == (mark is not None), "Inconsistent repeat crossing")
        wanted = {0: [0], 2: [6]}.get(p) if code is None else None
        if (None if mark is None else mark["slots"]) != wanted:
            pattern = False
        found[p, s//4, code] = item
    require(len(found) == 64, "Incomplete repeat group")
    best, summary = [], []
    for p in range(4):
        for code in [None, 141, 135, 222]:
            scores = sorted(found[p, copy, code]["minimum"] for copy in range(4))
            summary.append(dict(low=scores[0], high=scores[3], spread=scores[3]-scores[0], pose=p, code=code))
            if code is None:
                best.append(scores[3])
    strokes, passes = [], []
    for code in (141, 135, 222):
        names, raw, delta, terminal = [], [], [], []
        valid = 0
        for pose in range(4):
            for repeat in range(4):
                x = found[pose, repeat, code]
                names.append(x["cell_id"])
                raw.append(x["minimum"])
                terminal.append(x["final_gain"])
                delta.append(min(x["minimum"] - found[pose, j, None]["minimum"] for j in range(4)))
                valid += not x["vetoes"]
        margin = valid == len(names) and all(m > 1.e-5 for m in delta)
        success = margin and all(score > 1.e-5 for score in raw)
        if success:
            passes.append(code)
        strokes.append(dict(code=code, cells=names, gains=raw, margins=delta, worst_terminal=min(terminal),
                            admissible=valid, worst_margin=min(delta), worst_gain=min(raw),
                            repeated_margin=margin, sustained=success))
    return dict(joint_pattern=pattern, strongest_raw_brake=best, ranges=summary, strokes=strokes,
                sustained_codes=passes, search_lead=False, physical_acceptance_authority=False,
                automatic_adoption=False, training_data_authority=False, release_authority=False)
