"""Launch the predeclared four-arm Rapier comparison on the original discovery image."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_stride_transfer_contract as prior
import creature_lean_return_contract as warning
from creature_stride_transfer_contract import controller_image
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_lean_return_inputs import IMAGE, HOST, build_packets, label, schedule
from creature_timed_return_comparison import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_timed_return_v1.json"
DESIGN = D / "creature_timed_return_design_v1.json"
COMPONENT = D / "creature_comparison_component_v31.json"
FIELD = "lean_return"
READER = D / "check_creature_timed_return.py"
ATTEMPT = "locolemotion_timed_return_attempt_v1"
DESIGN_SHA = "b95fe882b1aa6720dab262d4465250f7a40d259b9f3bfc1d91762174b76285e8"
CHECKS = {HOST:90}
GATES = warning.GATES + [("stride-return-time", "test_creature_timed_return", 38)]


def keys(route=True):
    return {label(*v): CHECKS[HOST] for v in schedule(route, timed=True)}


def history(d):
    previous = load(checked(ROOT, d["component"]))
    require(previous["lean_return"] == d["previous_plan"] and previous["return_design"] == d["previous_design"],
            "Crossed warning publication")
    declared = load(checked(ROOT, d["previous_design"]))
    plan = load(checked(ROOT, d["previous_plan"]))
    warning.validate_plan(plan)
    require(all(encode(plan[k]) == encode(v) for k,v in declared.items()), "Previous plan changed")
    records = {k:load(checked(ROOT, item)) for k,item in d["reviewed"].items()}
    require(set(records) == {"return","effect","probe","time","order"} and all(
            r["source_commit"] == d["source_parent_commit"] and r["all_attempts_retained"]
            and r["component"] == {k:d["component"][k] for k in ("path","sha256")}
            and not any(r[x] for x in ("confirmed_gain","training_data_authority","physical_acceptance_authority",
                                       "automatic_adoption","release_authority")) for r in records.values()),
            "Missing or crossed prior evidence")
    trial = records.pop("return")
    outcome = trial["outcome"]
    require(trial["design"] == d["previous_design"] and trial["protocol"] == d["previous_plan"]
            and [job["owner"] for job in trial["jobs"]] == [plan["route"], plan["id"]]
            and trial["status"] == "no_complete_matched_lead" and trial["all_claims_accounted"]
            and trial["accounting_agreement"] and trial["verified_decisions"] == 41760
            and trial["world_build_count"] == 30 and trial["invalid_worlds"] == trial["withheld_worlds"] == 0
            and outcome["attributable"] == len(outcome["comparisons"]) == 8 and not outcome["signed_lead"]
            and not outcome["tilt_avoided"] and not outcome["observed_before_response"]
            and not outcome["delivered"] and len(outcome["delivery_exceptions"]) == 2, "Incomplete warning trial")
    require(all(r["summary"]["agreement"] for r in records.values()), "Prior reconstruction")
    a,b,c,o = (records[k]["summary"]["result"] for k in ("effect","probe","time","order"))
    require(a["matched"] == b["earlier"] == 8 and a["all_smaller"] and not a["finite_lead"]
            and b["timing_lead"] and not b["direction_lead"] and b["prefix_match"] and not b["physical_effect"]
            and c["suites"] == 224 and c["tests"] == 3980 and not c["measured_gain"]
            and set(o["verdicts"].values()) == {"mixed"} and not o["applied"], "Unsupported clock")
    expected = {k for k in keys(False) if "_v187_" in k}
    require({m["cells"][1] for m in outcome["comparisons"]} == expected == b["cells"].keys(), "Missing pair")
    for row in outcome["comparisons"]:
        ref, name, changed = row["cells"]
        effect = a["comparisons"][ref]
        probe = b["cells"][name]
        trigger = row["cue"]
        require(row["attributable"] and row["verdict"] == "miss" and row["lag"] >= 12
                and row["returned"]["full"]["first_ties"] == [["tilt",None]]
                and trigger == effect["cue"] == probe["tick"] > d["advance_tick"]
                and effect["verdict"] == "smaller" and effect["angles"]["12"][2] < 0.
                and 50 <= effect["returned_stop"]-effect["original_stop"] <= 70
                and probe["clocks"]["1080"]["response"]["slots"] == [0,3,4,5,6], "Unbound timing lead")
    return plan


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed timing rule")
    d = load(DESIGN)
    earlier = history(d)
    require(all(encode(d[k]) == encode(earlier[k]) for k in (
            "seed","starts","condition","pilot_bodies","bodies","pilot_repetitions","repetitions","steps",
            "frequency","eligibility","storage_min_gib","reconstruction_limit_s","worker_limit_s","exit_sequence",
            "shutdown","opening_schedules","discovery_image","build_source","controller_sha256",
            "build_receipt","build_plan","build_tree","trigger","inherited_gate")), "Changed controls")
    require(d["hosts"] == d["measured_hosts"] == [HOST] and d["arms"] == ["r7","v187","return","advance"]
            and type(d["advance_tick"]) is int and d["advance_tick"] == 1080 and d["route_steps"] == 1200 and d["steps"] == 1440
            and d["route_worlds"] == len(keys()) == 8 and d["main_worlds"] == len(keys(False)) == 32
            and d["trigger"] == dict(first=182, threshold_rad=.2, observations=3, relation="strictly_greater",
                                      family="lateral_wave", minimum_lead=12)
            and d["gate_only_controls"] == CHECKS and d["costs"]["validate_per_image"] == CHECKS
            and d["costs"]["route_validate"] == sum(keys().values()) == 720
            and d["costs"]["main_validate"] == sum(keys(False).values()) == 2880
            and d["costs"]["transactions"] == 55680 and d["costs"]["native_steps"] == 55680
            and d["test_images"]["discovery"] == 10 and d["controller_sha256"] == IMAGE
            and d["world_build_count"] == d["solver_steps"] == 0
            and all(d[k] is False for k in ("automatic_adoption","training_data_authority","model_trained",
                    "qualification_authority","equivalence_authority","physical_acceptance_authority",
                    "release_authority","challenge_execution_authority")), "Changed comparison")
    inherited = {k:earlier[k] for k in ("godot_version","instrumented_version","executables","runtime",
                 "reply_policy","witness_policy","opening","opening_result","experiment","godot_dependencies",
                 "signed_transfer")}
    return dict(d, **inherited, id="sdk2-timed-return-v1", route="sdk2-timed-return-route-v1",
                gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix(),
                route_controls=9600, main_controls=46080)


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound timing plan")
    required = {t["path"] for t in load(checked(ROOT, p["component"]))["source_pins"]}
    required.update(t.relative_to(ROOT).as_posix() for t in D.glob("*creature_timed_return*.py"))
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
    packets = build_packets(plan, rev, route, attempt, core, timed=True)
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
            and all(q["identified"] and q["changed_slots"] == q["against_warning"] and q["changed_slots"]
                    and q["advance"] == 1080 < q["common"] and q["common"] + 12 < 1200
                    for q in result["matched"]), "Missing response in pilot")
    return proof


def suite_images(folder, plan, tools):
    prior.suite_images(folder, plan, tools, gates=GATES)
