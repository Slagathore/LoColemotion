"""One change to the windup deadline, with catch and withdrawal held fixed."""

import collections
import hashlib
import json
import math
from pathlib import Path

import creature_control_points as original
from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SIGNS, STEPS, SEED, content_digest

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_drive_delay_design_v1.json"
PLAN = HERE / "creature_drive_delay_v1.json"
TIMINGS = ("original", "delayed")
DESIGN_SHA = "99e3f19a7fe42ab2aacae257e30a66b9b0da10c41cd235d1095d7c08ec2bb3cb"


def design():
    raw = DESIGN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DESIGN_SHA, "Drive timing design changed")
    value = json.loads(raw)
    for evidence in value["antecedents"]:
        file = HERE.parent.parent / evidence["path"]
        require(hashlib.sha256(file.read_bytes()).hexdigest() == evidence["sha256"], "Unbound drive evidence")
    require(
        value["bodies"] == list(BODIES)
        and value["controls"] == list(ANCHORS)
        and value["signs"] == list(SIGNS)
        and value["route_seed"] == SEED
        and value["delay_steps"] == 12
        and value["steps"] == STEPS,
        "Changed exposed panel",
    )
    return value


def panel():
    cases = design()["programs"]
    require(
        len(cases) == len({(x["body"], x["program"]) for x in cases}) == 8
        and sum(len(x["members"]) for x in cases) == 28
        and [x["body"] for x in cases] == [0, 1, 1, 3, 6, 6, 6, 6]
        and cases == sorted(cases, key=lambda v: (v["body"], v["program"]))
        and collections.Counter(x["phase"] for x in cases) == {"drive": 7, "catch": 1}
        and all(content_digest(original.projected(x["knots"])) == x["program"] for x in cases),
        "Duplicate or changed precursor programs",
    )
    return cases


def example(base, body, sign, timing, number, knots, start="inverted", repeat=False):
    require(
        timing in TIMINGS
        and type(number) is int
        and number >= 0
        and type(repeat) is bool
        and (not repeat or (body == 2 and timing == "delayed" and start == "inverted")),
        "Unexpected timing or repeat",
    )
    long = start == "inverted"
    s = original.role(
        body, "fixed", sign, base, cycle=0, index=0, knots=knots, start=start, steps=STEPS if long else 18
    )
    decl = s["declaration"]
    side = "p" if sign > 0 else "n"
    suffix = "_again" if repeat else ""
    decl["cell_id"] = f"delay_{body}_{number}_{timing}{suffix}_{side}_{start}"
    s.update(cycle=None, index=number, precursor=s["program"], timing=timing, repeat=repeat)
    if timing == "delayed":
        # Keep the control points and every pose predicate. No second search.
        profile = decl["profile"]
        for i, shift in enumerate((12, -12)):
            for field in ("minimum_hold_steps", "maximum_hold_steps"):
                profile["phases"][i][field] += shift
            s["points"][i][-1] += shift
        require(original.righting.profile(profile) == profile, "Unusable timing offset")
        s["program"] = content_digest(s["points"])
    return s


def schedule(route):
    require(type(route) is bool, "Need a finite role")
    result = []
    base = original.records()
    cases = panel()
    for body in (2,) if route else BODIES:
        for i, label in enumerate(ANCHORS):
            for sign in (SIGNS[i % 2],) if route else SIGNS:
                role = original.role(body, label, sign, base, steps=18 if route else STEPS)
                decl = role["declaration"]
                decl["cell_id"] = decl["cell_id"].replace("points_", "delay_", 1)
                result.append(dict(role, timing="anchor", repeat=False, precursor=None))
        if route:
            result.append(example(base, 2, 1, "delayed", 0, original.NOMINAL, "upright"))
            limit = original.neighborhood(2, 0, original.NOMINAL)[1]
            result.append(example(base, 2, -1, "delayed", 1, limit, "upper"))
            for timing in TIMINGS:
                result.extend(example(base, 2, sign, timing, 0, original.NOMINAL) for sign in SIGNS)
            result.extend(
                example(base, 2, sign, "delayed", 0, original.NOMINAL, repeat=True) for sign in SIGNS
            )
            continue
        for number, case in enumerate(cases):
            if case["body"] != body:
                continue
            for timing in TIMINGS if number % 2 == 0 else TIMINGS[::-1]:
                for sign in SIGNS:
                    result.append(example(base, body, sign, timing, number, case["knots"]))
    require(
        len(result) == len({v["declaration"]["cell_id"] for v in result}) == (13 if route else 72)
        and sum(v["decisions"] for v in result) == (3006 if route else 34560),
        "Incomplete drive experiment",
    )
    return result


