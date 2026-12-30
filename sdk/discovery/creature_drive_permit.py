"""Bind the timing comparison to the published plan, device and pilot."""

import os
from pathlib import Path
import sys

import creature_cpu_trials as cpu
import creature_drive_delay as delay
import creature_drive_support as support
import creature_drive_release as release
import creature_drive_stagger as stagger
import creature_drive_easing as easing
import creature_inverted_gather as gather
import creature_compressed_gather as compression
import creature_rocking_drive as rocking
import creature_axial_drive as axial
import creature_braced_pitch as braced
import creature_leverage_pitch as leverage
import creature_reversal_pitch as reversal
import creature_point_permit as previous
from creature_archive_location import archive_location, RELOCATION
from creature_batch import require
from creature_point_permit import checked, runtime, identity, evidence_files
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, git, load
from run_contact_sequence_native_v2 import jobs

GATES = [
    *previous.GATES,
    ("storage", "test_creature_archive_location", 10),
    ("drive-timing", "test_creature_drive_delay", 53),
]


def select(attempt):
    if attempt in ("sdk2-drive-gather-route-v1", "sdk2-drive-gather-v1"):
        return gather
    if attempt in ("sdk2-drive-compression-route-v1", "sdk2-drive-compression-v1"):
        return compression
    if attempt in ("sdk2-drive-rocking-route-v1", "sdk2-drive-rocking-v1"):
        return rocking
    if attempt in ("sdk2-drive-axial-route-v1", "sdk2-drive-axial-v1"):
        return axial
    if attempt in ("sdk2-drive-braced-route-v1", "sdk2-drive-braced-v1"):
        return braced
    if attempt in ("sdk2-drive-leverage-route-v1", "sdk2-drive-leverage-v1"):
        return leverage
    if attempt in ("sdk2-drive-reversal-route-v2", "sdk2-drive-reversal-v2"):
        return reversal
    if attempt in cpu.ATTEMPTS:
        return cpu.ATTEMPTS[attempt]
    if attempt in ("sdk2-drive-delay-route-v1", "sdk2-drive-delay-v1"):
        return delay
    if attempt in ("sdk2-drive-easing-route-v1", "sdk2-drive-easing-v1"):
        return easing
    if attempt in ("sdk2-drive-stagger-route-v1", "sdk2-drive-stagger-v1"):
        return stagger
    if attempt in ("sdk2-drive-release-route-v1", "sdk2-drive-release-v1"):
        return release
    require(attempt in ("sdk2-drive-support-route-v1", "sdk2-drive-support-v1"), "Unknown drive trial")
    return support


def gates(study):
    if study is gather:
        return gates(easing) + [("inverted-gather", "test_creature_inverted_gather", 41), cpu.REPLAY_CONTROLS]
    if study is compression:
        return gates(gather) + [("compressed-gather", "test_creature_compressed_gather", 28)]
    if study is rocking:
        return gates(compression) + [("rocking-drive", "test_creature_rocking_drive", 29)]
    if study is axial:
        return gates(rocking) + [("axial-drive", "test_creature_axial_drive", 29)]
    if study is braced:
        return gates(axial) + [("braced-pitch", "test_creature_braced_pitch", 38)]
    if study is leverage:
        return gates(braced) + [("leverage-pitch", "test_creature_leverage_pitch", 30)]
    if study is reversal:
        return gates(leverage) + [("reversal-pitch", "test_creature_reversal_pitch", 40)]
    if study in cpu.TRIALS:
        return cpu.controls(study, gates(easing))
    require(study in (delay, support, release, stagger, easing), "Unknown drive program")
    checks = GATES + ([("drive-support", "test_creature_drive_support", 67)] if study in (support, release, stagger, easing) else [])
    if study in (release, stagger, easing):
        checks = checks + [("drive-release", "test_creature_drive_release", 54)]
    if study in (stagger, easing):
        checks.append(("drive-stagger", "test_creature_drive_stagger", 74))
    if study is easing:
        checks.append(("drive-easing", "test_creature_drive_easing", 38))
    return checks


def landing_review(data, result, name, rev):
    """Use the same pilot conditions before the first scored start and at audit."""
    from creature_command_packet import encode
    from creature_cpu_landing_grade import require_ready

    require(data["archive_relative_path"] == name and data["source_commit"] == rev
            and data["live"] is True and data["route"] is True and data["complete"] is True
            and data["route_binding"] is None and data["comparison"] is None
            and (data["worlds"], data["controls"], data["steps"]) == (16, 4224, 21120)
            and data["coverage"]["ready"] is True
            and all(encode(data[key]) == encode(result[key]) for key in ("coverage", "timing", "pairs")),
            "Unbound landing pilot review")
    require_ready(result)


