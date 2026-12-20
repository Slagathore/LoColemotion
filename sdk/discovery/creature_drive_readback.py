"""Rebuild drive timing and every signed comparison from retained files.

No simulation, controller selection or producer scoring code is used.
"""

import collections
import json
import math
from pathlib import Path

from check_creature_point_history import (
    D,
    E,
    ANCHORS,
    PHYSICAL,
    require,
    encode,
    body_hash,
    load,
    scan,
    digest,
    pin,
)

PLAN = D / "creature_drive_delay_v1.json"
DESIGN = D / "creature_drive_delay_design_v1.json"
ARMS = ("original", "delayed")


def source_roles(route):
    # Rebuild from the exact prior retained role, including morphology, sign
    # mapping, limits and all position, power and withdrawal controls.
    receipt = load(D / "creature_control_points_result_v1.json")
    link = receipt["all_owners"]["route" if route else "main"]["evidence"]
    folder = E / link["archive_relative_path"]
    require(pin(folder / "receipt.json", folder) == link["owner_receipt"])
    artifacts = {x["path"]: x["sha256"] for x in load(folder / "receipt.json")["artifacts"]}

    def earlier(cell):
        name = f"episodes/{cell}/role.json"
        require(digest(folder / name) == artifacts[name])
        return load(folder / name)

    def shift(body, sign, index, timing, src, repeat=False):
        ident = "p" if sign == 1 else "n"
        parent = earlier(src)
        start = parent["start"]
        require(parent["sign"] == sign and parent["body"] == body and parent["label"] in ("teacher", "fixed"))
        suffix = "_again" if repeat else ""
        parent["declaration"]["cell_id"] = f"delay_{body}_{index}_{timing}{suffix}_{ident}_{start}"
        parent.update(
            precursor=parent["program"], index=index, cycle=None, label="fixed", repeat=repeat, timing=timing
        )
        if timing == "delayed":
            for k in range(2):
                phase = parent["declaration"]["profile"]["phases"][k]
                length = parent["points"][k][4] + (12 if k == 0 else -12)
                parent["points"][k][4] = phase["maximum_hold_steps"] = length
                phase["minimum_hold_steps"] = length - 1
        parent["program"] = body_hash(parent["points"])
        return parent

    design = load(DESIGN)
    for b in [2] if route else PHYSICAL:
        for k, label in enumerate(ANCHORS):
            for side in ("n" if k % 2 else "p",) if route else ("p", "n"):
                old = f"points_{b}_{label}_{side}_inverted"
                x = earlier(old)
                x["declaration"]["cell_id"] = "delay_" + old[7:]
                yield dict(x, timing="anchor", precursor=None, repeat=False)
        if route:
            yield shift(2, 1, 0, "delayed", "points_2_fixed_0_0_p_upright")
            yield shift(2, -1, 1, "delayed", "points_2_fixed_0_1_n_upper")
            for mode, again in [("original", False), ("delayed", False), ("delayed", True)]:
                for sign, side in [(1, "p"), (-1, "n")]:
                    yield shift(2, sign, 0, mode, f"points_2_teacher_0_0_{side}_inverted", again)
            continue
        for n, case in enumerate(design["programs"]):
            if case["body"] != b:
                continue
            sources = {}
            for ref in case["members"]:
                require(pin(folder / ref["path"], folder) == ref)
                key = Path(ref["path"]).parent.name
                role = earlier(key)
                require(
                    role["body"] == b
                    and role["program"] == case["program"] == body_hash(role["points"])
                    and role["points"] == case["knots"]
                    and role["start"] == "inverted"
                )
                sources[role["sign"]] = key
            require(set(sources) == {-1, 1})
            for offset in range(2):
                for sign in (1, -1):
                    yield shift(b, sign, n, ARMS[(n + offset) % 2], sources[sign])


