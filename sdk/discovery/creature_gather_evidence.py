"""Grade an observed change of support. Never infer a transfer from the target alone."""

from contextlib import ExitStack
import collections
import itertools
import json
import math

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SIGNS, admissible, STEPS
from creature_drive_delay import compare_signs, support, tilt, validate_report

ARMS = ("direct", "together", "transfer")
EDGES = tuple(itertools.combinations(ARMS, 2))
FIELDS = (
    ("command", "ctrl"), ("force", "joint_force_nm"), ("pose", "qpos"), ("speed", "qvel"),
    ("prepared", "before_qpos"), ("prepared", "before_qvel"), ("contacts", "contacts"), ("load", "reactions"),
)


def sequence(folder):
    result = []
    with (folder / "control.jsonl").open("rb") as f:
        for i, r in enumerate(map(json.loads, f)):
            require(r["outer_step"] == i and i < STEPS, "Gather control order")
            skill = "active" if i < 336 else "brake" if i < 360 else "stand"
            require(r["skill"] == skill, "Early handoff")
            if skill == "active":
                item = r["command"]["resolution"]["sequence"]
                result.append(item)
    require(i == STEPS - 1 and len(result) == 336, "Incomplete handoff")
    return result


def first_request(commands):
    return next((k * 5 + 1 for k, v in enumerate(commands) if v["phase_id"] == "unload"), None)


def edge(first, changed, request, previous_move, identical, sign, early):
    require(type(sign) is int and sign in SIGNS and type(early) is bool, "Invalid gather sign or onset")
    assigned = [0, 1, 4, 5] if sign == 1 else [2, 3, 6, 7]
    other = sorted(set(range(8)) - set(assigned))
    after = first.get("command")
    return (type(request) is int and after == request and 1 <= request <= 1680 and (request - 1) % 5 == 0
            and all(type(i) is int and request <= i <= 2400 for i in first.values())
            and first.get("prepared", 2401) > request and first.get("contacts", 2401) > request
            and identical and changed == (other if early else assigned)
            and (early or all(set(other) <= set(v) for v in previous_move) and len(previous_move) == 2))


def window(trace, start, sign):
    if start is None or start < 2 or start + 119 > 1680:
        return None
    feet = {3, 7} if sign == 1 else {5, 9}
    prior = trace[start - 2][0]
    all_feet = {3, 5, 7, 9}
    ready = set(prior) == all_feet
    readings = []
    for begin in (start, start + 60):
        loaded = feet.issubset(trace[begin - 2][0])
        samples = trace[begin - 1:begin + 59]
        require(len(samples) == 60, "Incomplete support interval")
        missing = next((i for i, (sites, _, _) in enumerate(samples, begin) if not feet.intersection(sites)), None)
        failed = next((i for i, (_, ok, _) in enumerate(samples, begin) if not ok), None)
        readings.append(dict(start=begin, both=loaded, first_unsupported=missing,
                             first_progress_loss=failed, impulse_nms=math.fsum(q[2] for q in samples)))
    held = ready and all(x["both"] and x["first_unsupported"] is None
                         and x["first_progress_loss"] is None for x in readings)
    return dict(prepared=prior, clear_four=ready, intervals=readings, retained=held)


def impulse(row, sign):
    # Integrate separately by body group so that a different order of summation
    # cannot hide an otherwise exact disagreement with the independent reader.
    groups = collections.defaultdict(list)
    for hit, wrench in zip(row["contacts"], row["reactions"], strict=True):
        part = max(hit["geom"])
        key = ("torso" if part == 1 else "upper" if not part % 2
               else "assigned" if part in (4-sign, 8-sign) else "other")
        groups[key].append((hit, wrench))
    result = []
    for pairs in groups.values():
        hits, reactions = zip(*pairs, strict=True)
        _, torque = support(dict(contacts=hits, reactions=reactions, center_of_mass=row["center_of_mass"]))
        result.append(-sign * torque / 600)
    return math.fsum(result)


