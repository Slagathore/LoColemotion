"""One retained owner for declared mixed-creature gates, native work and replay."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from creature_native import ROOT, HERE, FLAGS, gates, MODEL_SOURCES, declaration, require, sha, capture, retiming, braking_search, contact_search, torso_search, moment_search, handoff_search, exchange_search, sharing_search
from creature_archive_location import archive_location, RELOCATION
from gpu_measurement_probe import write_new
from run_gpu_measurement_probe import source_identity
from run_gpu_motor_effectiveness import bindings as inherited_bindings
from run_contact_sequence_native_v2 import invoke, jobs
from run_residual_native import verify_tests
from creature_native import torque_search
from creature_native import response_probe
from creature_native import response_search, comparison


def status():
    return subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines()


def inventory(folder):
    return [dict(path=p.relative_to(folder).as_posix(), bytes=p.stat().st_size, sha256=sha(p))
            for p in sorted(folder.rglob("*")) if p.is_file() and "warp-cache" not in p.parts]


def source_paths(contract_path, c):
    paths = [contract_path, HERE / ".gitattributes", *[HERE / name for name in MODEL_SOURCES], *torque_search.source_dependencies(c), *response_probe.source_dependencies(c), *response_search.source_dependencies(c),
             *retiming.source_dependencies(c), *braking_search.source_dependencies(c), *contact_search.source_dependencies(c), *torso_search.source_dependencies(c), *moment_search.source_dependencies(c), *handoff_search.source_dependencies(c), *exchange_search.source_dependencies(c), *sharing_search.source_dependencies(c)]
    paths.extend(comparison.dependencies(c))
    paths.extend((HERE / 'creature_archive_location.py', RELOCATION))
    if "capture_reference" in c:
        reference = (ROOT / c["capture_reference"]["path"]).resolve(strict=True)
        require(reference.is_relative_to(ROOT) and sha(reference) == c["capture_reference"]["sha256"],
                "Creature capture reference source")
        paths.append(reference)
    # The selected contract may also be a declared test dependency.
    return list(dict.fromkeys(paths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--baseline-core", type=Path, required=True)
    parser.add_argument("--fixture-core", type=Path, help="Earlier image for pinned stride tests only")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--full-canary", type=Path, help="Verified same-freeze full-capture owner receipt for compact native execution")
    parser.add_argument("--response-route", type=Path, help="Completed same-freeze response route receipt for closed-loop discovery")
    parser.add_argument("--comparison-route", type=Path, help="Completed same-freeze full comparison route")
    parser.add_argument("--gate-trial", choices=("a1","b1","b2","a2"),
                        help="Synthetic scheduling comparison only. Cannot launch physics.")
    args = parser.parse_args()
    contract_path, core, baseline = [p.resolve(strict=True) for p in (args.contract, args.core, args.baseline_core)]
    c = declaration(contract_path)
    source, original_status = source_identity(args.run), status()
    require(sha(core) == c["core_sha256"] and sha(baseline) == c["baseline_core_sha256"], "Creature frozen core images")
    logical = ROOT.parent / "SporeSpore_Evidence"
    evidence = archive_location(logical)
    require(shutil.disk_usage(evidence).free >= c["minimum_free_storage_bytes"], "Creature evidence storage")
    require(not args.run or c.get("study") != "stride_duration_v1", "Consumed duration protocol")
    fixture = previous = None
    if c.get("study") == "stride_duration_v2":
        import creature_stride_clock as extended
        previous = extended.image("original")
        require(core == extended.image("duration"), "Duration binary location")
    if c.get("study") in ("stride_sweep_v1", "stride_repeat_v1", "stride_breadth_v1",
                           "stride_duration_v1", "stride_duration_v2"):
        import creature_stride_sweep as stride
        fixture = stride.fixture_path(c, args.fixture_core, evidence)
        require(c["gate_images"] == stride.gate_images(c, gates(c)), "Stride gate roles")
    else:
        require(args.fixture_core is None, "Unexpected fixture image")
    sources = source_paths(contract_path, c)
    def bindings():
        require(archive_location(logical) == evidence, "Evidence location drift")
        bound = inherited_bindings(core, baseline)
        if fixture is not None:
            require(fixture == stride.fixture_path(c, args.fixture_core, evidence), "Stride fixture drift")
            bound["runtime"][str(fixture)] = sha(fixture)
        if previous is not None:
            require(previous == extended.image("original") and core == extended.image("duration"),
                    "Duration evidence drift")
            bound["runtime"][str(previous)] = sha(previous)
        bound["source"].update({p.relative_to(ROOT).as_posix(): sha(p) for p in sources})
        return bound
    schedule = comparison.schedule(c)
    plan = gates(c)
    require(args.gate_trial is None or (not args.run and schedule is not None), "Invalid synthetic gate request")
    width = schedule.mode(c,plan,args.run,args.gate_trial) if schedule else 1
    identity = (schedule.trial_id(args.gate_trial) if args.gate_trial else
                "sdk2-" + c["campaign_id"].replace("_", "-") + "-" + uuid.uuid4().hex)
    folder = evidence / identity
    folder.mkdir()
    print(str(folder), flush=True)
    receipt = dict(schema_version="locolemotion_creature_owner_v1", ledger_scope=c["ledger_scope"],
        source_commit=source, source_status=original_status, contract=c, synthetic=not args.run,
        ok=False, physical_launch_requested=False, physical_started=False, safety_controls={},
        **{k: False for k in FLAGS})
    if schedule:
        receipt["admission"] = dict(trial=args.gate_trial,width=width)
    create = jobs.api("CreateMutexW", [C.c_void_p, W.BOOL, W.LPCWSTR], W.HANDLE)
    release = jobs.api("ReleaseMutex", [W.HANDLE])
    handle = jobs.checked(create(None, False, r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired, started = False, time.monotonic()
    try:
        clock = schedule.Clock(started,args.run,receipt) if c.get("study") in ("distal_loading_v1","wider_repeat_v1") else None
        require(jobs.wait(handle, 0) == 0, "Another operation owns the physical mutex")
        acquired = True
        receipt["bindings"] = bindings()
        if args.run and c["capture_mode"] == "compact_v1":
            require(args.full_canary is not None, "Compact native launch requires a full canary receipt")
            receipt["capture_prerequisite"] = capture.canary_receipt(
                args.full_canary, c, source, receipt["bindings"], evidence)
        else:
            require(args.full_canary is None, "Full canary receipt outside compact native launch")
        if args.run and 'response_search' in c and c['mode']=='development_discovery':
            require(args.response_route is not None,'Response discovery requires its completed native route')
            receipt['response_route_prerequisite']=response_search.route_receipt(args.response_route,c,source,receipt['bindings'],evidence)
        else:
            require(args.response_route is None,'Response route receipt outside broad native discovery')
        if args.run and comparison.requires_route(c):
            require(args.comparison_route is not None,"Missing full comparison route")
            if c.get("study") in ("support_sweep_v3", "stride_sweep_v1"):
                require(args.full_canary is not None and args.full_canary.resolve(strict=True)
                        == args.comparison_route.resolve(strict=True), "Sweep needs one verified pilot")
            if c["study"] in ("controller_timing_v1","selector_schedule_v1"):
                require(args.response_route is not None and args.response_route.resolve()==args.comparison_route.resolve(),
                        "Controller study needs the same verified response and comparison route")
            receipt["comparison_route_prerequisite"] = comparison.route_receipt(
                args.comparison_route,c,source,receipt["bindings"],evidence)
        else:
            require(args.comparison_route is None,"Comparison route outside study")
        for path in sources:
            target = folder / "source" / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(path.read_bytes())
        if args.run and c.get("study") in ("tuck_motion_v1", "tuck_repeat_v1", "end_pitch_v1", "pitch_duration_v1", "pitch_landing_v1", "landing_repeat_v2", "front_response_v4", "rear_start_v2"):
            receipt["tuck_predecessors"] = comparison.lane(c).admit(evidence, folder, c, receipt)
        write_new(folder / "declaration.json", receipt)
        env = dict(PYTHONPATH=";".join(str(ROOT / p) for p in
            ("sdk/discovery", "sdk/conformance", "sdk/explorer", "sdk/python", "sdk/adapters/mujoco", "sdk")),
            QUADRUPED_TEST_CORE=str(baseline), PORTABLE_BATCH_BASELINE_CORE=str(baseline),
            SPORESPORE_LOCOMOTION_LIBRARY=str(baseline), PYTHONIOENCODING="utf-8",
            OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        batch_env = dict(env, QUADRUPED_TEST_CORE=str(core), SPORESPORE_LOCOMOTION_LIBRARY=str(core))
        if fixture is not None:
            if previous is None:
                batch_env["LOCO_STRIDE_TEST_DESIGN"] = c["design_sha256"]
            else:
                batch_env["LOCO_DURATION_TEST_DESIGN"] = extended.PLAN_SHA
            fixture_env = dict(env, QUADRUPED_TEST_CORE=str(fixture), SPORESPORE_LOCOMOTION_LIBRARY=str(fixture))
            test_envs = {sha(baseline): env, sha(fixture): fixture_env, sha(core): batch_env}
            if previous is not None:
                test_envs[sha(previous)] = dict(env, QUADRUPED_TEST_CORE=str(previous),
                    SPORESPORE_LOCOMOTION_LIBRARY=str(previous), LOCO_STRIDE_TEST_DESIGN=c["design_sha256"])
        def run_gate(index):
            name, module, count = plan[index]
            print(json.dumps(dict(stage=name, controls=count)), flush=True)
            artifacts = folder / (name + "-artifacts")
            artifacts.mkdir()
            target = folder / (name + "-gate")
            test_env = env if index < 3 else batch_env
            if fixture is not None:
                test_env = test_envs[c["gate_images"][name]]
                if name == "stride-images":
                    test_env = dict(test_env, LOCO_STRIDE_FIXTURE_CORE=str(fixture))
            invoke([sys.executable, "-B", "-m", "unittest", "-v", module], target, 900,
                   dict(test_env, EXPLORER_TEST_OUTPUT=str(artifacts)))
            verify_tests(target, count)
        if clock:
            clock.mark("source")
        if schedule:
            timer = time.monotonic()
            schedule.execute(plan,run_gate,receipt["safety_controls"],width)
            receipt["gate_wall_s"] = time.monotonic()-timer
        else:
            for index, (name, _, count) in enumerate(plan):
                run_gate(index)
                receipt["safety_controls"][name] = count
        if clock:
            clock.mark("tests")
        command = [sys.executable, "-B", str(HERE / "creature_native.py"),
                   "--contract", str(contract_path), "--core", str(core)]
        invoke([*command, "--check-only"], folder / "runtime-gate", 240, batch_env)
        preflight = json.loads((folder / "runtime-gate/stdout.log").read_text(encoding="utf-8"))
        require(preflight["ok"] is True and preflight["world_build_count"] == preflight["solver_steps"] == 0
                and preflight["planned_gpu_worlds"] == len(c["cells"])
                and receipt["safety_controls"] == {n:k for n, _, k in gates(c)}, "Creature incomplete safety gate")
        if clock:
            clock.mark("runtime")
        if fixture is not None:
            receipt["gate_images"] = stride.check_gate_images(folder, c, plan, baseline, fixture, core)
        def unchanged():
            if fixture is not None:
                require(receipt["gate_images"] == stride.check_gate_images(folder, c, plan, baseline, fixture, core),
                        "Stride gate record changed")
            require(bindings() == receipt["bindings"] and source_identity(args.run) == source
                    and status() == original_status, "Creature source/runtime drift")
            if args.run and c.get("study") in ("support_sweep_v3", "stride_sweep_v1") and comparison.requires_route(c):
                comparison.lane(c).same_pilot(receipt)
            if "comparison_route_prerequisite" in receipt:
                require(comparison.route_receipt(args.comparison_route,c,source,receipt["bindings"],evidence)
                        == receipt["comparison_route_prerequisite"],"Comparison route drift")
            if "capture_prerequisite" in receipt:
                require(capture.canary_receipt(args.full_canary, c, source, receipt["bindings"], evidence)
                        == receipt["capture_prerequisite"], "Full canary evidence drift")
            if 'response_route_prerequisite' in receipt:
                require(response_search.route_receipt(args.response_route,c,source,receipt['bindings'],evidence)
                    ==receipt['response_route_prerequisite'],'Response route evidence drift')
        unchanged()
        receipt.update(zero_world_gate_passed=True, preflight=preflight)
        write_new(folder / "gate-receipt.json", dict(ok=True, source_commit=source, ledger_scope=c["ledger_scope"],
            declaration_sha256=sha(folder / "declaration.json"), safety_controls=receipt["safety_controls"], preflight=preflight))
        if clock:
            clock.mark("prelaunch")
        if args.run:
            write_new(folder / "consumed.json", dict(attempt_id=folder.name, source_commit=source,
                contract_sha256=sha(contract_path), gate_receipt_sha256=sha(folder / "gate-receipt.json")))
            target = folder / "native"
            receipt["physical_launch_requested"] = True
            invoke([*command, "--output", str(target), "--permit", str(target / "contained.permit")],
                   target, c["maximum_worker_wall_seconds"], batch_env)
            if clock:
                clock.mark("worker")
            unchanged()
            if clock:
                clock.mark("freshness")
            if c.get("study") in ("selector_schedule_v1","distal_loading_v1","wider_repeat_v1","pulse_return_v1","loaded_repeat_v1","loaded_hold_v1","reaction_timing_v1","loaded_reach_v1","seek_window_v1","prepared_turn_v1","grounded_action_v1","knee_phase_v1","knee_transfer_v1","rear_arrival_v1"):
                import creature_post_worker as readers
                receipt["post_worker"] = readers.launch(command,folder,c,core,contract_path,batch_env)
            else:
                invoke([*command, "--audit", "--folder", str(target), "--output", str(folder / "independent-audit.json")],
                       folder / "reader", c["maximum_reader_wall_seconds"], batch_env)
            if clock:
                clock.mark("replay")
            audit = json.loads((folder / "independent-audit.json").read_text())
            require(audit["ok"] is True and audit["synthetic"] is False and audit["reader_world_build_count"] == 0
                    and audit["gpu_worlds"] == len(c["cells"])
                    and audit["controller_rows_replayed"] == (len(c["cells"])*c["outer_steps"] if c["capture_mode"] == "full" else 0)
                    and audit["native_rows_verified"] == (len(c["cells"])*c["outer_steps"]*5 if c["capture_mode"] == "full" else 0),
                    "Creature native reader refused")
            if "compact_capture" in c:
                captured = audit["capture"]
                require(captured["compact_controller_rows_verified"] == len(c["cells"])*c["outer_steps"]
                        and captured["compact_native_samples_reconstructed"] == len(c["cells"])*c["outer_steps"]*5
                        and captured["within_run_projection_verified"] is (c["capture_mode"] == "full")
                        and captured["full_capture"] is (c["capture_mode"] == "full")
                        and captured["qualification_requires_fresh_full_capture"] is True,
                        "Creature compact reader scope or denominator")
            receipt["audit"] = audit
            if comparison.lane(c) is not None and c["mode"] == "route_ghost":
                receipt["comparison_route_coverage"] = comparison.verify_route(folder,receipt)
            if 'response_probe' in c:
                receipt['response_probe_assessment']=response_probe.assess(folder,dict(receipt,worker=json.loads((target/'worker-result.json').read_bytes())))
            if 'response_search' in c and c['mode']=='route_ghost':
                receipt['response_search_route_coverage']=response_search.verify_route(folder,receipt)
            if "contact_reach_search" in c and c["mode"] == "route_ghost":
                receipt["contact_route_coverage"] = contact_search.verify_route(folder, receipt)
            if "torso_target_search" in c and c["mode"] == "route_ghost":
                receipt["torso_route_coverage"] = torso_search.verify_route(folder, receipt)
            if "body_moment_search" in c and c["mode"] == "route_ghost":
                receipt["moment_route_coverage"] = moment_search.verify_route(folder, receipt)
            if "moment_handoff_search" in c and c["mode"] == "route_ghost":
                receipt["handoff_route_coverage"] = handoff_search.verify_route(folder, receipt)
            if "support_exchange_search" in c and c["mode"] == "route_ghost":
                receipt["exchange_route_coverage"] = exchange_search.verify_route(folder, receipt)
            if "support_sharing_search" in c and c["mode"] == "route_ghost":
                receipt["sharing_route_coverage"] = sharing_search.verify_route(folder, receipt)
            if "torque_map_search" in c and c["mode"] == "route_ghost":
                receipt["torque_map_route_coverage"] = torque_search.verify_route(folder, receipt)
            unchanged()
            if clock:
                clock.mark("assessment")
        if clock:
            clock.complete()
        receipt.update(ok=True, source_runtime_unchanged=True)
    except BaseException as exc:
        receipt["error"] = type(exc).__name__ + ": " + str(exc)
    finally:
        worker_path = folder / "native/worker-result.json"
        if worker_path.is_file():
            worker = json.loads(worker_path.read_text())
            receipt["worker"] = worker
            receipt["physical_started"] = bool(worker["native_model_constructions"] or worker["constructed_gpu_worlds"])
        elif receipt["physical_launch_requested"]:
            receipt["physical_started"] = None
        receipt["wall_s"] = time.monotonic() - started
        try:
            receipt["artifacts"] = inventory(folder)
            write_new(folder / "receipt.json", receipt)
        finally:
            if acquired:
                release(handle)
            jobs.close(handle)
    print(json.dumps(dict(ok=receipt["ok"], output=str(folder), physical_started=receipt["physical_started"],
                          error=receipt.get("error"))), flush=True)
    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
