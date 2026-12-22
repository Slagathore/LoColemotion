"""Matched full-capture costs. This study never selects a walking policy."""

from fractions import Fraction
import hashlib
import math
import re

import creature_amplitude_repeat as repeat
import creature_opening_amplitude as screen
from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read

STUDY = "pair_clock_v1"
PLAN = "creature_pair_clock_design_v1.json"
FILES = (
    "creature_pair_clock_a_route_v1.json", "creature_pair_clock_b_route_v1.json",
    "creature_pair_clock_a_1_v1.json", "creature_pair_clock_b_1_v1.json",
    "creature_pair_clock_b_2_v1.json", "creature_pair_clock_a_2_v1.json",
)
ORDER = (2, 4, 2, 4, 4, 2)
DESIGN_SHA = "a8f18214fcdd47da4757af31be71a56b2b5b4a5ffc62ce99f3cc917029e09f73"
GATES = repeat.GATES + [("pair-clock", "test_creature_pair_clock", 48)]
Batch, Cell, Probe = repeat.Batch, repeat.Cell, repeat.Probe


def design():
    require(hashlib.sha256((HERE/PLAN).read_bytes()).hexdigest() == DESIGN_SHA, "Timing design changed")
    d = read(PLAN)
    require(d["schema_version"] == "locolemotion_pair_clock_design_v1" and d["order"] == list(ORDER)
            and d["signs"] == [-.0045, .0045] and d["seed"] == 1062259 and d["steps"] == [289, 1440]
            and d["body"] == 2 and d["condition"] == 1 and d["worlds_per_role"] == 16
            and (d["worker_percent"], d["owner_percent"], d["inclusive_percent"]) == (10, 5, 5)
            and d["maximum_bytes"] == 2**28 and d["safety_gate_required"] is True
            and all(d[k] is False for k in repeat.NO_CLAIMS), "Timing population or rule changed")
    for row in d["antecedents"]:
        path = HERE.parent.parent / row["path"]
        require(path.stat().st_size == row["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"], "Timing predecessor changed")
    return d


def dependencies():
    code = [HERE/n for n in (PLAN, *FILES, "creature_pair_clock.py", "creature_pair_capture.py",
            "check_creature_pair_clock.py", "test_creature_pair_clock.py")]
    basis = [HERE.parent.parent / p["path"] for p in design()["antecedents"]]
    return list(dict.fromkeys([*repeat.dependencies(), *code, *basis]))


def declaration(file):
    from creature_native import gates
    require(file in FILES, "Unknown timing role")
    n = FILES.index(file)
    pilot = n < 2
    p = design()
    c = repeat.declaration(repeat.ROUTE if pilot else repeat.MAINS[0])
    cells, speeds, _ = screen.panel(True)
    c["production_entrypoints"].extend(("sdk/discovery/creature_pair_clock.py",
                                        "sdk/discovery/creature_pair_capture.py"))
    c.update(study=STUDY, campaign_id=file[:-5], purpose=p["question"], cells=cells,
             initial_lateral_velocities_m_s=speeds, design_sha256=DESIGN_SHA, predecessor=p["predecessor"],
             maximum_worlds_per_batch=ORDER[n], repetition=0 if pilot else 1+(n >= 4), timing_position=n,
             decision=dict(unit=p["unit"], stop=p["stop"], design=PLAN),
             coverage=p["pilot" if pilot else "discovery"], covered_code_path_risks=p["risks"],
             not_covered=p["excluded"])
    c["safety_controls"] = [dict(name=a, module=b, count=m) for a, b, m in gates(c)]
    return c


def validate(c):
    file = c["campaign_id"]+".json"
    require(same_bits(c, declaration(file)) and len(c["cells"]) == 16 and c["capture_mode"] == "full"
            and c["seed"] == 1062259 and c["timestep_s"] == 1/600
            and c["maximum_trace_bytes_per_stream"] == 2**28 and c["native_reads_reduced"] is True
            and c["minimum_free_storage_bytes"] == 48*2**30
            and same_bits(c["selection"], screen.population.DEFAULT_SELECTION), "Changed timing declaration")
    prior = read("creature_paired_controller_result_v1.json")
    require(prior["source_commit"] == design()["source"] and prior["summary"]["agreement"]
            and prior["summary"]["comparisons"] == 112 and prior["summary"]["result"]["priority"] is True
            and not any(prior[k] for k in repeat.NO_CLAIMS), "Missing paired stream calculation")


