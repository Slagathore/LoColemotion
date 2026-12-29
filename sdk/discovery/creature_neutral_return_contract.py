"""Bounded Rapier test of one neutral interval and controlled return to the wave."""

from pathlib import Path
import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_cycle_watch_contract as previous
import creature_feedback_contract as stock
from creature_neutral_return import IMAGE, HOST, PROGRAMS, decision as original_decision, label, packets as build_packets, schedule
from creature_reach_return_contract import CHECKS, controller_image
from creature_signed_contract import host, runtime, rapier_image, identify, expected_id
import creature_stride_transfer_contract as prior
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_neutral_return_v4.json"
DESIGN = D / "creature_neutral_return_design_v4.json"
COMPONENT = D / "creature_comparison_component_v60.json"
FIELD = "neutral_return"
READER = D / "check_creature_neutral_return.py"
ATTEMPT = "locolemotion_neutral_return_attempt_v4"
DESIGN_SHA = "dd8a1b3c90ab32238ef862f0f8c06b89fa4554e98e4eb84f567b3040eaa85e1d"
REGISTRATION = ("stride-neutral-return", "test_creature_neutral_return", 168)
GATES = previous.GATES + [REGISTRATION]
INHERIT = """authority automatic_adoption bodies build_plan build_receipt build_source
build_tree challenge_execution_authority component condition controller_sha256
cost_record discovery_image eligibility eligibility_note equivalence_authority
exit_sequence frequency gate_only_controls hosts inherited_gate ledger_scope
measured_hosts model_trained opening_schedules physical_acceptance_authority
pilot_bodies pilot_repetitions preparation qualification_authority
reconstruction_limit_s release_authority repetitions resources route_steps scope
seed selection shutdown solver_steps split starts steps storage_min_gib
training_data_authority worker_limit_s world_build_count godot_version
instrumented_version executables runtime reply_policy witness_policy opening
opening_result experiment godot_dependencies signed_transfer measurement_watch""".split()


def acquisition(route):
    require(type(route) is bool, "Expected an acquisition role")
    if route:
        return list(schedule(True))
    # The first block now starts on the other body, sign and control arm.
    def key(row):
        body, sign, program, repeat = row
        index = PROGRAMS.index(program)
        return -repeat, -body, -index if repeat else index, -sign
    return sorted(schedule(False), key=key)


def decision(packets, observed, signals, route):
    names = list(keys(route))
    require([p["cell_id"] for p in packets] == names and list(observed) == list(signals) == names,
            "Unexpected acquisition order")
    # The matched estimator keeps its original four cases and both references.
    lookup = {p["cell_id"]: p for p in packets}
    canonical = [lookup[label(*item)] for item in schedule(route)]
    return original_decision(canonical, observed, signals, route)


def verify_lead(data, refs):
    original, event = data["lead"], data["events"]
    campaign, source = data["evidence"], data["lead_component"]
    require(campaign["closed_comparisons"] == dict(neutral_return=refs["lead"], response_sequence=refs["events"])
            and campaign["previous_component"] == original["component"] == event["component"] == refs["lead_component"]
            and campaign["source_parent_commit"] == original["source_commit"] == event["source_commit"]
            and source["neutral_return"] == original["declaration"] == refs["lead_plan"]
            and source["return_design"] == original["design"] == refs["lead_design"]
            and event["source_result"] == refs["lead"] and event["independent_agreement"] is True
            and event["decision"]["frames"] == 34584 and original["neutral_lead"] is True
            and original["controller_sha256"] == IMAGE and original["seed"] == 1062259,
            "Missing scored predecessor")
    route, scored = original["route"], original["main"]
    confirm_pilot(route["decision"])
    require(scored["archive_relative_path"] == "sdk2-neutral-return-v3"
            and scored["prior"] == dict(source=route["archive_relative_path"],
                 owner_sha256=route["receipt"]["sha256"], verification=route["reader"]["archive_relative_path"],
                 verification_sha256=route["reader"]["receipt"]["sha256"])
            and scored["complete"] is scored["delivery_review"] is scored["success"] is True
            and scored["graded"] == 24 and scored["technical_invalid"] == scored["withheld"] == 0
            and scored["controls"] == 34560 and list(scored["outcomes"]) == [label(*v) for v in schedule(False)]
            and set(scored["outcomes"]) == set(keys(False)), "Unbound earlier ordering")
    old = scored["decision"]
    require(old["copies_agree"] is old["all_delivered"] is old["coverage"] is old["neutral_lead"] is True
            and old["assessment"]["counts"] == {"gain": 4} and len(old["resumption"]) == 8
            and all(v["positive_tail"] and v["tail_m"] > 0 for v in old["resumption"])
            and len(old["matched"]) == 8 and all(v["identified"] and v["assessment"]["verdict"] == "gain"
                                                   for v in old["matched"]), "Previous lead not established")


