"""Require fresh counter arms, early numerical delivery and unchanged standing vetoes."""

import collections

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, STEPS
from creature_drive_delay import validate_report
import creature_compressed_evidence as stream
import creature_rocking_evidence as old
import creature_gather_evidence as original

NEW = ("front", "front_lag", "rear", "rear_lag")
ORDER = old.ORDER + NEW
PULSES = ("counter",) + NEW
DELAY = (("front", "front_lag"), ("rear", "rear_lag"))
EDGES = tuple(("counter", name) for name in NEW) + DELAY


def change(arm, commands):
    phase = "drive" if arm == "counter" else "lead"
    return next((5*i+1 for i, c in enumerate(commands) if c["phase_id"] == phase), None)


def signal(commands, trace, arm):
    # Report the same rotation landmarks relative to the first new request.
    # Retain the actual follow-through and neutral clocks independently.
    labels = {"lead": "drive", "drive": "bend"} if arm in NEW else {}
    view = [dict(c, phase_id=labels.get(c["phase_id"], c["phase_id"])) for c in commands]
    r = old.response(view, trace, arm)
    r["switch"] = r.pop("drive")
    r["follow"] = r.pop("bend")
    r["neutral"] = next((5*i+1 for i, c in enumerate(commands) if c["phase_id"] == "neutral"), None)
    p, t, n, f = (r[k] for k in ("pulse", "switch", "neutral", "follow"))
    timing = f is None if arm in ("front", "rear") else bool(f and n and t and t < f < n)
    r["complete"] = bool(p and t and n and p < t < n and timing)
    return r


def delivery(edge, onset, body, sign, expected):
    left, right = edge["left"], edge["right"]
    require((left, right) in EDGES and type(sign) is int and sign in (-1, 1)
            and type(body) is int and body in (*BODIES, 2), "Unexpected axial contrast")
    direction = edge["direction"]
    require(len(direction) == 8 and all(type(v) is int and abs(v) <= 1 for v in direction),
            "Invalid first motion")
    if (left, right) in DELAY:
        t = edge["first"].get("command")
        if not (type(t) is int and 721 <= t <= 836 and t % 5 == 1):
            return False
        # The lagged knees retain the counter targets. One knee on the
        # initially loaded bank already has the same target in both arms.
        loaded = (3 if sign > 0 else 1) + (4 if left == "rear" else 0)
        intended = 1 if left == "rear" else -1
        knees = [direction[i] for i in (1, 3, 5, 7) if i != loaded]
        return (onset[left] == onset[right] == 721 and edge["common_prefix"]
                and edge["changed"] == [i for i, v in enumerate(direction) if v]
                and intended in knees and all(v in (0, intended) for v in knees)
                and all(type(v) is int and t <= v <= 2400 for v in edge["first"].values())
                and all(edge["first"].get(k, 2401) > t for k in ("prepared", "contacts", "signed_zero")))
    proof = expected[f"{body}.{sign}.{right}"]
    t, motion = proof["solve"], proof["direction"]
    require(type(t) is int and 721 <= t <= 836 and t % 5 == 1
            and len(motion) == 8 and any(motion)
            and all(type(x) is int and abs(x) <= 1 for x in motion), "Missing prospective effect")
    first = edge["first"]
    return (onset[left] == onset[right] == 721 and first.get("command") == t
            and edge["changed"] == [i for i, d in enumerate(motion) if d]
            and edge["direction"] == motion and edge["common_prefix"]
            and all(type(n) is int and t <= n <= 2400 for n in first.values())
            and all(first.get(key, 2401) > t for key in ("prepared", "contacts", "signed_zero")))


