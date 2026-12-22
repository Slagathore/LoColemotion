"""Paired, development-only screening for full-stream gait changes."""
import math
from collections import Counter
from creature_batch import require

BODIES = (2, 4, 19)
PAIRS = [(b, p) for b in BODIES for p in range(2)]
STARTS = [(b, p, s) for b, p in PAIRS for s in range(2)]
CONTROLS = range(4)
CHANGES = range(4, 8)


def episode(role, metrics, breaches, position_136):
    return _episode(role, metrics, breaches, position_136, 288)


def full_episode(role, metrics, breaches, position_136):
    return _episode(role, metrics, breaches, position_136, 1440)


def _episode(role, metrics, breaches, position_136, length):
    m = metrics
    seconds = length/120
    tail = length-136
    codes = [name for name, flag in (
        ("height", m["minimum_height_m"] < .25), ("tilt", m["maximum_tilt_rad"] > .6),
        ("torso_contact", m["torso_contact_steps"] != 0), ("safe_no_actuation", m["safe_no_actuation_steps"] != 0),
        ("no_ground_contact", not m["ground_contact_steps"]), ("no_actuator_force", not m["nonzero_force_steps"])) if flag]
    require(all(type(x) in (int, float) and math.isfinite(x) for x in [*metrics.values(), *position_136])
            and len(position_136) == 2, "Nonfinite gait screen")
    onset = dict(breaches)
    for reason in ("no_ground_contact", "no_actuator_force"):
        if reason in codes:
            onset[reason] = length*5
    require(set(codes) == set(onset) and all(type(i) is int and 1 <= i <= length*5 for i in onset.values()),
            "Missing first amplitude veto")
    first = min(onset.values(), default=None)
    dx, dy = m["forward_displacement_m"], m["lateral_displacement_m"]
    late = [dx-position_136[0], dy-position_136[1]]
    return dict(role, metrics=m, eligible=not codes, failure_codes=codes, first_steps=onset,
                first_ties=[k for k in codes if onset[k] == first], first_veto=first,
                through_136=position_136, after_136=late, progress=(dx > 0 and late[0] > 0),
                velocity_error_m_s=None if codes else math.hypot(dx/seconds-.2, dy/seconds),
                post_velocity_error_m_s=None if codes else math.hypot(late[0]*120/tail-.2, late[1]*120/tail))


def compare(rows):
    table = {(v["index"], v["body"], v["condition"], v["start"]): v for v in rows}
    require(len(rows) == len(table) == 96 and set(table) == {(i, *k) for i in range(8) for k in STARTS},
            "Unpaired amplitude input")
    for key, row in table.items():
        require(all(type(a) is int for a in key)
                and row["cell_id"] == "amplitude_"+"_".join(map(str, (key[1], key[2], key[0], key[3])))
                and type(row["progress"]) is bool and type(row["eligible"]) is bool
                and row["eligible"] == (not row["failure_codes"]) == (row["velocity_error_m_s"] is not None),
                "Mismatched amplitude case or disposition")
    ok = [{k for k in STARTS if table[i, *k]["eligible"]} for i in range(8)]
    pairs = [{k for k in PAIRS if all((*k, s) in starts for s in (0, 1))} for starts in ok]
    preserve = set.union(*pairs[:4])
    targets = {(2, 1), (4, 1)}
    def listed(entries):
        return [list(k) for k in sorted(entries)]
    counts = Counter(code for row in rows for code in row["failure_codes"])
    by_arm = []
    for arm in range(8):
        results = []
        for ref in CONTROLS:
            results.append(dict(reference=ref, gain=listed(ok[arm]-ok[ref]), loss=listed(ok[ref]-ok[arm]),
                                gain_pairs=listed(pairs[arm]-pairs[ref]), loss_pairs=listed(pairs[ref]-pairs[arm])))
        new = (pairs[arm]-preserve) & targets
        lacking = {k for k in new if any(not table[arm, *k, s]["progress"] for s in (0, 1))}
        lost = preserve-pairs[arm]
        by_arm.append(dict(index=arm, starts=listed(ok[arm]), pairs=listed(pairs[arm]), contrasts=results,
                           impaired_additions=listed(new), without_progress=listed(lacking), lost=listed(lost),
                           shortlisted=arm in CHANGES and bool(new) and not lacking and not lost))
    return dict(screened=len(rows), failure_counts=dict(counts), arms=by_arm, served=listed(preserve),
                repeat_disagreement=listed(ok[0]^ok[1]), pair_disagreement=listed(pairs[0]^pairs[1]),
                leads=[x["index"] for x in by_arm if x["shortlisted"]], confirmation_required=True,
                confirmed_gain=False, automatic_adoption=False, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False, equivalence_authority=False)
