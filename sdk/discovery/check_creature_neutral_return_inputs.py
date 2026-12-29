"""Recreate the signed packet and the amplitude schedule outside the issuing process."""

import hashlib
import json
import os
from pathlib import Path
import re
import sys

import check_creature_cycle_watch_inputs as observer
from check_creature_cycle_watch_inputs import IMAGE
import check_creature_stride_transfer_inputs as prior
from creature_feedback_replay import identity
import creature_signed_reconstruction as previous
from creature_stride_repeat_action import Cell as Earlier

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
TEST = ["stride-neutral-return", "test_creature_neutral_return", 168]
TOTAL = 1209 + TEST[2]


class Cell(Earlier):
    @staticmethod
    def select_command(opening, index, tick):
        assert type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 1440
        if type(index) is tuple:
            mode, onset = index
            assert mode == "neutral" and type(onset) is int and 522 <= onset <= tick
            elapsed = tick - onset
            # 0..31 are at rest. 32..95 reach the stock amplitude on the last command.
            if elapsed < 32:
                value = 0.
            elif elapsed >= 95:
                value = 1.
            else:
                part = (elapsed - 31) / 64
                value = 3*part**2 - 2*part**3
            return "lateral_wave", value
        assert index is None or type(index) is int and index == 187
        return Earlier.select_command(7, index, tick)


def specification(arm, group):
    assert type(group) is int and 0 <= group <= 1 and arm in ("r7","v187","neutral")
    return dict(first_tick=181, program=arm, repetition=group,
                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                monitor_from=520, run_length=3, speed_loss_m_s=0.2, stop_tilt_rad=0.2,
                lag=260 if arm != "r7" else 360, neutral_steps=32 if arm == "neutral" else 0,
                ramp_steps=64 if arm == "neutral" else 0, response="neutral_then_wave" if arm == "neutral" else "observe")


