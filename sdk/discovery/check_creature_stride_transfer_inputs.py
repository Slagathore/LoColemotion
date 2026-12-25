"""Read the two selected schedules, independently of the packet producer."""
import copy
import math
import re
from collections import Counter
from pathlib import Path

import creature_signed_reconstruction as previous
from creature_batch import bridge
from creature_feedback_replay import identity, STATE, COMMAND
from creature_stride_repeat_action import Cell, PROBES


IMAGE = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd"
D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")


def inputs(plan, rev, route, name):
    assert type(route) is bool and plan["controller_sha256"] == IMAGE
    prior = previous.read(Path("."), plan["signed_transfer"])
    source = plan["discovery_image"]
    image = previous.checked(E / source["archive_relative_path"], source["library"])
    assert previous.digest(image) == IMAGE
    original, profiles, library = previous.setup_inputs(prior, rev, route, name, image, [7])
    assert library == image and list(profiles) == ["rise_mid"]
    packets = {}
    for host in ("mujoco", "rapier_parry", "godot_jolt", "godot_jolt_metered"):
        for rep in ([0] if route else [0, 1]):
            for b in ([2] if route else [2, 4]):
                for mode in (("v187", "r7") if rep else ("r7", "v187")):
                    for side in (0, 1):
                        base = f"{host}_{b}_1_7_{side}"
                        cell = f"{base}_{mode}_{rep}"
                        family = "lateral_wave" if mode == "r7" else "discovery_stride_260_420_9"
                        p = dict(original[base], cell_id=cell, schema_version="locolemotion_stride_transfer_input_v1",
                                 decisions=209 if route else 1440,
                                 continuation=dict(family=family, first_tick=181, program=mode, repetition=rep))
                        assert p["controller_sha256"] == IMAGE and p["arm"] == "rise_mid" and p["seed"] == 1062259
                        assert p["lateral_velocity_m_s"] == [-.0045, .0045][side]
                        assert p["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.] * 2
                        assert cell not in packets and p["attempt_id"] == name and p["source_commit"] == rev
                        binding(p)
                        packets[cell] = p
    assert len(original) == (8 if route else 16) and len(packets) == (16 if route else 64)
    return packets, profiles, image


def binding(p):
    # The first return slot and the candidate slot in the frozen repetitions.
    match = re.fullmatch(r"(mujoco|rapier_parry|godot_jolt|godot_jolt_metered)_([24])_1_7_([01])_(r7|v187)_([01])",
                         p["cell_id"])
    assert match
    host, body, side, mode, group = match.groups()
    b, s, r = int(body), int(side), int(group)
    assert host == ("godot_jolt_metered" if "jolt_meter" in p else p["host"])
    assert p["decisions"] == 1440 or (b, r, p["decisions"]) == (2, 0, 209)
    assert p["assignment"]["cell_id"] == f"amplitude_{b}_1_7_{s}"
    assert p["continuation"] == dict(program=mode, repetition=r, first_tick=181,
                                     family="lateral_wave" if mode == "r7" else "discovery_stride_260_420_9")
    if mode == "r7":
        slot = 6 + (s ^ 1 ^ r ^ int(b == 4))
    else:
        # Slot order rotates with the body as well as the repetition.
        signed_slots = {(2, 0): (4, 5), (2, 1): (21, 20), (4, 0): (2, 3), (4, 1): (16, 17)}
        slot = signed_slots[b, r][s]
    return dict(p["assignment"], cell_id=f"repeat_{b}_{s}_{r}_{mode}_{slot:02d}")


def design(plan):
    import json
    declared = D / "creature_stride_transfer_design_v1.json"
    assert previous.digest(declared) == "8a2139bb1d22ca990717ee73730ab0716c48ea81b32c0c2b1a54ad80f592bfd8"
    frozen = json.loads(declared.read_bytes())
    assert identity(frozen) == identity({k: plan[k] for k in frozen})
    schedule = frozen["reader_schedule"]
    assert (schedule["width"],schedule["limit_s"]) == (4,900)
    rehearsal = json.loads(previous.checked(Path("."), schedule["reference"]).read_bytes())
    assert rehearsal["source_commit"] == plan["source_parent_commit"]
    assert rehearsal["summary"]["agreement"] and rehearsal["summary"]["result"]["propose"]
    assert all(p["cleared"] and p["batch_ns"] < p["serial_ns"]
               for p in rehearsal["summary"]["result"]["pairs"])
    assert plan["schema_version"] == "locolemotion_stride_transfer_design_v1"
    assert (plan["id"], plan["route"]) == ("sdk2-stride-transfer-v1", "sdk2-stride-transfer-route-v1")
    assert plan["arms"] == ["r7", "v187"] and plan["pilot_repetitions"] == 1 and plan["repetitions"] == 2
    assert plan["hosts"] == list(previous.HOSTS)
    assert [plan[k] for k in ("route_controls", "main_controls", "route_steps", "steps",
                              "route_worlds", "main_worlds")] == [3344, 92160, 209, 1440, 16, 64]
    assert plan["gate_only_controls"] == dict(zip(plan["hosts"], (54, 73, 93, 101)))
    assert plan["independent_reader"] == "sdk/discovery/check_creature_stride_transfer.py"
    root = Path(".")
    base = previous.read(root, plan["signed_transfer"])
    previous.design(base)
    suites = plan["test_images"]
    assert [suites[k] for k in ("baseline","previous","discovery","fixture_suite")] == [3,44,8,"stride-images"]
    assert suites["sweep"]["path"] == "sdk/discovery/creature_stride_sweep_design_v1.json"
    assert suites["sweep"]["sha256"] == "930cd1299a16c571885a9110866a2e7e4c62d8e2e02ac2741a528c85797e248e"
    assert previous.read(root, suites["sweep"])["core_sha256"] == IMAGE
    for k in ("eligibility", "steps", "hosts", "seed", "starts", "condition", "bodies", "pilot_bodies",
              "godot_dependencies", "godot_version", "instrumented_version", "executables", "runtime",
              "reply_policy", "witness_policy", "opening", "opening_result", "experiment", "frequency"):
        assert identity(base[k]) == identity(plan[k])
    assert plan["gates"][:-8] == previous.read(root, plan["inherited_gate"])["gates"]
    counts = [23, 19, 20, 16, 16, 17, 24, 49]
    tasks = ("action", "sweep", "rank", "images", "segments", "repeat", "retention", "transfer")
    assert plan["gates"][-8:] == [["stride-"+n, "test_creature_stride_"+n, c] for n,c in zip(tasks, counts, strict=True)]
    assert len(set(v[0] for v in plan["gates"])) == len(plan["gates"]) == 55
    assert sum(v[-1] for v in plan["gates"]) == 939
    assert not any(plan[k] for k in ("physical_acceptance_authority", "model_trained", "automatic_adoption",
                   "qualification_authority", "challenge_execution_authority", "equivalence_authority",
                   "training_data_authority", "release_authority", "world_build_count", "solver_steps"))
    manifest = previous.read(root, plan["component"])
    used = {v["path"] for v in plan["source_pins"]}
    assert len(used) == len(plan["source_pins"]) and all(x["path"] in used for x in manifest["source_pins"])
    # Check every historical binding, including the 27 stride modules present at 973517a8.
    historical = D / "creature_stride_transfer_v1.json"
    assert previous.digest(historical) == "17dbbb5cff3037228757242129950661eab9c4523655b676ae136f857637d754"
    import json
    assert identity(plan["source_pins"]) == identity(json.loads(historical.read_bytes())["source_pins"])
    assert sum("creature_stride" in path and path.endswith(".py") for path in used) == 27
    assert manifest["discovery_image"] == plan["discovery_image"]
    image = plan["discovery_image"]
    folder = E/image["archive_relative_path"]
    record = previous.read(folder, plan["build_receipt"])
    output = previous.read(folder, record["stdout"])
    assert record["ok"] and output["ok"] and output["counts"] == [526, 531]
    assert output["build"] == plan["build_plan"]
    assert previous.read(folder, plan["build_plan"])["prospective_tree"] == plan["build_tree"]
    assert output["source_commit"] == record["source_commit"] == plan["build_source"]
    lib, = [a["library"] for a in output["roles"] if a["role"] == "discovery" and not a["exit_code"]]
    assert lib == image["library"] and previous.digest(previous.checked(folder, lib)) == IMAGE == plan["controller_sha256"]
    assert lib["sha256"] == previous.read(root, plan["opening_schedules"])["core_sha256"]
    assert plan["selection_result"] == manifest["closed_comparisons"]["stride"]
    assert plan["copy_budget"] == manifest["closed_comparisons"]["priorCopyC"]
    assert plan["miss_review"] == manifest["closed_comparisons"]["strideMiss"]
    result = previous.read(root, plan["selection_result"])
    assert result["accounting_agreement"] and result["survivors"] == [187]
    assert previous.read(root, plan["miss_review"])["summary"]["agreement"]
    for row in result["programs"]:
        cases = {(v["body"], v["start"], v["group"]): v for v in row["cases"]}
        assert len(cases) == len(row["cases"]) == 12
        tested = 0
        for b in (2, 4):
            for s in (0, 1):
                for g in (0, 1, 2):
                    item = cases[b,s,g]
                    accepted = all(not item[k]["reasons"] and (item[k]["margin"] or 0) > 0 for k in ("screen", "full"))
                    assert item["passed"] is accepted
                    tested += accepted
        assert tested == row["passes"] == {187:12, 2:11, 109:11}[row["index"]]
    assert [r["index"] for r in result["programs"]] == [187, 2, 109]
    checked = previous.read(root, plan["copy_budget"])["summary"]["result"]
    assert checked["pairs"] == 16 and checked["repetitions"] == 2 and checked["planned_new_main"] == 64
    assert checked["copies_excluded_from_future_score"]
    for h in previous.HOSTS:
        assert checked["agree"][h]["unknown"] == (4 if h == "godot_jolt" else 0)
        assert all(checked["agree"][h][k] == 4 for k in ("states", "terminal", "canonical", "words", "verdict", "delivery"))
    return base


def launch_evidence(plan, folder, *, lean=False, timed=False, plant=False, reach=False):
    import os
    import sys
    import json
    bins = [os.environ["PORTABLE_BATCH_BASELINE_CORE"], os.environ["QUADRUPED_TEST_CORE"]]
    assert type(reach) is bool and (not reach or plant)
    assert reach == (plan.get("schema_version") == "locolemotion_reach_return_design_v1")
    source = plan["test_images"]["original"] if reach else plan["discovery_image"]
    binary = previous.checked(E.resolve() / source["archive_relative_path"], source["library"])
    bins.append(str(binary))
    assert [previous.digest(Path(p)) for p in bins] == [plan["runtime"]["baseline"], plan["runtime"]["core"], IMAGE]
    if reach:
        from check_creature_reach_return_inputs import IMAGE as expected
        actual = plan["discovery_image"]
        image = previous.checked(E.resolve() / actual["archive_relative_path"], actual["library"])
        assert previous.digest(image) == plan["controller_sha256"] == expected != IMAGE
        bins.append(str(image))
    paths = []
    for number, (label, module, _) in enumerate(plan["gates"]):
        leaf = json.loads((folder / (label+"-gate") / "leaf.json").read_bytes())
        assert leaf["command"] == [sys.executable, "-B", "-m", "unittest", "-v", module]
        env = leaf["env"]
        assert env["PORTABLE_BATCH_BASELINE_CORE"] == bins[0]
        role = 2 if label.startswith("stride-") else int(number >= 3)
        if reach and number == 58:
            assert (label, module) == ("stride-return-reach", "test_creature_reach_return")
            role = 3
        assert env["QUADRUPED_TEST_CORE"] == env["SPORESPORE_LOCOMOTION_LIBRARY"] == bins[role]
        if role >= 2:
            assert env["LOCO_STRIDE_TEST_DESIGN"] == plan["test_images"]["sweep"]["sha256"]
        else:
            assert "LOCO_STRIDE_TEST_DESIGN" not in env
        if module == "test_creature_stride_images":
            assert env["LOCO_STRIDE_FIXTURE_CORE"] == bins[1]
        else:
            assert "LOCO_STRIDE_FIXTURE_CORE" not in env
        paths.append(role)
    assert type(timed) is type(lean) is bool and (not timed or lean)
    assert timed == (plan.get("schema_version") == "locolemotion_timed_return_design_v1")
    assert type(plant) is bool and (not plant or lean and not timed)
    assert (plant and not reach) == (plan.get("schema_version") == "locolemotion_plant_return_design_v1")
    assert (lean and not timed and not plant) == (plan.get("schema_version") == "locolemotion_lean_return_design_v1")
    assert paths == [0]*3 + [1]*44 + [2]*(11 if plant else 10 if timed else 9 if lean else 8) + ([3] if reach else [])
