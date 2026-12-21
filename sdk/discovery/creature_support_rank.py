"""Rank complete, unselected sweep groups on exposed walking starts only."""
from collections import Counter
import math

import creature_support_sweep as sweep
from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import population


def episodes(file, metrics, bindings):
    require(file in sweep.FILES, "Expected a screening role")
    c = sweep.expanded(file)
    cells, _, metadata = sweep.panel(file)
    for v, cell in zip(bindings, cells, strict=True):
        require(v["candidate_id"] == cell["profile"]["id"]
                and all(type(v[k]) is str and len(v[k]) == 64
                        and all(ch in "0123456789abcdef" for ch in v[k])
                        for k in ("descriptor_sha256", "body_shape_sha256")), "Invalid binding")
    return population.episode_results(c, metrics, bindings, metadata, c["selection"])


def summarize(groups):
    require(set(groups) == set(sweep.FILES), "Incomplete sweep owners")
    starts, descriptor, body = {}, {}, {}
    reasons = Counter()
    role_agreement = []
    controls = ("fixed27", "repeat", "baseline", "scheduler")
    for file, (b, start) in sweep.FILES.items():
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
