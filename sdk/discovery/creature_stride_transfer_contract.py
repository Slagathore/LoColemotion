"""A single receiving-engine comparison of the retained opening-7 stride."""

import sys

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_rapier_warning_contract as previous
from creature_signed_agreement import ALL
from creature_signed_contract import host, monitor, runtime, rapier_image, identify, expected_id
from creature_stride_transfer_inputs import IMAGE, build_packets, label, schedule
from creature_stride_transfer_comparison import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_stride_transfer_v1.json"
DESIGN = D / "creature_stride_transfer_design_v1.json"
COMPONENT = D / "creature_comparison_component_v28.json"
FIELD = "stride_transfer"
READER = D / "check_creature_stride_transfer.py"
ATTEMPT = "locolemotion_stride_transfer_attempt_v1"
DESIGN_SHA = "8a2139bb1d22ca990717ee73730ab0716c48ea81b32c0c2b1a54ad80f592bfd8"
CHECKS = dict(mujoco=54, rapier_parry=73, godot_jolt=93, godot_jolt_metered=101)
GATES = previous.GATES + [
    ("stride-action", "test_creature_stride_action", 23),
    ("stride-sweep", "test_creature_stride_sweep", 19),
    ("stride-rank", "test_creature_stride_rank", 20),
    ("stride-images", "test_creature_stride_images", 16),
    ("stride-segments", "test_creature_stride_segments", 16),
    ("stride-repeat", "test_creature_stride_repeat", 17),
    ("stride-retention", "test_creature_stride_retention", 24),
    ("stride-transfer", "test_creature_stride_transfer", 49),
]


def keys(route=True):
    return {label(*v): CHECKS[v[0]] for v in schedule(route)}


def controller_image(plan):
    image = plan["discovery_image"]
    directory = ARCHIVE.resolve(strict=True) / image["archive_relative_path"]
    require(directory.resolve(strict=True) == directory and directory.parent == ARCHIVE.resolve(),
            "Discovery image outside archive")
    file = checked(directory, image["library"])
    receipt = load(checked(directory, plan["build_receipt"]))
    proof = load(checked(directory, receipt["stdout"]))
    collection = load(checked(directory, plan["build_plan"]))
    require(receipt["ok"] and receipt["source_and_input_receipts_unchanged"]
            and receipt["source_commit"] == proof["source_commit"] == collection["source_commit"] == plan["build_source"]
            and receipt["prospective_tree"] == proof["prospective_tree"] == collection["prospective_tree"] == plan["build_tree"]
            and proof["build"] == plan["build_plan"] and proof["counts"] == [526, 531] and proof["ok"]
            and proof["world_build_count"] == proof["solver_steps"] == 0
            and all(r["exit_code"] == 0 for r in proof["roles"])
            and [r["library"] for r in proof["roles"] if r["role"] == "discovery"] == [image["library"]]
            and sha(file) == IMAGE == plan["controller_sha256"], "Unbound continuation image")
    return file


