"""Direct reconstruction of prepared launch, motor choices, foot gaps and body outcomes."""

import math

from check_creature_point_history import D, require, load, encode

TARGETS = ("turn_extension", "fixed_extension_66", "spread_then_extend", "brief_brake_then_spread")


def roles(route):
    template = load(D / "creature_prepared_turn_prepared_outward_v1.json")["righting_spec"]
    require(template == load(D / "creature_prepared_turn_prepared_inward_v1.json")["righting_spec"])
    require(tuple(p["id"] for p in template["profiles"]) == TARGETS)
    rows = []
    for i in range(10 if route else 48):
        g, slot = divmod(i, 5 if route else 4)
        k = 3 if slot == 4 else slot
        body = 1 if route else (g//2) % 3
        toward = g == 1 if route else g < 6
        name = f"cpu_prepared_{body}_{int(toward)}_{g % 2}_{slot}"
        decl = dict(cell_id=name, descriptor=template["descriptors"][body], profile=template["profiles"][k],
                    motor_effectiveness=[1]*8)
        rows.append(dict(trial="prepared_release", body=body, arm=TARGETS[k], index=k, inward=toward,
                         sign=1-2*(g % 2), repeat=slot == 4, declaration=decl, decisions=74 if route else 1440))
    return rows


def motor(cmd, role, t, prev, m, c, q):
    k = role["index"]
    r = cmd["resolution"]
    base = c["compiled"]["morphology"]["morphology_spec"]
    require(encode(r["previous_canonical_velocities_rad_s"]) == encode(prev) and cmd["binding"]["candidate_id"] == TARGETS[k])
    xyzw = cmd["request"]["state"]["base_pose_world"]["orientation_xyzw"]
    norm = math.fsum(xyzw[i]**2 for i in "xyzw")
    require(abs(norm-1.) <= 1.e-10)
    up = 1 - 2 * (xyzw["x"]**2 + xyzw["z"]**2)/norm
    require(abs(up-r["observed_up_dot"]) < 1.e-12 and (r["observed_up_dot"] >= .9) == (up >= .9)
            and abs(up-(1-2*(q[4]**2+q[5]**2))) < 2.e-10)
    past = m.setdefault("prior_up", [])
    if "released" in m:
        reason = "latched"
    elif up >= .9 and q[2] >= .6*c["compiled"]["geometry"]["initial_torso_center_y_m"]:
        reason = "upright"
    elif t >= 72:
        reason = "deadline"
    elif k == 1 and t == 66:
        reason = "fixed"
    elif k == 0 and t >= 14 and past[-2] < past[-1] >= up:
        reason = "turn"
    else:
        reason = None
    if k < 2:
        require(r["turn"] == dict(tick=t, reason=reason, prior=past[-2:], dot=up))
    else:
        require("turn" not in r)
    past.append(up)
    if reason and reason != "latched":
        m["released"] = (t, reason)
    brake = k != 2 and t < 12 and reason is None
    require(r["spread_release"] is bool(reason) and (r["phase"] == "initial_brake") is brake
            and (r["phase"] == "extension") == bool(reason)
            and r["mode"] == ("zero_velocity_brake" if brake else "rock"))
    require("brief_brake" not in r if k == 2 else r["brief_brake"] is brake)
    m["brake"] += int(brake)
    target = [0.]*8
    if not brake and reason is None:
        target[::2] = [.75, .75, -.75, -.75]
    for scale, joint, motor, last, pos, order, delivered in zip(
        target, base["joints"], base["actuators"], prev, q[7:], r["ordered_commands"], cmd["native_targets"], strict=True
    ):
        a, b = joint["lower_limit_rad"], joint["upper_limit_rad"]
        dest = scale*(-a if scale < 0 else b)
        proposed = 0. if brake else 6.*(dest-pos)
        limit = min(motor["maximum_target_speed_rad_s"], 2.5)
        slewed = min(last+.1, max(last-.1, max(-limit, min(limit, proposed))))
        bounded = max(min(0., (a-pos)/(1/120)), min(max(0., (b-pos)/(1/120)), slewed))
        require(order["target_position_rad"] == dest and order["proposed_velocity_rad_s"] == proposed
                and order["canonical_velocity_rad_s"] == delivered == bounded)
    return cmd["native_targets"]


def interval(m, step, hit, bearing):
    if bearing:
        m["loads"] = m.get("loads", 0) + 1
    if 360 < step <= 720:
        m["count"] = m.get("count", 0) + 1
        if 1 in hit:
            m.setdefault("contacts_torso", []).append(step)
        if hit.isdisjoint({3, 5, 7, 9}):
            m.setdefault("missing", []).append(step)


def finish(m):
    s = m["role"]
    def first(g):
        return g[0] if g else None
    missed, touch = m.get("missing", []), m.get("contacts_torso", [])
    codes = (["terminal"] if m["dwell"] < 300 else []) + (["joint"] if m["cross"] else [])
    t, reason = m["released"]
    require(m["count"] == (10 if s["decisions"] == 74 else 360) and t <= 72)
    return dict(sign=s["sign"], inward=s["inward"], eligible=not codes, failure_codes=codes,
                release=t, reason=reason, candidate_index=s["index"], brake=m["brake"], window=m["count"],
                gaps=len(missed), first_gap=first(missed), torsos=len(touch), first_torso=first(touch),
                positive_loads=m.get("loads", 0))


def admitted(pair):
    changes = pair["first"]
    onset = changes.get("numeric")
    return not changes or bool(onset and onset == changes.get("request") == changes.get("control")
                               and (onset-1) % 5 == 0 and min(changes.values()) == onset
                               and all(changes.get(k, onset+1) > onset for k in ("prepared", "observation", "warm")))


def pilot(rows, banks, copies):
    require(len(copies) == len(banks) == 2 and all(x["grade_equal"] and not x["first"] for x in copies))
    rates, why = [], []
    for g, bank in enumerate(banks):
        require(bank["case"] == [1, 1-2*g, bool(g)] and len(bank["ids"]) == 5 and len(bank["edges"]) == 10)
        cells = [rows[z] for z in bank["ids"]]
        for n, v in enumerate(cells):
            require(v["brake"] == (0 if n == 2 else 12) and v["steps"] == 370 and v["decisions"] == 74
                    and 12 < v["release"] <= 72 and v["positive_loads"] and v["nonzero"])
        require(all(admitted(pair) for pair in bank["edges"].values()))
        rates.append([v["release"] for v in cells[:4]])
        why.append([v["reason"] for v in cells[:4]])
    require(why[0][:2] == ["turn", "fixed"] and rates[0][1] == 66 and rates[0][3] == 72
            and why[1][0] in ("upright", "deadline"))
    for arm in (0, 1):
        step = banks[0]["edges"][f"{arm}:3"]["first"].get("numeric", 0)
        require(5*rates[0][arm] < step <= 360)
    return dict(complete=True, worlds=10, repeat_pairs=2, decisions=740, samples=3700,
                releases=rates, reasons=why, endpoint_authority=False, release_authority=False)


def verdict(route, rows, groups, pairs):
    if route:
        return pilot(rows, groups, pairs), None
    require(len(groups) == 12 and not pairs and len(rows) == 48)
    by_case = {tuple(g["case"]): g for g in groups}
    banks = [by_case[b, side, toward] for b in range(3) for side in (1, -1) for toward in (True, False)]
    arms = [[rows[b["ids"][k]] for b in banks] for k in range(4)]
    valid = []
    for arm, records in enumerate(arms):
        passed = set()
        for i, z in enumerate(records):
            require((z["body"], z["sign"], z["inward"], z["candidate_index"]) ==
                    (i//4, 1-2*((i//2) % 2), i % 2 == 0, arm))
            require(z["steps"] == 7200 and z["window"] == 360 and z["decisions"] == 1440)
            require(z["brake"] == (0 if arm == 2 else min(12, z["release"])))
            if z["terminal"] >= 300 and z["violations"] == 0:
                passed.add(i)
            require(z["eligible"] is (i in passed))
        valid.append(passed)
    whole = [[int(set(range(i, i+4)) <= v) for i in (0, 4, 8)] for v in valid]
    contrasts = {}
    for a, b in ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (3, 2)):
        usable = []
        for i, g in enumerate(banks):
            pair = g["edges"][f"{min(a,b)}:{max(a,b)}"]
            ok = admitted(pair) and all(k == 2 or arms[k][i]["brake"] == 12 for k in (a, b))
            if not pair["first"]:
                ok &= arms[a][i]["release"] == arms[b][i]["release"] and (i in valid[a]) == (i in valid[b])
            usable.append(ok)
        delta = [x-y for x, y in zip(whole[a], whole[b], strict=True)]
        lost = sorted(valid[b]-valid[a])
        crossed = [i for i, item in enumerate(arms[a]) if item["violations"]]
        contrasts[f"{a}:{b}"] = dict(arm=a, reference=b, delivered=usable, losses=lost,
                                     gains=sorted(valid[a]-valid[b]), crossings=crossed, body_changes=delta,
                                     terminal_lead=all(usable) and not crossed and not lost
                                     and min(delta) >= 0 and sum(delta) >= 2)
    changes = []
    for k in (0, 1):
        control = contrasts[f"{k}:3"]
        veto = bool(control["crossings"]) or not all(control["delivered"])
        losses, timed, saved, intact = [], [], [], []
        for i, (z, hold) in enumerate(zip(arms[k], arms[3], strict=True)):
            if z["body"] != 1 or z["inward"]:
                intact.append(i in valid[k] & valid[3])
                continue
            losses.append(hold["gaps"] > 0 and i not in valid[3])
            at = banks[i]["edges"][f"{k}:3"]["first"].get("numeric", 0)
            timed.append(z["reason"] == ("turn", "fixed")[k] and z["release"]*5 < at <= hold["release"]*5)
            saved.append(i in valid[k] and z["gaps"] + z["torsos"] == 0)
        require(len(intact) == 10 and len(losses) == 2)
        changes.append(dict(premise=losses, earlier=timed, saved=saved, preserved=intact, veto=veto,
                            supported=not veto and all(losses + timed + saved + intact)))
    dates = [x["release"] != y["release"] for x, y in zip(arms[0], arms[1], strict=True)]
    distinct = ["numeric" in b["edges"]["0:1"]["first"] for b in banks]
    merit = (changes[0]["supported"] and contrasts["0:1"]["terminal_lead"]
             and any(dates[i] and distinct[i] for i in valid[0]-valid[1]))
    return None, dict(records=contrasts, event=changes[0], fixed=changes[1],
                      distinct_release=dates, distinct_target=distinct, event_over_fixed=merit,
                      eligible=list(map(len, valid)), terminal_lead=all(contrasts["0:"+k]["terminal_lead"] for k in "123"),
                      worlds=48, starts_per_arm=12, training_data_authority=False,
                      physical_acceptance_authority=False, release_authority=False)
