"""Reconstruct the two control comparisons before assessing the difference in return times."""

from collections import Counter

import check_creature_lean_return_replay as late
import check_creature_stride_transfer_replay as prior
from check_creature_lean_return_replay import annotate, windows
from check_creature_timed_return_inputs import binding
from creature_feedback_replay import COMMAND, identity


def reconstruct(packet, samples, case):
    # These roles have no Jolt effort channel. Bind the horizon to the signed
    # packet before accepting an absent effort stream on either complete role.
    binding(packet)
    assert packet["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    count = packet["decisions"]
    assert type(count) is int and count in (1200, 1440) and len(samples) == count+1
    assert samples[0]["consumed_reply_sha256"] == ""
    assert "solved_motors" not in case
    for t, frame in enumerate(samples):
        assert type(frame["tick"]) is int and frame["tick"] == t and "solved_motors" not in frame
    return None


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core):
    mode = p["continuation"]["program"]
    assert ctrl.opening == 7 and mode in ("v187", "r7", "return", "advance")
    alarm = view["alert"]
    assert alarm is None or 184 <= alarm <= tick
    if mode == "advance":
        assert 1080 in prior.CHECK
        if tick == 1080:
            assert ctrl.variant == 187
            ctrl.variant = None
        stride = tick < 1080
    else:
        if alarm == tick:
            ctrl.probes = tuple(sorted(set(prior.CHECK + (tick,))))
            if mode == "return":
                assert ctrl.variant == 187
                ctrl.variant = None
        stride = mode == "v187" or (mode == "return" and alarm is None)
    assert ctrl.variant == (187 if stride else None)
    prior.reenact(p, ctrl, event, tick, state, support, kinematics, view, core, probes=ctrl.probes, bind=binding)


def switches(views, record, packet):
    return late.switches(views, record, fixed=packet["continuation"]["program"] == "advance")


def transition(ids, rows, logs, alert, deltas, role):
    cue = alert["common"]
    prior_motion = False
    for difference in deltas:
        for channel, tick in difference.items():
            if tick is not None and (tick < 1080 or tick == 1080 and channel not in COMMAND+("schedule",)):
                prior_motion = True
    # immediate checks both host and native readbacks against both alternatives.
    first, second = ([], []) if prior_motion else [
        late.immediate([None, key, ids[-1]], 1080, rows, logs) for key in ids[:2]]
    valid_screen = all(rows[k]["activation"]["screen"] for k in ids) and alert["stride_delivered"]
    ends = [rows[k]["stride"][role]["first_at_600hz"] for k in ids]
    ready = (cue is not None and cue > 1080 and alert["identified"] and valid_screen
             and first == second and len(first) > 0 and [q["schedule"] for q in deltas] == [1080, 1080]
             and all(k is None or k > 5400 for k in ends))
    return dict(cells=ids, earlier_difference=prior_motion, common=cue, advance=1080, first_veto_at_600hz=ends,
                observed_alert=rows[ids[-1]]["activation"]["alert"], stride_delivered=valid_screen,
                identified=ready, changed_slots=first, against_warning=second)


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
    controls = [k for k in packets if "_advance_" not in k]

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
        earlier = original.replace("_v187_", "_advance_")
        suffix = int(earlier[-1])
        assert suffix in (0, 1) and earlier in packets and warning == earlier.replace("_advance_", "_return_")
        diffs = [compare(original, earlier, "advance"), compare(warning, earlier, "timing")]
        if suffix:
            compare(earlier[:-1]+"0", earlier, "copies")
        row = transition([original, warning, earlier], rows, logs, alert, diffs, "route" if route else "full")
        if not route:
            window = rows[warning]["stride"]["full"]
            row["warning_tilt_first"] = window["ties"] == [["tilt", None]]
            references = [original.rsplit("_v187_", 1)[0]+"_r7_"+index for index in ("0", "1")]
            assert references[suffix] == alert["cells"][0]
            row["assessment"] = summarize(rows[earlier], [rows[k] for k in references], alert, row)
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
