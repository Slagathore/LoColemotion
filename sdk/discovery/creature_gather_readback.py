"""Independently recover the signed programs, support intervals and physical vetoes."""

import copy
import itertools
import json
import math

from check_creature_point_history import ANCHORS, D, body_hash, encode, load, require
from creature_drive_readback import compare_groups
import creature_easing_readback as original
import creature_support_readback as histories

PLAN = D / "creature_inverted_gather_v1.json"
DESIGN = D / "creature_inverted_gather_design_v1.json"
expected = "d0fc9dc655dfc19b24a5dcd9a0cf6a0192af7e645a19273e7708415ccd46a1bd"
ORDER = ("direct", "together", "transfer")
BODIES = [0, 1, 3, 6]


def targets(name, s):
    require(type(s) is int and s in (-1, 1) and name in ORDER)
    half = (0, 1, 4, 5) if s > 0 else (2, 3, 6, 7)
    full = [.9] * 4 + [-.9] * 4
    single = [v if i in half else v*0. for i, v in enumerate(full)]
    rest = [0.] * 4 + [-0.] * 4
    stages = ([("direct", single, 216)] if name == "direct" else
              [("gather", full, 120), ("unload", rest if name == "together" else single, 96)])
    stages.extend([("bend", [.25]*4 + [-.25]*4, 60), ("neutral", rest, 240)])
    return [dict(advance_when="progress", id=k, limb_delay_steps=[0, 0, 0, 0],
                 maximum_hold_steps=t, minimum_hold_steps=t-1, pose=angles, threshold=170)
            for k, angles, t in stages]


def source_roles(route):
    require(type(route) is bool)
    previous = [q for q in original.source_roles(route)
                if q["timing"] in ("anchor", "immediate") and not q["repeat"]]
    doc = load(DESIGN)
    require(doc["programs"] == load(original.DESIGN)["programs"])
    assigned = []
    for i, b in enumerate([2] if route else BODIES):
        base = [r for r in previous if r["body"] == b]
        for item in base:
            d = item["declaration"]
            require(d["cell_id"].startswith("easing_"))
            d["cell_id"] = "gather_" + d["cell_id"][7:]
        assigned.extend(base)
        series = [("transfer", 1, "upright", False), ("transfer", -1, "upper", False)] if route else []
        for j in range(3):
            series.extend((ORDER[(i+j) % 3], s, "inverted", False) for s in (1, -1))
        if route:
            series.extend(("transfer", s, "inverted", True) for s in (1, -1))
        for key, s, start, dup in series:
            row = copy.deepcopy(next(t for t in base if t["sign"] == s and t["timing"] == "immediate"))
            row.update(precursor=None, points=None, timing=key, start=start, repeat=dup, index=None,
                       program=body_hash(targets(key, 1)), decisions=480 if start == "inverted" else 18)
            desc = row["declaration"]
            tag = key + ("_again" if dup else "")
            desc["cell_id"] = "_".join(["gather", str(b), tag, "p" if s > 0 else "n", start])
            desc["profile"]["phases"] = targets(key, s)
            assigned.append(row)
    require(len(assigned) == (17 if route else 80)
            and body_hash(assigned) == doc["input_digests"]["route" if route else "main"])
    yield from assigned


def read_phase(folder):
    logged = []
    with (folder / "control.jsonl").open("rb") as f:
        while len(logged) < 336:
            cmd = json.loads(next(f))
            require(cmd["outer_step"] == len(logged) and cmd["skill"] == "active")
            logged.append(cmd["command"]["resolution"]["sequence"])
    onsets = [n for n, x in enumerate(logged) if x["phase_id"] == "unload"]
    return (None if not onsets else 1 + 5 * min(onsets)), logged


def summary(values, onset, s):
    if not onset or not 2 <= onset <= 1561:
        return None
    prior = sorted(values[onset-2][2])
    four = prior == [3, 5, 7, 9]
    held = four
    records = []
    for first in (onset, onset+60):
        sites = {4-s, 8-s}
        both = not (sites - values[first-2][2])
        unloaded, lost, torques = [], [], []
        for k in range(first, first+60):
            angle, side, contact, impulse = values[k-1]
            if contact.isdisjoint(sites):
                unloaded.append(k)
            if angle < math.degrees(.05)+5 or side != 1:
                lost.append(k)
            torques.append(math.fsum(impulse.values()))
        held &= both and not unloaded and not lost
        records.append(dict(start=first, both=both, first_unsupported=min(unloaded, default=None),
                            first_progress_loss=min(lost, default=None), impulse_nms=math.fsum(torques)))
    return dict(prepared=prior, clear_four=four, retained=held, intervals=records)