def route_file(c):
    name = c["campaign_id"]+".json"
    require(name in FILES[2:] and c["study"] == STUDY and c["mode"] == "development_discovery"
            and c["maximum_worlds_per_batch"] == ORDER[FILES.index(name)], "Unregistered pilot link")
    return FILES[0 if c["maximum_worlds_per_batch"] == 2 else 1]


def coverage(folder, c, audit):
    validate({k: v for k, v in c.items() if k != "naconmax"})
    require(c["campaign_id"]+".json" in FILES[:2], "Wrong pilot role")
    return screen.check_pilot(folder, c, audit, c["maximum_worlds_per_batch"], 289, Cell)


def positive(value):
    require(type(value) in (float, int) and math.isfinite(value) and value > 0, "Invalid wall time")
    return value


def check_chain(responses):
    from creature_native import gates
    require(type(responses) is list and 1 <= len(responses) <= 6, "Nonempty contiguous timing roles")
    commit = responses[0]["source_commit"]
    require(re.fullmatch("[0-9a-f]{40}", commit), "Timing source")
    routes, seen = {}, set()
    roles = screen.panel(True)[2]
    for index, r in enumerate(responses):
        file = FILES[index]
        contract = declaration(file)
        steps = 16 * contract["outer_steps"]
        name, receipt = r["archive_relative_path"], r["owner_receipt"]
        digest = receipt["sha256"]
        require(r["file"] == file and r["source_commit"] == commit and r["width"] == ORDER[index]
                and re.fullmatch("sdk2-"+file[:-5].replace("_", "-")+"-[0-9a-f]{32}", name)
                and digest not in seen and re.fullmatch("[0-9a-f]{64}", digest) and receipt["path"] == "receipt.json"
                and r["worlds"] == 16 and r["controls_passed"] == sum(n for _, _, n in gates(contract))
                and r["cleanup_reports_verified"] == len(gates(contract))+3
                and r["full_rows"] == r["controller_rows_replayed"] == r["planner_checks"] == steps
                and r["full_samples"] == r["native_samples_verified"] == steps*5
                and positive(r["owner_wall_s"]) >= positive(r["worker_wall_s"])
                and r["validation_agreement"] is True and r["confirmed_gain"] is False
                and all(r[k] is False for k in repeat.NO_CLAIMS), "Unverified timing role")
        seen.add(digest)
        screen.check_delivery(r["delivery"], roles, contract["outer_steps"])
        if index < 2:
            proof = r["coverage"]
            require("route_prerequisite" not in r and "episodes" not in r
                    and proof["complete"] is True and proof["worlds"] == 16 and proof["matched_repeats"] == 2
                    and proof["matched_return_starts"] == 4 and proof["reference_checked"] == steps
                    and same_bits(proof["delivery"], r["delivery"]), "Incomplete timed pilot")
            routes[file] = dict(archive_relative_path=name, receipt_sha256=digest, source_commit=commit,
                                artifacts_verified=r["artifacts_verified"], route_worlds=16,
                                coverage_complete=True, physical_acceptance_authority=False)
        else:
            require("coverage" not in r and same_bits(r["route_prerequisite"], routes[route_file(contract)]),
                    "Mismatched timing pilot")
            for row, role in zip(r["episodes"], roles, strict=True):
                expected = repeat.score.full_episode(role, row["metrics"], row["first_steps"], row["through_136"])
                require(same_bits(row, expected), "Changed motion outcome")


def costs(responses, verification):
    check_chain(responses)
    require(len(responses) == len(verification) == 6, "Timing needs both orders")
    durations = []
    for r, v in zip(responses, verification, strict=True):
        durations.append(dict(worker=r["worker_wall_s"], owner=r["owner_wall_s"],
                              inclusive=r["owner_wall_s"] + positive(v)))
    pairs = []
    for a, b in ((2, 3), (5, 4)):
        changes = {k: 1-durations[b][k]/durations[a][k] for k in durations[a]}
        # Use the recorded binary64 seconds directly without rounding the savings for the decision.
        lead = all(100*Fraction(durations[b][k]) <= (100-limit)*Fraction(durations[a][k])
                   for k, limit in (("worker", 10), ("owner", 5), ("inclusive", 5)))
        pairs.append(dict(a=FILES[a], b=FILES[b], savings=changes, timing_lead=lead))
    return dict(durations=durations, pairs=pairs, timing_lead=all(q["timing_lead"] for q in pairs),
                automatic_adoption=False, equivalence_authority=False, physical_acceptance_authority=False)
