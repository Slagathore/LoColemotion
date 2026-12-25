"""Independently find the alert, replay both policies and verify the signed Rapier trial."""

from collections import Counter
import hashlib
import math
import struct

import check_creature_stride_transfer_replay as prior
from check_creature_lean_return_inputs import binding
from creature_feedback_replay import COMMAND, STATE, identity, words

FIELDS = STATE + COMMAND + ("position", "schedule", "observed_input", "native_sample")


def annotate(views, samples, n):
    assert len(views) == len(samples) == n+1 and n in (1200, 1440)
    flags, alert = [], None
    for t, (row, source) in enumerate(zip(views, samples, strict=True)):
        measured = source.copy()
        del measured["consumed_reply_sha256"]
        row["native_sample"] = hashlib.sha256(identity(measured)).hexdigest()
        if t == n:
            continue
        # Orientations come from the reconstructed pose table. Only the current
        # and two immediately preceding decisions contribute to the first crossing.
        x, y, z, w = row["poses"]["torso"][1]
        assert all(math.isfinite(v) for v in (x, y, z, w))
        flags.append(2 * math.asin(min(1., math.hypot(x, z))) > .2)
        if alert is None and t >= 184 and all(flags[-3:]):
            alert = t
        row["alert"] = alert


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core):
    assert ctrl.opening == 7
    mode = p["continuation"]["program"]
    alarm = view["alert"]
    assert alarm is None or 184 <= alarm <= tick
    if tick == alarm:
        ctrl.probes = tuple(sorted(set(prior.CHECK + (tick,))))
        if mode == "return":
            assert ctrl.variant == 187
            ctrl.variant = None
    expected = mode == "v187" or (mode == "return" and alarm is None)
    assert ctrl.variant == (187 if expected else None)
    prior.reenact(p, ctrl, event, tick, state, support, kinematics, view, core, probes=ctrl.probes, bind=binding)


def windows(p, views, raw, failures, codes, first, path, record, route, effort, grade):
    assert p["host"] == "rapier_parry" and effort is None
    return prior.windows(p, views, raw, failures, codes, first, path, record, route, effort, grade, lean=True)


def switches(views, record, *, fixed=False):
    assert "alert" not in views[-1] and len(views) in (1201, 1441)
    fire = next((i for i, v in enumerate(views[:-1]) if v["alert"] is not None), None)
    sample = []
    for t, v in enumerate(views[:-1]):
        assert v["alert"] == (None if fire is None or t < fire else fire)
        if t in prior.CHECK or (not fixed and t == fire):
            assert v["probe"]["tick"] == t
            sample.append(v["probe"])
        else:
            assert "probe" not in v
    changed = [z["tick"] for z in sample if z["changed"]]
    verdict = dict(alert=fire, probes=sample, changed=changed, screen=any(181 <= v <= 519 for v in changed),
                   extension=None if len(views) == 1201 else any(v >= 520 for v in changed))
    assert identity(verdict) == identity(record["activation"])
    return verdict


def grade(active, references, phase):
    row = active["stride"][phase]
    controls = [q["stride"][phase] for q in references]
    distances = [q["displacement_m"] for q in controls]
    eligible = [q["verdict"] for q in controls]
    assert len(distances) == 2
    known = all(t == "eligible" for t in eligible)
    displacement = row["displacement_m"]
    delta = displacement - max(distances)
    result = delta if known and row["verdict"] == "eligible" else None
    moved = active["activation"]["screen" if phase == "screen" else "extension"]
    failed = (row["verdict"] == "miss" or not moved or row["full_m"] <= 0 or displacement <= 0
              or (result is not None and result <= 0))
    reasons = []
    if row["verdict"] != "eligible":
        reasons.append("candidate_" + row["verdict"])
    if not moved:
        reasons.append("no_delivery")
    if min(row["full_m"], displacement) <= 0:
        reasons.append("no_progress")
    if not known:
        reasons.append("reference_veto")
    if result is not None and result <= 0:
        reasons.append("no_gain")
    return dict(verdict="miss" if failed else "unknown" if result is None else "gain", reasons=reasons,
                reference_verdicts=eligible, reference_distance_m=distances, active_distance_m=displacement,
                descriptive_margin_m=delta, margin_m=result, motion_only_ahead=delta > 0)


def assess(rows, ids, references, identified, tick):
    baseline, response = (rows[k] for k in ids[1:])
    controls = [rows[k] for k in references]
    original, changed = ({phase:grade(run, controls, phase) for phase in ("screen","full")}
                         for run in (baseline, response))
    old = baseline["stride"]["full"]
    # Recount's failure map is in the native clock. Check the unique earliest tie separately.
    tilt = old["screen"]["failures"].get("tilt")
    late = (tick is not None and tick >= 520 and tilt is not None and tilt[1] == 120
            and tilt[0] - tick >= 12 and old["ties"] == [["tilt", None]])
    shared = (original["screen"]["verdict"] == changed["screen"]["verdict"] == "gain"
              and baseline["stride"]["screen"]["displacement_m"] == response["stride"]["screen"]["displacement_m"])
    credit = identified and late and shared
    votes = {m["verdict"] for m in changed.values()}
    result = "miss" if "miss" in votes else "gain" if credit and votes == {"gain"} else "unknown"
    return dict(original=original, returned=changed, original_tilt_after_warning=late, same_early_gain=shared,
                attributable=credit, return_without_tilt="tilt" not in response["stride"]["full"]["screen"]["failures"],
                verdict=result)


