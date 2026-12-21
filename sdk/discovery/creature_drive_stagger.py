"""Test the timing of front and rear support release during the catch phase."""

import creature_drive_release as earlier
import creature_drive_support as support
import hashlib
import itertools
import json
import math
from pathlib import Path

from creature_batch import require
import creature_control_points as original
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_drive_delay as timing

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_drive_stagger_design_v1.json"
PLAN = HERE / "creature_drive_stagger_v1.json"
DESIGN_SHA = "08d9482849a3f4e0f6857c04f61749ed64712b2763b0b23ac2f564438f5ae34f"
ARMS = ("together", "front_late", "rear_late", "both_late")
EDGES = tuple(itertools.combinations(ARMS, 2))
WINDOW = 60


def design():
    raw = DESIGN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DESIGN_SHA, "Drive stagger design changed")
    doc = json.loads(raw)
    for link in doc["antecedents"]:
        path = HERE.parent.parent / link["path"]
        require(
            path.stat().st_size == link["byte_length"]
            and hashlib.sha256(path.read_bytes()).hexdigest() == link["sha256"],
            "Unverified stagger precursor",
        )
    require(
        doc["bodies"] == list(BODIES)
        and doc["arms"] == list(ARMS)
        and doc["hold_samples"] == WINDOW == doc["delay_decisions"] * 5
        and doc["controls"] == list(ANCHORS)
        and doc["programs"] == timing.panel()
        and doc["signs"] == list(SIGNS)
        and doc["route_seed"] == SEED
        and doc["steps"] == STEPS
        and doc["main_worlds"] == 104
        and doc["route_worlds"] == 17,
        "Unmatched stagger panel",
    )
    return doc


