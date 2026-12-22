"""Frozen development carryover using original live replies on each receiving host."""
import json
from pathlib import Path
import sys

from creature_archive_location import archive_location
from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_jolt_effort as instrument
from creature_jolt_effort import host, identify, monitor, expected_id
from creature_signed_agreement import ALL
from creature_signed_inputs import build_packets, roster, identity
from creature_signed_audit import archive_tables, audit_projection
from creature_signed_comparison import decision as decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_signed_feedback_v2.json"
DESIGN = D / "creature_signed_feedback_design_v2.json"
COMPONENT = D / "creature_comparison_component_v23.json"
FIELD = "signed_feedback"
READER = D / "check_creature_signed_feedback.py"
ATTEMPT = "locolemotion_signed_feedback_attempt_v2"
DESIGN_SHA = "6dacf52fcb89ceb34b02e2755642271e5482a47106a761453e6fde8e01b497e6"
SCRIPTS = ("sdk/discovery/creature_signed_feedback.gd", "sdk/discovery/creature_signed_effort.gd")
CHECKS = dict(mujoco=46, rapier_parry=65, godot_jolt=85, godot_jolt_metered=93)
GATES = instrument.GATES + [
    ("warp-containment", "test_contact_sequence_containment_v2", 1),
    ("creature-native", "test_creature_native", 22),
    ("creature-readback", "test_creature_readback", 12),
    ("comparison", "test_creature_comparison", 11),
    ("gait-action", "test_creature_gait_action", 11),
    ("gait-map", "test_creature_gait_map", 14),
    ("gait-coverage", "test_creature_gait_schedule", 12),
    ("gait-transfer", "test_creature_gait_transfer", 18),
    ("gait-pairing", "test_creature_gait_pairing", 14),
    ("support-feedback", "test_creature_support_feedback", 27),
    ("preventive-stroke", "test_creature_stroke_action", 20),
    ("support-sweep", "test_creature_support_sweep", 20),
    ("support-rank", "test_creature_support_rank", 16),
    ("creature-capture", "test_creature_capture", 10),
    ("creature-trajectory", "test_creature_trajectory_search", 6),
    ("opening-amplitude", "test_creature_opening_amplitude", 35),
    ("amplitude-repeat", "test_creature_amplitude_repeat", 45),
    ("signed-agreement", "test_creature_signed_agreement", 19),
    ("signed-inputs", "test_creature_signed_inputs", 25),
    ("signed-shutdown", "test_creature_signed_shutdown", 12),
]


def runtime(packet, tools):
    return ((tools["recovery_console"], SCRIPTS[1]) if host(packet) == ALL[-1]
            else (tools["Godot_v4.7-stable_win64_console.exe"], SCRIPTS[0]))


