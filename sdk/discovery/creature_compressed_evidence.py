"""Keep the original comparison and independently record each supporting stroke."""

import collections
from contextlib import ExitStack
import itertools
import json
import math
import struct

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, STEPS
import creature_gather_evidence as prior
from creature_drive_delay import validate_report, tilt, support

NEW = ("lift", "return", "push")
ORDER = prior.ARMS + NEW
EDGES = tuple(itertools.combinations(NEW, 2))
SOURCES = ("assigned", "opposite", "upper", "torso")


def parts(row, side):
    bucket = {name: dict(contacts=[], reactions=[], center_of_mass=row["center_of_mass"]) for name in SOURCES}
    for hit, force in zip(row["contacts"], row["reactions"], strict=True):
        b = max(hit["geom"])
        part = "torso" if b == 1 else "upper" if b % 2 == 0 else "assigned" if b in (4-side, 8-side) else "opposite"
        bucket[part]["contacts"].append(hit)
        bucket[part]["reactions"].append(force)
    return {k: -side*support(v)[1]/600 for k, v in bucket.items()}


def periods(trace, impulses, start, side):
    value = prior.window(trace, start, side)
    if value:
        for window in value["intervals"]:
            offset = window["start"] - 1
            block = impulses[offset:offset+60]
            require(len(block) == 60, "Lost impulse source")
            window["sources_nms"] = {k: math.fsum(z[k] for z in block) for k in SOURCES}
    return value


def stroke(edge, onset, sign):
    """Compare applied inputs at the first second-stage command, including unrelated bits."""
    left, right = edge["left"], edge["right"]
    require((left, right) in EDGES and type(sign) is int and sign in (-1, 1), "Unexpected stroke")
    t = onset[left]
    first = edge["first"]
    if type(t) is not int or not 1 <= t <= 1680 or t % 5 != 1 or t != onset[right]:
        return False
    if not edge["common_prefix"] or any(type(v) is not int or not t <= v <= 2400 for v in first.values()):
        return False
    assigned = [0, 1, 4, 5] if sign > 0 else [2, 3, 6, 7]
    other = [i for i in range(8) if i not in assigned]
    expected = list(range(8)) if right == "return" else other if left == "lift" else assigned
    return (first.get("command") == t and first.get("contacts", 2401) > t and first.get("prepared", 2401) > t
            and first.get("signed_zero", 2401) > t and edge["changed"] == expected)


def collect(roles, sign, arms, comparisons, visit=None, *, switch=None, planned=601):
    """Stream one matched group, preserving every difference before scoring."""
    controls = {a: prior.sequence(roles[a]) for a in arms}
    times = {a: (prior.first_request(controls[a]) if switch is None else switch(a, controls[a]))
             for a in arms}
    trace = {a: [] for a in arms}
    impulses = {a: [] for a in arms}
    edges = []
    for x, y in comparisons:
        n = (times[x]-1)//5 if times[x] is not None else 336
        edges.append(dict(left=x, right=y, first={}, changed=[], previous_move=[],
                          common_prefix=controls[x][:n] == controls[y][:n]))
    with ExitStack() as stack:
        streams = [map(json.loads, stack.enter_context((roles[k] / "solves.jsonl").open("rb"))) for k in arms]
        before = {}
        for i, rows in enumerate(zip(*streams, strict=True), 1):
            frame = dict(zip(arms, rows, strict=True))
            for a, row in frame.items():
                require(row["step"] == i and i <= 2400, "Unexpected compression clock")
                sites, _ = support(row)
                angle, direction = tilt(row["qpos"], sign)
                if visit is not None:
                    visit(a, angle, direction, row)
                part = parts(row, sign)
                trace[a].append((sites, direction > 0 and angle >= 5 + math.degrees(.05), math.fsum(part.values())))
                impulses[a].append(part)
            for edge in edges:
                x, y = frame[edge["left"]], frame[edge["right"]]
                first = edge["first"]
                for name, field in (*prior.FIELDS, ("actuator", "actuator_force_nm")):
                    if name not in first and x[field] != y[field]:
                        first[name] = i
                if first.get("command") == i:
                    edge["changed"] = [k for k in range(8) if x["ctrl"][k] != y["ctrl"][k]]
                    if before:
                        edge["previous_move"] = [
                            [k for k in range(8) if before[arm][k] != frame[arm]["ctrl"][k]]
                            for arm in (edge["left"], edge["right"])]
                if "signed_zero" not in first and any(u == v == 0. and struct.pack("d", u) != struct.pack("d", v)
                                                      for u, v in zip(x["ctrl"], y["ctrl"], strict=True)):
                    first["signed_zero"] = i
            before = {name: row["ctrl"] for name, row in frame.items()}
    require(all(len(z) == 2400 for z in trace.values()), "Incomplete supporting stroke")
    records = {k: dict(planned=periods(trace[k], impulses[k], planned, sign),
                       observed=periods(trace[k], impulses[k], times[k], sign)) for k in arms}
    return controls, times, edges, records


