"""Reconstruct the placement panel from the canonical skeleton and original constraints."""

import copy
import json
import math

from check_creature_point_history import D, body_hash, digest, encode, load, require, scan
import creature_rocking_readback as former

PLAN = D / "creature_braced_pitch_v1.json"
DESIGN = D / "creature_braced_pitch_design_v1.json"
expected = "4d2768202f74853d5abd5c42ba2c304a3c1d0e5f1634a4869e94c47ac8fc776e"
ORDER = ("neutral", "front", "rear", "both")
SUBJECTS = (0, 1, 3, 6)


def source_roles(route):
    require(type(route) is bool)
    originals = {(s["body"], s["sign"]): s for s in former.source_roles(route)
                 if s["timing"] == "counter" and s["start"] == "inverted" and not s["repeat"]}
    roles = []
    for n in range(18 if route else 32):
        body = 2 if route else SUBJECTS[n // 8]
        side = 1 if n % 2 == 0 else -1
        guard = route and n < 2
        slot = (n-2) % 8 if route else n % 8
        arm = "neutral" if guard else ORDER[(slot//2 + (0 if route else n//8)) % 4]
        start = ("upright", "upper")[n] if guard else "braced_" + arm
        repeat = route and n >= 10
        doc = copy.deepcopy(originals[body, side])
        label = arm + ("_again" if repeat else "")
        name = f"brace_{body}_{label}_{'p' if side == 1 else 'n'}_{start}"
        doc["declaration"]["cell_id"] = name
        doc.update(timing=arm, start=start, repeat=repeat, decisions=18 if guard else 480)
        roles.append(doc)
    require(body_hash(roles) == load(DESIGN)["input_digests"]["route" if route else "main"])
    return roles


def initial(body, spec, q):
    """Check the original five millimetres using all box and capsule supports."""
    name = spec["timing"]
    require(spec["start"] == "braced_" + name and name in ORDER and spec["sign"] in (-1, 1)
            and spec["declaration"]["cell_id"].startswith("brace_") and spec["decisions"] == 480)
    return release_energy(body, spec["sign"], name, q)


def release_energy(body, sign, name, q):
    require(type(sign) is int and sign in (-1, 1) and name in ORDER)
    angles = [0.] * 8
    if name in ("front", "both"):
        angles[:4] = [1.44, .9, 1.44, .9]
    if name in ("rear", "both"):
        angles[4:] = [-1.44, -.9, -1.44, -.9]
    return potential_energy(body, sign, q, angles)


def potential_energy(body, sign, q, angles):
    require(len(q) == 15 and len(angles) == 8 and q[7:] == angles and q[:2] == [0., 0.])
    roll = sign * (math.pi-.05)
    require(q[3:7] == [math.cos(roll/2), math.sin(roll/2), 0., 0.])
    r = body["morphology"]["morphology_spec"]
    segments = r["bodies"]
    require(len(segments) == 9 and len(r["joints"]) == 8)
    c, s = math.cos(roll), math.sin(roll)

    def project(v, a):
        return (v["x"]*math.sin(a) + v["y"]*math.cos(a))*c - v["z"]*s

    box = segments[0]["collision"]
    require(box["kind"] == "box" and segments[0]["body_id"] == "torso")
    lows = [-.5*(abs(c)*box["size_m"]["y"] + abs(s)*box["size_m"]["z"])]
    heights = [0.]
    axis = [0.]
    for i, joint in enumerate(r["joints"]):
        parent = i if i % 2 else 0
        seg = segments[i+1]
        end = ("front", "rear")[i//4]
        limb = ("left", "right")[i//2%2]
        link = ("upper", "distal")[i%2]
        require(seg["body_id"] == joint["child_body_id"] == f"{end}_{limb}_{link}"
                and joint["parent_body_id"] == segments[parent]["body_id"]
                and joint["lower_limit_rad"] < angles[i] < joint["upper_limit_rad"]
                and joint["axis_parent_unit"] == dict(x=0., y=0., z=1.))
        axis.append(axis[parent] + angles[i])
        z = heights[parent] + project(joint["anchor_parent_m"], axis[parent])
        z -= project(joint["anchor_child_m"], axis[-1])
        heights.append(z)
        item = seg["collision"]
        require(item["kind"] == "capsule")
        lows.append(z-abs(math.cos(axis[-1])*c)*item["length_m"]*.5-item["radius_m"])
    require(abs(q[2]+min(lows)-.005) <= 1.e-10)
    require(all(not any(p["center_of_mass_local_m"].values()) for p in segments))
    return 9.8*math.fsum((q[2]+z)*p["mass_kg"] for p, z in zip(segments, heights, strict=True))


def load_reading(path, role):
    reset = load(path / "metadata.json")["initial"]
    body = load(path / "creature.json")["compiled"]
    potential = initial(body, role, reset)
    return reconstruct(path, body, reset, potential)


def reconstruct(path, body, reset, potential):
    forces = {k: [] for k in ("front", "rear", "other", "torso")}
    part = [None, "torso", "other", "front", "other", "front", "other", "rear", "other", "rear"]
    cuts = []
    first = None
    with (path / "solves.jsonl").open("rb") as f:
        for i in range(600):
            read = json.loads(next(f))
            require(type(read["step"]) is int and read["step"] == i+1
                    and abs(read["time_s"]*600-i-1) <= 1e-7)
            if not i:
                require(read["before_qpos"] == reset and read["before_qvel"] == [0.]*14)
                mass = math.fsum(p["mass_kg"] for p in body["morphology"]["morphology_spec"]["bodies"])
                measured = 9.8*mass*read["center_of_mass"][2]
                require(abs(measured-potential) < 1e-8)
            loaded = set()
            require(len(read["reactions"]) == len(read["contacts"]))
            for j, hit in enumerate(read["contacts"]):
                force = read["reactions"][j]
                require(force["index"] == hit["native_index"] == j and hit["world"] == 0)
                start, n = force["address"], force["dim"]
                require(n in (1, 3, 4, 6) and (start == -1 or 0 <= start <= len(read["constraint"])-n))
                values = ([0.]*6 if start < 0 else read["constraint"][start:start+n]+[0.]*(6-n))
                require(force["wrench"] == values and len(hit["frame"]) == 9)
                a, b = hit["geom"]
                require(type(a) is type(b) is int and min(a, b) == 0 and 0 < a+b < 10)
                load_z = math.fsum(hit["frame"][2+3*h]*values[h] for h in range(3))
                require(math.isfinite(load_z))
                if a:
                    load_z *= -1
                if load_z > 0:
                    item = part[a+b]
                    forces[item].append(load_z)
                    loaded.add(item)
            if loaded and first is None:
                first = dict(parts=sorted(loaded), step=i+1)
            if i in (119, 599):
                a, b, c, d = read["qpos"][3:7]
                rise = (d*b-c*a)*2
                require(math.isfinite(rise) and abs(rise) <= 1.000000001)
                angle = math.degrees(math.asin(min(1., max(-1., rise))))
                impulse = {k: math.fsum(f)/600 for k, f in forces.items()}
                total = math.fsum(impulse.values())
                fractions = {k: v/total if total > 0 else 0. for k, v in impulse.items()}
                cuts.append(dict(impulse=impulse, total=total, share=fractions, at=i+1, first=first, pitch=angle))
    return dict(cell=path.name, energy=measured, height=reset[2], windows=cuts)


def displacement(front, shifted, same):
    for trial in (shifted, same):
        require(len(trial["initial"]) == 15 and len(trial["velocity"]) == 8
                and all(type(x) in (float, int) and math.isfinite(x)
                        for v in ("initial", "velocity") for x in trial[v]))
    require(shifted["initial"] == same["initial"])
    old, new = same["velocity"], shifted["velocity"]
    diff = [new[j]-old[j] for j in (4, 5, 6, 7)] if front else [old[j]-new[j] for j in (0, 1, 2, 3)]
    ok = all(q >= 0 for q in diff) and all(any(q > 0 for q in leg) for leg in (diff[:2], diff[2:]))
    return {"delta_rad_s": diff, "delivered": ok}


def verdict(rows, readings, specs, *, leverage=False, reversal=False):
    require(type(reversal) is type(leverage) is bool and not (leverage and reversal))
    order = ORDER + ("coupled_front", "coupled_rear") if leverage or reversal else ORDER
    candidates = ("coupled_front", "coupled_rear") if leverage else ("front", "rear")
    opening = {}
    if reversal:
        candidates = ("reverse_front", "reverse_rear")
        order = order + candidates
    grouped = {}
    failures = []
    for r, data, role in zip(rows, readings, specs, strict=True):
        require(r["cell"] == role["declaration"]["cell_id"] == data["cell"])
        k = r["body"], r["sign"]
        slot = grouped.setdefault(k, {})
        require(role["timing"] not in slot)
        slot[role["timing"]] = r, data["windows"][0]
        if reversal:
            opening[k, role["timing"]] = data["opening"]
        if r["nonconvergence"] or r["crossings"]:
            failures.append(r["cell"])
    require(len(rows) == (64 if reversal else 48 if leverage else 32) and set(grouped) == {(b, s) for b in SUBJECTS for s in (1, -1)})
    decisions = {}
    for arm in candidates:
        pair = "front" if arm in ("front", "coupled_front", "reverse_front") else "rear"
        cases, missed, pairs, dropped = [], [], [], []
        for b in SUBJECTS:
            loss = gain = 0
            for s in (1, -1):
                test = grouped[b, s]
                require(set(test) == set(order))
                outcome, sample = test[arm]
                neutral, control = test["neutral"]
                if any(r["eligible"] for r, w in test.values()) and not outcome["eligible"]:
                    missed.append([b, s])
                loss += int(neutral["peak"]-outcome["peak"] >= 5.-1e-8)
                branch = sample["pitch"] if pair == "front" else -sample["pitch"]
                gaps = {name: (branch-w["pitch"] if pair == "front" else branch+w["pitch"])
                        for name, (r, w) in test.items() if name != arm}
                rotations = [*gaps.values(), branch]
                turn = all(v > 5.00000001 for v in rotations)
                tie = any(abs(5.-v) <= 1e-8 for v in rotations)
                live = all(w["total"] > 0 for r, w in test.values())
                first = sample["first"] is not None and sample["first"]["parts"] == [pair]
                distal = sample["share"][pair]-control["share"][pair]
                unload = control["share"]["torso"]-sample["share"]["torso"]
                pressure = live and first and unload > 1.e-9 and distal > 1.e-9
                delivery = {}
                if reversal:
                    delivery = displacement(pair == "front", opening[(b, s), arm], opening[(b, s), "coupled_" + pair])
                passed = pressure and turn and (not reversal or delivery["delivered"])
                gain += int(passed)
                cases.append(dict(body=b, sign=s, complete=live, leading=first, distal=distal, unload=unload,
                                  load=pressure, turn=branch, delta=gaps, moved=turn, boundary=tie, both=passed, **delivery))
            if gain == 2:
                pairs.append(b)
            if loss == 2:
                dropped.append(b)
        decisions[arm] = dict(cases=cases, pairs=pairs, stand_losses=missed, lost_peaks=dropped,
                              priority=not failures and not missed and not dropped and len(pairs) >= 2)
    return dict(arms=decisions, vetoes=failures, paired_bodies=list(SUBJECTS),
                eligible=sum(int(x["eligible"]) for x in rows), recovery_established=False,
                release_authority=False, automatic_adoption=False)


def grade(root, route, report):
    return check_panel(root, route, report, source_roles(route), expected, ORDER, load_reading, leverage=False)


def check_panel(root, route, report, roles, design_sha, modes, read_window, *, leverage, reversal=False):
    require(type(reversal) is type(leverage) is bool and not (leverage and reversal))
    rows, clocks, repeats = [], [], []
    seen, feedback, models = {}, set(), {}
    counts = {"1": 0, "-1": 0, "feedback": 0, "withdrawal": 0, "upright": 0}
    claim = digest(root.parent / "consumed.json")
    for spec in roles:
        name = spec["declaration"]["cell_id"]
        path = root / name
        require(path.resolve(strict=True) == path and encode(load(path / "role.json")) == encode(spec))
        require(load(path / "world-claimed.json") == dict(cell=name, role_sha256=digest(path / "role.json"),
                                                        claim=claim, attempt_id=root.parent.name))
        details = report["details"][name]
        result, events, signature = scan(path, details, spec)
        require(models.setdefault(spec["body"], signature[0]) == signature[0])
        rows.append(result)
        if spec["start"] == "upright":
            require(route and "upright_stance" in events)
            counts["upright"] += 1
            continue
        if spec["start"] == "upper":
            require(route and "position_restoration" in events)
            counts["withdrawal"] += 1
            continue
        for skill, tick, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
            require(details["stages"][skill]["at"] == tick and details["stages"][skill]["solves"] == n
                    and details["boundaries"][skill]["first_solve"] == 5*tick+1)
        counts[str(spec["sign"])] += 1
        if "feedback" in events:
            counts["feedback"] += 1
            feedback.add(spec["timing"])
        reading = read_window(path, spec)
        clocks.append(reading)
        k = spec["body"], spec["sign"], spec["timing"]
        require(spec["repeat"] is (k in seen))
        if k not in seen:
            seen[k] = signature, name, reading
            continue
        old, original, earlier = seen[k]
        require(route and old == signature and dict(earlier, cell=name) == reading)
        with (root / original / "control.jsonl").open("rb") as a, (path / "control.jsonl").open("rb") as b:
            for p, q in zip(map(json.loads, a), map(json.loads, b), strict=True):
                for field in ("native_observation", "skill"):
                    require(encode(p[field]) == encode(q[field]))
                for field in ("resolution", "native_targets"):
                    require(encode(p["command"][field]) == encode(q["command"][field]))
        repeats.append(dict(reference=original, repeat=name, grade_equal=True, changed_eligibility=False, first={}))
    worker = dict(reports=rows, design_sha256=design_sha, route=route)
    require(encode(worker) == encode(load(root / "worker.json")) == encode(report["decisions"]))
    require(sorted(report["details"]) == sorted(v["cell"] for v in rows))
    require(report["pairs"] == repeats and encode(clocks) == encode(report["timing"]))
    if route:
        n = 16 if reversal else 12 if leverage else 8
        require(len(rows) == 2*n+2 and len(seen) == len(repeats) == n and len(clocks) == 2*n
                and counts["1"] == counts["-1"] == n and counts["upright"] == counts["withdrawal"] == 1
                and feedback == set(modes))
        if reversal:
            for direction in (-1, 1):
                for side in ("front", "rear"):
                    test = seen[2, direction, "reverse_"+side][2]["opening"]
                    ref = seen[2, direction, "coupled_"+side][2]["opening"]
                    require(displacement(side == "front", test, ref)["delivered"])
        coverage, comparison = dict(complete=True, counts=counts), None
    else:
        require(not repeats and len(seen) == (64 if reversal else 48 if leverage else 32))
        coverage, comparison = None, verdict(rows, clocks, roles, leverage=leverage, reversal=reversal)
    require(coverage == report["coverage"] and encode(comparison) == encode(report["comparison"]))
    return dict(worlds=len(rows), controls=sum(r["decisions"] for r in rows), steps=sum(r["steps"] for r in rows),
                timing=clocks, coverage=coverage, comparison=comparison, repeat_pairs=len(repeats),
                crossings=sum(r["crossings"] > 0 for r in rows), eligible=sum(r["eligible"] for r in rows),
                nonconvergence=sum(r["nonconvergence"] for r in rows), episodes=rows)
