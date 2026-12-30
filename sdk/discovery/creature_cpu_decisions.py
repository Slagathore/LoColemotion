"""Pilot exposure and all prospective vetoes for the two fresh CPU panels."""

import itertools

from creature_batch import require
import creature_cpu_contrasts as contrast
from creature_cpu_trials import SEEK, ARRIVAL, TURN, STOP, FOLD, SIDE, IMPACT, LANDING, standing, walking
from creature_point_history import equal

COLUMNS = {"observation", "command", "request", "control", "state", "prepared", "warm",
           "force", "feet", "geometry", "reaction", "constraint", "solver", "numeric",
           "other6", "other7", "signed_zero"}


def repetitions(trial, route, groups, details):
    replicas = ([(4, 5)] if route else []) if trial is SEEK else [(0, 1), (3, 4)]
    if trial is TURN:
        replicas = [(3, 4)] if route else []
    if trial is STOP:
        replicas = [(4, 6), (5, 7)] if route else []
    if trial is LANDING:
        replicas = [(j, j+7) for j in range(1 if route else 7)]
    if trial in (SIDE, IMPACT):
        replicas = [(0, 2), (1, 3)] if route else []
    if trial is FOLD:
        replicas = [(1, 5), (4, 6)] if route else []
    result = []
    def physical(row):
        return {k: v for k, v in row.items() if k not in ("spec_sha256", "cell_id", "arm", "repeat")}
    for group in groups:
        for x, y in replicas:
            a, b = [group["ids"][j] for j in (x, y)]
            result.append(dict(left=a, right=b, first=group["edges"][f"{x}:{y}"]["first"],
                               grade_equal=equal(physical(details[a]), physical(details[b]))))
    return result


def validate(trial, route, specs, groups, details):
    expected = contrast.order(specs, trial, route)
    require(set(details) == {s["declaration"]["cell_id"] for s in specs}, "Disputed CPU coverage")
    for (case, ids), group in zip(expected, groups, strict=True):
        require(group["case"] == case and group["ids"] == ids and all(details[k]["cell_id"] == k for k in ids),
                "Mixed comparison case")
        require(set(group["edges"]) == {f"{a}:{b}" for a, b in itertools.combinations(range(len(ids)), 2)},
                "Missing pair history")
        for edge in group["edges"].values():
            hits = edge["first"]
            limit = trial.steps[not route] * 5
            require(set(hits) <= COLUMNS and all(type(x) is int and 1 <= x <= limit for x in hits.values())
                    and len(edge["direction"]) == len(edge["motors"]) == 8
                    and all(type(s) is int and abs(s) <= 1 and (t is None) == (s == 0)
                            and (not s or type(t) is int and 1 <= t <= limit and t % 5 == 1)
                            for t, s in zip(edge["motors"], edge["direction"], strict=True))
                    and hits.get("numeric") == min((t for t in edge["motors"] if t is not None), default=None)
                    and edge["delivered"] is contrast.delivered(hits, limit),
                    "Changed first difference or clock")
    for s in specs:
        r = details[s["declaration"]["cell_id"]]
        require(r["body"] == s["body"] and r["decisions"] == s["decisions"] and r["steps"] == 5*s["decisions"]
                and r["arm"] == s["arm"] and r["repeat"] is s["repeat"]
                and r["eligible"] is (not r["failure_codes"]), "CPU role or horizon mismatch")
        if trial is LANDING:
            from creature_cpu_landing_grade import validate_landing
            validate_landing(r, s)
        elif trial is IMPACT:
            from creature_cpu_impact_grade import validate_drop
            validate_drop(r, s)
        elif trial in (TURN, FOLD, SIDE):
            from creature_prepared_cpu_grade import validate_turn
            validate_turn(r, s)
        elif trial in (SEEK, STOP):
            require(r["candidate_index"] == s["index"] and (r["sign"], r["inward"]) == (s["sign"], s["inward"])
                    and type(r["violations"]) is int and 0 <= r["violations"] <= r["steps"]
                    and 0 <= r["terminal"] <= r["longest"] <= r["steps"]
                    and r["eligible"] is (not r["violations"] and r["terminal"] >= 300)
                    and r["acquired"] is standing.acquired(
                        dict(r, candidate_index=4) if trial is STOP and s["index"] == 5 else r),
                    "Wrong duration outcome")
        else:
            require((r["condition"], r["start"]) == (s["condition"], s["start"])
                    and r["profile_id"] == s["declaration"]["profile"]["id"]
                    and r["reaction_samples"] == r["steps"] and r["eligible"] is (r["first_miss"] is None),
                    "Wrong walking outcome")


def duration_edge(group, details, ref):
    a, b = (details[group["ids"][k]] for k in (ref, 4))
    edge = group["edges"][f"{ref}:4"]
    first = edge["first"]
    if ref == 1:
        return bool(edge["delivered"] and a["seek_release"] == 72 and b["seek_release"] > 72
                    and first.get("command") == first.get("numeric") == 361)
    return edge["delivered"]


def pulse(group, details, arm):
    row = details[group["ids"][arm]]
    knee = [contrast.clock(group, ref, arm, 7) for ref in (0, 1)]
    ok = row["delivered"] and all(walking.phase.evidence_first(x, 0, -1) for x in knee)
    ok &= all(group["edges"][f"{ref}:{arm}"]["delivered"] for ref in (0, 1))
    if arm in (3, 4):
        return bool(ok)
    opposite = 11 - arm
    hip = row["hip"]
    ok &= (hip["started"] and hip["all_resolved"] and hip["returned"]
           and hip["first_tick"] == details[group["ids"][opposite]]["hip"]["first_tick"])
    for ref in (3, 4, opposite):
        edge = group["edges"]["%d:%d" % tuple(sorted((ref, arm)))]
        ok &= edge["delivered"] and walking.clock_ok(contrast.clock(group, ref, arm, 6),
                                                     hip["first_tick"], -1 if arm == 5 else 1)
    return bool(ok)


