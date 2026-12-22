"""Read all endward profiles and each first change directly from retained histories."""

import copy
import itertools
import json
import struct

from check_creature_point_history import D, body_hash, encode, load, require
import creature_rocking_readback as previous
import creature_compressed_readback as compression
import creature_gather_readback as first
import creature_support_readback as history

PLAN = D / "creature_axial_drive_v1.json"
DESIGN = D / "creature_axial_drive_design_v1.json"
expected = "a02d635c44bd9fd10e5360a89f02fdb8cb76459a2f9059137810dc1e6a76af38"
NEW = ("front", "front_lag", "rear", "rear_lag")
PULSES = ("counter", *NEW)
OLDER = first.ORDER + compression.NEW + previous.NEW


def targets(arm, s):
    require(type(s) is int and s in (-1, 1) and arm in NEW)
    p = previous.targets("counter", s)
    index = NEW.index(arm)
    mark = .9 if index < 2 else -.9
    def phase(name, hold):
        return dict(id=name, maximum_hold_steps=hold, minimum_hold_steps=hold-1, pose=[mark]*8,
                    advance_when="progress", threshold=170, limb_delay_steps=[0]*4)
    if index % 2 == 0:
        return [p[0], p[1], phase("lead", 132), p[4]]
    lead, drive = phase("lead", 24), phase("drive", 108)
    for k in (1, 3, 5, 7):
        lead["pose"][k] = p[1]["pose"][k]
    return [p[0], p[1], lead, drive, p[4]]


