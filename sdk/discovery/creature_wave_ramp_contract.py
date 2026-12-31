"""Authorize only the four signed pairs and the restoration timing comparison."""

import sys
from pathlib import Path

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_wave_tail_contract as previous
import creature_stride_transfer_contract as prior
from creature_signed_contract import host, runtime, rapier_image, identify, expected_id
from creature_wave_ramp import IMAGE, HOST, PROGRAMS, PILOT, END, EXTRA, label, packets, schedule
from creature_wave_ramp_score import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_wave_ramp_v3.json"
DESIGN = D / "creature_wave_ramp_design_v3.json"
COMPONENT = D / "creature_comparison_component_v88.json"
FIELD = "wave_ramp"
READER = D / "check_creature_wave_ramp.py"
ATTEMPT = "locolemotion_wave_ramp_attempt_v3"
DESIGN_SHA = "9f883055b9f5e438508ef61524f0636a71b15fd1e1d0394b291e01da672bfe69"
REGISTRATION = ("stride-wave-ramp", "test_creature_wave_ramp", 124)
GATES = previous.GATES + [REGISTRATION]
CHECKS = {HOST: 128}
controller_image = previous.controller_image


def keys(route=True):
    require(type(route) is bool, "Unknown wave role")
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def preserve(data, refs):
    """Keep the refused pilot and both earlier controls bound to their original files."""
    refused, replay = data["refusal"], data["diagnosis"]
    seed = data["original_plan"]
    require(data["original_freeze"]["wave_ramp"] == refs["original_plan"] == refused["declaration"]
            and data["original_freeze"]["wave_design"] == refs["original_design"] == refused["design"]
            and refused["previous_component"] == replay["previous_component"] == refs["original_freeze"]
            and data["interruption"]["previous_component"] == refs["original_freeze"]
            and data["interruption"]["closed_comparisons"] ==
                dict(wave_ramp_failure=refs["refusal"], wave_ramp_replay_stop=refs["diagnosis"])
            and replay["pilot"] == refs["refusal"] and replay["independent_agreement"] is True
            and refused["source_commit"] == replay["source_commit"] == data["interruption"]["source_parent_commit"]
            and refused["pilot_independently_verified"] is refused["launch_main"] is replay["original_reader_passed"] is False
            and refused["pilot_worlds"] == refused["invalid_for_comparison"] == 6
            and refused["withheld_worlds"] == 24 and refused["graded_worlds"] == 0 and refused["failed_parts"] == 4
            and refused["completed_commands"] == 9360 and replay["decision"]["first_block"] == "missing_windows"
            and seed["id"] == "sdk2-wave-ramp-v1" and seed["route"] == refused["artifacts"]["owner"]
            and refused["receipt_digests"] == replay["input_receipts"], "Missing prior reader refusal")
    for name, expected in refused["receipt_digests"].items():
        folder = ARCHIVE.resolve(strict=True) / name
        require(folder.resolve(strict=True) == folder and folder.parent == ARCHIVE.resolve()
                and sha(folder / "receipt.json") == expected, "Changed refused input")
    for ref in replay["attempts"].values():
        checked(ARCHIVE.resolve(strict=True) / ref["archive_relative_path"], ref["receipt"])
    mark, run = data["failed_panel"], data["replication"]
    result, history = run["main"], data["histories"]
    old, pros = data["base"], data["comparison"]
    previous.validate_plan(old)
    previous.confirm_pilot(run["route"]["decision"])
    require(pros["wave_tail"] == run["declaration"] == refs["base"]
            and run["component"] == history["component"] == mark["previous_component"] == refs["comparison"]
            and mark["closed_comparisons"] == dict(wave_tail=refs["replication"], wave_persistence=refs["histories"])
            and mark["source_parent_commit"] == run["source_commit"] == history["source_commit"]
            and history["source_result"] == refs["replication"] and history["independent_agreement"]
            and run["earlier_result"] == refs["earlier"] and data["earlier"]["neutral_lead"]
            and old["id"] == "sdk2-wave-tail-v1" and old["controller_sha256"] == run["controller_sha256"] == IMAGE,
            "Changed earlier comparison")
    verdict = result["decision"]
    require(result["complete"] and result["worlds"] == 24 and result["controls"] == 51840
            and mark["combined_success"] is result["success"] is result["delivery_review"] is False
            and verdict["copies_agree"] and verdict["coverage"] and not verdict["all_delivered"]
            and verdict["assessment"] == history["decision"]["decision"] == mark["assessment"]
            and verdict["assessment"]["counts"] == {"direct":{"miss":4}, "neutral":{"gain":4}}
            and verdict["assessment"]["persists"] == {"direct":False, "neutral":False}
            and verdict["assessment"]["uniform_preference"] is None, "Changed all-start decision")
    cases = run["delivery_audit"]["starts"]
    require(set(cases) == set(result["outcomes"]) == set(previous.keys(False))
            and sum(not w["eligible"] for w in cases.values()) == 6
            and sum(len(w["crossings"]) for w in cases.values()) == 172
            and all(history["decision"]["roles"][k]["exact"] == 8 for k in previous.PROGRAMS),
            "Changed historical population")
    for name, delivery in cases.items():
        row = result["outcomes"][name]
        require(delivery["eligible"] is row["delivery"] is (not delivery["crossings"]),
                "Changed delivery")
        if "_direct_" in name:
            fail = row["failure"]
            require(row["status"] == "miss" and fail["tilt"][0] < fail["torso_contact"][0]
                    and all(hit["boundary"] > fail["torso_contact"][0] for hit in delivery["crossings"]),
                    "Lost motion veto")
        else:
            require(row["status"] == "eligible" and delivery["eligible"], "Changed earlier controls")