def inputs(plan, rev, route, name):
    assert type(route) is bool and plan["controller_sha256"] == IMAGE
    prior_plan = previous.read(Path("."), plan["signed_transfer"])
    source = plan["discovery_image"]
    image = previous.checked(E.resolve() / source["archive_relative_path"], source["library"])
    assert previous.digest(image) == IMAGE
    original, profiles, library = previous.setup_inputs(prior_plan, rev, route, name, image, [7])
    assert library == image and list(profiles) == ["rise_mid"]
    packets = {}
    for r in ((0,) if route else (1, 0)):
        for b in ((2,) if route else (4, 2)):
            for arm in (("neutral", "v187", "r7") if r else ("r7", "v187", "neutral")):
                for sign in ((0, 1) if route else (1, 0)):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    packet = dict(original[key], schema_version="locolemotion_neutral_return_input_v1",
                                  cell_id=cell, continuation=specification(arm, r), decisions=1200 if route else 1440)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (6 if route else 24)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(v187|r7|neutral)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_neutral_return_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    assert all(type(p[k]) is int for k in ("decisions", "seed", "frequency"))
    assert p["decisions"] == 1440 or (p["decisions"], body, group) == (1200, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    assert identity(p["continuation"]) == identity(specification(mode, int(group)))
    # The registered opening owns the history and initial variant even when it will be interrupted.
    initial = "r7" if mode == "r7" else "v187"
    clock = dict(repetition=int(group), first_tick=181, program=initial,
                 family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9")
    return prior.binding(dict(p, cell_id=f"{key}_{initial}_{group}", decisions=1440, continuation=clock))


def reference(plan):
    pointer = plan["predecessors"]["observer"]
    assert pointer["path"] == (D/"creature_cycle_watch_v2.json").as_posix()
    return previous.read(Path("."), pointer)


def launch_evidence(plan, folder):
    observer.launch_evidence(reference(plan), folder)
    label, module, _ = TEST
    launch = json.loads((folder/(label+"-gate")/"leaf.json").read_bytes())
    assert launch["command"] == [sys.executable, "-B", "-m", "unittest", "-v", module]
    src = plan["discovery_image"]
    binary = previous.checked(E.resolve()/src["archive_relative_path"], src["library"])
    env = launch["env"]
    assert previous.digest(binary) == plan["controller_sha256"] == IMAGE
    assert env["QUADRUPED_TEST_CORE"] == env["SPORESPORE_LOCOMOTION_LIBRARY"] == str(binary)
    assert env["PORTABLE_BATCH_BASELINE_CORE"] == os.environ["PORTABLE_BATCH_BASELINE_CORE"]
    assert env["LOCO_STRIDE_TEST_DESIGN"] == plan["test_images"]["sweep"]["sha256"]
    assert "LOCO_STRIDE_FIXTURE_CORE" not in env


def design(plan):
    src = D/"creature_neutral_return_design_v4.json"
    assert previous.digest(src) == "dd8a1b3c90ab32238ef862f0f8c06b89fa4554e98e4eb84f567b3040eaa85e1d"
    spec = json.loads(src.read_bytes())
    assert identity(spec) == identity({k: plan[k] for k in spec})
    arch = reference(plan)
    inherited = observer.design(arch)
    assert plan["schema_version"] == "locolemotion_neutral_return_design_v4"
    assert plan["ledger_scope"] == arch["ledger_scope"]
    assert plan["gates"] == arch["gates"]+[TEST] and sum(t[2] for t in plan["gates"]) == TOTAL
    assert (plan["id"], plan["route"]) == ("sdk2-neutral-return-v4", "sdk2-neutral-return-route-v4")
    assert plan["independent_reader"] == (D/"check_creature_neutral_return.py").as_posix()
    assert plan["trigger"] == dict(opening_period=360, stride_period=260, compare_from=520, first_possible=522,
                                   consecutive=3, loss_m_s=.2, strict=True, stop_tilt_rad=.2,
                                   old_tilt_from=182, old_tilt_consecutive=3)
    assert plan["response"] == dict(family="lateral_wave", neutral_steps=32, ramp_steps=64, phase="clocked",
                                    probe_offsets=[0,1,12,31,32,63,94,95,96], trigger_command_included=True)
    assert plan["arms"] == ["r7","v187","neutral"] and plan["hosts"] == ["rapier_parry"]
    assert [plan[k] for k in ("route_worlds","main_worlds","route_steps","steps","route_controls","main_controls")] == [
        6, 24, 1200, 1440, 7200, 34560]
    assert plan["costs"] == dict(starts=30, setup_projections=240, transactions=41760, native_steps=41760,
                                 validate_per_image={"rapier_parry":103}, route_validate=618, main_validate=2472)
    assert plan["reader_schedule"] == dict(arch["reader_schedule"], question=spec["question"])
    assert plan["test_images"] == dict(arch["test_images"], policy=spec["image_roles"], observer=1, neutral=1)
    shared = set("""authority automatic_adoption bodies build_plan build_receipt build_source build_tree
challenge_execution_authority component condition controller_sha256 cost_record
discovery_image eligibility eligibility_note equivalence_authority executables
exit_sequence experiment frequency gate_only_controls godot_dependencies godot_version
hosts inherited_gate instrumented_version ledger_scope measured_hosts measurement_watch
model_trained opening opening_result opening_schedules physical_acceptance_authority
pilot_bodies pilot_repetitions preparation qualification_authority reconstruction_limit_s
release_authority repetitions reply_policy resources route_steps runtime scope seed
selection shutdown signed_transfer solver_steps split starts steps storage_min_gib
training_data_authority witness_policy worker_limit_s world_build_count""".split())
    assert set(plan) == set(spec) | shared | {"source_pins","binding_digest","reader_schedule","test_images",
                                               "gates","independent_reader","route","id"}
    assert all(identity(plan[k]) == identity(arch[k]) for k in shared)
    refs = plan["predecessors"]
    fixed = {k:previous.read(Path("."), row) for k,row in refs.items()}
    report = fixed["clock"]
    assert report["declaration"] == refs["observer"] == fixed["registration"]["cycle_watch"]
    assert fixed["walking"]["previous_component"] == report["component"] == refs["registration"]
    assert fixed["walking"]["closed_comparisons"] == dict(cycle_watch=refs["clock"],
        passive_interruption=refs["interruption"], passive_comparison=refs["passive"], warning_window=refs["window"],
        cue_footprint=refs["geometry"], cycle_transfer=refs["cross"])
    assert fixed["latest"]["closed_comparisons"]["pitch_duration"] == refs["duration"]
    assert fixed["passive"]["source_result"] == refs["clock"] == fixed["window"]["source_result"]
    assert fixed["cross"]["source_result"] == refs["clock"] and fixed["cross"]["independent_agreement"]
    assert fixed["cross"]["decision"]["frames"] == 64*1440
    assert fixed["geometry"]["source_result"] == refs["clock"]
    assert fixed["geometry"]["window_result"] == refs["window"]
    assert fixed["geometry"]["decision"]["frames"] == fixed["window"]["decision"]["frames"] == 16*1441
    assert fixed["geometry"]["independent_agreement"] and fixed["window"]["independent_agreement"]
    assert fixed["window"]["paired_result"] == refs["passive"]
    assert fixed["passive"]["prior_interruption"] == refs["interruption"]
    assert fixed["interruption"]["invalid"] and fixed["passive"]["controls"] == 150
    assert fixed["passive"]["earlier_result"] == refs["reach"] and fixed["passive"]["decision"]["same"]
    assert report["alerts"]["usable"] == report["alerts"]["silent"] == 8
    assert len(report["angle_vetoes"]) == 4 and not report["main"]["delivery_review"] and not report["main"]["success"]
    assert report["main"]["decision"]["cycle"]["speed_lead"] is False
    assert fixed["window"]["decision"]["clocks"] == 8
    public = {t["path"]: t["sha256"] for t in plan["source_pins"]}
    assert len(public) == len(plan["source_pins"])
    first = fixed["first_comparison"]
    invalid = fixed["failed_neutral"]
    assert invalid["component"] == refs["first_comparison"] and invalid["invalid"] is True
    assert first["neutral_return"] == refs["first_decl"] == invalid["declaration"]
    assert first["return_design"] == refs["first_design"] == invalid["design"]
    assert invalid["source_commit"] == fixed["second_design"]["source_parent_commit"] and invalid["technical"]["graded"] == 0
    assert invalid["technical"]["withheld"] == 24 and len(invalid["recordings"]) == 6
    assert all(x["wrong_horizon"] == 145 and x["commands"] == 1200 for x in invalid["recordings"].values())
    assert all(identity(v) == identity(fixed["lead_design"][k]) for k,v in fixed["first_design"].items() if k not in
               ("schema_version", "source_parent_commit", "revised_sources", "predecessors"))
    prior = fixed["second_component"]
    stop = fixed["failed_handoff"]
    assert stop["verified_pilot"] and stop["handoff_invalid"] and not stop["comparison_complete"]
    assert stop["component"] == refs["second_component"] and stop["source_commit"] == fixed["lead_design"]["source_parent_commit"]
    assert prior["neutral_return"] == refs["second_decl"] == stop["declaration"]
    assert prior["return_design"] == refs["second_design"] == stop["design"]
    assert prior["closed_comparisons"]["neutral_interruption"] == stop["previous_interruption"] == refs["failed_neutral"]
    assert stop["route"]["partition"]["serial"] == prior["archived_check"]["serial"]
    assert stop["technical"] == dict(ungraded=6, graded=0, invalid=0, withheld=24,
                                     commands=7200, states=7206, failed_handoffs=1)
    assert all(identity(v) == identity(fixed["lead_design"][k]) for k,v in fixed["second_design"].items() if k not in
               ("schema_version", "source_parent_commit", "revised_sources", "predecessors"))
    assert all(spec["predecessors"][k] == v for k, v in fixed["second_design"]["predecessors"].items())
    prior = fixed["lead"]
    evidence = fixed["evidence"]
    assert evidence["closed_comparisons"] == dict(neutral_return=refs["lead"], response_sequence=refs["events"])
    assert prior["component"] == fixed["events"]["component"] == evidence["previous_component"] == refs["lead_component"]
    assert prior["source_commit"] == evidence["source_parent_commit"] == fixed["events"]["source_commit"]
    assert fixed["lead_component"]["neutral_return"] == refs["lead_plan"] == prior["declaration"]
    assert fixed["lead_component"]["return_design"] == refs["lead_design"] == prior["design"]
    assert fixed["events"]["source_result"] == refs["lead"] and fixed["events"]["independent_agreement"]
    assert fixed["events"]["decision"]["frames"] == 34584 and prior["neutral_lead"]
    assert prior["main"]["graded"] == 24 and prior["main"]["decision"]["assessment"]["counts"] == {"gain": 4}
    assert all(prior["main"][k] for k in ("complete","success","delivery_review"))
    assert all(prior["main"]["decision"][k] for k in ("copies_agree","coverage","all_delivered","neutral_lead"))
    assert prior["main"]["decision"]["controls"] == 34560 and len(prior["main"]["decision"]["matched"]) == 8
    assert len(prior["main"]["decision"]["resumption"]) == 8 and all(
        t["covered"] and t["positive_tail"] and t["tail_m"] > 0 for t in prior["main"]["decision"]["resumption"])
    assert all(spec["predecessors"][k] == v for k, v in fixed["lead_design"]["predecessors"].items())
    assert all(identity(v) == identity(spec[k]) for k,v in fixed["lead_design"].items() if k not in
               ("schema_version", "source_parent_commit", "revised_sources", "predecessors",
                "order", "question", "why", "basis", "step", "next"))
    assert spec["step"] == "refine" and spec["replication"]["earlier"] == "sdk2-neutral-return-v3"
    assert spec["replication"]["bodies"] == [4,2] and spec["replication"]["signs"] == [1,0]
    historical = {t["path"]: t["sha256"] for t in fixed["checkpoint"]["source_pins"]}
    assert sorted(k for k,v in historical.items() if public.get(k) != v) == spec["revised_sources"]
    assert all(k.startswith("sdk/discovery/") and k.endswith(".py") for k in spec["revised_sources"])
    assert plan["controller_sha256"] == fixed["first_decl"]["controller_sha256"]
    assert "sdk/discovery/creature_neutral_return.py" not in spec["revised_sources"]
    original = D/"creature_comparison_component_v60.json"
    assert previous.digest(original) == "5f3fe78d80cdd690f58cf9ad663fe74f78369983838e8dee3b246c74b9871a83"
    modules = {v["path"] for v in json.loads(original.read_bytes())["source_pins"]
               if v["path"].startswith("sdk/discovery/") and v["path"].endswith(".py")}
    assert set(public) == (set(historical) | {t["path"] for t in fixed["walking"]["source_pins"]} |
                           {t["path"] for t in refs.values()} | {src.as_posix()} |
                           modules)
    role = report["route"]
    base = E.resolve(strict=True) / role["archive_relative_path"]
    assert base.resolve(strict=True) == base and base.parent == E.resolve()
    before = previous.read(base, role["receipt"])["bindings"]
    assert hashlib.sha256(identity(before)).hexdigest() == arch["binding_digest"]
    sources = {k: public[Path(k).as_posix()] for k in before["source"]}
    for item in modules:
        sources[str(Path(item))] = public[item]
    assert hashlib.sha256(identity(dict(before, source=sources))).hexdigest() == plan["binding_digest"]
    return inherited
