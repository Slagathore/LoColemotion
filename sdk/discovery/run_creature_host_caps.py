"""Serialized zero-world adapter probe for two exposed development bodies."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from creature_batch import bridge, require
from creature_cap_contract import grade, prepare
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import invoke, jobs
from run_residual_native import verify_tests


D = Path(__file__).resolve().parent
ROOT = D.parents[1]
ARCHIVE = ROOT.parent / "SporeSpore_Evidence"
PLAN = D / "creature_host_caps_v1.json"
PROBE = "sdk/discovery/creature_host_caps.gd"
RUST_MODULE = "locomotion::creature_host_caps::"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def inputs(plan):
    require(Path.cwd() == ROOT == Path(git("rev-parse","--show-toplevel")) and
            git("config","core.hooksPath") == ".githooks" and
            git("remote","get-url","origin") == "https://github.com/Slagathore/LoColemotion.git" and
            not git("status","--short") and git("branch","--show-current") == "main",
            "Unexpected source root, publication or working tree")
    head = git("rev-parse","HEAD")
    require(head == git("rev-parse","origin/main") == git("ls-remote","origin","refs/heads/main").split()[0] and
            git("rev-parse","HEAD^") == plan["source_parent_commit"] and
            sha(PLAN) == load(D/"creature_comparison_component_v4.json")["cap_comparison"]["sha256"],
            "Host comparison needs the original publication")
    require(all(sha(ROOT/q["path"]) == q["sha256"] for q in plan["source_pins"]), "Input changed")
    require(not any(os.environ.get(k) for k in (
        "RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","RUSTC")),
        "Unexpected compiler override")
    tools = {k:Path(shutil.which(k)) for k in plan["executables"]}
    require({k:sha(v) for k,v in tools.items()} == plan["executables"], "Tool image changed")
    for what in ("rustc","cargo"):
        path = subprocess.check_output(["rustup","which",what], cwd=ROOT).decode().strip()
        tools["resolved_"+what] = Path(path)
    tools["python"] = Path(sys.executable)
    tools["core"] = Path(os.environ["QUADRUPED_TEST_CORE"])
    require({k:sha(v) for k,v in tools.items() if k not in plan["executables"]} == plan["runtime"],
            "Compiler, interpreter or core changed")
    return head, tools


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
        p.write('config_version=5\n[application]\nconfig/name="Locomotion cap check v1"\n')
    return site


def marker(path, prefix):
    raw = path.read_text(encoding="utf8")
    hits = [s.partition(prefix)[2] for s in raw.splitlines() if prefix in s]
    require(len(hits) == 1, "Missing or duplicate adapter marker")
    return json.loads(hits[0])


def check(folder, plan, tools, commit, record):
    stages = record["completed_stages"]
    timing = record["wall_by_stage_s"]
    def run(name, cmd, seconds, env=None):
        where = folder/name
        tick = time.monotonic()
        invoke(list(map(str, cmd)), where, seconds, env)
        timing[name] = time.monotonic()-tick
        stages.append(name)
        return where

    data = load(ROOT/plan["source_population"])["population_spec"]
    where = run("controls",[sys.executable,"-B","-m","unittest","-v","test_creature_cap_contract"],240,
                {"PYTHONPATH":os.environ["PYTHONPATH"]})
    verify_tests(where,13)
    target = ROOT/"sdk/target"/("host-caps-v1-"+commit[:12])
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
    def rust(name, args):
        require(sha(image) == record["image_sha256"], "Rust probe drift")
        p = run(name,[image,*args,"--exact","--nocapture","--test-threads=1"],120)
        require("test result: ok. 1 passed; 0 failed" in (p/"stdout.log").read_text(encoding="utf8"),
                "Rust case count")
        return p
    rust("rust-controls",[RUST_MODULE+"rejects_bad_outer_caps_and_targets"])
    core = bridge.LocomotionCore(tools["core"])
    prepared = prepare(core,plan,data)
    write_new(folder/"prepared.json", prepared)
    raw = [dict(body=x["body"],morphology=x["morphology"]) for x in prepared]
    write_new(folder/"godot-input.json", raw)
    site = project(folder,plan)
    where = rust("rust-probe",[RUST_MODULE+"project_exposed_hosts","--ignored"])
    rust_report = marker(where/"stdout.log","LOCO_RAPIER_CAP_V1 ")
    appdata = folder/"private-appdata"
    appdata.mkdir()
    where = run("godot-probe",[tools["Godot_v4.7-stable_win64_console.exe"],"--headless",
              "--path",site,"--log-file",folder/"headless.log","--script","res://"+PROBE],120,
              {"APPDATA":str(appdata),"LOCALAPPDATA":str(appdata),
               "LOCO_CAP_INPUT":str(folder/"godot-input.json")})
    error = (where/"stderr.log").read_text(encoding="utf8")
    require("SCRIPT ERROR" not in error and "ERROR:" not in error, "Godot reported an error")
    godot_report = marker(where/"stdout.log","LOCO_GODOT_CAP_V1 ")
    require(sha(image) == record["image_sha256"], "Changed adapter image")
    return grade(plan,prepared,rust_report,godot_report)


def run_once():
    plan = load(PLAN)
    commit, tools = inputs(plan)
    require(plan["id"] == "sdk2-host-caps-v1" and plan["zero_world_only"] is True, "Probe scope")
    folder = ARCHIVE/plan["id"]
    require(ARCHIVE.is_dir() and not folder.exists(), "Missing archive or consumed attempt")
    create = jobs.api("CreateMutexW",[C.c_void_p,W.BOOL,W.LPCWSTR],W.HANDLE)
    release = jobs.api("ReleaseMutex",[W.HANDLE])
    handle = jobs.checked(create(None,False,r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
    acquired = False
    try:
        require(jobs.wait(handle,0) == 0,"Active operation")
        acquired = True
        folder.mkdir()
        record = dict(schema_version="locolemotion_host_cap_attempt_v1",
            ledger_scope=plan["ledger_scope"], source_commit=commit, source_status=[],
            archive_relative_path=folder.name, declaration_sha256=sha(PLAN), ok=False,
            completed_stages=[],wall_by_stage_s={},tool_bindings={k:sha(p) for k,p in tools.items()},
            world_build_count=0, solver_steps=0, release_authority=False, model_trained=False,
            physical_acceptance_authority=False, training_data_authority=False,equivalence_authority=False)
        tick = time.monotonic()
        try:
            write_new(folder/"declaration.json",dict(record,plan=plan))
            record["result"] = check(folder,plan,tools,commit,record)
            require(inputs(plan) == (commit,tools), "Host probe source or runtime drift")
            record.update(ok=True,source_runtime_unchanged=True)
        except BaseException as error:
            record["error"] = type(error).__name__+": "+str(error)
        finally:
            record["artifacts"] = [dict(path=p.relative_to(folder).as_posix(),
                byte_length=p.stat().st_size,sha256=sha(p)) for p in sorted(folder.rglob("*")) if p.is_file()]
            record["wall_s"] = time.monotonic()-tick
            write_new(folder/"receipt.json", record)
        print(json.dumps(dict(id=folder.name,ok=record["ok"],completed=record["completed_stages"],
                         matched=record.get("result",{}).get("matched"),error=record.get("error"))))
        return record["ok"]
    finally:
        if acquired:
            release(handle)
        jobs.close(handle)


if __name__=="__main__":
    raise SystemExit(0 if run_once() else 1)