def keys(route=True):
    """The shared receipt verifier requests the pilot roster without arguments."""
    require(type(route) is bool, "Unrecognized neutral role")
    return {label(*v): CHECKS[HOST] for v in acquisition(route)}


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed neutral response")
    d = load(DESIGN)
    refs = d["predecessors"]
    data = {key:load(checked(ROOT, item)) for key,item in refs.items()}
    first, failed = data["first_comparison"], data["failed_neutral"]
    require(first["neutral_return"] == failed["declaration"] == refs["first_decl"]
            and first["return_design"] == failed["design"] == refs["first_design"]
            and failed["component"] == refs["first_comparison"] and failed["invalid"] is True
            and failed["source_commit"] == data["second_design"]["source_parent_commit"]
            and failed["technical"] == dict(invalid=6, ungraded=6, graded=0, withheld=24,
                                            commands=7200, states=7206, failed_partitions=4),
            "Lost first neutral attempt")
    prior, stopped = data["second_component"], data["failed_handoff"]
    require(prior["neutral_return"] == stopped["declaration"] == refs["second_decl"]
            and prior["return_design"] == stopped["design"] == refs["second_design"]
            and stopped["component"] == refs["second_component"] and stopped["source_commit"] == data["lead_design"]["source_parent_commit"]
            and stopped["previous_interruption"] == prior["closed_comparisons"]["neutral_interruption"] == refs["failed_neutral"]
            and stopped["verified_pilot"] is stopped["handoff_invalid"] is True
            and stopped["technical"] == dict(ungraded=6, graded=0, invalid=0, withheld=24,
                                              commands=7200, states=7206, failed_handoffs=1)
            and stopped["route"]["observed_cells"] == list(keys()) and stopped["route"]["success"] is True,
            "Lost pilot or interrupted handoff")
    confirm_pilot(stopped["route"]["decision"])
    historical = data["lead_design"]
    revised = {"schema_version", "source_parent_commit", "revised_sources", "predecessors",
               "order", "question", "why", "basis", "step", "next"}
    require(set(d) == set(historical) | {"replication"} and d["schema_version"] == "locolemotion_neutral_return_design_v4"
            and all(encode(d[k]) == encode(historical[k]) for k in set(historical)-revised)
            and all(refs[k] == v for k,v in historical["predecessors"].items()), "Changed neutral comparison")
    verify_lead(data, refs)
    proof = d["replication"]
    require(proof["bodies"] == [4, 2] and proof["signs"] == [1, 0] and proof["first_repetition"] == 1
            and proof["first_arms"] == list(reversed(PROGRAMS)) and proof["later_arms"] == list(PROGRAMS)
            and proof["earlier"] == data["lead_plan"]["id"], "Unexpected replication design")
    old, clock = data["observer"], data["clock"]
    previous.validate_plan(old)
    require(data["latest"]["closed_comparisons"]["pitch_duration"] == refs["duration"]
            and data["walking"]["closed_comparisons"] == dict(
                cycle_watch=refs["clock"], passive_interruption=refs["interruption"],
                passive_comparison=refs["passive"], warning_window=refs["window"],
                cue_footprint=refs["geometry"], cycle_transfer=refs["cross"])
            and data["walking"]["previous_component"] == refs["registration"]
            and clock["component"] == refs["registration"] and clock["declaration"] == refs["observer"]
            and data["registration"]["cycle_watch"] == refs["observer"], "Unbound comparison history")
    require(clock["alerts"]["silent"] == clock["alerts"]["usable"] == 8
            and not clock["main"]["success"] and len(clock["angle_vetoes"]) == 4
            and data["window"]["source_result"] == data["passive"]["source_result"] == refs["clock"]
            and data["cross"]["source_result"] == refs["clock"] and data["cross"]["independent_agreement"]
            and data["cross"]["decision"]["frames"] == 92160
            and data["geometry"]["source_result"] == refs["clock"]
            and data["geometry"]["window_result"] == refs["window"]
            and data["geometry"]["decision"]["frames"] == data["window"]["decision"]["frames"] == 23056
            and data["geometry"]["independent_agreement"] and data["window"]["independent_agreement"]
            and data["passive"]["prior_interruption"] == refs["interruption"]
            and data["interruption"]["invalid"] and data["passive"]["controls"] == 150
            and data["passive"]["earlier_result"] == refs["reach"]
            and data["passive"]["decision"]["same"] and data["window"]["decision"]["clocks"] == 8,
            "Wrong warning basis or lost veto")
    require(d["ledger_scope"] == old["ledger_scope"] and d["step"] == "refine"
            and d["arms"] == list(PROGRAMS) and (d["route_worlds"], d["main_worlds"]) == (6, 24)
            and d["route_controls"] + d["main_controls"] == 41760
            and all(encode(d[k]) == encode(old[k]) for k in set(INHERIT).intersection(d))
            and d["costs"]["validate_per_image"] == old["gate_only_controls"] == CHECKS,
            "Changed exposure or authority")
    current = {k:old[k] for k in INHERIT}
    current.update(d)
    current.update(id="sdk2-neutral-return-v4", route="sdk2-neutral-return-route-v4", gates=[list(g) for g in GATES],
                   independent_reader=READER.relative_to(ROOT).as_posix())
    current["test_images"] = dict(old["test_images"], observer=1, neutral=1, policy=d["image_roles"])
    current["reader_schedule"] = dict(old["reader_schedule"], question=d["question"])
    return current


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k: v for k, v in p.items() if k not in derived}) == encode(template()),
            "Unbound neutral plan")
    refs = p["predecessors"]
    checkpoint = load(checked(ROOT, refs["checkpoint"]))
    walking = load(checked(ROOT, refs["walking"]))
    old = load(checked(ROOT, refs["observer"]))
    required = {t["path"] for t in checkpoint["source_pins"] + walking["source_pins"] + list(refs.values())}
    # This declaration covered the exact Python set at comparison 60.
    require(sha(COMPONENT) == "5f3fe78d80cdd690f58cf9ad663fe74f78369983838e8dee3b246c74b9871a83", "Changed original neutral inventory")
    required.update(v["path"] for v in load(COMPONENT)["source_pins"]
                    if v["path"].startswith("sdk/discovery/") and v["path"].endswith(".py"))
    required.add(DESIGN.relative_to(ROOT).as_posix())
    hashes = {x["path"]: x["sha256"] for x in p["source_pins"]}
    require(len(hashes) == len(p["source_pins"]) and required == hashes.keys(), "Missing neutral source")
    changed = {x["path"] for x in checkpoint["source_pins"] if hashes[x["path"]] != x["sha256"]}
    require(changed == set(p["revised_sources"]), "Unreviewed source change")
    slot = load(checked(ROOT, refs["clock"]))["route"]
    folder = ARCHIVE.resolve(strict=True) / slot["archive_relative_path"]
    require(folder.resolve(strict=True) == folder and folder.parent == ARCHIVE.resolve(),
            "Changed historical owner")
    binding = load(checked(folder, slot["receipt"]))["bindings"]
    require(stock.sha_bindings(binding) == old["binding_digest"], "Changed previous runtime")
    for k in binding["source"]:
        binding["source"][k] = hashes[Path(k).as_posix()]
    for path, value in hashes.items():
        if path.startswith("sdk/discovery/") and path.endswith(".py"):
            binding["source"][str(Path(path))] = value
    require(stock.sha_bindings(binding) == p["binding_digest"], "Wrong neutral source or runtime binding")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(controller_image(plan))
    packets = build_packets(plan, rev, route, attempt, core)
    require([p["cell_id"] for p in packets] == [label(*item) for item in schedule(route)], "Changed packet input")
    lookup = {p["cell_id"]: p for p in packets}
    return [lookup[k] for k in keys(route)]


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


