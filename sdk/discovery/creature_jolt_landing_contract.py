"""Bind the prepared Jolt transfer to its CPU roster and the metered velocity host."""

import sys
from pathlib import Path

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
from creature_cpu_landing import declare, order, SEED, ARMS
from creature_jolt_landing import HOST, IMAGE, name, packets
from creature_jolt_landing_grade import decision as decision
from creature_signed_contract import host, identify, expected_id, rapier_image
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D/"creature_jolt_landing_v3.json"
DESIGN = D/"creature_jolt_landing_design_v3.json"
COMPONENT = D/"creature_comparison_component_v74.json"
READER = D/"check_creature_jolt_landing.py"
ADAPTER = "sdk/discovery/creature_jolt_landing.gd"
FIELD = "jolt_landing"
ATTEMPT = "locolemotion_jolt_landing_attempt_v3"
DESIGN_SHA = "617942f51991d7e8d5f13968a7e910670bc3bae133d69f4f013458644958c394"
PARENT = D/"creature_rapier_landing_v2.json"
TEST = ("jolt-landing", "test_creature_jolt_landing", 158)
CHECKS = {HOST: 90}
PROJECT_SHA = "cfe082fa9c2c1062219a0074c0fa3708e83e8de216caa5fb869c4b16e887d2f0"
INHERITED = ("executables", "runtime", "experiment", "worker_limit_s", "reply_policy",
             "godot_version", "instrumented_version", "godot_dependencies", "reconstruction_limit_s")


def gates(parent):
    source = parent["gates"]
    require(len(source) == len({v[0] for v in source}) == len({v[1] for v in source}) == 99
            and sum(v[2] for v in source) == 2579 and source[-1] == ["rapier-landing","test_creature_rapier_landing",80],
            "Incomplete inherited schedule")
    return [tuple(test) for test in source] + [TEST]


GATES = gates(load(PARENT))


def keys(route=True):
    return {name(declare(route, *k)): CHECKS[HOST] for k in order(route)}


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Changed prepared comparison")
    design = load(DESIGN)
    earlier = {k:load(checked(ROOT, v)) for k, v in design["predecessors"].items()}
    fixed = design["predecessors"]
    halted, stop = earlier["checkpoint"], earlier["interruption"]
    require(halted["closed_comparisons"] == {"jolt_floor_stop": fixed["interruption"]}
            and halted["previous_component"] == stop["component"] == fixed["plane"]
            and earlier["plane"]["previous_component"] == fixed["box_stop"]
            and earlier["plane"]["jolt_landing"] == stop["plan"] == fixed["old_plan"]
            and earlier["box_stop"]["closed_comparisons"] == {"jolt_floor_stop":fixed["box_result"]}
            and stop["earlier_stop"] == fixed["box_result"]
            and earlier["box_stop"]["previous_component"] == earlier["box_result"]["component"] == fixed["first_jolt"]
            and earlier["first_jolt"]["previous_component"] == fixed["prior_comparison"]
            and earlier["first_jolt"]["jolt_landing"] == earlier["box_result"]["plan"] == fixed["box_plan"]
            and stop["status"] == "invalid_prepared_jolt_plane_pilot"
            and earlier["box_result"]["status"] == "invalid_prepared_jolt_pilot"
            and (halted["previous_graded"], halted["previous_invalid"], halted["previous_main_withheld"]) == (0,1,56)
            and all(prior["attempt"]["invalid"] == 1 and prior["attempt"]["grade"] is None
                    and prior["withheld"]["authorization"] is False and prior["withheld"]["started"] == 0
                    for prior in (stop,earlier["box_result"])), "Unbound contact history")
    require(earlier["old_plan"]["contact_rule"] == design["contact_rule"]
            and earlier["old_plan"]["floor"] == design["floor"]
            and encode(design["contact_cache"]) == encode(dict(key="physics/jolt_physics_3d/simulation/body_pair_contact_cache_enabled",
                                                               enabled=False, project_sha256=PROJECT_SHA)),
            "Changed prepared floor or cache")
    source, selected, parent = earlier["prior_comparison"], earlier["selected"], earlier["protocol"]
    base = earlier["base"]
    require(source["closed_comparisons"] == dict(rapier_landing=fixed["rapier"], rapier_comparison=fixed["history"])
            and source["previous_component"] == fixed["contracts"] and source["previous_graded"] == 56
            and source["previous_main_withheld"] == source["previous_invalid"] == 0
            and earlier["rapier"]["declaration"] == fixed["protocol"]
            and earlier["cpu"]["declaration"] == fixed["cpu_protocol"] and parent == load(PARENT)
            and parent["controller_sha256"] == base["runtime"]["core"] == IMAGE
            and selected["confirmed"] == design["selected"] == list(ARMS[4:])
            and selected["control_codes"]+selected["confirmed"] == design["arms"] == list(ARMS)
            and gates(parent) == GATES and parent["seed"] == SEED == design["seed"]
            and design["ledger_scope"] == dict(base["ledger_scope"], engine_scope="godot_jolt") and design["step"] == "refine"
            and (design["route_worlds"], design["main_worlds"], design["steps"], design["route_steps"],
                 design["frequency"], design["solver_hz"], design["route_controls"],
                 design["main_controls"]) == (16, 56, 264, 264, 120, 600, 4224, 14784)
            and design["gate_only_controls"] == CHECKS and design["hosts"] == [HOST], "Unbound drop roster")
    plan = {field:base[field] for field in INHERITED}
    require(not set(plan).intersection(design), "Crossed host dependency")
    plan.update(design)
    plan["godot_dependencies"] = [*plan["godot_dependencies"], ADAPTER]
    plan.update(id="sdk2-jolt-landing-v3", route="sdk2-jolt-landing-route-v3",
                gates=list(map(list, GATES)), independent_reader=READER.relative_to(ROOT).as_posix(),
                controller_sha256=IMAGE, reader_schedule=dict(base["reader_schedule"], question=design["question"]))
    return plan


