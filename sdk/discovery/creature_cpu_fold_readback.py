"""Independent placement, loaded support and finite standing table for the CPU fold panel."""

import itertools
import math

from check_creature_point_history import D, load, require


def roles(route):
    require(type(route) is bool)
    plan = load(D / "creature_prepared_turn_prepared_inward_v1.json")["righting_spec"]
    require(plan == load(D / "creature_prepared_turn_prepared_outward_v1.json")["righting_spec"])
    profile = plan["profiles"][3]
    require(profile["id"] == "brief_brake_then_spread")
    rows = []
    for i in range(14 if route else 60):
        case, ordinal = divmod(i, 7 if route else 5)
        body = 1 if route else case // 2 % 3
        sign = -1 if case % 2 else 1
        inward = case == 1 if route else case < 6
        key = f"cpu_fold_{body}_{int(inward)}_{int(sign < 0)}_{ordinal}"
        declaration = dict(descriptor=plan["descriptors"][body], cell_id=key,
                           motor_effectiveness=[1]*8, profile=profile)
        rows.append(dict(body=body, repeat=ordinal > 4, trial="fold", sign=sign,
                         index=3, inward=inward, arm=profile["id"], declaration=declaration,
                         placement=(0, 1, 2, 3, 4, 1, 4)[ordinal], decisions=74 if route else 1440))
    return rows


def columns(role):
    index = role["placement"]
    require(type(index) is int and 0 <= index < 5 and type(role["sign"]) is int and role["sign"] in (-1, 1))
    upper = (0., 1.44, 1.26, 1.44, 1.26)[index]
    lower = .36 if index in (3, 4) else 0.
    out = [0.]*8
    front = 2 if role["sign"] > 0 else 0
    for offset, value in enumerate((upper, lower)):
        if value:
            out[front + offset] = value
            out[front + offset + 4] = -value
    return out


def note(memory, sample, bearing):
    step = sample["step"]
    if step == 1:
        memory["center_at_start"] = sample["center_of_mass"][-1]
    if step in range(331, 361):
        memory.setdefault("late", []).append((step, set(bearing)))
    if step == 360:
        x = sample["qpos"][4]
        y = sample["qpos"][5]
        memory["deadline_state"] = [sample["center_of_mass"][-1], 1.0 - 2.0*(x*x + y*y),
                                    sample["qvel"][3]*memory["role"]["sign"]]


def fold_features(memory):
    samples = memory["late"]
    require([n for n, _ in samples] == list(range(331, 361)))
    return dict(placement=memory["role"]["placement"], initial_com_z=memory["center_at_start"],
                deadline=memory["deadline_state"], loaded=sum(any(i in g for i in (3, 5, 7, 9))
                for _, g in samples), torso_loaded=sum(1 in g for _, g in samples))


def verdict(route, rows, groups, pairs):
    table = {}
    require(len(groups) == (2 if route else 12) and len(rows) == (14 if route else 60))
    for g in groups:
        key = tuple(g["case"])
        require(key not in table)
        track = [rows[k] for k in g["ids"]]
        table[key] = track
        require([r["placement"] for r in track] == list(range(5)) + ([1, 4] if route else []))
        for i, row in enumerate(track):
            require((row["body"], row["sign"], row["inward"]) == key)
            require(all(type(row[k]) is int and row[k] in range(31) for k in ("loaded", "torso_loaded")))
            require(all(type(row[k]) is int and 0 <= row[k] <= row["steps"]
                        for k in ("terminal", "longest", "violations")) and type(row["placement"]) is int)
            require(row["longest"] >= row["terminal"])
            expected = ["terminal"] if row["terminal"] < 300 else []
            if row["violations"]:
                expected.append("joint")
            require(row["failure_codes"] == expected)
            values = list(row["deadline"]) + [row["initial_com_z"]]
            require(len(values) == 4 and all(type(x) in (float, int) and math.isfinite(x) for x in values))
            require(row["brake"] == 12 and row["first"]["control"] == 61 and 12 <= row["release"] <= 72
                    and row["repeat"] is (i > 4) and row["candidate_index"] == 3)
            require(row["eligible"] is (row["terminal"] >= 300 and row["violations"] == 0))
            for j in range(i):
                event = g["edges"][f"{j}:{i}"]
                trace = event["first"]
                if row["placement"] == track[j]["placement"]:
                    require(trace == {})
                else:
                    require(all(trace[k] == 1 for k in ("prepared", "state", "observation"))
                            and not event["delivered"] and trace.get("numeric", 999) > 60)
    if route:
        require(set(table) == {(1, -1, True), (1, 1, False)} and len(pairs) == 4)
        require(all(p["first"] == {} and p["grade_equal"] is True for p in pairs))
        return dict(complete=True, cases=len(table), placements=5, repeat_pairs=len(pairs),
                    release_authority=False, endpoint_authority=False), None
    order = sorted(table)
    require(not pairs and order == list(itertools.product(range(3), (-1, 1), (False, True))))
    hits, unsafe, whole = [], [], []
    for p in range(5):
        cohort = [table[c][p] for c in order]
        wins = [i for i, r in enumerate(cohort) if not r["failure_codes"]]
        require(wins == [i for i, r in enumerate(cohort) if r["eligible"]])
        hits.append(wins)
        unsafe.append([i for i, r in enumerate(cohort) if r["violations"] > 0])
        whole.append([b for b in range(3) if sum(order[i][0] == b for i in wins) == 4])
    changes = []
    for a, b in sorted(itertools.combinations(range(5), 2), key=lambda v: (v[1], v[0])):
        changes.append(dict(control=a, candidate=b, gains=[i for i in hits[b] if i not in hits[a]],
                            losses=[i for i in hits[a] if i not in hits[b]]))
    lost = sorted({i for x in changes if x["candidate"] == 4 for i in x["losses"]})
    gained = [b for b in whole[4] if b not in whole[2]]
    veto = bool(unsafe[4] or lost or len(hits[4]) < 10 or len(gained) < 2)
    return None, dict(cases=list(map(list, order)), eligible=hits, crossings=unsafe, whole=whole,
                      pairs=changes, complete_gains=gained, lost=lost, priority=not veto,
                      all_twelve=len(whole[4]) == 3, controller_advantage=False,
                      recovery_established=False, release_authority=False)
