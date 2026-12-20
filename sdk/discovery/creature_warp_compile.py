"""Isolated compilation diagnostic. This entry point never builds a physical world."""
import argparse
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE / "creature_warp_compile_v1.json"
ARCHIVE = ROOT.parent / "SporeSpore_Evidence"
MODES = ["NOT_GUARANTEED","RUN_TO_RUN"]


def require(ok,message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def write(p,value):
    with p.open("xb") as f:
        f.write(json.dumps(value,indent=2,allow_nan=False).encode()+b"\n")


def runtime(plan):
    require(plan["mode_order"]==MODES and plan["device"]=="cuda:0"
            and plan["modules"]==["mujoco_warp._src.sensor"] and plan["timeout_s"]==600,
            "Compiler diagnostic scope")
    require(digest(Path(sys.executable))==plan["interpreter"],"Compiler interpreter")
    for name,version in plan["packages"].items():
        require(metadata.version(name)==version,"Compiler dependency "+name)
    base=(Path(sys.prefix)/"Lib/site-packages").resolve()
    for file,value in plan["package_files"].items():
        path=(base/file).resolve(strict=True)
        require(path.is_relative_to(base) and digest(path)==value,"Compiler source "+file)


def check_inputs(plan):
    # Check the published query and the exact parent study before either arm.
    prior = ROOT / "sdk/discovery/creature_packed_readback_native_result_v2.json"
    expected = [HERE/"creature_warp_compile.py",HERE/"test_creature_warp_compile.py",prior]
    require(plan["prerequisite"]==prior.relative_to(ROOT).as_posix()
            and plan["source_pins"]==[dict(path=p.relative_to(ROOT).as_posix(),
                sha256=digest(p),byte_length=p.stat().st_size) for p in expected],
            "Compile study input binding")
    study = read(prior)
    require(study["scores"]["signal"] is False and len(study["divergence_by_cell"])==36
            and study["default_changed"] is False, "Wrong compile study precursor")


def refusal(msg):
    return all(v in msg for v in ("_sensor_tactile","Deterministic mode","mixing","max","add","sensordata_out"))


def classify(entries):
    require([r["mode"] for r in entries]==MODES and all(r["effective_mode"]==r["mode"] and
            r["world_build_count"]==r["solver_steps"]==0 and type(r["compiled"]) is bool
            and r["stage"]=="load_module" and not r["physical_acceptance_authority"] for r in entries),
            "Compiler comparison incomplete")
    require(entries[0]["device"]==entries[1]["device"] and
            entries[0]["module_source"]==entries[1]["module_source"], "Mixed compiler environment")
    if not entries[0]["compiled"]:
        return "inconclusive_default"
    if entries[1]["compiled"]:
        return "both_compiled_no_physical_inference"
    if entries[1]["mixed_reduction"] and entries[1]["exception"]=="WarpCodegenError":
        return "run_to_run_sensor_codegen_refused"
    return "inconclusive_other_failure"


def leaf(mode):
    from contained_stage_owner_v2 import jobs
    plan=read(PLAN)
    require(jobs.current_in_job() and mode in MODES, "Compiler containment")
    dest=ARCHIVE/plan["id"]/mode
    require((dest/"contained.permit").is_file() and (dest.parent/"approved.json").is_file()
            and dest.resolve().parent.parent==ARCHIVE.resolve()
            and int((dest/"contained.permit").read_text())==os.getppid(), "Missing compile permit")
    gate=read(dest.parent/"approved.json")
    require(gate["plan"]==digest(PLAN) and gate["module"]==digest(HERE/"creature_warp_compile.py")
            and gate["controls_passed"]==plan["controls"] and "mujoco_warp" not in sys.modules,
            "Compiler preflight or import order")
    runtime(plan)
    check_inputs(plan)
    cache=dest/"warp-cache"
    cache.mkdir()
    import warp as wp
    require(wp.config.deterministic==wp.DeterministicMode.NOT_GUARANTEED,"Changed Warp default")
    wp.config.kernel_cache_dir=str(cache.resolve())
    wp.config.deterministic=getattr(wp.DeterministicMode,mode)
    wp.init()
    from mujoco_warp._src import sensor
    actual=wp.get_module_options(sensor)["deterministic"]
    device=wp.get_device(plan["device"])
    require(device.is_cuda and actual==wp.config.deterministic,"Compiler mode or device")
    report=dict(schema_version="locolemotion_warp_sensor_compile_arm_v1",ledger_scope=plan["ledger_scope"],
        mode=mode,effective_mode=actual.name,device=dict(alias=device.alias,name=device.name,arch=device.arch),
        module_source=digest(Path(sensor.__file__)),stage="load_module",compiled=False,
        world_build_count=0,solver_steps=0,physical_acceptance_authority=False,release_authority=False,
        training_data_authority=False,exception=None,mixed_reduction=False)
    require(report["module_source"]==plan["package_files"]["mujoco_warp/_src/sensor.py"],"Wrong sensor module")
    t=time.monotonic()
    try:
        wp.load_module(module=sensor,device=device)
        report["compiled"]=True
    except Exception as exc:
        traceback.print_exc()
        report.update(exception=type(exc).__name__,message_sha256=hashlib.sha256(str(exc).encode()).hexdigest(),
                      mixed_reduction=refusal(str(exc)))
    report["wall_s"]=time.monotonic()-t
    write(dest/"compile.json",report)
    runtime(plan)
    check_inputs(plan)


def run():
    import ctypes as C
    from ctypes import wintypes as W
    from run_contact_sequence_native_v2 import invoke, jobs
    from run_gpu_measurement_probe import source_identity
    from run_creature_native import inventory, status
    from run_residual_native import verify_tests
    plan=read(PLAN)
    require(plan["id"]=="sdk2-warp-sensor-compile-v1" and not status(), "Compiler owner identity")
    revision=source_identity(True)
    runtime(plan)
    check_inputs(plan)
    files=[PLAN,HERE/"creature_warp_compile.py",HERE/"test_creature_warp_compile.py",
           HERE/"run_contact_sequence_native_v2.py",HERE/"contained_stage_owner_v2.py",HERE/"run_creature_native.py",
           HERE/"run_gpu_measurement_probe.py",HERE/"run_residual_native.py"]
    def sources():
        return {p.relative_to(ROOT).as_posix():digest(p) for p in files}
    base=dict(schema_version="locolemotion_warp_sensor_compile_owner_v1",ledger_scope=plan["ledger_scope"],
            source_commit=revision,source_pins=sources(),archive_relative_path=plan["id"],
            world_build_count=0,solver_steps=0,launch_authority=False,release_authority=False,
            training_data_authority=False,physical_acceptance_authority=False)
    create=jobs.api("CreateMutexW",[C.c_void_p,W.BOOL,W.LPCWSTR],W.HANDLE)
    release=jobs.api("ReleaseMutex",[W.HANDLE])
    handle=jobs.checked(create(None,False,r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired=opened=False
    result=dict(base,ok=False,observations=[])
    dest=ARCHIVE/plan["id"]
    start=time.monotonic()
    try:
        require(jobs.wait(handle,0)==0,"Another operation owns the mutex")
        acquired=True
        dest.mkdir()
        opened=True
        write(dest/"declaration.json",dict(base,plan=plan))
        env=dict(PYTHONPATH=";".join(str(ROOT/p) for p in
                 ("sdk/discovery","sdk/conformance","sdk/explorer","sdk/python","sdk/adapters/mujoco","sdk")),
                 PYTHONIOENCODING="utf-8",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
        invoke([sys.executable,"-B","-m","unittest","-v","test_creature_warp_compile"],dest/"gate",120,env)
        verify_tests(dest/"gate",plan["controls"])
        write(dest/"approved.json",dict(plan=digest(PLAN),module=digest(files[1]),controls_passed=plan["controls"]))
        for mode in MODES:
            require(sources()==base["source_pins"] and not status(), "Compiler source drift")
            invoke([sys.executable,"-B",str(files[1]),"--mode",mode],dest/mode,plan["timeout_s"],env)
            result["observations"].append(read(dest/mode/"compile.json"))
        verdict=classify(result["observations"])
        runtime(plan)
        check_inputs(plan)
        require(sources()==base["source_pins"] and not status() and source_identity(True)==revision,"Compiler source changed")
        result.update(ok=True,disposition=verdict)
    except BaseException as exc:
        result["error"]=type(exc).__name__+": "+str(exc)
        raise
    finally:
        try:
            if opened:
                result["wall_s"]=time.monotonic()-start
                result["artifacts"]=inventory(dest)
                write(dest/"receipt.json",result)
        finally:
            if acquired:
                release(handle)
            jobs.close(handle)
    print(json.dumps(dict(id=plan["id"],sha256=digest(dest/"receipt.json"),disposition=verdict)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=MODES)
    options=parser.parse_args()
    if options.mode:
        leaf(options.mode)
    else:
        run()
