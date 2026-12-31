"""Reconstruct each assigned trial and template without the owner packet builder."""

import json
import re
from pathlib import Path

import creature_signed_reconstruction as previous
import check_creature_stride_transfer_inputs as prior_inputs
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
            for arm in (("return", "v187", "r7") if r else ("r7", "v187", "return")):
                for sign in (0, 1):
                    key = f"rapier_parry_{b}_1_7_{sign}"
                    cell = f"{key}_{arm}_{r}"
                    spec = dict(first_tick=181, program=arm, repetition=r, angle_rad=0.2,
                                family="discovery_stride_260_420_9" if arm != "r7" else "lateral_wave",
                                monitor_from=182, run_length=3, response="lateral_wave" if arm == "return" else "observe")
                    packet = dict(original[key], schema_version="locolemotion_lean_return_input_v1",
                                  cell_id=cell, continuation=spec, decisions=1200 if route else 1440)
                    assert packet["seed"] == 1062259 and packet["lateral_velocity_m_s"] == (-.0045, .0045)[sign]
                    assert packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                    assert cell not in packets and packet["attempt_id"] == name and packet["source_commit"] == rev
                    binding(packet)
                    packets[cell] = packet
    assert len(original) == (8 if route else 16) and len(packets) == (6 if route else 24)
    return packets, profiles, image


