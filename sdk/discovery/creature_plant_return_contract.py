"""Launch the predeclared contact Rapier comparison on the original discovery image."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_stride_transfer_contract as prior
import creature_timed_return_contract as warning
from creature_stride_transfer_contract import controller_image
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_plant_return_inputs import IMAGE, HOST, build_packets, label, schedule
from creature_plant_return_comparison import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_plant_return_v1.json"
DESIGN = D / "creature_plant_return_design_v1.json"
COMPONENT = D / "creature_comparison_component_v36.json"
FIELD = "plant_return"
READER = D / "check_creature_plant_return.py"
ATTEMPT = "locolemotion_plant_return_attempt_v1"
DESIGN_SHA = "ab358ade0bd5cf377879b1a6c19a3b6b7e1e0357f407a33a72374b4c3e86182c"
CHECKS = {HOST:96}
GATES = warning.GATES + [("stride-return-contact", "test_creature_plant_return", 45)]


def keys(route=True):
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def history(d):
    previous = load(checked(ROOT, d["previous_component"]))
    current = load(checked(ROOT, d["component"]))
    require(previous["lean_return"] == d["previous_plan"] and previous["return_design"] == d["previous_design"]
            and current["status"] == "prospective_development_only", "Crossed publication")
    plan = load(checked(ROOT, d["previous_plan"]))
    warning.validate_plan(plan)
    records = {k:load(checked(ROOT, item)) for k,item in d["reviewed"].items()}
    require(set(records) == {"timing","geometry","probe","duration","alerts"} and all(
            not any(r[x] for x in ("confirmed_gain","training_data_authority","physical_acceptance_authority",
                                   "automatic_adoption","release_authority")) for r in records.values()),
            "Missing or promoted predecessor")
    trial, geometry, probe = (records[k] for k in ("timing","geometry","probe"))
    require(trial["design"] == d["previous_design"] and trial["protocol"] == d["previous_plan"]
            and trial["component"] == d["previous_component"]
            and [job["owner"] for job in trial["jobs"]] == [plan["route"], plan["id"]]
            and trial["all_claims_accounted"] and trial["accounting_agreement"]
            and trial["verified_decisions"] == 55680 and trial["world_build_count"] == 40
            and trial["invalid_worlds"] == trial["withheld_worlds"] == 0
            and len(trial["matched"]) == 8 and trial["assessment"]["counts"] == {"miss":4},
            "Incomplete timing comparison")
    require(geometry["timing_source"] == d["reviewed"]["timing"]
            and geometry["independent_agreement"] and geometry["matched"] == probe["cases"] == 8
            and probe["support_input"] == geometry["attempts"]["4"]["verify"]
            and probe["independent_agreement"] and probe["controller_sha256"] == IMAGE
            and probe["nominated_family"] == d["landing"]["family"]
            and probe["decision"]["rank"] == [128,180]
            and probe["decision"]["nominated"] == probe["nominated_program"] == 128,
            "Unbound contact nomination")
    require(all(records[k]["source_commit"] == d["source_parent_commit"] and records[k]["component"] == d["component"]
                for k in ("duration","alerts")) and records["duration"]["accounting_agreement"]
            and records["duration"]["world_build_count"] == 80 and records["alerts"]["independent_agreement"]
            and records["alerts"]["decision"]["same_trigger"] is False, "Crossed independent Warp results")
    return plan


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed contact rule")
    d = load(DESIGN)
    earlier = history(d)
    require(all(encode(d[k]) == encode(earlier[k]) for k in (
            "seed","starts","condition","pilot_bodies","bodies","pilot_repetitions","repetitions","steps",
            "frequency","eligibility","storage_min_gib","reconstruction_limit_s","worker_limit_s","exit_sequence",
            "shutdown","opening_schedules","discovery_image","build_source","controller_sha256",
            "build_receipt","build_plan","build_tree","trigger","inherited_gate")), "Changed controls")
    require(d["hosts"] == d["measured_hosts"] == [HOST] and d["arms"] == ["r7","v187","return","plant"]
            and type(d["landing"]["index"]) is int and d["landing"] == dict(
                index=128, family="discovery_stride_200_300_10", trigger="first_03_to_023_from_alert",
                sites=["front_left_foot","front_right_foot","rear_left_foot","rear_right_foot"],
                before=[0,3], after=[0,2,3], rearm=False, additional_probes=[0,1,6,12])
            and d["route_steps"] == 1200 and d["steps"] == 1440
            and d["route_worlds"] == len(keys()) == 8 and d["main_worlds"] == len(keys(False)) == 32
            and d["trigger"] == dict(first=182, threshold_rad=.2, observations=3, relation="strictly_greater",
                                      family="lateral_wave", minimum_lead=12)
            and d["gate_only_controls"] == CHECKS and d["costs"]["validate_per_image"] == CHECKS
            and d["costs"]["route_validate"] == sum(keys().values()) == 768
            and d["costs"]["main_validate"] == sum(keys(False).values()) == 3072
            and d["costs"]["transactions"] == 55680 and d["costs"]["native_steps"] == 55680
            and d["test_images"]["discovery"] == 11 and d["controller_sha256"] == IMAGE
            and d["world_build_count"] == d["solver_steps"] == 0
            and all(d[k] is False for k in ("automatic_adoption","training_data_authority","model_trained",
                    "qualification_authority","equivalence_authority","physical_acceptance_authority",
                    "release_authority","challenge_execution_authority")), "Changed comparison")
    inherited = {k:earlier[k] for k in ("godot_version","instrumented_version","executables","runtime",
                 "reply_policy","witness_policy","opening","opening_result","experiment","godot_dependencies",
                 "signed_transfer")}
    return dict(d, **inherited, id="sdk2-plant-return-v1", route="sdk2-plant-return-route-v1",
                gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix(),
                route_controls=9600, main_controls=46080)


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound contact plan")
    required = {t["path"] for t in load(checked(ROOT, p["component"]))["source_pins"]}
    for pattern in ("*creature_plant_return*.py", "*creature_stride*.py"):
        required.update(t.relative_to(ROOT).as_posix() for t in D.glob(pattern))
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
            and result["controls"] == 9600 and result["worlds"] == 8 and len(result["matched"]) == 2
            and result["warning"]["route_ready"] and result["warning"]["worlds"] == 6
            and all(q["identified"] and q["changed_slots"] and q["common"] < q["acquired"]
                    and q["acquisitions"] == [q["acquired"]]*2 and q["acquired"] + 12 < 1200
                    and len(q["support"]) == 2 and all(r["observed_after"] == 1200-q["acquired"] for r in q["support"])
                    for q in result["matched"]), "Missing contact response in pilot")
    return proof


def suite_images(folder, plan, tools):
    prior.suite_images(folder, plan, tools, gates=GATES)
