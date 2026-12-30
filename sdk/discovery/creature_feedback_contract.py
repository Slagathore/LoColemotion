"""Frozen development inputs for the finite three-host feedback comparison."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

from creature_archive_location import archive_location
from creature_batch import require
import creature_command_contract as parent
from creature_command_contract import projection as projection, inherited, sha_bindings
from creature_command_sources import checked, verification
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, git, load

PLAN = D / "creature_feedback_v5.json"
COMPONENT = D / "creature_comparison_component_v12.json"
PROBE = "sdk/discovery/creature_feedback.gd"
GATES = parent.GATES + [
    ("controller", "test_creature_batch", 14),
    ("dispatch", "test_creature_host_targets", 15),
    ("feedback", "test_creature_feedback", 57),
    ("feedback-protocol", "test_creature_feedback_protocol", 16),
    ("feedback-cpu", "test_creature_feedback_cpu", 14),
    ("feedback-witness", "test_creature_feedback_witness", 32),
]
CHECKS = dict(mujoco=20, rapier_parry=44, godot_jolt=55)
HOSTS = list(CHECKS)
ARMS = ["baseline", "joint_population_27"]
NAMES = ["qsdk_r05_generated_s169", "route_shape_b"]
SELECTION = dict(
    minimum_height_m=0.25,
    maximum_tilt_rad=0.6,
    maximum_torso_contact_steps=0,
    maximum_safe_no_actuation_steps=0,
    minimum_ground_contact_steps=1,
    minimum_nonzero_force_steps=1,
    target_planar_velocity_m_s=[0.2, 0],
    shortlist_per_body_condition=2,
    minimum_mean_absolute_coefficient_distance=0.1,
)


def validate_plan(plan):
    require(
        plan["id"] == "sdk2-feedback-walk-v5"
        and plan["schema_version"] == "locolemotion_feedback_walk_v5"
        and plan["witness_policy"] == "before_after_copy_and_point_ids_v1"
        and plan["witness_design"]["source"] == plan["source_parent_commit"]
        and plan["witness_design"]["experiment"] == plan["id"]
        and plan["cpu_interval"]["policy"] == "accepted_targets_and_digest_v1"
        and plan["cpu_interval"]["fixture"] == {
            "motion-mujoco_0_baseline.json": "2a8b18b4ff789bce23893f4fb580f62314cfe3e913a2dc42624ad332558654ba",
            "motion-mujoco_0_baseline/ask_0000.json": "f8c75c8dd576620503b8fa0e5b7144afe4967afa7f741eb2a7975550b9041b1e",
            "motion-mujoco_0_baseline/reply_0000.json": "23674b55c33c8f2b54181f3a3c6522e76738e4418cc80ce8ac6859518af811c2",
            "motion-mujoco_0_baseline/samples.jsonl": "1b0de8f8c5c3e78660c9dae82a672a43a857679a96779273b42307bde10d6fbe",
        }
        and plan["force_policy"] == "inward_both_products_v1"
        and plan["reply_policy"] == "complete_count_consumption_digest_v1"
        and plan["transport_plan"]["fixture"] == {
            "ask_0692.json": "437adc38708c0f30694df71dd6a364fc88dcc211279c2468b63d449fc2f1505d",
            "reply_0692.json": "0f2e3e7affae420e672b8ee5bf045c6ddda9e88768fc90b0f8b768956818c185",
        }
        and plan["route"] == "sdk2-feedback-walk-route-v5"
        and plan["hosts"] == HOSTS
        and plan["bodies"] == [0, 2]
        and plan["body_names"] == NAMES
        and plan["profiles"] == ARMS
        and plan["seed"] == 1061250
        and plan["eligibility"] == SELECTION
        and (plan["route_steps"], plan["steps"], plan["frequency"], plan["worlds_per_role"])
        == (33, 1440, 120, 12)
        and plan["worker_limit_s"] == 900
        and plan["storage_min_gib"] == 12
        and sum(g[2] for g in parent.GATES) == 177
        and plan["gates"] == [list(g) for g in GATES]
        and len({n for n, _, _ in GATES}) == len(GATES)
        and plan["gate_only_controls"] == CHECKS
        and all(
            plan[k] is False
            for k in (
                "training_data_authority",
                "physical_acceptance_authority",
                "challenge_evaluated",
                "equivalence_authority",
                "release_authority",
            )
        ),
        "Unexpected feedback plan",
    )


def controller_image(plan):
    build = load(checked(ROOT, plan["provider"]))["postbuild"]
    require(
        plan["controller_sha256"]
        == build["binary"]["sha256"]
        == "dea0c355f417b4bb6186a448135e8be4a0f996828f19dc4dfbaafbf7e8a34b2e"
        and verification(build)["image"] == build["binary"],
        "Unverified signed fallback image",
    )
    return checked(ARCHIVE / build["archive_relative_path"], build["binary"])


def keys():
    return {
        f"{h}_{i}_{a}": CHECKS[h] for h in HOSTS for i in (0, 2) for a in (ARMS if i == 0 else ARMS[::-1])
    }


def fresh_packets(plan, commit, route, attempt):
    validate_plan(plan)
    contacts = load(checked(ROOT, plan["contact_interruption"]))
    v4 = load(checked(ROOT, contacts["plan"]))
    require(
        contacts["source_commit"] == plan["source_parent_commit"]
        and contacts["next"] == plan["id"]
        and contacts["status"] == "incomplete_jolt_shape_pair_after_eight_full_starts"
        and contacts["counts"] == dict(observed=8, invalid=1, not_started=3)
        and contacts["first"]["tick"] == 1365 and contacts["first"]["site"] == "rear_right_foot"
        and contacts["first"]["reading"]["issues"] == ["ids"]
        and v4["id"] == "sdk2-feedback-walk-v4" and v4["route"] == "sdk2-feedback-walk-route-v4"
        and v4["cpu_interval"]["fixture"] == plan["cpu_interval"]["fixture"]
        and all(v4[k] == plan[k] for k in (
            "cpu_interruption", "force_policy", "reply_policy", "controller_sha256", "profiles", "seed",
            "eligibility", "coverage", "steps", "route_steps", "screen", "frequency", "worker_limit_s",
            "controller", "budget", "measurement", "stop", "interruption", "force_result", "transport_plan",
        ))
        and sha(D / "test_creature_feedback_witness.py") == plan["witness_tests_sha256"],
        "Changed point delivery or predecessor",
    )
    interrupted = load(checked(ROOT, plan["cpu_interruption"]))
    v3 = load(checked(ROOT, interrupted["plan"]))
    require(
        interrupted["source_commit"] == v4["source_parent_commit"]
        and interrupted["status"] == "route_interrupted_cpu_pair_check_after_one_solve"
        and interrupted["counts"] == dict(observed=8, invalid=1, not_started=3)
        and interrupted["next"] == v4["id"] and not interrupted["main_started"]
        and interrupted["failure"]["classification"] == "wrapper_only"
        and v3["id"] == "sdk2-feedback-walk-v3"
        and v3["route"] == "sdk2-feedback-walk-route-v3"
        and all(v3[k] == plan[k] for k in (
            "controller_sha256", "force_policy", "reply_policy", "interruption", "force_result",
            "delivery_commit", "transport_plan", "seed", "screen", "eligibility", "profiles",
            "route_steps", "steps", "measurement", "coverage", "controller", "stop", "budget"
        ))
        and sha(D / "creature_feedback_cpu.py") == plan["cpu_interval"]["cpu_sha256"]
        and sha(D / "test_creature_feedback_cpu.py") == plan["cpu_interval"]["tests_sha256"],
        "Changed feedback interruption or delivery surface",
    )
    stopped = load(checked(ROOT, plan["interruption"]))
    prior = load(checked(ROOT, stopped["plan"]))
    projection_result = load(checked(ROOT, plan["force_result"]))
    require(
        stopped["source_commit"] == v3["source_parent_commit"]
        and stopped["status"] == "full_feedback_interrupted_one_observed_three_invalid_eight_unstarted"
        and stopped["scores"]["counts"]["replies"] == 5013
        and projection_result["source_commit"] == stopped["source_commit"]
        and projection_result["status"] == "inward_candidate_for_fresh_comparison"
        and projection_result["assessment"]["counts"]["proposed_excesses"] == 0
        and prior["delivery_commit"] == plan["delivery_commit"]
        and prior["eligibility"] == plan["eligibility"]
        and all(prior[k] == plan[k] for k in ("delivery_result", "initial_result", "controller_sha256")),
        "Changed predecessor or live scope",
    )
    previous = load(checked(ROOT, plan["delivery_result"]))
    divergence = load(checked(ROOT, plan["initial_result"]))
    review = verification(previous["independent"])
    require(
        previous["source_commit"] == divergence["source_commit"] == plan["delivery_commit"]
        and previous["all_six_verified"]
        and previous["owner"] == review
        and review["success"]
        and divergence["status"] == "exact_host_projection_distinct_contact_samples"
        and checked(ROOT, previous["contract"]) == parent.PLAN.resolve(),
        "Incomplete motion predecessor",
    )
    for k in ("first_reader", "independent"):
        verification(divergence[k])
    base = load(parent.PLAN)
    parent.validate_plan(base)
    sources = parent.fresh_packets(base, commit)
    packets = []
    for entry in sources:
        require(
            entry["name"] in NAMES
            and entry["validate_only"] is False
            and entry["source_commit"] == commit
            and entry["lateral_velocity_m_s"] == 0.001
            and len(entry["frames"]) == 8,
            "Predecessor motion inputs",
        )
        for arm in ARMS if entry["name"] == NAMES[0] else ARMS[::-1]:
            packets.append(
                dict(
                    entry,
                    cell_id=entry["cell_id"] + "_" + arm,
                    attempt_id=attempt,
                    arm=arm,
                    controller_sha256=plan["controller_sha256"],
                    seed=plan["seed"],
                    frequency=plan["frequency"],
                    input_only_controls=8,
                    feedback_schema="locolemotion_feedback_session_v3",
                    decisions=plan["route_steps" if route else "steps"],
                )
            )
    require([p["cell_id"] for p in packets] == list(keys()), "Incomplete or unordered feedback cases")
    return packets


def matches_gate(r):
    require(
        r["safety_controls"] == {k: n for k, _, n in GATES}
        and r["adapter_controls"] == keys()
        and r["zero_world_gate_passed"] is True
        and set(r["packets"]) == set(keys())
        and all(
            type(v) is str and len(v) == 64 and set(v) <= set("0123456789abcdef")
            for v in r["packets"].values()
        )
        and not r["physical_started"]
        and not r["started_cells"]
        and not r["observations"],
        "Incomplete gate",
    )


def inputs(plan, run, successor=None):
    archive_location(ARCHIVE)
    if successor is None:
        validate_plan(plan)
        component, field, path = COMPONENT, "feedback", PLAN
    else:
        successor.validate_plan(plan)
        component, field, path = successor.COMPONENT, successor.FIELD, successor.PLAN
    require(
        Path.cwd() == ROOT == Path(git("rev-parse", "--show-toplevel"))
        and git("config", "core.hooksPath") == ".githooks"
        and git("remote", "get-url", "origin") == "https://github.com/Slagathore/LoColemotion.git",
        "Unexpected checkout",
    )
    head = git("rev-parse", "HEAD")
    require(
        head == git("rev-parse", "origin/main") == git("ls-remote", "origin", "refs/heads/main").split()[0],
        "Route source drift",
    )
    if run:
        require(
            not git("status", "--short")
            and git("branch", "--show-current") == "main"
            and git("rev-parse", "HEAD^") == plan["source_parent_commit"]
            and checked(ROOT, load(component)[field]) == path.resolve(),
            "Route requires the original clean publication",
        )
    else:
        require(
            head == plan["source_parent_commit"]
            and git("branch", "--show-current").startswith("review/")
            and not git("diff", "--name-only")
            and not git("ls-files", "--others", "--exclude-standard"),
            "Stage the prospective sources before validation",
        )
    require(all(checked(ROOT, q) for q in plan["source_pins"]) and plan["source_pins"], "Input changed")
    require(
        not any(
            os.environ.get(k)
            for k in (
                "RUSTFLAGS",
                "CARGO_ENCODED_RUSTFLAGS",
                "RUSTC_WRAPPER",
                "RUSTC_WORKSPACE_WRAPPER",
                "RUSTC",
            )
        ),
        "Unexpected compiler override",
    )
    tools = {k: Path(shutil.which(k)) for k in plan["executables"]}
    require({k: sha(v) for k, v in tools.items()} == plan["executables"], "Tool image changed")
    for what in ("rustc", "cargo"):
        path = subprocess.check_output(["rustup", "which", what], cwd=ROOT).decode().strip()
        tools["resolved_" + what] = Path(path)
    tools["python"] = Path(sys.executable)
    tools["core"] = Path(os.environ["QUADRUPED_TEST_CORE"])
    tools["baseline"] = Path(os.environ["PORTABLE_BATCH_BASELINE_CORE"])
    require(
        {k: sha(v) for k, v in tools.items() if k not in plan["executables"]} == plan["runtime"],
        "Compiler, interpreter or core changed",
    )
    runtime = inherited(tools["core"], tools["baseline"])
    require(sha_bindings(runtime) == plan["binding_digest"], "Inherited qualification changed")
    if plan.get("schema_version") == "locolemotion_jolt_landing_design_v3":
        import creature_jolt_landing_contract as metered_drop
        require(successor is metered_drop and sha(tools["core"]) == plan["controller_sha256"], "Wrong Jolt drop compiler")
        tools["feedback"] = tools["core"]
    elif plan.get("schema_version") == "locolemotion_rapier_landing_design_v2":
        import creature_rapier_landing_contract as landing
        require(successor is landing and sha(tools["core"]) == plan["controller_sha256"], "Wrong drop compiler")
        tools["feedback"] = tools["core"]
    elif plan.get("schema_version") == "locolemotion_jolt_lean_design_v1":
        import creature_jolt_lean_contract as early
        require(successor is early, "Wrong early Jolt owner")
        tools["feedback"] = early.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_wave_ramp_design_v2":
        import creature_wave_ramp_contract as ramp
        require(successor is ramp, "Wrong restoration owner")
        tools["feedback"] = ramp.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_wave_tail_design_v1":
        import creature_wave_tail_contract as tail
        require(successor is tail, "Wrong wave tail owner")
        tools["feedback"] = tail.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_neutral_return_design_v4":
        import creature_neutral_return_contract as neutral
        require(successor is neutral, "Wrong neutral owner")
        tools["feedback"] = neutral.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_cycle_watch_design_v2":
        import creature_cycle_watch_contract as watch
        require(successor is watch, "Wrong cycle observer owner")
        tools["feedback"] = watch.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_reach_return_design_v1":
        import creature_reach_return_contract as reach
        require(successor is reach, "Wrong reach owner")
        tools["feedback"] = reach.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_plant_return_design_v1":
        import creature_plant_return_contract as plant
        require(successor is plant, "Wrong plant owner")
        tools["feedback"] = plant.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_timed_return_design_v1":
        import creature_timed_return_contract as timed
        require(successor is timed, "Wrong timing owner")
        tools["feedback"] = timed.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_lean_return_design_v1":
        import creature_lean_return_contract as lean
        require(successor is lean, "Wrong return owner")
        tools["feedback"] = lean.controller_image(plan)
    elif plan.get("schema_version") == "locolemotion_stride_transfer_design_v1":
        import creature_stride_transfer_contract as transfer
        require(successor is transfer, "Wrong stride transfer owner")
        tools["feedback"] = transfer.controller_image(plan)
    else:
        tools["feedback"] = controller_image(plan)
    return head, tools, runtime


def evidence_files(folder, receipt):
    rows = {q["path"]: q for q in receipt["artifacts"]}
    require(
        len(rows) == len(receipt["artifacts"])
        and set(rows)
        == {
            p.relative_to(folder).as_posix()
            for p in folder.rglob("*")
            if p.is_file() and p != folder / "receipt.json"
        },
        "Missing or extra owner files",
    )
    for path, ref in rows.items():
        checked(folder, dict(path=path, byte_length=ref["bytes"], sha256=ref["sha256"]))


def linked_route(plan, rev, review, successor=None):
    if successor is None:
        check_gate, roster, path = matches_gate, keys(), PLAN
        reader = D / "check_creature_feedback.py"
    else:
        check_gate, roster, path = successor.matches_gate, successor.keys(), successor.PLAN
        reader = successor.READER
    require(
        review
        and Path(review).name == review
        and review.startswith(plan["route"] + "-verification-")
        and len(review) == len(plan["route"] + "-verification-") + 32,
        "Provide a fresh feedback route review",
    )
    base = ARCHIVE.resolve()
    source = base / plan["route"]
    check = base / review
    require(
        source.resolve().parent == check.resolve().parent == base
        and source.resolve() == source
        and check.resolve() == check,
        "Crossed route evidence",
    )
    owner = load(source / "receipt.json")
    proof = load(check / "receipt.json")
    gate = load(source / "gate-receipt.json")
    claim = load(source / "consumed.json")
    check_gate(gate)
    require(
        proof["ok"] is True
        and proof["source_and_input_receipts_unchanged"] is True
        and proof["exit_code"] == proof["world_build_count"] == proof["solver_steps"] == 0
        and proof["input_receipts"] == {source.name: sha(source / "receipt.json")}
        and owner["ok"] is True
        and owner["source_runtime_unchanged"] is True
        and owner["route"] is True
        and owner["physical_started"] is True
        and owner["zero_world_gate_passed"] is True
        and owner["declaration_sha256"]
        == claim["declaration_sha256"]
        == gate["declaration_sha256"]
        == sha(path)
        and owner["source_commit"]
        == proof["source_commit"]
        == claim["source_commit"]
        == gate["source_commit"]
        == rev
        and owner["archive_relative_path"]
        == claim["attempt_id"]
        == gate["archive_relative_path"]
        == source.name
        and claim["gate_receipt_sha256"] == sha(source / "gate-receipt.json")
        and claim["packets"] == gate["packets"] == owner["packets"]
        and owner["started_cells"] == list(roster)
        and sorted(owner["claimed_worlds"]) == sorted("motion-" + k for k in roster)
        and owner["result"]["all_delivered"] is True
        and owner["result"]["observed_before_response"] is False,
        "Incomplete feedback route",
    )
    for name in ("invocation", "stdout", "stderr"):
        checked(check, proof[name])
    request = load(check / "invocation.json")
    require(
        request["program"] == reader.read_text(encoding="utf8")
        and request["executable_sha256"] == sha(Path(sys.executable))
        and request["additional_bindings"] == dict(attempt_id=source.name, route=True, plan=sha(path)),
        "Crossed feedback verifier",
    )
    data = load(check / "stdout.log")
    require(
        data["complete"] is True
        and data["route"] is True
        and data["success"] is True
        and data["source_commit"] == rev
        and data["archive_relative_path"] == source.name
        and data["worlds"] == len(roster)
        and data["controls"] == plan["route_steps"] * len(roster)
        and data["decision"] == owner["result"],
        "Unverified feedback route",
    )
    if getattr(successor, "ATTEMPT", None) == "locolemotion_jolt_landing_attempt_v3":
        import creature_jolt_landing_jobs
        creature_jolt_landing_jobs.recheck(data, review)
    if getattr(successor, "ATTEMPT", None) == "locolemotion_rapier_landing_attempt_v2":
        import creature_rapier_landing_jobs
        creature_rapier_landing_jobs.recheck(data, review)
    if getattr(successor, "ATTEMPT", None) == "locolemotion_jolt_lean_attempt_v1":
        import creature_jolt_lean_jobs
        creature_jolt_lean_jobs.recheck(data, review)
    elif getattr(successor, "ATTEMPT", None) == "locolemotion_wave_ramp_attempt_v2":
        import creature_wave_ramp_jobs
        creature_wave_ramp_jobs.recheck(data, review)
    elif getattr(successor, "ATTEMPT", None) == "locolemotion_wave_tail_attempt_v1":
        import creature_wave_tail_jobs
        creature_wave_tail_jobs.recheck(data, review)
    elif getattr(successor, "ATTEMPT", None) == "locolemotion_neutral_return_attempt_v4":
        import creature_neutral_return_jobs
        creature_neutral_return_jobs.recheck(data, review)
    elif getattr(successor, "ATTEMPT", None) in ("locolemotion_reach_return_attempt_v1",
                                             "locolemotion_cycle_watch_attempt_v2"):
        import creature_reach_return_jobs
        creature_reach_return_jobs.recheck(data, review)
    elif getattr(successor, "ATTEMPT", None) == "locolemotion_plant_return_attempt_v1":
        import creature_plant_return_jobs
        creature_plant_return_jobs.recheck(data, review)
    elif successor is not None and getattr(successor, "ATTEMPT", None) == "locolemotion_timed_return_attempt_v1":
        import creature_timed_return_jobs
        creature_timed_return_jobs.recheck(data, review)
    elif successor is not None and getattr(successor, "FIELD", None) == "lean_return":
        import creature_lean_return_jobs
        creature_lean_return_jobs.recheck(data, review)
    elif successor is not None and getattr(successor, "FIELD", None) == "stride_transfer":
        import creature_stride_transfer_jobs as replay_jobs

        replay_jobs.recheck(data, review)
    evidence_files(source, owner)
    return dict(
        source=source.name,
        owner_sha256=sha(source / "receipt.json"),
        verification=review,
        verification_sha256=sha(check / "receipt.json"),
    )