def validate_plan(plan):
    require(encode({k:v for k,v in plan.items() if k not in ("source_pins","binding_digest")}) == encode(template()),
            "Changed prepared declaration")
    previous = load(checked(ROOT, plan["predecessors"]["checkpoint"]))
    old = {v["path"]:v["sha256"] for v in previous["source_pins"]}
    post = {v["path"]:v["sha256"] for v in plan["source_pins"]}
    names = set(old) | {v["path"] for v in plan["predecessors"].values()}
    names.update(p.relative_to(ROOT).as_posix() for p in D.glob("*.py"))
    names.update((ADAPTER, DESIGN.relative_to(ROOT).as_posix()))
    require(len(post) == len(plan["source_pins"]) and set(post) == names
            and sorted(k for k in old if old[k] != post[k]) == plan["revised_sources"]
            and type(plan["binding_digest"]) is str and len(plan["binding_digest"]) == 64, "Incomplete files")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for item in plan["experiment"]["binaries"]:
        tools[item["role"]] = checked(ARCHIVE, item)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    import os
    validate_plan(plan)
    library = Path(os.environ["QUADRUPED_TEST_CORE"])
    require(sha(library) == IMAGE, "Wrong prepared compiler")
    rows = packets(plan, rev, route, attempt, bridge.LocomotionCore(library))
    require([r["cell_id"] for r in rows] == list(keys(route)), "Unordered prepared starts")
    return rows


def monitor(packet):
    from creature_jolt_landing_monitor import Monitor
    require(host(packet) == HOST and packet["jolt_contacts"] == "contact_frames_v7", "Unmeasured landing")
    return Monitor(packet)


def runtime(packet, tools):
    require(host(packet) == HOST and sha(tools["recovery_console"]) ==
            next(t["sha256"] for t in load(PLAN)["experiment"]["binaries"] if t["role"] == "recovery_console"),
            "Wrong Jolt launcher")
    return tools["recovery_console"], ADAPTER


def matches_gate(record):
    roster = keys(record["route"])
    require(record["schema_version"] == ATTEMPT and record["zero_world_gate_passed"] is True
            and record["runtime_probes"] == {"identity-godot_jolt":expected_id(False),
                                             "identity-godot_jolt_metered":expected_id(True)}
            and record["project"].get("project.godot") == PROJECT_SHA
            and record["safety_controls"] == {k:n for k,_,n in GATES} and record["adapter_controls"] == roster
            and set(record["packets"]) == set(roster) == set(record["dispositions"])
            and all(len(v) == 64 and not set(v)-set("0123456789abcdef") for v in record["packets"].values())
            and not record["physical_started"] and not record["started_cells"] and not record["observations"],
            "Incomplete prepared gate")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    result = source["result"]
    from creature_cpu_landing_grade import require_ready
    pilot = result["pilot"]
    require(result["route_ready"] is True and result["assessment"] is None and result["route"] is True
            and pilot["ready"] is True and result["all_delivered"] is True
            and (result["worlds"], result["controls"], result["integrations"]) == (16, 4224, 21120),
            "Incomplete prepared pilot")
    # Check the full per-start roster against the exact independently verified observations.
    items = {r["cell"]: r for r in pilot["cases_observed"]}
    require(set(items) == set(source["observations"]), "Missing prepared history")
    measured = {}
    for key, obs in source["observations"].items():
        row = items[key]
        measured[key] = dict(obs["grade"], nonzero=row["nonzero"],
                             first={} if row["first_control"] is None else {"control": row["first_control"]})
    require_ready(dict(coverage=pilot, timing=result["groups"], pairs=result["pairs"],
                       comparison=result["assessment"], details=measured))
    return proof
