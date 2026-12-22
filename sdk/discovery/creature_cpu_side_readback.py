"""Independent exposure, geometry and decision tables for the side-lying comparison."""

import itertools
import math

from check_creature_point_history import D, load, require


def roles(route):
    require(type(route) is bool)
    source = load(D / "creature_prepared_turn_prepared_inward_v1.json")["righting_spec"]
    require(source == load(D / "creature_prepared_turn_prepared_outward_v1.json")["righting_spec"])
    profile = source["profiles"][3]
    require(profile["id"] == "brief_brake_then_spread")
    rows = []
    for n in range(16 if route else 48):
        panel, within = divmod(n, 8 if route else 24)
        group, order = divmod(within, 4 if route else 2)
        subject = 1 if route else group // 4
        negative = int(group == 1) if route else (group // 2) % 2
        toward = bool(negative) if route else group % 2 == 0
        name = f"cpu_side_{panel}_{subject}_{negative}_{int(toward)}_{order}"
        declaration = dict(cell_id=name, profile=profile, descriptor=source["descriptors"][subject],
                           motor_effectiveness=[1]*8)
        rows.append(dict(declaration=declaration, index=3, trial="side", body=subject,
                         sign=1-2*negative, inward=toward, arm=profile["id"], repeat=order > 1,
                         tilt=panel, placement=order & 1, decisions=74 if route else 1440))
    return rows


def placed(role):
    k, t, sign = role["placement"], role["tilt"], role["sign"]
    require(type(k) is type(t) is type(sign) is int and type(role["inward"]) is bool)
    require(sign in (1, -1) and k in range(2) and t in range(2))
    angle = sign * (math.radians(90) if t else 1.45)
    q = [0.]*8
    start = 0 if sign < 0 else 2
    q[start] = 1.44
    q[start+4] = -1.44
    if k:
        q[start+1], q[start+5] = .36, -.36
    return angle, q


def verdict(route, rows, groups, pairs):
    table = {}
    require(type(route) is bool and len(groups) == (4 if route else 24)
            and len(rows) == (16 if route else 48))
    seen = set()
    for g in groups:
        key = tuple(g["case"])
        require(len(key) == 4 and type(key[2]) is bool and all(type(key[k]) is int for k in (0, 1, 3))
                and key not in table and len(g["ids"]) == (4 if route else 2))
        track = []
        for i, name in enumerate(g["ids"]):
            require(name not in seen)
            seen.add(name)
            row = rows[name]
            require(row["cell_id"] == name and type(row["body"]) is type(row["sign"]) is int
                    and type(row["inward"]) is bool and type(row["release"]) is type(row["brake"]) is int)
            require((row["body"], row["sign"], row["inward"], row["tilt"]) == key)
            require(row["placement"] == i % 2 and row["repeat"] is (i >= 2)
                    and type(row["placement"]) is type(row["tilt"]) is int)
            require(row["brake"] == 12 and row["first"]["control"] == 61
                    and 12 <= row["release"] <= 72 and row["candidate_index"] == 3)
            require(all(type(row[k]) is int and row[k] in range(31) for k in ("loaded", "torso_loaded")))
            require(all(type(row[k]) is int and 0 <= row[k] <= row["steps"]
                        for k in ("terminal", "longest", "violations")) and row["terminal"] <= row["longest"])
            sample = [row["initial_com_z"], *row["deadline"]]
            require(len(sample) == 4 and all(type(x) in (int, float) and math.isfinite(x) for x in sample))
            miss = ["terminal"] if row["terminal"] < 300 else []
            if row["violations"]:
                miss.append("joint")
            require(row["failure_codes"] == miss and row["eligible"] is (not miss))
            for j, prior in enumerate(track):
                edge = g["edges"][f"{j}:{i}"]
                first = edge["first"]
                if prior["placement"] == row["placement"]:
                    require(first == {})
                else:
                    require(not edge["delivered"] and first.get("numeric", 61) > 60
                            and all(first.get(k) == 1 for k in ("observation", "state", "prepared")))
            track.append(row)
        table[key] = track
    require(seen == set(rows))
    if route:
        require(set(table) == {(1, -1, True, 0), (1, -1, True, 1), (1, 1, False, 0), (1, 1, False, 1)})
        expected = []
        for g in groups:
            a, b, c, d = g["ids"]
            expected.extend([(a, c), (b, d)])
        require(expected == [(p["left"], p["right"]) for p in pairs])
        require(len(pairs) == 8 and all(p["first"] == {} and p["grade_equal"] is True for p in pairs))
        return dict(complete=True, cases=len(table), repeat_pairs=len(pairs), placements=2, tilts=2,
                    release_authority=False, endpoint_authority=False), None

    keys = list(itertools.product(range(3), (-1, 1), (False, True)))
    require(not pairs and set(table) == {(*k, t) for k in keys for t in (0, 1)})
    clean = True
    panels = []
    for t in (0, 1):
        starts = [table[(*k, t)] for k in keys]
        eligible, unsafe, complete = [], [], []
        for i in (0, 1):
            passed = [s[i]["terminal"] >= 300 and s[i]["violations"] == 0 for s in starts]
            eligible.append([n for n in range(12) if passed[n]])
            unsafe.append([n for n, s in enumerate(starts) if s[i]["violations"]])
            complete.append([k for k in range(3) if all(passed[4*k:4*k+4])])
        gains = [n for n, (u, v) in enumerate(starts) if v["eligible"] and not u["eligible"]]
        losses = [n for n, (u, v) in enumerate(starts) if u["eligible"] and not v["eligible"]]
        clean &= not losses and not unsafe[1]
        panels.append(dict(cases=[list(k) for k in keys], eligible=eligible, crossings=unsafe,
                           whole=complete, gains=gains, losses=losses,
                           complete_gains=[k for k in complete[1] if k not in complete[0]]))
    a, b = panels
    repeated = len(a["eligible"][1]) == 12 and [keys[i] for i in a["gains"]] == [(1, -1, False), (1, 1, False)]
    extended = len(b["complete_gains"]) > 1
    return None, dict(original=a, side=b, clean=clean, repeated=repeated, extended=extended,
                      priority=bool(clean and repeated and extended), controller_advantage=False,
                      recovery_established=False, release_authority=False)
