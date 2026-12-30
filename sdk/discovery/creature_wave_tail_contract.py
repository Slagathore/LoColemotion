"""Authorize only the four signed pairs and the two-cycle test of the measured return."""

import sys
from pathlib import Path

from creature_batch import bridge, require
from creature_command_packet import encode
from creature_command_sources import checked
import creature_feedback_contract as stock
import creature_neutral_return_contract as previous
import creature_stride_transfer_contract as prior
from creature_signed_contract import host, runtime, rapier_image, identify, expected_id
from creature_wave_tail import IMAGE, HOST, PROGRAMS, PILOT, END, EXTRA, label, packets, schedule
from creature_wave_tail_score import decision
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


PLAN = D / "creature_wave_tail_v1.json"
DESIGN = D / "creature_wave_tail_design_v1.json"
COMPONENT = D / "creature_comparison_component_v62.json"
FIELD = "wave_tail"
READER = D / "check_creature_wave_tail.py"
ATTEMPT = "locolemotion_wave_tail_attempt_v1"
DESIGN_SHA = "2381dec5be3cbb955ba7095dde055f9ad34c7fb013829460ebc71ec40c8842e8"
REGISTRATION = ("stride-wave-tail", "test_creature_wave_tail", 88)
GATES = previous.GATES + [REGISTRATION]
CHECKS = {HOST: 116}
controller_image = previous.controller_image


def keys(route=True):
    require(type(route) is bool, "Unknown wave role")
    return {label(*v): CHECKS[HOST] for v in schedule(route)}


def repeated(pre, refs, spec):
    prior_run, fresh = pre["lead"], pre["replication"]
    pair, old = pre["checkpoint"], pre["base"]
    comparison = pre["histories"]
    require(pair["finite_replication"] is True and pair["previous_component"] == refs["comparison"]
            and pair["closed_comparisons"] == dict(neutral_return=refs["replication"],
                                                     response_repetition=refs["histories"])
            and pair["source_parent_commit"] == fresh["source_commit"] == comparison["source_commit"]
            and fresh["component"] == comparison["component"] == refs["comparison"]
            and pre["comparison"]["neutral_return"] == fresh["declaration"] == refs["base"]
            and fresh["earlier_result"] == refs["lead"] and comparison["source_result"] == refs["replication"]
            and comparison["independent_agreement"] is True and prior_run["source_commit"] != fresh["source_commit"]
            and fresh["declaration"] != prior_run["declaration"]
            and old["predecessors"]["lead"] == refs["lead"] and old["id"] == "sdk2-neutral-return-v4",
            "Missing independent replication")
    for record in (prior_run, fresh):
        score = record["main"]["decision"]
        previous.confirm_pilot(record["route"]["decision"])
        require(record["neutral_lead"] is record["main"]["success"] is score["neutral_lead"] is True
                and record["controller_sha256"] == old["controller_sha256"] == IMAGE
                and score["copies_agree"] and score["all_delivered"] and score["coverage"]
                and score["assessment"]["counts"] == {"gain": 4} and score["controls"] == 34560
                and score["worlds"] == 24 and len(score["resumption"]) == 8
                and all(t["positive_tail"] for t in score["resumption"]), "Unconfirmed return")
    require(spec["trigger"] == old["trigger"]
            and spec["response"] == dict(old["response"], full_steps=END, old_steps=1440, additional_steps=720,
                                         period=360, pilot_steps=PILOT, extra_probes=list(EXTRA),
                                         direct="immediate_wave", missing="fallback_at_1440"),
            "Changed buffer or speed clock")


def template():
    require(sha(DESIGN) == DESIGN_SHA, "Wrong wave tail design")
    spec = load(DESIGN)
    refs = spec["predecessors"]
    pre = {k: load(checked(ROOT, v)) for k,v in refs.items()}
    old = pre["base"]
    previous.validate_plan(old)
    repeated(pre, refs, spec)
    require(spec["step"] == "refine" and spec["ledger_scope"] == old["ledger_scope"]
            and spec["arms"] == list(PROGRAMS) and spec["gate_only_controls"] == CHECKS
            and spec["route_steps"] == PILOT and spec["steps"] == END
            and (spec["route_worlds"], spec["main_worlds"]) == (6, 24)
            and (spec["route_controls"], spec["main_controls"]) == (9360, 51840)
            and spec["costs"] == dict(starts=30, setup_projections=240, transactions=61200, native_steps=61200,
                                      validate_per_image=CHECKS, route_validate=696, main_validate=2784),
            "Changed tail budget")
    common = set(previous.INHERIT)-{"route_steps", "steps", "gate_only_controls"}
    require(all(encode(spec[k]) == encode(old[k]) for k in common & set(spec)), "Changed exposure")
    new = {k: old[k] for k in common}
    new.update(spec)
    new.update(id="sdk2-wave-tail-v1", route="sdk2-wave-tail-route-v1", gates=[list(g) for g in GATES],
               independent_reader=READER.relative_to(ROOT).as_posix())
    new["test_images"] = dict(old["test_images"], tail=1, policy=spec["image_roles"])
    new["reader_schedule"] = dict(old["reader_schedule"], question=spec["question"])
    return new


def validate_plan(p):
    derived = {"source_pins", "binding_digest"}
    require(derived <= p.keys() and encode({k:v for k,v in p.items() if k not in derived}) == encode(template()),
            "Unbound continuation")
    refs = p["predecessors"]
    prev = load(checked(ROOT, refs["checkpoint"]))
    names = {r["path"] for r in prev["source_pins"] + list(refs.values())}
    # Component 62 records the exact Python set on that publication.
    require(sha(COMPONENT) == "4ebb802af7e14994e3736cd5231efe5dd7c7fcdba133d5d232cdd5d0217d2242",
            "Changed historical wave inventory")
    names.update(t["path"] for t in load(COMPONENT)["source_pins"]
                 if t["path"].startswith("sdk/discovery/") and t["path"].endswith(".py"))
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
    for name, value in hashes.items():
        if name.startswith("sdk/discovery/") and name.endswith(".py"):
            binding["source"][str(Path(name))] = value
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
