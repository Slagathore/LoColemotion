"""Reconstruct the exact signed Jolt packets without using the new producer."""

from pathlib import Path
import re

import check_creature_stride_transfer_inputs as source
from creature_feedback_replay import identity

D = Path("sdk/discovery")
IMAGE = source.IMAGE
TOTAL = 1014


def binding(p):
    assert p["schema_version"]=="locolemotion_jolt_lean_input_v1" and p["host"]=="godot_jolt"
    match = re.fullmatch(r"(godot_jolt(?:_metered)?_[24]_1_7_[01]_(r7|v187)_([01]))_(keep|plant|brace)",p["cell_id"])
    assert match
    old, code, repeat, action = match.groups()
    n = p["decisions"]
    opening = dict(program=code, family="lateral_wave" if code=="r7" else "discovery_stride_260_420_9",
                   first_tick=181, repetition=int(repeat))
    assert identity(p["continuation"])==identity(dict(opening,action=action))
    assert type(n) is int and n in (300,1440) and p["controller_sha256"]==IMAGE
    return source.binding(dict(p,cell_id=old,continuation=opening,
                               schema_version="locolemotion_stride_transfer_input_v1",decisions=209 if n==300 else n))


def inputs(plan, rev, route, name):
    original, profiles, library = source.inputs(plan, rev, route, name)
    packets = {}
    for k,p in original.items():
        if p["host"]!="godot_jolt":
            continue
        assert k.startswith("godot_jolt_") and p["decisions"]==(209 if route else 1440)
        for role in (["brace","plant","keep"] if k.endswith("_1") else ["keep","plant","brace"]):
            new = k + "_" + role
            q = dict(p,cell_id=new,schema_version="locolemotion_jolt_lean_input_v1",
                     continuation=dict(p["continuation"],action=role),decisions=300 if route else 1440)
            assert identity(binding(q))==identity(source.binding(p)) and new not in packets
            packets[new] = q
    assert len(packets)==(24 if route else 96)
    return packets, profiles, library


