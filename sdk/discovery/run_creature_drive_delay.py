"""Single-use drive timing comparison with disjoint post-worker readers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import shutil
import sys
import time
import uuid

from creature_batch import require
from creature_archive_location import archive_location
import creature_drive_history as replay
from creature_point_history import read
import creature_drive_permit as guard
from creature_drive_permit import D, ARCHIVE, sha, jobs, load
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import invoke, validate_cleanup
from run_creature_host_caps import marker
from run_creature_native import inventory
from run_residual_native import verify_tests


def python_controls(folder, record, run, study):
    # Carry the original CPU development controls forward, including the
    # inherited baseline image for the first three suites.
    core = os.environ["QUADRUPED_TEST_CORE"]
    baseline = os.environ["PORTABLE_BATCH_BASELINE_CORE"]
    for index, (name, module, count) in enumerate(guard.gates(study)):
        artifacts = folder / (name + "-artifacts")
        artifacts.mkdir()
        lib = baseline if index < 3 else core
        env = dict(
            PYTHONPATH=os.environ["PYTHONPATH"],
            EXPLORER_TEST_OUTPUT=str(artifacts),
            QUADRUPED_TEST_CORE=lib,
            SPORESPORE_LOCOMOTION_LIBRARY=lib,
            PORTABLE_BATCH_BASELINE_CORE=baseline,
        )
        target = run(name + "-gate", [sys.executable, "-B", "-m", "unittest", "-v", module], 900, env)
        verify_tests(target, count)
        record["safety_controls"][name] = count


def remaining(deadline):
    seconds = deadline - time.monotonic()
    require(seconds > 0, "Aggregate reader deadline")
    return seconds


def read_history(folder, record, plan, claim, core, env):
    # The native worker has exited. Children only consume the retained histories.
    start = time.monotonic()
    limit = start + plan["reader_wall_seconds"]
    stats = record["replay"] = dict(serial_agreement=None, wall_s={}, parts=[])
    width = replay.reader_count(claim["attempt_id"])
    require(width == plan["reader_parts"] and width in (2, 4), "Unregistered reader count")
    names = tuple(f"reader-part-{slot}" for slot in range(width))
    reader = folder / "reader"
    reader.mkdir()

    def leaf(name):
        where = folder / name
        now = time.monotonic()
        command = [sys.executable, "-B", D / "creature_drive_history.py", folder, folder.name, core, name]
        invoke(list(map(str, command)), where, remaining(limit), dict(env, LOCO_DRIVE_READER=name))
        validate_cleanup(load(where / "cleanup.json"))
        require(not (where / "stderr.log").read_bytes().strip(), "Reader error stream")
        return time.monotonic() - now

    try:
        # Account for the overlapping calls as one wall interval. Keep the
        # component costs separate and wait for every child to close.
        with ThreadPoolExecutor(max_workers=width) as pool:
            workers = [pool.submit(leaf, name) for name in names]
        for name, item in zip(names, workers, strict=True):
            stats["wall_s"][name] = item.result()
        remaining(limit)
        specs = guard.select(plan["id"]).schedule(claim["route"])
        packets = [read(folder / name / "packet.json") for name in names]
        timing = None
        if guard.select(plan["id"]) is guard.cpu.SIDE:
            packets, timing = replay.join_pairs(packets, specs, claim)
        rows = replay.ordered(packets, specs, claim)
        stats["parts"] = [p["indices"] for p in packets]
        result = replay.reduce_all(folder, claim, specs, rows, split_timing=timing)
        replay.store(reader / "result.json", result)
        stats["parallel_s"] = time.monotonic() - start
        remaining(limit)
        if claim["route"]:
            stats["wall_s"]["reader-serial"] = leaf("reader-serial")
            stats["serial_agreement"] = (folder / "reader-serial/result.json").read_bytes() == (
                reader / "result.json"
            ).read_bytes()
            require(stats["serial_agreement"], "Parallel and serial pilot results disagree")
            remaining(limit)
        record["completed_stages"].append("reader")
        return reader
    finally:
        record["wall_by_stage_s"]["reader"] = time.monotonic() - start


def execute(folder, record, plan, initial, review):
    study = guard.select(plan["id"])
    script = "run_" + study.__name__ + ".py"
    route, live = record["route"], record["physical_launch_requested"]
    head, bindings = initial

    def run(name, cmd, seconds, env=None):
        place = folder / name
        started = time.monotonic()
        try:
            invoke(list(map(str, cmd)), place, seconds, env)
        finally:
            record["wall_by_stage_s"][name] = time.monotonic() - started
        validate_cleanup(load(place / "cleanup.json"))
        record["completed_stages"].append(name)
        return place

    def check_all():
        require(
            sha(study.PLAN) == record["plan_sha256"] and initial == guard.verify_inputs(plan, live),
            "Drive timing source or runtime drift",
        )
        if live and not route:
            require(guard.linked_route(plan, head, review) == record["route_receipt"], "Pilot route drift")

    def environment(role):
        return dict(
            PYTHONPATH=os.environ["PYTHONPATH"],
            LOCO_POINT_ROLE=role,
            LOCO_POINT_COMMIT=head,
            LOCO_POINT_CLAIM=record.get("claim_sha256", ""),
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )

    python_controls(folder, record, run, study)
    probe = run(
        "probe",
        [sys.executable, "-B", D / script, "--probe"],
        300,
        environment("probe"),
    )
    record["preflight"] = marker(probe / "stdout.log", "POINT_GATE ")
    require(
        not (probe / "stderr.log").read_bytes().strip() and not (folder / "episodes").exists(),
        "Unexpected probe activity",
    )
    check_all()
    record.update(zero_world_gate_passed=True, source_runtime_unchanged=True)
    guard.gate_result(record, head, plan)
    write_new(folder / "gate-receipt.json", record)
    if not live:
        return
    record["source_runtime_unchanged"] = False
    claim = dict(
        ledger_scope=plan["ledger_scope"],
        attempt_id=folder.name,
        source_commit=head,
        route=route,
        core_sha256=bindings["core"],
        plan_sha256=sha(study.PLAN),
        runtime_sha256=plan["runtime_sha256"],
        gate_sha256=sha(folder / "gate-receipt.json"),
        route_receipt=record["route_receipt"],
        gate_complete=True,
        world_limit=guard.total(route, study)[0],
        physical_acceptance_authority=False,
        training_data_authority=False,
        release_authority=False,
    )
    write_new(folder / "consumed.json", claim)
    record["claim_sha256"] = sha(folder / "consumed.json")
    archive = folder / "episodes"
    archive.mkdir()
    core = Path(os.environ["QUADRUPED_TEST_CORE"])
    record["physical_started"] = True
    native = run(
        "native",
        [sys.executable, "-B", D / "creature_point_native.py", archive, core, folder.name],
        plan["worker_wall_seconds"],
        environment("native"),
    )
    require(
        not (native / "stderr.log").read_bytes().strip()
        and len(list(archive.glob("*/world-claimed.json"))) == claim["world_limit"]
        and load(folder / "consumed.json") == claim,
        "Native route or claim mismatch",
    )
    check_all()
    snapshot = inventory(archive)
    reader = read_history(folder, record, plan, claim, core, environment("reader"))
    require(
        snapshot == inventory(archive)
        and sha(folder / "consumed.json") == record["claim_sha256"]
        and sha(folder / "gate-receipt.json") == claim["gate_sha256"],
        "Reader or retained trace drift",
    )
    check_all()
    grade = load(reader / "result.json")
    guard.check_result(grade, route, study)
    require(grade["decisions"] == load(archive / "worker.json"), "Controller sequence mismatch")
    record.update(reader_sha256=sha(reader / "result.json"), source_runtime_unchanged=True)


def run_once(live, route, review, study=guard.delay):
    plan = load(study.PLAN)
    require(guard.select(plan['id']) is study, 'Mismatched drive owner')
    require(
        (live and (route or review) and not (route and review)) or (not live and not route and not review),
        "Use --run with exactly one of --route or --verified-route",
    )
    initial = guard.verify_inputs(plan, live)
    head, bindings = initial
    proof = guard.linked_route(plan, head, review) if review else None
    if live:
        identity = plan["route"] if route else plan["id"]
    else:
        identity = plan["id"] + "-gate-" + uuid.uuid4().hex
    root = archive_location(ARCHIVE)
    folder = root / identity
    reserve = plan["storage_min_gib"] * 2**30
    if live and study in guard.cpu.TRIALS:
        reserve += guard.total(route, study)[0] * plan["maximum_bytes"]
    require(
        root.is_dir()
        and not folder.exists()
        and not (root / plan["id"]).exists()
        and shutil.disk_usage(root).free >= reserve,
        "Missing space, evidence root or consumed identity",
    )
    create = jobs.api("CreateMutexW", [C.c_void_p, W.BOOL, W.LPCWSTR], W.HANDLE)
    release = jobs.api("ReleaseMutex", [W.HANDLE])
    handle = jobs.checked(create(None, False, r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired = False
    try:
        require(jobs.wait(handle, 0) == 0, "Another physical operation")
        acquired = True
        require(archive_location(ARCHIVE) == root, "Evidence location drift")
        folder.mkdir()
        print(folder, flush=True)
        started = time.monotonic()
        record = dict(
            schema_version=(f"locolemotion_{study.selector}_attempt_{study.version}" if study in guard.cpu.TRIALS
                            else "locolemotion_drive_easing_attempt_v1" if study is guard.easing
                            else "locolemotion_inverted_gather_attempt_v1" if study is guard.gather
                            else "locolemotion_compressed_gather_attempt_v1" if study is guard.compression
                            else "locolemotion_rocking_drive_attempt_v1" if study is guard.rocking
                            else "locolemotion_axial_drive_attempt_v1" if study is guard.axial
                            else "locolemotion_leverage_pitch_attempt_v1" if study is guard.leverage
                            else "locolemotion_reversal_pitch_attempt_v1" if study is guard.reversal
                            else "locolemotion_braced_pitch_attempt_v1" if study is guard.braced
                            else "locolemotion_drive_stagger_attempt_v1" if study is guard.stagger
                            else "locolemotion_drive_release_attempt_v1" if study is guard.release
                            else "locolemotion_drive_support_attempt_v1" if study is guard.support
                            else "locolemotion_drive_delay_attempt_v1"),
            ledger_scope=plan["ledger_scope"],
            archive_relative_path=identity,
            route=route,
            route_receipt=proof,
            source_commit=head,
            plan_sha256=sha(study.PLAN),
            runtime_sha256=guard.identity(bindings),
            bindings=bindings,
            physical_launch_requested=live,
            synthetic=not live,
            zero_world_gate_passed=False,
            physical_started=False,
            safety_controls={},
            completed_stages=[],
            wall_by_stage_s={},
            source_runtime_unchanged=False,
            ok=False,
            model_trained=False,
            training_data_authority=False,
            physical_acceptance_authority=False,
            release_authority=False,
        )
        try:
            write_new(folder / "declaration.json", dict(record, plan=plan))
            execute(folder, record, plan, initial, review)
            record["ok"] = True
        except BaseException as err:
            record["error"] = type(err).__name__ + ": " + str(err)
        finally:
            record["claimed_worlds"] = len(list(folder.glob("episodes/*/world-claimed.json")))
            record["summarized_worlds"] = len(list(folder.glob("episodes/*/summary.json")))
            record["wall_s"] = time.monotonic() - started
            record["artifacts"] = inventory(folder)
            write_new(folder / "receipt.json", record)
        print(
            json.dumps(
                dict(
                    id=identity,
                    ok=record["ok"],
                    claimed=record["claimed_worlds"],
                    error=record.get("error"),
                )
            ),
            flush=True,
        )
        return record["ok"]
    finally:
        if acquired:
            release(handle)
        jobs.close(handle)


def main(study):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--route", action="store_true")
    parser.add_argument("--verified-route")
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    if args.probe:
        require(not (args.run or args.route or args.verified_route), "Probe cannot own worlds")
        print("POINT_GATE " + json.dumps(guard.exercise_gate(study), allow_nan=False))
    else:
        raise SystemExit(0 if run_once(args.run, args.route, args.verified_route, study) else 1)


if __name__ == "__main__":
    main(guard.delay)
