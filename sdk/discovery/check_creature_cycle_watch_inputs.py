"""Rebuild the observer declaration independently of the issuing process."""

import hashlib
import json
import os
from pathlib import Path
import sys

import check_creature_reach_return_inputs as earlier
from check_creature_reach_return_inputs import IMAGE, inputs
from creature_feedback_replay import identity
import creature_signed_reconstruction as previous


D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
TEST = ["stride-cycle-watch", "test_creature_cycle_watch", 83]
TOTAL = 1126 + 83


def reference(plan):
    pointer = plan["antecedents"][-2]
    assert pointer["path"] == (D/"creature_reach_return_v1.json").as_posix()
    return previous.read(Path("."), pointer)


def launch_evidence(plan, folder):
    # Reopen every historical launch with its original requirements.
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
    src = D/"creature_cycle_watch_design_v2.json"
    assert previous.digest(src) == "95ea8615b3d3f0713ba978a762962a5bf7c96fd2232c2a7bc31c1e3035c56eef"
    request = json.loads(src.read_bytes())
    assert identity(request) == identity({k: plan[k] for k in request})
    archive = reference(plan)
    inherited = earlier.design(archive)
    assert plan["schema_version"] == "locolemotion_cycle_watch_design_v2"
    assert plan["ledger_scope"] == archive["ledger_scope"]
    assert plan["gates"] == archive["gates"]+[TEST] and sum(t[2] for t in plan["gates"]) == TOTAL
    assert (plan["id"], plan["route"]) == ("sdk2-cycle-watch-v2", "sdk2-cycle-watch-route-v2")
    assert plan["independent_reader"] == (D/"check_creature_cycle_watch.py").as_posix()
    assert plan["watch"] == dict(speed_loss_m_s=.2, nose_rise_rad=.1, consecutive=3, start=520,
                                 first_possible=522, opening_period=360, stride_period=260,
                                 minimum_lead=24, maximum_lead=260)
    skip = set(request) | {"source_pins", "binding_digest", "id", "route", "gates", "independent_reader"}
    assert set(plan) == set(request) | set(archive)
    assert all(identity(plan[k]) == identity(archive[k]) for k in archive if k not in skip)
    index, study, cycle, speed, result, reach, history, old, proposal = [
        previous.read(Path("."), record) for record in request["antecedents"]]
    refusal = previous.read(Path("."), request["interruption"])
    first = previous.read(Path("."), index["watch_design"])
    assert refusal["pilot"]["status"] == "invalid" and refusal["declaration"] == index["cycle_watch"]
    assert refusal["component"] == request["antecedents"][0] and refusal["source_commit"] == plan["source_parent_commit"]
    assert refusal["diagnosis"]["error"] == "ValueError: Crossed reach plan"
    assert refusal["technical"]["main_withheld"] == 32 and refusal["technical"]["graded"] == 0
    assert first["antecedents"][1:] == request["antecedents"][1:]
    for key in first.keys() - {"schema_version", "antecedents", "source_parent_commit"}:
        assert identity(first[key]) == identity(request[key])
    assert old == archive and history["reach_return"] == request["antecedents"][-2]
    assert reach["declaration"] == history["reach_return"] and proposal["controller_sha256"] == IMAGE
    assert reach["design"] == history["return_design"] == request["antecedents"][-1]
    assert result["closed_comparisons"]["reach_return"] == request["antecedents"][5]
    assert study["closed_comparisons"]["own_period"] == request["antecedents"][2]
    assert cycle["independent_agreement"] and speed["independent_agreement"]
    assert cycle["decision"]["prior_decision"] == speed["decision"]
    assert cycle["decision"]["scores"]["speed"]["control"] == {"silent": 8}
    assert speed["decision"]["scores"]["speed"]["control"] == {"nuisance": 8}
    assert cycle["decision"]["primary"] is True and speed["decision"]["primary"] is False
    paths = {item["path"] for item in plan["source_pins"]}
    assert len(paths) == len(plan["source_pins"]) and src.as_posix() in paths
    assert all(row["path"] in paths for row in archive["source_pins"]+index["source_pins"]+request["antecedents"])
    assert request["interruption"]["path"] in paths
    assert all(p.as_posix() in paths for p in D.glob("*creature_cycle_watch*.py"))
    historical = reach["route"]
    base = E.resolve(strict=True) / historical["archive_relative_path"]
    assert base.resolve(strict=True) == base and base.parent == E.resolve()
    before = previous.read(base, historical["receipt"])["bindings"]
    assert hashlib.sha256(identity(before)).hexdigest() == old["binding_digest"]
    public = {r["path"]: r["sha256"] for r in plan["source_pins"]}
    assert sorted(row["path"] for row in index["source_pins"] if row["sha256"] != public[row["path"]]) == [
        "sdk/discovery/check_creature_cycle_watch_inputs.py", "sdk/discovery/check_creature_feedback.py",
        "sdk/discovery/creature_cycle_watch_contract.py", "sdk/discovery/creature_feedback_contract.py",
        "sdk/discovery/creature_feedback_observation.py", "sdk/discovery/creature_stride_transfer_jobs.py",
        "sdk/discovery/run_creature_feedback.py", "sdk/discovery/test_creature_cycle_watch.py"]
    sources = {k: public[Path(k).as_posix()] for k in before["source"]}
    # Reconstruct the registered observer roster, including code added for
    # that publication. Future experiments have separate source bindings.
    for path, digest in public.items():
        if path.startswith("sdk/discovery/") and path.endswith(".py"):
            sources[str(Path(path))] = digest
    assert hashlib.sha256(identity(dict(before, source=sources))).hexdigest() == plan["binding_digest"]
    return inherited