def preserve_lead(data, refs):
    """Check the lead as recorded. Earlier launches cannot authorize a new role."""
    published = data["lead_release"]
    trial, audit = data["lead_result"], data["lead_history"]
    rule = data["lead_plan"]
    snapshot = data["lead_freeze"]
    require(snapshot["wave_ramp"] == trial["declaration"] == refs["lead_plan"]
            and snapshot["wave_design"] == trial["design"] == refs["lead_design"]
            and trial["component"] == audit["component"] == published["previous_component"] == refs["lead_freeze"]
            and published["closed_comparisons"] == dict(wave_ramp=refs["lead_result"], wave_timing=refs["lead_history"])
            and audit["source_result"] == refs["lead_result"]
            and trial["source_commit"] == audit["source_commit"] == published["source_parent_commit"]
            and trial["source_runtime_sha256"] == rule["binding_digest"]
            and trial["controller_sha256"] == rule["controller_sha256"] == IMAGE
            and trial["refused_pilot"] == refs["refusal"]
            and rule["route"] == "sdk2-wave-ramp-route-v2" and rule["id"] == "sdk2-wave-ramp-v2",
            "Wrong source for timing confirmation")
    previous_main, previous_pilot = trial["main"], trial["route"]
    matched = previous_main["decision"]
    score = matched["assessment"]
    require(matched["all_delivered"] is matched["coverage"] is matched["copies_agree"] is True
            and published["combined_success"] is published["delivery_review"] is True
            and audit["independent_agreement"] is audit["decision"]["history_ok"] is True
            and trial["history_agreement"] is published["historical_match"] is True
            and score == audit["decision"]["decision"] == published["assessment"]
            and score["counts"] == {"ramp": {"gain":4}, "neutral": {"gain":4}}
            and score["uniform_preference"] == trial["uniform_preference"] == "ramp"
            and score["persists"] == trial["persistence"] == {"ramp":True, "neutral":True}
            and len(score["cases"]) == 4 and all(c["preference"] == "ramp" for c in score["cases"]),
            "Changed selected lead")
    confirm_pilot(previous_pilot["decision"])
    require(previous_main["prior"] == dict(source=rule["route"], owner_sha256=previous_pilot["receipt"]["sha256"],
                verification=previous_pilot["reader"]["archive_relative_path"],
                verification_sha256=previous_pilot["reader"]["receipt"]["sha256"]), "Lost prior pilot link")
    for role, launch, route, cells, commands in (
            (previous_pilot, rule["route"], True, 6, 9360), (previous_main, rule["id"], False, 24, 51840)):
        require(role["archive_relative_path"] == launch and role["route"] is route
                and role["complete"] is role["success"] is role["delivery_review"] is True
                and role["source_commit"] == trial["source_commit"] and role["controls"] == commands
                and role["technical_invalid"] == role["withheld"] == 0 and role["worlds"] == cells
                and role["graded"] == (0 if route else 24) and set(role["outcomes"]) == set(keys(route)),
                "Changed prior timing population")
        for saved in (role, role["reader"]):
            name = saved["archive_relative_path"]
            folder = ARCHIVE.resolve(strict=True) / name
            require(folder.resolve(strict=True) == folder and folder.parent == ARCHIVE.resolve()
                    and published["receipt_digests"][name] == saved["receipt"]["sha256"], "Earlier binding changed")
            checked(folder, saved["receipt"])


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Wrong restoration design")
    spec = load(DESIGN)
    refs = spec["predecessors"]
    pre = {k: load(checked(ROOT, path)) for k, path in refs.items()}
    preserve(pre, refs)
    preserve_lead(pre, refs)
    unchanged = (
        "ledger_scope", "step", "order",
        "trigger", "measurement", "controls", "arms", "response",
        "safety", "capture", "agreement", "route_rule", "rule",
        "combined_rule", "route_steps", "steps", "route_worlds", "main_worlds",
        "route_controls", "main_controls", "costs", "budget", "stop",
        "split", "image_roles", "gate_only_controls",
    )
    require(spec["schema_version"] == "locolemotion_wave_ramp_design_v3"
            and all(encode(spec[k]) == encode(pre["original_design"][k]) == encode(pre["lead_design"][k])
                    == encode(pre["lead_plan"][k]) for k in unchanged),
            "Changed restoration experiment during confirmation")
    old = pre["base"]
    expected = old["response"].copy()
    del expected["direct"]
    expected.update(ramp="ramp_on_alarm", ramp_hold=0, probe_offsets=[0,1,12,31,32,62,63,64,94,95,96])
    require(spec["step"] == "refine" and spec["ledger_scope"] == old["ledger_scope"]
            and spec["trigger"] == old["trigger"] and spec["response"] == expected
            and spec["arms"] == list(PROGRAMS) and spec["gate_only_controls"] == CHECKS
            and spec["route_steps"] == PILOT and spec["steps"] == END
            and (spec["route_worlds"], spec["main_worlds"]) == (6, 24)
            and (spec["route_controls"], spec["main_controls"]) == (9360, 51840)
            and spec["costs"] == dict(starts=30, setup_projections=240, transactions=61200, native_steps=61200,
                                      validate_per_image=CHECKS, route_validate=768, main_validate=3072),
            "Changed ramp clock or budget")
    baseline = {k:v for k,v in old.items() if k not in ("source_pins","binding_digest")}
    baseline.update(spec)
    baseline.update(id="sdk2-wave-ramp-v3", route="sdk2-wave-ramp-route-v3", gates=[list(g) for g in GATES],
                    independent_reader=READER.relative_to(ROOT).as_posix())
    baseline["test_images"] = dict(old["test_images"], ramp=1, policy=spec["image_roles"])
    baseline["reader_schedule"] = dict(old["reader_schedule"], question=spec["question"])
    return baseline


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound continuation")
    refs = p["predecessors"]
    prev = load(checked(ROOT, refs["checkpoint"]))
    names = {r["path"] for r in prev["source_pins"] + list(refs.values())}
    names.update(t.relative_to(ROOT).as_posix() for t in D.glob("*.py"))
    names.add(DESIGN.relative_to(ROOT).as_posix())
    hashes = {item["path"]:item["sha256"] for item in p["source_pins"]}
    require(len(hashes) == len(p["source_pins"]) and names == hashes.keys(), "Incomplete wave files")
    changed = {v["path"] for v in prev["source_pins"] if hashes[v["path"]] != v["sha256"]}
    require(sorted(changed) == p["revised_sources"], "Unregistered wave change")
    source = load(checked(ROOT, refs["replication"]))
    roles = [source["route"], source["main"]]
    prior_binding = None
    for role in roles:
        path = ARCHIVE.resolve(strict=True)/role["archive_relative_path"]
        require(path.resolve(strict=True) == path and path.parent == ARCHIVE.resolve(), "Wrong signed owner")
        packet = load(checked(path, role["receipt"]))
        binding = packet["bindings"]
        require(packet["ok"] and packet["source_commit"] == source["source_commit"]
                and stock.sha_bindings(binding) == source["source_runtime_sha256"]
                and (prior_binding is None or binding == prior_binding), "Unverified previous image")
        prior_binding = binding
    for key in binding["source"]:
        binding["source"][key] = hashes[Path(key).as_posix()]
    for t in D.glob("*.py"):
        rel = t.relative_to(ROOT)
        binding["source"][str(rel)] = hashes[rel.as_posix()]
    require(stock.sha_bindings(binding) == p["binding_digest"], "Wave runtime changed")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for b in plan["experiment"]["binaries"]:
        tools[b["role"]] = checked(ARCHIVE, b)
    return head, tools, bindings


