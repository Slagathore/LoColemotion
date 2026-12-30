"""Bind the prepared Rapier transfer to its CPU roster and the velocity-only host."""

import sys
from pathlib import Path

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
from creature_cpu_landing import declare, order, SEED, ARMS
from creature_rapier_landing import HOST, IMAGE, name, packets
from creature_rapier_landing_grade import decision as decision
from creature_signed_contract import GATES as SIGNED, host, identify, expected_id, rapier_image
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D/"creature_rapier_landing_v2.json"
DESIGN = D/"creature_rapier_landing_design_v2.json"
COMPONENT = D/"creature_comparison_component_v68.json"
READER = D/"check_creature_rapier_landing.py"
ADAPTER = "sdk/adapters/rapier/src/development/creature_prepared_drop.rs"
FIELD = "rapier_landing"
ATTEMPT = "locolemotion_rapier_landing_attempt_v2"
DESIGN_SHA = "a88cfdeaa4d1d8470ff14659ba27b51843e5e142d1e56b3168e6cc50563a84a8"
PARENT = D/"creature_cpu_landing_v1.json"
TEST = ("rapier-landing", "test_creature_rapier_landing", 80)
CHECKS = {HOST: 74}
INHERITED = ("executables", "runtime", "experiment", "worker_limit_s", "reply_policy",
             "godot_version", "instrumented_version", "godot_dependencies", "reconstruction_limit_s")


def gates(parent):
    merged = list(SIGNED)
    for title, module, count in parent["gates"]:
        prior = [q for q in merged if q[1] == module]
        if prior:
            require(len(prior) == 1 and prior[0][-1] == count, "Crossed gate suite")
        else:
            merged.append((title, module, count))
    require(len(merged) == len({k for k, _, _ in merged}) == 98 and sum(v for _, _, v in merged) == 2499,
            "Missing CPU or host safety suite")
    return merged + [TEST]


GATES = gates(load(PARENT))


def keys(route=True):
    return {name(declare(route, *k)): CHECKS[HOST] for k in order(route)}


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Changed prepared comparison")
    design = load(DESIGN)
    earlier = {k:load(checked(ROOT, v)) for k, v in design["predecessors"].items()}
    fixed = design["predecessors"]
    source, selected, parent = earlier["cpu_checkpoint"], earlier["selected"], earlier["protocol"]
    base = earlier["base"]
    original = earlier["original"]
    stop = earlier["stop"]
    checkpoint = earlier["checkpoint"]
    frozen = ("seed", "solver_hz", "frequency", "controller_sha256", "roles", "route_worlds", "main_worlds",
              "openings", "selected", "arms", "rolls_rad", "pitch_degrees", "tuck_rad", "clearance_m", "body_order",
              "clock", "panel", "motors", "measure", "delivery", "vetoes", "rule", "route_rule")
    require(checkpoint["closed_comparisons"] == dict(rapier_floor_stop=fixed["stop"])
            and checkpoint["previous_component"] == stop["component"] == fixed["pilot"]
            and earlier["pilot"]["rapier_landing"] == stop["plan"] == fixed["original"]
            and stop["attempt"]["error"] == "ValueError: Non-floor selected contact"
            and stop["attempt"]["grade"] is None and stop["owner"] == original["route"]
            and stop["withheld"]["id"] == original["id"] and stop["withheld"]["started"] == 0
            and all(original[k] == (IMAGE if k == "controller_sha256" else design[k]) for k in frozen)
            and design["floor_check"]["owner"] == original["route"]
            and design["floor_check"]["receipt_sha256"] == stop["receipt_digests"][original["route"]],
            "Wrong floor predecessor or changed comparison")
    require(source["previous_graded"] == 56 and earlier["pilot"]["previous_component"] == fixed["cpu_checkpoint"]
            and source["closed_comparisons"] == dict(cpu_landing=fixed["cpu"], landing_transfer=fixed["history"])
            and source["previous_component"] == fixed["contracts"]
            and source["previous_main_withheld"] == source["previous_invalid"] == 0
            and earlier["cpu"]["declaration"] == fixed["protocol"] and parent == load(PARENT)
            and parent["core_sha256"] == base["runtime"]["core"] == IMAGE
            and selected["confirmed"] == design["selected"] == list(ARMS[4:])
            and selected["control_codes"]+selected["confirmed"] == design["arms"] == list(ARMS)
            and gates(parent) == GATES and parent["seed"] == SEED == design["seed"]
            and design["ledger_scope"] == base["ledger_scope"] and design["step"] == "refine"
            and (design["route_worlds"], design["main_worlds"], design["steps"], design["route_steps"],
                 design["frequency"], design["solver_hz"], design["route_controls"],
                 design["main_controls"]) == (16, 56, 264, 264, 120, 600, 4224, 14784)
            and design["gate_only_controls"] == CHECKS and design["hosts"] == [HOST], "Unbound drop roster")
    plan = {field:base[field] for field in INHERITED}
    require(not set(plan).intersection(design), "Crossed host dependency")
    plan.update(design)
    plan.update(id="sdk2-rapier-landing-v2", route="sdk2-rapier-landing-route-v2",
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
    require(packet["host"] == HOST, "Unexpected landing engine")
    return None


def matches_gate(record):
    roster = keys(record["route"])
    require(record["schema_version"] == ATTEMPT and record["zero_world_gate_passed"] is True
            and record["runtime_probes"] == {"identity-godot_jolt":expected_id(False),
                                             "identity-godot_jolt_metered":expected_id(True)}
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
