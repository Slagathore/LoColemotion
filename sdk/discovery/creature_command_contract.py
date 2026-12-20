"""Inputs shared by the gate, claim owner and independent command-route reader.

The two command sources stay immutable. Only the new execution identity and
validation flag differ between an archived Godot input and a physical packet.
"""
from pathlib import Path
import os
import shutil
import sys
import subprocess

from creature_batch import require
from creature_command_packet import encode
from creature_command_sources import checked, verification, bound_inputs
from creature_host_numbers import tagged
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, git, load
from run_cpu_motor_challenge import GATES as CPU
from run_gpu_motor_effectiveness import bindings as inherited

PLAN=D/"creature_command_route_v1.json"
PROBE="sdk/discovery/creature_command_route.gd"
COMPONENT=D/"creature_comparison_component_v7.json"
CPU_CONTROLS=[(n,f.removesuffix(".py"),count) for n,f,count in CPU]+[
    ("provider","adaptation_provider.test_conformance",2),
    ("containment","test_showcase.Construction.test_real_job_owner_reaps_leaf_and_descendant",1)]
GATES=CPU_CONTROLS+[
    ("lifecycle","test_contained_stage_owner_v2",17),
    ("command-packet","test_creature_command_packet",6),
    ("host-numbers","test_creature_host_numbers",23),
    ("budget","test_creature_cap_contract",13),
    ("command-route","test_creature_command_route",30)]


def projection(packet):
    """Bind signed words before parsing, including both signs of zero."""
    return encode(tagged(packet) if packet["host"]=="godot_jolt" else packet)


def validate_plan(plan):
    require(plan["id"]=="sdk2-command-route-v1" and plan["world_limit"]==6 and plan["steps"]==8
            and plan["bodies"]==[0,2] and plan["body_ids"]==["qsdk_r05_generated_s169","route_shape_b"]
            and plan["hosts"]==["mujoco","rapier_parry","godot_jolt"]
            and plan["internal_steps"]==dict(mujoco=5,rapier_parry=1,godot_jolt=1)
            and plan["gravity_m_s2"]==9.8 and plan["seed"]==1061249 and plan["control_hz"]==120
            and sum(n for _,_,n in CPU_CONTROLS)==88 and plan["gates"]==[list(g) for g in GATES]
            and len({n for n,_,_ in GATES})==len(GATES)
            and plan["gate_only_controls"]==dict(mujoco=5,rapier_parry=12,godot_jolt=13)
            and all(plan[k] is False for k in ("training_data_authority","physical_acceptance_authority",
                                               "equivalence_authority","release_authority")),"Route scope drift")


def fresh_packets(plan,commit):
    numeric=load(checked(ROOT,plan["numeric_result"]))
    check=verification(numeric["reader"])
    require(numeric["source_commit"]==plan["source_parent_commit"]==check["source_commit"]
            and numeric["status"]=="accepted_input" and numeric["release_identity"]==plan["godot_version"]
            and numeric["report"]==check and check["met_criterion"] is True
            and check["status"]=="accepted_input" and check["prior_reproduced"] and check["exact_preserved"],
            "Unverified numeric transport")
    base=ARCHIVE/check["archive_relative_path"]
    r=load(checked(base,check["receipt"]))
    require(r["ok"] and r["source_runtime_unchanged"] and r["world_build_count"]==r["solver_steps"]==0,
            "Numeric provenance")
    for item in r["artifacts"]:
        checked(base,item)
    sources,_=bound_inputs(dict(plan,source_parent_commit=plan["command_source_commit"]),commit)
    old=[dict(x,validate_only=True,attempt_id=base.name,source_commit=check["source_commit"])
         for x in sources if x["host"]=="godot_jolt"]
    require(encode(tagged(old))==(base/"exact-input.json").read_bytes() and
            encode(old)==(base/"decimal-input.json").read_bytes(),"Packet transformation changed")
    programs=[f"{host}_{i}" for host in plan["hosts"] for i in plan["bodies"]]
    require([p["cell_id"] for p in sources]==programs and len(set(programs))==6,"Command route population")
    return sources


def inputs(plan,run):
    validate_plan(plan)
    require(Path.cwd()==ROOT==Path(git("rev-parse","--show-toplevel")) and git("config","core.hooksPath")==".githooks"
            and git("remote","get-url","origin")=="https://github.com/Slagathore/LoColemotion.git",
            "Unexpected checkout")
    head=git("rev-parse","HEAD")
    require(head==git("rev-parse","origin/main")==git("ls-remote","origin","refs/heads/main").split()[0],
            "Route source drift")
    if run:
        require(not git("status","--short") and git("branch","--show-current")=="main"
                and git("rev-parse","HEAD^")==plan["source_parent_commit"]
                and checked(ROOT,load(COMPONENT)["command_route"])==PLAN.resolve(),
                "Route requires the original clean publication")
    else:
        require(head==plan["source_parent_commit"] and git("branch","--show-current").startswith("review/")
                and not git("diff","--name-only") and not git("ls-files","--others","--exclude-standard"),
                "Stage the prospective sources before validation")
    require(all(checked(ROOT,q) for q in plan["source_pins"]) and plan["source_pins"], "Input changed")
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
    tools["baseline"]=Path(os.environ["PORTABLE_BATCH_BASELINE_CORE"])
    require({k:sha(v) for k,v in tools.items() if k not in plan["executables"]} == plan["runtime"],
            "Compiler, interpreter or core changed")
    runtime=inherited(tools["core"],tools["baseline"])
    require(sha_bindings(runtime)==plan["binding_digest"],"Inherited qualification changed")
    return head,tools,runtime



def sha_bindings(runtime):
    import hashlib
    return hashlib.sha256(encode(runtime)).hexdigest()


def matches_gate(r):
    require(r["safety_controls"]=={k:n for k,_,n in GATES} and r["adapter_controls"]==
            {f"{host}_{i}":v for host,v in (("mujoco",5),("rapier_parry",12),("godot_jolt",13)) for i in (0,2)}
            and r["zero_world_gate_passed"] is True and set(r["packets"])==set(r["adapter_controls"])
            and all(type(v) is str and len(v)==64 and set(v)<=set("0123456789abcdef") for v in r["packets"].values())
            and not r["physical_started"] and not r["started_cells"] and not r["observations"],"Incomplete gate")
