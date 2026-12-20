"""Exclusive development owner for six physical command routes or immutable synthetic checks."""
import argparse
import hashlib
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
from creature_command_contract import (PLAN, PROBE, GATES, inputs, fresh_packets, matches_gate, projection)
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import jobs, invoke, validate_cleanup
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load, marker
from run_creature_native import inventory
from run_residual_native import verify_tests

RUST_MODULE="locomotion::creature_command_route::"


def project(folder, plan):
    site = folder/"isolated"
    site.mkdir()
    for path in [PROBE, *plan["godot_dependencies"]]:
        dest = site/path
        require(dest.resolve().is_relative_to(site.resolve()), "Project path escaped")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as out:
            out.write((ROOT/path).read_bytes())
        require(sha(dest) == sha(ROOT/path), "Adapter copy differs")
    with (site/"project.godot").open("x",encoding="utf8",newline="\n") as p:
        p.write('config_version=5\n[application]\nconfig/name="Locomotion command route"\n[physics]\ncommon/physics_ticks_per_second=120\n3d/physics_engine="Jolt Physics"\n3d/default_gravity=9.8\n3d/default_gravity_vector=Vector3(0, -1, 0)\n')
    return site



def rust_image(folder,tools,record,run):
    target = ROOT/"sdk/target"/("command-"+folder.name)
    require(not target.exists(), "Build identity consumed")
    where = run("build",[tools["cargo.exe"],"test","--lib","--offline","--locked","--no-run",
                "--jobs","2","-p","sporespore-rapier-adapter","--manifest-path","sdk/Cargo.toml",
                "--message-format=json","--target-dir",target],1800)
    products = [json.loads(s) for s in (where/"stdout.log").read_bytes().splitlines() if s.strip()]
    exes = [Path(q["executable"]) for q in products if q.get("executable") and
            q["target"]["name"] == "sporespore_rapier_adapter" and q["profile"]["test"]]
    require(len(exes) == 1 and exes[0].resolve().is_relative_to(target.resolve()),
            "Missing or crossed Rust test binary")
    image = folder/"rapier-cap-check.exe"
    with image.open("xb") as out:
        out.write(exes[0].read_bytes())
    record["image_sha256"] = sha(image)
    require(sha(exes[0]) == record["image_sha256"], "Rust image copy")

    return image


def python_controls(folder,record,run):
    # Carry the original CPU development controls forward, including the
    # inherited baseline image for the first three suites.
    core=os.environ["QUADRUPED_TEST_CORE"]
    baseline=os.environ["PORTABLE_BATCH_BASELINE_CORE"]
    for index,(name,module,count) in enumerate(GATES):
        artifacts=folder/(name+"-artifacts")
        artifacts.mkdir()
        lib=baseline if index<3 else core
        env=dict(PYTHONPATH=os.environ["PYTHONPATH"],EXPLORER_TEST_OUTPUT=str(artifacts),
                 QUADRUPED_TEST_CORE=lib,SPORESPORE_LOCOMOTION_LIBRARY=lib,PORTABLE_BATCH_BASELINE_CORE=baseline)
        target=run(name+"-gate",[sys.executable,"-B","-m","unittest","-v",module],900,env)
        verify_tests(target,count)
        record["safety_controls"][name]=count


def command(folder,tools,image,site,packet,prefix,record):
    host=packet["host"]
    validate=packet["validate_only"]
    ident=prefix+packet["cell_id"]
    leaf=folder/ident
    path=folder/(ident+".json")
    with path.open("xb") as dest:
        dest.write(projection(packet))
    digest=sha(path)
    if not validate:
        require(digest==record["packets"][packet["cell_id"]],"Changed packet")
    env=dict(PYTHONPATH=os.environ["PYTHONPATH"],LOCO_ROUTE_INPUT=str(path),
             LOCO_ROUTE_LEAF=str(leaf),LOCO_ROUTE_SHA256=digest)
    if host=="mujoco":
        args=[tools["python"],"-B",D/"creature_command_cpu.py"]
    elif host=="rapier_parry":
        require(sha(image)==record["image_sha256"],"Changed Rapier binary")
        name="route_controls" if validate else "command_route"
        args=[image,RUST_MODULE+name,"--ignored","--exact","--nocapture","--test-threads=1"]
    else:
        require(host=="godot_jolt" and all(sha(site/k)==v for k,v in record["project"].items()),
                "Changed Jolt binding")
        local=folder/(ident+"-home")
        local.mkdir()
        env.update(APPDATA=str(local),LOCALAPPDATA=str(local))
        args=[tools["Godot_v4.7-stable_win64_console.exe"],"--headless","--path",site,
              "--log-file",folder/(ident+".log"),"--script","res://"+PROBE]
    return ident,args,env


