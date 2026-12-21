"""Test assigned hip and knee targets after a common twelve-decision delay."""

import collections

import creature_drive_support as support
from contextlib import ExitStack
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
DESIGN = HERE / "creature_drive_release_design_v1.json"
PLAN = HERE / "creature_drive_release_v1.json"
DESIGN_SHA = "3d04ca835b72b9354aec5baa7b0f8aa62961dbd4cc460ee79ac1ff15be3912c7"
ARMS = ("release", "retain_hip", "retain_knee", "retain_both")
EDGES = tuple(itertools.combinations(ARMS, 2))
WINDOW = 60


def design():
    raw = DESIGN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DESIGN_SHA, "Drive release design changed")
    doc = json.loads(raw)
    for link in doc["antecedents"]:
        path = HERE.parent.parent / link["path"]
        require(
            path.stat().st_size == link["byte_length"]
            and hashlib.sha256(path.read_bytes()).hexdigest() == link["sha256"],
            "Unverified release precursor",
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
        "Unmatched release panel",
    )
    return doc


def keep(arm, side):
    assigned, _ = support.banks(side)
    require(arm in ARMS, "Unknown release arm")
    flags = ARMS.index(arm)
    return frozenset(k for k in assigned if flags & (1 << (k % 2)))


def transform(r):
    """Use the original assigned delay, modifying only the drive target after it."""
    d = r["declaration"]
    name = d["cell_id"]
    require(name.startswith("support_"), "Wrong release precursor")
    d["cell_id"] = name.replace("support_", "release_", 1)
    if r["timing"] == "anchor":
        return r
    arm = ARMS[support.ARMS.index(r["timing"])]
    d["cell_id"] = d["cell_id"].replace("_" + r["timing"] + "_", "_" + arm + "_", 1)
    windup, drive = d["profile"]["phases"][:2]
    bank, _ = support.banks(r["sign"])
    drive["limb_delay_steps"] = [12 if 2*i in bank else 0 for i in range(4)]
    for k in keep(arm, r["sign"]):
        drive["pose"][k] = windup["pose"][k]
    require(original.righting.profile(d["profile"]) == d["profile"], "Invalid release pose")
    code = content_digest([r["points"], [12, 0, 12, 0], sorted(keep(arm, 1))])
    return dict(r, program=code, timing=arm)


def schedule(route):
    require(type(route) is bool, "Unknown release role")
    rows = [transform(r) for r in support.schedule(route)]
    require(len(rows) == len({r["declaration"]["cell_id"] for r in rows}) == (17 if route else 104),
            "Duplicate release role")
    return rows


validate_report = timing.validate_report


def execute(route, run):
    specs = schedule(route)
    reports = [run(s) for s in specs]
    validate_report(specs, reports)
    return dict(reports=reports, route=route, design_sha256=DESIGN_SHA)


def requested(path, spec):
    phases = spec["declaration"]["profile"]["phases"]
    identical = {i for i, (a, b) in enumerate(zip(phases[0]["pose"], phases[1]["pose"], strict=True)) if a == b}
    require(identical == keep(spec["timing"], spec["sign"]), "Unexpected retained targets")
    return support.requested(path, dict(spec, timing="keep_assigned"))


def delivered(phase, peer, first, changed, axes, allowed, common):
    """Check initial precedence and every manipulated motor, including late or absent commands."""
    order = first.get("command")
    if not common or not order or not changed or not set(changed) <= allowed:
        return False
    release = common + WINDOW
    if not (release <= order < release + WINDOW and min(first.values()) >= order
            and first.get("prepared", STEPS * 5 + 1) > order):
        return False
    if len(axes) != 8 or set(changed) != {k for k, t in enumerate(axes) if t == order}:
        return False
    if not all(axes[k] and (axes[k]-1) % 5 == 0 and order <= axes[k] < release+WINDOW for k in allowed):
        return False
    if any(t is not None and t < order for t in axes):
        return False
    for times in (phase, peer):
        catch = times.get("catch")
        if not (times.get("windup") == 1 and times.get("drive") == common and catch and catch >= release+WINDOW):
            return False
        if not any(t >= catch+WINDOW for t in times.values()) or any(catch < t < catch+WINDOW for t in times.values()):
            return False
    return True


def history(paths, inputs, direction):
    return compare_history(paths, inputs, direction, ARMS, requested, keep, delivered)


