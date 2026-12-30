"""Rebuild the signed setup, program clock, source set and two new periods."""

import hashlib
import json
import os
from pathlib import Path
import re
import sys

import check_creature_neutral_return_inputs as earlier
from check_creature_neutral_return_inputs import IMAGE
import check_creature_stride_transfer_inputs as prior
from creature_feedback_replay import identity
import creature_signed_reconstruction as previous
from creature_stride_repeat_action import Cell as Earlier


D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
TEST = ["stride-wave-tail", "test_creature_wave_tail", 88]
TOTAL = earlier.TOTAL + TEST[2]


class Cell(Earlier):
    @staticmethod
    def select_command(opening, index, tick):
        assert type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 2160
        if type(index) is tuple:
            mode, onset = index
            assert mode == "neutral" and type(onset) is int and 522 <= onset <= tick and onset <= 1439
            elapsed = tick-onset
            x = 0. if elapsed <= 31 else 1. if elapsed >= 95 else (elapsed-31)/64
            return "lateral_wave", 3*x**2-2*x**3
        if tick >= 1440:
            assert index is None
            return "lateral_wave", 1.
        assert index is None or type(index) is int and index == 187
        return Earlier.select_command(7, index, tick)


def specification(arm, group):
    assert type(group) is int and 0 <= group <= 1 and arm in ("r7","direct","neutral")
    response = {"r7":"observe", "direct":"immediate_wave", "neutral":"neutral_then_wave"}
    return dict(first_tick=181, program=arm, repetition=group,
                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                monitor_from=520, run_length=3, speed_loss_m_s=0.2, stop_tilt_rad=0.2,
                lag=260 if arm != "r7" else 360, neutral_steps=32 if arm == "neutral" else 0,
                ramp_steps=64 if arm == "neutral" else 0, response=response[arm],
                monitor_end=1440, end_family="lateral_wave")


