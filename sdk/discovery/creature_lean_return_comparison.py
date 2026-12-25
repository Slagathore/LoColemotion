"""Compare three fresh signed starts, including the measured prefix and the latched return."""

from collections import Counter
import hashlib
from itertools import product

from creature_batch import require
from creature_command_observation import bits
from creature_command_packet import encode
from creature_feedback_observation import differences
from creature_lean_return_inputs import ADVANCE, label, policy, schedule
from creature_lean_return_session import Watch, angle
from creature_stride_transfer_comparison import evaluate, combined
from creature_stride_transfer_measurement import measure

SENSED = ("height", "ground", "angle", "rate", "orientation", "position", "observed_input", "native_sample")
ISSUED = ("baseline", "proposal", "applied", "canonical", "delivered", "host_words", "schedule")


def snapshots(samples):
    # Reply digests contain cell names. Every measured field must match before intervention.
    return [hashlib.sha256(encode({k:x for k,x in s.items() if k != "consumed_reply_sha256"})).hexdigest()
            for s in samples]


def probes(packet, controls, core, samples):
    mode = packet["continuation"]["program"]
    require(len(samples) == packet["decisions"] in (1200, 1440), "Probe clock")
    watch = Watch()
    for t, row in enumerate(samples):
        watch.observe(t, angle(row["segments"]["torso"]["q"]))
    report = measure(packet, controls, core, policy(packet), None if mode == "r7" else 187,
                     cue=ADVANCE if mode == "advance" else watch.alert, respond=mode in ("advance", "return"))
    report["alert"] = watch.alert
    return report


def before(first, when):
    require(set(first) == set(SENSED + ISSUED), "Incomplete first differences")
    return (any(first[k] is not None and first[k] <= when for k in SENSED)
            or any(first[k] is not None and first[k] < when for k in ISSUED))


def switched_words(tick, a, b, active, changed):
    if tick is None:
        return []
    # Targets in the issuing process, same-state alternatives and the two motor readbacks
    # from the next solver boundary must all agree, including their direction.
    p, = [v for v in active["probes"] if v["tick"] == tick]
    q, = [v for v in changed["probes"] if v["tick"] == tick]
    old = [bits(x) for x in a["delivered"][tick]]
    new = [bits(x) for x in b["delivered"][tick]]
    require(len(old) == len(new) == 8, "Incomplete native targets")
    linked = (old == a["host_words"][tick] == p["measured"] == q["alternative"]
              and new == b["host_words"][tick] == q["measured"] == p["alternative"])
    return [i for i, (x,y) in enumerate(zip(old, new, strict=True))
            if linked and x != y and (x | y) & 0x7fffffff]


def identify(live, response, triple, signals, observed, route):
    base, original, changed = triple
    a = observed[original]["activation"]
    b = observed[changed]["activation"]
    length = 1200 if route else 1440
    alerts = [observed[k]["activation"]["alert"] for k in triple]
    cue = a["alert"] if a["alert"] == b["alert"] else None
    prior = before(live, 181) or before(response, cue if cue is not None else length)
    slots = switched_words(cue, signals[original], signals[changed], a, b) if not prior else []
    role = "route" if route else "full"
    starts = [observed[k]["stride"][role]["first_at_600hz"] for k in (original, changed)]
    signed = a["screen"] and b["screen"] and live["schedule"] == 181
    ready = (not prior and signed and cue is not None and response["schedule"] == cue
             and cue+12 < length and bool(slots) and all(t is None or t > 5*cue for t in starts))
    return dict(cells=triple, alerts=alerts, common=cue, changed_slots=slots, earlier_difference=prior,
                stride_delivered=signed, first_veto_at_600hz=starts, identified=ready)


def follow(witness, pair, controls):
    old, new = pair
    grades = []
    for run in pair:
        marks = {}
        for phase, evidence in (("screen", "screen"), ("full", "extension")):
            marks[phase] = evaluate(run["stride"][phase], [r["stride"][phase] for r in controls],
                                    phase, run["activation"][evidence])
        grades.append(marks)
    original, response = grades
    lead = old["stride"]["full"]
    trigger = witness["common"]
    veto = lead["first_at_600hz"]
    loss = (veto is not None and lead["ties"] == [["tilt", None]] and trigger is not None
            and trigger >= 520 and veto >= 5 * (trigger + 12))
    shared = (original["screen"]["verdict"] == response["screen"]["verdict"] == "gain"
              and original["screen"]["active_distance_m"] == response["screen"]["active_distance_m"])
    attributed = witness["identified"] and loss and shared
    tilt_free = "tilt" not in new["stride"]["full"]["screen"]["failures"]
    candidate = combined([v["verdict"] for v in response.values()])
    verdict = candidate if attributed or candidate == "miss" else "unknown"
    return dict(original=original, returned=response, original_tilt_after_warning=loss, same_early_gain=shared,
                attributable=attributed, return_without_tilt=tilt_free, verdict=verdict)


def decision(packets, observed, signals, route, *, neutral=False):
    roster, last = schedule, "return"
    if neutral:
        from creature_neutral_return import schedule as roster, SCHEMA
        require(all(p["schema_version"] == SCHEMA for p in packets), "Mixed neutral assignment")
        last = "neutral"
    names = [p["cell_id"] for p in packets]
    horizon = 1200 if route else 1440
    require(names == [label(*key) for key in roster(route)] and set(names) == set(observed) == set(signals)
            and all(p["decisions"] == horizon and p["host"] == "rapier_parry"
                    and p["attempt_id"] == packets[0]["attempt_id"] for p in packets), "Incomplete return panel")
    links, matched, cases = [], [], []

    def compare(left, right, kind):
        first = differences(signals[left], signals[right])
        links.append(dict(left=left, right=right, comparison=kind, first=first))
        return first

    for body, side in product([2] if route else [2, 4], (0, 1)):
        references = [label(body, side, "r7", i) for i in range(1 if route else 2)]
        trials = []
        for rep in range(len(references)):
            keys = [label(body, side, c, rep) for c in ("r7", "v187", last)]
            ref, original, changed = keys
            live = compare(ref, original, "program")
            delta = compare(original, changed, "response")
            if rep:
                for k in keys:
                    compare(k[:-1]+"0", k, "copies")
            proof = identify(live, delta, keys, signals, observed, route)
            if not route:
                proof["assessment"] = follow(proof, [observed[original], observed[changed]],
                                             [observed[k] for k in references])
                trials.append(proof["assessment"]["verdict"])
            matched.append(proof)
        if not route:
            cases.append(dict(body=body, sign=side, references=references, repetitions=trials, verdict=combined(trials)))
    delivered = all(r["delivery_eligible"] for r in observed.values())
    identified = all(x["identified"] for x in matched)
    results = None if route else dict(cases=cases, counts=dict(Counter(x["verdict"] for x in cases)),
                                       finite_lead=all(x["verdict"] == "gain" for x in cases))
    return dict(worlds=len(names), controls=horizon*len(names), route=route, comparisons=links,
                all_delivered=delivered, observed_before_response=any(x["earlier_difference"] for x in matched),
                all_switched=all(x["stride_delivered"] for x in matched), matched=matched, assessment=results,
                route_ready=route and delivered and identified, confirmed_gain=False, training_data_authority=False,
                automatic_adoption=False, equivalence_authority=False, physical_acceptance_authority=False,
                release_authority=False)