def landing_claim(claim, gate, plan):
    """Verify the pilot link without replaying another world in each child."""
    import re
    from creature_command_packet import encode
    prior = claim["route_receipt"]
    require(encode(prior) == encode(gate["route_receipt"]), "Lost pilot authorization")
    if claim["route"]:
        require(prior is None, "A pilot cannot depend on its own proof")
    else:
        require(type(prior) is dict and set(prior) == {"source", "verification", "owner_sha256", "verification_sha256"}
                and prior["source"] == plan["route"]
                and re.fullmatch(re.escape(plan["route"]) + r"-verification-[a-f0-9]{32}", prior["verification"])
                and all(re.fullmatch(r"[a-f0-9]{64}", prior[k]) for k in ("owner_sha256", "verification_sha256")),
                "Wrong landing authorization")


def authorize(folder, attempt, worker):
    require(
        jobs.current_in_job() and folder.parent == archive_location(ARCHIVE) and folder.name == attempt,
        "Need contained worker or replay",
    )
    claim = load(folder / "consumed.json")
    study = select(attempt)
    plan = load(study.PLAN)
    role = "native" if worker else "reader"
    require(
        claim["attempt_id"] == attempt
        and claim["route"] is (attempt == plan["route"])
        and attempt in (plan["route"], plan["id"])
        and claim["gate_complete"] is True
        and claim["source_commit"] == os.environ["LOCO_POINT_COMMIT"]
        and claim["world_limit"] == total(claim["route"], study)[0]
        and sha(folder / "gate-receipt.json") == claim["gate_sha256"]
        and sha(study.PLAN) == claim["plan_sha256"]
        and sha(folder / "consumed.json") == os.environ["LOCO_POINT_CLAIM"]
        and role == os.environ["LOCO_POINT_ROLE"],
        "Unbound leaf",
    )
    gate = load(folder / "gate-receipt.json")
    gate_result(gate, claim["source_commit"], plan)
    if study is cpu.LANDING:
        landing_claim(claim, gate, plan)
    require(
        claim["ledger_scope"] == plan["ledger_scope"]
        and claim["core_sha256"] == plan["core_sha256"]
        and claim["runtime_sha256"] == plan["runtime_sha256"]
        and claim["physical_acceptance_authority"] is False
        and claim["training_data_authority"] is False
        and claim["release_authority"] is False
        and (claim["route"] or claim["route_receipt"]["source"] == plan["route"]),
        "Claim drift",
    )
    return claim


def validate_design(p):
    study = select(p["id"])
    if study in cpu.TRIALS:
        return cpu.validate_plan(p, study, gates(study))
    name = "support" if study is support else "delay"
    schema = "locolemotion_drive_support_v1" if study is support else "locolemotion_drive_timing_v1"
    if study is release:
        name, schema = "release", "locolemotion_drive_release_v1"
    if study is stagger:
        name, schema = "stagger", "locolemotion_drive_stagger_v1"
    if study is easing:
        name, schema = "easing", "locolemotion_drive_easing_v1"
    if study is gather:
        name, schema = "gather", "locolemotion_inverted_gather_v1"
    if study is compression:
        name, schema = "compression", "locolemotion_compressed_gather_v1"
    if study is rocking:
        name, schema = "rocking", "locolemotion_rocking_drive_v1"
    if study is axial:
        name, schema = "axial", "locolemotion_axial_drive_v1"
    if study is braced:
        name, schema = "braced", "locolemotion_braced_pitch_v1"
    if study is leverage:
        name, schema = "leverage", "locolemotion_leverage_pitch_v1"
    if study is reversal:
        name, schema = "reversal", "locolemotion_reversal_pitch_v2"
    version = "v2" if study is reversal else "v1"
    tests = gates(study)
    require(
        type(p) is dict
        and p["schema_version"] == schema
        and p["id"] == f"sdk2-drive-{name}-{version}"
        and p["route"] == f"sdk2-drive-{name}-route-{version}"
        and p["bodies"] == list(study.BODIES)
        and p["route_body"] == 2
        and p["signs"] == list(study.SIGNS)
        and p["anchors"] == list(study.ANCHORS)
        and p["seed"] == study.SEED == 1061228
        and p["steps"] == study.STEPS == 480
        and p["drive"] == study.original.ACTIVE == 336
        and p["brake"] == study.original.BRAKE == 24
        and p["stance"] == 120
        and p["worlds"] == total(False, study)[0]
        and p["route_worlds"] == total(True, study)[0]
        and p["reader_parts"] == (4 if study in (gather, compression, rocking, axial, braced, leverage, reversal) else 2)
        and p["serial_pilot_required"] is True
        and p["design"]
        == dict(
            path=study.DESIGN.relative_to(ROOT).as_posix(),
            sha256=study.DESIGN_SHA,
            byte_length=study.DESIGN.stat().st_size,
        )
        and p["experiment"] == study.design()
        and p["ledger_scope"] == study.design()["ledger_scope"]
        and p["solver_hz"] == 600
        and p["decision_hz"] == 120
        and p["substeps"] == 5
        and p["maximum_bytes"] == 268435456
        and p["storage_min_gib"] == 30
        and p["worker_wall_seconds"] == p["reader_wall_seconds"] == 3600
        and p["gates"] == [list(g) for g in tests]
        and len({g[0] for g in tests}) == len(tests)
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
        "Drive timing trial changed",
    )
    require(
        p["ledger_scope"]
        == dict(
            subsystem="discovery",
            engine_scope="mujoco_cpu",
            authority_mode="development_discovery",
            question_class="finite decision",
        ),
        "Unexpected timing authority",
    )