def validate_report(specs, reports):
    for s, row in zip(specs, reports, strict=True):
        require(
            all(s[k] == row[k] for k in ("body", "sign", "program", "label", "decisions"))
            and s["declaration"]["cell_id"] == row["cell"]
            and row["steps"] == 5 * row["decisions"],
            "Mixed timing or cell",
        )
        if s["decisions"] == STEPS:
            original.signed(row)


def execute(route, run):
    specs = schedule(route)
    reports = [run(s) for s in specs]
    validate_report(specs, reports)
    return dict(reports=reports, route=route, design_sha256=DESIGN_SHA)


LIMIT = math.degrees(0.05) + 5.0


def switches(path):
    times = {}
    previous = None
    with path.open("rb") as stream:
        for i, line in enumerate(stream):
            rec = json.loads(line)
            require(rec["outer_step"] == i, "Control clock drift")
            stage = rec["skill"]
            if stage == "active":
                r = rec["command"]["resolution"]
                stage = r.get("sequence", {}).get("phase_id", r["phase"])
            if stage != previous:
                require(stage not in times, "Duplicated phase onset")
                times[stage] = 5 * i + 1
                previous = stage
    require(
        i == STEPS - 1 and times["brake"] == 1681 and times["stand"] == 1801, "Wrong active or stance handoff"
    )
    return times


def support(row):
    parts = []
    upward = set()
    _, y, z = row["center_of_mass"]
    for h, w in zip(row["contacts"], row["reactions"], strict=True):
        a, b = h["geom"]
        require((a == 0) != (b == 0), "Non-ground interaction")
        sign = 1 if a == 0 else -1
        frame = h["frame"]
        u = w["wrench"]

        def axis(i, start=0):
            return sign * math.fsum(u[t + start] * frame[i + 3 * t] for t in range(3))

        fy, fz = axis(1), axis(2)
        if fz > 0:
            upward.add(max(a, b))
        _, cy, cz = h["position_m"]
        parts.append((cy - y) * fz - (cz - z) * fy + axis(0, 3))
    return sorted(upward), math.fsum(parts)


def tilt(q, sign):
    w, x, y, z = q[3:7]
    require(all(math.isfinite(v) for v in (w, x, y, z)), "Nonfinite roll")
    scalar = sign * (w * x + y * z)
    angle = math.degrees(math.acos(max(-1.0, min(1.0, 2 * (x * x + y * y) - 1.0))))
    return angle, int(scalar > 0) - int(scalar < 0)


def events(angles, signs, start):
    require(len(angles) == len(signs) == STEPS * 5, "Incomplete handoff trace")
    over = [s == 1 and a >= LIMIT for a, s in zip(angles, signs, strict=True)]
    reached = next((i for i, ok in enumerate(over, 1) if ok), None)
    lost = next((i for i, ok in enumerate(over, 1) if reached and i > reached and not ok), None)
    peak = angles.index(max(angles))
    valid = start is not None and 1 <= start <= len(angles) - 59
    held = over[start - 1 : start + 59] if valid else []
    return dict(
        first=reached,
        returned=lost,
        peak_at=peak + 1,
        peak_angle=angles[peak],
        peak_sign=signs[peak],
        final_sign=signs[-1],
        retained=valid and all(held),
        samples_above=sum(held),
        at_end=angles[start + 58] if valid else None,
    )


