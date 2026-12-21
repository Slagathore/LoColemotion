"""Reconstruct the easing panel from the signed control points and raw histories."""

import json

from check_creature_point_history import D, require, encode, body_hash, load
import creature_stagger_readback as old
import creature_release_readback as paired
import creature_support_readback as support

PLAN = D / "creature_drive_easing_v1.json"
DESIGN = D / "creature_drive_easing_design_v1.json"
ARMS = ("immediate", "hip_ease", "knee_ease", "dual_ease")
ASSIGNMENT = {
    1: ((), (0, 4), (1, 5), (0, 1, 4, 5)),
    -1: ((), (2, 6), (3, 7), (2, 3, 6, 7)),
}


def selected(mode, side):
    require(type(side) is int and side in ASSIGNMENT and mode in ARMS)
    return list(ASSIGNMENT[side][ARMS.index(mode)])


def source_roles(route):
    require(type(route) is bool)
    prior = list(old.source_roles(route))
    doc = load(DESIGN)
    require(doc["programs"] == load(old.DESIGN)["programs"])
    for row in prior:
        d = row["declaration"]
        require(d["cell_id"].startswith("stagger_"))
        suffix = d["cell_id"].removeprefix("stagger_")
        if row["timing"] == "anchor":
            d["cell_id"] = "easing_" + suffix
            continue
        position = old.ARMS.index(row["timing"])
        role = ARMS[position]
        side = row["sign"]
        d["cell_id"] = "easing_" + suffix.replace("_" + row["timing"] + "_", "_" + role + "_", 1)
        catch = d["profile"]["phases"][2]
        require(catch["limb_delay_steps"] == old.delay(row["timing"], side))
        catch["limb_delay_steps"] = [0, 0, 0, 0]
        if position:
            catch["quadratic_catch_axes"] = selected(role, side)
        row["timing"] = role
        row["program"] = body_hash([row["points"], "quadratic_catch_v1", 12, selected(role, 1)])
    require(body_hash(prior) == doc["input_digests"]["route" if route else "main"])
    yield from prior


def clock_targets(points, mode, side, label, tick):
    require(type(tick) is int and tick >= 0)
    rise, pull, fold = [p["pose"] for p in points[:3]]
    if label == "windup":
        return rise
    if label == "drive":
        return [rise[i] if i in selected("dual_ease", side) and tick < 12 else pull[i] for i in range(8)]
    require(label == "catch")
    # Keep the original expression order for each binary64 target, including
    # the final endpoint, where no subtraction or addition is allowed.
    wanted = fold[:]
    if tick <= 10:
        for i in selected(mode, side):
            delta = fold[i] - pull[i]
            wanted[i] = pull[i] + delta * ((tick + 1) ** 2) / 144
    return wanted


def clocks(folder, mode, side):
    points = load(folder / "role.json")["declaration"]["profile"]["phases"]
    require([p["id"] for p in points] == ["windup", "drive", "catch", "withdraw", "neutral"])
    require(points[1]["limb_delay_steps"] == old.delay("both_late", side))
    require(points[2]["limb_delay_steps"] == [0] * 4)
    require(points[2].get("quadratic_catch_axes", []) == selected(mode, side))
    require(("quadratic_catch_axes" in points[2]) == (mode != "immediate"))
    markers = {}
    prev = None
    with (folder / "control.jsonl").open("rb") as stream:
        for tick, rec in enumerate(map(json.loads, stream)):
            require(tick == rec["outer_step"])
            label = rec["skill"]
            if label == "active":
                response = rec["command"]["resolution"]
                seq = response.get("sequence", {})
                label = seq.get("phase_id") or response["phase"]
                if label in ("windup", "drive", "catch"):
                    elapsed = tick - markers.get(label, tick * 5 + 1) // 5
                    expected = clock_targets(points, mode, side, label, elapsed)
                    require(encode(seq["normalized_targets"]) == encode(expected))
                    if label == "catch":
                        require(seq["state_after"]["elapsed"] == elapsed + 1)
                        require(encode(seq["state_after"]["held_pose"]) == encode(points[1]["pose"]))
            if label != prev:
                require(label not in markers)
                markers[label] = tick * 5 + 1
                prev = label
    require(tick == 479 and markers["brake"] == 1681 and markers["stand"] == 1801)
    return markers


def arrival(common, phases, changes, axes, ticks, pair, side):
    if not common or len(ticks) != 8 or "command" not in changes:
        return False
    at = changes["command"]
    for arm in pair:
        marks = phases[arm]
        if marks.get("windup") != 1 or marks.get("drive") != common or marks.get("catch") != at:
            return False
        if at < common + 120 or marks.get("withdraw", 0) < at + 120:
            return False
        if any(at < t < at + 120 for t in marks.values()):
            return False
    assigned = sorted(set(selected(pair[0], side)) ^ set(selected(pair[1], side)))
    return bool(assigned and axes == assigned and [i for i, t in enumerate(ticks) if t == at] == assigned
                and min(changes.values()) == at and changes.get("prepared", 2401) > at
                and all(t is None or t >= at for t in ticks))


def contrasts(paths, side, index):
    return paired.contrasts(paths, side, index, arms=ARMS, read_clock=clocks, delivery=arrival, stagger=True)


def decide(cases, groups, refs, readings):
    result = support.paired_windows(cases, groups, refs, readings, ARMS, through=True, stagger=True)
    result["hip_specific"] = result.pop("front_specific")
    result["knee_specific"] = result.pop("rear_specific")
    return result


def grade(root, route, report):
    return support.recover(root, route, report, DESIGN, source_roles, contrasts, decide, "hip_ease")