def history(design):
    frozen = load(checked(ROOT, design["component"]))
    require(frozen["discovery_image"] == design["discovery_image"]
            and frozen["closed_comparisons"]["stride"] == design["selection_result"]
            and frozen["closed_comparisons"]["strideMiss"] == design["miss_review"]
            and frozen["closed_comparisons"]["priorCopyC"] == design["copy_budget"]
            and frozen["rapier_warning"] == design["inherited_gate"], "Wrong predecessor")
    selected = load(checked(ROOT, design["selection_result"]))
    reviewed = load(checked(ROOT, design["miss_review"]))
    repeats = load(checked(ROOT, design["copy_budget"]))
    budget = repeats["summary"]["result"]
    require(selected["all_attempts_retained"] and selected["accounting_agreement"] and selected["all_claims_accounted"]
            and selected["source_commit"] == reviewed["source_commit"] == frozen["source_parent_commit"]
            and selected["pilot_worlds"] == 12 and selected["verified_main_worlds"] == 132
            and selected["totals"]["worlds"] == 144 and selected["totals"]["commands"] == 207360
            and selected["totals"]["steps"] == 1036800 and not selected["transfer_established"]
            and not selected["invalid_worlds"] and not selected["withheld_worlds"]
            and selected["survivors"] == [187] and reviewed["summary"]["agreement"]
            and not reviewed["summary"]["result"]["reselected"], "Incomplete repeated discovery")
    population = {(b, s, g) for b in (2, 4) for s in (0, 1) for g in range(3)}
    require([r["index"] for r in selected["programs"]] == [187, 2, 109], "Changed finalist roster")
    for panel in selected["programs"]:
        rows = panel["cases"]
        require(len(rows) == 12 and {(v["body"], v["start"], v["group"]) for v in rows} == population,
                "Incomplete signed cases")
        require(sum(v["passed"] for v in rows) == panel["passes"] == (12 if panel["index"] == 187 else 11),
                "Lost a veto or altered the survivor")
        for row in rows:
            require(row["passed"] is all(not row[t]["reasons"] and row[t]["margin"] is not None
                                         and row[t]["margin"] > 0 for t in ("screen", "full")),
                    "Unverified endpoint")
    require(repeats["summary"]["agreement"] and budget["repetitions"] == design["repetitions"] == 2
            and budget["pairs"] == 16 and budget["control_starts"] == 32 and budget["steps"] == 46080
            and budget["copies_excluded_from_future_score"] and not budget["verified_speedup"]
            and budget["planned_new_main"] == design["main_worlds"] == 64
            and all(budget["agree"][h] == dict(delivery=4, words=4, states=4, canonical=4, verdict=4,
                    terminal=4, unknown=4 if h == "godot_jolt" else 0) for h in ALL), "Changed repetition budget")


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Unreviewed transfer design")
    d = load(DESIGN)
    history(d)
    schedule = d["reader_schedule"]
    speed = load(checked(ROOT, schedule["reference"]))
    require(schedule["width"] == 4 and schedule["limit_s"] == 900
            and speed["source_commit"] == d["source_parent_commit"] and speed["summary"]["agreement"]
            and speed["summary"]["result"]["propose"] is True
            and not speed["world_build_count"] and not speed["solver_steps"], "Unbound reader rehearsal")
    roles = d["test_images"]
    sweep = D / "creature_stride_sweep_design_v1.json"
    prior = load(checked(ROOT, d["signed_transfer"]))
    require(roles["sweep"]["path"] == sweep.relative_to(ROOT).as_posix()
            and roles["sweep"]["sha256"] == sha(sweep) == "930cd1299a16c571885a9110866a2e7e4c62d8e2e02ac2741a528c85797e248e"
            and [roles[k] for k in ("baseline", "previous", "discovery", "fixture_suite")] == [3,44,8,"stride-images"]
            and load(sweep)["core_sha256"] == IMAGE
            and load(sweep)["prior_core_sha256"] == prior["runtime"]["core"], "Test image role drift")
    alarm = load(checked(ROOT, d["inherited_gate"]))
    previous.validate_plan(alarm)
    require(alarm["signed_transfer"] == d["signed_transfer"]
            and alarm["gates"] == [list(x) for x in previous.GATES]
            and load(checked(ROOT, d["opening_schedules"]))["core_sha256"] == d["controller_sha256"] == IMAGE,
            "Wrong controller or inherited checks")
    require(all(encode(d[k]) == encode(prior[k]) for k in
                ("seed", "starts", "condition", "pilot_bodies", "bodies", "hosts", "measured_hosts",
                 "steps", "frequency", "storage_min_gib", "worker_limit_s", "reconstruction_limit_s",
                 "ledger_scope", "eligibility", "exit_sequence"))
            and d["shutdown"] == dict(prior["shutdown"], route_starts=8, main_starts=32, added_frame_limit=400)
            and d["arms"] == ["r7", "v187"] and d["pilot_repetitions"] == 1 and d["route_steps"] == 209
            and d["route_worlds"] == len(keys()) == 16 and d["main_worlds"] == len(keys(False)) == 64
            and d["gate_only_controls"] == CHECKS and d["costs"]["validate_per_image"] == CHECKS
            and d["costs"]["route_validate"] == sum(keys().values()) == 1284
            and d["costs"]["main_validate"] == sum(keys(False).values()) == 5136
            and d["costs"]["transactions"] == 95504 and d["costs"]["native_steps"] == 191008
            and d["costs"]["probe_pairs"] == 1344 and d["world_build_count"] == d["solver_steps"] == 0
            and all(d[k] is False for k in ("automatic_adoption", "training_data_authority", "model_trained",
                    "qualification_authority", "equivalence_authority", "physical_acceptance_authority",
                    "release_authority", "challenge_execution_authority")), "Transfer comparison changed")
    inherited = {k: prior[k] for k in ("godot_version", "instrumented_version", "executables", "runtime",
                 "reply_policy", "witness_policy", "opening", "opening_result", "experiment", "godot_dependencies")}
    return dict(d, **inherited, id="sdk2-stride-transfer-v1", route="sdk2-stride-transfer-route-v1",
                gates=[list(g) for g in GATES], independent_reader=READER.relative_to(ROOT).as_posix(),
                route_controls=3344, main_controls=92160)


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k: v for k, v in p.items() if k not in derived}) == encode(template()),
            "Unbound continuation plan")
    required = {t["path"] for t in load(checked(ROOT, p["component"]))["source_pins"]}
    # This transfer is closed. Its 973517a8 publication predates the breadth and duration suites.
    require(sha(PLAN) == "17dbbb5cff3037228757242129950661eab9c4523655b676ae136f857637d754"
            and encode(p["source_pins"]) == encode(load(PLAN)["source_pins"]), "Historical transfer pins changed")
    required.update(v["path"] for k, v in p.items() if k not in ("build_receipt", "build_plan")
                    and isinstance(v, dict) and "path" in v)
    required.update([DESIGN.relative_to(ROOT).as_posix(), p["independent_reader"], *p["godot_dependencies"]])
    paths = {x["path"] for x in p["source_pins"]}
    require(len(paths) == len(p["source_pins"]) and required <= paths, "Missing transfer source")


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
            "Incomplete matched continuation checks")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    require(source["result"]["all_switched"] and source["result"]["carryover"] is None
            and source["result"]["controls"] == 3344 and source["result"]["worlds"] == 16,
            "The pilot did not exercise both continuations")
    return proof