def boundaries(folder):
    clock = {}
    prev = None
    with (folder / "control.jsonl").open("rb") as stream:
        for tick, raw in enumerate(stream):
            row = json.loads(raw)
            require(row["outer_step"] == tick)
            resolution = row["command"]["resolution"]
            name = row["skill"]
            if name == "active":
                name = resolution.get("sequence", {}).get("phase_id") or resolution["phase"]
            if name != prev:
                require(name not in clock)
                clock[name] = tick * 5 + 1
                prev = name
    require(tick == 479 and clock["brake"] == 1681 and clock["stand"] == 1801)
    return clock


def reaction(row):
    hits, torque = set(), []
    center = row["center_of_mass"]
    for c, record in zip(row["contacts"], row["reactions"], strict=True):
        a, b = c["geom"]
        require(min(a, b) == 0 and max(a, b) > 0)
        u = record["wrench"]
        normal, t1, t2 = [c["frame"][i : i + 3] for i in (0, 3, 6)]
        direction = 1 if a == 0 else -1

        def transform(i, j):
            return direction * math.fsum((normal[j] * u[i], t1[j] * u[i + 1], t2[j] * u[i + 2]))

        y = transform(0, 1)
        z = transform(0, 2)
        if z > 0:
            hits.add(a + b)
        pos = c["position_m"]
        torque.append((pos[1] - center[1]) * z - (pos[2] - center[2]) * y + transform(3, 0))
    return sorted(hits), math.fsum(torque)


def observe(data, start):
    require(len(data) == 2400)
    peak = max(data, key=lambda r: r[0])
    good = {
        k for k, (degrees, side, _) in enumerate(data, 1) if side > 0 and degrees >= math.degrees(0.05) + 5
    }
    first = min(good, default=None)
    loss = next((k for k in range((first or 2400) + 1, 2401) if k not in good), None)
    window = range(start, min(start + 60, 2401)) if start else []
    hit = [data[k - 1][2][0] for k in window]
    impulses = [data[k - 1][2][1] for k in window]
    return dict(
        first=first,
        returned=loss,
        peak_at=data.index(peak) + 1,
        peak_angle=peak[0],
        peak_sign=peak[1],
        final_sign=data[-1][1],
        retained=len(window) == 60 and set(window) <= good,
        samples_above=len(set(window) & good) if len(window) == 60 else 0,
        at_end=data[window[-1] - 1][0] if len(window) == 60 else None,
        loaded_at_entry=hit[0] if hit else [],
        loaded_at_end=hit[-1] if hit else [],
        torso_loaded=sum(1 in v for v in hit),
        any_foot=sum(any(i in v for i in (3, 5, 7, 9)) for v in hit),
        assigned_impulse_nms=math.fsum(impulses),
    )


def timing(original, delayed, side, index):
    a, b = boundaries(original), boundaries(delayed)
    start = a.get("drive")
    diff = {}
    metrics = [[], []]
    keys = {
        "command": ("ctrl",),
        "speed": ("qvel",),
        "pose": ("qpos",),
        "prepared": ("before_qvel", "before_qpos"),
        "force": ("actuator_force_nm",),
        "contacts": ("contacts",),
        "load": ("reactions",),
    }
    with (original / "solves.jsonl").open("rb") as left, (delayed / "solves.jsonl").open("rb") as right:
        for k, (left_row, right_row) in enumerate(zip(left, right, strict=True), 1):
            old, new = json.loads(left_row), json.loads(right_row)
            require(old["step"] == new["step"] == k and old["time_s"] == new["time_s"])
            for name, fields in keys.items():
                if name not in diff and any(old[t] != new[t] for t in fields):
                    diff[name] = k
            for row, data in zip((old, new), metrics, strict=True):
                w, x, y, z = row["qpos"][3:7]
                signed = (w * x + z * y) * side
                tilt = math.degrees(math.acos(min(1.0, max(-1.0, 2.0 * (x * x + y * y) - 1.0))))
                sign = 1 if signed > 0 else -1 if signed < 0 else 0
                load_info = None
                if start and k in range(start, start + 60):
                    sites, torque = reaction(row)
                    load_info = sites, -side * torque / 600.0
                data.append((tilt, sign, load_info))
    readings = [observe(x, start) for x in metrics]
    losses = [x["returned"] for x in readings]
    t = diff.get("command")
    ok = False
    if t and {"windup", "drive", "catch"} <= set(a).intersection(b):
        ok = (
            a["windup"] == b["windup"] == 1
            and b["drive"] - start in range(55, 66, 5)
            and abs(a["catch"] - b["catch"]) <= 10
            and t in range(start, start + 61, 5)
            and t < b["drive"]
            and t == min(diff.values())
            and diff.get("prepared", 2401) != t
        )
    return dict(
        index=index,
        sign=side,
        original=a,
        delayed=b,
        first_difference=diff,
        delivered=ok,
        observations=readings,
        lost_shift_solves=losses[1] - losses[0] if all(losses) else None,
    )


