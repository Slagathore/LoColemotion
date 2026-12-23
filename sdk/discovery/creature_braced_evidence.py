"""Completed-step load and pitch comparisons on measured CPU reactions."""

import collections
import json
import math

from creature_batch import require
from creature_control_points import BODIES, SIGNS, STEPS, signed

NAMES = ("neutral", "front", "rear", "both")
COUPLED = ("coupled_front", "coupled_rear")
REVERSALS = ("reverse_front", "reverse_rear")
GROUPS = ("torso", "front", "rear", "other")


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def category(i):
    require(type(i) is int and 1 <= i <= 9, "Unknown contact geometry")
    if i == 1:
        return "torso"
    if i in (3, 5):
        return "front"
    if i in (7, 9):
        return "rear"
    return "other"


def support(row):
    # The call follows complete per-solve validation by creature_point_history.
    # A reported contact alone does not establish support.
    for k, (h, r) in enumerate(zip(row["contacts"], row["reactions"], strict=True)):
        geom = h["geom"]
        require(len(geom) == 2 and geom.count(0) == 1 and all(type(v) is int for v in geom)
                and h["world"] == 0 and h["native_index"] == r["index"] == k, "Crossed support")
        part = category(max(geom))
        frame, local = h["frame"], r["wrench"]
        require(len(frame) == 9 and len(local) == 6 and all(map(finite, frame + local)),
                "Invalid support frame")
        upward = math.fsum(u*v for u, v in zip(frame[2::3], local[:3], strict=True))
        if geom[0] != 0:
            upward = -upward
        if upward > 0:
            yield part, upward


def pitch(q):
    require(len(q) == 15 and all(map(finite, q)) and abs(math.hypot(*q[3:7])-1.) <= 1e-10,
            "Invalid torso attitude")
    w, x, y, z = q[3:7]
    return math.degrees(math.asin(max(-1., min(1., 2.*(x*z-w*y)))))


def measure(path, spec):
    require(path.name == spec["declaration"]["cell_id"] and spec["start"] == "braced_" + spec["timing"]
            and spec["timing"] in NAMES and spec["decisions"] == STEPS, "Unknown preparation")
    return measure_signals(path)


def measure_signals(path):
    initial = json.loads((path / "metadata.json").read_bytes())["initial"]
    tree = json.loads((path / "creature.json").read_bytes())["compiled"]["morphology"]["morphology_spec"]
    mass = math.fsum(b["mass_kg"] for b in tree["bodies"])
    names = [p["body_id"] for p in tree["bodies"]]
    require(names == ["torso"] + [f"{end}_{side}_{seg}" for end in ("front", "rear")
            for side in ("left", "right") for seg in ("upper", "distal")], "Body order changed")
    first = None
    forces = {k: [] for k in GROUPS}
    results = []
    with (path / "solves.jsonl").open("rb") as lines:
        for index in range(1, 601):
            row = json.loads(next(lines))
            require(type(row["step"]) is int and row["step"] == index
                    and abs(row["time_s"]-index/600.) < 1.e-10, "Support window clock")
            if index == 1:
                require(initial == row["before_qpos"] and row["before_qvel"] == [0.]*14,
                        "Changed release velocity or pose")
                energy = 9.8 * mass * row["center_of_mass"][2]
                require(finite(energy), "Invalid starting energy")
            contacts = list(support(row))
            if first is None and contacts:
                first = dict(step=index, parts=sorted({k for k, _ in contacts}))
            for k, value in contacts:
                forces[k].append(value)
            if index in (120, 600):
                impulse = {k: math.fsum(v)/600. for k, v in forces.items()}
                total = math.fsum(impulse.values())
                shares = {k: (value/total if total else 0.) for k, value in impulse.items()}
                results.append(dict(at=index, pitch=pitch(row["qpos"]), impulse=impulse, share=shares,
                                    total=total, first=first))
    return dict(cell=path.name, height=initial[2], energy=energy, windows=results)


