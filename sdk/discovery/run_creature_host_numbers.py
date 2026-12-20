"""Two isolated Godot numeric ingestion arms. No physics or provider changes."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import shutil
import sys
import time
import json

from creature_batch import require
from creature_command_packet import encode
from creature_command_sources import bound_inputs, checked, verification
from creature_host_numbers import tagged, grade_release, VERSION
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import jobs, invoke
from run_creature_host_caps import ROOT, ARCHIVE, D, sha, load, git
from run_residual_native import verify_tests

PROBE = "sdk/discovery/creature_host_numbers.gd"
PLAN = D/"creature_host_numbers_v2.json"

def inputs(plan):
    require(Path.cwd() == ROOT == Path(git("rev-parse","--show-toplevel")) and
            git("config","core.hooksPath") == ".githooks" and
            git("remote","get-url","origin") == "https://github.com/Slagathore/LoColemotion.git" and
            not git("status","--short") and git("branch","--show-current") == "main",
            "Unexpected source root, publication or working tree")
    head = git("rev-parse","HEAD")
    require(head == git("rev-parse","origin/main") == git("ls-remote","origin","refs/heads/main").split()[0] and
            git("rev-parse","HEAD^") == plan["source_parent_commit"] and
            sha(PLAN) == load(D/"creature_comparison_component_v6.json")["numeric_trial"]["sha256"],
            "Host comparison needs the original publication")
    require(all(sha(ROOT/q["path"]) == q["sha256"] for q in plan["source_pins"]), "Input changed")
    tools = {k:Path(shutil.which(k)) for k in plan["executables"]}
    require({k:sha(v) for k,v in tools.items()} == plan["executables"], "Tool image changed")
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
        p.write('config_version=5\n[application]\nconfig/name="Locomotion input check v2"\n')
    return site


def check(folder, plan, tools, commit, record):
    def run(name, cmd, seconds, env):
        place = folder/name
        tick = time.monotonic()
        invoke(list(map(str,cmd)), place, seconds, env)
        record["wall_by_stage_s"][name]=time.monotonic()-tick
        record["completed_stages"].append(name)
        return place

    controls = run("controls",[sys.executable,"-B","-m","unittest","-v","test_creature_command_packet",
                   "test_creature_host_numbers"],240,{"PYTHONPATH":os.environ["PYTHONPATH"]})
    verify_tests(controls,29)
    prior = load(checked(ROOT,plan["invalid_input_trial"]))
    require(prior["source_commit"] == plan["source_parent_commit"]
            and prior["status"] == "invalid_runtime_display_check"
            and prior["report"] == verification(prior["reader"])
            and prior["report"]["status"] == "invalid"
            and prior["report"]["archive_relative_path"] == plan["prior_gate"]
            and prior["contract"] == plan["previous_plan"]
            and prior["diagnosis"]["independent"] == verification(prior["diagnosis"]["verification"])
            and prior["diagnosis"]["case"] == verification(prior["diagnosis"]["reader"]),
            "Unverified first attempt")
    folder1 = ARCHIVE/plan["prior_gate"]
    failed = load(checked(folder1,prior["report"]["receipt"]))
    previous_plan = load(checked(ROOT,plan["previous_plan"]))
    require(failed["ok"] is False and failed["error"] == prior["owner_error"]
            and failed["source_commit"] == prior["source_commit"]
            and previous_plan["source_parent_commit"] == plan["command_source_commit"]
            and all(previous_plan[k]==plan[k] for k in ("criterion","executables","runtime",
                "caps","delivery","body_ids","bodies","steps","unit","seed","order"))
            and encode(VERSION)==encode(plan["version"]),"Runtime or decision rule changed")
    for item in failed["artifacts"]:
        checked(folder1,item)
    origin = dict(plan,source_parent_commit=plan["command_source_commit"])
    sources, previous = bound_inputs(origin,commit)
    packets = [dict(x,validate_only=True) for x in sources if x["host"]=="godot_jolt"]
    require(len(packets)==2 and plan["order"]==["decimal","exact"], "Inputs or order changed")
    site = project(folder,plan)
    results = {}
    banners = {}
    for role in plan["order"]:
        path, report = folder/(role+"-input.json"), folder/(role+"-report.json")
        expected = encode(tagged(packets) if role=="exact" else packets)
        with path.open("xb") as stream:
            stream.write(expected)
        profile = folder/(role+"-home")
        profile.mkdir()
        require(all(sha(site/file)==sha(ROOT/file) for file in [PROBE,*plan["godot_dependencies"]]),
                "Staged scripts differ")
        where = run(role,[tools["Godot_v4.7-stable_win64_console.exe"],"--headless",
                    "--path",site,"--log-file",folder/(role+".log"),"--script","res://"+PROBE],
                    120,{"APPDATA":str(profile),"LOCALAPPDATA":str(profile),
                        "LOCO_NUMBERS":role,"LOCO_NUMBERS_INPUT":str(path),
                        "LOCO_NUMBERS_SHA256":sha(path),"LOCO_NUMBERS_OUTPUT":str(report)})
        stdout=(where/"stdout.log").read_text(encoding="utf8")
        errors=(where/"stderr.log").read_text(encoding="utf8")
        require(path.read_bytes()==expected and not errors.strip() and
                "ERROR" not in stdout and stdout.splitlines().count("LOCO_NUMBER_CHECK "+sha(report))==1,
                "Changed packet, runtime error or output mismatch")
        results[role]=load(report)
        banners[role]=stdout.splitlines()[0]
    require(encode(bound_inputs(origin,commit))==encode((sources,previous)), "Predecessor changed")
    return grade_release(packets,previous,results,banners)


def run_once():
    plan = load(PLAN)
    commit, tools = inputs(plan)
    require(plan["id"] == "sdk2-host-numbers-v2" and plan["zero_world_only"] is True, "Probe scope")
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
        record = dict(schema_version="locolemotion_host_input_attempt_v2",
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
                         matched=record.get("result",{}).get("met_criterion"),error=record.get("error"))))
        return record["ok"]
    finally:
        if acquired:
            release(handle)
        jobs.close(handle)


if __name__=="__main__":
    raise SystemExit(0 if run_once() else 1)