def fresh_packets(plan, rev, route, attempt):
    validate_plan(plan)
    core = bridge.LocomotionCore(controller_image(plan))
    live = packets(plan, rev, route, attempt, core)
    require([p["cell_id"] for p in live] == list(keys(route)), "Changed wave acquisition")
    return live


def matches_gate(record):
    roster = keys(record["route"])
    require(record["schema_version"] == ATTEMPT
            and record["runtime_probes"] == {"identity-godot_jolt":expected_id(False),
                                             "identity-godot_jolt_metered":expected_id(True)}
            and record["safety_controls"] == {k:n for k,_,n in GATES}
            and record["adapter_controls"] == roster and record["zero_world_gate_passed"] is True
            and set(record["packets"]) == set(roster) == set(record["dispositions"])
            and all(type(q) is str and len(q)==64 and set(q) <= set("0123456789abcdef")
                    for q in record["packets"].values())
            and not record["physical_started"] and not record["started_cells"] and not record["observations"],
            "Incomplete wave checks")


def confirm_pilot(result):
    roster = list(keys())
    require(len(roster) == 6 and result["route"] is True and result["all_delivered"] is True
            and result["observed_before_response"] is False and result["coverage"] is result["route_ready"] is True
            and result["all_switched"] is True and result["assessment"] is result["copies_agree"] is None
            and result["controls"] == 9360 and result["worlds"] == 6 and len(result["matched"]) == 2,
            "Incomplete wave pilot")
    for sign, pair in enumerate(result["matched"]):
        require(pair["cells"] == roster[sign::2] and pair["identified"] and pair["changed_slots"]
                and not pair["earlier_difference"] and pair["stride_delivered"]
                and pair["alerts"] == [None, pair["common"], pair["common"]] and 522 <= pair["common"] <= 1343,
                "Missing identified amplitude response")


def linked_route(plan, rev, review):
    proof = stock.linked_route(plan, rev, review, sys.modules[__name__])
    source = load(ARCHIVE / proof["source"] / "receipt.json")
    confirm_pilot(source["result"])
    return proof


def suite_library(name, module, active, plan):
    if (name, module) == REGISTRATION[:2]:
        require(sha(active) == IMAGE == plan["controller_sha256"], "Wrong wave controller")
        return active, IMAGE
    return previous.suite_library(name, module, active, plan)


def suite_images(folder, plan, tools):
    previous.suite_images(folder, plan, tools)
    name = REGISTRATION[0]
    launch = load(folder / (name + "-gate") / "leaf.json")
    images = [str(tools[k]) for k in ("baseline", "core", "feedback")]
    prior.check_suite_binding(plan, name, launch["command"], launch["env"], images, gates=GATES)