def compare_history(paths, inputs, direction, arms, read_clock, delayed_axes, validate_delivery, *, stagger=False):
    """Each study provides its own target, clock and delivery contract."""
    edges = tuple(itertools.combinations(arms, 2))
    require(set(paths) == set(inputs) == set(arms), "Need the complete four-arm comparison")
    clocks = {k: read_clock(paths[k] / "control.jsonl", inputs[k]) for k in arms}
    common = clocks[arms[0]].get("drive")
    traces = {k: [] for k in arms}
    angles = {k: [] for k in arms}
    signs = {k: [] for k in arms}
    different = {edge: {} for edge in edges}
    axes = {edge: [None] * 8 for edge in edges}
    with ExitStack() as stack:
        streams = [map(json.loads, stack.enter_context((paths[k] / "solves.jsonl").open("rb"))) for k in arms]
        for i, packet in enumerate(zip(*streams, strict=True), 1):
            group = dict(zip(arms, packet, strict=True))
            for a, v in group.items():
                require(v["step"] == i and v["time_s"] == packet[0]["time_s"], "Mismatched support tick")
                angle, orientation = timing.tilt(v["qpos"], direction)
                angles[a].append(angle)
                signs[a].append(orientation)
                loaded, contribution = support.partition(v, direction)
                traces[a].append((angle >= timing.LIMIT and orientation == 1, loaded, contribution))
            for edge in edges:
                event = different[edge]
                left, right = (group[k] for k in edge)
                for k, (x, y) in enumerate(zip(left["ctrl"], right["ctrl"], strict=True)):
                    if axes[edge][k] is None and x != y:
                        axes[edge][k] = i
                if len(event) == 7:
                    continue
                for name, field in support.FIELDS:
                    if name not in event and left[field] != right[field]:
                        event[name] = i
    observations = {k: support.windows(traces[k], clocks[k], direction, common, angles[k], signs[k], stagger=stagger) for k in arms}
    changes = []
    for a,b in edges:
        allowed = delayed_axes(a, direction) ^ delayed_axes(b, direction)
        first = different[a,b]
        onsets = axes[a,b]
        order = [k for k, t in enumerate(onsets) if t is not None and t == first.get("command")]
        ok = validate_delivery(clocks[a], clocks[b], first, order, onsets, allowed, common)
        changes.append(dict(left=a, right=b, changed=order, first=first, axes=onsets, delivered=ok))
    return dict(sign=direction, observations=observations, edges=changes,
                delivered=all(r["delivered"] for r in changes))


def contrasts(specs, root, *, arms=ARMS, compare=history):
    groups = collections.defaultdict(dict)
    for item in specs:
        if item["timing"] in arms and not item["repeat"] and item["start"] == "inverted":
            keys = groups[item["index"], item["sign"]]
            require(item["timing"] not in keys, "Repeated assignment")
            keys[item["timing"]] = item
    return [dict(index=i, **compare({k: root/v["declaration"]["cell_id"] for k,v in arm.items()}, arm, sign))
            for (i, sign), arm in sorted(groups.items())]



def validate_contrast(c, index, side, *, arms=ARMS, delayed_axes=keep, validate_delivery=delivered):
    edges = tuple(itertools.combinations(arms, 2))
    require(c["index"] == index and c["sign"] == side, "Wrong release pairing")
    views = c["observations"]
    require(set(views) == set(arms) and len(c["edges"]) == len(edges), "Missing contrast")
    common = views[arms[0]]["phases"].get("drive")
    for edge, record in zip(edges, c["edges"], strict=True):
        arm, other = edge
        require(
            (record["left"], record["right"]) == edge
            and record["delivered"] is validate_delivery(
                views[arm]["phases"], views[other]["phases"], record["first"], record["changed"], record["axes"],
                delayed_axes(arm, side) ^ delayed_axes(other, side), common),
            "Release delivery mismatch",
        )
    require(c["delivered"] is all(r["delivered"] for r in c["edges"]), "Incomplete edge accounting")
    for v in views.values():
        peak = v["peak"]
        actual = v["actual"]
        require(
            peak["retained"] is (peak["samples_above"] == WINDOW)
            and peak["retained"] is bool(actual and actual["rotation"])
            and peak["samples_above"] == (actual["rotated"] if actual else 0),
            "Changed actual-onset window",
        )
        onset = v["phases"].get("drive")
        for kind, origin, size in (("common", common, WINDOW), ("actual", onset, WINDOW),
                                   ("released", onset + WINDOW if onset else None, WINDOW),
                                   ("through_release", onset, 2 * WINDOW)):
            window = v[kind]
            require(
                bool(window) == bool(origin and 1 < origin <= STEPS*5-size+1),
                "Missing time window",
            )
            if window:
                require(
                    window["start"] == origin
                    and window["last"] == origin + size - 1
                    and window["solves"] == size
                    and window["assigned"] is (window["both"] and window["supporting"] == size)
                    and window["rotation"] is (window["rotated"] == size)
                    and window["joint"] is (window["rotation"] and window["assigned"])
                    and all(math.isfinite(x) for x in window["impulse_nms"].values()),
                    "Incorrect support window",
                )
        if onset and v["through_release"]:
            if onset == common:
                require(actual == v["common"], "Different views of drive onset")
            for count in ("rotated", "supporting", "both_loaded"):
                require(v["through_release"][count] == actual[count] + v["released"][count],
                        "Crossed release windows")


def outcome(worker, clocks):
    return support.reduce_panel(worker, clocks, schedule(False), design()["programs"], DESIGN_SHA, ARMS,
                                validate_contrast, through=True)


def coverage(rows, details, clocks, pairs):
    return support.pilot_coverage(rows, details, clocks, pairs, validate_contrast)
