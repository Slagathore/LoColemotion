"""Rank complete stride groups on exposed walking starts only."""
from collections import Counter
import math

import creature_stride_sweep as sweep
from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import population


def validate_bindings(bindings, metadata):
    expected = sweep.read(sweep.PLAN)["body_identity"]
    require(len(bindings) == len(metadata) and set(expected) == {"2", "4"}, "Incomplete binding table")
    for actual, role in zip(bindings, metadata, strict=True):
        require(type(actual) is dict and actual.get("cell_id") == role["cell_id"]
                and actual.get("candidate_id") == role["profile_id"], "Crossed cell or candidate")
        for key in ("descriptor_sha256", "body_shape_sha256"):
            # These are tagged public compiler identities. A bare file digest,
            # even with the same payload, denotes a different interface.
            digest = actual.get(key)
            require(type(digest) is str and len(digest) == 71 and digest.startswith("sha256:")
                    and all(c in "0123456789abcdef" for c in digest[7:])
                    and digest == expected[str(role["body"])][key], "Invalid body binding")


def _protocol(file):
    if file in sweep.FILES or file == sweep.ROUTE:
        return sweep
    import creature_stride_segments as segments
    require(file in segments.FILES or file == segments.ROUTE, "Unknown stride rank input")
    return segments


def _assess(file, metrics, bindings):
    protocol = _protocol(file)
    c = protocol.expanded(file)
    metadata = protocol.panel(file)[2]
    validate_bindings(bindings, metadata)
    return population.episode_results(c, metrics, bindings, metadata, c["selection"])


def episodes(file, metrics, bindings):
    require(file in _protocol(file).FILES, "Expected a screening role")
    return _assess(file, metrics, bindings)


def rehearse(file, bindings):
    """Check the real preflight identities with synthetic observations only."""
    mock = dict(minimum_height_m=.35, maximum_tilt_rad=.61, torso_contact_steps=0,
                safe_no_actuation_steps=0, ground_contact_steps=15, nonzero_force_steps=5,
                forward_displacement_m=.48, lateral_displacement_m=0.)
    metrics = [dict(mock, maximum_tilt_rad=.6 if i % 2 else .61) for i in range(len(bindings))]
    rows = _assess(file, metrics, bindings)
    require(all(row["eligible"] is bool(i % 2) for i, row in enumerate(rows)),
            "Synthetic eligibility changed")


def assess_window(row, proof):
    """Do not replace the original six eligibility conditions with the extra checks."""
    actual = proof["changed"]
    require(set(proof) == {"cell_id", "checked", "changed", "start", "end", "first_crossing",
                           "crossed_samples", "peak_excess"}
            and proof["cell_id"] == row["cell_id"] and proof["checked"] == list(sweep.policy.PROBES)
            and all(type(t) is int for t in proof["checked"])
            and type(actual) is list and actual == sorted(set(actual))
            and all(type(t) is int and t in sweep.policy.PROBES[1:] for t in actual)
            and (row["arm"] == "candidate" or not actual), "Probe identity, order or scope")
    n, first, excess = proof["crossed_samples"], proof["first_crossing"], proof["peak_excess"]
    require(type(n) is int and 0 <= n <= 2600 and type(excess) in (int, float) and math.isfinite(excess)
            and ((n == 0 and first is None and excess == 0.)
                 or (n > 0 and type(first) is int and 1 <= first <= 2601-n and excess > 0.)),
            "Inconsistent joint-limit observations")
    start, end = proof["start"], proof["end"]
    m = row["metrics"]
    require(all(type(pair) is list and len(pair) == 2
                and all(type(v) in (int, float) and math.isfinite(v) for v in pair) for pair in (start, end))
            and end == [m["forward_displacement_m"], m["lateral_displacement_m"]], "Stride endpoint mismatch")
    x, side = end[0]-start[0], end[1]-start[1]
    duration = 280/120
    safe = row["eligible"] and n == 0
    return dict(displacement=x, lateral=side, tracking=math.hypot(x/duration-.2, side/duration) if safe else None,
                excess=max(0., x - .2*duration), safe=safe, moving=end[0] > 0. and x > 0.,
                delivered=bool(actual))


def measure(file, metrics, bindings, witnesses):
    values = episodes(file, metrics, bindings)
    return [dict(r, proof=w, window=assess_window(r, w)) for r, w in zip(values, witnesses, strict=True)]


def compare(target, controls):
    reasons = list(target["failure_codes"])
    if target["proof"]["crossed_samples"]:
        reasons.append("joint")
    w = target["window"]
    if not w["delivered"]:
        reasons.append("no_delivery")
    if not w["moving"]:
        reasons.append("no_progress")
    if any(not r["window"]["safe"] for r in controls):
        reasons.append("reference_veto")
    margin = None
    if w["safe"] and "reference_veto" not in reasons:
        margin = w["displacement"] - max(r["window"]["displacement"] for r in controls)
        if margin <= 0.:
            reasons.append("no_gain")
    return dict(cell=target["cell_id"], body=target["body"], start=target["start"], reasons=reasons, margin=margin)


def summarize(groups):
    require(set(groups) == set(sweep.FILES), "Incomplete stride sweep")
    bank = {}
    for file in sweep.FILES:
        rows = groups[file]
        require(len(rows) == 252, "Stride owner coverage")
        bindings = [{k: r[k] for k in ("cell_id", "profile_id", "descriptor_sha256", "body_shape_sha256")}
                    for r in rows]
        for b in bindings:
            b["candidate_id"] = b.pop("profile_id")
        expected = measure(file, [r["metrics"] for r in rows], bindings, [r["proof"] for r in rows])
        require(same_bits(expected, rows), "Crossed stride scores or control inputs")
        for r in rows:
            k = (r["body"], r["start"], r["arm"], r["index"] if r["arm"] == "candidate" else r["group"])
            require(k not in bank, "Duplicate stride score")
            bank[k] = r
    require(len(bank) == 1008, "Incomplete stride case set")
    agreement = []
    for b, t in sweep.TARGETS:
        same = sum(bank[b, t, "fixed27", i]["eligible"] == bank[b, t, "repeat", i]["eligible"] for i in range(6))
        agreement.append(dict(body=b, start=t, comparisons=6, matching_eligibility=same))
    variants, ranking = [], []
    counts = Counter()
    for i, factors in enumerate(sweep.policy.FACTORS):
        reference = "rise_low" if factors[0] == 5 else "rise_mid"
        cases = [compare(bank[b, t, "candidate", i], [bank[b, t, reference, j] for j in range(6)])
                 for b, t in sweep.TARGETS]
        failures = sorted({reason for case in cases for reason in case["reasons"]})
        counts.update(failures)
        score = None
        if not failures:
            gains = [v["margin"] for v in cases]
            score = [min(gains), math.fsum(gains)/4]
            ranking.append((-score[0], -score[1], i))
        variants.append(dict(index=i, factors=list(factors), cases=cases, reasons=failures, score=score))
    order = [r[2] for r in sorted(ranking)]
    return dict(variants=variants, ranking=order, leads=order[:3], failure_counts=dict(counts),
                control_agreement=agreement, confirmed_gain=False, training_data_authority=False,
                automatic_adoption=False, release_authority=False)
