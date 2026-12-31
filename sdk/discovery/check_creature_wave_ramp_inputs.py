"""Rebuild the signed setup, program clock, source set and two new periods."""

import hashlib
import json
import os
from pathlib import Path
import re
import sys

import check_creature_wave_tail_inputs as earlier
from check_creature_neutral_return_inputs import IMAGE
import check_creature_stride_transfer_inputs as prior
from creature_feedback_replay import identity
import creature_signed_reconstruction as previous
from creature_stride_repeat_action import Cell as Earlier


D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
TEST = ["stride-wave-ramp", "test_creature_wave_ramp", 124]
TOTAL = earlier.TOTAL + TEST[2]


class Cell(Earlier):
    @staticmethod
    def select_command(opening, index, tick):
        assert type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 2160
        if type(index) is tuple:
            mode, onset = index
            assert mode in ("ramp","neutral") and type(onset) is int and 522 <= onset <= tick and onset <= 1439
            active = tick-onset+1-(32 if mode == "neutral" else 0)
            x = 0. if active <= 0 else 1. if active >= 64 else active/64
            return "lateral_wave", 3*x**2-2*x**3
        if tick >= 1440:
            assert index is None
            return "lateral_wave", 1.
        assert index is None or type(index) is int and index == 187
        return Earlier.select_command(7, index, tick)