def verify_inputs(plan, live):
    validate_design(plan)
    study = select(plan["id"])
    component, entry = {cpu.SEEK: ("v14", "cpu_seek_duration"), cpu.ARRIVAL: ("v14", "cpu_arrival"),
                        easing: ("v13", "drive_easing"), stagger: ("v12", "drive_stagger"),
                        gather: ("v14", "inverted_gather"),
                        compression: ("v16", "compressed_gather"),
                        rocking: ("v17", "rocking_drive"),
                        axial: ("v18", "axial_drive"),
                        braced: ("v21", "braced_pitch"),
                        leverage: ("v24", "leverage_pitch"),
                        reversal: ("v27", "reversal_pitch"),
                        cpu.TURN: ("v14", "cpu_prepared_release"),
                        cpu.STOP: ("v16", "cpu_stopping"),
                        cpu.FOLD: ("v17", "cpu_fold"),
                        cpu.SIDE: ("v18", "cpu_side"),
                        cpu.IMPACT: ("v37", "cpu_impact"),
                        cpu.LANDING: ("v64", "cpu_landing"),
                        release: ("v11", "drive_release"), support: ("v10", "drive_support"),
                        delay: ("v9", "drive_delay")}[study]
    bundle = D / f"creature_comparison_component_{component}.json"
    archive_location(ARCHIVE)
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
            and checked(ROOT, load(bundle)[entry]) == study.PLAN.resolve(),
            "Live drive timing run requires clean publication",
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
                "run_creature_drive_delay.py",
                "creature_drive_permit.py",
                "creature_drive_history.py",
                "creature_drive_delay.py",
                "creature_archive_location.py",
                "test_creature_archive_location.py",
                "test_creature_drive_delay.py",
                "check_creature_drive_delay.py",
                "creature_drive_readback.py",
                study.DESIGN.name,
                "test_creature_control_points.py",
                "test_creature_point_history.py",
                "check_creature_point_history.py",
                "creature_cpu_point_replay_result_v1.json",
            )
        }
        <= paths
        and all(q["path"] in paths for q in plan["experiment"]["antecedents"])
        and RELOCATION.relative_to(ROOT).as_posix() in paths,
        "Missing or crossed controller bindings",
    )
    if study in (support, release, stagger, easing, gather, compression, rocking, axial, braced, leverage, reversal):
        require(
            all("sdk/discovery/" + f in paths for f in (
                "creature_drive_support.py", "test_creature_drive_support.py",
                "creature_support_readback.py", "run_creature_drive_support.py",
                "check_creature_drive_support.py", delay.DESIGN.name,
            )),
            "Missing support source or original timing design",
        )
    if study in (release, stagger, easing, gather, compression, rocking, axial, braced, leverage, reversal):
        require(
            all("sdk/discovery/" + f in paths for f in (
                "creature_drive_release.py", "test_creature_drive_release.py",
                "creature_release_readback.py", "run_creature_drive_release.py",
                "check_creature_drive_release.py", support.DESIGN.name,
            )),
            "Missing joint release comparison sources",
        )
    if study in (stagger, easing, gather, compression, rocking, axial, braced, leverage, reversal):
        require(
            all("sdk/discovery/" + f in paths for f in (
                "creature_drive_stagger.py", "test_creature_drive_stagger.py",
                "creature_stagger_readback.py", "run_creature_drive_stagger.py",
                "check_creature_drive_stagger.py", release.DESIGN.name,
            )),
            "Missing catch comparison sources",
        )
    if study in (easing, gather, compression, rocking, axial, braced, leverage, reversal):
        require(
            all("sdk/discovery/" + f in paths for f in (
                "creature_catch_curve.py", "creature_drive_easing.py", "test_creature_drive_easing.py",
                "creature_easing_readback.py", "run_creature_drive_easing.py",
                "check_creature_drive_easing.py", stagger.DESIGN.name,
            )),
            "Missing catch easing sources",
        )
    if study in (gather, compression, rocking, axial, braced, leverage, reversal):
        require(
            all("sdk/discovery/" + f in paths for f in (
                "creature_inverted_gather.py", "creature_gather_evidence.py", "test_creature_inverted_gather.py",
                "creature_gather_readback.py", "run_creature_inverted_gather.py", "test_creature_replay_roles.py",
                "check_creature_inverted_gather.py", easing.DESIGN.name,
            )),
            "Missing inverted gather sources",
        )
    if study in (compression, rocking, axial, braced, leverage, reversal):
        expect = ("creature_compressed_gather.py", "creature_compressed_evidence.py", "creature_compressed_readback.py",
                  "run_creature_compressed_gather.py", "check_creature_compressed_gather.py",
                  "test_creature_compressed_gather.py", gather.DESIGN.name, gather.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in expect), "Missing compressed gather source")
    if study in (rocking, axial, braced, leverage, reversal):
        extra = ("creature_rocking_drive.py", "creature_rocking_evidence.py", "creature_rocking_readback.py",
                 "run_creature_rocking_drive.py", "check_creature_rocking_drive.py",
                 "test_creature_rocking_drive.py", compression.DESIGN.name, compression.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in extra), "Missing rocking drive source")
    if study in (axial, braced, leverage, reversal):
        needed = ("creature_axial_drive.py", "creature_axial_evidence.py", "creature_axial_readback.py",
                  "run_creature_axial_drive.py", "check_creature_axial_drive.py",
                  "test_creature_axial_drive.py", rocking.DESIGN.name, rocking.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in needed), "Missing axial drive source")
    if study in (braced, leverage, reversal):
        needed = ("creature_braced_pitch.py", "creature_braced_evidence.py", "creature_braced_readback.py",
                  "run_creature_braced_pitch.py", "check_creature_braced_pitch.py",
                  "test_creature_braced_pitch.py", axial.DESIGN.name, axial.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in needed)
                and all(p["path"] in paths for p in study.design()["antecedents"]), "Missing placement sources")
    if study in (leverage, reversal):
        needed = ("creature_leverage_pitch.py", "creature_leverage_readback.py",
                  "run_creature_leverage_pitch.py", "check_creature_leverage_pitch.py",
                  "test_creature_leverage_pitch.py", braced.DESIGN.name, braced.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in needed), "Missing leverage sources")
    if study is reversal:
        needed = ("creature_reversal_pitch.py", "creature_reversal_readback.py",
                  "run_creature_reversal_pitch.py", "check_creature_reversal_pitch.py",
                  "test_creature_reversal_pitch.py", "check_creature_point_history.py",
                  "creature_reversal_pitch_v1.json", "creature_reversal_pitch_design_v1.json",
                  "creature_reversal_pitch_result_v1.json", "creature_reversal_reset_review_result_v1.json",
                  leverage.DESIGN.name, leverage.PLAN.name)
        require(all("sdk/discovery/" + f in paths for f in needed), "Missing reversal sources")
    if study in cpu.TRIALS:
        require(cpu.bound_sources(study) <= paths, "Missing CPU comparison sources")
    replay = load(D / "creature_cpu_point_replay_result_v1.json")
    require(
        replay["status"] == "archive_only_parallel_candidate_for_trial"
        and replay["world_build_count"] == replay["solver_steps"] == 0,
        "Missing timing evidence",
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
    study = select(plan["id"])
    require(
        gate["source_commit"] == stamp
        and gate["plan_sha256"] == sha(study.PLAN)
        and gate["safety_controls"] == {name: n for name, _, n in gates(study)}
        and gate["zero_world_gate_passed"] is True
        and not gate["physical_started"]
        and gate["preflight"]["worlds"] == gate["preflight"]["solver_steps"] == 0
        and gate["preflight"]["profiles"] == 90
        and gate["preflight"]["anchors"] == 50
        and gate["preflight"]["timings"] == sum(total(x, study)[0] for x in (True, False))
        and len(gate["preflight"]["timing_sha256"]) == 64
        and gate["runtime_sha256"] == plan["runtime_sha256"]
        and gate["source_runtime_unchanged"] is True
        and not gate["model_trained"]
        and not gate["physical_acceptance_authority"]
        and not gate["training_data_authority"]
        and not gate["release_authority"],
        "Incomplete point gate",
    )
    if study in cpu.TRIALS or study in (gather, compression, rocking, axial, braced, leverage, reversal):
        expected = []
        for route in (True, False):
            cells = [row["declaration"]["cell_id"] for row in study.schedule(route)]
            count = total(route, study)[0]
            require(len(cells) == len(set(cells)) == count, "Duplicate or incomplete replay rehearsal")
            width = 4 if study in (gather, compression, rocking, axial, braced, leverage, reversal, cpu.TURN, cpu.FOLD, cpu.SIDE) else 2
            sizes = [len(cells[slot::width]) for slot in range(width)]
            expected.append(dict(attempt=plan["route" if route else "id"], sizes=sizes, cells=cells))
        require(identity(gate["preflight"]["replay_roles"]) == identity(expected), "Missing split rehearsal")


def total(route, study=delay):
    if study in cpu.TRIALS:
        return study.total(route)
    if study is compression:
        require(type(route) is bool, "Compressed gather role")
        return (27, 8802, 44010) if route else (104, 49920, 249600)
    if study is rocking:
        require(type(route) is bool, "Rocking role")
        return (41, 14598, 72990) if route else (128, 61440, 307200)
    if study is axial:
        require(type(route) is bool, "Axial role")
        return (59, 22314, 111570) if route else (160, 76800, 384000)
    if study is braced:
        require(type(route) is bool, "Braced placement role")
        return (18, 7716, 38580) if route else (32, 15360, 76800)
    if study is leverage:
        require(type(route) is bool, "Leverage placement role")
        return (26, 11556, 57780) if route else (48, 23040, 115200)
    if study is reversal:
        require(type(route) is bool, "Opening reversal role")
        return (34, 15396, 76980) if route else (64, 30720, 153600)
    if study is gather:
        require(type(route) is bool, "Gather role")
        return (17, 4926, 24630) if route else (80, 38400, 192000)
    require(type(route) is bool and study in (delay, support, release, stagger, easing), "Unknown drive totals")
    if study in (support, release, stagger, easing):
        return (17, 4926, 24630) if route else (104, 49920, 249600)
    return (13, 3006, 15030) if route else (72, 34560, 172800)


def check_result(result, route, study=delay):
    require(
        result["ok"] is True
        and result["decisions"]["route"] is route
        and result["decisions"]["design_sha256"] == study.DESIGN_SHA
        and (result["cells"], result["controls"], result["steps"]) == total(route, study)
        and result["reader_worlds"] == result["reader_steps"] == 0
        and result["physical_acceptance_authority"] is False
        and result["release_authority"] is False
        and result["training_data_authority"] is False,
        "Incomplete point reconstruction",
    )
    if study in cpu.TRIALS:
        from creature_cpu_decisions import check_result as check_cpu
        return check_cpu(result, route, study)
    if route:
        require(
            result["coverage"]["complete"] is True
            and result["comparison"] is None
            and len(result["pairs"]) == (16 if study is reversal else 12 if study is leverage else 8 if study is braced
                                         else 18 if study is axial else 10 if study is rocking else 4 if study is compression else 2)
            and result["coverage"]
            == study.coverage(
                result["decisions"]["reports"], result["details"], result["timing"], result["pairs"]
            )
            and all(p["grade_equal"] and not p["first"] for p in result["pairs"]),
            "Unverified route",
        )
    else:
        require(
            result["coverage"] is None
            and not result["pairs"]
            and result["comparison"] == study.outcome(result["decisions"], result["timing"]),
            "Drive comparison mismatch",
        )


def linked_route(plan, rev, review):
    study = select(plan["id"])
    checker = "check_" + study.__name__ + ".py"
    # A separate full regrade is mandatory. The owner, gate, worker, first
    # replay and independent receipt must all refer to this exact revision.
    require(
        review
        and Path(review).name == review
        and review.startswith(plan["route"] + "-verification-")
        and len(review) == len(plan["route"] + "-verification-") + 32,
        "Provide a fresh route review",
    )
    base = archive_location(ARCHIVE)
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
    check_result(result, True, study)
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
        and original["plan_sha256"] == sha(study.PLAN)
        and original["source_commit"] == proof["source_commit"] == claim["source_commit"] == rev
        and original["archive_relative_path"] == claim["attempt_id"] == source.name
        and claim["gate_sha256"] == sha(source / "gate-receipt.json")
        and original["claim_sha256"] == sha(source / "consumed.json")
        and original["reader_sha256"] == sha(source / "reader" / "result.json")
        and original["claimed_worlds"] == total(True, study)[0]
        and sha(source / "reader-serial/result.json") == original["reader_sha256"]
        and original["replay"]["serial_agreement"] is True,
        "Unbound point proof or incomplete route",
    )
    for role in ("invocation", "stderr", "stdout"):
        checked(check, proof[role])
    invocation = load(check / proof["invocation"]["path"])
    require(
        invocation["program"] == (D / checker).read_text(encoding="utf8")
        and invocation["additional_bindings"] == dict(attempt_id=source.name, route=True, plan=sha(study.PLAN))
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
        and data["timing"] == result["timing"]
        and data["replay"] == original["replay"]
        and (data["worlds"], data["controls"], data["steps"]) == total(True, study),
        "Independent route review mismatch",
    )
    if study is cpu.LANDING:
        import re
        from creature_command_packet import encode

        require(re.fullmatch(re.escape(source.name) + r"-verification-[a-f0-9]{32}", review)
                and proof["archive_relative_path"] == review
                and proof["stdout"]["path"] == "stdout.log" and proof["stderr"]["path"] == "stderr.log"
                and proof["invocation"]["path"] == "invocation.json"
                and original["route_receipt"] is gate["route_receipt"] is claim["route_receipt"] is None
                and invocation["source_commit"] == rev and invocation["input_receipts"] == proof["input_receipts"]
                and encode(invocation["additional_bindings"]) == encode(dict(attempt_id=source.name, route=True,
                                                                           plan=sha(study.PLAN))),
                "Unbound landing review files")
        landing_review(data, result, source.name, rev)
    evidence_files(source, original)
    return dict(
        source=source.name,
        owner_sha256=sha(source / "receipt.json"),
        verification=review,
        verification_sha256=sha(check / "receipt.json"),
    )


