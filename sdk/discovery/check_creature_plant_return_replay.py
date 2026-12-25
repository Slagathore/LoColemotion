"""Rebuild the first post-warning site change from native body records and replay both alternatives."""

from collections import Counter

import check_creature_lean_return_replay as late
import check_creature_stride_transfer_replay as prior
from check_creature_lean_return_replay import windows
from check_creature_plant_return_inputs import binding
from creature_feedback_replay import COMMAND, identity


def reconstruct(packet, samples, case):
    # These roles have no Jolt effort channel. Bind the horizon to the signed
    # packet before accepting an absent effort stream on either complete role.
    if packet.get("schema_version") == "locolemotion_reach_return_input_v1":
        from check_creature_reach_return_inputs import binding as validate
        validate(packet)
    else:
        binding(packet)
    assert packet["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    count = packet["decisions"]
    assert type(count) is int and count in (1200, 1440) and len(samples) == count+1
    assert samples[0]["consumed_reply_sha256"] == ""
    assert "solved_motors" not in case
    for t, frame in enumerate(samples):
        assert type(frame["tick"]) is int and frame["tick"] == t and "solved_motors" not in frame
    return None


def annotate(views, samples, n, packet):
    late.annotate(views, samples, n)
    mode = packet["continuation"]["program"]
    initial = next((r["alert"] for r in views[:-1] if r["alert"] is not None), n)
    limbs = ["front_left_distal", "front_right_distal", "rear_left_distal", "rear_right_distal"]
    masks = [sum(1 << i for i, name in enumerate(limbs) if name in v["ground"]) for v in views]
    acquisition = None
    if mode in ("return", "plant", "reach") and initial < n and masks[initial] == 9:
        change = next((i for i in range(initial+1, n) if masks[i] != 9), None)
        if change is not None and masks[change] == 13:
            acquisition = change
    for i, row in enumerate(views):
        row["feet"] = masks[i]
        if i < n:
            row["acquired"] = acquisition if acquisition is not None and i >= acquisition else None


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core):
    mode = p["continuation"]["program"]
    reach = p["schema_version"] == "locolemotion_reach_return_input_v1"
    if reach:
        from check_creature_reach_return_inputs import binding as validate
    else:
        validate = binding
    assert ctrl.opening == 7 and mode in ("r7", "v187", "return", "reach" if reach else "plant")
    alarm, at = view["alert"], view["acquired"]
    assert alarm is None or 184 <= alarm <= tick
    assert at is None or (mode in ("return", "plant", "reach") and alarm is not None and alarm < at <= tick)
    if tick == alarm:
        ctrl.probes = tuple(sorted(set(prior.CHECK + (tick,))))
        if mode in ("return", "plant", "reach"):
            assert ctrl.variant == 187
            ctrl.variant = None
    if tick == at:
        assert ctrl.variant is None and view["feet"] == 13
        ctrl.probes = tuple(sorted(set(ctrl.probes + (tick, tick+1, tick+6, tick+12))))
        if mode == "plant":
            ctrl.variant = 128
        if mode == "reach":
            ctrl.variant = "discovery_outer_reach_v1"
    if mode == "reach" and at is not None and tick - at == 12:
        assert ctrl.variant == "discovery_outer_reach_v1"
        ctrl.variant = None
    expected = None
    if mode == "v187" or mode != "r7" and alarm is None:
        expected = 187
    elif mode == "plant" and at is not None:
        expected = 128
    elif mode == "reach" and at is not None and tick < at + 12:
        expected = "discovery_outer_reach_v1"
    assert ctrl.variant == expected
    prior.reenact(p, ctrl, event, tick, state, support, kinematics, view, core, probes=ctrl.probes, bind=validate)


def contact(views, at):
    if at is None:
        return None
    states = [r["feet"] for r in views[at:]]
    assert states and states[0] == 13
    right = next((i for i, val in enumerate(states) if val & 8 == 0), None)
    tripod = next((i for i, val in enumerate(states) if val & 13 != 13), None)
    return dict(first_rr_absent=at + right if right else None, first_support_break=at + tripod if tripod else None,
                rr_ticks=right, support_ticks=tripod, rr_at_12=bool(states[12] & 8) if len(states) > 12 else None,
                observed_after=len(states)-1)


def switches(views, record, packet):
    assert "alert" not in views[-1] and "acquired" not in views[-1] and len(views) == packet["decisions"]+1
    fire, hit = views[-2]["alert"], views[-2]["acquired"]
    assert hit is None or (packet["continuation"]["program"] in ("return", "plant", "reach") and fire < hit)
    times = set(prior.CHECK) | {fire}
    if hit is not None:
        times.update([hit, hit+1, hit+6, hit+12])
    collected = []
    for t, v in enumerate(views[:-1]):
        assert v["alert"] == (None if fire is None or t < fire else fire)
        assert v["acquired"] == (None if hit is None or t < hit else hit)
        assert ("probe" in v) == (t in times)
        if t in times:
            assert v["probe"]["tick"] == t
            collected.append(v["probe"])
    changed = [r["tick"] for r in collected if r["changed"]]
    result = dict(alert=fire, acquired=hit, contact=contact(views, hit), probes=collected, changed=changed,
                  screen=any(181 <= v <= 519 for v in changed),
                  extension=None if len(views) == 1201 else any(v >= 520 for v in changed))
    assert identity(result) == identity(record["activation"])
    return result