def specification(arm, group):
    assert type(group) is int and 0 <= group <= 1 and arm in ("r7","ramp","neutral")
    response = {"r7":"observe", "ramp":"ramp_on_alarm", "neutral":"neutral_then_wave"}
    return dict(first_tick=181, program=arm, repetition=group,
                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                monitor_from=520, run_length=3, speed_loss_m_s=0.2, stop_tilt_rad=0.2,
                lag=260 if arm != "r7" else 360, neutral_steps=32 if arm == "neutral" else 0,
                ramp_steps=0 if arm == "r7" else 64, response=response[arm],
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
            for arm in (("neutral", "ramp", "r7") if r else ("r7", "ramp", "neutral")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    packet = dict(original[key], schema_version="locolemotion_wave_ramp_input_v1",
                                  cell_id=cell, continuation=specification(arm, r), decisions=1560 if route else 2160)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (6 if route else 24)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(ramp|r7|neutral)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_wave_ramp_input_v1"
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
    assert ref["path"] == (D/"creature_wave_tail_v1.json").as_posix()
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


def confirm_reference(plan, docs):
    refs = plan["predecessors"]
    before = docs["lead_plan"]
    proof = docs["lead_result"]
    matched = docs["lead_history"]
    tag = docs["lead_release"]
    assert docs["lead_freeze"]["wave_ramp"] == proof["declaration"] == refs["lead_plan"]
    assert docs["lead_freeze"]["wave_design"] == proof["design"] == refs["lead_design"]
    assert proof["component"] == matched["component"] == tag["previous_component"] == refs["lead_freeze"]
    assert tag["closed_comparisons"] == {"wave_ramp":refs["lead_result"], "wave_timing":refs["lead_history"]}
    assert tag["source_parent_commit"] == proof["source_commit"] == matched["source_commit"]
    assert matched["source_result"] == refs["lead_result"] and matched["independent_agreement"] is True
    assert proof["history_agreement"] is matched["decision"]["history_ok"] is tag["historical_match"] is True
    assert tag["combined_success"] is tag["delivery_review"] is True
    assert proof["controller_sha256"] == before["controller_sha256"] == plan["controller_sha256"] == IMAGE
    assert proof["source_runtime_sha256"] == before["binding_digest"] and proof["refused_pilot"] == refs["refusal"]
    assert before["id"] == "sdk2-wave-ramp-v2" and before["route"] == "sdk2-wave-ramp-route-v2"
    assert {plan["id"],plan["route"]}.isdisjoint({before["id"],before["route"]})
    pilot, full = proof["route"], proof["main"]
    for slot, field, worlds, commands in [(pilot, "route", 6, 9360), (full, "id", 24, 51840)]:
        assert slot["worlds"] == len(slot["outcomes"]) == worlds and slot["controls"] == commands
        assert slot["source_commit"] == proof["source_commit"] and slot["archive_relative_path"] == before[field]
        assert slot["route"] is (field == "route") and slot["graded"] == (0 if field == "route" else 24)
        assert slot["complete"] is slot["success"] is slot["delivery_review"] is True
        assert not slot["technical_invalid"] and not slot["withheld"]
        for item in [slot, slot["reader"]]:
            name = item["archive_relative_path"]
            folder = E.resolve(strict=True) / name
            assert folder.parent == E.resolve() and folder.resolve(strict=True) == folder
            assert item["receipt"]["sha256"] == tag["receipt_digests"][name]
            assert previous.digest(folder / "receipt.json") == item["receipt"]["sha256"]
    assert full["prior"] == dict(source=before["route"], verification=pilot["reader"]["archive_relative_path"],
            verification_sha256=pilot["reader"]["receipt"]["sha256"], owner_sha256=pilot["receipt"]["sha256"])
    verdict = full["decision"]
    assert verdict["all_delivered"] and verdict["copies_agree"] and verdict["coverage"]
    score = matched["decision"]["decision"]
    assert identity(tag["assessment"]) == identity(score) == identity(verdict["assessment"])
    assert score["uniform_preference"] == proof["uniform_preference"] == "ramp"
    assert score["persists"] == proof["persistence"] == dict(neutral=True, ramp=True)
    assert score["counts"] == dict(neutral={"gain":4}, ramp={"gain":4})
    assert sorted((x["body"],x["sign"]) for x in score["cases"]) == [(2,0),(2,1),(4,0),(4,1)]
    assert all(c["preference"] == "ramp" for c in score["cases"])
    deliveries = proof["delivery_audit"]["starts"]
    assert set(deliveries) == set(full["outcomes"]) == {
        f"rapier_parry_{b}_1_7_{s}_{a}_{r}" for b in (2,4) for s in (0,1)
        for a in ("r7","ramp","neutral") for r in (0,1)}
    for k, grade in full["outcomes"].items():
        assert grade["delivery"] and deliveries[k]["eligible"] and not deliveries[k]["crossings"]
        assert not grade["failure"] and grade["status"] == "eligible"


def keep_failure(plan, previous_plan):
    refs = plan["predecessors"]
    docs = {k: previous.read(Path("."), ref) for k,ref in refs.items()}
    assert set(docs) == {
        "checkpoint", "comparison", "base", "failed_panel", "replication", "histories", "earlier",
        "original_plan", "original_design", "original_freeze", "refusal", "diagnosis", "interruption",
        "lead_freeze", "lead_plan", "lead_design", "lead_result", "lead_history", "lead_release",
    }
    confirm_reference(plan, docs)
    broken = docs["refusal"]
    audit = docs["diagnosis"]
    log = docs["interruption"]
    assert broken["declaration"] == refs["original_plan"] == docs["original_freeze"]["wave_ramp"]
    assert broken["design"] == refs["original_design"] == docs["original_freeze"]["wave_design"]
    assert broken["previous_component"] == log["previous_component"] == audit["previous_component"] == refs["original_freeze"]
    assert broken["source_commit"] == audit["source_commit"] == log["source_parent_commit"]
    assert log["closed_comparisons"] == dict(wave_ramp_failure=refs["refusal"], wave_ramp_replay_stop=refs["diagnosis"])
    assert audit["pilot"] == refs["refusal"] and audit["independent_agreement"] and audit["controls"] == 1047
    assert broken["pilot_independently_verified"] is broken["launch_main"] is audit["original_reader_passed"] is False
    assert (broken["invalid_for_comparison"], broken["failed_parts"], broken["graded_worlds"], broken["withheld_worlds"]) == (6, 4, 0, 24)
    assert audit["decision"] == log["disposition"] and audit["decision"]["first_block"] == "missing_windows"
    roles = broken["artifacts"]
    assert roles["owner"] == docs["original_plan"]["route"] == "sdk2-wave-ramp-route-v1"
    assert docs["original_plan"]["id"] == "sdk2-wave-ramp-v1"
    old = previous.read(E.resolve() / roles["owner"], roles["owner_receipt"])
    failed_read = previous.read(E.resolve() / roles["reader"], roles["independent_receipt"])
    assert old["ok"] and old["source_commit"] == broken["source_commit"] == failed_read["source_commit"]
    assert not failed_read["ok"] and failed_read["exit_code"] == 1 and failed_read["stdout"]["byte_length"] == 0
    assert broken["reader_error"] in failed_read["error"] and old["started_cells"] == audit["observations"]["diagnosis"]["claims"]
    fixed = (
        "ledger_scope", "step", "order",
        "trigger", "measurement", "controls", "arms", "response",
        "safety", "capture", "agreement", "route_rule", "rule",
        "combined_rule", "route_steps", "steps", "route_worlds", "main_worlds",
        "route_controls", "main_controls", "costs", "budget", "stop",
        "split", "image_roles", "gate_only_controls",
    )
    for field in fixed:
        assert identity(plan[field]) == identity(docs["original_plan"][field]) == identity(docs["original_design"][field])
        assert identity(plan[field]) == identity(docs["lead_plan"][field]) == identity(docs["lead_design"][field])
    assert previous_plan == docs["base"] and previous_plan["id"] == "sdk2-wave-tail-v1"
    failed = docs["failed_panel"]
    trial, history = docs["replication"], docs["histories"]
    assert failed["closed_comparisons"] == {"wave_persistence":refs["histories"],"wave_tail":refs["replication"]}
    assert failed["previous_component"] == trial["component"] == history["component"] == refs["comparison"]
    assert trial["source_commit"] == history["source_commit"] == failed["source_parent_commit"]
    assert trial["declaration"] == refs["base"] == docs["comparison"]["wave_tail"]
    assert history["source_result"] == refs["replication"] and history["independent_agreement"]
    assert trial["controller_sha256"] == IMAGE and trial["source_runtime_sha256"] == previous_plan["binding_digest"]
    assert trial["earlier_result"] == refs["earlier"] and docs["earlier"]["neutral_lead"] is True
    assert trial["horizon_check"]["commands"] == [1560,2160]
    assert trial["horizon_check"]["previous_commands"] == [1200,1440]
    pilot, results = trial["route"], trial["main"]
    assert pilot["success"] and pilot["complete"] and pilot["worlds"] == 6 and pilot["controls"] == 9360
    assert results["graded"] == results["worlds"] == 24 and results["controls"] == 51840
    assert results["complete"] is True and results["success"] is results["delivery_review"] is False
    assert failed["combined_success"] is failed["delivery_review"] is False
    score = results["decision"]
    assert score["copies_agree"] and score["coverage"] and score["all_delivered"] is False
    assessment = history["decision"]["decision"]
    assert identity(score["assessment"]) == identity(assessment) == identity(failed["assessment"])
    assert assessment["counts"] == {"neutral":{"gain":4}, "direct":{"miss":4}}
    assert assessment["uniform_preference"] is None and not any(assessment["persists"].values())
    expected = {f"rapier_parry_{b}_1_7_{s}_{name}_{r}" for name in ("r7","direct","neutral")
                for s in range(2) for r in range(2) for b in (2,4)}
    crossing = trial["delivery_audit"]["starts"]
    assert expected == set(results["outcomes"]) == set(crossing)
    assert [history["decision"]["roles"][field]["exact"] for field in ("neutral","direct","r7")] == [8,8,8]
    failed_delivery = [k for k,v in crossing.items() if not v["eligible"]]
    assert len(failed_delivery) == 6 and sum(len(s["crossings"]) for s in crossing.values()) == 172
    for key in expected:
        outcome, checks = results["outcomes"][key], crossing[key]
        assert outcome["delivery"] is checks["eligible"] is (len(checks["crossings"]) == 0)
        if "_direct_" not in key:
            assert checks["eligible"] and outcome["status"] == "eligible" and not outcome["failure"]
            continue
        head = outcome["failure"]
        assert outcome["status"] == "miss" and head["tilt"][0] < head["torso_contact"][0]
        assert all(v["boundary"] > head["torso_contact"][0] for v in checks["crossings"])
    return docs["checkpoint"], results


def design(plan):
    src = D/"creature_wave_ramp_design_v3.json"
    assert previous.digest(src) == "9f883055b9f5e438508ef61524f0636a71b15fd1e1d0394b291e01da672bfe69"
    spec = json.loads(src.read_bytes())
    assert spec.keys() <= plan.keys() and identity(spec) == identity({k:plan[k] for k in spec})
    neutral = reference(plan)
    prior = earlier.design(neutral)
    assert plan["schema_version"] == "locolemotion_wave_ramp_design_v3"
    assert plan["step"] == "refine" and plan["ledger_scope"] == neutral["ledger_scope"]
    assert plan["gates"] == neutral["gates"]+[TEST] and sum(t[2] for t in plan["gates"]) == TOTAL
    assert (plan["id"], plan["route"]) == ("sdk2-wave-ramp-v3", "sdk2-wave-ramp-route-v3")
    assert plan["independent_reader"] == (D/"check_creature_wave_ramp.py").as_posix()
    assert plan["trigger"] == neutral["trigger"]
    response = {k:v for k,v in neutral["response"].items() if k != "direct"}
    assert plan["response"] == dict(response, ramp="ramp_on_alarm", ramp_hold=0,
                                    probe_offsets=[0,1,12,31,32,62,63,64,94,95,96])
    assert plan["arms"] == ["r7","ramp","neutral"] and plan["hosts"] == ["rapier_parry"]
    assert [plan[k] for k in ("route_worlds","main_worlds","route_steps","steps","route_controls","main_controls")] == [
        6,24,1560,2160,9360,51840]
    assert all(k in plan["split"] for k in ("1560-command","2160-command","2 and 4","condition 1"))
    assert not any(n in plan["split"] for n in ("1200","1440"))
    assert plan["gate_only_controls"] == {"rapier_parry":128}
    assert plan["costs"] == dict(starts=30, setup_projections=240, transactions=61200, native_steps=61200,
                                 validate_per_image={"rapier_parry":128}, route_validate=768, main_validate=3072)
    assert plan["reader_schedule"] == dict(neutral["reader_schedule"], question=spec["question"])
    assert plan["test_images"] == dict(neutral["test_images"], policy=spec["image_roles"], ramp=1)
    shared = set("""authority automatic_adoption bodies build_plan build_receipt build_source build_tree
challenge_execution_authority component condition controller_sha256 cost_record
discovery_image eligibility eligibility_note equivalence_authority executables
exit_sequence experiment frequency godot_dependencies godot_version
hosts inherited_gate instrumented_version ledger_scope measured_hosts measurement_watch
model_trained opening opening_result opening_schedules physical_acceptance_authority
pilot_bodies pilot_repetitions preparation qualification_authority reconstruction_limit_s
release_authority repetitions reply_policy resources runtime scope seed
selection shutdown signed_transfer solver_steps starts storage_min_gib
training_data_authority witness_policy worker_limit_s world_build_count""".split())
    assert set(plan) == set(spec) | shared | {"source_pins","binding_digest","reader_schedule","test_images",
                                               "gates","independent_reader","route","id"}
    assert all(identity(plan[k]) == identity(neutral[k]) for k in shared)
    refs = plan["predecessors"]
    record, retained = keep_failure(plan, neutral)
    public = {v["path"]:v["sha256"] for v in plan["source_pins"]}
    assert len(public) == len(plan["source_pins"]) and public[src.as_posix()] == previous.digest(src)
    prior_sources = {v["path"]:v["sha256"] for v in record["source_pins"]}
    assert sorted(k for k,v in prior_sources.items() if public.get(k) != v) == spec["revised_sources"]
    assert "sdk/discovery/creature_wave_tail.py" not in spec["revised_sources"]
    assert "sdk/adapters/rapier/src/development/creature_signed_feedback.rs" not in spec["revised_sources"]
    assert "sdk/discovery/check_creature_wave_ramp_replay.py" not in spec["revised_sources"]
    assert "sdk/discovery/creature_wave_ramp.py" not in spec["revised_sources"]
    assert "sdk/discovery/creature_wave_ramp_score.py" not in spec["revised_sources"]
    assert set(public) == (set(prior_sources) | {v["path"] for v in refs.values()} |
                           {src.as_posix()} | {item.as_posix() for item in D.glob("*.py")})
    role = retained
    base = E.resolve(strict=True)/role["archive_relative_path"]
    assert base.resolve(strict=True) == base and base.parent == E.resolve()
    before = previous.read(base, role["receipt"])["bindings"]
    assert hashlib.sha256(identity(before)).hexdigest() == neutral["binding_digest"]
    sources = {k:public[Path(k).as_posix()] for k in before["source"]}
    for name in D.glob("*.py"):
        sources[str(name)] = public[name.as_posix()]
    assert hashlib.sha256(identity(dict(before, source=sources))).hexdigest() == plan["binding_digest"]
    return prior