def source_roles(route):
    require(type(route) is bool)
    design = load(DESIGN)
    rows = list(previous.source_roles(route))
    require(design["programs"] == load(previous.DESIGN)["programs"] and design["fraction"] == .825)
    for i, body in enumerate((2,) if route else (0, 1, 3, 6)):
        originals = {x["sign"]: x for x in rows if x["timing"] == "counter" and x["body"] == body
                     and x["start"] == "inverted" and not x["repeat"]}
        sequence = [("front_lag", 1, "upright", False), ("front_lag", -1, "upper", False)] if route else []
        for n in range(8):
            sequence.append((NEW[(i+n//2) % 4], 1-2*(n % 2), "inverted", False))
        if route:
            sequence.extend((a, s, "inverted", True) for a, s in itertools.product(NEW, (1, -1)))
        for mode, sign, origin, repeat in sequence:
            row = copy.deepcopy(originals[sign])
            role = row["declaration"]
            code = mode + ("_again" if repeat else "")
            role["cell_id"] = f"axial_{body}_{code}_{'p' if sign > 0 else 'n'}_{origin}"
            role["profile"]["phases"] = targets(mode, sign)
            row.update(timing=mode, start=origin, decisions=480 if origin == "inverted" else 18,
                       program=body_hash(targets(mode, 1)), repeat=repeat)
            rows.append(row)
    require(len(rows) == (59 if route else 160)
            and body_hash(rows) == design["input_digests"]["route" if route else "main"])
    return rows


def compare(left, arm, series, commands, side, predicted=None):
    edge = first.onset_proof(left, arm, series, commands, side)
    times = edge["first"]
    edge["direction"] = [0]*8
    for i, (x, y) in enumerate(zip(series[left], series[arm], strict=True), 1):
        if x["actuator_force_nm"] != y["actuator_force_nm"]:
            times.setdefault("actuator", i)
        for j, (m, n) in enumerate(zip(x["ctrl"], y["ctrl"], strict=True)):
            if m == n == 0 and struct.pack("d", m) != struct.pack("d", n):
                times.setdefault("signed_zero", i)
            if m != n and times["command"] == i:
                edge["direction"][j] = 1 if n > m else -1
    t, u = commands[left][0], commands[arm][0]
    prefix = 336 if t is None else (t-1)//5
    edge["common_prefix"] = commands[left][1][:prefix] == commands[arm][1][:prefix]
    if left != "counter":
        require(left in ("front", "rear") and arm == left + "_lag")
        now = times.get("command")
        delta = [y-x for x, y in zip(targets(left, side)[2]["pose"],
                                      targets(arm, side)[2]["pose"], strict=True)]
        affected = [j for j in range(8) if delta[j]]
        require(len(affected) == 3 and all(j % 2 for j in affected))
        response = [delta[j]*edge["direction"][j] for j in affected]
        edge["delivered"] = (t == u == 721 and edge["common_prefix"] and now is not None
                             and 721 <= now < 841 and (now-1) % 5 == 0
                             and min(times.values()) == now and min(response) >= 0 and max(response) > 0
                             and all(times.get(k, 2401) > now for k in ("contacts", "prepared", "signed_zero")))
        return edge
    i = predicted["solve"]
    mask = predicted["direction"]
    require(type(i) is int and 721 <= i <= 836 and (i-1) % 5 == 0 and len(mask) == 8 and any(mask)
            and all(type(x) is int and x in (-1, 0, 1) for x in mask))
    edge["delivered"] = (t == 721 == u and edge["common_prefix"]
                         and times.get("command") == i and min(times.values()) == i
                         and all(times.get(k, 2401) > i for k in ("contacts", "prepared", "signed_zero"))
                         and edge["direction"] == mask and edge["changed"] == [j for j in range(8) if mask[j]])
    return edge


def inspect_arm(arm, seq, samples, rows):
    # Use the archived phase names for the two actual transitions.
    clock = {}
    for i, action in enumerate(seq):
        clock.setdefault(action["phase_id"], 1+5*i)
    keys = ("drive", "bend") if arm == "counter" else ("lead", "drive")
    signal = []
    for c in seq:
        label = c["phase_id"]
        if label == keys[0]:
            label = "drive"
        elif label == keys[1]:
            label = "bend"
        signal.append(dict(c, phase_id=label))
    hit = previous.signal(signal, samples, rows)
    a, b = (clock.get(k) for k in keys)
    require(a == hit.pop("drive") and b == hit.pop("bend"))
    hit.update(switch=a, follow=b, neutral=clock.get("neutral"))
    required = [hit["pulse"], a]
    if arm == "counter" or arm.endswith("_lag"):
        required.append(b)
    else:
        require(b is None)
    required.append(hit["neutral"])
    hit["complete"] = all(required) and required == sorted(set(required))
    return hit


def contrasts(paths, side, body):
    return reconstruct(paths, side, body, load(DESIGN)["command_effects"])


def reconstruct(paths, side, body, expected_first):
    require(set(paths) == set(OLDER + NEW))
    ref = previous.contrasts({k: paths[k] for k in OLDER}, side, body)
    windows = dict(ref["windows"])
    actions, series, signals = {}, {}, {}
    for arm in PULSES:
        _, commands = first.read_phase(paths[arm])
        with (paths[arm] / "solves.jsonl").open("rb") as f:
            rows = series[arm] = list(map(json.loads, f))
        require(len(commands) == 336 and [q["step"] for q in rows] == list(range(1, 2401)))
        samples = [history.site_sample(z, side) for z in rows]
        info = signals[arm] = inspect_arm(arm, commands, samples, rows)
        t = info["switch"]
        actions[arm] = t, commands
        interval = dict(planned=compression.intervals(samples, 721, side),
                        observed=compression.intervals(samples, t, side))
        if arm == "counter":
            counter = interval
        else:
            windows[arm] = interval
    edges = [compare("counter", a, series, actions, side, expected_first[f"{body}.{side}.{a}"]) for a in NEW]
    edges.extend(compare(end, end + "_lag", series, actions, side) for end in ("front", "rear"))
    return dict(body=body, sign=side, reference=ref, onset={k: a[0] for k, a in actions.items()},
                edges=edges, signals=signals, windows=windows, counter_at_switch=counter, delivered=ref["delivered"]
                and all(e["delivered"] for e in edges) and all(q["complete"] for q in signals.values()))


def decide(cases, groups, refs, readings):
    require(len(groups) == 60 and len(refs) == 20 and len(readings) == 8)
    prior = previous.decide(cases, {k: pair for k, pair in groups.items() if k[1] not in NEW},
                            refs, [r["reference"] for r in readings])
    table = first.evaluate_pairs(cases, groups, refs, readings, OLDER + NEW)
    return dict(table, earlier=prior)


def grade(root, route, report):
    return history.recover(root, route, report, DESIGN, source_roles, contrasts, decide,
                           ("transfer", "push", *previous.NEW, *NEW), per_body=True)
