"""Measure the transition on identical inputs. Report support duration independently of travel."""

from collections import Counter
from itertools import product

from creature_batch import require
from creature_feedback_observation import differences
import creature_lean_return_comparison as warning
from creature_lean_return_session import angle
from creature_plant_return_inputs import SCHEMA, label, policy, schedule
from creature_plant_return_session import Landing, feet
from creature_stride_transfer_comparison import combined, evaluate
from creature_stride_transfer_measurement import measure


def contact_window(rows, start):
    if start is None:
        return None
    require(len(rows) > start >= 0 and rows[start] == (True, False, True, True),
            "Acquisition requires the registered three feet")

    def first_absent(indices):
        return next((t for t in range(start+1, len(rows)) if not all(rows[t][i] for i in indices)), None)

    drop = first_absent([3])
    split = first_absent([0, 2, 3])
    # The final observation can end a contact run. A missing exit is right censored.
    return dict(first_rr_absent=drop, first_support_break=split,
                rr_ticks=None if drop is None else drop-start, support_ticks=None if split is None else split-start,
                rr_at_12=rows[start+12][3] if start+12 < len(rows) else None,
                observed_after=len(rows)-1-start)


def probes(packet, controls, core, samples):
    code = packet["continuation"]["program"]
    reach = packet.get("schema_version") == "locolemotion_reach_return_input_v1"
    if reach:
        from creature_reach_return_session import Reach
        from creature_reach_return_inputs import policy as assignment
        track = Reach(code)
    else:
        assignment, track = policy, Landing(code)
    require(len(samples) == packet["decisions"]+1 and packet["decisions"] in (1200, 1440), "Contact horizon")
    sites = [feet(frame) for frame in samples]
    for t, row in enumerate(samples[:-1]):
        torso, = [b for b in row["snapshot"]["ordered_bodies"] if b["body_id"] == "torso"]
        track.observe(t, angle(torso["orientation_xyzw"]), sites[t])
    report = measure(packet, controls, core, assignment(packet), None if code == "r7" else 187,
                     cue=track.watch.alert, respond=code in ("return", "plant", "reach"), landing=track)
    return dict(report, alert=track.watch.alert, acquired=track.acquired, contact=contact_window(sites, track.acquired))


def transition(witness, names, delta, observed, signals, route):
    _, old, new = names
    a, b = (observed[k]["activation"] for k in (old, new))
    t = a["acquired"] if a["acquired"] == b["acquired"] else None
    end = 1200 if route else 1440
    prior = warning.before(delta, t if t is not None else end)
    slots = [] if prior else warning.switched_words(t, signals[old], signals[new], a, b)
    stops = [observed[k]["stride"]["route" if route else "full"]["first_at_600hz"] for k in (old, new)]
    switched = witness["stride_delivered"] and b["screen"]
    changed = {6, 7} <= set(slots) if "_reach_" in new else bool(slots)
    ok = (witness["identified"] and switched and not prior and changed and t is not None
          and witness["common"] == b["alert"] < t and t+12 < end and delta["schedule"] == t
          and all(mark is None or mark > 5*t for mark in stops))
    return dict(cells=names, common=witness["common"], acquired=t, acquisitions=[a["acquired"], b["acquired"]],
                support=[a["contact"], b["contact"]], earlier_difference=prior, changed_slots=slots,
                stride_delivered=switched, first_veto_at_600hz=stops, identified=ok)


def assessment(pair, control, planted, references):
    prior = control["assessment"]
    screen = evaluate(planted["stride"]["screen"], [r["stride"]["screen"] for r in references],
                      "screen", planted["activation"]["screen"])
    full = evaluate(planted["stride"]["full"], [r["stride"]["full"] for r in references],
                    "full", planted["activation"]["extension"])
    shared = (prior["same_early_gain"] and screen["verdict"] == "gain"
              and screen["active_distance_m"] == prior["original"]["screen"]["active_distance_m"])
    warning_tilt = pair["warning_tilt_first"]
    supported = (pair["identified"] and prior["attributable"] and shared and warning_tilt)
    outcome = combined([screen["verdict"], full["verdict"]])
    return dict(screen=screen, full=full, same_early_gain=shared, attributable=supported,
                verdict=outcome if supported or outcome == "miss" else "unknown")


