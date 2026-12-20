"""Execution identities and guard checks for one finite CPU development comparison."""

import hashlib
import json
import os
from pathlib import Path
import sys

import creature_control_points as study
from creature_batch import require
from creature_control_points import PLAN
from run_cpu_motor_challenge import GATES as INHERITED
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, git, load
from run_gpu_motor_effectiveness import bindings as inherited
from run_contact_sequence_native_v2 import jobs

COMPONENT = D / "creature_comparison_component_v8.json"
GATES = [(n, f.removesuffix(".py"), count) for n, f, count in INHERITED] + [
    ("provider", "adaptation_provider.test_conformance", 2),
    ("containment", "test_showcase.Construction.test_real_job_owner_reaps_leaf_and_descendant", 1),
    ("lifecycle", "test_contained_stage_owner_v2", 17),
    ("controller", "test_creature_batch", 14),
    ("creature-native", "test_creature_native", 22),
    ("righting", "test_creature_righting", 12),
    ("sequence", "test_creature_righting_sequence", 9),
    ("trajectory", "test_creature_trajectory_search", 6),
    ("contact-reactions", "test_creature_contact_reactions", 8),
    ("coupled", "test_coupled_contact_response", 14),
    ("mechanics", "test_actuation_recovery_mechanics", 25),
    ("coupled-check", "test_check_coupled_contact_response", 6),
    ("actuator-response", "test_coupled_actuator_response", 13),
    ("probe", "test_creature_response_actuator", 3),
    ("search", "test_creature_response_search", 15),
    ("braking", "test_creature_joint_braking", 10),
    ("constraints", "test_creature_response_constraints", 22),
    ("restoring", "test_creature_restoring_search", 24),
    ("selector", "test_creature_restoring_selector", 18),
    ("point-search", "test_creature_control_points", 28),
    ("point-ledger", "test_creature_point_history", 49),
]


def checked(base, pin):
    path = (base / pin["path"]).resolve(strict=True)
    require(
        path.is_relative_to(base.resolve())
        and path.is_file()
        and pin
        == dict(
            path=path.relative_to(base.resolve()).as_posix(),
            sha256=sha(path),
            byte_length=path.stat().st_size,
        ),
        "Control-point pin mismatch",
    )
    return path


def runtime():
    core = Path(os.environ["QUADRUPED_TEST_CORE"])
    base = Path(os.environ["PORTABLE_BATCH_BASELINE_CORE"])
    return dict(
        inherited=inherited(core, base),
        core=sha(core),
        baseline=sha(base),
        interpreter=sha(Path(sys.executable)),
    )


def authorize(folder, attempt, worker):
    require(
        jobs.current_in_job() and folder.parent.resolve() == ARCHIVE.resolve() and folder.name == attempt,
        "Need contained search or replay",
    )
    claim = load(folder / "consumed.json")
    plan = load(PLAN)
    role = "native" if worker else "reader"
    require(
        claim["attempt_id"] == attempt
        and claim["route"] is (attempt == plan["route"])
        and attempt in (plan["route"], plan["id"])
        and claim["gate_complete"] is True
        and claim["source_commit"] == os.environ["LOCO_POINT_COMMIT"]
        and claim["world_limit"] == (19 if claim["route"] else 136)
        and sha(folder / "gate-receipt.json") == claim["gate_sha256"]
        and sha(PLAN) == claim["plan_sha256"]
        and sha(folder / "consumed.json") == os.environ["LOCO_POINT_CLAIM"]
        and role == os.environ["LOCO_POINT_ROLE"],
        "Unbound leaf",
    )
    gate_result(load(folder / "gate-receipt.json"), claim["source_commit"], plan)
    require(
        claim["ledger_scope"] == plan["ledger_scope"]
        and claim["core_sha256"] == plan["core_sha256"]
        and claim["runtime_sha256"] == plan["runtime_sha256"]
        and claim["physical_acceptance_authority"] is False
        and (claim["route"] or claim["route_receipt"]["source"] == plan["route"]),
        "Claim drift",
    )
    return claim


