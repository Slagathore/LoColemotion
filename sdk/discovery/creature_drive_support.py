"""Freeze the switch or hold choice on each side of the body during drive."""

import collections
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
DESIGN = HERE / "creature_drive_support_design_v1.json"
PLAN = HERE / "creature_drive_support_v1.json"
DESIGN_SHA = "db3a24f69ae72cdc07da23651be4f7dc520a97ba62a20fe1883d9dbe390d74ff"
ARMS = ("switch", "keep_assigned", "keep_other", "keep_both")
EDGES = tuple(itertools.combinations(ARMS, 2))
ASSIGNED = frozenset((0, 1, 4, 5))
OPPOSITE = frozenset((2, 3, 6, 7))
BOTH = ASSIGNED | OPPOSITE
WINDOW = 60


def design():
    raw = DESIGN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DESIGN_SHA, "Drive support design changed")
    doc = json.loads(raw)
    for link in doc["antecedents"]:
        path = HERE.parent.parent / link["path"]
        require(
            path.stat().st_size == link["byte_length"]
            and hashlib.sha256(path.read_bytes()).hexdigest() == link["sha256"],
            "Unverified support precursor",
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
        "Unmatched support panel",
    )
    return doc


def banks(side):
    require(type(side) is int and side in SIGNS, "Unknown recovery sign")
    return (ASSIGNED, OPPOSITE) if side == 1 else (OPPOSITE, ASSIGNED)


def keep(arm, side):
    assigned, other = banks(side)
    require(arm in ARMS, "Unknown support arm")
    return (frozenset(), assigned, other, BOTH)[ARMS.index(arm)]


def sample(base, body, side, arm, index, knots, start="inverted", repeat=False):
    require(
        type(repeat) is bool and (not repeat or (body == 2 and arm == ARMS[1] and start == "inverted")),
        "Unplanned support repeat",
    )
    r = timing.example(base, body, side, "original", index, knots, start)
    d = r["declaration"]
    tag = "p" if side == 1 else "n"
    suffix = "_again" if repeat else ""
    d["cell_id"] = f"support_{body}_{index}_{arm}{suffix}_{tag}_{start}"

    # Keep both original poses. The existing sequence advances its own
    # clock, and applies the previous pose per delayed limb for ticks 0..11.
    drive = d["profile"]["phases"][1]
    drive["limb_delay_steps"] = [12 if 2*j in keep(arm, side) else 0 for j in range(4)]
    require(original.righting.profile(d["profile"]) == d["profile"], "Invalid drive delay")
    relative = [12 if 2*j in keep(arm, 1) else 0 for j in range(4)]
    code = content_digest([r["points"], relative])
    return dict(r, program=code, timing=arm, repeat=repeat)


def schedule(route):
    require(type(route) is bool, "Unknown support role")
    panel = design()["programs"]
    base = original.records()
    rows = []
    for body in (2,) if route else BODIES:
        for i, label in enumerate(ANCHORS):
            for side in (SIGNS[i % 2],) if route else SIGNS:
                r = original.role(body, label, side, base, steps=18 if route else STEPS)
                d = r["declaration"]
                d["cell_id"] = d["cell_id"].replace("points_", "support_", 1)
                rows.append(dict(r, timing="anchor", repeat=False, precursor=None))
        if route:
            rows.append(sample(base, 2, 1, "keep_assigned", 0, original.NOMINAL, "upright"))
            limit = original.neighborhood(2, 0, original.NOMINAL)[1]
            rows.append(sample(base, 2, -1, "keep_other", 1, limit, "upper"))
            for arm in ARMS:
                rows.extend(sample(base, 2, s, arm, 0, original.NOMINAL) for s in SIGNS)
            rows.extend(sample(base, 2, s, ARMS[1], 0, original.NOMINAL, repeat=True) for s in SIGNS)
            continue
        for number, case in enumerate(panel):
            if case["body"] == body:
                offset = number % len(ARMS)
                for arm in ARMS[offset:] + ARMS[:offset]:
                    rows.extend(sample(base, body, s, arm, number, case["knots"]) for s in SIGNS)
    require(
        len(rows) == len({r["declaration"]["cell_id"] for r in rows}) == (17 if route else 104)
        and sum(r["decisions"] for r in rows) == (4926 if route else 49920),
        "Incomplete drive support schedule",
    )
    return rows


