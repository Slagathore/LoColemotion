"""Reconstruct each assigned trial and template without the owner packet builder."""

import json
import re
from pathlib import Path

import creature_signed_reconstruction as previous
import check_creature_stride_transfer_inputs as prior_inputs
import check_creature_timed_return_inputs as warning
from creature_feedback_replay import identity
from creature_stride_repeat_action import Cell as Earlier

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
IMAGE = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd"


class Cell(Earlier):
    @staticmethod
    def select_command(opening, index, tick):
        assert type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 1440
        assert index is None or type(index) is int and index in (187,128)
        family, amplitude = Earlier.select_command(opening, 187 if index == 187 else None, tick)
        if index == 128:
            assert tick >= 185
            return "discovery_stride_200_300_10", amplitude
        return family, amplitude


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
            for arm in (("plant", "return", "v187", "r7") if r else ("r7", "v187", "return", "plant")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    spec = dict(first_tick=181, program=arm, repetition=r, angle_rad=0.2,
                                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                                monitor_from=182, run_length=3,
                                plant_family="discovery_stride_200_300_10" if arm == "plant" else None,
                                observe="first_03_to_023_from_alert" if arm in ("plant","return") else None,
                                response="lateral_wave" if arm in ("return","plant") else "observe")
                    packet = dict(original[key], schema_version="locolemotion_plant_return_input_v1",
                                  cell_id=cell, continuation=spec, decisions=1200 if route else 1440)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (8 if route else 32)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(v187|r7|return|plant)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_plant_return_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    assert all(type(p[k]) is int for k in ("decisions", "seed", "frequency"))
    assert p["decisions"] == 1440 or (p["decisions"], body, group) == (1200, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    clock = dict(p["continuation"])
    assert clock.pop("observe") == ("first_03_to_023_from_alert" if mode in ("return","plant") else None)
    assert clock.pop("plant_family") == ("discovery_stride_200_300_10" if mode == "plant" else None)
    rule = {k:clock.pop(k) for k in ("program", "monitor_from", "angle_rad", "run_length", "response")}
    assert identity(rule) == identity(dict(program=mode, monitor_from=182, run_length=3, angle_rad=.2,
                                            response="observe" if mode in ("r7", "v187") else "lateral_wave"))
    # Reuse only the historical assignment of policy slots to signed starts.
    eligible = "r7" if mode == "r7" else "v187"
    assert identity(clock) == identity(dict(repetition=int(group), first_tick=181,
                                            family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9"))
    return prior_inputs.binding(dict(p, cell_id=f"{key}_{eligible}_{group}", decisions=1440,
                                     continuation=dict(clock, program=eligible)))


TOTAL = 1033 + 45


def launch_evidence(plan, folder):
    prior_inputs.launch_evidence(plan, folder, lean=True, plant=True)



def design(plan):
    root = Path(".")
    source = D / "creature_plant_return_design_v1.json"
    assert previous.digest(source) == "ab358ade0bd5cf377879b1a6c19a3b6b7e1e0357f407a33a72374b4c3e86182c"
    spec = json.loads(source.read_bytes())
    assert identity(spec) == identity({k:plan[k] for k in spec})
    assert spec["schema_version"] == "locolemotion_plant_return_design_v1"
    assert (plan["id"],plan["route"]) == ("sdk2-plant-return-v1","sdk2-plant-return-route-v1")
    assert plan["independent_reader"] == (D / "check_creature_plant_return.py").as_posix()
    component = previous.read(root, spec["previous_component"])
    previous.read(root, spec["component"])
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
    assert plan["arms"] == ["r7","v187","return","plant"] and "advance_tick" not in plan
    assert plan["landing"] == dict(trigger="first_03_to_023_from_alert", index=128,
                                   sites=["front_left_foot","front_right_foot","rear_left_foot","rear_right_foot"],
                                   before=[0,3], after=[0,2,3], family="discovery_stride_200_300_10", rearm=False,
                                   additional_probes=[0,1,6,12])
    assert plan["hosts"] == plan["measured_hosts"] == ["rapier_parry"] and plan["controller_sha256"] == IMAGE
    assert plan["gate_only_controls"] == {"rapier_parry":96}
    assert plan["gates"] == predecessor["gates"] + [["stride-return-contact","test_creature_plant_return",45]]
    assert len(plan["gates"]) == 58 and sum(g[2] for g in plan["gates"]) == TOTAL
    assert plan["test_images"]["discovery"] == 11 and plan["test_images"]["sweep"] == predecessor["test_images"]["sweep"]
    assert [plan[k] for k in ("route_worlds","main_worlds","route_steps","steps","route_controls","main_controls")] == [
        8,32,1200,1440,9600,46080]
    total = 8*1200+32*1440
    assert plan["costs"] == dict(starts=40, setup_projections=320, transactions=total, native_steps=total,
                                 validate_per_image={"rapier_parry":96}, route_validate=768, main_validate=3072)
    assert not any(plan[k] for k in ("world_build_count","solver_steps","automatic_adoption","qualification_authority",
                    "training_data_authority","physical_acceptance_authority","release_authority","challenge_execution_authority",
                    "equivalence_authority","model_trained"))
    pins = {row["path"] for row in plan["source_pins"]}
    assert len(pins) == len(plan["source_pins"])
    assert all(t.as_posix() in pins for t in D.glob("*.py")
               if "creature_stride" in t.name or "creature_plant_return" in t.name)
    assert all(r["path"] in pins for r in spec["reviewed"].values())
    reviews = {k:previous.read(root, v) for k,v in spec["reviewed"].items()}
    assert set(reviews) == {"timing","geometry","probe","duration","alerts"}
    for record in reviews.values():
        assert not any(record[k] for k in ("confirmed_gain","physical_acceptance_authority","release_authority",
                                          "training_data_authority","automatic_adoption"))
    trial = reviews["timing"]
    assert trial["component"] == spec["previous_component"] and trial["protocol"] == spec["previous_plan"]
    assert trial["design"] == spec["previous_design"] and trial["all_claims_accounted"] and trial["accounting_agreement"]
    assert trial["verified_decisions"] == trial["solver_steps"] == 55680 and trial["world_build_count"] == 40
    assert not trial["invalid_worlds"] and not trial["withheld_worlds"]
    assert [x["owner"] for x in trial["jobs"]] == [predecessor["route"], predecessor["id"]]
    assert len(trial["matched"]) == 8 and not trial["assessment"]["finite_lead"]
    assert [c["repetitions"] for c in trial["assessment"]["cases"]] == [["miss","miss"]]*4
    geometry, probe = reviews["geometry"], reviews["probe"]
    assert geometry["timing_source"] == spec["reviewed"]["timing"] and geometry["independent_agreement"]
    assert geometry["matched"] == 8 and geometry["exposures"] == 32 and probe["independent_agreement"]
    assert geometry["attempts"]["4"]["verify"] == probe["support_input"] and probe["controller_sha256"] == IMAGE
    winning = sorted([row for row in probe["decision"]["scores"] if row["passed"] == 8],
                     key=lambda row: -row["minimum_down"])
    assert [x["index"] for x in winning] == [128,180] and winning[0]["minimum_down"] > .08
    assert probe["cases"] == 8 and probe["nominated_program"] == 128 and probe["nominated_family"] == plan["landing"]["family"]
    for record in (reviews["duration"], reviews["alerts"]):
        assert record["source_commit"] == spec["source_parent_commit"] and record["component"] == spec["component"]
    assert reviews["duration"]["world_build_count"] == 80 and reviews["duration"]["accounting_agreement"]
    assert reviews["alerts"]["independent_agreement"] and not reviews["alerts"]["decision"]["same_trigger"]
    return base