def inputs(plan, rev, route, name):
    assert type(route) is bool and plan["controller_sha256"] == IMAGE
    prior_plan = previous.read(Path("."), plan["signed_transfer"])
    source = plan["discovery_image"]
    image = previous.checked(E.resolve() / source["archive_relative_path"], source["library"])
    assert previous.digest(image) == IMAGE
    original, profiles, library = previous.setup_inputs(prior_plan, rev, route, name, image, [7])
    assert library == image and list(profiles) == ["rise_mid"]
    packets = {}
    for r in ((0,) if route else (0, 1)):
        for b in ((2,) if route else (2, 4)):
            for arm in (("neutral", "direct", "r7") if r else ("r7", "direct", "neutral")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    packet = dict(original[key], schema_version="locolemotion_wave_tail_input_v1",
                                  cell_id=cell, continuation=specification(arm, r), decisions=1560 if route else 2160)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (6 if route else 24)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(direct|r7|neutral)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_wave_tail_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    assert all(type(p[k]) is int for k in ("decisions", "seed", "frequency"))
    assert p["decisions"] == 2160 or (p["decisions"], body, group) == (1560, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    assert identity(p["continuation"]) == identity(specification(mode, int(group)))
    # The registered opening owns the history and initial variant even when it will be interrupted.
    initial = "r7" if mode == "r7" else "v187"
    clock = dict(repetition=int(group), first_tick=181, program=initial,
                 family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9")
    return prior.binding(dict(p, cell_id=f"{key}_{initial}_{group}", decisions=1440, continuation=clock))


def reference(plan):
    ref = plan["predecessors"]["base"]
    assert ref["path"] == (D/"creature_neutral_return_v4.json").as_posix()
    return previous.read(Path("."), ref)


def launch_evidence(plan, folder):
    earlier.launch_evidence(reference(plan), folder)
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
    src = D/"creature_wave_tail_design_v1.json"
    assert previous.digest(src) == "2381dec5be3cbb955ba7095dde055f9ad34c7fb013829460ebc71ec40c8842e8"
    spec = json.loads(src.read_bytes())
    assert identity(spec) == identity({k:plan[k] for k in spec})
    neutral = reference(plan)
    prior = earlier.design(neutral)
    assert plan["schema_version"] == "locolemotion_wave_tail_design_v1"
    assert plan["step"] == "refine" and plan["ledger_scope"] == neutral["ledger_scope"]
    assert plan["gates"] == neutral["gates"]+[TEST] and sum(t[2] for t in plan["gates"]) == TOTAL
    assert (plan["id"], plan["route"]) == ("sdk2-wave-tail-v1", "sdk2-wave-tail-route-v1")
    assert plan["independent_reader"] == (D/"check_creature_wave_tail.py").as_posix()
    assert plan["trigger"] == neutral["trigger"]
    assert plan["response"] == dict(neutral["response"], full_steps=2160, old_steps=1440, additional_steps=720,
                                    period=360, pilot_steps=1560, extra_probes=[1440,1559,1620,1799,1800,1980,2159],
                                    direct="immediate_wave", missing="fallback_at_1440")
    assert plan["arms"] == ["r7","direct","neutral"] and plan["hosts"] == ["rapier_parry"]
    assert [plan[k] for k in ("route_worlds","main_worlds","route_steps","steps","route_controls","main_controls")] == [
        6, 24, 1560, 2160, 9360, 51840]
    assert plan["gate_only_controls"] == {"rapier_parry":116}
    assert plan["costs"] == dict(starts=30, setup_projections=240, transactions=61200, native_steps=61200,
                                 validate_per_image={"rapier_parry":116}, route_validate=696, main_validate=2784)
    assert plan["reader_schedule"] == dict(neutral["reader_schedule"], question=spec["question"])
    assert plan["test_images"] == dict(neutral["test_images"], policy=spec["image_roles"], tail=1)
    shared = set("""authority automatic_adoption bodies build_plan build_receipt build_source build_tree
challenge_execution_authority component condition controller_sha256 cost_record
discovery_image eligibility eligibility_note equivalence_authority executables
exit_sequence experiment frequency godot_dependencies godot_version
hosts inherited_gate instrumented_version ledger_scope measured_hosts measurement_watch
model_trained opening opening_result opening_schedules physical_acceptance_authority
pilot_bodies pilot_repetitions preparation qualification_authority reconstruction_limit_s
release_authority repetitions reply_policy resources runtime scope seed
selection shutdown signed_transfer solver_steps split starts storage_min_gib
training_data_authority witness_policy worker_limit_s world_build_count""".split())
    assert set(plan) == set(spec) | shared | {"source_pins","binding_digest","reader_schedule","test_images",
                                               "gates","independent_reader","route","id"}
    assert all(identity(plan[k]) == identity(neutral[k]) for k in shared)
    refs = plan["predecessors"]
    inputs = {k: previous.read(Path("."), t) for k,t in refs.items()}
    old, fresh = inputs["lead"], inputs["replication"]
    record = inputs["checkpoint"]
    analysis = inputs["histories"]
    assert record["previous_component"] == fresh["component"] == analysis["component"] == refs["comparison"]
    assert record["source_parent_commit"] == fresh["source_commit"] == analysis["source_commit"]
    assert record["finite_replication"] and record["combined_success"]
    assert record["closed_comparisons"] == dict(neutral_return=refs["replication"], response_repetition=refs["histories"])
    assert fresh["declaration"] == inputs["comparison"]["neutral_return"] == refs["base"]
    assert analysis["source_result"] == refs["replication"] and analysis["independent_agreement"]
    assert old["source_commit"] != fresh["source_commit"] and old["declaration"] != refs["base"]
    assert fresh["earlier_result"] == refs["lead"] == neutral["predecessors"]["lead"]
    for attempt in [old, fresh]:
        assert attempt["controller_sha256"] == IMAGE and attempt["neutral_lead"]
        assert attempt["route"]["success"] and attempt["route"]["controls"] == 7200
        assert attempt["main"]["success"] and attempt["main"]["graded"] == 24
        decision = attempt["main"]["decision"]
        assert decision["assessment"]["counts"] == {"gain":4} and decision["copies_agree"]
        assert all(decision[k] for k in ("coverage","neutral_lead","all_delivered"))
        assert len(decision["resumption"]) == 8 and all(t["positive_tail"] for t in decision["resumption"])
    public = {v["path"]:v["sha256"] for v in plan["source_pins"]}
    assert len(public) == len(plan["source_pins"]) and public[src.as_posix()] == previous.digest(src)
    prior_sources = {v["path"]:v["sha256"] for v in record["source_pins"]}
    assert sorted(k for k,v in prior_sources.items() if public.get(k) != v) == spec["revised_sources"]
    assert "sdk/discovery/creature_neutral_return.py" not in spec["revised_sources"]
    assert "sdk/adapters/rapier/src/development/creature_signed_feedback.rs" in spec["revised_sources"]
    receipt = D/"creature_comparison_component_v62.json"
    assert previous.digest(receipt) == "4ebb802af7e14994e3736cd5231efe5dd7c7fcdba133d5d232cdd5d0217d2242"
    historical = {z["path"] for z in json.loads(receipt.read_bytes())["source_pins"]
                  if z["path"].startswith("sdk/discovery/") and z["path"].endswith(".py")}
    assert set(public) == set(prior_sources) | {v["path"] for v in refs.values()} | {src.as_posix()} | historical
    role = fresh["main"]
    base = E.resolve(strict=True)/role["archive_relative_path"]
    assert base.resolve(strict=True) == base and base.parent == E.resolve()
    before = previous.read(base, role["receipt"])["bindings"]
    assert hashlib.sha256(identity(before)).hexdigest() == neutral["binding_digest"]
    sources = {k:public[Path(k).as_posix()] for k in before["source"]}
    for name in historical:
        sources[str(Path(name))] = public[name]
    assert hashlib.sha256(identity(dict(before, source=sources))).hexdigest() == plan["binding_digest"]
    return prior