def keep(arm, side):
    require(arm in ARMS and type(side) is int and side in SIGNS, "Unrecognized catch arm")
    bank, _ = support.banks(side)
    bits = ARMS.index(arm)
    return frozenset(k for k in bank if bits & (1 << (k // 4)))


def delay(arm, side):
    retained = keep(arm, side)
    return [12 if k in retained else 0 for k in (0, 2, 4, 6)]


def transform(r):
    d = r["declaration"]
    name = d["cell_id"]
    require(name.startswith("release_"), "Crossed timing predecessor")
    d["cell_id"] = name.replace("release_", "stagger_", 1)
    if r["timing"] == "anchor":
        return r
    arm = ARMS[earlier.ARMS.index(r["timing"])]
    d["cell_id"] = d["cell_id"].replace("_" + r["timing"] + "_", "_" + arm + "_", 1)
    windup, drive, catch = d["profile"]["phases"][:3]
    require([p["id"] for p in (windup, drive, catch)] == ["windup", "drive", "catch"], "Catch order")
    # Every arm gets the same drive. Only the two assigned limbs can be
    # delayed at catch. Targets remain requests, never position locks.
    bank, _ = support.banks(r["sign"])
    for k in bank:
        drive["pose"][k] = windup["pose"][k]
    require(catch["limb_delay_steps"] == [0]*4 and catch["minimum_hold_steps"] >= 24, "Short catch")
    catch["limb_delay_steps"] = delay(arm, r["sign"])
    require(original.righting.profile(d["profile"]) == d["profile"], "Invalid catch pose")
    identity = content_digest([r["points"], [12, 0, 12, 0], [0, 1, 4, 5], delay(arm, 1)])
    return dict(r, program=identity, timing=arm)


def schedule(route):
    require(type(route) is bool, "Unknown catch schedule")
    design()
    result = [transform(row) for row in earlier.schedule(route)]
    cells = [row["declaration"]["cell_id"] for row in result]
    require(len(set(cells)) == len(result) == (17 if route else 104), "Duplicate catch assignment")
    return result


validate_report = timing.validate_report


def execute(route, run):
    specs = schedule(route)
    reports = [run(s) for s in specs]
    validate_report(specs, reports)
    return dict(reports=reports, route=route, design_sha256=DESIGN_SHA)


def requested(path, spec):
    windup, drive, catch = spec["declaration"]["profile"]["phases"][:3]
    same = {k for k in range(8) if windup["pose"][k] == drive["pose"][k]}
    bank, _ = support.banks(spec["sign"])
    require(same == bank and all(drive["pose"][k] != catch["pose"][k] for k in bank), "Unmatched drive")
    return support.requested(
        path, dict(spec, timing="keep_assigned"), catch_delay=keep(spec["timing"], spec["sign"])
    )


def delivered(phase, peer, first, changed, axes, allowed, common):
    at = phase.get("catch")
    start = first.get("command")
    if not common or not at or not start or not changed or not set(changed) <= allowed:
        return False
    if at != peer.get("catch") or at < common + 2*WINDOW:
        return False
    if any(t.get("windup") != 1 or t.get("drive") != common or t.get("withdraw", 0) < at + 2*WINDOW
           or any(at < v < at + 2*WINDOW for v in t.values()) for t in (phase, peer)):
        return False
    if min(first.values()) != start or first.get("prepared", 2401) <= start:
        return False
    if len(axes) != 8 or set(changed) != {k for k, t in enumerate(axes) if t == start}:
        return False
    return (
        not any(t is not None and t < start for t in axes)
        and all(axes[k] in range(at, at + WINDOW, 5) for k in allowed)
    )


def history(paths, inputs, direction):
    return earlier.compare_history(paths, inputs, direction, ARMS, requested, keep, delivered, stagger=True)


def contrasts(specs, root):
    return earlier.contrasts(specs, root, arms=ARMS, compare=history)


def event_consistency(report, side):
    """Check that event times could occur given the reported sample counts."""
    assigned = {3, 7} if side == 1 else {5, 9}
    for tag in ("common", "actual", "released", "through_release", "drive", "through_catch",
                "catch", "post_delay", "extended", "through_phase"):
        item = report[tag]
        if not item:
            continue
        n, start, last = item["solves"], item["start"], item["last"]
        require(
            type(n) is type(start) is type(last) is int and n == last - start + 1
            and item["both"] is (assigned <= set(item["initial"])),
            "Changed support origin",
        )
        for key, count in (("first_rotational_loss", "rotated"), ("both_absent", "supporting"),
                           ("first_foot_loss", "both_loaded")):
            t, good = item[key], item[count]
            require(type(good) is int and 0 <= good <= n, "Unverified catch count")
            if good == n or (key == "first_foot_loss" and not item["both"]):
                require(t is None, "Unexpected first loss")
            else:
                # Every sample before the first loss must be among the good ones.
                require(type(t) is int and start <= t <= min(last, start + good), "Invalid first loss")
        for name in ("first_transfer", "first_opposition"):
            t = item[name]
            require(t is None or type(t) is int and start <= t <= last, "Invalid external event")
    for whole, a, b in (("through_release", "actual", "released"),
                        ("through_catch", "drive", "catch"),
                        ("extended", "through_catch", "post_delay")):
        if not report[whole]:
            continue
        require(report[a] and report[b], "Missing component intervals")
        for event in ("first_rotational_loss", "both_absent", "first_transfer", "first_opposition"):
            require(report[whole][event] == (report[a][event] or report[b][event]), "Crossed catch event")


def validate_contrast(c, index, side):
    earlier.validate_contrast(c, index, side, arms=ARMS, delayed_axes=keep, validate_delivery=delivered)
    validate_windows(c, side)


def validate_windows(c, side):
    """Validate each retained interval independently of the tested arm names."""
    for item in c["observations"].values():
        event_consistency(item, side)
        clock = item["phases"]
        d = clock.get("drive")
        at = clock.get("catch")
        end = clock.get("withdraw")
        windows = (
            ("drive", d, at),
            ("through_catch", d, at + WINDOW if at else None),
            ("catch", at, at + WINDOW if at else None),
            ("post_delay", at + WINDOW if at else None, at + 2*WINDOW if at else None),
            ("extended", d, at + 2*WINDOW if at else None),
            ("through_phase", d, end),
        )
        for tag, lo, finish in windows:
            w = item[tag]
            require(bool(w) is bool(lo and finish and 1 < lo < finish <= STEPS*5+1), "Catch interval")
            if not w:
                continue
            size = finish - lo
            require(
                (w["start"], w["last"], w["solves"]) == (lo, finish - 1, size)
                and 0 <= w["both_loaded"] <= w["supporting"] <= size
                and 0 <= w["rotated"] <= size
                and w["rotation"] is (w["rotated"] == size)
                and w["assigned"] is (w["both"] and w["supporting"] == size)
                and w["joint"] is (w["rotation"] and w["assigned"])
                and all(math.isfinite(x) for x in w["impulse_nms"].values()),
                "Inconsistent catch result",
            )
        for total, prefix, suffix in (("through_catch", "drive", "catch"),
                                      ("extended", "through_catch", "post_delay")):
            if item[total]:
                require(item[prefix] and item[suffix], "Incomplete catch components")
                for field in ("rotated", "supporting", "both_loaded"):
                    require(item[total][field] == item[prefix][field] + item[suffix][field], "Crossed catch counts")


def outcome(worker, clocks):
    return support.reduce_panel(worker, clocks, schedule(False), design()["programs"], DESIGN_SHA, ARMS,
                                validate_contrast, through=True, stagger=True)


def coverage(rows, details, clocks, pairs):
    return support.pilot_coverage(rows, details, clocks, pairs, validate_contrast)