def compare_groups(arm, other, refs):
    def stable(group):
        return all(x["crossings"] == x["nonconvergence"] == 0 for x in group)

    def ahead(left, groups):
        return all(x["peak"] - opponent[i]["peak"] >= 5 for i, x in enumerate(left) for opponent in groups)

    groups = refs + [other]
    return dict(
        margins=[[arm[k]["peak"] - vs[k]["peak"] for k in (0, 1)] for vs in groups],
        terminal_pair=all(x["eligible"] for x in arm),
        clean=stable(arm),
        reference_clean=all(map(stable, refs)),
        eligibility_loss=any(not arm[i]["eligible"] and vs[i]["eligible"] for i in (0, 1) for vs in groups),
        prior_lead_loss=ahead(other, refs) and not ahead(arm, refs),
        rotation_lead=ahead(arm, groups) and all(map(stable, [arm] + groups)),
    )


def decide(cases, groups, refs, readings):
    results, gains, losses = [], set(), []
    leaders = {v: [] for v in ARMS}
    preserved = True
    complete = True
    require(len(cases) == 8 and len(readings) == 16 and sum(c["phase"] == "drive" for c in cases) == 7)
    for i, case in enumerate(cases):
        body = case["body"]
        rivals = [refs[body, t] for t in ANCHORS]
        scores = {}
        for j, mode in enumerate(ARMS):
            current = groups[i, mode]
            z = compare_groups(current, groups[i, ARMS[1 - j]], rivals)
            if z["terminal_pair"] or z["rotation_lead"]:
                leaders[mode].append(i)
            if (
                not z["clean"]
                or not z["reference_clean"]
                or (j == 1 and (z["eligibility_loss"] or z["prior_lead_loss"]))
            ):
                preserved = False
            scores[mode] = z
        pair = [t for t in readings if t["index"] == i]
        require([x["sign"] for x in pair] == [-1, 1])
        delivered = all(t["delivered"] for t in pair)
        was, now = [all(t["observations"][j]["retained"] for t in pair) for j in (0, 1)]
        if case["phase"] == "drive":
            if not delivered:
                complete = False
            elif now and not was:
                gains.add(body)
            if was and not now:
                losses.append(i)
        results.append(
            dict(
                index=i,
                body=body,
                phase=case["phase"],
                delivered=delivered,
                old_pair=was,
                delayed_pair=now,
                retention_delta=now - was,
                **scores,
            )
        )
    return dict(
        comparisons=results,
        gains=sorted(gains),
        losses=losses,
        preserved=preserved,
        timing_priority=preserved and complete and len(gains) > 1 and len(losses) == 0,
        requires_confirmation=leaders,
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )


def grade(root, route, report):
    rows = []
    first = {}
    repeat = []
    evidence = collections.Counter()
    groups = collections.defaultdict(list)
    refs = collections.defaultdict(list)
    locations = collections.defaultdict(dict)
    poses = {}
    for expected in source_roles(route):
        cell = expected["declaration"]["cell_id"]
        path = root / cell
        spec = load(path / "role.json")
        require(path.resolve(strict=True) == path and encode(spec) == encode(expected))
        require(
            load(path / "world-claimed.json")
            == dict(
                cell=cell,
                role_sha256=digest(path / "role.json"),
                claim=digest(root.parent / "consumed.json"),
                attempt_id=root.parent.name,
            )
        )
        data = report["details"][cell]
        grade, events, signature = scan(path, data, spec)
        rows.append(grade)
        body, side, n, mode = spec["body"], spec["sign"], spec["index"], spec["timing"]
        probe = body, side, spec["start"]
        require(poses.setdefault(probe, signature[:2]) == signature[:2])
        if mode == "anchor":
            refs[body, spec["label"]].append(grade)
            evidence[spec["label"]] += 1
        elif spec["start"] == "upper":
            require("position_restoration" in events)
            evidence["withdrawal"] += 1
        elif spec["start"] == "upright":
            require("upright_stance" in events)
            evidence["upright"] += 1
        else:
            evidence[str(side)] += 1
            evidence["feedback"] += int("feedback" in events)
            key = n, side, mode
            require(spec["repeat"] is (key in first))
            if key in first:
                a, earlier = first[key]
                require(earlier == signature and route and mode == "delayed")
                with (root / a / "control.jsonl").open("rb") as f, (path / "control.jsonl").open("rb") as g:
                    for left, right in zip(map(json.loads, f), map(json.loads, g), strict=True):
                        for field in ("native_observation", "skill"):
                            require(encode(left[field]) == encode(right[field]))
                        for name in ("resolution", "native_targets"):
                            require(encode(left["command"][name]) == encode(right["command"][name]))
                repeat.append(
                    dict(reference=a, repeat=cell, grade_equal=True, first={}, changed_eligibility=False)
                )
            else:
                first[key] = cell, signature
                groups[n, mode].append(grade)
                locations[n, side][mode] = path
            for skill, start, solves in [("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)]:
                require(
                    data["boundaries"][skill]["first_solve"] == start * 5 + 1
                    and data["stages"][skill]["at"] == start
                    and data["stages"][skill]["solves"] == solves
                )
    worker = dict(reports=rows, route=route, design_sha256=digest(DESIGN))
    require(
        encode(worker) == encode(report["decisions"]) == encode(load(root / "worker.json"))
        and sorted(v["cell"] for v in rows) == sorted(report["details"])
        and report["pairs"] == repeat
        and len(repeat) == 2 * route
    )
    clocks = [timing(x["original"], x["delayed"], sign, i) for (i, sign), x in sorted(locations.items())]
    require(encode(clocks) == encode(report["timing"]))
    if route:
        require(
            len(clocks) == 2
            and all(t["delivered"] for t in clocks)
            and evidence["feedback"]
            and evidence["1"] == evidence["-1"] == 3
            and all(evidence[k] == 1 for k in (*ANCHORS, "withdrawal", "upright"))
        )
        coverage = dict(complete=True, counts=dict(evidence))
        outcome = None
    else:
        coverage = None
        outcome = decide(load(DESIGN)["programs"], groups, refs, clocks)
    require(report["coverage"] == coverage and encode(report["comparison"]) == encode(outcome))
    return dict(
        worlds=len(rows),
        controls=sum(t["decisions"] for t in rows),
        steps=sum(t["steps"] for t in rows),
        coverage=coverage,
        comparison=outcome,
        timing=clocks,
        repeat_pairs=len(repeat),
        crossings=sum(row["crossings"] > 0 for row in rows),
        eligible=sum(row["eligible"] for row in rows),
        nonconvergence=sum(row["nonconvergence"] for row in rows),
    )
