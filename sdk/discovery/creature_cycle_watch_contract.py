"""Fresh Rapier warning observations with the exact earlier four motor programs."""

from pathlib import Path
import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
from creature_cycle_watch import paired
import creature_feedback_contract as stock
import creature_reach_return_contract as previous
from creature_reach_return_contract import CHECKS, controller_image, keys
from creature_reach_return_inputs import IMAGE, build_packets
from creature_signed_contract import host, runtime, rapier_image, identify, expected_id
import creature_stride_transfer_contract as prior
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_cycle_watch_v2.json"
DESIGN = D / "creature_cycle_watch_design_v2.json"
COMPONENT = D / "creature_comparison_component_v48.json"
FIELD = "cycle_watch"
READER = D / "check_creature_cycle_watch.py"
ATTEMPT = "locolemotion_cycle_watch_attempt_v2"
DESIGN_SHA = "95ea8615b3d3f0713ba978a762962a5bf7c96fd2232c2a7bc31c1e3035c56eef"
REGISTRATION = ("stride-cycle-watch", "test_creature_cycle_watch", 83)
GATES = previous.GATES + [REGISTRATION]


def decision(packets, observed, signals, route):
    motion = previous.decision(packets, observed, signals, route)
    root = ARCHIVE.resolve(strict=True) / packets[0]["attempt_id"]
    require(root.parent == ARCHIVE.resolve(strict=True) and root.resolve(strict=True) == root,
            "Missing live observer owner")
    return dict(motion, cycle=paired(root, packets, motion, route))


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed cycle observation")
    d = load(DESIGN)
    parent, research, period, fixed, result, earlier, launch, baseline, setup = d["antecedents"]
    checkpoint, record, selected, rejected, closed, observations, component, old, proposal = [
        load(checked(ROOT, row)) for row in d["antecedents"]]
    stopped = load(checked(ROOT, d["interruption"]))
    prior = load(checked(ROOT, checkpoint["cycle_watch"]))
    source = load(checked(ROOT, checkpoint["watch_design"]))
    preserved = source.keys() - {"schema_version", "source_parent_commit", "antecedents"}
    require(stopped["status"] == "invalid_after_first_native_trace" and not stopped["pilot"]["success"]
            and stopped["declaration"] == checkpoint["cycle_watch"] and stopped["component"] == parent
            and stopped["source_commit"] == d["source_parent_commit"]
            and stopped["diagnosis"]["error"] == "ValueError: Crossed reach plan"
            and (stopped["technical"]["graded"], stopped["technical"]["main_withheld"]) == (0, 32)
            and source["antecedents"][1:] == d["antecedents"][1:]
            and all(encode(d[k]) == encode(source[k]) == encode(prior[k]) for k in preserved)
            and prior["id"] == "sdk2-cycle-watch-v1" and prior["route"] == "sdk2-cycle-watch-route-v1",
            "Missing observer interruption or changed decision")
    previous.validate_plan(old)
    require(checkpoint["schema_version"] == "locolemotion_creature_comparison_component_v47"
            and record["closed_comparisons"]["own_period"] == period
            and record["closed_comparisons"]["cycle_loss"] == fixed
            and selected["independent_agreement"] and rejected["independent_agreement"]
            and selected["decision"]["prior_decision"] == rejected["decision"]
            and selected["decision"]["primary"] and not rejected["decision"]["primary"]
            and selected["decision"]["scores"]["speed"] == dict(primary={"usable": 8}, control={"silent": 8}, lead=True),
            "Unbound warning basis")
    require(earlier in closed["closed_comparisons"].values() and observations["declaration"] == baseline
            and observations["design"] == setup and observations["world_build_count"] == 40
            and component["reach_return"] == baseline and component["return_design"] == setup
            and encode(proposal) == encode({k: old[k] for k in proposal}), "Unbound reference panel")
    require(d["watch"] == dict(start=520, opening_period=360, stride_period=260, consecutive=3,
                               speed_loss_m_s=.2, nose_rise_rad=.1, minimum_lead=24, maximum_lead=260,
                               first_possible=522) and d["ledger_scope"] == old["ledger_scope"]
            and all(d[k] == old[k] for k in ("world_build_count", "solver_steps", "automatic_adoption",
                "training_data_authority", "model_trained", "physical_acceptance_authority", "release_authority",
                "challenge_execution_authority", "equivalence_authority", "qualification_authority")),
            "Changed cycle observation")
    # Preserve the measured motion contract. The observer has its own role, checks and decision.
    current = {k: v for k, v in old.items() if k not in ("source_pins", "binding_digest")}
    current.update(d)
    current.update(id="sdk2-cycle-watch-v2", route="sdk2-cycle-watch-route-v2", gates=[list(g) for g in GATES],
                   independent_reader=READER.relative_to(ROOT).as_posix())
    return current


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k: v for k, v in p.items() if k not in derived}) == encode(template()),
            "Unbound cycle plan")
    checkpoint = load(checked(ROOT, p["antecedents"][0]))
    parents = load(checked(ROOT, p["antecedents"][-2]))
    required = {t["path"] for t in checkpoint["source_pins"] + parents["source_pins"] + p["antecedents"]}
    required.update(t.relative_to(ROOT).as_posix() for t in D.glob("*creature_cycle_watch*.py"))
    required.update([DESIGN.relative_to(ROOT).as_posix(), p["interruption"]["path"]])
    paths = {x["path"] for x in p["source_pins"]}
    require(len(paths) == len(p["source_pins"]) and required <= paths, "Missing cycle source")
    # Carry over the exact old host and images. Only the recorded source set changes.
    slot = load(checked(ROOT, p["antecedents"][5]))["route"]
    folder = ARCHIVE.resolve(strict=True) / slot["archive_relative_path"]
    require(folder.resolve(strict=True) == folder and folder.parent == ARCHIVE.resolve(strict=True),
            "Changed historical owner")
    binding = load(checked(folder, slot["receipt"]))["bindings"]
    require(stock.sha_bindings(binding) == parents["binding_digest"], "Changed previous runtime")
    hashes = {e["path"]: e["sha256"] for e in p["source_pins"]}
    changed = {e["path"] for e in checkpoint["source_pins"] if hashes[e["path"]] != e["sha256"]}
    require(changed == {"sdk/discovery/"+x+".py" for x in
                        ("check_creature_feedback", "creature_feedback_contract",
                         "creature_stride_transfer_jobs", "run_creature_feedback",
                         "creature_feedback_observation", "creature_cycle_watch_contract",
                         "check_creature_cycle_watch_inputs", "test_creature_cycle_watch")},
            "Unreviewed change to earlier sources")
    for k in binding["source"]:
        binding["source"][k] = hashes[Path(k).as_posix()]
    for path, value in hashes.items():
        if path.startswith("sdk/discovery/") and path.endswith(".py"):
            binding["source"][str(Path(path))] = value
    require(stock.sha_bindings(binding) == p["binding_digest"], "Wrong observer source or runtime binding")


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
    require(result["cycle"]["coverage"] and result["cycle"]["speed_lead"] is None
            and result["cycle"]["rows"] == 9608 and result["all_switched"] and result["route_ready"] and result["assessment"] is None
            and result["controls"] == 9600 and result["worlds"] == 8 and len(result["matched"]) == 2
            and result["warning"]["route_ready"] and result["warning"]["worlds"] == 6
            and all(q["identified"] and {6, 7} <= set(q["changed_slots"]) and q["common"] < q["acquired"]
                    and q["acquisitions"] == [q["acquired"]]*2 and q["acquired"] + 12 < 1200
                    and len(q["support"]) == 2 and all(r["observed_after"] == 1200-q["acquired"] for r in q["support"])
                    for q in result["matched"]), "Missing contact response in pilot")
    return proof


def suite_library(name, module, active, plan):
    if (name, module) == REGISTRATION[:2]:
        require(sha(active) == IMAGE == plan["controller_sha256"], "Observer controller mismatch")
        return active, IMAGE
    return previous.suite_library(name, module, active, plan)


def suite_images(folder, plan, tools):
    previous.suite_images(folder, plan, tools)
    name = REGISTRATION[0]
    launch = load(folder / (name + "-gate") / "leaf.json")
    images = [str(tools[k]) for k in ("baseline", "core", "feedback")]
    prior.check_suite_binding(plan, name, launch["command"], launch["env"], images, gates=GATES)
