"""Contrast the matched continuations without combining distinct engine images."""

from collections import Counter
from itertools import combinations, product
import hashlib

from creature_batch import require
from creature_command_packet import encode
from creature_feedback_observation import differences
from creature_jolt_measurement import compare_streams
from creature_signed_agreement import ALL
from creature_signed_comparison import field_at, value_difference
from creature_stride_transfer_inputs import label, schedule
from run_creature_host_caps import ARCHIVE


def combined(values):
    require(values and all(x in {"gain", "miss", "unknown"} for x in values), "Unscored repetition")
    return "miss" if "miss" in values else "unknown" if "unknown" in values else "gain"


def evaluate(active, controls, stage, intervened):
    require(len(controls) == 2 and type(intervened) is bool and stage in ("screen", "full"),
            "Missing endpoint evidence")
    limits = [c["verdict"] for c in controls]
    available = limits == ["eligible", "eligible"]
    distances = [c["displacement_m"] for c in controls]
    motion = active["displacement_m"] - max(distances)
    score = motion if available and active["verdict"] == "eligible" else None
    reasons = []
    if active["verdict"] != "eligible":
        reasons.append("candidate_" + active["verdict"])
    if not intervened:
        reasons.append("no_delivery")
    if not active["positive"]:
        reasons.append("no_progress")
    if not available:
        reasons.append("reference_veto")
    if score is not None and score <= 0:
        reasons.append("no_gain")
    missed = any(x not in ("candidate_unknown", "reference_veto") for x in reasons)
    result = "miss" if missed else "unknown" if reasons else "gain"
    return dict(verdict=result, reasons=reasons, reference_verdicts=limits,
                reference_distance_m=distances, active_distance_m=active["displacement_m"],
                descriptive_margin_m=motion, margin_m=score, motion_only_ahead=motion > 0.)


def agreement(observed, before=False):
    by_image, results, signed = [], {}, {}
    conditions = list(product((2, 4), (0, 1)))
    for h in ALL:
        cases, starts = [], []
        for b, s in conditions:
            references = [label(h, b, s, "r7", i) for i in range(2)]
            repeats = []
            for i in range(2):
                key = label(h, b, s, "v187", i)
                row = observed[key]
                checks = {k: evaluate(row["stride"][k], [observed[x]["stride"][k] for x in references],
                                      k, row["activation"][probe])
                          for k, probe in (("screen", "screen"), ("full", "extension"))}
                outcome = combined([v["verdict"] for v in checks.values()])
                results[h, b, s, i] = outcome
                repeats.append(outcome)
                starts.append(dict(active=key, references=references, endpoints=checks, verdict=outcome))
            signed[h, b, s] = combined(repeats)
            cases.append(dict(body=b, sign=s, verdict=signed[h, b, s], repeats=repeats, warp="gain"))
        require(len(starts) == 8 and len(cases) == 4, "Missing case")
        by_image.append(dict(image=h, starts=starts, signed_cases=cases,
                             repetition_counts=dict(Counter(v["verdict"] for v in starts)),
                             case_counts=dict(Counter(v["verdict"] for v in cases)),
                             matches_warp=sum(v["verdict"] == "gain" for v in cases), compared_to_warp=4,
                             lead=not before and all(v["verdict"] == "gain" for v in cases)))
    intersections = []
    for jolt in (ALL[3], ALL[2]):
        engines = [ALL[0], ALL[1], jolt]
        def summary(keys, values):
            rows = []
            for cond in keys:
                votes = [values[(h, *cond)] for h in engines]
                result = "unknown" if "unknown" in votes else votes[0] if len(set(votes)) == 1 else "mixed"
                rows.append(dict(condition=list(cond), verdicts=votes, joint=result))
            return dict(rows=rows, counts=dict(Counter(r["joint"] for r in rows)), denominator=len(rows))
        intersections.append(dict(images=engines, signed=summary(conditions, signed),
                                  starts=summary(product((2, 4), (0, 1), (0, 1)), results)))
    lead = not before and intersections[0]["signed"]["counts"].get("gain", 0) == 4
    return dict(images=by_image, intersections=intersections, measured_transfer_lead=lead)


def decision(packets, observed, signals, route):
    n = 209 if route else 1440
    names = [p["cell_id"] for p in packets]
    require(type(route) is bool and names == [label(*key) for key in schedule(route)]
            and len(set(names)) == len(names) == (16 if route else 64)
            and set(names) == set(observed) == set(signals), "Missing stride role")
    require(all(p["decisions"] == n and p["attempt_id"] == packets[0]["attempt_id"] for p in packets),
            "Mixed horizons or attempts")
    control = {k: {t: x for t, x in v.items() if t != "timeline"} for k, v in signals.items()}
    traces = {k:v["timeline"] for k,v in signals.items() if "timeline" in v}
    require(len(traces) * 2 == len(names), "Missing Jolt telemetry")
    pairs = compare_streams(packets, traces, len(names)//4)
    directory = ARCHIVE / packets[0]["attempt_id"]
    require(directory.resolve().parent == ARCHIVE.resolve(), "Unexpected owner")
    for pair in pairs:
        for channel, event in pair["first"].items():
            if event is None:
                continue
            sides = []
            for role in ("stock", "instrumented"):
                key = pair[role]
                v = field_at(directory / ("motion-"+key), observed[key], channel, event["tick"], n)
                require(hashlib.sha256(encode(v)).hexdigest() == event[role], "Changed Jolt signal")
                sides.append(v)
            event["detail"] = value_difference(*sides)
    links = []
    before = False

    def check(left, right, kind):
        nonlocal before
        first = differences(control[left], control[right])
        links.append(dict(left=left, right=right, comparison=kind, first=first))
        if kind == "program":
            require(first["schedule"] == 181, "Command switch absent or mistimed")
            before |= any(first[k] is not None and first[k] < 181 for k in
                          ("baseline", "proposal", "applied", "canonical", "delivered", "host_words"))
            before |= any(first[k] is not None and first[k] <= 181 for k in
                          ("height", "ground", "angle", "rate", "orientation", "position", "observed_input"))

    for b, s in product([2] if route else [2, 4], [0, 1]):
        for rep in range(1 if route else 2):
            for h in ALL:
                check(label(h, b, s, "r7", rep), label(h, b, s, "v187", rep), "program")
            for code in ("r7", "v187"):
                for a, z in combinations(ALL, 2):
                    check(label(a, b, s, code, rep), label(z, b, s, code, rep), "hosts")
                if rep == 1:
                    for h in ALL:
                        check(label(h, b, s, code, 0), label(h, b, s, code, 1), "copies")
    switched = all(observed[label(h,b,s,c,g)]["activation"]["screen"] for h,b,s,c,g in schedule(route)
                   if c == "v187")
    score = None if route else agreement(observed, before)
    return dict(worlds=len(names), controls=n * len(names), route=route, comparisons=links, between_builds=pairs,
                all_delivered=all(row["delivery_eligible"] for row in observed.values()),
                observed_before_response=before, all_switched=switched, carryover=score, confirmed_gain=False,
                training_data_authority=False, automatic_adoption=False, equivalence_authority=False,
                physical_acceptance_authority=False, release_authority=False)
