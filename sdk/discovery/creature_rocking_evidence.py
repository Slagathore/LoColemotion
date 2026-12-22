"""Delivery, directional response and unchanged support vetoes on measured histories."""

import collections
import itertools
import math

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, STEPS
from creature_drive_delay import validate_report
import creature_compressed_evidence as old
import creature_gather_evidence as original

NEW = ("counter", "fore", "hind")
ORDER = old.ORDER + NEW
PULSES = ("push",) + NEW
EDGES = tuple(itertools.combinations(PULSES, 2))
LEVELS = (16, 24, 40, 49, 55)


def delivery(edge, onset, side):
    left, right = edge["left"], edge["right"]
    require((left, right) in EDGES and type(side) is int and side in (-1, 1), "Rocking contrast")
    carrier = {0, 1, 4, 5} if side == 1 else {2, 3, 6, 7}
    masks = dict(push=carrier, counter=set(range(8))-carrier, fore=set(range(4)), hind=set(range(4, 8)))
    needed = sorted(masks[left] ^ masks[right])
    t = onset[left]
    first = edge["first"]
    return bool(type(t) is int and 1 <= t <= 1680 and t % 5 == 1
                and onset[right] == first.get("command") == t
                and edge["common_prefix"] and edge["changed"] == needed
                and all(type(x) is int and t <= x <= 2400 for x in first.values())
                and all(first.get(k, 2401) > t for k in ("contacts", "prepared", "signed_zero")))


def response(commands, history, arm):
    require(len(commands) == 336 and len(history) == 2400, "Partial rocking history")
    keys = [c["phase_id"] for c in commands]
    def first(key):
        return keys.index(key)*5+1 if key in keys else None
    pulse, drive, bend = map(first, ("unload", "drive", "bend"))
    require(all(math.isfinite(v) for row in history for v in row), "Nonfinite attitude")
    def peak(series, offset):
        if not series:
            return None
        i = max(range(len(series)), key=lambda k: series[k][0])
        a, direction, roll, pitch = series[i]
        return dict(step=offset+i+1, angle=a, sign=direction, angular_x=roll, angular_y=pitch)
    valid = bool(pulse and bend and pulse < bend and
                 (pulse < (drive or 0) < bend if arm != "push" else drive is None))
    return dict(pulse=pulse, drive=drive, bend=bend, complete=valid, peak=peak(history, 0),
                first=[next((i for i, r in enumerate(history, 1) if r[0] >= d), None) for d in LEVELS],
                pulse_peak=peak(history[pulse-1:(drive or 2401)-1], pulse-1) if pulse and drive else None,
                before_drive=peak(history[:drive-1], 0) if drive else None,
                after_drive=peak(history[drive-1:], drive-1) if drive else None)


def observe(body, side, locations):
    require(set(locations) == set(ORDER), "Incomplete rocking programs")
    earlier = old.observe(body, side, {k: locations[k] for k in old.ORDER})
    samples = {a: [] for a in PULSES}
    def visit(arm, angle, direction, state):
        samples[arm].append((angle, direction, *state["qvel"][3:5]))
    actions, onset, edges, windows = old.collect(locations, side, PULSES, EDGES, visit)
    for edge in edges:
        edge["delivered"] = delivery(edge, onset, side)
    require(earlier["windows"]["push"] == windows["push"], "Push clock changed")
    signals = {a: response(actions[a], samples[a], a) for a in PULSES}
    return dict(body=body, sign=side, reference=earlier, onset=onset, edges=edges, signals=signals,
                windows={**earlier["windows"], **windows},
                delivered=earlier["delivered"] and all(e["delivered"] for e in edges)
                and all(v["complete"] for v in signals.values()))


def check(clocks, route):
    old.check([q["reference"] for q in clocks], route)
    for c in clocks:
        r = c["reference"]
        edges = c["edges"]
        require((c["body"], c["sign"]) == (r["body"], r["sign"])
                and set(c["onset"]) == set(c["signals"]) == set(PULSES)
                and all(c["onset"][k] == c["signals"][k]["pulse"] for k in PULSES)
                and set(c["windows"]) == set(ORDER)
                and all(c["windows"][k] == v for k, v in r["windows"].items())
                and [(e["left"], e["right"]) for e in edges] == list(EDGES)
                and all(e["delivered"] is delivery(e, c["onset"], c["sign"]) for e in edges)
                and c["delivered"] is (r["delivered"] and all(x["delivered"] for x in edges)
                                       and all(x["complete"] for x in c["signals"].values())),
                "Wrong clocks, references or effect attribution")


def coverage(rows, details, clocks, pairs, specs):
    check(clocks, True)
    validate_report(specs, rows)
    require(len(specs) == len(rows) == len(details) == 41 and len(pairs) == 10, "Wrong rocking pilot")
    names = {v["cell"] for v in rows[:27]}
    earlier = old.coverage(rows[:27], {k: details[k] for k in names},
                           [q["reference"] for q in clocks], pairs[:4], specs[:27])
    counts = collections.Counter(earlier["counts"])
    for r in rows[27:]:
        d = details[r["cell"]]
        if r["decisions"] == STEPS:
            for mode, at, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(d["stages"][mode]["at"] == at and d["stages"][mode]["solves"] == n
                        and d["boundaries"][mode]["first_solve"] == 5*at+1, "Rocking skill boundary")
            counts[str(r["sign"])] += 1
            counts["feedback"] += int("contact_feedback" in d["first"])
        elif r["cell"].endswith("_upper") and "withdrawal" in d["first"]:
            counts["withdrawal"] += 1
        elif r["cell"].endswith("_upright") and "upright" in d["first"]:
            counts["upright"] += 1
    require(counts["withdrawal"] == counts["upright"] == 3 and counts["1"] == counts["-1"] == 15
            and counts["feedback"] > earlier["counts"]["feedback"]
            and all(x["grade_equal"] and not x["first"] and not x["changed_eligibility"] for x in pairs)
            and all(c["delivered"] for c in clocks), "Rocking pilot incomplete")
    return dict(complete=True, counts=dict(counts))


def reduce(worker, clocks, specs, digest):
    check(clocks, False)
    reports = worker["reports"]
    require(worker["design_sha256"] == digest and worker["route"] is False
            and len(specs) == len(reports) == 128, "Wrong rocking panel")
    validate_report(specs, reports)
    peers = {b: collections.defaultdict(list) for b in BODIES}
    anchors = {b: collections.defaultdict(list) for b in BODIES}
    for role, grade in zip(specs, reports, strict=True):
        b, k = role["body"], role["timing"]
        if k == "anchor":
            anchors[b][role["label"]].append(grade)
        else:
            peers[b]["immediate_" + str(role["index"]) if k == "immediate" else k].append(grade)
    controls = {b: {k: rows for k, rows in group.items() if k not in NEW} for b, group in peers.items()}
    prior = [c["reference"] for c in clocks]
    old_arms = {b: {k: rows for k, rows in group.items() if k not in old.NEW}
                for b, group in controls.items()}
    first = original.score(old_arms, anchors, [c["reference"] for c in prior])
    second = dict(original.compare_panel(controls, anchors, prior, old.ORDER), earlier=first)
    return dict(original.compare_panel(peers, anchors, clocks, ORDER), earlier=second)
