"""Reconstruct the three added strokes from roles and solver histories."""

import copy
import itertools
import json
import math
import struct

from check_creature_point_history import D, body_hash, encode, load, require
import creature_gather_readback as base
import creature_support_readback as history

PLAN = D / "creature_compressed_gather_v1.json"
DESIGN = D / "creature_compressed_gather_design_v1.json"
expected = "a6b3cc3de3b350db82291d6d80c28574338cfcb8b1e5b62d8013ad483e867377"
NEW = ("lift", "return", "push")


def targets(name, side):
    require(name in NEW and type(side) is int and side in (1, -1))
    stages = base.targets("transfer", side)
    stages[0]["pose"] = [.825]*4 + [-.825]*4
    for i in range(8):
        if side*(1 - 2*((i//2) % 2)) > 0:
            target = .825 if name == "return" else .9
        else:
            target = .9 if name == "lift" else 0.
        stages[1]["pose"][i] = math.copysign(target, 1. if i < 4 else -1.)
    return stages


def source_roles(route):
    require(type(route) is bool)
    spec = load(DESIGN)
    before = list(base.source_roles(route))
    records = list(before)
    require(spec["programs"] == load(base.DESIGN)["programs"] and spec["fraction"] == .825)
    for i, b in enumerate((2,) if route else (0, 1, 3, 6)):
        wanted = [("push", 1, "upright", False), ("push", -1, "upper", False)] if route else []
        wanted.extend((NEW[(j+i) % 3], sign, "inverted", False) for j in range(3) for sign in (1, -1))
        if route:
            wanted += [("push", sign, "inverted", True) for sign in (1, -1)]
        for name, sign, start, again in wanted:
            seed, = [v for v in before if (v["body"], v["timing"], v["sign"], v["repeat"], v["start"])
                     == (b, "transfer", sign, False, "inverted")]
            row = copy.deepcopy(seed)
            row.update(start=start, repeat=again, timing=name, program=body_hash(targets(name, 1)),
                       decisions=480 if start == "inverted" else 18)
            d = row["declaration"]
            mode = name + ("_again" if again else "")
            d["cell_id"] = "_".join(["compressed", str(b), mode, "p" if sign > 0 else "n", start])
            d["profile"]["phases"] = targets(name, sign)
            records.append(row)
    require(len(records) == (27 if route else 104)
            and body_hash(records) == spec["input_digests"]["route" if route else "main"])
    return records


def verify_change(a, b, readings, commands, s):
    data = base.onset_proof(a, b, readings, commands, s)
    first = data["first"]
    left, right = readings[a], readings[b]
    for i, (u, v) in enumerate(zip(left, right, strict=True), 1):
        if u["actuator_force_nm"] != v["actuator_force_nm"]:
            first.setdefault("actuator", i)
        if "signed_zero" not in first:
            for x, y in zip(u["ctrl"], v["ctrl"], strict=True):
                if x == y and struct.pack("d", x) != struct.pack("d", y):
                    first["signed_zero"] = i
                    break
    assigned = {0, 1, 4, 5} if s == 1 else {2, 3, 6, 7}
    contrast = (a, b)
    all_joints = set(range(8))
    axes = {("lift", "push"): all_joints - assigned, ("lift", "return"): all_joints,
            ("return", "push"): assigned}[contrast]
    t, path = commands[a]
    cut = 336 if t is None else (t-1)//5
    data["common_prefix"] = path[:cut] == commands[b][1][:cut]
    data["delivered"] = (
        t is not None and t == commands[b][0] == first.get("command") and t % 5 == 1 and 0 < t <= 1680
        and min(first.values()) == t and all(first.get(key, 2401) > t for key in ("contacts", "prepared", "signed_zero"))
        and data["common_prefix"] and data["changed"] == sorted(axes)
    )
    return data


def intervals(samples, start, sign):
    result = base.summary(samples, start, sign)
    if result is not None:
        for i, window in enumerate(result["intervals"]):
            begin = start - 1 + 60*i
            forces = [samples[j][3] for j in range(begin, begin+60)]
            window["sources_nms"] = {key: math.fsum(x[key] for x in forces) for key in forces[0]}
    return result


def contrasts(paths, side, body):
    require(set(paths) == set(base.ORDER + NEW))
    ref = base.contrasts({k: paths[k] for k in base.ORDER}, side, body)
    series, commands, windows = {}, {}, dict(ref["windows"])
    for name in NEW:
        commands[name] = base.read_phase(paths[name])
        with (paths[name] / "solves.jsonl").open("rb") as f:
            rows = list(map(json.loads, f))
        require([r["step"] for r in rows] == list(range(1, 2401)))
        series[name] = rows
        histories = [history.site_sample(row, side) for row in rows]
        windows[name] = dict(observed=intervals(histories, commands[name][0], side),
                             planned=intervals(histories, 601, side))
    edges = [verify_change(x, y, series, commands, side) for x, y in itertools.combinations(NEW, 2)]
    return dict(body=body, sign=side, reference=ref, onset={k: commands[k][0] for k in NEW},
                windows=windows, delivered=ref["delivered"] and all(t["delivered"] for t in edges), edges=edges)


def decide(cases, groups, refs, readings):
    require(len(readings) == 8 and len(groups) == 32 and len(refs) == 20)
    original = {k: v for k, v in groups.items() if k[1] not in NEW}
    previous = base.decide(cases, original, refs, [v["reference"] for v in readings])
    return dict(base.evaluate_pairs(cases, groups, refs, readings, base.ORDER + NEW), earlier=previous)


def grade(root, route, report):
    return history.recover(root, route, report, DESIGN, source_roles, contrasts, decide,
                           ("transfer", "push"), per_body=True)
