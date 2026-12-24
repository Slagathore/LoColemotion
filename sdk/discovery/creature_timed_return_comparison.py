"""Match both return clocks against unchanged program 187 and the two fresh opening controls."""

from collections import Counter
from itertools import product

from creature_batch import require
from creature_feedback_observation import differences
import creature_lean_return_comparison as warning
from creature_lean_return_inputs import ADVANCE, TIMED, label, schedule
from creature_stride_transfer_comparison import combined, evaluate


def timing(witness, names, changes, observed, signals, route):
    original, response, earlier = names
    cue = witness["common"]
    endpoint = "route" if route else "full"
    stopped = [observed[k]["stride"][endpoint]["first_at_600hz"] for k in names]
    activation = observed[earlier]["activation"]
    prior = any(warning.before(delta, ADVANCE) for delta in changes)
    slots = []
    for other in names[:2]:
        slots.append([] if prior else warning.switched_words(
            ADVANCE, signals[other], signals[earlier], observed[other]["activation"], activation))
    switched = activation["screen"] and witness["stride_delivered"]
    matched = (witness["identified"] and switched and cue > ADVANCE and not prior
               and all(delta["schedule"] == ADVANCE for delta in changes)
               and all(t is None or t > 5*ADVANCE for t in stopped)
               and bool(slots[0]) and slots[0] == slots[1])
    return dict(cells=names, common=cue, advance=ADVANCE, observed_alert=activation["alert"],
                changed_slots=slots[0], against_warning=slots[1], earlier_difference=prior,
                stride_delivered=switched, first_veto_at_600hz=stopped, identified=matched)


def assessment(pair, control, earlier, references):
    prior = control["assessment"]
    screen = evaluate(earlier["stride"]["screen"], [r["stride"]["screen"] for r in references],
                      "screen", earlier["activation"]["screen"])
    full = evaluate(earlier["stride"]["full"], [r["stride"]["full"] for r in references],
                    "full", earlier["activation"]["extension"])
    shared = (prior["same_early_gain"] and screen["verdict"] == "gain"
              and screen["active_distance_m"] == prior["original"]["screen"]["active_distance_m"])
    warning_tilt = pair["warning_tilt_first"]
    supported = (pair["identified"] and prior["attributable"] and shared and warning_tilt)
    outcome = combined([screen["verdict"], full["verdict"]])
    return dict(screen=screen, full=full, same_early_gain=shared, attributable=supported,
                verdict=outcome if supported or outcome == "miss" else "unknown")


def decision(packets, observed, signals, route):
    panel = [p["cell_id"] for p in packets]
    horizon = 1200 if route else 1440
    require(panel == [label(*k) for k in schedule(route, timed=True)] and set(panel) == set(observed) == set(signals)
            and all(p["host"] == "rapier_parry" and p["schema_version"] == TIMED
                    and p["decisions"] == horizon and p["attempt_id"] == packets[0]["attempt_id"]
                    for p in packets), "Incomplete timing comparison")
    controls = [p for p in packets if p["continuation"]["program"] != "advance"]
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
            names = [label(body, side, c, rep) for c in ("v187", "return", "advance")]
            old, late, early = names
            changes = [compare(old, early, "advance"), compare(late, early, "timing")]
            if rep:
                compare(label(body, side, "advance", 0), early, "copies")
            pair = timing(witnesses[old], names, changes, observed, signals, route)
            if not route:
                pair["warning_tilt_first"] = observed[late]["stride"]["full"]["ties"] == [["tilt", None]]
                pair["assessment"] = assessment(pair, witnesses[old], observed[early], [observed[k] for k in references])
                trials.append(pair["assessment"]["verdict"])
            matched.append(pair)
        if not route:
            signed.append(dict(body=body, sign=side, references=references, repetitions=trials, verdict=combined(trials)))
    delivered = all(r["delivery_eligible"] for r in observed.values())
    identified = all(x["identified"] for x in matched)
    evaluation = None if route else dict(cases=signed, counts=dict(Counter(x["verdict"] for x in signed)),
                                          finite_lead=all(x["verdict"] == "gain" for x in signed))
    return dict(worlds=len(panel), controls=horizon*len(panel), route=route, comparisons=links, warning=history,
                all_delivered=delivered, observed_before_response=history["observed_before_response"] or
                any(x["earlier_difference"] for x in matched), all_switched=all(x["stride_delivered"] for x in matched),
                matched=matched, assessment=evaluation, route_ready=route and history["route_ready"] and delivered and identified,
                confirmed_gain=False, training_data_authority=False, automatic_adoption=False,
                equivalence_authority=False, physical_acceptance_authority=False, release_authority=False)