def confirm_pilot(result):
    roster = list(keys())
    require(len(roster) == 6 and result["route"] is True and result["all_delivered"] is True
            and result["observed_before_response"] is False and result["coverage"] is result["route_ready"] is True
            and result["all_switched"] is True and result["assessment"] is None and result["neutral_lead"] is None
            and result["controls"] == 7200 and result["worlds"] == 6
            and len(result["matched"]) == len(result["resumption"]) == 2, "Incomplete neutral pilot")
    for sign, (pair, motion) in enumerate(zip(result["matched"], result["resumption"], strict=True)):
        require(pair["cells"] == roster[sign::2] and pair["identified"] and pair["changed_slots"]
                and not pair["earlier_difference"] and pair["stride_delivered"]
                and pair["alerts"] == [None, pair["common"], pair["common"]] and 522 <= pair["common"] < 1104
                and motion["covered"] and motion["cell"] == pair["cells"][-1], "Unverified neutral interval")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    confirm_pilot(source["result"])
    return proof


def suite_library(name, module, active, plan):
    if (name, module) == REGISTRATION[:2]:
        require(sha(active) == IMAGE == plan["controller_sha256"], "Neutral controller mismatch")
        return active, IMAGE
    return previous.suite_library(name, module, active, plan)


def suite_images(folder, plan, tools):
    previous.suite_images(folder, plan, tools)
    name = REGISTRATION[0]
    launch = load(folder / (name + "-gate") / "leaf.json")
    images = [str(tools[k]) for k in ("baseline", "core", "feedback")]
    prior.check_suite_binding(plan, name, launch["command"], launch["env"], images, gates=GATES)