def observe(body, sign, roles):
    require(set(roles) == set(ARMS), "Missing gather arm")
    prior = {a: sequence(roles[a]) for a in ARMS}
    times = {a: first_request(p) for a, p in prior.items()}
    trace = {a: [] for a in ARMS}
    edges = {pair: dict(left=pair[0], right=pair[1], first={}, changed=[], previous_move=[]) for pair in EDGES}
    with ExitStack() as stack:
        runs = [map(json.loads, stack.enter_context((roles[k] / "solves.jsonl").open("rb"))) for k in ARMS]
        before = {}
        for i, rows in enumerate(zip(*runs, strict=True), 1):
            frame = dict(zip(ARMS, rows, strict=True))
            for a, row in frame.items():
                require(row["step"] == i, "Gather solver order")
                sites, _ = support(row)
                angle, direction = tilt(row["qpos"], sign)
                trace[a].append((sites, direction > 0 and angle >= 5 + math.degrees(.05), impulse(row, sign)))
            for (left, right), item in edges.items():
                x, y = frame[left], frame[right]
                for name, field in FIELDS:
                    if name not in item["first"] and x[field] != y[field]:
                        item["first"][name] = i
                if item["first"].get("command") == i:
                    item["changed"] = [k for k in range(8) if x["ctrl"][k] != y["ctrl"][k]]
                    if before:
                        item["previous_move"] = [
                            [k for k in range(8) if before[a][k] != frame[a]["ctrl"][k]]
                            for a in (left, right)]
            before = {k: v["ctrl"] for k,v in frame.items()}
    require(i == 2400, "Incomplete gather history")
    for (left, right), item in edges.items():
        early = left == "direct"
        t = 1 if early else times[left]
        prefix = (early or (t is not None and t == times[right] and
                  prior[left][:(t-1)//5] == prior[right][:(t-1)//5]))
        item["delivered"] = edge(item["first"], item["changed"], t, item["previous_move"], prefix, sign, early)
    delivered = all(item["delivered"] for item in edges.values())
    # Keep the planned clock as well as any observed delay from the response screen.
    readings = {k: dict(planned=window(trace[k], 601, sign),
                        observed=window(trace[k], times["transfer"], sign)) for k in ARMS}
    return dict(body=body, sign=sign, onset=times, edges=list(edges.values()), delivered=delivered, windows=readings)


def check_clocks(clocks, route):
    require(type(route) is bool and [(q["body"], q["sign"]) for q in clocks]
            == [(b, s) for b in ((2,) if route else BODIES) for s in (-1, 1)], "Gather clocks")
    for c in clocks:
        require([(v["left"], v["right"]) for v in c["edges"]] == list(EDGES)
                and set(c["windows"]) == set(c["onset"]) == set(ARMS)
                and c["onset"]["direct"] is None
                and c["delivered"] is all(v["delivered"] for v in c["edges"]), "Gather edge accounting")


def coverage(rows, details, clocks, pairs, specs):
    check_clocks(clocks, True)
    validate_report(specs, rows)
    require(len(rows) == len(details) == len(specs) == 17 and len(pairs) == 2, "Gather pilot counts")
    seen = collections.Counter()
    for r in rows:
        d = details[r["cell"]]
        if r["label"] in ANCHORS:
            seen[r["label"]] += 1
        elif r["decisions"] == STEPS:
            for skill, tick, solves in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(d["stages"][skill]["at"] == tick and d["stages"][skill]["solves"] == solves
                        and d["boundaries"][skill]["first_solve"] == tick * 5 + 1, "Wrong gather handoff")
            seen[str(r["sign"])] += 1
            seen["feedback"] += int("contact_feedback" in d["first"])
        elif r["cell"].endswith("_upper") and "withdrawal" in d["first"]:
            seen["withdrawal"] += 1
        elif r["cell"].endswith("_upright") and "upright" in d["first"]:
            seen["upright"] += 1
    require(all(seen[k] == 1 for k in (*ANCHORS, "withdrawal", "upright"))
            and seen["1"] == seen["-1"] == 5 and seen["feedback"] > 0
            and all(v["grade_equal"] and not v["first"] for v in pairs)
            and all(v["delivered"] for v in clocks), "Gather pilot coverage")
    return dict(complete=True, counts=dict(seen))


def score(peers, anchors, clocks):
    """One unit per body. Different immediate predecessors never multiply a vote."""
    check_clocks(clocks, False)
    return compare_panel(peers, anchors, clocks, ARMS)


def compare_panel(peers, anchors, clocks, arms):
    """Apply identical paired criteria to a checked set of arms."""
    outcomes, leads, stands, repeat = [], [], [], []
    safe = True
    for b in BODIES:
        expected = {x for x in range(8) if (0, 1, 1, 3, 6, 6, 6, 6)[x] == b}
        group = peers[b]
        require(set(group) == set(arms) | {f"immediate_{k}" for k in expected}
                and set(anchors[b]) == set(ANCHORS), "Missing gather control")
        for pair in [*group.values(), *anchors[b].values()]:
            ok = admissible(pair)
            require(pair[0]["body"] == b, "Multiplied gather comparison")
            safe &= ok
        traces = [c for c in clocks if c["body"] == b]
        for a in arms:
            comparisons = {k: compare_signs(group[a], group[k], anchors[b])
                           for k in sorted(group) if k != a}
            finishes = all(r["eligible"] for r in group[a])
            above = [k for k, result in comparisons.items() if result["rotation_lead"]]
            lead = len(above) == len(comparisons)
            if lead:
                leads.append([b, a])
            if finishes:
                stands.append([b, a])
            if finishes or above:
                repeat.append([b, a])
            time_ok = all(c["delivered"] for c in traces)
            retained = all(c["windows"][a][q] is not None and c["windows"][a][q]["retained"]
                           for q in ("planned", "observed") for c in traces)
            outcomes.append(dict(body=b, arm=a, comparisons=comparisons, delivered=time_ok,
                                 lost=any(v["prior_lead_loss"] or v["eligibility_loss"] for v in comparisons.values()),
                                 strict_peak=lead, stand=finishes,
                                 new_terminal=finishes and all(not all(x["eligible"] for x in group[k])
                                                               for k in comparisons)
                                 and all(not all(x["eligible"] for x in pair) for pair in anchors[b].values()),
                                 retained=retained))
    priority = {}
    for a in arms:
        items = [v for v in outcomes if v["arm"] == a]
        permitted = safe and all(v["delivered"] and not v["lost"] for v in items)
        priority[a] = dict(peak=permitted and sum(v["strict_peak"] for v in items) >= 2,
                           terminal=permitted and sum(v["new_terminal"] for v in items) >= 2)
    return dict(outcomes=outcomes, peak_leads=leads, terminal_pairs=stands, requires_confirmation=repeat,
                clean=safe, priority=priority, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False)


def reduce(worker, clocks, specs, design):
    require(worker["design_sha256"] == design and worker["route"] is False
            and len(specs) == len(worker["reports"]) == 80, "Wrong gather report")
    validate_report(specs, worker["reports"])
    peers = {b: collections.defaultdict(list) for b in BODIES}
    anchors = {b: collections.defaultdict(list) for b in BODIES}
    for item, grade in zip(specs, worker["reports"], strict=True):
        b, a = item["body"], item["timing"]
        if a == "anchor":
            anchors[b][item["label"]].append(grade)
        else:
            key = f'immediate_{item["index"]}' if a == "immediate" else a
            peers[b][key].append(grade)
    return score(peers, anchors, clocks)
