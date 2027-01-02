"""Reopen the full scored roles together after the independent route read."""

import hashlib
import json
import os
from pathlib import Path

from creature_archive_location import archive_location
from creature_batch import bridge, require
from check_creature_catch_motion import confirm_rows
from check_creature_catch_score import independent_assessment, independently_count
from check_creature_tuck_motion import digest, reopen, strict
from creature_catch_outcomes import inspect_role
import creature_front_response as trial
from run_contact_sequence_native_v2 import validate_cleanup


def pilot_review(evidence, identity, source, owner, observed, coverage, trial=trial):
    path = evidence/identity["archive_relative_path"]
    require(path.resolve(strict=True)==path and path.parent==evidence and path.match(trial.REVIEW_GLOB)
            and digest(path/"receipt.json")==identity["sha256"], "Wrong independent response pilot")
    receipt = json.loads((path/"receipt.json").read_bytes())
    require(receipt["ok"] is True and receipt["exit_code"]==0 and receipt["source_commit"]==source
            and receipt["world_build_count"]==receipt["solver_steps"]==0
            and receipt["input_receipts"]=={owner[0]:owner[1]} and receipt["source_and_input_receipts_unchanged"],
            "Response pilot review failed")
    raw = {}
    for part in ("invocation","stdout","stderr","leaf","cleanup"):
        pin = receipt[part]
        item = path/pin["path"]
        require(item.resolve(strict=True)==item and item.is_relative_to(path), "Pilot review artifact alias")
        packet = item.read_bytes()
        require(hashlib.sha256(packet).hexdigest()==pin["sha256"] and len(packet)==pin["byte_length"],
                "Changed pilot review artifact")
        raw[part] = packet
    validate_cleanup(json.loads(raw["cleanup"]))
    inv = json.loads(raw["invocation"])
    v = json.loads(raw["stdout"])
    require(inv["limit_seconds"]==trial.design()["budget"]["independent_s"]==14400
            and inv["input_receipts"]==receipt["input_receipts"] and inv["program"]==trial.REVIEW
            and inv["source_commit"]==v["source_commit"]==source and v["ok"] is v["independent_agreement"] is True
            and v["decision"] is None and strict(v["observations"],dict(route=observed))
            and strict(v["owners"]["route"]["coverage"],coverage) and v["owners"]["route"]["receipt_sha256"]==owner[1],
            "Mixed pilot or different observations")
    trial.ready(coverage)


