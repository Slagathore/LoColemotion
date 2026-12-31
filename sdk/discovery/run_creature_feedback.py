"""Exclusive feedback owner with independently reviewed route before main."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ctypes as C
from ctypes import wintypes as W
import json
import os
import shutil
import sys
import time
import uuid

from creature_batch import bridge, require
import creature_feedback_contract as stock
from creature_feedback_contract import PROBE, GATES, projection
from creature_feedback_session import conversation
from creature_feedback_observation import case, summarize
from run_creature_command_route import rust_image
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import jobs, invoke, validate_cleanup
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load, marker
from creature_archive_location import archive_location
from run_creature_native import inventory
from run_residual_native import verify_tests

RUST_MODULE = "locomotion::creature_command_route::feedback::"


def project_configuration(plan):
    raw = (
        b'config_version=5\n[application]\nconfig/name="Locomotion feedback comparison"\n'
        b'[physics]\ncommon/physics_ticks_per_second=120\n3d/physics_engine="Jolt Physics"\n'
        b'3d/default_gravity=9.8\n3d/default_gravity_vector=Vector3(0, -1, 0)\n'
    )
    if plan.get("schema_version") == "locolemotion_jolt_landing_design_v3":
        # Scope the change to this route. Other studies keep the previous bytes.
        mode = plan.get("contact_cache")
        require(type(mode) is dict and set(mode) == {"key","enabled","project_sha256"}
                and mode["key"] == "physics/jolt_physics_3d/simulation/body_pair_contact_cache_enabled"
                and mode["enabled"] is False, "Unbound contact cache setting")
        raw += b"jolt_physics_3d/simulation/body_pair_contact_cache_enabled=false\n"
        require(hashlib.sha256(raw).hexdigest() == mode["project_sha256"], "Changed drop settings")
    return raw


def project(folder, plan):
    site = folder / "isolated"
    site.mkdir()
    for path in [PROBE, *plan["godot_dependencies"]]:
        dest = site / path
        require(dest.resolve().is_relative_to(site.resolve()), "Project path escaped")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as out:
            out.write((ROOT / path).read_bytes())
        require(sha(dest) == sha(ROOT / path), "Adapter copy differs")
    with (site / "project.godot").open("xb") as p:
        p.write(project_configuration(plan))
    return site


def python_controls(folder, record, run, checks=GATES, *, stride=None):
    # Carry the original CPU development controls forward, including the
    # inherited baseline image for the first three suites.
    core = os.environ["QUADRUPED_TEST_CORE"]
    baseline = os.environ["PORTABLE_BATCH_BASELINE_CORE"]
    for index, (name, module, count) in enumerate(checks):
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
        if stride is not None and index >= 47:
            library, design = stride
            expected = design["controller_sha256"]
            if design.get("schema_version") == "locolemotion_wave_ramp_design_v3":
                import creature_wave_ramp_contract as ramp
                library, expected = ramp.suite_library(name, module, library, design)
            elif design.get("schema_version") == "locolemotion_wave_tail_design_v1":
                import creature_wave_tail_contract as tail
                library, expected = tail.suite_library(name, module, library, design)
            elif design.get("schema_version") == "locolemotion_neutral_return_design_v4":
                import creature_neutral_return_contract as neutral
                library, expected = neutral.suite_library(name, module, library, design)
            elif design.get("schema_version") == "locolemotion_cycle_watch_design_v2":
                import creature_cycle_watch_contract as watch
                library, expected = watch.suite_library(name, module, library, design)
            elif design.get("schema_version") == "locolemotion_reach_return_design_v1":
                import creature_reach_return_contract as reach
                library, expected = reach.suite_library(name, module, library, design)
            require(name.startswith("stride-") and sha(library) == expected,
                    "Wrong discovery test image")
            env.update(QUADRUPED_TEST_CORE=str(library), SPORESPORE_LOCOMOTION_LIBRARY=str(library),
                       LOCO_STRIDE_TEST_DESIGN=design["test_images"]["sweep"]["sha256"])
            if name == "stride-images":
                env["LOCO_STRIDE_FIXTURE_CORE"] = core
        target = run(name + "-gate", [sys.executable, "-B", "-m", "unittest", "-v", module], 900, env)
        verify_tests(target, count)
        record["safety_controls"][name] = count


def command(folder, tools, image, site, packet, prefix, record, study=stock):
    host = packet["host"]
    validate = packet["validate_only"]
    ident = prefix + packet["cell_id"]
    leaf = folder / ident
    path = folder / (ident + ".json")
    with path.open("xb") as dest:
        dest.write(projection(packet))
    digest = sha(path)
    if not validate:
        require(digest == record["packets"][packet["cell_id"]], "Changed packet")
    env = dict(
        PYTHONPATH=os.environ["PYTHONPATH"],
        LOCO_ROUTE_INPUT=str(path),
        LOCO_ROUTE_LEAF=str(leaf),
        LOCO_ROUTE_SHA256=digest,
    )
    if not validate:
        env.update(
            LOCO_FEEDBACK_CORE=str(tools["feedback"]), LOCO_FEEDBACK_CLAIM=sha(folder / "consumed.json")
        )
    signed = packet.get("feedback_schema") == "locolemotion_signed_feedback_session_v1"
    drop = packet.get("schema_version") == "locolemotion_jolt_landing_input_v3"
    require(drop == (getattr(study, "ATTEMPT", None) == "locolemotion_jolt_landing_attempt_v3")
            and (not drop or (host == "godot_jolt" and packet.get("jolt_meter") == "motor_v2"
                 and packet.get("feedback_schema") == "locolemotion_prepared_transfer_session_v1")),
            "Unbound Jolt drop")
    prepared = packet["schema_version"] == "locolemotion_rapier_landing_input_v2"
    require(prepared == (getattr(study, "ATTEMPT", None) == "locolemotion_rapier_landing_attempt_v2")
            and (not prepared or host == "rapier_parry" and
                 packet.get("feedback_schema") == "locolemotion_prepared_transfer_session_v1"),
            "Unbound prepared drop")
    if signed:
        ramp = packet["schema_version"] == "locolemotion_wave_ramp_input_v1"
        tail = ramp or packet["schema_version"] == "locolemotion_wave_tail_input_v1"
        neutral = packet["schema_version"] == "locolemotion_neutral_return_input_v1"
        reach = packet["schema_version"] == "locolemotion_reach_return_input_v1"
        plant = packet["schema_version"] == "locolemotion_plant_return_input_v1"
        timed = packet["schema_version"] == "locolemotion_timed_return_input_v1"
        lean = packet["schema_version"] == "locolemotion_lean_return_input_v1"
        early = packet["schema_version"] == "locolemotion_jolt_lean_input_v1"
        stride = packet["schema_version"] == "locolemotion_stride_transfer_input_v1"
        owner = getattr(study, "ATTEMPT", None)
        require(reach == (owner in ("locolemotion_reach_return_attempt_v1", "locolemotion_cycle_watch_attempt_v2"))
                and tail == (owner in ("locolemotion_wave_tail_attempt_v1", "locolemotion_wave_ramp_attempt_v3"))
                and ramp == (owner == "locolemotion_wave_ramp_attempt_v3")
                and neutral == (owner == "locolemotion_neutral_return_attempt_v4")
                and plant == (owner == "locolemotion_plant_return_attempt_v1")
                and timed == (owner == "locolemotion_timed_return_attempt_v1")
                and lean == (owner == "locolemotion_lean_return_attempt_v1")
                and early == (owner == "locolemotion_jolt_lean_attempt_v1") and (not early or host == "godot_jolt")
                and stride == (owner == "locolemotion_stride_transfer_attempt_v1")
                and ("continuation" in packet) == (early or stride or lean or timed or plant or reach or neutral or tail), "Crossed stride owner")
        require(study is not stock and (study.ATTEMPT == "locolemotion_signed_feedback_attempt_v2"
                or (study.ATTEMPT == "locolemotion_rapier_warning_attempt_v1" and host == "rapier_parry")
                or early or stride or ((lean or timed or plant or reach or neutral or tail) and host == "rapier_parry")),
                "Wrong owner for signed transfer")
    if host == "mujoco":
        if signed:
            env["LOCO_FEEDBACK_CORE"] = str(tools["feedback"])
        args = [tools["python"], "-B", D / ("creature_signed_cpu.py" if signed else "creature_feedback_cpu.py")]
    elif host == "rapier_parry":
        require(sha(image) == record["image_sha256"], "Changed Rapier binary")
        name = "feedback_checks" if validate else "feedback_walk"
        if prepared:
            name = "prepared::checks" if validate else "prepared::run"
        if signed:
            if ramp:
                name = "signed::ramp_checks" if validate else "signed::ramp_run"
            elif tail:
                name = "signed::tail_checks" if validate else "signed::tail_run"
            elif neutral:
                name = "signed::neutral_checks" if validate else "signed::neutral_run"
            elif reach:
                name = "signed::reach_checks" if validate else "signed::reach_run"
            elif plant:
                name = "signed::plant_checks" if validate else "signed::plant_run"
            elif timed:
                name = "signed::timed_checks" if validate else "signed::timed_run"
            elif lean:
                name = "signed::lean_checks" if validate else "signed::lean_run"
            elif stride:
                name = "signed::stride_checks" if validate else "signed::stride_run"
            else:
                name = "signed::checks" if validate else "signed::run"
        args = [image, RUST_MODULE + name, "--ignored", "--exact", "--nocapture", "--test-threads=1"]
    else:
        require(
            host == "godot_jolt" and all(sha(site / k) == v for k, v in record["project"].items()),
            "Changed Jolt binding",
        )
        if validate:
            fixture = ARCHIVE / "sdk2-feedback-walk-v2" / "motion-godot_jolt_0_baseline" / "reply_0692.json"
            require(sha(fixture) == "0f2e3e7affae420e672b8ee5bf045c6ddda9e88768fc90b0f8b768956818c185",
                    "Retained parser fixture changed")
            env["LOCO_REPLY_FIXTURE"] = str(fixture.resolve(strict=True))
        local = folder / (ident + "-home")
        local.mkdir()
        env.update(APPDATA=str(local), LOCALAPPDATA=str(local))
        executable, script = (tools["Godot_v4.7-stable_win64_console.exe"], PROBE)
        if study is not stock:
            executable, script = study.runtime(packet, tools)
        args = [
            executable,
            "--headless",
            "--path",
            site,
            "--log-file",
            folder / (ident + ".log"),
            "--script",
            "res://" + script,
        ]
    return ident, args, env


def handshake(run, folder, label, args, env, p, core, seconds, study=stock):
    leaf = folder / label
    begin = time.monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool:
        child = pool.submit(run, label, args, seconds, env)
        try:
            while not (leaf / "contained.permit").is_file():
                if child.done():
                    child.result()
                    raise ValueError("Feedback child finished before permit")
                require(time.monotonic() - begin < 45.0, "Missing containment permit")
                time.sleep(0.005)
            owner = getattr(study, "ATTEMPT", None)
            if owner in ("locolemotion_cycle_watch_attempt_v2", "locolemotion_neutral_return_attempt_v4",
                         "locolemotion_wave_tail_attempt_v1", "locolemotion_wave_ramp_attempt_v3"):
                if owner == "locolemotion_wave_ramp_attempt_v3":
                    from creature_wave_ramp import Observer
                elif owner == "locolemotion_wave_tail_attempt_v1":
                    from creature_wave_tail import Observer
                elif owner == "locolemotion_neutral_return_attempt_v4":
                    from creature_neutral_return import Observer
                else:
                    from creature_cycle_watch import Observer
                with (folder / ("cycle-"+p["cell_id"]+".jsonl")).open("xb") as log:
                    frames, spent = conversation(leaf, p, core, child, begin + seconds, Observer(p, log))
            else:
                monitor = None if study is stock else study.monitor(p)
                frames, spent = conversation(leaf, p, core, child, begin + seconds, monitor)
            where = child.result()
            require(len(frames) == p["decisions"] + 1, "Unfinished handshake")
        except BaseException:
            if leaf.is_dir() and not child.done():
                with (leaf / "abort.txt").open("x") as abort:
                    abort.write("stop")
            raise
    return where, spent


def check_shutdown(raw, packet):
    """Account for enabled empty intervals independently of the commanded steps."""
    label, end = "LOCO_ROUTE_SHUTDOWN ", "LOCO_ROUTE_RESULT "
    require(raw.count(label) == raw.count(end) == 1 and raw.index(label) < raw.index(end),
            "Missing, reordered or repeated signed shutdown")
    rows = [s[len(label):] for s in raw.splitlines() if s.startswith(label)]
    require(len(rows) == 1, "Malformed shutdown line")
    pairs = json.loads(rows[0], object_pairs_hook=lambda items: tuple(items))
    require(type(pairs) is tuple and len(pairs) == 8, "Shutdown fields")
    proof = dict(pairs)
    fields = {"initial", "terminal", "tick", "empty", "finish", "nodes", "remaining"}
    require(set(proof) == fields | {"cell"} and proof["cell"] == packet["cell_id"]
            and all(type(proof[k]) is int for k in fields), "Shutdown identity or number")
    steps = packet["decisions"]
    if packet.get("schema_version") == "locolemotion_jolt_landing_input_v3":
        require(steps == 264 and packet["solver_hz"] == 600 and packet["frequency"] == 120, "Wrong Jolt clock")
        steps *= 5
    require(proof["nodes"] == 29 and proof["remaining"] == 0 and proof["initial"] >= 0
            and proof["tick"] == packet["decisions"] and steps == proof["terminal"] - proof["initial"]
            and 1 <= proof["empty"] - proof["terminal"] <= 8
            and proof["finish"] == proof["empty"] + 2, "Incomplete signed shutdown")


def signed_role(record):
    return record.get("schema_version") in ("locolemotion_signed_feedback_attempt_v2",
                                           "locolemotion_rapier_warning_attempt_v1",
                                           "locolemotion_jolt_lean_attempt_v1", "locolemotion_stride_transfer_attempt_v1",
                                           "locolemotion_lean_return_attempt_v1",
                                           "locolemotion_timed_return_attempt_v1",
                                           "locolemotion_plant_return_attempt_v1",
                                           "locolemotion_neutral_return_attempt_v4", "locolemotion_cycle_watch_attempt_v2",
                                           "locolemotion_wave_tail_attempt_v1", "locolemotion_wave_ramp_attempt_v3",
                                           "locolemotion_rapier_landing_attempt_v2",
                                           "locolemotion_jolt_landing_attempt_v3",
                                           "locolemotion_reach_return_attempt_v1")


def child(run, folder, tools, image, site, packet, record, core, plan, study=stock):
    validate = packet["validate_only"]
    prefix = "probe-" if validate else "motion-"
    label, args, env = command(folder, tools, image, site, packet, prefix, record, study)
    if not validate:
        require(
            not (folder / label).exists() and packet["cell_id"] not in record["started_cells"],
            "Duplicate launch",
        )
        if packet.get("schema_version") == "locolemotion_jolt_landing_input_v3":
            require(shutil.disk_usage(folder).free >= plan["storage_min_gib"] * 2**30,
                    "Insufficient reserve for the next complete Jolt start")
        record["started_cells"].append(packet["cell_id"])
        record["physical_started"] = True
        where, cost = handshake(run, folder, label, args, env, packet, core, plan["worker_limit_s"], study)
        record["controller_wall_s"][packet["cell_id"]] = cost
    else:
        where = run(label, args, 180, env)
    require(sha(env["LOCO_ROUTE_INPUT"]) == env["LOCO_ROUTE_SHA256"], "Input changed during launch")
    raw = (where / "stdout.log").read_text(encoding="utf8")
    require(
        "ERROR" not in raw and not (where / "stderr.log").read_bytes().strip(), "Unexpected host diagnostic"
    )
    if packet["host"] == "rapier_parry":
        require("test result: ok. 1 passed; 0 failed" in raw, "Rust test not executed")
    m = marker(where / "stdout.log", "LOCO_ROUTE_CHECK " if validate else "LOCO_ROUTE_RESULT ")
    ticket = where / "world-claimed.txt"
    if validate:
        require(
            not ticket.exists()
            and m == dict(body=packet["name"], worlds=0, controls=(study.keys(record["route"]) if signed_role(record) else study.keys())[packet["cell_id"]]),
            "Failed route control",
        )
        record["adapter_controls"][packet["cell_id"]] = m["controls"]
    else:
        require(ticket.read_text(encoding="utf8") == packet["name"], "Missing host claim")
        if signed_role(record) and packet["host"] == "godot_jolt":
            check_shutdown(raw, packet)
        if packet.get("schema_version") == "locolemotion_jolt_landing_input_v3":
            from creature_jolt_landing_grade import case as metered_case
            return metered_case(where, packet, m, core)
        if packet["schema_version"] == "locolemotion_rapier_landing_input_v2":
            from creature_rapier_landing_grade import case as prepared_case
            return prepared_case(where, packet, m, core)
        if packet.get("schema_version") in ("locolemotion_jolt_lean_input_v1", "locolemotion_stride_transfer_input_v1", "locolemotion_lean_return_input_v1",
                                               "locolemotion_timed_return_input_v1", "locolemotion_plant_return_input_v1",
                                               "locolemotion_reach_return_input_v1", "locolemotion_neutral_return_input_v1",
                                               "locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1"):
            return case(where, packet, m, plan, record["route"], stride_core=core)
        return case(where, packet, m, plan, record["route"])


def execute(folder, plan, record, bindings, study=stock):
    head, tools, runtime = bindings
    physical = record["physical_launch_requested"]
    signals = {}
    route = record["route"]
    observed = record["observations"]

    def run(name, cmd, seconds, env=None):
        place = folder / name
        tick = time.monotonic()
        try:
            invoke(list(map(str, cmd)), place, seconds, env)
        finally:
            record["wall_by_stage_s"][name] = time.monotonic() - tick
        record["completed_stages"].append(name)
        return place

    def unchanged():
        require(
            sha(study.PLAN) == record["declaration_sha256"] and study.inputs(plan, physical) == bindings,
            "Command source/runtime changed",
        )
        require(
            all(sha(site / path) == digest for path, digest in record["project"].items())
            and sha(image) == record["image_sha256"],
            "Changed route image",
        )

    packets = study.fresh_packets(plan, head, route, folder.name)
    record["packets"] = {p["cell_id"]: hashlib.sha256(projection(p)).hexdigest() for p in packets}
    site = project(folder, plan)
    record["project"] = {
        name: sha(site / name) for name in [PROBE, "project.godot", *plan["godot_dependencies"]]
    }
    if study is not stock:
        study.identify(run, folder, tools, site, record, plan)
    if plan.get("schema_version") in ("locolemotion_jolt_lean_design_v1", "locolemotion_stride_transfer_design_v1", "locolemotion_lean_return_design_v1",
                                       "locolemotion_timed_return_design_v1", "locolemotion_plant_return_design_v1",
                                              "locolemotion_reach_return_design_v1", "locolemotion_cycle_watch_design_v2",
                                       "locolemotion_neutral_return_design_v4", "locolemotion_wave_tail_design_v1",
                                       "locolemotion_wave_ramp_design_v3"):
        python_controls(folder, record, run, study.GATES, stride=(tools["feedback"], plan))
        study.suite_images(folder, plan, tools)
    else:
        python_controls(folder, record, run, study.GATES)
    signed = plan.get("schema_version") in ("locolemotion_jolt_landing_design_v3",
                                              "locolemotion_rapier_landing_design_v2",
                                              "locolemotion_signed_feedback_design_v2",
                                              "locolemotion_rapier_warning_design_v1",
                                              "locolemotion_jolt_lean_design_v1", "locolemotion_stride_transfer_design_v1",
                                              "locolemotion_lean_return_design_v1",
                                              "locolemotion_timed_return_design_v1", "locolemotion_plant_return_design_v1",
                                              "locolemotion_reach_return_design_v1", "locolemotion_cycle_watch_design_v2",
                                       "locolemotion_neutral_return_design_v4", "locolemotion_wave_tail_design_v1",
                                       "locolemotion_wave_ramp_design_v3")
    builder = study.rapier_image if signed else rust_image
    image = builder(folder, tools, record, run)
    for p in packets:
        child(run, folder, tools, image, site, dict(p, validate_only=True), record, None, plan, study)
    unchanged()
    require(
        not list(folder.glob("*/world-claimed.txt"))
        and all(
            projection(x) == projection(y)
            for x, y in zip(packets, study.fresh_packets(plan, head, route, folder.name), strict=True)
        ),
        "Before-claim world marker or input drift",
    )
    record["zero_world_gate_passed"] = True
    study.matches_gate(record)
    write_new(folder / "gate-receipt.json", record)
    if not physical:
        return
    if not route:
        require(
            study.linked_route(plan, head, record["review"]) == record["route_binding"], "Prior route changed"
        )
    core = bridge.LocomotionCore(tools["feedback"])
    claim = dict(
        ledger_scope=plan["ledger_scope"],
        source_commit=head,
        attempt_id=folder.name,
        gate_complete=True,
        gate_receipt_sha256=sha(folder / "gate-receipt.json"),
        route=route,
        route_binding=record["route_binding"],
        declaration_sha256=sha(study.PLAN),
        packets=record["packets"],
        physical_acceptance_authority=False,
    )
    write_new(folder / "consumed.json", claim)
    for engine in plan["hosts"]:
        for p in (v for v in packets if (v["host"] if study is stock else study.host(v)) == engine):
            key = p["cell_id"]
            unchanged()
            require(
                load(folder / "consumed.json") == claim
                and sha(folder / "gate-receipt.json") == claim["gate_receipt_sha256"]
                and not (folder / ("motion-" + key)).exists()
                and sha(study.PLAN) == record["declaration_sha256"],
                "Consumed route identity or changed gate",
            )
            try:
                observed[key], signals[key] = child(run, folder, tools, image, site, p, record, core, plan, study)
                record["dispositions"][key] = "observed"
            except Exception as e:
                # A failed leaf cannot consume another cell of the same host.
                # Require verified cleanup and unchanged bindings before moving on.
                record["dispositions"][key] = "invalid"
                record["errors"][key] = type(e).__name__ + ": " + str(e)
                validate_cleanup(load(folder / ("motion-" + key) / "cleanup.json"))
                unchanged()
                if signed:
                    raise
                break
    unchanged()
    record["source_runtime_unchanged"] = True
    require(len(observed) == len(record["dispositions"]) and set(observed) == set(record["packets"]),
            "Interrupted host sequence")
    aggregate = summarize if study is stock else study.decision
    record["result"] = aggregate(packets, observed, signals, route)


def run_once(physical, route, review, study=stock):
    plan = load(study.PLAN)
    signed = plan.get("schema_version") in ("locolemotion_jolt_landing_design_v3",
                                              "locolemotion_rapier_landing_design_v2",
                                              "locolemotion_signed_feedback_design_v2",
                                              "locolemotion_rapier_warning_design_v1",
                                              "locolemotion_jolt_lean_design_v1", "locolemotion_stride_transfer_design_v1",
                                              "locolemotion_lean_return_design_v1",
                                              "locolemotion_timed_return_design_v1", "locolemotion_plant_return_design_v1",
                                              "locolemotion_reach_return_design_v1", "locolemotion_cycle_watch_design_v2",
                                       "locolemotion_neutral_return_design_v4", "locolemotion_wave_tail_design_v1",
                                       "locolemotion_wave_ramp_design_v3")
    initial = study.inputs(plan, physical)
    commit, tools, bindings = initial
    require((route and review is None) or (not route and physical and review)
            or (signed and not physical and review is None), "Wrong feedback role")
    identifier = plan["route"] if route else plan["id"]
    identity = identifier if physical else plan["id"] + "-gate-" + uuid.uuid4().hex
    physical_root = archive_location(ARCHIVE)
    folder = physical_root / identity
    require(
        ARCHIVE.is_dir()
        and not folder.exists()
        and shutil.disk_usage(physical_root).free >= plan["storage_min_gib"] * 2**30
        and shutil.disk_usage(ROOT).free >= 3 * 2**30,
        "Missing capacity or consumed attempt",
    )
    create = jobs.api("CreateMutexW", [C.c_void_p, W.BOOL, W.LPCWSTR], W.HANDLE)
    release = jobs.api("ReleaseMutex", [W.HANDLE])
    handle = jobs.checked(
        create(None, False, r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1")
    )
    acquired = False
    try:
        require(jobs.wait(handle, 0) == 0, "Active operation")
        acquired = True
        require(study.inputs(plan, physical) == initial, "Drift before ownership")
        prior = None if route or not physical else study.linked_route(plan, commit, review)
        folder.mkdir()
        print(folder, flush=True)
        record = dict(
            schema_version="locolemotion_feedback_attempt_v5" if study is stock else study.ATTEMPT,
            archive_relative_path=identity,
            ledger_scope=plan["ledger_scope"],
            source_commit=commit,
            tool_bindings={k: sha(v) for k, v in tools.items()},
            declaration_sha256=sha(study.PLAN),
            bindings=bindings,
            physical_launch_requested=physical,
            synthetic=not physical,
            zero_world_gate_passed=False,
            physical_started=False,
            safety_controls={},
            adapter_controls={},
            route=route,
            review=review,
            route_binding=prior,
            controller_wall_s={},
            completed_stages=[],
            wall_by_stage_s={},
            started_cells=[],
            observations={},
            errors={},
            dispositions={k: "not_started" for k in (study.keys(route) if signed else study.keys())},
            source_runtime_unchanged=False,
            ok=False,
            model_trained=False,
            training_data_authority=False,
            equivalence_authority=False,
            physical_acceptance_authority=False,
            release_authority=False,
        )
        tick = time.monotonic()
        try:
            write_new(folder / "declaration.json", dict(record, plan=plan))
            execute(folder, plan, record, initial, study)
            record["ok"] = True
            record["source_runtime_unchanged"] = True
        except BaseException as err:
            record["error"] = type(err).__name__ + ": " + str(err)
        finally:
            record["claimed_worlds"] = sorted(
                path.parent.name for path in folder.glob("motion-*/world-claimed.txt")
            )
            record["world_limit"] = (plan["route_worlds" if route else "main_worlds"] if signed else plan["worlds_per_role"])
            record["wall_s"] = time.monotonic() - tick
            # Keep the historical owner clock. Cost the complete inventory separately.
            scan = time.monotonic_ns()
            record["artifacts"] = inventory(folder)
            if record["schema_version"] in ("locolemotion_jolt_lean_attempt_v1", "locolemotion_timed_return_attempt_v1", "locolemotion_plant_return_attempt_v1",
                                             "locolemotion_neutral_return_attempt_v4", "locolemotion_cycle_watch_attempt_v2",
                                           "locolemotion_wave_tail_attempt_v1", "locolemotion_wave_ramp_attempt_v3",
                                           "locolemotion_rapier_landing_attempt_v2",
                                           "locolemotion_jolt_landing_attempt_v3",
                                             "locolemotion_reach_return_attempt_v1"):
                record["inventory_ns"] = time.monotonic_ns() - scan
            write_new(folder / "receipt.json", record)
        print(
            json.dumps(
                dict(
                    id=identity,
                    ok=record["ok"],
                    motion=record["physical_started"],
                    cells=record["dispositions"],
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--route", action="store_true")
    parser.add_argument("--verified-route")
    args = parser.parse_args()
    raise SystemExit(0 if run_once(args.run, args.route or not args.run, args.verified_route) else 1)