def binding(p):
    match = re.fullmatch(r"(rapier_parry_([24])_1_7_[01])_(v187|r7|return)_([01])", p["cell_id"])
    assert match and p["host"] == "rapier_parry" and p["schema_version"] == "locolemotion_lean_return_input_v1"
    assert p["controller_sha256"] == IMAGE and "jolt_meter" not in p and "engine_sha256" not in p
    key, body, mode, group = match.groups()
    assert p["decisions"] == 1440 or (p["decisions"], body, group) == (1200, "2", "0")
    assert p["arm"] == "rise_mid" and p["frequency"] == 120 and p["seed"] == 1062259
    clock = dict(p["continuation"])
    rule = {k:clock.pop(k) for k in ("program", "monitor_from", "angle_rad", "run_length", "response")}
    assert identity(rule) == identity(dict(program=mode, monitor_from=182, run_length=3, angle_rad=.2,
                                            response="observe" if mode != "return" else "lateral_wave"))
    # Reuse only the historical assignment of policy slots to signed starts.
    eligible = "r7" if mode == "r7" else "v187"
    assert identity(clock) == identity(dict(repetition=int(group), first_tick=181,
                                            family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9"))
    return prior_inputs.binding(dict(p, cell_id=f"{key}_{eligible}_{group}", decisions=1440,
                                     continuation=dict(clock, program=eligible)))


TOTAL = 939 + 56


def launch_evidence(plan, folder):
    prior_inputs.launch_evidence(plan, folder, lean=True)



def check_reader_versions(source, recorded):
    """Check the two fixed versions without relying on the launcher's projection."""
    import hashlib

    assert len(source) == 16187
    assert hashlib.sha256(source).hexdigest() == "019235dfb202bced2e9e9b0cb43b76107b62d26b160f8912fd63b78a89182dd4"
    assert recorded == "3bb7aa282512645f7187fa32a98055cfb46b283188a7305801386e73feb9e0c2"
    # Lines 61 through 65 implement the later Jolt-only horizon.
    lines = source.splitlines(keepends=True)
    assert len(lines) == 296
    prior = b"".join(lines[:60] + lines[65:])
    assert len(prior) == 15961 and hashlib.sha256(prior).hexdigest() == recorded


def correction(root, design):
    old = previous.read(root, design["previous_design"])
    book = previous.read(root, design["component"])
    trial = previous.read(root, design["previous_plan"])
    assert book["previous_component"] == old["component"]
    assert book["source_parent_commit"] == old["source_parent_commit"]
    assert book["return_design"] == design["previous_design"] and book["lean_return"] == design["previous_plan"]
    assert [trial["route"], trial["id"]] == ["sdk2-lean-return-route-v2", "sdk2-lean-return-v2"]
    for key, value in old.items():
        assert identity(trial[key]) == identity(value)
        if key not in ("source_parent_commit", "component"):
            assert identity(design[key]) == identity(value)
    failed = previous.read(root, design["stopped_pilot"])
    offline = previous.read(root, design["reader_check"])
    for record in (failed, offline):
        assert record["all_attempts_retained"] and record["component"] == {k:design["component"][k] for k in ("path","sha256")}
        assert record["source_commit"] == design["source_parent_commit"]
        assert not any(record[k] for k in ("release_authority", "confirmed_gain", "physical_acceptance_authority"))
    assert failed["protocol"] == design["previous_plan"] and failed["design"] == design["previous_design"]
    assert failed["status"] == "invalid_pilot_reader_horizon_refusal" and failed["outcome"] is None
    assert [failed[k] for k in ("invalid_worlds", "withheld_worlds", "verified_decisions", "scored_worlds")] == [6,24,0,0]
    job, = failed["jobs"]
    reader = job["failed_verification"]
    assert job["owner"] == trial["route"] and job["hold"] == trial["id"]
    assert job["main_untouched"] and not job["route_authority"] and not reader["ok"]
    assert offline["design"]["parents"] == [[trial["route"], job["receipt"]["sha256"]],
                                           [reader["archive_relative_path"], reader["receipt"]["sha256"]]]
    proof = offline["summary"]
    data = proof["result"]
    assert proof["agreement"] and data["downstream_exact"] and data["unscored"] and not data["can_authorize"]
    assert [data[k] for k in ("original_refusals","streams","commands","observations","main_withheld")] == [6,6,7200,7206,24]
    check_reader_versions((D / "creature_jolt_reconstruction.py").read_bytes(), proof["controls"]["script"])
    spec = design["reader_repair"]
    assert spec["worker_count"] == 4 and spec["serial_required"]
    assert not any(spec[k] for k in ("old_pilot_authority", "old_main_permission", "transfer_of_grade"))
    return old


def design(plan):
    root = Path(".")
    path = D / "creature_lean_return_design_v3.json"
    assert previous.digest(path) == "c0303794952fd07a13984a5240cc2775f9d33b213429d81683e0273e9d6bbc52"
    original = json.loads(path.read_bytes())
    assert identity(original) == identity({k:plan[k] for k in original})
    assert plan["schema_version"] == "locolemotion_lean_return_design_v1"
    inherited = previous.read(root, original["inherited_gate"])
    base = prior_inputs.design(inherited)
    component = previous.read(root, original["component"])
    predecessor = correction(root, original)
    assert previous.read(root, predecessor["component"])["stride_transfer"] == original["inherited_gate"]
    assert (plan["id"], plan["route"]) == ("sdk2-lean-return-v3","sdk2-lean-return-route-v3")
    assert plan["independent_reader"] == (D / "check_creature_lean_return.py").as_posix()
    assert dict(plan["reader_schedule"], question=inherited["reader_schedule"]["question"]) == inherited["reader_schedule"]
    audit = original["preflight_refusal"]
    where = E / audit["archive_relative_path"]
    assert where.resolve().parent == E.resolve()
    rec = previous.read(where, audit["receipt"])
    ref = previous.read(where, rec["stdout"])
    assert rec["ok"] and not ref["start_authorized"] and ref["disposition"] == "budget_refused"
    assert ref["plan"] == original["rejected_plan"] and ref["design"] == original["rejected_design"]
    assert previous.read(root,ref["plan"])["costs"] == previous.read(root,ref["design"])["costs"]
    counts = [v["rapier_parry"] for v in ref["evidence"].values()]
    assert sorted(counts) == [[4,836,836],[16,23040,23040]]
    assert ref["reported"] == 83520 and ref["focused"] == 548
    assert plan["costs"]["native_steps"] == ref["expected"] == 6*1200 + 24*1440
    assert plan["costs"]["transactions"] == plan["route_controls"] + plan["main_controls"] == ref["expected"]
    assert plan["controller_sha256"] == IMAGE and plan["test_images"]["discovery"] == 9
    assert [plan[k] for k in ("route_steps","steps","route_controls","main_controls",
                                "route_worlds","main_worlds")] == [1200,1440,7200,34560,6,24]
    assert plan["hosts"] == plan["measured_hosts"] == ["rapier_parry"]
    assert plan["arms"] == ["r7","v187","return"] and plan["gate_only_controls"] == {"rapier_parry":83}
    assert plan["gates"] == inherited["gates"] + [["stride-lean-return","test_creature_lean_return",56]]
    assert len(plan["gates"]) == 56 and sum(v[-1] for v in plan["gates"]) == TOTAL
    assert plan["trigger"] == dict(first=182, threshold_rad=.2, relation="strictly_greater",
                                  observations=3, family="lateral_wave", minimum_lead=12)
    for name in ("seed","starts","condition","pilot_bodies","bodies","eligibility","frequency","discovery_image",
                 "signed_transfer","controller_sha256","build_receipt","build_plan","opening_schedules","experiment",
                 "opening","opening_result","runtime","executables","godot_version","instrumented_version",
                 "godot_dependencies","witness_policy","reply_policy","pilot_repetitions","repetitions"):
        assert identity(plan[name]) == identity(inherited[name])
    assert not any(plan[k] for k in ("world_build_count","solver_steps","physical_acceptance_authority",
                   "automatic_adoption","equivalence_authority","model_trained","training_data_authority",
                   "qualification_authority","challenge_execution_authority","release_authority"))
    sources = {r["path"] for r in plan["source_pins"]}
    assert len(sources) == len(plan["source_pins"]) and path.as_posix() in sources
    assert all(v["path"] in sources for v in component["source_pins"])
    assert all(t.as_posix() in sources for t in D.glob("*creature_lean_return*.py"))
    assert all(v["path"] in sources for v in original["reviewed"].values())
    for name in ("component", "previous_plan", "previous_design", "stopped_pilot", "reader_check"):
        assert original[name]["path"] in sources
    bundles = {k:previous.read(root,v) for k,v in original["reviewed"].items()}
    assert all(v["source_commit"] == predecessor["source_parent_commit"] and v["all_attempts_retained"]
               for v in bundles.values())
    runs = bundles.pop("transfer")
    assert runs["pilot_worlds"] == 16 and runs["main_worlds"] == 64 and runs["accounting_agreement"]
    assert runs["verified_decisions"] == 95504 and runs["all_claims_accounted"]
    assert not runs["outcome"]["signed_lead"] and not runs["outcome"]["observed_before_response"]
    assert all(v["summary"]["agreement"] for v in bundles.values())
    evidence = {k:v["summary"]["result"] for k,v in bundles.items()}
    assert evidence["warning"]["groups"]["rapier_parry"]["lean"]["labels"] == dict(timely=8,quiet=8)
    assert not evidence["period"]["prioritize"] and evidence["width"]["matched"]
    assert evidence["speed"]["commands"] == 95504 and evidence["reversion"]["nominate"]
    assert evidence["reversion"]["prefix_match"] and not evidence["reversion"]["physical_effect"]
    measures = runs["outcome"]["cases"]
    assert len(evidence["reversion"]["cells"]) == 8
    for b in (2,4):
        for s in (0,1):
            for r in (0,1):
                old = f"rapier_parry_{b}_1_7_{s}_v187_{r}"
                ref = measures[old.replace("v187","r7")]
                assert ref["screen"]["verdict"] == ref["full"]["verdict"] == "eligible"
                assert measures[old]["screen"]["verdict"] == "eligible"
                assert measures[old]["full"]["ties"] == [["tilt",None]]
                response = evidence["reversion"]["cells"][old]
                assert response["changed"] == [0,2,4,5,6] and 20 <= response["lead"] <= 29
                assert measures[old]["full"]["first_at_600hz"] == 5*(response["tick"]+response["lead"])
    return base