def verify(row, cell):
    require(row["cell"] == cell and finite(row["height"]) and row["height"] > 0 and finite(row["energy"])
            and [z["at"] for z in row["windows"]] == [120, 600], "Incomplete support reading")
    previous = None
    for w in row["windows"]:
        require(type(w["at"]) is int and finite(w["pitch"]) and abs(w["pitch"]) <= 90
                and set(w["share"]) == set(w["impulse"]) == set(GROUPS)
                and all(finite(n) and n >= 0 for n in w["impulse"].values())
                and finite(w["total"]) and w["total"] == math.fsum(w["impulse"].values()),
                "Invalid impulse or turn")
        total = w["total"]
        for key in GROUPS:
            require(w["share"][key] == (w["impulse"][key]/total if total else 0.)
                    and (previous is None or w["impulse"][key] >= previous["impulse"][key]),
                    "Support share or cumulative impulse drift")
        f = w["first"]
        require((f is None) == (total == 0), "Missing positive support")
        if f is not None:
            require(type(f["step"]) is int and 1 <= f["step"] <= w["at"]
                    and f["parts"] and f["parts"] == sorted(set(f["parts"]))
                    and all(g in GROUPS and w["impulse"][g] > 0 for g in f["parts"]),
                    "First-support clock or population")
        if previous:
            require(f == previous["first"] if previous["first"] else (f is None or f["step"] > 120),
                    "First support moved")
        previous = w


def arms_for(leverage, reversal):
    require(type(leverage) is type(reversal) is bool and not (leverage and reversal), "Mixed support screens")
    if reversal:
        return REVERSALS, NAMES + COUPLED + REVERSALS
    return (COUPLED, NAMES + COUPLED) if leverage else (("front", "rear"), NAMES)


def delivery(arm, table):
    """Only credit motion if changed velocities reached both opposite limbs."""
    require(arm in REVERSALS, "Unknown active opening")
    active, reference = table[arm], table[arm.replace("reverse_", "coupled_")]
    for start in (active, reference):
        require(len(start["initial"]) == 15 and len(start["velocity"]) == 8
                and all(finite(x) for x in start["initial"] + start["velocity"]), "Malformed first solve")
    require(active["initial"] == reference["initial"], "Changed preparation in delivery comparison")
    sign, lo = (1, 4) if arm == "reverse_front" else (-1, 0)
    shifts = [sign*(active["velocity"][i] - reference["velocity"][i]) for i in range(lo, lo+4)]
    changed = min(shifts) >= 0 and max(shifts[:2]) > 0 and max(shifts[2:]) > 0
    return dict(delta_rad_s=shifts, delivered=changed)


def coverage(rows, details, clocks, pairs, records, *, leverage=False, reversal=False):
    _, modes = arms_for(leverage, reversal)
    span = 2 * len(modes)
    require(len(records) == len(rows) == len(details) == 2 + 2*span
            and len(pairs) == span and len(clocks) == 2*span,
            "Incomplete placement pilot")
    seen = set()
    counts = collections.Counter()
    feedback = set()
    for spec, row in zip(records, rows, strict=True):
        name = spec["declaration"]["cell_id"]
        require(row["cell"] == name and name not in seen, "Pilot case order")
        seen.add(name)
        data = details[name]
        if spec["start"] in ("upper", "upright"):
            event = "withdrawal" if spec["start"] == "upper" else "upright"
            require(event in data["first"] and row["decisions"] == 18, "Missing protective control")
            counts[event] += 1
            continue
        require(row["decisions"] == STEPS, "Pilot horizon")
        for mode, at, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
            require(data["stages"][mode]["at"] == at and data["stages"][mode]["solves"] == n
                    and data["boundaries"][mode]["first_solve"] == 5*at+1, "Placement handoff")
        counts[str(spec["sign"])] += 1
        if "contact_feedback" in data["first"]:
            counts["feedback"] += 1
            feedback.add(spec["timing"])
    require(set(details) == seen and counts["withdrawal"] == counts["upright"] == 1
            and counts["1"] == counts["-1"] == span and feedback == set(modes), "Pilot exposure")
    for row, reading in zip(rows[2:], clocks, strict=True):
        verify(reading, row["cell"])
    for n, pair in enumerate(pairs):
        require(pair == dict(reference=rows[n+2]["cell"], repeat=rows[n+2+span]["cell"],
                             grade_equal=True, first={}, changed_eligibility=False), "Changed pilot repeat")
        require(clocks[n+span] == dict(clocks[n], cell=rows[n+2+span]["cell"]), "Repeat load drift")
    if reversal:
        first = {(r["sign"], r["timing"]): w["opening"]
                 for r, w in zip(records[2:2+span], clocks[:span], strict=True)}
        for side in SIGNS:
            table = {name: first[side, name] for name in modes}
            require(all(delivery(arm, table)["delivered"] for arm in REVERSALS), "Unexercised reversal")
    return dict(complete=True, counts=dict(counts))


