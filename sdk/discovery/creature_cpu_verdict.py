"""Rebuild the scientific decisions from the independently decoded cohorts."""

from itertools import product

from check_creature_point_history import require
from creature_cpu_readback import SEEK, ARMS


def duration_delivered(group, data, ref):
    edge = group["edges"][str(ref) + ":4"]
    if ref != 1:
        return edge["delivered"]
    items = group["ids"]
    return (edge["delivered"] and data[items[1]]["seek_release"] == 72
            and data[items[4]]["seek_release"] > 72
            and edge["first"].get("numeric") == 361 and edge["first"].get("command") == 361)


def durations(table, rows):
    keys = list(product(range(3), (1, -1), (True, False)))
    require(set(table) == set(keys))
    passes, entries, claims = [], [], []
    for k in range(5):
        flags = [rows[table[x]["ids"][k]]["approach"]["longest"] >= 5 for x in keys]
        passes.append(flags)
        entries.append([sum(flags[4*i:4*i+4]) == 4 for i in range(3)])
    faults = [[i for i, x in enumerate(keys) if rows[table[x]["ids"][k]]["violations"]] for k in range(5)]
    eligible = [{i for i, x in enumerate(keys) if rows[table[x]["ids"][k]]["eligible"]} for k in range(5)]
    for r in range(4):
        matches = [duration_delivered(table[x], rows, r) for x in keys]
        lost = sorted(eligible[r] - eligible[4])
        changes = [int(entries[4][i]) - int(entries[r][i]) for i in range(3)]
        good = sum(v > 0 for v in changes) >= 2 and min(changes) >= 0 and not lost and not faults[4] and all(matches)
        claims.append(dict(reference=r, target_first=matches, body_changes=changes, losses=lost,
                           crossings=faults[4], priority=good))
    return dict(starts=list(map(list, keys)), whole_bodies=entries, counts=[row.count(True) for row in passes],
                acquisition=passes, records=claims, terminal_eligible=list(map(len, eligible)),
                crossings=list(map(len, faults)), priority=all(v["priority"] for v in claims),
                recovery_established=False, release_authority=False)


def exposure(panel, data, arm):
    records = [data[k] for k in panel["ids"]]
    row = records[arm]
    ok = row["delivered"]
    edges = [panel["edges"][f"{i}:{arm}"] for i in (0, 1)]
    for edge in edges:
        t = edge["motors"][7]
        obs = edge["first"]
        ok &= bool(t and t <= 300 and t % 5 == 1 and t == obs.get("control")
                   and edge["direction"][7] < 0 and min(obs.get(x, 1441) for x in ("other7", "prepared")) > t
                   and min(obs.get(x, 1441) for x in ("state", "feet", "force")) >= t)
    if arm >= 5:
        hip = row["hip"]
        opposite = 6 if arm == 5 else 5
        at = hip["first_tick"]
        ok &= (at is not None and at == records[opposite]["hip"]["first_tick"]
               and hip["started"] and hip["all_resolved"] and hip["returned"])
        for peer in (3, 4, opposite):
            a, b = sorted((peer, arm))
            edge = panel["edges"][f"{a}:{b}"]
            edges.append(edge)
            observed = edge["first"]
            moment = edge["motors"][6]
            direction = edge["direction"][6] * (1 if arm > peer else -1)
            ok &= bool(at is not None and moment == 5*at+1 == observed.get("control")
                       and direction == (-1 if arm == 5 else 1)
                       and min(observed.get(x, 1441) for x in ("other6", "prepared")) > moment
                       and min(observed.get(x, 1441) for x in ("state", "feet", "force")) >= moment)
    return bool(ok), bool(ok and all(edge["delivered"] for edge in edges))