def decision(packets, observed, signals, route, *, reach=False):
    require(type(reach) is bool, "Expected contact study")
    if reach:
        from creature_reach_return_inputs import SCHEMA as version, schedule as roster
        arm = "reach"
    else:
        version, roster, arm = SCHEMA, schedule, "plant"
    panel = [p["cell_id"] for p in packets]
    horizon = 1200 if route else 1440
    require(panel == [label(*k) for k in roster(route)] and set(panel) == set(observed) == set(signals)
            and all(p["host"] == "rapier_parry" and p["schema_version"] == version
                    and p["decisions"] == horizon and p["attempt_id"] == packets[0]["attempt_id"]
                    for p in packets), "Incomplete landing comparison")
    controls = [p for p in packets if p["continuation"]["program"] != arm]
    subset = lambda values: {p["cell_id"]: values[p["cell_id"]] for p in controls}
    history = warning.decision(controls, subset(observed), subset(signals), route)
    witnesses = {v["cells"][1]: v for v in history["matched"]}
    links, matched, signed = [], [], []

    def compare(left, right, kind):
        delta = differences(signals[left], signals[right])
        links.append(dict(left=left, right=right, comparison=kind, first=delta))
        return delta

    for body, side in product([2] if route else [2, 4], (0, 1)):
        references = [label(body, side, "r7", i) for i in range(1 if route else 2)]
        trials = []
        for rep in range(len(references)):
            names = [label(body, side, c, rep) for c in ("v187", "return", arm)]
            old, late, fresh = names
            compare(old, fresh, "response")
            delta = compare(late, fresh, arm)
            if rep:
                compare(label(body, side, arm, 0), fresh, "copies")
            pair = transition(witnesses[old], names, delta, observed, signals, route)
            if not route:
                pair["warning_tilt_first"] = observed[late]["stride"]["full"]["ties"] == [["tilt", None]]
                pair["assessment"] = assessment(pair, witnesses[old], observed[fresh], [observed[k] for k in references])
                trials.append(pair["assessment"]["verdict"])
            matched.append(pair)
        if not route:
            signed.append(dict(body=body, sign=side, references=references, repetitions=trials, verdict=combined(trials)))
    delivered = all(r["delivery_eligible"] for r in observed.values())
    identified = all(x["identified"] for x in matched)
    evaluation = None if route else dict(cases=signed, counts=dict(Counter(x["verdict"] for x in signed)),
                                          finite_lead=all(x["verdict"] == "gain" for x in signed))
    if not route:
        def retained(row):
            if not row["identified"]:
                return False
            control, plant = row["support"]
            return (control["rr_ticks"] is not None and control["rr_ticks"] <= 12 and plant["observed_after"] >= 12
                    and (plant["rr_ticks"] is None or plant["rr_ticks"] > 12))
        evaluation["continuous_pairs"] = sum(retained(row) for row in matched)
        evaluation["contact_lead"] = evaluation["continuous_pairs"] == 8
        if reach:
            evaluation["joint_lead"] = evaluation["contact_lead"] and evaluation["finite_lead"]
    return dict(worlds=len(panel), controls=horizon*len(panel), route=route, comparisons=links, warning=history,
                all_delivered=delivered, observed_before_response=history["observed_before_response"] or
                any(x["earlier_difference"] for x in matched), all_switched=all(x["stride_delivered"] for x in matched),
                matched=matched, assessment=evaluation, route_ready=route and history["route_ready"] and delivered and identified,
                confirmed_gain=False, training_data_authority=False, automatic_adoption=False,
                equivalence_authority=False, physical_acceptance_authority=False, release_authority=False)