def delivery(left, right, first):
    if not all(k in clock for clock in (left, right) for k in ("windup", "drive", "catch")):
        return False
    onset = left["drive"]
    delay = right["drive"] - onset
    change = first.get("command")
    if change is None:
        return False
    return (
        left["windup"] == right["windup"] == 1
        and delay in (55, 60, 65)
        and abs(left["catch"] - right["catch"]) <= 10
        and onset <= change <= onset + min(60, delay - 1)
        and (change - 1) % 5 == 0
        and all(i >= change for i in first.values())
        and first.get("prepared", 2401) > change
    )


def compare_history(left, right, sign):
    a, b = [switches(f / "control.jsonl") for f in (left, right)]
    start = a.get("drive")
    first = {}
    snapshots = [[], []]
    azimuth = [[], []]
    angles = [[], []]
    moments = [[], []]
    with (left / "solves.jsonl").open("rb") as f, (right / "solves.jsonl").open("rb") as g:
        for i, (x, y) in enumerate(zip(map(json.loads, f), map(json.loads, g), strict=True), 1):
            require(x["step"] == y["step"] == i and x["time_s"] == y["time_s"], "Crossed solve")
            for k, field in (
                ("command", "ctrl"),
                ("force", "actuator_force_nm"),
                ("pose", "qpos"),
                ("speed", "qvel"),
                ("prepared", "before_qpos"),
                ("prepared", "before_qvel"),
                ("contacts", "contacts"),
                ("load", "reactions"),
            ):
                if k not in first and x[field] != y[field]:
                    first[k] = i
            for j, v in enumerate((x, y)):
                value, side = tilt(v["qpos"], sign)
                angles[j].append(value)
                azimuth[j].append(side)
                if start is not None and start <= i < start + 60:
                    geom, torque = support(v)
                    moments[j].append(-sign * torque / 600.0)
                    snapshots[j].append(geom)
    results = []
    for j in (0, 1):
        samples = snapshots[j]
        score = events(angles[j], azimuth[j], start)
        score.update(
            loaded_at_entry=samples[0] if samples else [],
            loaded_at_end=samples[-1] if samples else [],
            torso_loaded=sum(1 in m for m in samples),
            any_foot=sum(bool(set(m) & {3, 5, 7, 9}) for m in samples),
            assigned_impulse_nms=math.fsum(moments[j]),
        )
        results.append(score)
    lost, later = (s["returned"] for s in results)
    return dict(
        original=a,
        delayed=b,
        first_difference=first,
        delivered=delivery(a, b, first),
        observations=results,
        lost_shift_solves=later - lost if lost and later else None,
    )


def contrasts(specs, root):
    selected = collections.defaultdict(dict)
    for q in specs:
        if q["timing"] in TIMINGS and not q["repeat"] and q["start"] == "inverted":
            group = selected[q["index"], q["sign"]]
            require(q["timing"] not in group, "Repeated timing input")
            group[q["timing"]] = root / q["declaration"]["cell_id"]
    return [
        dict(index=n, sign=sign, **compare_history(arms["original"], arms["delayed"], sign))
        for (n, sign), arms in sorted(selected.items())
    ]


def compare_signs(left, right, anchors):
    require(set(anchors) == set(ANCHORS), "Incomplete anchor set")
    clean = original.admissible(left)
    other_clean = original.admissible(right)
    refs = [anchors[a] for a in ANCHORS]
    reference_clean = all([original.admissible(v) for v in refs])
    all_pairs = [*refs, right]
    require(len({r["body"] for pair in [left, *all_pairs] for r in pair}) == 1, "Crossed bodies")
    margins = [[x["peak"] - y["peak"] for x, y in zip(left, z, strict=True)] for z in all_pairs]
    earlier = all(y["peak"] - z[i]["peak"] >= 5.0 for z in refs for i, y in enumerate(right))
    lost = any(y["eligible"] and not x["eligible"] for z in all_pairs for x, y in zip(left, z, strict=True))
    return dict(
        margins=margins,
        terminal_pair=all(r["eligible"] for r in left),
        clean=clean,
        reference_clean=reference_clean,
        eligibility_loss=lost,
        prior_lead_loss=earlier and not all(min(d) >= 5.0 for d in margins[:-1]),
        rotation_lead=clean and other_clean and reference_clean and all(min(d) >= 5.0 for d in margins),
    )