def validate_design(p):
    require(
        type(p) is dict
        and p["schema_version"] == "locolemotion_control_point_comparison_v1"
        and p["id"] == "sdk2-control-points-v1"
        and p["route"] == "sdk2-control-points-route-v1"
        and p["bodies"] == list(study.BODIES)
        and p["route_body"] == 2
        and p["signs"] == list(study.SIGNS)
        and p["anchors"] == list(study.ANCHORS)
        and p["seed"] == study.SEED == 1061228
        and p["steps"] == study.STEPS == 480
        and p["drive"] == study.ACTIVE == 336
        and p["brake"] == study.BRAKE == 24
        and p["stance"] == 120
        and p["worlds"] == 136
        and p["route_worlds"] == 19
        and p["solver_hz"] == 600
        and p["decision_hz"] == 120
        and p["substeps"] == 5
        and p["maximum_bytes"] == 268435456
        and p["storage_min_gib"] == 30
        and p["worker_wall_seconds"] == p["reader_wall_seconds"] == 3600
        and p["gates"] == [list(g) for g in GATES]
        and len({g[0] for g in GATES}) == len(GATES)
        and all(
            p[k] is False
            for k in (
                "training_data_authority",
                "physical_acceptance_authority",
                "qualification_authority",
                "release_authority",
                "equivalence_authority",
                "challenge_evaluated",
            )
        ),
        "Control point trial changed",
    )
    require(
        p["ledger_scope"]
        == dict(
            subsystem="discovery",
            engine_scope="mujoco_cpu",
            authority_mode="development_discovery",
            question_class="development",
        ),
        "Unexpected point authority",
    )


