"""Fresh Rapier-only instances of the original signed program roster."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
from creature_feedback_observation import differences
import creature_feedback_contract as stock
from creature_signed_inputs import identity, roster, build_packets
from creature_signed_audit import archive_tables, audit_projection
import creature_signed_contract as earlier
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_rapier_warning import panel
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_rapier_warning_v1.json"
DESIGN = D / "creature_rapier_warning_design_v1.json"
COMPONENT = D / "creature_comparison_component_v27.json"
FIELD = "rapier_warning"
READER = D / "check_creature_rapier_warning.py"
ATTEMPT = "locolemotion_rapier_warning_attempt_v1"
DESIGN_SHA = "9786ad7e89ef6c4540b08d43f5cb879a45fc36854ee817251be2f83576c5493c"
GATES = earlier.GATES + [("rapier-alarms", "test_creature_rapier_warning", 26)]
CHECKS = {"rapier_parry":65}
OBS = ("height", "angle", "rate", "ground", "orientation")


def keys(route=True):
    p = load(PLAN)
    cells = roster(load(checked(ROOT,p["opening"])),p["survivors"],route)
    return {identity("rapier_parry",k):65 for k in cells}


def template():
    require(sha(DESIGN)==DESIGN_SHA, "Warning comparison design changed")
    design = load(DESIGN)
    base = load(checked(ROOT,design["signed_transfer"]))
    earlier.validate_plan(base)
    prior = load(checked(ROOT,design["delivery_review"]))
    summary = prior["summary"]
    result = summary["result"]
    require(summary["agreement"] and prior["all_attempts_retained"] and not prior["confirmed_gain"]
            and result["native_seed"] == design["seed"] == base["seed"] == 1062259
            and result["fresh_test_required"] and not result["direction_consistent"]
            and result["events"] == 7 and result["starts"] == 32 and result["union_lead"]
            and len(prior["retained"]) == 4, "Unverified diagnostic precursor")
    require(all(design[k] == base[k] for k in ("steps","route_steps","frequency","arms","starts",
                "pilot_bodies","bodies","condition")) and design["hosts"] == ["rapier_parry"]
            and design["route_worlds"] == 16 and design["main_worlds"] == 32
            and design["ledger_scope"]["engine_scope"] == "rapier"
            and design["ledger_scope"]["question_class"] == "finite decision"
            and all(design[k] is False for k in ("training_data_authority","automatic_adoption",
                "equivalence_authority","release_authority","model_trained","challenge_execution_authority",
                "physical_acceptance_authority","qualification_authority")), "Changed population or authority")
    rehearsal = load(checked(ROOT, design["rehearsal"]))
    reviewed = rehearsal["summary"]["result"]
    require(rehearsal["source_commit"] == design["source_parent_commit"]
            and rehearsal["summary"]["agreement"] and reviewed["archive_agreement"]
            and reviewed["pilot"] == 16 and reviewed["main"] == 32
            and not reviewed["rerun"] and not reviewed["behavioral_benefit"]
            and reviewed["overall"]["events"] == 7
            and sha(checked(ROOT, design["component"])) == rehearsal["component"]["sha256"]
            and design["component"]["path"] == rehearsal["component"]["path"],
            "Unreproduced signed archive")
    copy = {k:base[k] for k in ("provider","controller_sha256","godot_version","instrumented_version",
            "executables","runtime","reply_policy","witness_policy","eligibility","worker_limit_s",
            "storage_min_gib","reconstruction_limit_s","survivors","opening","opening_result","experiment",
            "godot_dependencies")}
    return dict(design, **copy, id="sdk2-rapier-warning-v1", route="sdk2-rapier-warning-route-v1",
          gate_only_controls=CHECKS, gates=[list(g) for g in GATES],
          independent_reader=READER.relative_to(ROOT).as_posix(), route_controls=2320, main_controls=46080)


def validate_plan(p):
    derived = {"source_pins","binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound Rapier diagnostic")
    base = load(checked(ROOT,p["signed_transfer"]))
    required = {x["path"] for x in base["source_pins"]}
    # Comparison 27 fixes the inventory used by the original warning run.
    # Files for later landing studies share the prefix and were absent then.
    require(sha(COMPONENT) == "9b79237b3eeb5a5e5c69a936e5b251b6ebf8c47add737466c33aa37c94e307a1",
            "Changed warning comparison")
    history = load(COMPONENT)
    require(encode(p) == encode(load(checked(ROOT, history[FIELD]))), "Changed warning plan")
    required.update(r["path"] for r in history["source_pins"]
                    if r["path"].startswith("sdk/discovery/")
                    and "creature_rapier_" in r["path"] and r["path"].endswith(".py"))
    required.update({DESIGN.relative_to(ROOT).as_posix(), p["independent_reader"],
                     p["signed_transfer"]["path"], p["delivery_review"]["path"],
                     p["rehearsal"]["path"], p["component"]["path"]})
    pins = {x["path"] for x in p["source_pins"]}
    require(len(pins) == len(p["source_pins"]) and required <= pins, "Incomplete or repeated source surface")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(stock.controller_image(plan))
    base = load(checked(ROOT,plan["signed_transfer"]))
    # Keep the old builder and projection checks. Only Rapier packets go to a child.
    all_inputs = build_packets(base, rev, route, attempt, core)
    packets = [p for p in all_inputs if host(p) == "rapier_parry"]
    tables = archive_tables(base)
    require([p["cell_id"] for p in packets] == list(keys(route)), "Changed sensor order")
    for p in packets:
        audit_projection(tables,p)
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
            "Incomplete Rapier checks")


def linked_route(plan, rev, review):
    return stock.linked_route(plan, rev, review, sys.modules[__name__])


def decision(packets, observed, signals, route):
    names = [p["cell_id"] for p in packets]
    require(names == list(keys(route)) and set(names) == set(observed) == set(signals),
            "Unmatched diagnostic start")
    controls = {k:{tag:v for tag,v in item.items() if tag != "warnings"} for k,item in signals.items()}
    before, links = False, []

    def check(a,b,role):
        nonlocal before
        first = differences(controls[a],controls[b])
        if role == "provider":
            step = first["applied"]
            before |= any(first[k] is not None and (step is None or first[k] <= step) for k in (*OBS,"baseline"))
        else:
            before |= any(first[k] == 0 for k in OBS)
        links.append(dict(left=a,right=b,comparison=role,first=first))

    for body in ([2] if route else [2,4]):
        for sign in (0,1):
            labels = [f"rapier_parry_{body}_1_{i}_{sign}" for i in range(8)]
            check(labels[2],labels[0],"provider")
            check(labels[0],labels[1],"copy")
            for x in labels[3:]:
                check(labels[0],x,"program")
    require(not before, "Observation changed before response")
    history = {k:d["warnings"] for k,d in signals.items()}
    require(all(x["steps"] == (145 if route else 1440) for x in history.values()), "Wrong duration")
    return dict(route=route, worlds=len(names), controls=sum(h["steps"] for h in history.values()),
                comparisons=links, warnings=None if route else panel(history),
                all_delivered=all(x["delivery_eligible"] for x in observed.values()),
                observed_before_response=before, confirmed_gain=False, qualification_authority=False,
                training_data_authority=False, automatic_adoption=False, equivalence_authority=False,
                physical_acceptance_authority=False, release_authority=False)