validate_report = timing.validate_report


def execute(route, run):
    specs = schedule(route)
    reports = [run(s) for s in specs]
    validate_report(specs, reports)
    return dict(reports=reports, route=route, design_sha256=DESIGN_SHA)


CATEGORIES = ("torso", "assigned", "opposite", "upper")
FIELDS = (
    ("command", "ctrl"), ("force", "actuator_force_nm"), ("pose", "qpos"),
    ("speed", "qvel"), ("prepared", "before_qpos"), ("prepared", "before_qvel"),
    ("contacts", "contacts"), ("load", "reactions"),
)


def requested(path, spec, *, catch_delay=None, catch_curve=None):
    profile = spec["declaration"]["profile"]
    expected = {p["id"]: p["pose"] for p in profile["phases"][:2]}
    windup, drive = expected["windup"], expected["drive"]
    held = keep(spec["timing"], spec["sign"])
    require(
        len(windup) == len(drive) == 8
        and profile["phases"][1]["limb_delay_steps"] == [12 if k in held else 0 for k in (0,2,4,6)],
        "Wrong target delay",
    )
    if catch_delay is not None:
        catch = profile["phases"][2]
        require(
            catch["id"] == "catch"
            and catch["limb_delay_steps"] == [12 if k in catch_delay else 0 for k in (0, 2, 4, 6)],
            "Wrong catch delay",
        )
        expected["catch"] = catch["pose"]
    starts = {}
    last = None
    with path.open("rb") as stream:
        for i, line in enumerate(stream):
            rec = json.loads(line)
            require(rec["outer_step"] == i, "Control order changed")
            stage = rec["skill"]
            if stage == "active":
                resolution = rec["command"]["resolution"]
                phase = resolution.get("sequence", {})
                stage = phase.get("phase_id", resolution["phase"])
                if stage in expected:
                    target = list(expected[stage])
                    if stage == "drive" and i*5+1 < starts.get(stage, i*5+1) + WINDOW:
                        for k in held:
                            target[k] = windup[k]
                    if stage == "catch" and i*5+1 < starts.get(stage, i*5+1) + WINDOW:
                        for k in catch_delay:
                            target[k] = drive[k]
                    if stage == "catch" and catch_curve is not None:
                        catch_curve(i + 1 - (starts.get(stage, i*5+1) - 1)//5, target, phase)
                    require(phase.get("normalized_targets") == target, "Wrong sequence target")
            if stage != last:
                require(stage not in starts, "Reentered a finished phase")
                starts[stage] = 5 * i + 1
                last = stage
    require(i == STEPS - 1 and starts["brake"] == 1681 and starts["stand"] == 1801, "Wrong skill horizon")
    return starts


def partition(event, direction):
    feet = {3, 7} if direction > 0 else {5, 9}
    x, y, z = event["center_of_mass"]
    parts = [[] for _ in CATEGORIES]
    loaded = set()
    for contact, reaction in zip(event["contacts"], event["reactions"], strict=True):
        a, b = contact["geom"]
        require((a == 0) != (b == 0) and max(a, b) in range(1, 10), "Unknown ground geometry")
        frame, u = contact["frame"], reaction["wrench"]
        require(len(frame) == 9 and len(u) == 6 and all(map(math.isfinite, frame + u)), "Bad reaction")
        sense = 1 if a == 0 else -1
        def component(axis, offset):
            return sense * math.fsum(u[offset + j] * frame[3*j + axis] for j in range(3))

        fy, fz, tx = component(1, 0), component(2, 0), component(0, 3)
        g = max(a, b)
        if fz > 0:
            loaded.add(g)
        group = 0 if g == 1 else 1 if g in feet else 2 if g % 2 else 3
        _, cy, cz = contact["position_m"]
        parts[group].append((cy-y)*fz - (cz-z)*fy + tx)
    impulse = [-direction * math.fsum(terms)/600.0 for terms in parts]
    require(all(map(math.isfinite, impulse)), "Nonfinite angular impulse")
    return loaded, impulse


def interval(start, finish, track, direction):
    if not start or not finish or not (1 < start <= finish <= STEPS * 5):
        return None
    values = track[start - 1:finish]
    members = {3, 7} if direction > 0 else {5, 9}
    before = track[start - 2][1]
    ready = members <= before
    above = [t[0] for t in values]
    bearing = [bool(members & t[1]) for t in values]
    keeps = [members <= t[1] for t in values]
    crossover = sorted({3, 5, 7, 9} - members)
    def first(flag):
        return next((i for i, row in enumerate(values, start) if flag(row)), None)

    integral = [math.fsum(axis) for axis in zip(*(t[2] for t in values), strict=True)]
    return dict(
        start=start, last=finish, solves=len(values), initial=sorted(before), both=ready,
        rotation=all(above), assigned=ready and all(bearing), joint=ready and all(bearing) and all(above),
        rotated=sum(above), supporting=sum(bearing), both_loaded=sum(keeps),
        first_foot_loss=first(lambda r: not members <= r[1]) if ready else None,
        both_absent=first(lambda r: not members & r[1]),
        first_transfer=first(lambda r: bool(r[1].intersection(crossover))),
        first_rotational_loss=first(lambda r: not r[0]),
        first_opposition=first(lambda r: math.fsum(r[2]) < 0),
        torso=sum(1 in r[1] for r in values),
        impulse_nms=dict(zip(CATEGORIES, integral, strict=True)),
    )


def windows(history, phases, direction, common, angles, signs, *, stagger=False):
    require(len(history) == STEPS * 5, "Incomplete support history")
    drive, catch = phases.get("drive"), phases.get("catch")
    end_drive = catch - 1 if catch is not None else None
    end_catch = catch + WINDOW - 1 if catch is not None else None

    def start_interval(at):
        return interval(at, at + WINDOW - 1 if at else None, history, direction)

    extra = {}
    if stagger:
        withdraw = phases.get("withdraw")
        extra.update(
            post_delay=start_interval(catch + WINDOW if catch else None),
            extended=interval(drive, catch + 2*WINDOW - 1 if catch else None, history, direction),
            through_phase=interval(drive, withdraw - 1 if withdraw else None, history, direction),
        )

    return dict(
        **extra,
        phases=phases, peak=timing.events(angles, signs, drive),
        common=start_interval(common), actual=start_interval(drive),
        released=start_interval(drive + WINDOW if drive else None),
        through_release=interval(drive, drive+2*WINDOW-1 if drive else None, history, direction),
        drive=interval(drive, end_drive, history, direction),
        through_catch=interval(drive, end_catch, history, direction),
        catch=interval(catch, end_catch, history, direction),
    )


def delivered(phase, peer, first, changed, allowed, common):
    order = first.get("command")
    if not common or not order or not changed or not set(changed) <= allowed:
        return False
    for times in (phase, peer):
        catch = times.get("catch")
        if not (times.get("windup") == 1 and times.get("drive") == common and catch):
            return False
        end = min(t for t in times.values() if t > catch)
        if catch - common < 2*WINDOW or end - catch < WINDOW or not common <= order < common+WINDOW:
            return False
    return ((order-1) % 5 == 0 and min(first.values()) >= order and first.get("prepared", STEPS*5+1) > order)


def history(paths, inputs, direction):
    require(set(paths) == set(inputs) == set(ARMS), "Need the complete four-arm comparison")
    clocks = {k: requested(paths[k] / "control.jsonl", inputs[k]) for k in ARMS}
    common = clocks["switch"].get("drive")
    traces = {k: [] for k in ARMS}
    angles = {k: [] for k in ARMS}
    signs = {k: [] for k in ARMS}
    different = {edge: {} for edge in EDGES}
    commands = {edge: [] for edge in EDGES}
    with ExitStack() as stack:
        streams = [map(json.loads, stack.enter_context((paths[k] / "solves.jsonl").open("rb"))) for k in ARMS]
        for i, packet in enumerate(zip(*streams, strict=True), 1):
            group = dict(zip(ARMS, packet, strict=True))
            for a, v in group.items():
                require(v["step"] == i and v["time_s"] == packet[0]["time_s"], "Mismatched support tick")
                angle, orientation = timing.tilt(v["qpos"], direction)
                angles[a].append(angle)
                signs[a].append(orientation)
                loaded, contribution = partition(v, direction)
                traces[a].append((angle >= timing.LIMIT and orientation == 1, loaded, contribution))
            for edge in EDGES:
                event = different[edge]
                if len(event) == 7:
                    continue
                left, right = (group[k] for k in edge)
                for name, field in FIELDS:
                    if name not in event and left[field] != right[field]:
                        event[name] = i
                        if name == "command":
                            commands[edge] = [n for n,(x,y) in enumerate(zip(left[field], right[field], strict=True)) if x != y]
    observations = {k: windows(traces[k], clocks[k], direction, common, angles[k], signs[k]) for k in ARMS}
    changes = []
    for a,b in EDGES:
        allowed = keep(a, direction) ^ keep(b, direction)
        first = different[a,b]
        order = commands[a,b]
        ok = delivered(clocks[a], clocks[b], first, order, allowed, common)
        changes.append(dict(left=a, right=b, changed=order, first=first, delivered=ok))
    return dict(sign=direction, observations=observations, edges=changes,
                delivered=all(r["delivered"] for r in changes))


def contrasts(specs, root):
    groups = collections.defaultdict(dict)
    for item in specs:
        if item["timing"] in ARMS and not item["repeat"] and item["start"] == "inverted":
            keys = groups[item["index"], item["sign"]]
            require(item["timing"] not in keys, "Repeated assignment")
            keys[item["timing"]] = item
    return [dict(index=i, **history({k: root/v["declaration"]["cell_id"] for k,v in arm.items()}, arm, sign))
            for (i, sign), arm in sorted(groups.items())]



def validate_contrast(c, index, side):
    require(c["index"] == index and c["sign"] == side, "Wrong support pairing")
    views = c["observations"]
    require(set(views) == set(ARMS) and len(c["edges"]) == len(EDGES), "Missing contrast")
    common = views["switch"]["phases"].get("drive")
    for edge, record in zip(EDGES, c["edges"], strict=True):
        arm, other = edge
        require(
            (record["left"], record["right"]) == edge
            and record["delivered"] is delivered(
                views[arm]["phases"], views[other]["phases"], record["first"], record["changed"],
                keep(arm, side) ^ keep(other, side), common),
            "Support delivery mismatch",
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
        for kind, origin in (("common", common), ("actual", v["phases"].get("drive"))):
            window = v[kind]
            require(
                bool(window) == bool(origin and 1 < origin <= STEPS*5-WINDOW+1),
                "Missing time window",
            )
            if window:
                require(
                    window["start"] == origin
                    and window["last"] == origin + WINDOW - 1
                    and window["solves"] == WINDOW
                    and window["assigned"] is (window["both"] and window["supporting"] == WINDOW)
                    and window["rotation"] is (window["rotated"] == WINDOW)
                    and window["joint"] is (window["rotation"] and window["assigned"])
                    and all(math.isfinite(x) for x in window["impulse_nms"].values()),
                    "Incorrect support window",
                )


def edge_result(cases, name, other):
    primary = [v for v in cases if v["phase"] == "drive"]
    require(len(primary) == 7 and len(cases) == 8, "Changed specificity control")
    complete = all(v["delivered"] for v in primary)
    clean = all(
        v["grade"]["clean"] and v["peer_clean"] and v["grade"]["reference_clean"]
        and not v["grade"]["eligibility_loss"] and not v["grade"]["prior_lead_loss"]
        for v in cases
    )
    def gains(kind):
        return sorted({v["body"] for v in primary if v["delivered"] and v[kind] == 1})

    def losses(kind):
        return [v["index"] for v in primary if v[kind] == -1]

    new = gains("rotation")
    together = sorted({v["body"] for v in primary
                       if v["delivered"] and v["rotation"] == 1 and v["joint"] == 1})
    priority = complete and clean and len(new) >= 2 and not losses("rotation")
    bearing = priority and len(together) >= 2 and not losses("joint") and not losses("support")
    return dict(
        arm=name, against=other, cases=cases, preserved=clean, delivered=complete,
        gains=new, losses=losses("rotation"), gained_support=gains("support"),
        lost_support=losses("support"), gained_joint=gains("joint"), lost_joint=losses("joint"),
        new_rotation_with_support=together, rotation_priority=priority, support_priority=bearing,
    )


def outcome(worker, clocks):
    return reduce_panel(worker, clocks, schedule(False), design()["programs"], DESIGN_SHA, ARMS,
                        validate_contrast, through=False)


def reduce_panel(worker, clocks, specs, programs, digest, arms, validate_pair, *, through, stagger=False):
    """Keep sign pairing and anchor comparisons identical across factorial studies."""
    edges = tuple(itertools.combinations(arms, 2))
    windows = ("common", "actual", "released", "through_release") if through else ("common", "actual")
    periods = ("actual", "released", "through_release", "drive", "through_catch")
    if stagger:
        require(through, "Catch comparison requires the original release windows")
        # Staggering intentionally allows one loaded foot during transfer.
        # Record two-foot readiness at the second interval separately.
        windows += ("drive", "catch", "through_catch", "extended")
        periods += ("catch", "post_delay", "extended", "through_phase")
    require(worker["route"] is False and worker["design_sha256"] == digest, "Unexpected worker")
    validate_report(specs, worker["reports"])
    refs = {b: {k: [] for k in ANCHORS} for b in BODIES}
    rows = collections.defaultdict(list)
    for s, row in zip(specs, worker["reports"], strict=True):
        if s["timing"] == "anchor":
            refs[s["body"]][s["label"]].append(row)
        else:
            rows[s["index"], s["timing"]].append(row)
    by_slot = {(x["index"], x["sign"]): x for x in clocks}
    require(len(by_slot) == len(clocks) == 16, "Incomplete signed support histories")
    checks = {e: [] for e in itertools.permutations(arms, 2)}
    confirm, superior, terminal = ({k: [] for k in arms} for _ in range(3))
    release = []
    for i, case in enumerate(programs):
        body = case["body"]
        paired = [by_slot[i,s] for s in SIGNS]
        for side, c in zip(SIGNS, paired, strict=True):
            validate_pair(c, i, side)
        grades = {}
        held = {}
        for k in arms:
            pair = rows[i,k]
            for c, r in zip(paired, pair, strict=True):
                obs = c["observations"][k]
                require(math.isclose(obs["peak"]["peak_angle"], r["peak"], rel_tol=0, abs_tol=1e-9),
                        "Unmatched peak angle")
            held[k] = {m: all(c["observations"][k][w] and c["observations"][k][w][m]
                              for w in windows for c in paired)
                       for m in ("rotation", "assigned", "joint")}
            grades[k] = {p: timing.compare_signs(pair, rows[i,p], refs[body]) for p in arms if p != k}
            rivals = list(grades[k].values())
            if all(v["terminal_pair"] for v in rivals):
                terminal[k].append(i)
            if any(v["rotation_lead"] or v["terminal_pair"] for v in rivals):
                confirm[k].append(i)
            if all(v["rotation_lead"] for v in rivals):
                superior[k].append(i)
            for period in periods:
                segments = [c["observations"][k][period] for c in paired]
                release.append(dict(
                    index=i, arm=k, period=period, complete=all(segments),
                    rotation=all(bool(t and t["rotation"]) for t in segments),
                    support=all(bool(t and t["assigned"]) for t in segments),
                    joint=all(bool(t and t["joint"]) for t in segments),
                ))
        for (k, p), items in checks.items():
            position = edges.index((k,p) if arms.index(k) < arms.index(p) else (p,k))
            def difference(kind):
                return int(held[k][kind])-int(held[p][kind])
            items.append(dict(
                index=i, body=body, phase=case["phase"], grade=grades[k][p],
                peer_clean=grades[p][k]["clean"],
                delivered=all(c["edges"][position]["delivered"] for c in paired),
                rotation=difference("rotation"), support=difference("assigned"), joint=difference("joint"),
            ))
    results = {e: edge_result(items, *e) for e, items in checks.items()}
    control, own, other, both = arms
    if through:
        for result in results.values():
            result["support_priority"] &= result["gains"] == result["new_rotation_with_support"]
    output = dict(
        comparisons=list(results.values()), windows=release,
        assigned_specific=results[own,control]["support_priority"] and results[both,other]["support_priority"],
        opposite_specific=results[other,control]["support_priority"] and results[both,own]["support_priority"],
        requires_confirmation=confirm, peak_leads=superior, terminal_pairs=terminal,
        training_data_authority=False, physical_acceptance_authority=False, release_authority=False,
    )
    if stagger:
        output["front_specific"] = output.pop("assigned_specific")
        output["rear_specific"] = output.pop("opposite_specific")
    elif through:
        output["hip_specific"] = output.pop("assigned_specific")
        output["knee_specific"] = output.pop("opposite_specific")
    return output


def coverage(rows, details, clocks, pairs):
    return pilot_coverage(rows, details, clocks, pairs, validate_contrast)


def pilot_coverage(rows, details, clocks, pairs, validate_pair):
    require(
        len(rows) == len(details) == 17 and len(clocks) == 2 and len(pairs) == 2, "Incomplete support pilot"
    )
    for c in clocks:
        validate_pair(c, 0, c["sign"])
    seen = collections.Counter()
    for row in rows:
        d = details[row["cell"]]
        if row["label"] in ANCHORS:
            seen[row["label"]] += 1
        elif row["decisions"] == STEPS:
            for name, start, count in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(
                    d["stages"][name]["at"] == start
                    and d["stages"][name]["solves"] == count
                    and d["boundaries"][name]["first_solve"] == start * 5 + 1,
                    "Broken skill handoff",
                )
            seen[str(row["sign"])] += 1
            seen["feedback"] += int("contact_feedback" in d["first"])
        elif row["cell"].endswith("_upper") and "withdrawal" in d["first"]:
            seen["withdrawal"] += 1
        elif row["cell"].endswith("_upright") and "upright" in d["first"]:
            seen["upright"] += 1
    require(
        all(seen[k] == 1 for k in (*ANCHORS, "withdrawal", "upright"))
        and seen["feedback"] > 0
        and seen["1"] == seen["-1"] == 5
        and all(q["grade_equal"] and not q["first"] for q in pairs)
        and {v["sign"] for v in clocks} == set(SIGNS)
        and all(v["delivered"] for v in clocks)
        and all(len(q["edges"]) == 6 for q in clocks),
        "Unverified support or repeat",
    )
    return dict(complete=True, counts=dict(seen))
