"""Two compile-only observations with an attested, contained launch path."""
import argparse
import hashlib
from pathlib import Path
import sys
import time
import traceback

from creature_warp_compile import (ARCHIVE,HERE,ROOT,MODES,require,digest,read,write,runtime,
                                   classify,refusal)
from creature_compile_permit import await_attestation,run_child

PLAN=HERE/"creature_warp_compile_v2.json"
ID="sdk2-warp-sensor-compile-v2"


def check_inputs(plan):
    prior=HERE/"creature_warp_compile_v1.json"
    predecessor=read(prior)
    require(plan["id"]==ID and plan["controls"]==18 and all(plan[k]==predecessor[k] for k in
            ("question","modules","mode_order","device","packages","interpreter","package_files",
             "control","decision","timeout_s","solver_steps","world_build_count")),"Changed compile comparison")
    names=[HERE/name for name in ("creature_warp_compile.py","test_creature_warp_compile.py",
           "creature_compile_permit.py","test_creature_compile_permit.py","creature_warp_compile_v2.py",
           "creature_warp_compile_v1.json","creature_warp_compile_result_v1.json",
           "creature_packed_readback_native_result_v2.json","run_contact_sequence_native_v2.py",
           "contained_stage_owner_v2.py","run_creature_native.py","run_gpu_measurement_probe.py","run_residual_native.py")]
    names.extend((ROOT/"sdk/explorer/showcase_owner.py",ROOT/"sdk/conformance/r10v_windows_job.py"))
    require(plan["source_pins"]==[dict(path=p.relative_to(ROOT).as_posix(),sha256=digest(p),
            byte_length=p.stat().st_size) for p in names],"Changed compiler or launch owner")
    before=read(HERE/"creature_warp_compile_result_v1.json")
    require(before["status"]=="invalid_before_compilation" and not before["scientific_result_available"]
            and before["declaration"]["sha256"]==digest(prior),"Prior compiler disposition")


def leaf(mode):
    plan=read(PLAN)
    require(mode in MODES and plan["id"]==ID,"Compiler mode")
    dest=ARCHIVE/ID/mode
    require(dest.resolve().parent.parent==ARCHIVE.resolve()
            and (dest.parent/"approved.json").is_file(),"Unapproved directory")
    await_attestation(dest,mode,digest(PLAN))
    gate=read(dest.parent/"approved.json")
    require(gate["plan"]==digest(PLAN) and gate["module"]==digest(Path(__file__))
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
    require(plan["id"]==ID and not status(), "Compiler owner identity")
    revision=source_identity(True)
    runtime(plan)
    check_inputs(plan)
    files=[PLAN,Path(__file__).resolve(),*[ROOT/x["path"] for x in plan["source_pins"]]]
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
        artifacts=dest/"gate-artifacts"
        artifacts.mkdir()
        invoke([sys.executable,"-B","-m","unittest","-v","test_creature_warp_compile","test_creature_compile_permit"],
               dest/"gate",120,dict(env,EXPLORER_TEST_OUTPUT=str(artifacts)))
        verify_tests(dest/"gate",plan["controls"])
        write(dest/"approved.json",dict(plan=digest(PLAN),module=digest(files[1]),controls_passed=plan["controls"]))
        for mode in MODES:
            require(sources()==base["source_pins"] and not status(), "Compiler source drift")
            run_child([sys.executable,"-B",str(files[1]),"--mode",mode],
                      dest/mode,plan["timeout_s"],env,mode,digest(PLAN))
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