def coverage(trial, groups, details, pairs):
    require(len(groups) == 2 and len(pairs) == (2 if trial is SEEK else 4)
            and all(p["grade_equal"] and not p["first"] for p in pairs), "Nonidentical pilot replicas")
    clocks = []
    for group in groups:
        rows = [details[k] for k in group["ids"]]
        if trial is SEEK:
            require([r["seek_release"] for r in rows] == [None, 72, None, None, 104, 104]
                    and rows[3]["brake_steps"] == 12 and 0 < rows[2]["release"] <= 72
                    and 12 < rows[3]["release"] <= 72 and rows[0]["nonzero"] == 0
                    and all(r["nonzero"] for r in rows[1:])
                    and all(duration_edge(group, details, k) for k in range(4)), "CPU duration not delivered")
            clocks.append(group["edges"]["1:4"]["first"]["numeric"])
        else:
            require(rows[2]["provider_absent"] == 108 and rows[2]["fallback"] == {"provider_absent": 108}
                    and all(row["fallback"] == {"none": 108} for k, row in enumerate(rows) if k != 2)
                    and all(pulse(group, details, k) for k in (3, 4, 5, 6)), "CPU gait not delivered")
            clocks.append(rows[5]["hip"]["first_tick"])
    return dict(complete=True, repeat_pairs=len(pairs), changes=clocks, worlds=trial.counts[0],
                endpoint_authority=False, release_authority=False)


def duration(groups, details):
    # Reorder by body before testing the four sign-rate cells for each body.
    ordered = sorted(groups, key=lambda g: (g["case"][0], -g["case"][1], not g["case"][2]))
    data = [[details[z["ids"][k]] for z in ordered] for k in range(5)]
    flags = [[r["acquired"] for r in rows] for rows in data]
    whole = [[all(row[i:i+4]) for i in (0, 4, 8)] for row in flags]
    tests = []
    for k in range(4):
        delivery = [duration_edge(z, details, k) for z in ordered]
        delta = [int(a) - int(b) for a, b in zip(whole[4], whole[k], strict=True)]
        loss = [i for i in range(12) if data[k][i]["eligible"] and not data[4][i]["eligible"]]
        unsafe = [i for i in range(12) if data[4][i]["violations"]]
        tests.append(dict(reference=k, target_first=delivery, body_changes=delta, losses=loss, crossings=unsafe,
                          priority=delta.count(1) >= 2 and -1 not in delta and not loss and not unsafe and all(delivery)))
    return dict(records=tests, starts=[g["case"] for g in ordered], counts=list(map(sum, flags)), acquisition=flags,
                whole_bodies=whole, priority=all(v["priority"] for v in tests),
                terminal_eligible=[sum(r["eligible"] for r in rows) for rows in data],
                crossings=[sum(r["violations"] > 0 for r in rows) for rows in data],
                recovery_established=False, release_authority=False)


def gait_result(groups, details):
    by_key = {}
    for group in groups:
        for k, cell in enumerate(group["ids"]):
            d = details[cell]
            require(cell.startswith("cpu_arrival_"), "CPU walking role lost")
            # Re-use the original endpoint rule under its exact per-arm assignment.
            row = dict(d, cell_id=cell.removeprefix("cpu_"), cpu_cell_id=cell)
            if k >= 3:
                row["first_differences"] = {walking.PROFILES[j]: contrast.clock(group, j, k, 7) for j in (0, 1)}
                if k >= 5:
                    row["hip_differences"] = {walking.PROFILES[j]: contrast.clock(group, j, k, 6)
                                              for j in (3, 4, 11-k)}
            by_key[cell] = row
    scored = walking.grade([by_key["cpu_" + m["cell_id"]] for m in walking.panel(False)[2]])
    for k in (3, 4, 5, 6):
        action = scored["profiles"][walking.PROFILES[k]]
        history = [pulse(g, details, k) for g in groups if g["case"][0] in (2, 4) and g["case"][1] == 1]
        require(len(history) == 4, "Missing primary walking comparison")
        action["matched_delivery"] = history
        action["original_delivery"] = action["delivery"]
        for field in ("delivery", "priority", "mechanism"):
            action[field] &= all(history)
    return scored


def resolve(trial, route, specs, details, groups):
    validate(trial, route, specs, groups, details)
    pairs = repetitions(trial, route, groups, details)
    if trial is LANDING:
        from creature_cpu_landing_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if trial is IMPACT:
        from creature_cpu_impact_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if trial is SIDE:
        from creature_cpu_side_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if trial is FOLD:
        from creature_cpu_fold_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if trial is STOP:
        from creature_cpu_stopping_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if trial is TURN:
        from creature_prepared_cpu_grade import decision
        return (pairs, *decision(route, details, groups, pairs))
    if route:
        return pairs, coverage(trial, groups, details, pairs), None
    result = duration(groups, details) if trial is SEEK else gait_result(groups, details)
    return pairs, None, result


def check_result(result, route, trial):
    specs = trial.schedule(route)
    trial.validate_report(specs, result["decisions"]["reports"])
    expected = resolve(trial, route, specs, result["details"], result["timing"])
    require(equal(expected, [result["pairs"], result["coverage"], result["comparison"]]),
            "CPU decision disagreement")
