"""Launch the predeclared three-arm Rapier comparison on the original discovery image."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_stride_transfer_contract as prior
from creature_stride_transfer_contract import controller_image
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_lean_return_inputs import IMAGE, HOST, build_packets, label, schedule
from creature_lean_return_comparison import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_lean_return_v3.json"
DESIGN = D / "creature_lean_return_design_v3.json"
COMPONENT = D / "creature_comparison_component_v30.json"
FIELD = "lean_return"
READER = D / "check_creature_lean_return.py"
ATTEMPT = "locolemotion_lean_return_attempt_v1"
DESIGN_SHA = "c0303794952fd07a13984a5240cc2775f9d33b213429d81683e0273e9d6bbc52"
CHECKS = {HOST:83}
GATES = prior.GATES + [("stride-lean-return", "test_creature_lean_return", 56)]


def keys(route=True):
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def history(d):
    component = load(checked(ROOT, d["component"]))
    require(component["stride_transfer"] == d["inherited_gate"]
            and component["discovery_image"] == d["discovery_image"], "Changed originating study")
    earlier = load(checked(ROOT, d["inherited_gate"]))
    prior.validate_plan(earlier)
    historical = {k:load(checked(ROOT, v)) for k,v in d["reviewed"].items()}
    require(set(historical) == {"transfer","warning","reversion","period","speed","width"}
            and all(r["source_commit"] == d["source_parent_commit"] and r["all_attempts_retained"]
                    and not r["training_data_authority"] and not r["release_authority"]
                    for r in historical.values()), "Unbound prior records")
    trial = historical.pop("transfer")
    outcome = trial["outcome"]
    summary = outcome["summary"][HOST]
    require(trial["all_claims_accounted"] and trial["accounting_agreement"] and not trial["invalid_worlds"]
            and not trial["withheld_worlds"] and trial["world_build_count"] == 80
            and trial["solver_steps"] == 191008 and outcome["all_switched"]
            and not outcome["observed_before_response"] and not outcome["signed_lead"]
            and summary["r7"]["full"]["eligibility"] == {"eligible":8}
            and summary["v187"]["screen"]["eligibility"] == {"eligible":8}
            and summary["v187"]["full"]["first_ties"] == {"tilt":8}, "Wrong Rapier losses")
    require(all(v["summary"]["agreement"] and v["world_build_count"] == v["solver_steps"] == 0
                for v in historical.values()), "Incomplete replay records")
    prior_results = {k:v["summary"]["result"] for k,v in historical.items()}
    info = prior_results["warning"]["groups"][HOST]
    check = prior_results["reversion"]
    require(info["lean"] == dict(labels=dict(timely=8,quiet=8),cases=4,direction=8,lead=[20,29])
            and info["unsupported"]["labels"] == dict(missed=8,quiet=8)
            and check["prefix_match"] and check["nominate"] and not check["physical_effect"]
            and check["roles"] == check["reversion_alerts"] == len(check["cells"]) == 8
            and set(check["cells"]) == {name for name in keys(False) if "_v187_" in name}
            and all(v["changed"] == [0,2,4,5,6] for v in check["cells"].values())
            and not prior_results["period"]["prioritize"] and prior_results["speed"]["commands"] == 95504
            and prior_results["width"]["matched"] and prior_results["width"]["recommend"],
            "Missing warning or counterfactual evidence")
    return earlier


def reconcile(d, earlier):
    # The aggregate across the four former images cannot price a Rapier-only panel.
    recorded = d["preflight_refusal"]
    root = ARCHIVE.resolve(strict=True)
    where = root / recorded["archive_relative_path"]
    require(where.parent == root and where.resolve(strict=True) == where, "Changed refusal location")
    audit = load(checked(where, recorded["receipt"]))
    summary = load(checked(where, audit["stdout"]))
    old = load(checked(ROOT,d["rejected_design"]))
    draft = load(checked(ROOT,d["rejected_plan"]))
    pilot = len(keys(True)) * d["route_steps"]
    main = len(keys(False)) * d["steps"]
    require(audit["ok"] and audit["source_commit"] == d["source_parent_commit"]
            and audit["prospective_tree"] == summary["tree"] and summary["focused"] == 548
            and summary["disposition"] == "budget_refused" and summary["start_authorized"] is False
            and summary["design"] == d["rejected_design"] and summary["plan"] == d["rejected_plan"]
            and summary["reported"] == old["costs"]["native_steps"] == draft["costs"]["native_steps"] == 83520
            and summary["expected"] == d["costs"]["native_steps"] == d["costs"]["transactions"] == pilot+main
            and d["hosts"] == [HOST] and d["reader_schedule"] == dict(earlier["reader_schedule"],
                question="Does partitioned replay preserve the six ordered Rapier pilot starts at the 1200-command horizon?")
            and all(encode(old[k]) == encode(d[k]) for k in old if k not in ("costs","capture","reader_schedule"))
            and dict(old["costs"],native_steps=pilot+main) == d["costs"], "Invalid Rapier step accounting")



def verify_reader_history(source, recorded):
    """The later Jolt pilot added one schema branch after the Rapier repair."""
    import hashlib

    # Bind the live file first. Only the exact added branch can be removed
    # when comparing with the reader measured by the older offline study.
    require(hashlib.sha256(source).hexdigest() ==
            "019235dfb202bced2e9e9b0cb43b76107b62d26b160f8912fd63b78a89182dd4",
            "Unreviewed reconstruction source")
    added = b'''    elif schema == "locolemotion_jolt_lean_input_v1":
        from check_creature_jolt_lean_inputs import binding
        assert signed and p["host"] == "godot_jolt" and type(n) is int
        binding(p)
        horizon = 300
'''
    require(source.count(added) == 1
            and hashlib.sha256(source.replace(added, b"")).hexdigest() == recorded,
            "Changed historical reader")


def original_design(d):
    # A technical failure consumes the old pilot, while its behavioral question stays open.
    previous = load(checked(ROOT, d["previous_design"]))
    published = load(checked(ROOT, d["component"]))
    rejected = load(checked(ROOT, d["stopped_pilot"]))
    check = load(checked(ROOT, d["reader_check"]))
    plan = load(checked(ROOT, d["previous_plan"]))
    require(published["return_design"] == d["previous_design"]
            and published["lean_return"] == d["previous_plan"]
            and published["source_parent_commit"] == previous["source_parent_commit"]
            and previous["component"] == published["previous_component"]
            and plan["route"] == "sdk2-lean-return-route-v2" and plan["id"] == "sdk2-lean-return-v2",
            "Unbound predecessor")
    require(all(encode(plan[k]) == encode(v) for k, v in previous.items())
            and all(encode(d[k]) == encode(v) for k, v in previous.items()
                    if k not in ("component", "source_parent_commit")), "Changed pilot protocol")
    require(all(x["component"] == {k:d["component"][k] for k in ("path", "sha256")} and x["source_commit"] == d["source_parent_commit"]
                and x["all_attempts_retained"] and not x["confirmed_gain"] and not x["release_authority"]
                for x in (rejected, check)), "Changed correction records")
    stop, = rejected["jobs"]
    require(rejected["protocol"] == d["previous_plan"] and rejected["design"] == d["previous_design"]
            and rejected["status"] == "invalid_pilot_reader_horizon_refusal" and rejected["outcome"] is None
            and rejected["invalid_worlds"] == 6 and rejected["withheld_worlds"] == 24
            and rejected["verified_decisions"] == rejected["scored_worlds"] == 0
            and stop["main_untouched"] and not stop["route_authority"]
            and stop["owner"] == plan["route"] and stop["hold"] == plan["id"], "Invalid prior disposition")
    failed = stop["failed_verification"]
    proof = check["summary"]["result"]
    require(check["summary"]["agreement"] and check["design"]["parents"] == [
                [stop["owner"], stop["receipt"]["sha256"]],
                [failed["archive_relative_path"], failed["receipt"]["sha256"]]]
            and proof["streams"] == proof["original_refusals"] == 6 and proof["downstream_exact"]
            and proof["unscored"] and proof["main_withheld"] == 24 and not proof["can_authorize"]
            and proof["commands"] == 7200 and proof["observations"] == 7206,
            "Reader repair did not match the offline comparison")
    verify_reader_history((D / "creature_jolt_reconstruction.py").read_bytes(), check["summary"]["controls"]["script"])
    fix = d["reader_repair"]
    require(fix["worker_count"] == 4 and fix["serial_required"] and not fix["old_pilot_authority"]
            and not fix["old_main_permission"] and not fix["transfer_of_grade"], "Rehearsal cannot grant a start")
    return previous


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed warning rule")
    d = load(DESIGN)
    previous = original_design(d)
    earlier = history(previous)
    reconcile(previous, earlier)
    require(all(encode(d[k]) == encode(earlier[k]) for k in (
            "seed","starts","condition","pilot_bodies","bodies","pilot_repetitions","repetitions","steps",
            "frequency","eligibility","storage_min_gib","reconstruction_limit_s","worker_limit_s","exit_sequence",
            "shutdown","opening_schedules","discovery_image","build_source","controller_sha256",
            "build_receipt","build_plan","build_tree")), "Changed controls")
    require(d["hosts"] == d["measured_hosts"] == [HOST] and d["arms"] == ["r7","v187","return"]
            and d["route_steps"] == 1200 and d["steps"] == 1440
            and d["route_worlds"] == len(keys()) == 6 and d["main_worlds"] == len(keys(False)) == 24
            and d["trigger"] == dict(first=182, threshold_rad=.2, observations=3, relation="strictly_greater",
                                      family="lateral_wave", minimum_lead=12)
            and d["gate_only_controls"] == CHECKS and d["costs"]["validate_per_image"] == CHECKS
            and d["costs"]["route_validate"] == sum(keys().values()) == 498
            and d["costs"]["main_validate"] == sum(keys(False).values()) == 1992
            and d["costs"]["transactions"] == 41760 and d["costs"]["native_steps"] == 41760
            and d["test_images"]["discovery"] == 9 and d["controller_sha256"] == IMAGE
            and d["world_build_count"] == d["solver_steps"] == 0
            and all(d[k] is False for k in ("automatic_adoption","training_data_authority","model_trained",
                    "qualification_authority","equivalence_authority","physical_acceptance_authority",
                    "release_authority","challenge_execution_authority")), "Changed comparison")
    inherited = {k:earlier[k] for k in ("godot_version","instrumented_version","executables","runtime",
                 "reply_policy","witness_policy","opening","opening_result","experiment","godot_dependencies",
                 "signed_transfer")}
    return dict(d, **inherited, id="sdk2-lean-return-v3", route="sdk2-lean-return-route-v3",
                gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix(),
                route_controls=7200, main_controls=34560)


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound warning plan")
    required = {t["path"] for t in load(checked(ROOT, p["component"]))["source_pins"]}
    required.update(t.relative_to(ROOT).as_posix() for t in D.glob("*creature_lean_return*.py"))
    required.update(v["path"] for k,v in p.items() if k not in ("build_receipt","build_plan")
                    and isinstance(v, dict) and "path" in v)
    required.update(v["path"] for v in p["reviewed"].values())
    required.update([DESIGN.relative_to(ROOT).as_posix(), p["independent_reader"], *p["godot_dependencies"]])
    paths = {x["path"] for x in p["source_pins"]}
    require(len(paths) == len(p["source_pins"]) and required <= paths, "Missing return source")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(controller_image(plan))
    packets = build_packets(plan, rev, route, attempt, core)
    require([p["cell_id"] for p in packets] == list(keys(route)), "Changed start order")
    return packets


def matches_gate(record):
    panel_ids = keys(record["route"])
    require(record["schema_version"] == ATTEMPT
            and record["runtime_probes"] == {"identity-godot_jolt":expected_id(False),
                 "identity-godot_jolt_metered":expected_id(True)}
            and record["safety_controls"] == {k:n for k,_,n in GATES}
            and record["adapter_controls"] == panel_ids and record["zero_world_gate_passed"] is True
            and set(record["packets"]) == set(panel_ids) == set(record["dispositions"])
            and all(type(q) is str and len(q)==64 and set(q) <= set("0123456789abcdef")
                    for q in record["packets"].values())
            and not record["physical_started"] and not record["started_cells"] and not record["observations"],
            "Incomplete Rapier return checks")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    result = source["result"]
    require(result["all_switched"] and result["route_ready"] and result["assessment"] is None
            and result["controls"] == 7200 and result["worlds"] == 6 and len(result["matched"]) == 2
            and all(q["identified"] and q["changed_slots"] and q["common"] + 12 < 1200
                    for q in result["matched"]), "Missing response in pilot")
    return proof


def suite_images(folder, plan, tools):
    prior.suite_images(folder, plan, tools, gates=GATES)