def onset_proof(left, right, signals, sequences, side):
    first, moved, previous = {}, [], []
    for k in range(2400):
        u, v = signals[left][k], signals[right][k]
        for field, key in (("qvel", "speed"), ("qpos", "pose"), ("joint_force_nm", "force"),
                           ("ctrl", "command"), ("contacts", "contacts"), ("reactions", "load"),
                           ("before_qpos", "prepared"), ("before_qvel", "prepared")):
            if key not in first and u[field] != v[field]:
                first[key] = k+1
        if first.get("command") == k+1:
            moved = [i for i, (x, y) in enumerate(zip(u["ctrl"], v["ctrl"], strict=True)) if x != y]
            if k:
                previous = [[i for i in range(8) if signals[a][k-1]["ctrl"][i] != signals[a][k]["ctrl"][i]]
                            for a in (left, right)]
    direct = left == "direct"
    ipsi = (0, 1, 4, 5) if side == 1 else (2, 3, 6, 7)
    contra = set(range(8)).difference(ipsi)
    onset = 1 if direct else sequences[left][0]
    ok = onset is not None and first.get("command") == onset and min(first.values()) == onset
    if ok:
        ok = first.get("prepared", 2401) > onset and first.get("contacts", 2401) > onset
        if direct:
            ok &= set(moved) == contra
        else:
            tick = (onset-1)//5
            ok &= (onset == sequences[right][0] and sequences[left][1][:tick] == sequences[right][1][:tick]
                   and set(moved) == set(ipsi) and len(previous) == 2 and all(contra.issubset(q) for q in previous))
    return dict(left=left, right=right, first=first, changed=moved, previous_move=previous, delivered=ok)


def contrasts(paths, side, b):
    require(set(paths) == set(ORDER))
    commands = {k: read_phase(p) for k, p in paths.items()}
    series = {}
    periods = {}
    for key, path in paths.items():
        with (path / "solves.jsonl").open("rb") as f:
            rows = list(map(json.loads, f))
        require([q["step"] for q in rows] == list(range(1, 2401)))
        values = [histories.site_sample(q, side) for q in rows]
        series[key] = rows
        periods[key] = dict(planned=summary(values, 601, side),
                            observed=summary(values, commands["transfer"][0], side))
    edges = [onset_proof(x, y, series, commands, side) for x, y in itertools.combinations(ORDER, 2)]
    return dict(body=b, sign=side, onset={k: v[0] for k,v in commands.items()}, edges=edges,
                delivered=all(e["delivered"] for e in edges), windows=periods)


def decide(cases, groups, refs, readings):
    require(len(groups) == 20 and len(refs) == 20 and len(readings) == 8)
    return evaluate_pairs(cases, groups, refs, readings, ORDER)


def evaluate_pairs(cases, groups, refs, readings, order):
    reports, highest, terminal, leads = [], [], [], []
    clean = not any(x["nonconvergence"] or x["crossings"] for q in (groups, refs)
                    for pair in q.values() for x in pair)
    for b in BODIES:
        observations = [r for r in readings if r["body"] == b]
        require(len(observations) == 2 and {r["sign"] for r in observations} == {-1, 1})
        arms = {k: groups[b, k] for k in order}
        for n, case in enumerate(cases):
            if case["body"] == b:
                arms["immediate_" + str(n)] = groups[n, "immediate"]
        controls = [refs[b, k] for k in ANCHORS]
        for pair in [*arms.values(), *controls]:
            require([q["sign"] for q in pair] == [1,-1] and all(q["body"] == b for q in pair)
                    and len({q["program"] for q in pair}) == 1)
        for key in order:
            own = arms[key]
            trials = {name: compare_groups(own, value, controls) for name, value in arms.items() if name != key}
            other = [*controls, *(v for k,v in arms.items() if k != key)]
            paired = sum(x["eligible"] for x in own) == 2
            scores = [q["rotation_lead"] for q in trials.values()]
            kept = [r["windows"][key][t] for r in observations for t in ("planned","observed")]
            item = [b, key]
            if paired:
                terminal.append(item)
            if all(scores):
                highest.append(item)
            if any(scores) or paired:
                leads.append(item)
            reports.append(dict(body=b, arm=key, comparisons=trials, delivered=all(r["delivered"] for r in observations),
                                lost=any(v["prior_lead_loss"] or v["eligibility_loss"] for v in trials.values()),
                                strict_peak=all(scores), stand=paired,
                                new_terminal=paired and not any(all(r["eligible"] for r in pair) for pair in other),
                                retained=all(q is not None and q["retained"] for q in kept)))
    eligible = {}
    for k in order:
        group = [x for x in reports if x["arm"] == k]
        allowed = clean and not any(r["lost"] or not r["delivered"] for r in group)
        eligible[k] = {a: allowed and len({r["body"] for r in group if r[label]}) >= 2
                       for a,label in (("peak","strict_peak"),("terminal","new_terminal"))}
    return dict(outcomes=reports, peak_leads=highest, terminal_pairs=terminal, requires_confirmation=leads,
                clean=clean, priority=eligible, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False)


def grade(root, route, report):
    return histories.recover(root, route, report, DESIGN, source_roles, contrasts, decide,
                             "transfer", per_body=True)