def effect(rows, arm):
    baseline = [rows[i] for i in (0, 1, 3, 4)]
    selected = rows[arm]
    outcome = dict(clean=selected["transfer"]["clean"])
    for key in ("load_run", "load_solves", "rear_ns"):
        other = [v["transfer"][key] for v in baseline]
        improvement = selected["transfer"][key] - max(*other, rows[11-arm]["transfer"][key])
        error = max(abs(other[i+1] - other[i]) for i in (0, 2))
        outcome[key] = dict(margin=improvement, spread=error, improves=improvement > error)
    steps = [(v["first_miss"] or {"step": 1441})["step"] for v in [selected] + baseline]
    outcome["no_earlier_miss"] = steps[0] >= max(steps[1:])
    outcome["improves"] = (outcome["clean"] and outcome["no_earlier_miss"]
                           and all(outcome[k]["improves"] for k in ("load_run", "load_solves", "rear_ns")))
    return outcome


def walking(table, data):
    bodies = [2, 4, 19]
    cohort = list(product(bodies, range(2), range(2)))
    require(set(table) == set(cohort))
    lookup = {x: [data[cell] for cell in table[x]["ids"]] for x in cohort}
    passing = {name: [[], []] for name in ARMS}
    swapped = {}
    cases = []
    for i, name in enumerate(ARMS):
        served = set()
        for b, p in product(bodies, range(2)):
            if all(lookup[b, p, side][i]["eligible"] for side in range(2)):
                passing[name][p].append(b)
                served.add((b, p))
        cases.append(served)
        if i in (0, 3):
            swapped[name] = [list(x) for x in cohort if lookup[x][i]["eligible"] != lookup[x][i+1]["eligible"]]
    results, again = {}, []
    for i, name in enumerate(ARMS[3:], 3):
        hip = i in (5, 6)
        references = set.union(*cases[:5 if hip else 3])
        gains = [b for b in (2, 4) if (b, 1) not in references and {(b, 0), (b, 1)} <= cases[i]]
        losses = [list(q) for q in sorted(references - cases[i])]
        again.extend(dict(arm=name, body=b) for b in gains)
        details, delivered = [], []
        for key in cohort[:8]:
            b, power, start = key
            if power == 0:
                continue
            first, full = exposure(table[key], data, i)
            delivered.append(full)
            row = dict(body=b, start=start, active=first)
            if hip:
                row.update(effect(lookup[key], i))
            details.append(row)
        clean = not losses and not any(swapped.values()) and all(delivered)
        results[name] = dict(gains=gains, losses=losses, delivery=all(delivered), matched_delivery=delivered,
                             original_delivery=all(x["active"] for x in details), transfer=details,
                             priority=bool(clean and gains),
                             mechanism=bool(clean and hip and all(x["improves"] for x in details)))
    return dict(passing=passing, swaps=swapped, profiles=results, requires_confirmation=again,
                selection_benefit=False, adoption=False, confirmed_gain=False,
                physical_acceptance_authority=False, release_authority=False)


def verdict(study, route, rows, groups, duplicates):
    table = {tuple(x["case"]): x for x in groups}
    require(len(table) == len(groups))
    duration = study is SEEK
    if not route:
        return None, (durations if duration else walking)(table, rows)
    require(len(groups) == 2 and all(not r["first"] and r["grade_equal"] for r in duplicates))
    changes = []
    for bank in groups:
        series = [rows[k] for k in bank["ids"]]
        if duration:
            require(len(duplicates) == 2 and all(duration_delivered(bank, rows, k) for k in range(4))
                    and [series[k]["seek_release"] for k in (1, 4, 5)] == [72, 104, 104]
                    and 0 < series[2]["release"] <= 72 and series[3]["brake_steps"] == 12
                    and 12 < series[3]["release"] <= 72 and not series[0]["nonzero"]
                    and all(item["nonzero"] for item in series[1:]))
            changes.append(361)
        else:
            require(len(duplicates) == 4
                    and all(item["fallback"] == {("provider_absent" if i == 2 else "none"): 108}
                            for i, item in enumerate(series))
                    and all(exposure(bank, rows, k)[1] for k in range(3, 7)))
            changes.append(series[5]["hip"]["first_tick"])
    return dict(complete=True, endpoint_authority=False, release_authority=False, repeat_pairs=len(duplicates),
                changes=changes, worlds=len(rows)), None