def first_seen(x, y):
    assert len(x) == len(y)
    first = dict.fromkeys(FIELDS)
    for t, (one, two) in enumerate(zip(x, y, strict=True)):
        expected = set(FIELDS) if t+1 < len(x) else set(STATE + ("native_sample", "position"))
        assert set(one) == expected == set(two)
        for k in expected:
            if first[k] is None and one[k] != two[k]:
                first[k] = t
    return first


def immediate(ids, t, rows, streams):
    readbacks, probes = [], []
    for name in ids[1:]:
        entry = streams[name][t]
        targets = [struct.unpack("=d", bytes.fromhex(z))[0] for z in entry["delivered"]]
        a = [words(x) for x in targets]
        probe, = (q for q in rows[name]["activation"]["probes"] if q["tick"] == t)
        if a != entry["host_words"] or probe["measured"] != a:
            return []
        readbacks.append(a)
        probes.append(probe)
    if any(probes[i]["alternative"] != readbacks[1-i] for i in (0,1)):
        return []
    return [i for i in range(8) if readbacks[0][i] != readbacks[1][i]
            and {readbacks[0][i], readbacks[1][i]} != {0, 2**31}]


def match(ids, rows, streams, limits, horizon):
    alerts = [rows[n]["activation"]["alert"] for n in ids]
    matched = alerts[1] if alerts[1] == alerts[2] else None
    early = False
    for first, boundary in zip(limits, (181, matched if matched is not None else horizon), strict=True):
        for name, mark in first.items():
            if mark is not None and mark < boundary + int(name not in COMMAND+("schedule",)):
                early = True
    slots = [] if early or matched is None else immediate(ids, matched, rows, streams)
    stride = all(rows[k]["activation"]["screen"] for k in ids[1:]) and limits[0]["schedule"] == 181
    ending = "full" if horizon == 1440 else "route"
    failures = [rows[k]["stride"][ending]["first_at_600hz"] for k in ids[1:]]
    usable = (bool(slots) and stride and limits[1]["schedule"] == matched
              and horizon - matched >= 13 and not any(t is not None and t <= matched*5 for t in failures))
    return dict(cells=ids, alerts=alerts, common=matched, earlier_difference=early, changed_slots=slots,
                stride_delivered=stride, first_veto_at_600hz=failures, identified=usable)


def certify(directory, packets, logs, rows, owner, route, traces, *, neutral=False):
    if neutral:
        assert all(p["schema_version"] == "locolemotion_neutral_return_input_v1" for p in packets.values())
    assert not traces and set(packets) == set(rows) == set(logs) == set(owner["observations"])
    horizon, count = (1200, 6) if route else (1440, 24)
    assert len(rows) == count and all(len(v) == horizon+1 for v in logs.values())
    links, matches, signed = [], [], []
    def compare(a, b, role):
        found = first_seen(logs[a], logs[b])
        links.append(dict(left=a, right=b, comparison=role, first=found))
        return found

    for body, side in ([(2,0), (2,1)] if route else [(2,0), (2,1), (4,0), (4,1)]):
        head = f"rapier_parry_{body}_1_7_{side}_"
        baseline = [head+"r7_0"] if route else [head+"r7_0", head+"r7_1"]
        verdicts = []
        for rep, reference in enumerate(baseline):
            names = [reference, head+"v187_"+str(rep), head+("neutral_" if neutral else "return_")+str(rep)]
            limits = [compare(names[0], names[1], "program"), compare(names[1], names[2], "response")]
            if rep:
                for name in names:
                    compare(name[:-1]+"0", name, "copies")
            result = match(names, rows, logs, limits, horizon)
            if not route:
                result["assessment"] = assess(rows, names, baseline, result["identified"], result["common"])
                verdicts.append(result["assessment"]["verdict"])
            matches.append(result)
        if not route:
            verdict = "gain" if verdicts == ["gain","gain"] else "miss" if "miss" in verdicts else "unknown"
            signed.append(dict(body=body,sign=side,references=baseline,repetitions=verdicts,verdict=verdict))
    tally = dict(Counter(c["verdict"] for c in signed))
    result = dict(cases=signed, counts=tally, finite_lead=tally.get("gain") == 4) if signed else None
    delivered = all(v["delivery"] for v in rows.values())
    decision = dict(worlds=count, controls=count*horizon, route=route, comparisons=links, matched=matches,
                    all_delivered=delivered, observed_before_response=any(v["earlier_difference"] for v in matches),
                    all_switched=all(v["stride_delivered"] for v in matches), assessment=result,
                    route_ready=route and delivered and all(v["identified"] for v in matches), confirmed_gain=False,
                    training_data_authority=False, automatic_adoption=False, equivalence_authority=False,
                    physical_acceptance_authority=False, release_authority=False)
    if not neutral:
        assert identity(owner["result"]) == identity(decision)
    return decision
