"""Score the three linked walks. Keep old distance, later progress and isolation separate."""

from collections import Counter

from creature_batch import require
from creature_feedback_observation import differences
from creature_wave_tail_score import identify, assess_arm
from creature_stride_transfer_comparison import combined
from creature_wave_ramp import END, PILOT, SCHEMA, PROGRAMS, label, schedule


def contrast(left, right, identified, grades):
    # Distance differences on failing trajectories cannot be awarded as measured margins.
    eligible = [r["stride"]["full"]["verdict"] for r in (left, right)]
    both = eligible == ["eligible", "eligible"]
    starts = [g["windows"]["screen"] for g in grades]
    common = (identified and all(q["verdict"] == "gain" for q in starts)
              and starts[0]["active_distance_m"] == starts[1]["active_distance_m"])
    margin = (right["stride"]["full"]["displacement_m"] - left["stride"]["full"]["displacement_m"]
              if common and both else None)
    preference = reason = None
    if common:
        for j, role in enumerate(("ramp", "neutral")):
            if grades[j]["verdict"] == "gain":
                if eligible[1-j] == "miss":
                    preference, reason = role, "veto"
                elif margin is not None and (margin if j else -margin) > 0:
                    preference, reason = role, "distance"
    return dict(shared=common, neutral_minus_ramp_m=margin, preference=preference, reason=reason)


def decision(packets, observed, signals, route):
    keys = [label(*case) for case in schedule(route)]
    limit = PILOT if route else END
    require(len(keys) == (6 if route else 24) and keys == [p["cell_id"] for p in packets]
            and list(observed) == list(signals) == keys
            and all(p["schema_version"] == SCHEMA and p["decisions"] == limit
                    and p["host"] == "rapier_parry" and p["attempt_id"] == packets[0]["attempt_id"]
                    and len(signals[p["cell_id"]]["position"]) == limit+1 for p in packets),
            "Unpaired wave panel")
    links, matches, cases = [], [], []

    def compare(left, right, kind):
        first = differences(signals[left], signals[right])
        links.append(dict(left=left, right=right, comparison=kind, first=first))
        return first

    for body in ((2,) if route else (2, 4)):
        for sign in (0, 1):
            refs = [label(body, sign, "r7", i) for i in range(1 if route else 2)]
            trials = []
            for rep in range(len(refs)):
                names = [label(body, sign, role, rep) for role in PROGRAMS]
                old = compare(*names[:2], "program")
                change = compare(*names[1:], "response")
                if rep:
                    for key in names:
                        compare(key[:-1]+"0", key, "copies")
                proof = identify(names, old, change, observed, signals, route)
                if not route:
                    marks = [assess_arm(observed[k], [observed[r] for r in refs],
                                        signals[k]["position"], proof) for k in names[1:]]
                    rel = contrast(observed[names[1]], observed[names[2]], proof["identified"], marks)
                    proof["assessment"] = dict(ramp=marks[0], neutral=marks[1], contrast=rel)
                    trials.append(proof["assessment"])
                matches.append(proof)
            if not route:
                case = dict(body=body, sign=sign, references=refs)
                for arm in PROGRAMS[1:]:
                    grades = [g[arm]["verdict"] for g in trials]
                    case[arm] = dict(repetitions=grades, verdict=combined(grades))
                chosen = [q["contrast"]["preference"] for q in trials]
                case["preference"] = chosen[0] if chosen[0] == chosen[1] else None
                cases.append(case)
    delivery = all(r["delivery_eligible"] for r in observed.values())
    agreement = all(all(t is None for t in link["first"].values()) for link in links if link["comparison"] == "copies")
    changed = all(x["identified"] for x in matches)
    assessment = None
    if not route:
        counts = {name: dict(Counter(row[name]["verdict"] for row in cases)) for name in PROGRAMS[1:]}
        holds = {name: changed and agreement and delivery and counts[name] == {"gain": 4} for name in PROGRAMS[1:]}
        chosen = next((k for k in holds if holds[k] and all(item["preference"] == k for item in cases)), None)
        assessment = dict(cases=cases, counts=counts, persists=holds, uniform_preference=chosen)
    return dict(worlds=len(keys), controls=len(keys)*limit, route=route, comparisons=links, matched=matches,
                all_delivered=delivery, observed_before_response=any(x["earlier_difference"] for x in matches),
                all_switched=all(x["stride_delivered"] for x in matches), assessment=assessment,
                coverage=changed, copies_agree=None if route else agreement, route_ready=route and delivery and changed,
                confirmed_gain=False, training_data_authority=False, automatic_adoption=False, walking_authority=False,
                equivalence_authority=False, physical_acceptance_authority=False, release_authority=False)