def design(plan):
    import json
    path = D/"creature_jolt_lean_design_v3.json"
    prior = source.previous
    assert prior.digest(path)=="4d15e2343e0c32d024445391b0d1b3652ea05a070a871dae4f9e82dfbdac14e5"
    raw = json.loads(path.read_bytes())
    assert raw["schema_version"]=="locolemotion_jolt_lean_design_v1"
    refs = raw["predecessors"]
    history = {key:prior.read(Path("."),v) for key,v in refs.items()}
    prior_design = history["lead_design"]
    previous = history["lead_result"]
    assert previous["design"] == refs["lead_design"] and previous["declaration"] == refs["lead_plan"]
    assert prior_design["id"] == previous["main"]["archive_relative_path"] == "sdk2-jolt-lean-v2"
    assert prior_design["route"] == previous["pilot"]["archive_relative_path"] == "sdk2-jolt-lean-route-v2"
    assert previous["accounting_agreement"] is True and previous["confirmed_gain"] is False
    assert all(previous[k]["complete"] is True for k in ("pilot", "main"))
    lead = previous["review"]["assessments"]["plant"]
    assert lead["lead"] is True and lead["targets"]==lead["identified"]==8 and lead["preserved"]==24
    assert lead["forward_without_observed_veto"] == {"screen":8,"full":8}
    assert raw["step"]=="refine" and raw["source_parent_commit"]!=prior_design["source_parent_commit"]
    different = {k for k in set(prior_design)|set(raw)
                 if k not in raw or k not in prior_design or identity(raw[k])!=identity(prior_design[k])}
    assert different <= set(("id route date source_parent_commit predecessors archive_sha256 revised_sources "
                             "step question why rationale timing limits validation confirmation").split())
    assert set(raw["revised_sources"]) == {
        (D / name).as_posix() for name in ("creature_jolt_lean_contract.py", "check_creature_jolt_lean_inputs.py",
            "creature_feedback_observation.py", "check_creature_feedback.py", "test_creature_jolt_lean.py")}
    old = history["source_protocol"]
    root = source.design(old)
    assert (raw["id"],raw["route"])==("sdk2-jolt-lean-v3","sdk2-jolt-lean-route-v3")
    assert history["transfer"]["protocol"]==refs["source_protocol"]
    assert history["transfer"]["accounting_agreement"] and history["angles"]["summary"]["agreement"]
    assert history["warning"]["independent_agreement"] and history["actions"]["studies"]["jolt-action"]
    assert history["earlier_result"]["declaration"] == refs["earlier_plan"]
    assert history["earlier_result"]["accounting_agreement"] and history["earlier_plan"]["id"]=="sdk2-jolt-lean-v1"
    projection = history["projection"]["observations"]
    assert projection["independent_agreement"] and projection["decision"]["selected"] == "project"
    assert projection["decision"]["scores"]["project"]["hits"] == 8
    assert projection["decision"]["scores"]["project"]["guard_alerts"] == 0
    assert raw["hosts"]==["godot_jolt","godot_jolt_metered"]
    assert raw["gate_only_controls"]=={"godot_jolt":99,"godot_jolt_metered":107}
    assert (raw["pilot_repetitions"],raw["repetitions"],raw["programs"])==(1,2,["r7","v187"])
    assert raw["changes"]==["keep","plant","brace"]
    for role, count, steps in (("route",24,300),("main",96,1440)):
        assert raw[role+"_worlds"]==count and raw[role+"_controls"]==count*steps
        assert raw["steps" if role=="main" else "route_steps"]==steps
    assert [raw["shutdown"][k] for k in ("route_starts","main_starts","added_frame_limit")]==[24,96,1200]
    assert raw["reader_schedule"]["limit_s"]==5400 and raw["reader_schedule"]["route_limit_s"]==900 and raw["reader_schedule"]["width"]==4
    assert raw["test_images"]["discovery"]==9 and raw["test_images"]["sweep"]==old["test_images"]["sweep"]
    assert not any(raw[k] for k in (
        "physical_acceptance_authority","training_data_authority","release_authority","automatic_adoption",
        "world_build_count","solver_steps","model_trained","qualification_authority","equivalence_authority",
        "challenge_execution_authority"))
    keys = ("seed condition starts bodies pilot_bodies frequency eligibility signed_transfer opening_schedules "
            "opening_result opening exit_sequence controller_sha256 discovery_image build_source build_tree "
            "build_plan build_receipt executables runtime reply_policy witness_policy godot_dependencies "
            "experiment instrumented_version godot_version").split()
    assert not set(raw).intersection(keys)
    expected = dict(raw,**{k:old[k] for k in keys})
    expected.update(gates=old["gates"]+[["stride-jolt-lean","test_creature_jolt_lean",75]],
                    independent_reader="sdk/discovery/check_creature_jolt_lean.py")
    assert identity(expected)==identity({k:v for k,v in plan.items() if k not in ("source_pins","binding_digest")})
    assert len(plan["gates"])==56 and sum(row[2] for row in plan["gates"])==TOTAL
    before = {r["path"]:r for r in history["checkpoint"]["source_pins"]}
    after = {r["path"]:r for r in plan["source_pins"]}
    assert len(after)==len(plan["source_pins"])
    assert set(after)==set(before)|{path.as_posix()}|{v["path"] for v in refs.values()}|{x.as_posix() for x in D.glob("*.py")}
    assert sorted(k for k,r in before.items() if after[k]!=r)==raw["revised_sources"]
    return root


def launch_evidence(plan, folder):
    import json
    import os
    import sys

    # Keep the inherited eight stride suites on their original discovery image.
    source.launch_evidence(dict(plan,gates=plan["gates"][:-1]),folder)
    assert plan["gates"][-1]==["stride-jolt-lean","test_creature_jolt_lean",75]
    launch = json.loads((folder/"stride-jolt-lean-gate"/"leaf.json").read_bytes())
    assert launch["command"]==[sys.executable,"-B","-m","unittest","-v","test_creature_jolt_lean"]
    env = launch["env"]
    data = plan["discovery_image"]
    binary = source.previous.checked(source.E.resolve()/data["archive_relative_path"],data["library"])
    assert source.previous.digest(binary)==IMAGE
    assert env["QUADRUPED_TEST_CORE"]==env["SPORESPORE_LOCOMOTION_LIBRARY"]==str(binary)
    assert env["PORTABLE_BATCH_BASELINE_CORE"]==os.environ["PORTABLE_BATCH_BASELINE_CORE"]
    assert env["LOCO_STRIDE_TEST_DESIGN"]==plan["test_images"]["sweep"]["sha256"]
    assert "LOCO_STRIDE_FIXTURE_CORE" not in env
