"""Bounded readback of a completed stride panel, on immutable measured inputs."""

from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from creature_feedback_replay import identity

WIDTH = 4
LIMIT = 900
# Only the long early-response reader uses this allowance. The pilot and
# all other schedules retain their existing 900 second partition limit.
EARLY_MAIN_LIMIT = 5400
ENTRY = "from creature_stride_transfer_jobs import read_partition; read_partition()"
METERED_DROP_ENTRY = "from creature_jolt_landing_jobs import read_partition; read_partition()"
DROP_ENTRY = "from creature_rapier_landing_jobs import read_partition; read_partition()"
TAIL_ENTRY = "from creature_wave_tail_jobs import read_partition; read_partition()"
EARLY_ENTRY = "from creature_jolt_lean_jobs import read_partition; read_partition()"
RAMP_ENTRY = "from creature_wave_ramp_jobs import read_partition; read_partition()"
NEUTRAL_ENTRY = "from creature_neutral_return_jobs import read_partition; read_partition()"
REACH_ENTRY = "from creature_reach_return_jobs import read_partition; read_partition()"
PLANT_ENTRY = "from creature_plant_return_jobs import read_partition; read_partition()"
TIMED_ENTRY = "from creature_timed_return_jobs import read_partition; read_partition()"
LEAN_ENTRY = "from creature_lean_return_jobs import read_partition; read_partition()"
ROOT = Path("../SporeSpore_Evidence")
STAGES = ("leaf.json", "cleanup.json", "contained.permit", "stdout.log", "stderr.log")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def directory():
    root = ROOT.resolve(strict=True)
    assert root == Path("L:/LoColemotion/SporeSpore_Evidence")
    return root


def divide(names, route, *, lean=False, timed=False, plant=False, landing=False, early=False):
    """Use the registered order for each image, then restore that order at merge."""
    assert type(route) is type(lean) is type(timed) is bool and (not timed or lean)
    assert type(plant) is bool and (not plant or lean and not timed)
    assert type(landing) is bool and (not landing or not (lean or timed or plant))
    assert type(early) is bool and (not early or not (lean or landing or timed or plant))
    assert len(names) == ((24 if route else 96) if early else (16 if route else 56) if landing else (8 if route else 32) if plant or timed else (6 if route else 24) if lean else (16 if route else 64))
    assert len(set(names)) == len(names)
    assert all(type(n) is str and n and n not in (".", "..") and Path(n).name == n for n in names)
    return [names[j::WIDTH] for j in range(WIDTH)]


def collect(ids, route, rows, *, lean=False, timed=False, plant=False, tail=False, landing=False, early=False):
    assert type(tail) is bool and (not tail or lean and not (plant or timed))
    assert len(rows) == WIDTH
    result = {}
    for group, entries in zip(divide(ids, route, lean=lean, timed=timed, plant=plant, landing=landing, early=early), rows, strict=True):
        assert sorted(entries) == sorted(group)
        for k in group:
            row = entries[k]
            assert set(row) == {"signals", "grade", "trace", "count"}
            assert type(row["count"]) is int and row["count"] == (264 if landing else (1560 if route else 2160) if tail else
                                         (300 if early else 1200 if lean else 209) if route else 1440)
            assert len(row["signals"]) == row["count"] + 1
            assert isinstance(row["grade"], dict) and k not in result
            result[k] = row
    assert set(result) == set(ids)
    return {k: result[k] for k in ids}


def ordered_digest(study):
    # Frame cells separately to keep the join smaller than a second copy of the full panel.
    return digest(identity([[k, digest(identity(row))] for k, row in study.items()]))


def require_repetition(rows, reference):
    assert list(rows) == list(reference)
    for k, row in rows.items():
        assert identity(row) == identity(reference[k]), k
    return ordered_digest(reference)


def last_sample(counts):
    assert all(type(x) is int and x >= 0 for x in counts.values())
    assert counts["total"] > 0 and not counts["active"]
    return counts["user"] + counts["kernel"]