def child(run,folder,tools,image,site,packet,record):
    validate=packet["validate_only"]
    prefix="probe-" if validate else "motion-"
    label,args,env=command(folder,tools,image,site,packet,prefix,record)
    if not validate:
        require(not (folder/label).exists() and packet["cell_id"] not in record["started_cells"],
                "Duplicate launch")
        record["started_cells"].append(packet["cell_id"])
        record["physical_started"]=True
    where=run(label,args,180,env)
    require(sha(env["LOCO_ROUTE_INPUT"])==env["LOCO_ROUTE_SHA256"],"Input changed during launch")
    raw=(where/"stdout.log").read_text(encoding="utf8")
    require("ERROR" not in raw and not (where/"stderr.log").read_bytes().strip(),"Unexpected host diagnostic")
    if packet["host"]=="rapier_parry":
        require("test result: ok. 1 passed; 0 failed" in raw,"Rust test not executed")
    m=marker(where/"stdout.log","LOCO_ROUTE_CHECK " if validate else "LOCO_ROUTE_RESULT ")
    ticket=where/"world-claimed.txt"
    if validate:
        require(not ticket.exists() and m==dict(body=packet["name"],worlds=0,
                controls={"mujoco":5,"rapier_parry":12,"godot_jolt":13}[packet["host"]]),"Failed route control")
        record["adapter_controls"][packet["cell_id"]]=m["controls"]
    else:
        host=packet["host"]
        require(ticket.read_text(encoding="utf8")==packet["name"] and m["engine"]==host and m["worlds"]==1
                and m["cell_id"]==packet["cell_id"] and m["name"]==packet["name"]
                and m["native_steps"]==(40 if host=="mujoco" else 8)
                and [v["tick"] for v in m["samples"]]==list(range(9)),"Incomplete host observation")
        where_file=folder/(label+"-samples.json")
        write_new(where_file,m)
        record["observations"][m["cell_id"]]=dict(path=where_file.name,sha256=sha(where_file),
                byte_length=where_file.stat().st_size,worlds=1,native_steps=m["native_steps"])

def execute(folder,plan,record,bindings):
    head,tools,runtime=bindings
    physical=record["physical_launch_requested"]
    observed=record["observations"]
    def run(name,cmd,seconds,env=None):
        place=folder/name
        tick=time.monotonic()
        try:
            invoke(list(map(str,cmd)),place,seconds,env)
        finally:
            record["wall_by_stage_s"][name]=time.monotonic()-tick
        record["completed_stages"].append(name)
        return place

    def unchanged():
        require(sha(PLAN)==record["declaration_sha256"] and inputs(plan,physical)==bindings,
                "Command source/runtime changed")
        require(all(sha(site/path)==digest for path,digest in record["project"].items())
                and sha(image)==record["image_sha256"], "Changed route image")

    packets=fresh_packets(plan,head)
    record["packets"]={p["cell_id"]:hashlib.sha256(projection(p)).hexdigest() for p in packets}
    site=project(folder,plan)
    record["project"]={name:sha(site/name) for name in [PROBE,"project.godot",*plan["godot_dependencies"]]}
    python_controls(folder,record,run)
    image=rust_image(folder,tools,record,run)
    for p in packets:
        child(run,folder,tools,image,site,dict(p,validate_only=True),record)
    unchanged()
    require(not list(folder.glob("*/world-claimed.txt")) and
            all(projection(x)==projection(y) for x,y in zip(packets,fresh_packets(plan,head),strict=True)),
            "Before-claim world marker or input drift")
    record["zero_world_gate_passed"]=True
    matches_gate(record)
    write_new(folder/"gate-receipt.json",record)
    if not physical:
        return
    claim=dict(ledger_scope=plan["ledger_scope"],source_commit=head,attempt_id=folder.name,
        gate_complete=True,gate_receipt_sha256=sha(folder/"gate-receipt.json"),
        declaration_sha256=sha(PLAN),packets=record["packets"],physical_acceptance_authority=False)
    write_new(folder/"consumed.json",claim)
    for engine in plan["hosts"]:
        for p in (v for v in packets if v["host"]==engine):
            key=p["cell_id"]
            unchanged()
            require(load(folder/"consumed.json")==claim and sha(folder/"gate-receipt.json")==claim["gate_receipt_sha256"]
                    and not (folder/("motion-"+key)).exists() and sha(PLAN)==record["declaration_sha256"],
                    "Consumed route identity or changed gate")
            try:
                child(run,folder,tools,image,site,p,record)
                record["dispositions"][key]="observed"
            except Exception as e:
                # A failed leaf cannot consume another cell of the same host.
                # Require verified cleanup and unchanged bindings before moving on.
                record["dispositions"][key]="invalid"
                record["errors"][key]=type(e).__name__+": "+str(e)
                validate_cleanup(load(folder/("motion-"+key)/"cleanup.json"))
                unchanged()
                break
    unchanged()
    require(len(observed)==6 and set(observed)==set(record["packets"]), "Interrupted host sequence")
    from creature_command_observation import compare
    record["result"]=compare(packets,{k:load(folder/value["path"]) for k,value in observed.items()})
    record["source_runtime_unchanged"]=True