def observe(body, side, locations, expected):
    require(set(locations) == set(ORDER), "Incomplete axial programs")
    prior = old.observe(body, side, {k: locations[k] for k in old.ORDER})
    samples = {arm: [] for arm in PULSES}
    controls = {arm: [] for arm in PULSES}

    def visit(arm, angle, direction, state):
        samples[arm].append((angle, direction, *state["qvel"][3:5]))
        controls[arm].append(state["ctrl"])

    actions, onset, edges, marks = stream.collect(locations, side, PULSES, EDGES, visit,
                                                   switch=change, planned=721)
    for edge in edges:
        t = edge["first"].get("command")
        row = edge["direction"] = [0]*8
        if t:
            left, right = (controls[edge[k]][t-1] for k in ("left", "right"))
            for n, (x, y) in enumerate(zip(left, right, strict=True)):
                row[n] = int(y > x) - int(x > y)
        edge["delivered"] = delivery(edge, onset, body, side, expected)
    signals = {a: signal(actions[a], samples[a], a) for a in PULSES}
    windows = dict(prior["windows"], **{a: marks[a] for a in NEW})
    return dict(body=body, sign=side, reference=prior, onset=onset, edges=edges, signals=signals,
                windows=windows, counter_at_switch=marks["counter"], delivered=prior["delivered"]
                and all(e["delivered"] for e in edges) and all(x["complete"] for x in signals.values()))


def check(clocks, route, expected):
    old.check([q["reference"] for q in clocks], route)
    for c in clocks:
        r = c["reference"]
        edges = c["edges"]
        require((c["body"], c["sign"]) == (r["body"], r["sign"])
                and set(c["onset"]) == set(c["signals"]) == set(PULSES)
                and all(c["onset"][k] == c["signals"][k]["switch"] for k in PULSES)
                and set(c["windows"]) == set(ORDER)
                and all(c["windows"][k] == v for k, v in r["windows"].items())
                and [(e["left"], e["right"]) for e in edges] == list(EDGES)
                and all(e["delivered"] is delivery(e, c["onset"], c["body"], c["sign"], expected) for e in edges)
                and c["delivered"] is (r["delivered"] and all(x["delivered"] for x in edges)
                                       and all(x["complete"] for x in c["signals"].values())),
                "Wrong axial comparison or effect")


def coverage(rows, details, clocks, pairs, specs, expected):
    check(clocks, True, expected)
    validate_report(specs, rows)
    require(len(specs) == len(rows) == len(details) == 59 and len(pairs) == 18, "Wrong axial pilot")
    names = {v["cell"] for v in rows[:41]}
    earlier = old.coverage(rows[:41], {k: details[k] for k in names},
                           [q["reference"] for q in clocks], pairs[:10], specs[:41])
    counts = collections.Counter(earlier["counts"])
    for r in rows[41:]:
        d = details[r["cell"]]
        if r["decisions"] == STEPS:
            for mode, at, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(d["stages"][mode]["at"] == at and d["stages"][mode]["solves"] == n
                        and d["boundaries"][mode]["first_solve"] == 5*at+1, "Axial skill boundary")
            counts[str(r["sign"])] += 1
            counts["feedback"] += int("contact_feedback" in d["first"])
        elif r["cell"].endswith("_upper") and "withdrawal" in d["first"]:
            counts["withdrawal"] += 1
        elif r["cell"].endswith("_upright") and "upright" in d["first"]:
            counts["upright"] += 1
    require(counts["withdrawal"] == counts["upright"] == 4 and counts["1"] == counts["-1"] == 23
            and counts["feedback"] > earlier["counts"]["feedback"]
            and all(x["grade_equal"] and not x["first"] and not x["changed_eligibility"] for x in pairs)
            and all(c["delivered"] for c in clocks), "Axial pilot incomplete")
    return dict(complete=True, counts=dict(counts))


def reduce(worker, clocks, specs, digest, expected):
    check(clocks, False, expected)
    reports = worker["reports"]
    require(worker["design_sha256"] == digest and worker["route"] is False
            and len(specs) == len(reports) == 160, "Wrong axial panel")
    validate_report(specs, reports)
    peers = {b: collections.defaultdict(list) for b in BODIES}
    anchors = {b: collections.defaultdict(list) for b in BODIES}
    for role, grade in zip(specs, reports, strict=True):
        b, k = role["body"], role["timing"]
        if k == "anchor":
            anchors[b][role["label"]].append(grade)
        else:
            peers[b]["immediate_" + str(role["index"]) if k == "immediate" else k].append(grade)
    ancestor = dict(worker, reports=reports[:128])
    earlier = old.reduce(ancestor, [c["reference"] for c in clocks], specs[:128], digest)
    return dict(original.compare_panel(peers, anchors, clocks, ORDER), earlier=earlier)
