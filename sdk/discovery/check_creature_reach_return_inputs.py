"""Reconstruct each assigned trial and template without the owner packet builder."""

import json
import re
from pathlib import Path

import creature_signed_reconstruction as previous
import check_creature_stride_transfer_inputs as prior_inputs
import check_creature_plant_return_inputs as parent
from creature_feedback_replay import identity
from creature_stride_repeat_action import Cell as Earlier

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
IMAGE = "f01be8b18e046f0b0f9c841cac9c056e9071b7a2db3343f67b17ee9f0e0a2707"


class Cell(Earlier):
    @staticmethod
    def select_command(opening, index, tick):
        assert type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 1440
        assert index is None or type(index) is int and index == 187 or index == "discovery_outer_reach_v1"
        family, amplitude = Earlier.select_command(opening, 187 if index == 187 else None, tick)
        if index == "discovery_outer_reach_v1":
            assert tick >= 185
            return "discovery_outer_reach_v1", amplitude
        return family, amplitude


def inputs(plan, rev, route, name):
    assert type(route) is bool and plan["controller_sha256"] == IMAGE
    prior = previous.read(Path("."), plan["signed_transfer"])
    source = plan["discovery_image"]
    image = previous.checked(E.resolve() / source["archive_relative_path"], source["library"])
    assert previous.digest(image) == IMAGE
    original, profiles, library = previous.setup_inputs(prior, rev, route, name, image, [7])
    assert library == image and list(profiles) == ["rise_mid"]
    packets = {}
    for r in range(1 if route else 2):
        for b in range(2, 3 if route else 5, 2):
            for arm in (("reach", "return", "v187", "r7") if r else ("r7", "v187", "return", "reach")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    spec = dict(first_tick=181, program=arm, repetition=r, angle_rad=0.2,
                                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                                monitor_from=182, run_length=3,
                                reach_commands=12 if arm == "reach" else 0,
                                reach_family="discovery_outer_reach_v1" if arm == "reach" else None,
                                observe="first_03_to_023_from_alert" if arm in ("reach","return") else None,
                                response="lateral_wave" if arm in ("return","reach") else "observe")
                    packet = dict(original[key], schema_version="locolemotion_reach_return_input_v1",
                                  cell_id=cell, continuation=spec, decisions=1200 if route else 1440)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (8 if route else 32)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(v187|r7|return|reach)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_reach_return_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
    assert all(type(p[k]) is int for k in ("decisions", "seed", "frequency"))
    assert p["decisions"] == 1440 or (p["decisions"], body, group) == (1200, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    clock = dict(p["continuation"])
    assert clock.pop("observe") == ("first_03_to_023_from_alert" if mode in ("return","reach") else None)
    duration = clock.pop("reach_commands")
    assert type(duration) is int and duration == (12 if mode == "reach" else 0)
    assert clock.pop("reach_family") == ("discovery_outer_reach_v1" if mode == "reach" else None)
    rule = {k:clock.pop(k) for k in ("program", "monitor_from", "angle_rad", "run_length", "response")}
    assert identity(rule) == identity(dict(program=mode, monitor_from=182, run_length=3, angle_rad=.2,
                                            response="observe" if mode in ("r7", "v187") else "lateral_wave"))
    # Reuse only the historical assignment of policy slots to signed starts.
    eligible = "r7" if mode == "r7" else "v187"
    assert identity(clock) == identity(dict(repetition=int(group), first_tick=181,
                                            family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9"))
    return prior_inputs.binding(dict(p, cell_id=f"{key}_{eligible}_{group}", decisions=1440,
                                     continuation=dict(clock, program=eligible)))


TOTAL = 1078 + 48


def launch_evidence(plan, folder):
    prior_inputs.launch_evidence(plan, folder, lean=True, plant=True, reach=True)


def design(plan):
    root = Path(".")
    source = D / "creature_reach_return_design_v1.json"
    assert previous.digest(source) == "a4381516dba2dabf7b2683d060c9b17af0a816d9f96cbb393a4752ae4db5ecad"
    spec = json.loads(source.read_bytes())
    assert identity(spec) == identity({k: plan[k] for k in spec})
    assert spec["schema_version"] == "locolemotion_reach_return_design_v1"
    assert (plan["id"], plan["route"]) == ("sdk2-reach-return-v1", "sdk2-reach-return-route-v1")
    assert plan["independent_reader"] == (D / "check_creature_reach_return.py").as_posix()
    current = previous.read(root, spec["component"])
    before = previous.read(root, spec["previous_component"])
    assert before["plant_return"] == spec["previous_plan"] and before["return_design"] == spec["previous_design"]
    predecessor = previous.read(root, before["plant_return"])
    base = parent.design(predecessor)
    for field in ("seed", "starts", "bodies", "condition", "frequency", "eligibility", "opening", "opening_result",
                  "opening_schedules", "signed_transfer", "experiment", "executables", "runtime", "reply_policy",
                  "witness_policy", "shutdown", "exit_sequence", "godot_version", "instrumented_version",
                  "godot_dependencies", "pilot_bodies", "pilot_repetitions", "repetitions", "worker_limit_s",
                  "reconstruction_limit_s", "storage_min_gib", "trigger", "support_rule", "rule", "measurement"):
        assert identity(plan[field]) == identity(predecessor[field])
    assert dict(spec["reader_schedule"], question=predecessor["reader_schedule"]["question"]) == predecessor["reader_schedule"]
    assert plan["arms"] == ["r7", "v187", "return", "reach"]
    assert plan["landing"] == dict(trigger="first_03_to_023_from_alert", commands=12, rearm=False,
                                    sites=["front_left_foot", "front_right_foot", "rear_left_foot", "rear_right_foot"],
                                    before=[0, 3], after=[0, 2, 3], family="discovery_outer_reach_v1",
                                    additional_probes=[0, 1, 6, 12])
    assert plan["hosts"] == plan["measured_hosts"] == ["rapier_parry"] and plan["controller_sha256"] == IMAGE
    assert plan["gate_only_controls"] == {"rapier_parry": 103}
    assert plan["gates"] == predecessor["gates"] + [["stride-return-reach", "test_creature_reach_return", 48]]
    assert len(plan["gates"]) == 59 and sum(g[2] for g in plan["gates"]) == TOTAL
    assert plan["test_images"]["original"] == predecessor["discovery_image"]
    assert plan["test_images"]["sweep"] == predecessor["test_images"]["sweep"]
    assert [plan[k] for k in ("route_worlds", "main_worlds", "route_steps", "steps", "route_controls", "main_controls")] == [
        8, 32, 1200, 1440, 9600, 46080]
    assert plan["costs"] == dict(starts=40, setup_projections=320, transactions=55680, native_steps=55680,
                                 validate_per_image={"rapier_parry": 103}, route_validate=824, main_validate=3296)
    assert not any(plan[k] for k in ("world_build_count", "solver_steps", "automatic_adoption", "qualification_authority",
                    "training_data_authority", "physical_acceptance_authority", "release_authority", "challenge_execution_authority",
                    "equivalence_authority", "model_trained"))
    pins = {row["path"] for row in plan["source_pins"]}
    assert len(pins) == len(plan["source_pins"])
    assert all(q["path"] in pins for q in current["source_pins"])
    assert all(t.as_posix() in pins for t in D.glob("*.py")
               if any(s in t.name for s in ("creature_stride", "creature_plant_return", "creature_reach_return")))
    assert all(row["path"] in pins for row in spec["reviewed"].values())
    pilot = previous.read(root, spec["reviewed"]["plant"])
    geometry = previous.read(root, spec["reviewed"]["reach"])
    assert pilot["component"] == spec["previous_component"] and pilot["design"] == spec["previous_design"]
    assert not pilot["successful_route"] and pilot["world_build_count"] == 8 and pilot["withheld_worlds"] == 32
    assert geometry["input"] == spec["reviewed"]["plant"] and geometry["verified_boundary_count"] == 210
    assert geometry["loss_and_later"] == 93 and not geometry["confirmed_gain"]
    assert current["controller_preflight"]["gate_passed"] and current["core_tests"] == [527, 538, 538, 538]
    assert current["controller"] == plan["discovery_image"]
    results = {}
    for label in ("build", "delivery", "independent"):
        proof = current["checks"][label]
        folder = E.resolve(strict=True) / proof["archive_relative_path"]
        assert folder.resolve(strict=True) == folder and folder.parent == E.resolve()
        receipt = previous.read(folder, proof["receipt"])
        assert receipt["ok"] and receipt["source_and_input_receipts_unchanged"] and receipt["exit_code"] == 0
        assert receipt["prospective_tree"] == plan["build_tree"] and receipt["source_commit"] == plan["build_source"]
        result = previous.read(folder, receipt["stdout"])
        assert result["ok"] and result["world_build_count"] == result["solver_steps"] == 0
        results[label] = result
        if label == "build":
            assert proof["receipt"] == plan["build_receipt"] and result["build"] == plan["build_plan"]
            assert previous.read(folder, result["build"])["prospective_tree"] == plan["build_tree"]
            image, = [u["library"] for u in result["roles"] if u["role"] == "reach"]
            assert image == current["controller"]["library"] and previous.digest(previous.checked(folder, image)) == IMAGE
        if label == "delivery":
            assert result["old_commands"] == 21120 and result["refusals"] == 36 and result["delivery_success"]
            previous.checked(folder, result["comparisons"])
    review = results["independent"]
    assert review["verified"] == results["delivery"]["comparisons"] and review["success"]
    assert (review["matches"], review["comparisons"], review["mutation_refusals"]) == (12, 144, 96)
    assert all([row["changed"] for row in block] == [[6, 7]] * 12 for block in review["observations"].values())
    return base