def reconstruct_delivery(packet, samples, case, experiment, meter, plant, timed, neutral, tail=False, ramp=False, early=False):
    assert type(tail) is bool and (not tail or not (plant or timed or neutral))
    assert type(ramp) is bool and (not ramp or tail)
    assert type(early) is bool and early == (packet.get("schema_version") == "locolemotion_jolt_lean_input_v1")
    assert not early or (packet["host"] == "godot_jolt" and not (plant or timed or neutral or tail or ramp))
    assert ramp == (packet.get("schema_version") == "locolemotion_wave_ramp_input_v1")
    assert tail == (packet.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1"))
    """Select one telemetry reader for serial and partitioned reconstruction."""
    assert all(type(x) is bool for x in (plant, timed, neutral)) and sum((plant, timed, neutral)) <= 1
    assert neutral == (packet.get("schema_version") == "locolemotion_neutral_return_input_v1")
    reader = experiment if tail or neutral or plant or timed else meter
    return reader.reconstruct(packet, samples, case)


def read_partition(*, lean=False, timed=False, plant=False, reach=False, neutral=False, tail=False, ramp=False, early=False):
    path, expected, part = sys.argv[1:]
    rows = partition_rows(Path(path), expected, int(part), lean=lean, timed=timed, plant=plant,
                          reach=reach, neutral=neutral, tail=tail, ramp=ramp, early=early)
    sys.stdout.buffer.write(identity(rows))


def partition_rows(binding, expected, part, *, lean=False, timed=False, plant=False, reach=False,
                   neutral=False, tail=False, ramp=False, early=False):
    """Use the same contained reader on a new panel or an immutable regression fixture."""
    assert type(ramp) is bool and (not ramp or tail)
    assert type(tail) is bool and (not tail or lean and not (neutral or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (reach or plant or timed))
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    from r10v_windows_job import current_in_job
    from check_creature_feedback import marker, reconstruct_shutdown
    from creature_batch import bridge
    from creature_feedback_replay import replay, recount, source_words, messages, survey, STATE, COMMAND
    import creature_jolt_reconstruction as meter
    if early:
        import check_creature_jolt_lean_replay as check
    elif ramp:
        import check_creature_wave_ramp_replay as check
    elif tail:
        import check_creature_wave_tail_replay as check
    elif neutral:
        import check_creature_neutral_return_replay as check
    elif plant:
        import check_creature_plant_return_replay as check
    elif timed:
        import check_creature_timed_return_replay as check
    elif lean:
        import check_creature_lean_return_replay as check
    else:
        import check_creature_stride_transfer_replay as check

    assert not sys.flags.optimize and current_in_job()
    assert type(part) is int and 0 <= part < WIDTH and binding.name == "bindings.json"
    assert binding.resolve(strict=True) == binding and binding.parent.parent == directory()
    raw_input = binding.read_bytes()
    assert digest(raw_input) == expected
    payload = json.loads(raw_input)
    home = directory() / payload["archive"]
    assert home.parent == directory() and home.resolve(strict=True) == home
    assert binding.parent.name == "workers-" + payload["reader"]
    assert digest((home / "receipt.json").read_bytes()) == payload["receipt"]
    image = Path(payload["library"])
    assert image.resolve(strict=True) == image and image.is_relative_to(directory())
    assert digest(image.read_bytes()) == payload["image"]
    core = bridge.LocomotionCore(image)
    route = payload["route"]
    results = {}
    for k in divide(payload["order"], route, lean=lean, timed=timed, plant=plant, early=early)[part]:
        cell = payload["cells"][k]
        packet, case = cell["request"], cell["report"]
        assert packet["controller_sha256"] == payload["image"] and packet["attempt_id"] == home.name
        assert packet["source_commit"] == payload["source"] and packet["cell_id"] == k
        assert packet["seed"] == 1062259 and packet["arm"] == "rise_mid" and not packet["validate_only"]
        assert packet["decisions"] == ((1560 if route else 2160) if tail else
                                         (300 if early else 1200 if lean else 209) if route else 1440)
        assert packet["assignment"]["profile"] == payload["profile"]
        assert packet["schema_version"] == ("locolemotion_jolt_lean_input_v1" if early
                                             else "locolemotion_wave_ramp_input_v1" if ramp
                                            else "locolemotion_wave_tail_input_v1" if tail
                                             else "locolemotion_neutral_return_input_v1" if neutral
                                             else "locolemotion_reach_return_input_v1" if reach
                                             else "locolemotion_plant_return_input_v1" if plant
                                             else "locolemotion_timed_return_input_v1" if timed
                                             else "locolemotion_lean_return_input_v1" if lean
                                             else "locolemotion_stride_transfer_input_v1")
        assert not lean or packet["host"] == "rapier_parry"
        path = "motion-" + k
        where = home / path
        assert where.resolve(strict=True) == where and where.parent == home
        original = (home / (path + ".json")).read_bytes()
        canonical = source_words(packet) if packet["host"] == "godot_jolt" else packet
        assert digest(original) == cell["packet_sha256"] and identity(canonical) == original
        assert (where / "world-claimed.txt").read_text() == packet["name"]
        metadata = marker(home, path, "LOCO_ROUTE_RESULT ")
        assert metadata == case["metadata"] and metadata["engine"] == packet["host"]
        if packet["host"] == "godot_jolt":
            reconstruct_shutdown((where / "stdout.log").read_text(encoding="utf8"), packet)
        raw, full, stamps = messages(where, packet, metadata)
        solved = reconstruct_delivery(full, raw["samples"], case, check, meter, plant, timed, neutral, tail, ramp, early)
        version = payload["instrumented"] if solved is not None else payload["stock"]
        views, failed = survey(k, full, raw, case["delivery"], version, solved, signed=packet["envelope"])
        codes, first, condition = replay(full, where, core, payload["profile"], views, stamps, raw)
        grade = recount(full, views, raw, codes, first, condition, case, route, solved)
        trace = None
        if packet["host"] == "godot_jolt":
            trace = meter.streams(where, raw, case)
            grade["solved_motors"] = solved
        grade["stride"] = check.windows(full, views, raw, failed, codes, first, condition,
                                        case, route, solved, grade)
        grade["activation"] = check.switches(views, case, packet) if plant or timed else check.switches(views, case)
        grade["tracking"] = case["screen"]["raw_tracking"]
        fields = STATE + COMMAND + ("position", "schedule", "observed_input")
        if lean:
            fields += ("native_sample",)
        signals = [{f: view[f] for f in fields if f in view} for view in views]
        results[k] = dict(grade=grade, signals=signals, count=len(codes), trace=trace)
        del raw, views
    return results


class _Accounting(ctypes.Structure):
    _fields_ = [(k, ctypes.c_int64) for k in ("user", "kernel", "last_user", "last_kernel")] + [
        (k, wintypes.DWORD) for k in ("faults", "total", "active", "terminated")
    ]


def command(binding, sha, instance, *, lean=False, timed=False, plant=False, reach=False, neutral=False, tail=False, landing=False, metered=False, ramp=False, early=False):
    assert type(early) is bool and (not early or not (landing or lean or neutral or tail or plant or timed or reach))
    assert type(metered) is bool and (not metered or landing is True)
    assert type(landing) is bool and (not landing or not (tail or lean or timed or plant or reach or neutral))
    assert type(ramp) is bool and (not ramp or tail)
    assert type(tail) is bool and (not tail or lean and not (neutral or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (reach or plant or timed))
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    assert type(plant) is bool and (not plant or lean and not timed)
    entry = (EARLY_ENTRY if early else METERED_DROP_ENTRY if metered else DROP_ENTRY if landing else RAMP_ENTRY if ramp else TAIL_ENTRY if tail else NEUTRAL_ENTRY if neutral else REACH_ENTRY if reach else PLANT_ENTRY if plant
             else TIMED_ENTRY if timed else LEAN_ENTRY if lean else ENTRY)
    return [sys.executable, "-B", "-c", entry, str(binding), sha, str(instance)]


def account(leaf, deadline):
    from contained_stage_owner_v2 import jobs

    stats = _Accounting()
    while True:
        jobs.checked(jobs.query(leaf.job.handle, 1, ctypes.byref(stats), ctypes.sizeof(stats), None))
        if not stats.active:
            return {k: int(getattr(stats, k)) for k, _ in stats._fields_}
        assert time.monotonic() < deadline
        time.sleep(.01)


def execute(area, binding, sha, deadline, *, lean=False, timed=False, plant=False, reach=False, neutral=False, tail=False, landing=False, metered=False, ramp=False, early=False):
    assert type(early) is bool and (not early or not (landing or lean or neutral or tail or plant or timed or reach))
    assert type(metered) is bool and (not metered or landing is True)
    assert type(landing) is bool and (not landing or not (tail or lean or timed or plant or reach or neutral))
    assert type(ramp) is bool and (not ramp or tail)
    assert type(tail) is bool and (not tail or lean and not (neutral or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (reach or plant or timed))
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    from contained_stage_owner_v2 import OwnedChild, jobs
    from run_contact_sequence_native_v2 import validate_cleanup

    env = {key: os.environ[key] for key in (
        "PYTHONPATH", "QUADRUPED_TEST_CORE", "PORTABLE_BATCH_BASELINE_CORE", "SPORESPORE_LOCOMOTION_LIBRARY",
        "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "PYTHONIOENCODING",
    )}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key in ("TEMP", "TMP", "TMPDIR"):
        env[key] = str(directory().parent / "test-scratch")

    def one(slot):
        folder = area / f"part-{slot}"
        folder.mkdir()
        request = command(binding, sha, slot, lean=lean, timed=timed, plant=plant, reach=reach, neutral=neutral, tail=tail, landing=landing, metered=metered, ramp=ramp, early=early)
        child = OwnedChild(request, Path.cwd(), env, folder)
        try:
            remaining = deadline - time.monotonic()
            assert remaining > 0
            code = child.process.wait(timeout=remaining)
            assert code == 0, (folder / "stderr.log").read_text(encoding="utf8")[-500:]
            ended = account(child, deadline)
        finally:
            child.close()
        validate_cleanup(json.loads((folder / "cleanup.json").read_bytes()))
        assert json.loads((folder / "leaf.json").read_bytes())["command"] == request
        assert (folder / "contained.permit").read_text().strip() == str(child.process.pid)
        assert not (folder / "stderr.log").read_bytes()
        payload = (folder / "stdout.log").read_bytes()
        values = json.loads(payload)
        assert payload == identity(values)
        return dict(slot=slot, pid=child.process.pid, cpu_100ns=last_sample(ended), jobs=ended,
                    output=digest(payload)), values

    create = jobs.api("CreateMutexW", [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR], wintypes.HANDLE)
    release = jobs.api("ReleaseMutex", [wintypes.HANDLE])
    mutex = jobs.checked(create(None, False, r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    owned = False
    try:
        assert jobs.wait(mutex, 0) in (0, 128)
        owned = True
        with ThreadPoolExecutor(max_workers=WIDTH) as pool:
            return list(pool.map(one, range(WIDTH)))
    finally:
        if owned:
            assert release(mutex)
        jobs.close(mutex)


def job_files(area):
    content = {}
    names = {"bindings.json"} | {f"part-{i}/{f}" for i in range(WIDTH) for f in STAGES}
    for f in sorted(area.rglob("*")):
        assert f.resolve(strict=True) == f and f.is_relative_to(area)
        if f.is_file():
            with f.open("rb") as handle:
                sha = hashlib.file_digest(handle, "sha256").hexdigest()
            content[f.relative_to(area).as_posix()] = dict(sha256=sha, byte_length=f.stat().st_size)
    assert set(content) == names
    return content


def check_reader_name(reader, owner):
    prefix = owner + "-verification-"
    assert reader.startswith(prefix) and len(reader) == len(prefix) + 32 and Path(reader).name == reader
    assert all(x in "0123456789abcdef" for x in reader[len(prefix):])


def ready(owner, ids):
    assert owner["ok"] and owner["source_runtime_unchanged"] and owner["physical_started"]
    assert owner["started_cells"] == ids and not owner["errors"]
    assert set(owner["observations"]) == set(ids) == set(owner["packets"])
    assert owner["dispositions"] == {k: "observed" for k in ids}


def run(home, packets, profiles, library, record, plan, route, *, lean=False, timed=False, plant=False, reach=False, neutral=False, tail=False, landing=False, metered=False, ramp=False, early=False):
    assert type(early) is bool and (not early or not (landing or lean or neutral or tail or plant or timed or reach))
    assert type(metered) is bool and (not metered or landing is True)
    assert type(landing) is bool and (not landing or not (tail or lean or timed or plant or reach or neutral))
    assert type(ramp) is bool and (not ramp or tail)
    assert type(tail) is bool and (not tail or lean and not (neutral or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (reach or plant or timed))
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    """Run exactly four replays of disjoint cases. Never construct a simulator."""
    home = home.resolve(strict=True)
    ids = list(packets)
    divide(ids, route, lean=lean, timed=timed, plant=plant, landing=landing, early=early)
    assert timed == (plan.get("schema_version") == "locolemotion_timed_return_design_v1")
    assert reach == (plan.get("schema_version") in ("locolemotion_reach_return_design_v1",
                                                     "locolemotion_cycle_watch_design_v2"))
    assert (plant and not reach) == (plan.get("schema_version") == "locolemotion_plant_return_design_v1")
    assert metered == (plan.get("schema_version") == "locolemotion_jolt_landing_design_v3")
    assert landing == (metered or plan.get("schema_version") == "locolemotion_rapier_landing_design_v2")
    assert early == (plan.get("schema_version") == "locolemotion_jolt_lean_design_v1")
    assert ramp == (plan.get("schema_version") == "locolemotion_wave_ramp_design_v3")
    assert tail == (plan.get("schema_version") in ("locolemotion_wave_tail_design_v1", "locolemotion_wave_ramp_design_v3"))
    assert neutral == (plan.get("schema_version") == "locolemotion_neutral_return_design_v4")
    assert (lean and not timed and not plant and not neutral and not tail) == (
        plan.get("schema_version") == "locolemotion_lean_return_design_v1")
    ready(record, ids)
    assert home.name == plan["route" if route else "id"] and home.parent == directory()
    assert record["route"] is route and record["physical_launch_requested"]
    assert plan["reader_schedule"]["width"] == WIDTH
    assert plan["reader_schedule"]["limit_s"] == (EARLY_MAIN_LIMIT if early else LIMIT)
    if early:
        assert plan["reader_schedule"]["route_limit_s"] == LIMIT
    temp = Path(os.environ["TMP"])
    check_reader_name(temp.name, home.name)
    assert temp.parent == directory() and temp.resolve(strict=True) == temp
    area = directory() / ("workers-" + temp.name)
    area.mkdir()
    assert area.resolve() == area and area.parent == directory()
    library = library.resolve(strict=True)
    assert library.is_relative_to(directory()) and digest(library.read_bytes()) == plan["controller_sha256"]
    assert list(profiles) == (["drop"] if landing else ["rise_mid"])
    binding = area / "bindings.json"
    receipt = digest((home / "receipt.json").read_bytes())
    cells = {k: dict(request=p, report=record["observations"][k],
                     packet_sha256=record["packets"][k]) for k, p in packets.items()}
    payload = dict(archive=home.name, source=record["source_commit"], reader=temp.name,
                   order=ids, route=route, receipt=receipt, library=str(library),
                   image=plan["controller_sha256"], cells=cells, profile=profiles["drop" if landing else "rise_mid"],
                   instrumented=plan["instrumented_version"], stock=plan["godot_version"])
    encoded = identity(payload)
    with binding.open("xb") as stream:
        stream.write(encoded)
    started = time.perf_counter_ns()
    deadline = time.monotonic() + (EARLY_MAIN_LIMIT if early and not route else LIMIT)
    jobs = execute(area, binding, digest(encoded), deadline, lean=lean, timed=timed, plant=plant, reach=reach, neutral=neutral, tail=tail, landing=landing, metered=metered, ramp=ramp, early=early)
    merged = collect(ids, route, [x[1] for x in jobs], lean=lean, timed=timed, plant=plant, tail=tail, landing=landing, early=early)
    signature = ordered_digest(merged)
    elapsed = time.perf_counter_ns() - started
    assert time.monotonic() <= deadline
    assert binding.read_bytes() == encoded and digest((home / "receipt.json").read_bytes()) == receipt
    audit = dict(width=WIDTH, phase="route" if route else "main", inputs=digest(encoded), jobs=[x[0] for x in jobs],
                 outputs=signature, serial=None, elapsed_ns=elapsed, archive=area.name, files=job_files(area))
    return audit, merged


def verify_audit(audit, route, reader, *, early=False):
    assert type(early) is bool and type(route) is bool
    limit = EARLY_MAIN_LIMIT if early and not route else LIMIT
    assert audit["width"] == len(audit["jobs"]) == WIDTH
    assert audit["phase"] == ("route" if route else "main")
    assert audit["archive"] == "workers-" + reader
    assert audit["serial"] == (audit["outputs"] if route else None)
    assert type(audit["elapsed_ns"]) is int and 0 < audit["elapsed_ns"] <= limit * 10**9
    for value in (audit["inputs"], audit["outputs"]):
        assert type(value) is str and len(value) == 64 and bytes.fromhex(value).hex() == value
    for slot, entry in enumerate(audit["jobs"]):
        assert type(entry["slot"]) is int and entry["slot"] == slot
        assert type(entry["pid"]) is int and entry["pid"] > 0
        assert last_sample(entry["jobs"]) == entry["cpu_100ns"]


def recheck(proof, reader, *, lean=False, timed=False, plant=False, reach=False, neutral=False, tail=False, landing=False, metered=False, ramp=False, early=False):
    assert type(early) is bool and (not early or not (landing or lean or neutral or tail or plant or timed or reach))
    assert type(metered) is bool and (not metered or landing is True)
    assert type(landing) is bool and (not landing or not (tail or lean or timed or plant or reach or neutral))
    assert type(ramp) is bool and (not ramp or tail)
    assert type(tail) is bool and (not tail or lean and not (neutral or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (reach or plant or timed))
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    """Rehash all child files and the ordered join when linking a prior reader."""
    from run_contact_sequence_native_v2 import validate_cleanup

    owner = proof["archive_relative_path"]
    check_reader_name(reader, owner)
    route = proof["route"]
    assert type(route) is bool and proof["complete"] and proof["physical_started"]
    audit = proof["partition"]
    verify_audit(audit, route, reader, early=early)
    area = directory() / audit["archive"]
    assert area.parent == directory() and area.resolve(strict=True) == area
    paths = job_files(area)
    assert audit["files"] == paths and paths["bindings.json"]["sha256"] == audit["inputs"]
    binding = area / "bindings.json"
    payload = json.loads(binding.read_bytes())
    assert payload["reader"] == reader and payload["archive"] == owner and payload["route"] is route
    assert payload["source"] == proof["source_commit"] and payload["receipt"] == proof["receipt"]["sha256"]
    record = json.loads((directory() / owner / "receipt.json").read_bytes())
    ids = payload["order"]
    ready(record, ids)
    assert set(ids) == set(payload["cells"]) == set(proof["verified"])
    children = []
    for slot, entry in enumerate(audit["jobs"]):
        child = area / f"part-{slot}"
        request = json.loads((child / "leaf.json").read_bytes())
        assert request["command"] == command(binding, audit["inputs"], slot, lean=lean, timed=timed, plant=plant, reach=reach, neutral=neutral, tail=tail, landing=landing, metered=metered, ramp=ramp, early=early)
        assert (child / "contained.permit").read_text().strip() == str(entry["pid"])
        assert not (child / "stderr.log").read_bytes()
        validate_cleanup(json.loads((child / "cleanup.json").read_bytes()))
        assert paths[f"part-{slot}/stdout.log"]["sha256"] == entry["output"]
        children.append(json.loads((child / "stdout.log").read_bytes()))
    return verify_join(proof, record, payload, children, lean=lean, timed=timed, plant=plant, tail=tail, landing=landing, metered=metered, ramp=ramp, early=early)


def verify_join(proof, record, payload, children, *, lean, timed, plant, tail, landing=False, metered=False, ramp=False, early=False):
    assert type(metered) is bool and (not metered or landing is True)
    """Bind the retained worker outputs to the same command horizon used for the first read."""
    ids = payload["order"]
    audit = proof["partition"]
    route = proof["route"]
    assert type(early) is bool and (not early or not (landing or lean or tail or plant or timed))
    assert all((payload["cells"][k]["request"]["schema_version"] == "locolemotion_jolt_lean_input_v1") == early
               for k in ids)
    assert type(ramp) is bool and (not ramp or tail and not landing)
    assert all((payload["cells"][k]["request"]["schema_version"] == "locolemotion_wave_ramp_input_v1") == ramp
               for k in ids)
    assert all((payload["cells"][k]["request"]["schema_version"] == "locolemotion_wave_tail_input_v1") == (tail and not ramp)
               for k in ids)
    assert all((payload["cells"][k]["request"]["schema_version"] == "locolemotion_jolt_landing_input_v3") == metered
               for k in ids)
    assert all((payload["cells"][k]["request"]["schema_version"] == "locolemotion_rapier_landing_input_v2") == (landing and not metered)
               for k in ids)
    rebuilt = collect(ids, route, children, lean=lean, timed=timed, plant=plant, tail=tail, landing=landing, early=early)
    assert ordered_digest(rebuilt) == audit["outputs"]
    for k, row in rebuilt.items():
        assert identity(proof["verified"][k]) == identity(row["grade"])
        assert identity(payload["cells"][k]["report"]) == identity(record["observations"][k])
        assert payload["cells"][k]["packet_sha256"] == record["packets"][k]
    assert sum(v["count"] for v in rebuilt.values()) == proof["controls"]
    return audit["outputs"]
