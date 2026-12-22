"""Rebuild each trajectory assignment and counterstroke comparison from its own files."""

import copy
import itertools
import json
import math
import struct

from check_creature_point_history import D, body_hash, encode, load, require
import creature_compressed_readback as previous
import creature_gather_readback as first
import creature_support_readback as history

PLAN = D / "creature_rocking_drive_v1.json"
DESIGN = D / "creature_rocking_drive_design_v1.json"
expected = "c0b55ae36311355d250d78db55190618aa5ef2448237e4194724f091646fe666"
PULSES = ("push", "counter", "fore", "hind")
NEW = PULSES[1:]


def targets(arm, s):
    require(type(s) is int and s in (-1, 1) and arm in NEW)
    goal = previous.targets("push", s)
    strike = dict(goal[1], id="drive", maximum_hold_steps=72, minimum_hold_steps=71)
    pattern = []
    for k, v in enumerate(goal[1]["pose"]):
        load_joint = ((not v) if arm == "counter" else (k < 4) == (arm == "fore"))
        pattern.append(math.copysign(.9 if load_joint else 0., v))
    goal[1].update(maximum_hold_steps=24, minimum_hold_steps=23, pose=pattern)
    goal.insert(2, strike)
    return goal


def source_roles(route):
    require(type(route) is bool)
    design = load(DESIGN)
    rows = list(previous.source_roles(route))
    require(design["programs"] == load(previous.DESIGN)["programs"] and design["fraction"] == .825)
    for i, body in enumerate((2,) if route else (0, 1, 3, 6)):
        originals = {x["sign"]: x for x in rows if x["timing"] == "push" and x["body"] == body
                     and x["start"] == "inverted" and not x["repeat"]}
        sequence = [("fore", 1, "upright", False), ("fore", -1, "upper", False)] if route else []
        for n in range(6):
            sequence.append((NEW[(i+n//2) % 3], 1-2*(n % 2), "inverted", False))
        if route:
            sequence.extend((a, s, "inverted", True) for a, s in itertools.product(NEW, (1, -1)))
        for mode, sign, origin, repeat in sequence:
            row = copy.deepcopy(originals[sign])
            role = row["declaration"]
            code = mode + ("_again" if repeat else "")
            role["cell_id"] = f"rocking_{body}_{code}_{'p' if sign > 0 else 'n'}_{origin}"
            role["profile"]["phases"] = targets(mode, sign)
            row.update(timing=mode, start=origin, decisions=480 if origin == "inverted" else 18,
                       program=body_hash(targets(mode, 1)), repeat=repeat)
            rows.append(row)
    require(len(rows) == (41 if route else 128)
            and body_hash(rows) == design["input_digests"]["route" if route else "main"])
    return rows


def signal(commands, angles, rows):
    def start(tag):
        return next((5*i+1 for i, c in enumerate(commands) if c["phase_id"] == tag), None)
    t, drive, bend = map(start, ("unload", "drive", "bend"))
    def highest(lo, hi):
        if lo >= hi:
            return None
        n = min(range(lo, hi), key=lambda j: (-angles[j][0], j))
        return dict(step=n+1, angle=angles[n][0], sign=angles[n][1],
                    angular_x=rows[n]["qvel"][3], angular_y=rows[n]["qvel"][4])
    degrees = [16, 24, 40, 49, 55]
    reached = [None] * len(degrees)
    for index, sample in enumerate(angles, 1):
        require(math.isfinite(sample[0]))
        for k, mark in enumerate(degrees):
            if reached[k] is None and sample[0] >= mark:
                reached[k] = index
    return dict(pulse=t, drive=drive, bend=bend, first=reached, peak=highest(0, len(rows)),
                before_drive=highest(0, drive-1) if drive else None,
                after_drive=highest(drive-1, len(rows)) if drive else None,
                pulse_peak=highest(t-1, drive-1) if drive and t else None)


def compare(a, b, series, commands, sign):
    z = first.onset_proof(a, b, series, commands, sign)
    times = z["first"]
    for i, (x, y) in enumerate(zip(series[a], series[b], strict=True), 1):
        if x["actuator_force_nm"] != y["actuator_force_nm"]:
            times.setdefault("actuator", i)
        for m, n in zip(x["ctrl"], y["ctrl"], strict=True):
            if m == n == 0 and struct.pack("d", m) != struct.pack("d", n):
                times.setdefault("signed_zero", i)
    def active(arm):
        phases = previous.targets(arm, sign) if arm == "push" else targets(arm, sign)
        return [bool(x) for x in phases[1]["pose"]]
    mask = [i for i, (x, y) in enumerate(zip(active(a), active(b), strict=True)) if x != y]
    t = commands[a][0]
    offset = (t-1)//5 if t else 336
    z["common_prefix"] = commands[a][1][:offset] == commands[b][1][:offset]
    z["delivered"] = (t is not None and t == commands[b][0] == times.get("command") == min(times.values())
                      and 1 <= t <= 1680 and t % 5 == 1 and z["common_prefix"] and z["changed"] == mask
                      and all(times.get(k, 2401) > t for k in ("contacts", "prepared", "signed_zero")))
    return z


def contrasts(paths, side, body):
    old = first.ORDER + previous.NEW
    require(set(paths) == set(old + NEW))
    ref = previous.contrasts({k: paths[k] for k in old}, side, body)
    windows = dict(ref["windows"])
    actions, series, signals = {}, {}, {}
    for arm in PULSES:
        t, commands = actions[arm] = first.read_phase(paths[arm])
        with (paths[arm] / "solves.jsonl").open("rb") as f:
            rows = series[arm] = list(map(json.loads, f))
        require(len(commands) == 336 and [q["step"] for q in rows] == list(range(1, 2401)))
        samples = [history.site_sample(z, side) for z in rows]
        windows[arm] = dict(planned=previous.intervals(samples, 601, side),
                            observed=previous.intervals(samples, t, side))
        info = signals[arm] = signal(commands, samples, rows)
        end, step = info["bend"], info["drive"]
        info["complete"] = bool(t and end and t < end and (step is None if arm == "push" else t < (step or 0) < end))
    edges = [compare(a, b, series, actions, side) for a, b in itertools.combinations(PULSES, 2)]
    return dict(body=body, sign=side, reference=ref, onset={k: a[0] for k, a in actions.items()},
                edges=edges, signals=signals, windows=windows, delivered=ref["delivered"]
                and all(e["delivered"] for e in edges) and all(q["complete"] for q in signals.values()))


def decide(cases, groups, refs, readings):
    require(len(groups) == 44 and len(refs) == 20 and len(readings) == 8)
    prior = previous.decide(cases, {k: pair for k, pair in groups.items() if k[1] not in NEW},
                            refs, [r["reference"] for r in readings])
    table = first.evaluate_pairs(cases, groups, refs, readings, first.ORDER + previous.NEW + NEW)
    return dict(table, earlier=prior)


def grade(root, route, report):
    return history.recover(root, route, report, DESIGN, source_roles, contrasts, decide,
                           ("transfer", "push", *NEW), per_body=True)