def measured(roles, sign):
    _, times, edges, records = collect(roles, sign, NEW, EDGES)
    for e in edges:
        e["delivered"] = stroke(e, times, sign)
    return times, edges, records


def observe(body, side, locations):
    require(set(locations) == set(ORDER), "Missing supporting stroke")
    ref = prior.observe(body, side, {k: locations[k] for k in prior.ARMS})
    times, edges, windows = measured(locations, side)
    return dict(body=body, sign=side, reference=ref, onset=times, edges=edges,
                windows={**ref["windows"], **windows},
                delivered=ref["delivered"] and all(e["delivered"] for e in edges))


def check(clocks, route):
    prior.check_clocks([c["reference"] for c in clocks], route)
    for c in clocks:
        ref = c["reference"]
        require((c["body"], c["sign"]) == (ref["body"], ref["sign"])
                and set(c["onset"]) == set(NEW) and set(c["windows"]) == set(ORDER)
                and all(c["windows"][a] == ref["windows"][a] for a in prior.ARMS)
                and [(e["left"], e["right"]) for e in c["edges"]] == list(EDGES)
                and all(e["delivered"] is stroke(e, c["onset"], c["sign"]) for e in c["edges"])
                and c["delivered"] is (ref["delivered"] and all(e["delivered"] for e in c["edges"])),
                "Changed stroke comparison")


def coverage(rows, details, clocks, pairs, specs):
    check(clocks, True)
    validate_report(specs, rows)
    require(len(rows) == len(details) == len(specs) == 27 and len(pairs) == 4, "Wrong compressed pilot")
    keep = [c["reference"] for c in clocks]
    names = {q["cell"] for q in rows[:17]}
    earlier = prior.coverage(rows[:17], {n: details[n] for n in names}, keep, pairs[:2], specs[:17])
    counts = collections.Counter(earlier["counts"])
    for row in rows[17:]:
        item = details[row["cell"]]
        if row["decisions"] == STEPS:
            for mode, step, solves in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(item["stages"][mode]["at"] == step and item["stages"][mode]["solves"] == solves
                        and item["boundaries"][mode]["first_solve"] == step * 5 + 1, "Compression handoff")
            counts[str(row["sign"])] += 1
            counts["feedback"] += int("contact_feedback" in item["first"])
        elif row["cell"].endswith("_upper") and "withdrawal" in item["first"]:
            counts["withdrawal"] += 1
        elif row["cell"].endswith("_upright") and "upright" in item["first"]:
            counts["upright"] += 1
    require(all(counts[k] == 1 for k in ANCHORS) and counts["1"] == counts["-1"] == 9
            and counts["withdrawal"] == counts["upright"] == 2 and counts["feedback"] > earlier["counts"]["feedback"]
            and all(x["grade_equal"] and not x["first"] and not x["changed_eligibility"] for x in pairs)
            and all(c["delivered"] for c in clocks), "Incomplete compressed route")
    return dict(complete=True, counts=dict(counts))


def reduce(worker, clocks, specs, design):
    check(clocks, False)
    reports = worker["reports"]
    require(worker["design_sha256"] == design and worker["route"] is False
            and len(specs) == len(reports) == 104, "Wrong compression panel")
    validate_report(specs, reports)
    peers = {b: collections.defaultdict(list) for b in BODIES}
    anchors = {b: collections.defaultdict(list) for b in BODIES}
    for spec, report in zip(specs, reports, strict=True):
        b, arm = spec["body"], spec["timing"]
        if arm == "anchor":
            anchors[b][spec["label"]].append(report)
        else:
            k = "immediate_" + str(spec["index"]) if arm == "immediate" else arm
            peers[b][k].append(report)
    old = {b: {k: v for k, v in arms.items() if k not in NEW} for b, arms in peers.items()}
    earlier = prior.score(old, anchors, [c["reference"] for c in clocks])
    return dict(prior.compare_panel(peers, anchors, clocks, ORDER), earlier=earlier)