def score(arm, table, *, leverage=False, reversal=False):
    candidates, modes = arms_for(leverage, reversal)
    require(arm in candidates and set(table) == set(modes), "Support arm")
    w, neutral = table[arm], table["neutral"]
    end = arm.removeprefix("coupled_").removeprefix("reverse_")
    direction = 1 if end == "front" else -1
    turn = direction*w["pitch"]
    delta = {k: turn-direction*o["pitch"] for k, o in table.items() if k != arm}
    complete = all(v["total"] > 0 for v in table.values())
    leading = bool(w["first"] and w["first"]["parts"] == [end])
    distal = w["share"][end]-neutral["share"][end]
    unload = neutral["share"]["torso"]-w["share"]["torso"]
    load = complete and leading and min(distal, unload) > 1e-9
    rotations = [turn, *delta.values()]
    moved = min(rotations) > 5. + 1e-8
    return dict(complete=complete, leading=leading, distal=distal, unload=unload,
                load=load, turn=turn, delta=delta, moved=moved, boundary=any(abs(x-5.) <= 1e-8 for x in rotations),
                both=load and moved)


def decide(rows, clocks, records, *, leverage=False, reversal=False):
    candidates, modes = arms_for(leverage, reversal)
    prefix = "reversal_" if reversal else "leverage_" if leverage else "braced_"
    require(len(records) == len(rows) == len(clocks) == len(BODIES)*len(SIGNS)*len(modes),
            "Main support coverage")
    bank, initial = {}, {}
    unsafe = []
    for spec, row, reading in zip(records, rows, clocks, strict=True):
        name = spec["declaration"]["cell_id"]
        key = spec["body"], spec["sign"], spec["timing"]
        require(row["cell"] == name and key not in bank and not spec["repeat"]
                and spec["start"] == prefix + key[2] and key[:2] == (row["body"], row["sign"]),
                "Mixed placement or duplicate start")
        verify(reading, name)
        if not signed(row):
            unsafe.append(name)
        bank[key] = row, reading["windows"][0]
        if reversal:
            initial[key] = reading["opening"]
    require(set(bank) == {(b, s, a) for b in BODIES for s in SIGNS for a in modes}, "Changed support population")
    arms = {}
    for a in candidates:
        signed_cases, pairs, losses, lost_peaks = [], [], [], []
        for body in BODIES:
            joint = []
            peaks = []
            for sign in SIGNS:
                g, w = zip(*(bank[body, sign, name] for name in modes), strict=True)
                item = score(a, dict(zip(modes, w, strict=True)), leverage=leverage, reversal=reversal)
                if reversal:
                    item.update(delivery(a, {k: initial[body, sign, k] for k in modes}))
                    item["both"] = item["both"] and item["delivered"]
                which = modes.index(a)
                target = g[which]
                if not target["eligible"] and any(x["eligible"] for x in g):
                    losses.append([body, sign])
                peaks.append(g[0]["peak"] - target["peak"] >= 5. - 1e-8)
                signed_cases.append(dict(item, body=body, sign=sign))
                joint.append(item["both"])
            if all(joint):
                pairs.append(body)
            if all(peaks):
                lost_peaks.append(body)
        arms[a] = dict(cases=signed_cases, pairs=pairs, stand_losses=losses, lost_peaks=lost_peaks,
                       priority=len(pairs) >= 2 and not (unsafe or losses or lost_peaks))
    return dict(arms=arms, vetoes=unsafe, paired_bodies=list(BODIES), eligible=sum(r["eligible"] for r in rows),
                recovery_established=False, release_authority=False, automatic_adoption=False)