def check_suite_binding(plan, label, command, env, expected, *, gates=GATES):
    # Classify by membership in the registered manifest, never a caller-supplied role.
    index = next((i for i, (k, _, _) in enumerate(gates) if k == label), None)
    require(index is not None, "Unknown transfer suite")
    module = gates[index][1]
    baseline, previous, discovery = expected
    library = discovery if index >= 47 else baseline if index < 3 else previous
    frozen = plan["test_images"]["sweep"]["sha256"]
    require(command == [sys.executable, "-B", "-m", "unittest", "-v", module]
            and env["PORTABLE_BATCH_BASELINE_CORE"] == baseline
            and env["QUADRUPED_TEST_CORE"] == env["SPORESPORE_LOCOMOTION_LIBRARY"] == library
            and env.get("LOCO_STRIDE_TEST_DESIGN") == (frozen if index >= 47 else None)
            and env.get("LOCO_STRIDE_FIXTURE_CORE") == (previous if label == "stride-images" else None),
            "Changed transfer suite image or launch")
    return library


def suite_images(folder, plan, tools, *, gates=GATES):
    images = [str(tools[name]) for name in ("baseline", "core", "feedback")]
    hashes = [plan["runtime"]["baseline"], plan["runtime"]["core"], IMAGE]
    require(len(set(hashes)) == 3 and list(map(sha, (tools[k] for k in ("baseline","core","feedback")))) == hashes,
            "Controller image substitution")
    for label, _, _ in gates:
        launch = load(folder / (label+"-gate") / "leaf.json")
        check_suite_binding(plan, label, launch["command"], launch["env"], images, gates=gates)
