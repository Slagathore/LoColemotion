"""Freeze and admit one paired Jolt response test on exposed signed starts."""

import sys
from pathlib import Path

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
from creature_jolt_lean import build_packets, schedule, label, PROJECTS
from creature_jolt_lean_score import decision
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
import creature_stride_transfer_contract as transfer
from creature_stride_transfer_contract import controller_image, IMAGE
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load

PLAN = D / "creature_jolt_lean_v3.json"
DESIGN = D / "creature_jolt_lean_design_v3.json"
COMPONENT = D / "creature_comparison_component_v98.json"
FIELD = "jolt_lean"
READER = D / "check_creature_jolt_lean.py"
ATTEMPT = "locolemotion_jolt_lean_attempt_v1"
DESIGN_SHA = "4d15e2343e0c32d024445391b0d1b3652ea05a070a871dae4f9e82dfbdac14e5"
EXTRA = ("stride-jolt-lean","test_creature_jolt_lean",75)
GATES = transfer.GATES + [EXTRA]
CHECKS = dict(zip(PROJECTS, (99,107), strict=True))


def keys(route=True):
    return {label(*v):CHECKS[v[0]] for v in schedule(route)}


def require_repeat(new, original, observation):
    # Freeze every experimental field, including unknown fields introduced later.
    # A repeat gets new provenance, owners and wording, never a different motion.
    metadata = {"id", "route", "date", "source_parent_commit", "predecessors", "archive_sha256",
                "revised_sources", "step", "question", "why", "rationale", "timing", "limits",
                "validation", "confirmation"}
    stable = lambda plan: {k:v for k,v in plan.items() if k not in metadata}
    require((original["id"],original["route"])==("sdk2-jolt-lean-v2","sdk2-jolt-lean-route-v2")
            and (new["id"],new["route"])==("sdk2-jolt-lean-v3","sdk2-jolt-lean-route-v3")
            and new["source_parent_commit"]!=original["source_parent_commit"]
            and new["step"]=="refine" and encode(stable(new))==encode(stable(original)),
            "Changed motion or reused the earlier Jolt study")
    require(observation["accounting_agreement"] is True
            and observation["confirmed_gain"] is False
            and observation["pilot"]["archive_relative_path"]==original["route"]
            and observation["main"]["archive_relative_path"]==original["id"]
            and observation["pilot"]["complete"] is True and observation["main"]["complete"] is True
            and observation["review"]["assessments"]["plant"]["lead"] is True,
            "Missing original Jolt lead")


