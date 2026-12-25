"""A new Rapier role for one measured rear leg reach and withdrawal."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_stride_transfer_contract as prior
import creature_plant_return_contract as contact
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_reach_return_inputs import IMAGE, HOST, build_packets, label, schedule
from creature_plant_return_comparison import decision as contact_decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load

PLAN = D / "creature_reach_return_v1.json"
DESIGN = D / "creature_reach_return_design_v1.json"
COMPONENT = D / "creature_comparison_component_v39.json"
FIELD = "reach_return"
READER = D / "check_creature_reach_return.py"
ATTEMPT = "locolemotion_reach_return_attempt_v1"
DESIGN_SHA = "a4381516dba2dabf7b2683d060c9b17af0a816d9f96cbb393a4752ae4db5ecad"
CHECKS = {HOST: 103}
REGISTRATION = ("stride-return-reach", "test_creature_reach_return", 48)
GATES = contact.GATES + [REGISTRATION]


def keys(route=True):
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def decision(packets, observed, signals, route):
    return contact_decision(packets, observed, signals, route, reach=True)


def offline(binding, plan):
    root = ARCHIVE.resolve(strict=True)
    folder = root / binding["archive_relative_path"]
    require(folder.resolve(strict=True) == folder and folder.parent == root, "Unknown offline directory")
    r = load(checked(folder, binding["receipt"]))
    for key in ("stdout", "stderr", "invocation", "leaf", "cleanup"):
        require(r[key] == binding[key], "Changed reach stream")
        checked(folder, r[key])
    for name, digest in r["input_receipts"].items():
        require((root / name).resolve(strict=True).parent == root and sha(root/name/"receipt.json") == digest,
                "Changed earlier receipt")
    report = load(folder / r["stdout"]["path"])
    require(r["ok"] and r["exit_code"] == 0 and r["source_and_input_receipts_unchanged"] and report["ok"]
            and r["source_commit"] == report["source_commit"] == plan["build_source"]
            and r["prospective_tree"] == report["prospective_tree"] == plan["build_tree"]
            and r["world_build_count"] == r["solver_steps"] == report["world_build_count"] == report["solver_steps"] == 0,
            "Unverified reach stage")
    return folder, r, report


def controller_image(plan):
    current = load(checked(ROOT, plan["component"]))
    checks = current["checks"]
    image = current["controller"]
    require(plan["discovery_image"] == image and plan["build_receipt"] == checks["build"]["receipt"]
            and image["archive_relative_path"] == checks["build"]["archive_relative_path"], "Crossed reach receipt")
    directory, _, build = offline(checks["build"], plan)
    file = checked(directory, image["library"])
    collection = load(checked(directory, plan["build_plan"]))
    require(collection["source_commit"] == plan["build_source"] and collection["prospective_tree"] == plan["build_tree"]
            and build["build"] == plan["build_plan"] == current["build_plan"]
            and build["counts"] == [527, 538, 538, 538] and len(build["roles"]) == 8
            and all(r["exit_code"] == 0 for r in build["roles"])
            and [r["library"] for r in build["roles"] if r["role"] == "reach"] == [image["library"]]
            and sha(file) == IMAGE == plan["controller_sha256"], "Unbound reach image")
    source, record, replay = offline(checks["delivery"], plan)
    _, review, proof = offline(checks["independent"], plan)
    require(record["input_receipts"][directory.name] == checks["build"]["receipt"]["sha256"]
            and review["input_receipts"][source.name] == checks["delivery"]["receipt"]["sha256"]
            and replay["delivery_success"] and replay["old_commands"] == proof["commands"] == 21120
            and replay["comparisons"] == proof["verified"] and checked(source, proof["verified"])
            and proof["success"] and proof["matches"] == 12 and proof["comparisons"] == 144
            and proof["mutation_refusals"] == 96 and proof["images"]["reach"] == image["library"],
            "Missing independent delivery check")
    return file


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed reach design")
    d = load(DESIGN)
    current = load(checked(ROOT, d["component"]))
    precursor = load(checked(ROOT, d["previous_component"]))
    earlier = load(checked(ROOT, d["previous_plan"]))
    contact.validate_plan(earlier)
    require(precursor["plant_return"] == d["previous_plan"] and precursor["return_design"] == d["previous_design"]
            and current["controller_preflight"]["gate_passed"] and current["controller"] == d["discovery_image"]
            and current["closed_comparisons"]["outer_reach"] == d["reviewed"]["reach"],
            "Missing reach predecessor")
    pilot = load(checked(ROOT, d["reviewed"]["plant"]))
    geometry = load(checked(ROOT, d["reviewed"]["reach"]))
    require(not pilot["successful_route"] and pilot["verified_decisions"] == 9600 and pilot["withheld_worlds"] == 32
            and pilot["design"] == d["previous_design"] and geometry["input"] == d["reviewed"]["plant"]
            and geometry["verified_boundary_count"] == 210 and geometry["loss_and_later"] == 93,
            "Unresolved planting comparison")
    require(all(encode(d[k]) == encode(earlier[k]) for k in (
            "seed", "starts", "condition", "pilot_bodies", "bodies", "pilot_repetitions", "repetitions", "steps",
            "frequency", "eligibility", "storage_min_gib", "reconstruction_limit_s", "worker_limit_s", "exit_sequence",
            "shutdown", "opening_schedules", "trigger", "inherited_gate", "measurement", "support_rule", "rule")),
            "Changed contact panel")
    require(d["hosts"] == d["measured_hosts"] == [HOST] and d["arms"] == ["r7", "v187", "return", "reach"]
            and d["landing"] == dict(trigger="first_03_to_023_from_alert", commands=12, rearm=False,
                family="discovery_outer_reach_v1", before=[0, 3], after=[0, 2, 3], additional_probes=[0, 1, 6, 12],
                sites=["front_left_foot", "front_right_foot", "rear_left_foot", "rear_right_foot"])
            and d["route_steps"] == 1200 and d["steps"] == 1440
            and d["route_worlds"] == len(keys()) == 8 and d["main_worlds"] == len(keys(False)) == 32
            and d["gate_only_controls"] == CHECKS and d["costs"]["validate_per_image"] == CHECKS
            and d["costs"]["route_validate"] == sum(keys().values()) == 824
            and d["costs"]["main_validate"] == sum(keys(False).values()) == 3296
            and d["costs"]["transactions"] == d["costs"]["native_steps"] == 55680
            and d["test_images"]["original"] == earlier["discovery_image"] and d["controller_sha256"] == IMAGE
            and d["world_build_count"] == d["solver_steps"] == 0
            and all(d[k] is False for k in ("automatic_adoption", "training_data_authority", "model_trained",
                    "qualification_authority", "equivalence_authority", "physical_acceptance_authority",
                    "release_authority", "challenge_execution_authority")), "Changed reach comparison")
    inherited = {k: earlier[k] for k in ("godot_version", "instrumented_version", "executables", "runtime",
                 "reply_policy", "witness_policy", "opening", "opening_result", "experiment", "godot_dependencies",
                 "signed_transfer")}
    return dict(d, **inherited, id="sdk2-reach-return-v1", route="sdk2-reach-return-route-v1",
                gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix(),
                route_controls=9600, main_controls=46080)


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound reach plan")
    required = {t["path"] for t in load(checked(ROOT, p["component"]))["source_pins"]}
    for pattern in ("*creature_reach_return*.py", "*creature_plant_return*.py", "*creature_stride*.py"):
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
            and all(q["identified"] and {6, 7} <= set(q["changed_slots"]) and q["common"] < q["acquired"]
                    and q["acquisitions"] == [q["acquired"]]*2 and q["acquired"] + 12 < 1200
                    and len(q["support"]) == 2 and all(r["observed_after"] == 1200-q["acquired"] for r in q["support"])
                    for q in result["matched"]), "Missing contact response in pilot")
    return proof


def suite_library(name, module, active, plan):
    # Historical tests keep the images their contracts exercise. Do not
    # redirect them to the new library even when the old command replays.
    require((name, module) in {(n, m) for n, m, _ in GATES[47:]}
            and sha(active) == IMAGE == plan["controller_sha256"], "Unregistered stride test")
    if name == REGISTRATION[0]:
        return active, IMAGE
    source = plan["test_images"]["original"]
    library = checked(ARCHIVE.resolve() / source["archive_relative_path"], source["library"])
    require(sha(library) == contact.IMAGE, "Changed inherited discovery image")
    return library, contact.IMAGE


def suite_images(folder, plan, tools):
    original, _ = suite_library(*GATES[47][:2], tools["feedback"], plan)
    prior.suite_images(folder, plan, dict(tools, feedback=original), gates=contact.GATES)
    name = REGISTRATION[0]
    launch = load(folder / (name + "-gate") / "leaf.json")
    images = [str(tools[k]) for k in ("baseline", "core", "feedback")]
    require(sha(tools["feedback"]) == IMAGE != contact.IMAGE, "Reach controller mismatch")
    prior.check_suite_binding(plan, name, launch["command"], launch["env"], images, gates=GATES)