def identity(v):
    return hashlib.sha256(
        json.dumps(v, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def verify_inputs(plan, live):
    validate_design(plan)
    rev = git("rev-parse", "HEAD")
    require(
        git("rev-parse", "--show-toplevel") == ROOT.as_posix()
        and git("remote", "get-url", "origin") == "https://github.com/Slagathore/LoColemotion.git"
        and git("config", "core.hooksPath") == ".githooks"
        and rev == git("rev-parse", "origin/main")
        and git("ls-remote", "origin", "refs/heads/main").split()[0] == rev,
        "Point comparison source drift",
    )
    if live:
        require(
            not git("status", "--short")
            and git("branch", "--show-current") == "main"
            and git("rev-parse", "HEAD^") == plan["source_parent_commit"]
            and checked(ROOT, load(COMPONENT)["control_points"]) == PLAN.resolve(),
            "Live point run requires clean publication",
        )
    else:
        require(
            git("branch", "--show-current").startswith("review/")
            and rev == plan["source_parent_commit"]
            and not git("diff", "--name-only")
            and not git("ls-files", "--others", "--exclude-standard"),
            "Unstaged trial or wrong review base",
        )
    paths = {ref["path"] for ref in plan["source_pins"]}
    require(
        len(paths) == len(plan["source_pins"])
        and all(checked(ROOT, q) for q in plan["source_pins"])
        and {
            "sdk/discovery/" + name
            for name in (
                "creature_control_points.py",
                "creature_point_permit.py",
                "creature_point_native.py",
                "creature_point_history.py",
                "run_creature_control_points.py",
                "test_creature_control_points.py",
                "test_creature_point_history.py",
                "check_creature_point_history.py",
                plan["antecedent"],
                plan["exposure"],
            )
        }
        <= paths,
        "Missing or crossed controller bindings",
    )
    binding = runtime()
    require(
        identity(binding) == plan["runtime_sha256"]
        and binding["core"] == plan["core_sha256"]
        and binding["baseline"] == plan["baseline_sha256"]
        and binding["core"] != binding["baseline"],
        "Point runtime changed",
    )
    return rev, binding


def gate_result(gate, stamp, plan):
    require(
        gate["source_commit"] == stamp
        and gate["plan_sha256"] == sha(PLAN)
        and gate["safety_controls"] == {name: n for name, _, n in GATES}
        and gate["zero_world_gate_passed"] is True
        and not gate["physical_started"]
        and gate["preflight"]["worlds"] == gate["preflight"]["solver_steps"] == 0
        and gate["preflight"]["profiles"] == 90
        and gate["preflight"]["anchors"] == 50
        and gate["runtime_sha256"] == plan["runtime_sha256"]
        and gate["source_runtime_unchanged"] is True
        and not gate["model_trained"]
        and not gate["physical_acceptance_authority"]
        and not gate["training_data_authority"]
        and not gate["release_authority"],
        "Incomplete point gate",
    )


def total(route):
    return (19, 5886, 29430) if route else (136, 65280, 326400)


def check_result(result, route):
    require(
        result["ok"]
        and (result["cells"], result["controls"], result["steps"]) == total(route)
        and result["reader_worlds"] == result["reader_steps"] == 0
        and result["physical_acceptance_authority"] is False
        and result["release_authority"] is False
        and result["training_data_authority"] is False,
        "Incomplete point reconstruction",
    )
    if route:
        require(
            result["coverage"]["complete"] is True
            and result["comparison"] is None
            and len(result["pairs"]) >= 2
            and all(p["grade_equal"] and not p["first"] for p in result["pairs"]),
            "Unverified route",
        )
    else:
        require(
            result["coverage"] is None
            and result["comparison"]
            == study.outcome(
                result["decisions"], all(p["grade_equal"] and not p["first"] for p in result["pairs"])
            ),
            "Teacher decision mismatch",
        )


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


def linked_route(plan, rev, review):
    # A separate full regrade is mandatory. The owner, gate, worker, first
    # replay and independent receipt must all refer to this exact revision.
    require(
        review
        and Path(review).name == review
        and review.startswith(plan["route"] + "-verification-")
        and len(review) == len(plan["route"] + "-verification-") + 32,
        "Provide a fresh route review",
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
    original = load(source / "receipt.json")
    proof = load(check / "receipt.json")
    gate = load(source / "gate-receipt.json")
    claim = load(source / "consumed.json")
    result = load(source / "reader" / "result.json")
    gate_result(gate, rev, plan)
    check_result(result, True)
    require(
        proof["ok"] is True
        and proof["source_and_input_receipts_unchanged"] is True
        and proof["exit_code"] == proof["world_build_count"] == proof["solver_steps"] == 0
        and proof["input_receipts"] == {source.name: sha(source / "receipt.json")}
        and original["ok"] is True
        and original["source_runtime_unchanged"] is True
        and original["route"] is True
        and original["physical_started"] is True
        and original["zero_world_gate_passed"] is True
        and original["plan_sha256"] == sha(PLAN)
        and original["source_commit"] == proof["source_commit"] == claim["source_commit"] == rev
        and original["archive_relative_path"] == claim["attempt_id"] == source.name
        and claim["gate_sha256"] == sha(source / "gate-receipt.json")
        and original["claim_sha256"] == sha(source / "consumed.json")
        and original["reader_sha256"] == sha(source / "reader" / "result.json")
        and original["claimed_worlds"] == 19,
        "Unbound point proof or incomplete route",
    )
    for role in ("invocation", "stderr", "stdout"):
        checked(check, proof[role])
    invocation = load(check / proof["invocation"]["path"])
    require(
        invocation["program"] == (D / "check_creature_point_history.py").read_text(encoding="utf8")
        and invocation["additional_bindings"] == dict(attempt_id=source.name, route=True, plan=sha(PLAN))
        and invocation["executable_sha256"] == sha(Path(sys.executable)),
        "Unrecognized independent reader",
    )
    data = load(check / proof["stdout"]["path"])
    require(
        data["source_commit"] == rev
        and data["reader_sha256"] == original["reader_sha256"]
        and data["archive_relative_path"] == source.name
        and data["complete"] is True
        and data["route"] is True
        and data["coverage"] == result["coverage"]
        and (data["worlds"], data["controls"], data["steps"]) == total(True),
        "Independent route review mismatch",
    )
    evidence_files(source, original)
    return dict(
        source=source.name,
        owner_sha256=sha(source / "receipt.json"),
        verification=review,
        verification_sha256=sha(check / "receipt.json"),
    )


def exercise_gate():
    # A synthetic observation may cross the public controller boundary.
    # Forbid physics in this process even if a constructor is introduced later.
    import contextlib
    import unittest.mock
    import mujoco as mj
    from types import SimpleNamespace
    import test_creature_restoring_search as controls
    from creature_batch import bridge

    require(jobs.current_in_job() and os.environ["LOCO_POINT_ROLE"] == "probe", "Point probe ownership")
    with contextlib.ExitStack() as stack:
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            stack.enter_context(
                unittest.mock.patch.object(
                    mj, name, side_effect=AssertionError("Physics in synthetic gate")
                )
            )
        exposure = study.records()
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        fake = SimpleNamespace(template=controls._fixture(core)["provider_request"]["state"])
        runs = []

        def try_role(row):
            policy = study.Policy(core, row)
            try:
                s = study.initial(policy.creature, row)
                obs, details = controls.RestoringTrajectoryControls.inputs(fake, policy.controller)
                command = policy.step(obs, details)
                require(
                    policy.tick == 1
                    and len(s) == 15
                    and len(command["command"]["native_targets"]) == 8
                    and command["skill"] == "active",
                    "Point request rejected",
                )
                runs.append(identity([row, s, command]))
            finally:
                policy.close()

        for body in (*study.BODIES, 2):
            basic = study.neighborhood(body, 0, study.NOMINAL)
            for base in basic:
                for i, knots in enumerate(study.neighborhood(body, 1, base)):
                    for sign in study.SIGNS:
                        try_role(study.role(body, "teacher", sign, exposure, cycle=1, index=i, knots=knots))
        require(len(runs) == 90, "Incomplete profiles")
        for body in (*study.BODIES, 2):
            for label in study.ANCHORS:
                for sign in study.SIGNS:
                    try_role(study.role(body, label, sign, exposure))
        require(len(runs) == 140, "Incomplete anchors")
        return dict(profiles=90, anchors=50, synthetic_sha256=identity(runs), worlds=0, solver_steps=0)
