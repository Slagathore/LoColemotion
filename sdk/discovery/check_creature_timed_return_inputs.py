"""Reconstruct each assigned trial and template without the owner packet builder."""

import json
import re
from pathlib import Path

import creature_signed_reconstruction as previous
import check_creature_stride_transfer_inputs as prior_inputs
import check_creature_lean_return_inputs as warning
from creature_feedback_replay import identity
from creature_stride_repeat_action import Cell

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
IMAGE = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd"


def inputs(plan, rev, route, name):
    assert type(route) is bool and plan["controller_sha256"] == IMAGE
    prior = previous.read(Path("."), plan["signed_transfer"])
    source = plan["discovery_image"]
    image = previous.checked(E / source["archive_relative_path"], source["library"])
    assert previous.digest(image) == IMAGE
    original, profiles, library = previous.setup_inputs(prior, rev, route, name, image, [7])
    assert library == image and list(profiles) == ["rise_mid"]
    packets = {}
    for r in range(1 if route else 2):
        for b in range(2, 3 if route else 5, 2):
            for arm in (("advance", "return", "v187", "r7") if r else ("r7", "v187", "return", "advance")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    spec = dict(first_tick=181, program=arm, repetition=r, angle_rad=0.2,
                                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                                monitor_from=182, run_length=3, fixed_tick=1080 if arm == "advance" else None,
                                response="lateral_wave" if arm in ("return","advance") else "observe")
                    packet = dict(original[key], schema_version="locolemotion_timed_return_input_v1",
                                  cell_id=cell, continuation=spec, decisions=1200 if route else 1440)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (8 if route else 32)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(v187|r7|return|advance)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_timed_return_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    assert all(type(p[k]) is int for k in ("decisions", "seed", "frequency"))
    assert p["decisions"] == 1440 or (p["decisions"], body, group) == (1200, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    clock = dict(p["continuation"])
    fixed = clock.pop("fixed_tick")
    assert (type(fixed) is int and fixed == 1080) if mode == "advance" else fixed is None
    rule = {k:clock.pop(k) for k in ("program", "monitor_from", "angle_rad", "run_length", "response")}
    assert identity(rule) == identity(dict(program=mode, monitor_from=182, run_length=3, angle_rad=.2,
                                            response="observe" if mode in ("r7", "v187") else "lateral_wave"))
    # Reuse only the historical assignment of policy slots to signed starts.
    eligible = "r7" if mode == "r7" else "v187"
    assert identity(clock) == identity(dict(repetition=int(group), first_tick=181,
                                            family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9"))
    return prior_inputs.binding(dict(p, cell_id=f"{key}_{eligible}_{group}", decisions=1440,
                                     continuation=dict(clock, program=eligible)))


TOTAL = 995 + 38


def launch_evidence(plan, folder):
    prior_inputs.launch_evidence(plan, folder, lean=True, timed=True)



def design(plan):
    root = Path(".")
    source = D / "creature_timed_return_design_v1.json"
    assert previous.digest(source) == "b95fe882b1aa6720dab262d4465250f7a40d259b9f3bfc1d91762174b76285e8"
    spec = json.loads(source.read_bytes())
    assert identity(spec) == identity({k:plan[k] for k in spec})
    assert spec["schema_version"] == "locolemotion_timed_return_design_v1"
    assert (plan["id"],plan["route"]) == ("sdk2-timed-return-v1","sdk2-timed-return-route-v1")
    assert plan["independent_reader"] == (D / "check_creature_timed_return.py").as_posix()
    component = previous.read(root, spec["component"])
    assert component["lean_return"] == spec["previous_plan"]
    assert component["return_design"] == spec["previous_design"]
    predecessor = previous.read(root, component["lean_return"])
    original = previous.read(root, component["return_design"])
    assert all(identity(v) == identity(predecessor[k]) for k,v in original.items())
    base = warning.design(predecessor)
    for key in ("seed","starts","bodies","condition","frequency","controller_sha256","build_source","build_tree",
                "eligibility","opening","opening_result","opening_schedules","discovery_image","build_receipt",
                "signed_transfer","experiment","executables","runtime","reply_policy","witness_policy","shutdown",
                "exit_sequence","godot_version","instrumented_version","godot_dependencies","pilot_bodies",
                "pilot_repetitions","repetitions","worker_limit_s","reconstruction_limit_s","storage_min_gib","trigger"):
        assert identity(plan[key]) == identity(predecessor[key])
    assert dict(spec["reader_schedule"],question=predecessor["reader_schedule"]["question"]) == predecessor["reader_schedule"]
    assert plan["arms"] == ["r7","v187","return","advance"] and plan["advance_tick"] == 1080
    assert plan["hosts"] == plan["measured_hosts"] == ["rapier_parry"] and plan["controller_sha256"] == IMAGE
    assert plan["gate_only_controls"] == {"rapier_parry":90}
    assert plan["gates"] == predecessor["gates"] + [["stride-return-time","test_creature_timed_return",38]]
    assert len(plan["gates"]) == 57 and sum(g[2] for g in plan["gates"]) == TOTAL
    assert plan["test_images"]["discovery"] == 10 and plan["test_images"]["sweep"] == predecessor["test_images"]["sweep"]
    assert [plan[k] for k in ("route_worlds","main_worlds","route_steps","steps","route_controls","main_controls")] == [
        8,32,1200,1440,9600,46080]
    total = 8*1200+32*1440
    assert plan["costs"] == dict(starts=40, setup_projections=320, transactions=total, native_steps=total,
                                 validate_per_image={"rapier_parry":90}, route_validate=720, main_validate=2880)
    assert not any(plan[k] for k in ("world_build_count","solver_steps","automatic_adoption","qualification_authority",
                    "training_data_authority","physical_acceptance_authority","release_authority","challenge_execution_authority",
                    "equivalence_authority","model_trained"))
    reviews = {k:previous.read(root, v) for k,v in spec["reviewed"].items()}
    assert set(reviews) == {"return","effect","probe","time","order"}
    for record in reviews.values():
        assert record["source_commit"] == spec["source_parent_commit"] and record["all_attempts_retained"]
        assert record["component"] == {k:spec["component"][k] for k in ("path","sha256")}
        assert not any(record[k] for k in ("confirmed_gain","physical_acceptance_authority","release_authority",
                                          "training_data_authority","automatic_adoption"))
    trial = reviews.pop("return")
    assert trial["protocol"] == spec["previous_plan"] and trial["design"] == spec["previous_design"]
    assert trial["accounting_agreement"] and trial["all_claims_accounted"]
    assert trial["verified_decisions"] == trial["solver_steps"] == 41760 and trial["world_build_count"] == 30
    assert not trial["invalid_worlds"] and not trial["withheld_worlds"]
    assert [job["owner"] for job in trial["jobs"]] == [predecessor["route"], predecessor["id"]]
    outcome = trial["outcome"]
    assert outcome["delivery_exceptions"].keys() == {f"rapier_parry_4_1_7_1_return_{i}" for i in (0,1)}
    assert not outcome["tilt_prevented_on_matching_starts"] and not outcome["signed_lead"]
    assert len(outcome["cases"]) == 4 and all(c["repetitions"] == ["miss","miss"] for c in outcome["cases"])
    assert all(v["summary"]["agreement"] for v in reviews.values())
    evidence = {k:v["summary"]["result"] for k,v in reviews.items()}
    assert evidence["time"]["suites"] == 224 and not evidence["time"]["measured_gain"]
    assert not evidence["order"]["applied"] and set(evidence["order"]["verdicts"].values()) == {"mixed"}
    probe = evidence["probe"]
    assert probe["prefix_match"] and probe["earlier"] == probe["roles"] == 8 and probe["opposing"] == 0
    assert probe["prefer"] == "timing" and not probe["physical_effect"]
    assert len(outcome["comparisons"]) == 8 and evidence["effect"]["all_smaller"]
    for body in (2,4):
        for sign in (0,1):
            for rep in (0,1):
                keys = [f"rapier_parry_{body}_1_7_{sign}_{arm}_{rep}" for arm in ("r7","v187","return")]
                report, = [v for v in outcome["comparisons"] if v["cells"] == keys]
                response = evidence["effect"]["comparisons"][keys[0]]
                control = probe["cells"][keys[1]]
                assert report["attributable"] and report["verdict"] == "miss" and report["lag"] >= 12
                assert report["cue"] == control["tick"] == response["cue"] > 1080
                assert response["angles"]["12"][1] < response["angles"]["12"][0]
                assert 50 <= response["returned_stop"]-response["original_stop"] <= 70
                assert control["clocks"]["1080"]["response"]["slots"] == [0,3,4,5,6]
    return base
