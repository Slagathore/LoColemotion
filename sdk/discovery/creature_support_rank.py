"""Rank complete, unselected sweep groups on exposed walking starts only."""
from collections import Counter
import math

import creature_support_sweep as sweep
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


def _assess(file, metrics, bindings):
    c = sweep.expanded(file)
    metadata = sweep.panel(file)[2]
    validate_bindings(bindings, metadata)
    return population.episode_results(c, metrics, bindings, metadata, c["selection"])


def episodes(file, metrics, bindings):
    require(file in sweep.FILES, "Expected a screening role")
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


def summarize(groups):
    require(set(groups) == set(sweep.FILES), "Incomplete sweep owners")
    starts, descriptor, body = {}, {}, {}
    reasons = Counter()
    role_agreement = []
    controls = ("fixed27", "repeat", "baseline", "scheduler")
    for file in sweep.FILES:
        rows = groups[file]
        names = sweep.panel(file)[2]
        require(len(rows) == len(names) == 252, "Incorrect start count")
        bindings = [dict(cell_id=name["cell_id"], candidate_id=name["profile_id"],
                         descriptor_sha256=row["descriptor_sha256"], body_shape_sha256=row["body_shape_sha256"])
                    for row, name in zip(rows, names, strict=True)]
        require(same_bits(rows, episodes(file, [r["metrics"] for r in rows], bindings)),
                "Sweep score or input drift")
        for row, name in zip(rows, names, strict=True):
            require(same_bits({k:row[k] for k in name}, name), "Crossed role or start")
            b, start = name["body"], name["start"]
            arm = name["arm"]
            key = (b, start, arm, name["index"] if arm == "candidate" else name["group"])
            require(key not in starts and row["descriptor_sha256"] == descriptor.setdefault(b, row["descriptor_sha256"])
                    and row["body_shape_sha256"] == body.setdefault(b, row["body_shape_sha256"]),
                    "Duplicate or mixed geometry")
            failures = population.failure_codes(row["metrics"], population.DEFAULT_SELECTION)
            cost = row["velocity_error_m_s"]
            require(row["eligible"] is (not failures) and row["failure_codes"] == failures,
                    "Changed start disposition")
            if failures:
                require(cost is None, "Ineligible score")
            else:
                require(type(cost) in (float, int) and math.isfinite(cost) and cost >= 0., "Invalid velocity error")
            reasons.update(failures)
            starts[key] = row
    for b, start in sweep.TARGETS:
        role_agreement.append(dict(body=b, start=start, comparisons=9,
            matching_eligibility=sum(starts[b, start, "fixed27", i]["eligible"]
                == starts[b, start, "repeat", i]["eligible"] for i in range(9))))
    require(len(starts) == 1008 and len(set(descriptor.values())) == len(set(body.values())) == 2,
            "Incomplete or aliased sweep")
    by_body = {}
    leads = set()
    for b in (2, 4):
        def pair(arm, i):
            rows = [starts[b, t, arm, i] for t in (0, 1)]
            valid = all(row["eligible"] for row in rows)
            return dict(index=i, arm=arm, starts=[row["cell_id"] for row in rows],
                        eligible=valid, mean_error_m_s=sum(
                            row["velocity_error_m_s"] for row in rows)/2 if valid else None)

        comparisons = [pair(arm, i) for arm in controls for i in range(9)]
        variants = [pair("candidate", i) for i in range(sweep.COUNT)]
        complete = sorted((v for v in variants if v["eligible"]),
                          key=lambda v: (v["mean_error_m_s"], v["index"]))
        control_successes = sum(v["eligible"] for v in comparisons)
        shortlist = [] if control_successes else [v["index"] for v in complete[:2]]
        leads.update(shortlist)
        by_body[str(b)] = dict(ordered_eligible=[v["index"] for v in complete],
            references=comparisons, candidates=variants, eligible_controls=control_successes, shortlist=shortlist)
    return dict(screened=1008, variants=sweep.COUNT, control_agreement=role_agreement, bodies=by_body,
                failure_counts=dict(reasons), leads=sorted(leads), confirmed_gain=False,
                physical_acceptance_authority=False, training_data_authority=False,
                automatic_adoption=False, release_authority=False, equivalence_authority=False)