def count_unchanged(panels):
    """Count the independently reconstructed terminal histories at each placement."""
    require(list(panels)==["first","second"], "Missing scored role")
    scores = []
    for pose in range(4,9):
        controls = [x for cells in panels.values() for x in cells if x["pose"]==pose and x["code"]==1131]
        require(len(controls)==8 and len({x["slot"] for x in controls})==8
                and sorted(x["slot"]//8 for x in controls)==[0,0,1,1,2,2,3,3], "Missing original copy")
        total = 0
        for row in controls:
            end = row["standing"]["windows"]["7200"]
            total += int(not row["vetoes"] and end["joint_first"] is None and end["supported"]["terminal"]>=300)
        scores.append(dict(pose=pose,starts=len(controls),stood=total))
    n = scores[3]["stood"] + scores[4]["stood"]
    return dict(by_pose=scores, rear_starts=16, rear_stands=n, repeated=all(q["stood"]==8 for q in scores[3:]))


def review(evidence,owners,source,core_path,synthetic=False,status=None):
    roles = tuple(owners)
    require(roles==trial.ROLES or (roles==("route",) and not synthetic), "Incomplete response owner sequence")
    plans, notes, regraded = {},{},{}
    prior = {}
    bindings = pilot = None
    core = bridge.LocomotionCore(core_path)
    for role,(folder,sha) in owners.items():
        record,receipt,archive = reopen(evidence,folder,sha,source,role,synthetic,core_path,status or [],
                                       None if role=="route" else tuple(owners["route"]),catch=True)
        if bindings is None:
            bindings = receipt["bindings"]
        require(strict(bindings,receipt["bindings"]), "Changed source or runtime across response roles")
        plans[role] = record
        if synthetic:
            continue
        predecessor = receipt["tuck_predecessors"]
        if role!="route":
            ref = predecessor["independent_pilot"]
            if pilot is None:
                pilot_review(evidence,ref,source,owners["route"],notes["route"],plans["route"]["coverage"])
                pilot = ref
            require(strict(pilot,ref),"Different pilot reviews")
            prior["independent_pilot"]=ref
        require(strict(predecessor,prior), "Changed order of exposed response starts")
        prior[role]=dict(owner=folder,sha256=sha)
        c = receipt["contract"]
        result = inspect_role(evidence/folder,c,receipt["audit"])
        notes[role] = result["observations"]
        rows = confirm_rows(archive,c,receipt["preflight"]["bindings"],core,notes[role])
        check = independently_count(rows,role)
        require(strict(result["coverage"],check),"Inconsistent response coverage")
        record["coverage"] = check
        if role=="route":
            require(strict(receipt["comparison_route_coverage"],check), "Changed pilot delivery")
        else:
            regraded[role] = rows
    decision = None
    if regraded:
        decision = trial.assess({k:notes[k] for k in trial.ROLES[1:]})
        require(strict(decision,independent_assessment(regraded)), "Independent response comparison differs")
        original = trial.unchanged_standing(decision["turns"])
        require(strict(original, count_unchanged(regraded)), "Original standings disagree")
        decision["original_standing"] = original
    return dict(ok=True,source_commit=source,ledger_scope=trial.design()["ledger_scope"],
                synthetic=synthetic,owners=plans,observations=notes,decision=decision,
                independent_agreement=True,world_build_count=0,solver_steps=0,
                physical_acceptance_authority=False,release_authority=False,training_data_authority=False,
                automatic_adoption=False,challenge_execution_authority=False,qualification_authority=False,
                model_trained=False,equivalence_authority=False)


def programs():
    units = set(trial.PROGRAMS)|{"creature_tuck_motion","creature_tuck_outcomes","check_creature_tuck_motion",
        "creature_end_pitch","check_creature_end_pitch","creature_cpu_impact","creature_cpu_impact_readback",
        "creature_pitch_duration","check_creature_pitch_duration","creature_pitch_landing","check_creature_pitch_landing",
        "creature_native","creature_contact_reactions","creature_comparison","run_creature_native",
        "creature_landing_repeat","check_creature_landing_repeat"}
    return {name+".py":digest(trial.HERE/(name+".py")) for name in sorted(units)}


def retained_review():
    evidence = archive_location(trial.ROOT.parent/"SporeSpore_Evidence")
    folder = evidence/os.environ["LOCO_OFFLINE_ID"]
    require(folder.parent==evidence and folder.resolve(strict=True)==folder,"Response review storage")
    invocation = json.loads((folder/"invocation.json").read_bytes())
    args = invocation["additional_bindings"]
    owners = args["owners"]
    require(invocation["limit_seconds"]==trial.design()["budget"]["independent_s"]==14400
            and digest(trial.PLAN)==args["plan"]==trial.PLAN_SHA and invocation["program"]==trial.REVIEW
            and invocation["ledger_scope"]["authority_mode"]=="archive_only"
            and args["programs"]==programs() and invocation["input_receipts"]==dict(owners.values())
            and len(invocation["input_receipts"])==len(owners), "Unbound response replay")
    result = review(evidence,owners,invocation["source_commit"],Path(args["core"]),args["synthetic"],args["status"])
    result["decision_scope"] = result["ledger_scope"]
    result["ledger_scope"] = invocation["ledger_scope"]
    print(json.dumps(result,allow_nan=False,separators=(",",":")))
