"""Apply the original short screen and the full-horizon rule to every fresh repeat."""

import math

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import population
import creature_stride_repeat as plan
from creature_stride_rank import validate_bindings

PROBES = plan.policy.PROBES


def score(file, metrics, bindings, short):
    import creature_stride_breadth as breadth
    protocol = breadth if file in (breadth.ROUTE, *breadth.FILES) else plan
    c = protocol.expanded(file)
    roles = protocol.panel(file)[2]
    (breadth.validate_bindings if protocol is breadth else validate_bindings)(bindings, roles)
    if short:
        c["outer_steps"] = 520
    return population.episode_results(c, metrics, bindings, roles, c["selection"])


def rehearse(file, bindings):
    fake = dict(minimum_height_m=.35, torso_contact_steps=0, safe_no_actuation_steps=0,
                ground_contact_steps=13, nonzero_force_steps=9, forward_displacement_m=.48,
                lateral_displacement_m=0.)
    metrics = [dict(fake, maximum_tilt_rad=.6 if i % 2 else .61) for i in range(len(bindings))]
    for short in (True, False):
        rows = score(file, metrics, bindings, short)
        require(all(r["eligible"] is bool(i % 2) for i, r in enumerate(rows)), "Confirmation eligibility")


def validate(row, early, proof):
    require(set(proof) == {"cell_id", "checked", "changed", "start", "screen_end", "end", "first_crossing",
                           "crossed_samples", "peak_excess"}
            and proof["cell_id"] == row["cell_id"] == early["cell_id"] and proof["checked"] == list(PROBES)
            and all(type(t) is int for t in proof["checked"]), "Confirmation probe chronology")
    changed = proof["changed"]
    require(type(changed) is list and all(type(t) is int and t in PROBES[1:] for t in changed)
            and changed == sorted(set(changed)) and (row["arm"] == "candidate" or not changed),
            "Unverified delivery")
    n, first, excess = proof["crossed_samples"], proof["first_crossing"], proof["peak_excess"]
    require(type(n) is int and 0 <= n <= 7200 and type(excess) in (int, float) and math.isfinite(excess)
            and ((n == 0 and first is None and excess == 0.)
                 or (n > 0 and type(first) is int and 1 <= first <= 7201-n and excess > 0.)),
            "Inconsistent full joint counts")
    for key in ("start", "screen_end", "end"):
        vector = proof[key]
        require(type(vector) is list and len(vector) == 2
                and all(type(v) in (int, float) and math.isfinite(v) for v in vector), "Nonfinite endpoint")
    short, long = early["metrics"], row["metrics"]
    require(long["minimum_height_m"] <= short["minimum_height_m"]
            and long["maximum_tilt_rad"] >= short["maximum_tilt_rad"]
            and all(0 <= long[k]-short[k] <= (920 if k == "safe_no_actuation_steps" else 4600)
                    for k in long if k.endswith("_steps")), "Inconsistent prefix")


def window(row, proof, early):
    end, duration = (proof["screen_end"], 280/120) if early else (proof["end"], 10.)
    require(end == [row["metrics"][k + "_displacement_m"] for k in ("forward", "lateral")],
            "Wrong repeat endpoint")
    x, y = [a-b for a, b in zip(end, proof["start"], strict=True)]
    first = proof["first_crossing"]
    joint = first is not None and (not early or first <= 2600)
    safe = row["eligible"] and not joint
    return dict(displacement=x, lateral=y, tracking=math.hypot(x/duration-.2, y/duration) if safe else None,
                excess=max(0., x-.2*duration), safe=safe, moving=end[0] > 0. and x > 0., joint=joint,
                delivered=any((tick < 520) == early for tick in proof["changed"]))


def measure(file, metrics, prefix, bindings, proofs):
    import creature_stride_breadth as breadth
    require(file in plan.FILES or file in breadth.FILES, "Pilot has no grade")
    long, short = (score(file, values, bindings, early) for values, early in ((metrics, False), (prefix, True)))
    episodes = []
    for r, s, p in zip(long, short, proofs, strict=True):
        validate(r, s, p)
        early = {k: s[k] for k in ("eligible", "failure_codes", "metrics", "velocity_error_m_s")}
        episodes.append(dict(r, proof=p, window=window(r, p, False),
                             screen=dict(early, window=window(s, p, True)),
                             later_displacement_m=p["end"][0]-p["screen_end"][0]))
    return episodes


def compare(target, controls):
    """Use the strongest of all six same-opening controls at each endpoint."""
    require(len(controls) == 6 and len({r["cell_id"] for r in controls}) == 6
            and all(r["arm"] in ("rise_low", "rise_mid") and r["index"] is None
                    and all(r[k] == target[k] for k in ("body", "start", "opening")) for r in controls)
            and sorted(r["group"] for r in controls) == [0, 0, 1, 1, 2, 2], "Unmatched repeat controls")
    result = {}
    for endpoint in ("screen", "full"):
        sample = lambda r: r["screen"] if endpoint == "screen" else r
        entry = sample(target)
        current = entry["window"]
        reasons = list(entry["failure_codes"])
        if current["joint"]:
            reasons.append("joint")
        if not current["moving"]:
            reasons.append("no_progress")
        if not current["delivered"]:
            reasons.append("no_delivery")
        references = [sample(c)["window"] for c in controls]
        margin = None
        if any(not w["safe"] for w in references):
            reasons.append("reference_veto")
        elif current["safe"]:
            margin = current["displacement"] - max(w["displacement"] for w in references)
            if margin <= 0.:
                reasons.append("no_gain")
        result[endpoint] = dict(reasons=reasons, margin=margin)
    return dict(result, cell=target["cell_id"], body=target["body"], start=target["start"],
                group=target["group"], passed=not any(item["reasons"] for item in result.values()))


def summarize(groups):
    require(list(groups) == list(plan.FILES), "Missing or reordered confirmation owner")
    all_rows = []
    for file, rows in groups.items():
        bindings = [dict(cell_id=r["cell_id"], candidate_id=r["profile_id"], descriptor_sha256=r["descriptor_sha256"],
                         body_shape_sha256=r["body_shape_sha256"]) for r in rows]
        fresh = measure(file, [r["metrics"] for r in rows], [r["screen"]["metrics"] for r in rows],
                        bindings, [r["proof"] for r in rows])
        require(same_bits(rows, fresh), "Crossed or altered full comparison")
        all_rows.extend(rows)
    require(len(all_rows) == len({r["cell_id"] for r in all_rows}) == 132, "Missing repeat starts")
    controls = [r for r in all_rows if r["index"] is None]
    require(len(controls) == 96, "Incomplete control coverage")
    by_lead, survivors = [], []
    for index in plan.SELECTED:
        cases = []
        for target in all_rows:
            if target["index"] == index:
                matched = [r for r in controls if all(target[k] == r[k] for k in ("body", "start", "opening"))]
                cases.append(compare(target, matched))
        require(len(cases) == 12 and len({(r["body"], r["start"], r["group"]) for r in cases}) == 12,
                "Incomplete signed repeats")
        passed = sum(q["passed"] for q in cases)
        by_lead.append(dict(index=index, cases=cases, passes=passed))
        if passed == 12:
            survivors.append(index)
    return dict(programs=by_lead, survivors=survivors, controls=96, starts=132, transfer_established=False,
                physical_acceptance_authority=False, release_authority=False, training_data_authority=False,
                automatic_adoption=False, qualification_authority=False)
