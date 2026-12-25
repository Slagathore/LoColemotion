"""Bounded Rapier test of one neutral interval and controlled return to the wave."""

from pathlib import Path
import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_cycle_watch_contract as previous
import creature_feedback_contract as stock
from creature_neutral_return import IMAGE, HOST, PROGRAMS, decision, label, packets as build_packets, schedule
from creature_reach_return_contract import CHECKS, controller_image
from creature_signed_contract import host, runtime, rapier_image, identify, expected_id
import creature_stride_transfer_contract as prior
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_neutral_return_v1.json"
DESIGN = D / "creature_neutral_return_design_v1.json"
COMPONENT = D / "creature_comparison_component_v52.json"
FIELD = "neutral_return"
READER = D / "check_creature_neutral_return.py"
ATTEMPT = "locolemotion_neutral_return_attempt_v1"
DESIGN_SHA = "e4112f63d94dba175c70ac0c8588e7a1578d85586bc7f5135f33f9836abc0f80"
REGISTRATION = ("stride-neutral-return", "test_creature_neutral_return", 80)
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


def keys(route):
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed neutral response")
    d = load(DESIGN)
    refs = d["predecessors"]
    data = {key:load(checked(ROOT, item)) for key,item in refs.items()}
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
    require(d["ledger_scope"] == old["ledger_scope"] and d["step"] == "swing"
            and d["arms"] == list(PROGRAMS) and (d["route_worlds"], d["main_worlds"]) == (6, 24)
            and d["route_controls"] + d["main_controls"] == 41760
            and all(encode(d[k]) == encode(old[k]) for k in set(INHERIT).intersection(d))
            and d["costs"]["validate_per_image"] == old["gate_only_controls"] == CHECKS,
            "Changed exposure or authority")
    current = {k:old[k] for k in INHERIT}
    current.update(d)
    current.update(id="sdk2-neutral-return-v1", route="sdk2-neutral-return-route-v1", gates=[list(g) for g in GATES],
                   independent_reader=READER.relative_to(ROOT).as_posix())
    current["test_images"] = dict(old["test_images"], observer=1, neutral=1, policy=d["image_roles"])
    current["reader_schedule"] = dict(old["reader_schedule"], question=d["question"])
    return current


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k: v for k, v in p.items() if k not in derived}) == encode(template()),
            "Unbound neutral plan")
    refs = p["predecessors"]
    checkpoint = load(checked(ROOT, refs["latest"]))
    walking = load(checked(ROOT, refs["walking"]))
    old = load(checked(ROOT, refs["observer"]))
    required = {t["path"] for t in checkpoint["source_pins"] + walking["source_pins"] + list(refs.values())}
    required.update(t.relative_to(ROOT).as_posix() for t in D.glob("*.py"))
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
    require(result["coverage"] and result["route_ready"] and result["all_switched"]
            and result["neutral_lead"] is None and result["assessment"] is None
            and result["controls"] == 7200 and result["worlds"] == 6 and len(result["matched"]) == 2
            and len(result["resumption"]) == 2 and all(t["covered"] for t in result["resumption"])
            and all(t["identified"] and t["changed_slots"] and t["alerts"] == [None,t["common"],t["common"]]
                    and 522 <= t["common"] < 1104 for t in result["matched"]), "Unverified neutral interval")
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