def keys(route=True):
    p = load(PLAN)
    cells = roster(load(checked(ROOT, p["opening"])), p["survivors"], route)
    return {identity(h,k):CHECKS[h] for h in ALL for k in cells}


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Signed comparison design drift")
    design = load(DESIGN)
    failed = load(checked(ROOT, design["prior_failure"]))
    replay = load(checked(ROOT, design["exit_sequence"]))
    old, exit_log = failed["summary"], replay["summary"]
    require(failed["source_commit"] == replay["source_commit"] == design["source_parent_commit"]
            and old["status"] == "invalid" and not old["accepted_as_comparison"]
            and old["started"] == 61 and old["main_withheld"] == 128 and old["invalid"] == 1
            and old["archive_relative_path"] == "sdk2-signed-feedback-route-v1"
            and exit_log["agreement"] and exit_log["result"]["priority"] == "shutdown"
            and exit_log["result"]["failed"] == old["invalid_cell"]
            and not exit_log["result"]["overruled"], "Earlier refusal or independent review changed")
    repeat = load(checked(ROOT, design["prior_repeat"]))
    measured = repeat["comparison"]
    require(repeat["schema_version"] == "locolemotion_creature_amplitude_repeat_result_v2"
            and repeat["independent_agreement"] and repeat["full_capture"]
            and repeat["accepted_worlds"] == repeat["planned_worlds"] == 304
            and repeat["invalid_worlds"] == repeat["withheld_worlds"] == 0
            and repeat["source_commit"] == design["repeat_source"]
            and measured["compared_worlds"] == 288 and measured["survivors"]
            and design["survivors"] == measured["survivors"]
            == [x["index"] for x in measured["arms"] if x["sustained"] and all(x["met_rule"])]
            and design["arms"] == [0,1,2,3]+measured["survivors"], "Every sustained arm is required")
    for k in ("budgets","inward","mapper","opening_result","opening","timing_source"):
        checked(ROOT, design[k])
    delivery = load(checked(ROOT,design["mapper"]))
    proof = delivery["summary"]
    require(delivery["source_commit"] == repeat["source_commit"] and proof["agreement"]
            and proof["result"]["priority"] == ["screen","signed"]
            and all(x[h] == dict(rows=2304, exact_rows=2304, refused=0, different=0)
                    for x in proof["result"]["counts"].values() for h in ALL[:3]), "Unverified delivery projections")
    previous = load(checked(ROOT, design["effort"]))
    require(previous["schema_version"] == "locolemotion_jolt_effort_v1"
            and all(design[k] == previous[k] for k in ("hosts","frequency","steps","eligibility","worker_limit_s"))
            and design["seed"] == 1062259 and design["bodies"] == [2,4] and design["starts"] == [-.0045,.0045]
            and design["condition"] == 1 and design["route_steps"] == 145 and design["reconstruction_limit_s"] == 14400
            and design["source_parent_commit"] != design["repeat_source"]
            and design["route_worlds"] == 8*len(design["arms"]) and design["main_worlds"] == 2*design["route_worlds"]
            and design["ledger_scope"]["question_class"] == "finite decision"
            and all(design[k] is False for k in ("training_data_authority","automatic_adoption",
                "equivalence_authority","release_authority","model_trained","challenge_execution_authority",
                "physical_acceptance_authority")), "Transfer scope drift")
    inherited = {k:previous[k] for k in ("provider","controller_sha256","godot_version","instrumented_version",
                 "executables","runtime","reply_policy","witness_policy")}
    return dict(design, **inherited, id="sdk2-signed-feedback-v2", route="sdk2-signed-feedback-route-v2",
        gate_only_controls=CHECKS, gates=[list(g) for g in GATES],
        experiment=dict(binaries=previous["experiment"]["binaries"]),
        independent_reader=READER.relative_to(ROOT).as_posix(),
        godot_dependencies=previous["godot_dependencies"] + list(SCRIPTS),
        route_controls=design["route_worlds"]*145, main_controls=design["main_worlds"]*1440)


def validate_plan(p):
    variable = {"binding_digest","source_pins"}
    require(variable <= p.keys() and encode({k:v for k,v in p.items() if k not in variable}) == encode(template()),
            "Unexpected transfer declaration")
    names = {x["path"] for x in p["source_pins"]}
    older = load(checked(ROOT,p["effort"]))
    inherited = {x["path"] for x in older["source_pins"]}
    required = {p["independent_reader"], *p["godot_dependencies"], stock.PROBE,
                DESIGN.relative_to(ROOT).as_posix(), "sdk/adapters/rapier/src/development/creature_signed_feedback.rs"}
    required.update(q.relative_to(ROOT).as_posix() for q in D.glob("*creature_signed*.py"))
    require(len(names) == len(p["source_pins"]) and required | inherited <= names,
            "Incomplete or duplicated signed input surface")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(stock.controller_image(plan))
    packets = build_packets(plan, rev, route, attempt, core)
    tables = archive_tables(plan)
    require([p["cell_id"] for p in packets] == list(keys(route)), "Transfer order")
    for p in packets:
        audit_projection(tables, p)
    return packets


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
            "Incomplete transfer gate")


def linked_route(plan, rev, review):
    return stock.linked_route(plan, rev, review, sys.modules[__name__])


def rapier_image(folder, tools, record, run):
    root = archive_location(ARCHIVE)
    scratch = root.parent / "test-scratch"
    require(root == folder.parent and root.drive != ROOT.drive and scratch.is_dir()
            and scratch.resolve(strict=True) == scratch, "Build must use the evidence volume")
    target = scratch / ("signed-" + folder.name)
    require(target.resolve().parent == scratch, "Unexpected Rapier target")
    require(not target.exists(), "Build identity consumed")
    where = run("build",[tools["cargo.exe"],"test","--lib","--offline","--locked","--no-run",
                "--jobs","2","-p","sporespore-rapier-adapter","--manifest-path","sdk/Cargo.toml",
                "--message-format=json","--target-dir",target],1800)
    products = [json.loads(s) for s in (where/"stdout.log").read_bytes().splitlines() if s.strip()]
    exes = [Path(q["executable"]) for q in products if q.get("executable") and
            q["target"]["name"] == "sporespore_rapier_adapter" and q["profile"]["test"]]
    require(len(exes) == 1 and exes[0].resolve().is_relative_to(target.resolve()),
            "Missing or crossed Rust test binary")
    image = folder/"rapier-cap-check.exe"
    with image.open("xb") as out:
        out.write(exes[0].read_bytes())
    record["image_sha256"] = sha(image)
    require(sha(exes[0]) == record["image_sha256"], "Rust image copy")

    return image