def exercise_gate(study=delay):
    # A synthetic observation may cross the public controller boundary.
    # Forbid physics in this process even if a constructor is introduced later.
    import contextlib
    import unittest.mock
    import mujoco as mj
    from types import SimpleNamespace
    import test_creature_restoring_search as controls
    from creature_batch import bridge

    require(jobs.current_in_job() and os.environ["LOCO_POINT_ROLE"] == "probe", "Point probe ownership")
    prior = previous.exercise_gate()
    with contextlib.ExitStack() as stack:
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            stack.enter_context(
                unittest.mock.patch.object(mj, name, side_effect=AssertionError("Physics in synthetic gate"))
            )
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        fake = SimpleNamespace(template=controls._fixture(core)["provider_request"]["state"])
        if study in cpu.TRIALS or study in (gather, compression, rocking, axial, braced, leverage, reversal):
            from creature_drive_history import rehearse
            prior = dict(prior, replay_roles=rehearse(study, load(study.PLAN)))
        if study in cpu.TRIALS:
            return dict(prior, **cpu.exercise(study, core, fake, controls.RestoringTrajectoryControls.inputs))
        runs = []

        def try_role(row):
            policy = study.original.Policy(core, row)
            try:
                s = study.original.initial(policy.creature, row)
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

        for route in (True, False):
            for spec in study.schedule(route):
                try_role(spec)
        require(len(runs) == sum(total(x, study)[0] for x in (True, False)), "Incomplete first controls")
        return dict(prior, timings=len(runs), timing_sha256=identity(runs))