def transition(ids, rows, logs, alert, delta, role):
    old, new = ids[1:]
    tracks = [rows[key]["activation"] for key in (old, new)]
    when = [z["acquired"] for z in tracks]
    t = when[0] if when[0] == when[1] else None
    end = 1200 if role == "route" else 1440
    limit = end if t is None else t
    early = any(v is not None and (v < limit or v == limit and key not in COMMAND+("schedule",))
                for key, v in delta.items())
    slots = [] if early or t is None else late.immediate(ids, t, rows, logs)
    ok = alert["stride_delivered"] and tracks[1]["screen"]
    vetoes = [rows[k]["stride"][role]["first_at_600hz"] for k in (old, new)]
    effective = (6 in slots and 7 in slots) if "_reach_" in new else bool(slots)
    ready = (ok and alert["identified"] and effective and not early and t is not None
             and t < end-12 and tracks[1]["alert"] == alert["common"] < t
             and delta["schedule"] == t and all(v is None or v > 5*t for v in vetoes))
    return dict(cells=ids, common=alert["common"], acquired=t, acquisitions=when, first_veto_at_600hz=vetoes,
                earlier_difference=early, changed_slots=slots, stride_delivered=ok, identified=ready,
                support=[q["contact"] for q in tracks])


def summarize(candidate, controls, warning, pair):
    early, final = (late.grade(candidate, controls, label) for label in ("screen", "full"))
    history = warning["assessment"]
    common = (early["verdict"] == "gain" and history["same_early_gain"]
              and early["active_distance_m"] == history["returned"]["screen"]["active_distance_m"])
    supported = all((common, history["attributable"], pair["identified"], pair["warning_tilt_first"]))
    outcomes = {early["verdict"], final["verdict"]}
    grade = "miss" if "miss" in outcomes else "gain" if supported and outcomes == {"gain"} else "unknown"
    return dict(screen=early, full=final, same_early_gain=common, attributable=supported, verdict=grade)


def certify(directory, packets, logs, rows, owner, route, traces):
    assert not traces and set(packets) == set(logs) == set(rows) == set(owner["observations"])
    size, steps = (8, 1200) if route else (32, 1440)
    assert len(packets) == size and all(len(history) == steps+1 for history in logs.values())
    # Packet identity and command syntax were verified during replay. The
    # comparison itself receives the ordered keys in the synthetic controls.
    tag, = {role for role in ("reach", "plant") if any("_" + role + "_" in k for k in packets)}
    mark = "_" + tag + "_"
    controls = [k for k in packets if mark not in k]

    def subset(group):
        return {k: group[k] for k in controls}

    witness = dict(observations=subset(owner["observations"]), result=owner["result"]["warning"])
    previous = late.certify(directory, subset(packets), subset(logs), subset(rows), witness, route, traces)
    links, pairs, signed = [], [], []

    def compare(source, target, tag):
        found = late.first_seen(logs[source], logs[target])
        links.append(dict(left=source, right=target, first=found, comparison=tag))
        return found

    for alert in previous["matched"]:
        _, original, warning = alert["cells"]
        candidate = original.replace("_v187_", mark)
        suffix = int(candidate[-1])
        assert suffix in (0, 1) and candidate in packets and warning == candidate.replace(mark, "_return_")
        compare(original, candidate, "response")
        delta = compare(warning, candidate, tag)
        if suffix:
            compare(candidate[:-1]+"0", candidate, "copies")
        row = transition([original, warning, candidate], rows, logs, alert, delta, "route" if route else "full")
        if not route:
            window = rows[warning]["stride"]["full"]
            row["warning_tilt_first"] = window["ties"] == [["tilt", None]]
            references = [original.rsplit("_v187_", 1)[0]+"_r7_"+index for index in ("0", "1")]
            assert references[suffix] == alert["cells"][0]
            row["assessment"] = summarize(rows[candidate], [rows[k] for k in references], alert, row)
        pairs.append(row)
    if not route:
        for i, case in enumerate(previous["assessment"]["cases"]):
            entries = pairs[i*2:i*2+2]
            assert [item["cells"][0].replace("_v187_", "_r7_") for item in entries] == case["references"]
            outcomes = [item["assessment"]["verdict"] for item in entries]
            grade = "miss" if "miss" in outcomes else "gain" if outcomes == ["gain", "gain"] else "unknown"
            signed.append(dict(case, verdict=grade, repetitions=outcomes))
    counts = dict(Counter(x["verdict"] for x in signed))
    total = None if route else dict(cases=signed, counts=counts, finite_lead=counts.get("gain") == 4)
    if not route:
        witnessed = []
        for pair in pairs:
            if not pair["identified"]:
                continue
            left, right = pair["support"]
            horizon = pair["acquired"] + 12
            if (left["first_rr_absent"] is not None and left["first_rr_absent"] <= horizon
                    and right["rr_at_12"] and (right["first_rr_absent"] is None or right["first_rr_absent"] > horizon)):
                witnessed.append(pair["cells"])
        total.update(continuous_pairs=len(witnessed), contact_lead=len(witnessed)==8)
        if tag == "reach":
            total["joint_lead"] = len(witnessed) == 8 and counts.get("gain") == 4
    delivered = all(row["delivery"] for row in rows.values())
    passed = route and delivered and previous["route_ready"] and all(x["identified"] for x in pairs)
    result = dict(worlds=size, controls=steps*size, route=route, all_delivered=delivered, all_switched=all(
                  x["stride_delivered"] for x in pairs), route_ready=passed, comparisons=links, matched=pairs,
                  observed_before_response=previous["observed_before_response"] or any(x["earlier_difference"] for x in pairs),
                  assessment=total, warning=previous, confirmed_gain=False, training_data_authority=False,
                  physical_acceptance_authority=False, equivalence_authority=False, automatic_adoption=False,
                  release_authority=False)
    assert identity(result) == identity(owner["result"])
    return result