def outcome(worker, timing):
    require(worker["route"] is False and worker["design_sha256"] == DESIGN_SHA, "Not a scored history")
    specs = schedule(False)
    validate_report(specs, worker["reports"])
    refs = {b: {k: [] for k in ANCHORS} for b in BODIES}
    rows = collections.defaultdict(list)
    for spec, grade in zip(specs, worker["reports"], strict=True):
        if spec["timing"] == "anchor":
            refs[spec["body"]][spec["label"]].append(grade)
        else:
            rows[spec["index"], spec["timing"]].append(grade)
    by_slot = {(x["index"], x["sign"]): x for x in timing}
    require(len(by_slot) == len(timing) == 16, "Incomplete signed contrasts")
    results = []
    for i, case in enumerate(panel()):
        pair, changed = [rows[i, k] for k in TIMINGS]
        body = case["body"]
        original_grade = compare_signs(pair, changed, refs[body])
        shifted_grade = compare_signs(changed, pair, refs[body])
        comparisons = [by_slot[i, sign] for sign in SIGNS]
        for j, contrast in enumerate(comparisons):
            require(
                contrast["delivered"]
                is delivery(contrast["original"], contrast["delayed"], contrast["first_difference"]),
                "Delivery label",
            )
            for obs, arm in zip(contrast["observations"], (pair, changed), strict=True):
                require(
                    obs["retained"] is (obs["samples_above"] == 60)
                    and math.isclose(obs["peak_angle"], arm[j]["peak"], rel_tol=0, abs_tol=1e-9),
                    "Inconsistent progress",
                )
        old, new = [all(t["observations"][j]["retained"] for t in comparisons) for j in (0, 1)]
        results.append(
            dict(
                index=i,
                body=body,
                phase=case["phase"],
                original=original_grade,
                delayed=shifted_grade,
                delivered=all(x["delivered"] for x in comparisons),
                old_pair=old,
                delayed_pair=new,
                retention_delta=int(new) - int(old),
            )
        )
    primary = [p for p in results if p["phase"] == "drive"]
    require(len(primary) == 7 and len(results) == 8, "Wrong specificity control")
    gains = sorted({p["body"] for p in primary if p["retention_delta"] > 0 and p["delivered"]})
    lost = [p["index"] for p in primary if p["retention_delta"] < 0]
    safe = all(
        p["original"]["clean"]
        and p["delayed"]["clean"]
        and p["delayed"]["reference_clean"]
        and not p["delayed"]["eligibility_loss"]
        and not p["delayed"]["prior_lead_loss"]
        for p in results
    )
    priority = len(gains) >= 2 and not lost and safe and all(p["delivered"] for p in primary)
    leads = {
        k: [p["index"] for p in results if p[k]["rotation_lead"] or p[k]["terminal_pair"]] for k in TIMINGS
    }
    return dict(
        comparisons=results,
        gains=gains,
        losses=lost,
        preserved=safe,
        timing_priority=priority,
        requires_confirmation=leads,
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )


def coverage(rows, details, clocks, pairs):
    require(
        len(rows) == len(details) == 13 and len(clocks) == 2 and len(pairs) == 2, "Incomplete timing pilot"
    )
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
        and seen["1"] == seen["-1"] == 3
        and all(q["grade_equal"] and not q["first"] for q in pairs)
        and {v["sign"] for v in clocks} == set(SIGNS)
        and all(v["delivered"] for v in clocks)
        and all(math.isfinite(x["assigned_impulse_nms"]) for q in clocks for x in q["observations"]),
        "Unverified timing or repeat",
    )
    return dict(complete=True, counts=dict(seen))