def run_once(physical):
    plan=load(PLAN)
    initial=inputs(plan,physical)
    commit,tools,bindings=initial
    identity=plan["id"] if physical else plan["id"]+"-gate-"+uuid.uuid4().hex
    folder=ARCHIVE/identity
    require(ARCHIVE.is_dir() and not folder.exists() and shutil.disk_usage(ARCHIVE).free>=4*2**30
            and shutil.disk_usage(ROOT).free>=3*2**30,"Missing capacity or consumed attempt")
    create = jobs.api("CreateMutexW",[C.c_void_p,W.BOOL,W.LPCWSTR],W.HANDLE)
    release = jobs.api("ReleaseMutex",[W.HANDLE])
    handle = jobs.checked(create(None,False,r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired = False
    try:
        require(jobs.wait(handle,0) == 0,"Active operation")
        acquired = True
        folder.mkdir()
        print(folder,flush=True)
        record=dict(schema_version="locolemotion_three_host_attempt_v1",
            archive_relative_path=identity,ledger_scope=plan["ledger_scope"],source_commit=commit,
            tool_bindings={k:sha(v) for k,v in tools.items()},declaration_sha256=sha(PLAN),
            bindings=bindings,physical_launch_requested=physical,synthetic=not physical,
            zero_world_gate_passed=False,physical_started=False,safety_controls={},adapter_controls={},
            completed_stages=[],wall_by_stage_s={},started_cells=[],observations={},errors={},
            dispositions={f"{host}_{i}":"not_started" for host in plan["hosts"] for i in plan["bodies"]},
            source_runtime_unchanged=False,ok=False,model_trained=False,training_data_authority=False,
            equivalence_authority=False,physical_acceptance_authority=False,release_authority=False)
        tick=time.monotonic()
        try:
            write_new(folder/"declaration.json",dict(record,plan=plan))
            execute(folder,plan,record,initial)
            record["ok"]=True
            record["source_runtime_unchanged"]=True
        except BaseException as err:
            record["error"]=type(err).__name__+": "+str(err)
        finally:
            record["claimed_worlds"]=sorted(path.parent.name for path in folder.glob("motion-*/world-claimed.txt"))
            record["world_limit"]=plan["world_limit"]
            record["wall_s"]=time.monotonic()-tick
            record["artifacts"]=inventory(folder)
            write_new(folder/"receipt.json",record)
        print(json.dumps(dict(id=identity,ok=record["ok"],motion=record["physical_started"],
              cells=record["dispositions"],error=record.get("error"))),flush=True)
        return record["ok"]
    finally:
        if acquired:
            release(handle)
        jobs.close(handle)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",action="store_true")
    raise SystemExit(0 if run_once(parser.parse_args().run) else 1)