def template():
    require(sha(DESIGN)==DESIGN_SHA, "Changed projected tilt comparison")
    d = load(DESIGN)
    refs = d["predecessors"]
    history = {k:load(checked(ROOT,f)) for k,f in refs.items()}
    require_repeat(d, history["lead_design"], history["lead_result"])
    require(history["lead_result"]["design"] == refs["lead_design"]
            and history["lead_result"]["declaration"] == refs["lead_plan"], "Crossed prior Jolt study")
    base = history["source_protocol"]
    transfer.validate_plan(base)
    require(history["transfer"]["protocol"]==refs["source_protocol"]
            and history["transfer"]["accounting_agreement"] is True
            and history["angles"]["summary"]["agreement"] is True
            and "jolt-action" in history["actions"]["studies"]
            and history["warning"]["independent_agreement"] is True
            and history["checkpoint"]["source_pins"]
            and history["earlier_result"]["declaration"] == refs["earlier_plan"]
            and history["earlier_result"]["accounting_agreement"] is True
            and history["projection"]["observations"]["independent_agreement"] is True
            and history["projection"]["observations"]["decision"]["selected"] == "project",
            "Unconfirmed predecessors")
    require(d["schema_version"]=="locolemotion_jolt_lean_design_v1"
            and (d["id"],d["route"])==("sdk2-jolt-lean-v3","sdk2-jolt-lean-route-v3")
            and d["hosts"]==list(PROJECTS) and d["measured_hosts"]==[PROJECTS[1]]
            and d["programs"]==["r7","v187"] and d["changes"]==["keep","plant","brace"]
            and (d["route_steps"],d["steps"],d["route_controls"],d["main_controls"])==(300,1440,7200,138240)
            and (d["route_worlds"],d["main_worlds"])==(24,96)
            and d["gate_only_controls"]==CHECKS and d["reader_schedule"]["width"]==4
            and d["reader_schedule"]["limit_s"]==5400 and d["reader_schedule"]["route_limit_s"]==900 and d["reader_schedule"]["reference"]==base["reader_schedule"]["reference"]
            and d["test_images"]["sweep"]==base["test_images"]["sweep"]
            and d["test_images"]["discovery"]==9 and len(GATES)==56
            and sum(t[-1] for t in GATES)==1014
            and not any(d[k] for k in ("physical_acceptance_authority","model_trained","automatic_adoption",
                "release_authority","training_data_authority","challenge_execution_authority","qualification_authority",
                "equivalence_authority","world_build_count","solver_steps")), "Crossed Jolt schedule")
    inherited = {k:base[k] for k in (
        "seed starts condition pilot_bodies bodies frequency eligibility signed_transfer "
        "opening opening_result opening_schedules exit_sequence discovery_image build_receipt build_plan build_source "
        "build_tree controller_sha256 godot_version instrumented_version executables runtime reply_policy witness_policy experiment godot_dependencies").split()}
    require(not set(d).intersection(inherited), "Changed signed preparation")
    return dict(d, **inherited, gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix())


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound continuation")
    refs = p["predecessors"]
    prev = load(checked(ROOT, refs["checkpoint"]))
    names = {r["path"] for r in prev["source_pins"] + list(refs.values())}
    names.update(t.relative_to(ROOT).as_posix() for t in D.glob("*.py"))
    names.add(DESIGN.relative_to(ROOT).as_posix())
    hashes = {item["path"]:item["sha256"] for item in p["source_pins"]}
    require(len(hashes) == len(p["source_pins"]) and names == hashes.keys(), "Incomplete early Jolt files")
    changed = {v["path"] for v in prev["source_pins"] if hashes[v["path"]] != v["sha256"]}
    require(sorted(changed) == p["revised_sources"], "Unregistered early Jolt change")
    base = load(checked(ROOT, refs["source_protocol"]))
    archive = ARCHIVE.resolve(strict=True)
    prior = load(checked(ROOT, refs["transfer"]))
    require([j["owner"] for j in prior["jobs"]]==[base["route"],base["id"]], "Unrecognized original panel")
    for job in prior["jobs"]:
        path = archive / job["owner"]
        require(path.resolve(strict=True)==path and path.parent==archive, "Crossed previous owner")
        receipt = load(checked(path,job["receipt"]))
        binding = receipt["bindings"]
        require(receipt["ok"] and receipt["source_runtime_unchanged"] and receipt["source_commit"]==prior["source_commit"]
                and stock.sha_bindings(binding)==base["binding_digest"], "Unverified previous runtime")
    for key in binding["source"]:
        binding["source"][key] = hashes[Path(key).as_posix()]
    for t in D.glob("*.py"):
        rel = t.relative_to(ROOT)
        binding["source"][str(rel)] = hashes[rel.as_posix()]
    require(stock.sha_bindings(binding) == p["binding_digest"], "Early Jolt runtime changed")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(controller_image(plan))
    live = build_packets(plan, rev, route, attempt, core)
    require([p["cell_id"] for p in live] == list(keys(route)), "Changed early Jolt acquisition")
    return live


def matches_gate(record):
    roster = keys(record["route"])
    require(record["schema_version"] == ATTEMPT
            and record["runtime_probes"] == {"identity-godot_jolt":expected_id(False),
                                             "identity-godot_jolt_metered":expected_id(True)}
            and record["safety_controls"] == {k:n for k,_,n in GATES}
            and record["adapter_controls"] == roster and record["zero_world_gate_passed"] is True
            and set(record["packets"]) == set(roster) == set(record["dispositions"])
            and all(type(q) is str and len(q)==64 and set(q) <= set("0123456789abcdef")
                    for q in record["packets"].values())
            and not record["physical_started"] and not record["started_cells"] and not record["observations"],
            "Incomplete early Jolt checks")


def confirm_pilot(result):
    roster = list(keys())
    require(len(roster)==24 and result["route"] is True and result["all_delivered"] is True
            and result["observed_before_response"] is False and result["route_ready"] is True
            and result["all_switched"] is True and result["assessment"] is None
            and result["controls"]==7200 and result["worlds"]==24
            and len(result["comparisons"])==16 and len(result["between_builds"])==12, "Incomplete Jolt pilot")
    require([p["response"] for p in result["comparisons"]]==[k for k in roster if not k.endswith("_keep")],
            "Unmatched response panel")
    for pair in result["comparisons"]:
        name = pair["response"]
        require(pair["control"]==name.rsplit("_",1)[0]+"_keep" and not pair["earlier"]
                and pair["affected"] is ("_2_1_7_0_" in name), "Crossed Jolt histories")
        if pair["affected"]:
            require(pair["identified"] is True and pair["windows"]["route"]["early_tilt_repeated"] is True
                    and pair["joints"] and 184<=pair["cue"]==pair["response_cue"]==pair["numerical"]<300,
                    "Unmeasured Jolt response")
            if name.endswith("_brace"):
                extra = pair["knee"]
                require(extra["separated"] is True and extra["joints"]
                        and set(extra["joints"]) <= {1,3,5,7}
                        and pair["cue"] <= extra["tick"] < min(300,pair["cue"]+48),
                        "Unmeasured knee response")
        else:
            require(pair["protected"] is True and pair["cue"] is pair["response_cue"] is pair["numerical"] is None,
                    "Changed guard during pilot")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    confirm_pilot(source["result"])
    return proof


def suite_images(folder, plan, tools):
    transfer.suite_images(folder, plan, tools, gates=GATES)
