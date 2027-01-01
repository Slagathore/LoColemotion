"""Fresh starts after the measured front hip opportunity in program 1131."""

import hashlib
import json
from pathlib import Path

import numpy as np

from creature_batch import require
from creature_catch_action import Batch, Cell, SEED
from creature_catch_roster import (anchor, assignments, checked, declared as declaration_for, POSES, ROLES,
                                    starting_state)
from creature_catch_score import assess, coverage_metrics
from creature_contact_reactions import POLICY
import creature_landing_repeat as previous
from creature_tuck_motion import admit as previous_owners, HERE, ROOT, same
from creature_tuck_outcomes import NAMES, RANGES


STUDY = "front_response_v4"
ROUTE = "creature_front_response_route_v4.json"
PLAN = HERE/"creature_front_response_design_v4.json"
PLAN_SHA = "d28f5ff0b6f1f3005d505f4af48ce0f1e60fce31d0ebdb43ac5d2b91199607e7"
REVIEW = "from check_creature_front_response import retained_review\nretained_review()"
REVIEW_GLOB = "sdk2-front-response-review-route-v4-verification-*"
GATES = previous.GATES + [
    ("response-stance","test_creature_catch_standing",11),
    ("response-delivery","test_creature_catch_action",14),
    ("response-clock","test_creature_catch_clock",4),
    ("response-stream","test_creature_catch_motion",3),
    ("response-score","test_creature_catch_score",14),
    ("front-response","test_creature_front_response",28),
]
PROGRAMS = ("creature_front_response", "check_creature_front_response", "check_creature_front_response_fixture",
            "creature_catch_roster",
            "check_creature_catch_roster", "creature_catch_action", "check_creature_catch_action",
            "creature_catch_standing", "check_creature_catch_standing", "creature_catch_outcomes",
            "check_creature_catch_motion", "creature_catch_clock", "check_creature_catch_clock",
            "creature_catch_score", "check_creature_catch_score", "creature_pair_capture", "creature_capture")


def predecessor(parent,result,ref):
    question = result["protocol"]
    d = result["decision"]
    require(parent["schema_version"]=="locolemotion_creature_comparison_component_v79"
            and set(parent["closed_comparisons"])=={"front_approach","transfer_warning"}
            and parent["closed_comparisons"]["front_approach"]==ref
            and parent["closed_comparisons"]["transfer_warning"]["path"]=="sdk/discovery/creature_transfer_warning_result_v3.json"
            and parent["closed_receipts"]==9
            and result["schema_version"]=="locolemotion_creature_front_approach_result_v1"
            and result["independent_agreement"] is True and result["solver_steps"]==result["world_build_count"]==0
            and same(d,parent["decision"]) and same(d,result["observations"]["reading"])
            and question["selection"]["selected"]=="landing_rear_side_7_244" and question["selection"]["slot"]==244
            and question["selection"]["order"]==[1131,1184,1021,1074] and result["controls"]==5447,
            "Missing independent response evidence")
    require(d["justifies_test"] is True and set(d["arms"])=={"forward","backward"}
            and type(d["simultaneous"]) is list and d["simultaneous"]
            and question["safety_controls"]==5447 and question["reader_self_checks"]==48
            and all(type(k) is int and 0<=k<240 for k in d["simultaneous"]),
            "Missing common front hip activity before touchdown")
    for item in d["arms"].values():
        require(all(type(item[k]) is list and len(item[k])==2 for k in ("first_word","first_effort"))
                and all(type(a) is type(b) is int and 1<=a<=b<=5*d["simultaneous"][0]+1
                        for a,b in zip(item["first_word"],item["first_effort"]))
                and type(item["active"]) is list and type(item["complete"]) is list
                and all(type(t) is int and 0<=t<264 for t in item["active"])
                and all(type(t) is int and 0<=t<240 and t in item["active"]for t in item["complete"])
                and item["complete"]==sorted(set(item["complete"])), "Unidentified front hip effort")
    common=set(d["arms"]["forward"]["complete"]) & set(d["arms"]["backward"]["complete"])
    require(d["simultaneous"]==sorted(common), "Missing common pre-touchdown command")


def unchanged_standing(turns):
    """Classify both original copies. No choice of the better copy or turn."""
    levels = []
    require(len(turns) == 20, "Missing paired standing trials")
    seen = set()
    for pose in POSES:
        records = [v for v in turns if v["pose"] == pose]
        require(sorted(v["turn"] for v in records) == list(range(4)), "Missing turn")
        hits = 0
        for v in records:
            names = v["unchanged"]
            require(len(names) <= 2 and len(set(names)) == len(names)
                    and not seen.intersection(names) and set(names) <= set(v["successful"]),
                    "Duplicate or ineligible unchanged stand")
            seen.update(names)
            hits += len(names)
        levels.append(dict(pose=pose, starts=8, stood=hits))
    n = sum(r["stood"] for r in levels if r["pose"] in (7,8))
    return dict(by_pose=levels, rear_starts=16, rear_stands=n, repeated=n==16)


def fixed_budget(value, original):
    # Wall time is an operational limit. Compare every other cost field,
    # including the 120 Hz control clock and the unchanged solver count.
    fields = dict(worker_s=10800, reader_s=10800, independent_s=14400)
    require(isinstance(value, dict) and isinstance(original, dict)
            and same({k:original[k] for k in fields}, dict(worker_s=3600, reader_s=3600, independent_s=7200))
            and same(value, dict(original, **fields)), "Changed recording or timing budget")


def require_interruption(d, history):
    # The previous comparison was censored. Its partial records cannot
    # supply a pilot or contribute to the fresh panel.
    pins = d["restart"]["pins"]
    former = history["expired_design"]
    reg = history["expired_plan"]
    stop = history["expired_close"]
    record = history["expired_failure"]
    counts = record["decision"]
    require(record["component"] == stop["previous_component"] == pins["expired_plan"]
            and record["design"] == reg["design"] == pins["expired_design"]
            and stop["closed_comparisons"] == {"front_response_failure":pins["expired_failure"]}
            and record["receipt_digests"] == stop["receipt_digests"] and len(record["receipt_digests"]) == 9
            and record["source_commit"] == stop["source_parent_commit"] != d["source_parent_commit"]
            and record["independent_agreement"] is True and counts == stop["decision"]
            and counts["timeout"] and counts["invalid"] and counts["graded"] == 0
            and counts["opened"] == 172 and counts["complete_captures"] == 168
            and counts["partial_captures"] == 4 and counts["withheld"] == 28
            and counts["comparison_excluded"] == 160 and not counts["scientific_miss"]
            and record["confirmed_gain"] is record["count_as_scientific_miss"] is False,
            "Missing ungraded interruption")
    mutable = {"schema_version", "source_parent_commit", "date", "revised_sources", "restart", "budget"}
    require(former["schema_version"] == "locolemotion_creature_front_response_design_v3"
            and set(former) == set(d)
            and all(same(former[k], d[k]) for k in set(d)-mutable)
            and d["restart"]["controls_per_role"] == 991 and d["restart"]["focused_checks"] == 74,
            "Changed confirmation after timeout")
    fixed_budget(d["budget"], former["budget"])
    for role in ROLES:
        key = "expired_" + role
        earlier = history[key]
        require(reg["contracts"][role] == pins[key] == record["declarations"][role]
                and earlier["campaign_id"] == f"creature_front_response_{role}_v3"
                and earlier["decision"] == former and earlier["study"] == "front_response_v3"
                and earlier["campaign_id"] + ".json" != file(role),
                "Reused interrupted owner")


def keep_standing_question(d, history):
    prior = history["lead_design"]
    old = history["lead_release"]
    refs = d["restart"]["pins"]
    fixed_budget(d["budget"], prior["budget"])
    exemptions = {"budget", "schema_version", "source_parent_commit", "date", "revised_sources",
                  "step", "question", "why", "restart"}
    require(set(d) == set(prior) | {"confirmation"}
            and all(same(d[k], prior[k]) for k in set(prior)-exemptions)
            and d["step"] == "refine" and d["confirmation"]["program"] == 1131
            and d["confirmation"]["poses"] == [7,8] and d["confirmation"]["required"] == 16
            and d["source_parent_commit"] != prior["source_parent_commit"]
            and history["lead_plan"]["design"] == refs["lead_design"]
            and old["previous_component"] == refs["lead_plan"]
            and old["closed_comparisons"] == {"front_response": refs["lead_result"]}
            and old["previous_graded"] == 160 and len(old["receipt_digests"]) == 5
            and unchanged_standing(old["decision"]["turns"])["repeated"]
            and len(old["decision"]["signs"]) == 2
            and not any(v["isolated_gain"] for v in old["decision"]["signs"]),
            "Missing or changed standing lead")
    prior_result = history["lead_result"]
    require(prior_result["component"] == refs["lead_plan"] and prior_result["design"] == refs["lead_design"]
            and prior_result["receipt_digests"] == old["receipt_digests"]
            and prior_result["independent_agreement"] and same(prior_result["decision"], old["decision"]),
            "Unverified standing comparison")
    for role in ROLES:
        label = "lead_" + role
        require(history[label]["campaign_id"] == f"creature_front_response_{role}_v2"
                and history[label]["decision"] == prior
                and history["lead_plan"]["contracts"][role] == prior_result["declarations"][role] == refs[label]
                and history[label]["campaign_id"] + ".json" != file(role), "Reused standing study")


def restart_identity(d, original, failure, repair):
    fixed_budget(d["budget"], original["budget"])
    exceptions = {"budget", "schema_version", "source_parent_commit", "date", "revised_sources", "step", "question", "why"}
    require(set(d)==set(original)|{"restart","confirmation"}
            and all(same(d[k],original[k]) for k in set(original)-exceptions)
            and original["schema_version"]=="locolemotion_creature_front_response_design_v1"
            and d["schema_version"]=="locolemotion_creature_front_response_design_v4"
            and d["source_parent_commit"]!=original["source_parent_commit"],
            "Changed front hip comparison")
    require(failure["status"]=="invalid_pilot_comparison_withheld" and failure["decision"] is None
            and failure["dispositions"]==dict(completed=40,ungraded=40,graded=0,invalid_for_comparison=40,
                withheld=160,scored_runs=0,commands=57600,solves=288000,all_retained=True,
                pilot_verified=False,delivery_admission=False)
            and not failure["independent_agreement"]
            and repair["failure"]==d["restart"]["pins"]["refusal"]
            and repair["record_hashes"]["diagnostic"]==repair["record_hashes"]["original"]
            and repair["verification"]["independent_reconstruction_matches"]
            and repair["verification"]["negative_control_rejected"]
            and repair["verification"]["retained_histories"]==40 and repair["verification"]["observations_checked"]==288000,
            "Missing historical refusal or repaired clock")


def checked_restart(d):
    def checked_document(pin):
        path = (ROOT / pin["path"]).resolve(strict=True)
        raw = path.read_bytes()
        require(path.is_relative_to(ROOT) and hashlib.sha256(raw).hexdigest()==pin["sha256"]
                and len(raw)==pin["byte_length"], "Changed response history")
        return json.loads(raw)

    refs = d["restart"]["pins"]
    history = {key:checked_document(pin) for key,pin in refs.items()}
    require(history["checkpoint"]["world_build_count"]==history["checkpoint"]["solver_steps"]==0
            and history["repair"]["component"]==history["refusal"]["component"]
            and history["refusal"]["design"]==refs["design"]
            and history["closure"]["receipt_digests"]==history["repair"]["receipt_digests"]
            and history["closure"]["previous_main_withheld"]==160,
            "Changed earlier closure")
    restart_identity(d, history["design"], history["refusal"], history["repair"])
    keep_standing_question(d, history)
    require_interruption(d, history)
    for role in ROLES:
        old = history[role]
        require(old["study"]=="front_response_v1" and old["tuck_role"]==role
                and old["campaign_id"]==f"creature_front_response_{role}_v1"
                and old["decision"]==history["design"] and file(role)!=old["campaign_id"]+".json",
                "Reused response identity")
    for pin in history["repair"]["successor"].values():
        path = ROOT / pin["path"]
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==pin["sha256"],
                "Repaired clock fixture changed")


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PLAN_SHA, "Unbound response design")
    d = json.loads(raw)
    files = d["antecedents"]
    prior = []
    for pin in files:
        blob = (ROOT/pin["path"]).read_bytes()
        require(hashlib.sha256(blob).hexdigest()==pin["sha256"] and len(blob)==pin["byte_length"],
                "Changed front response source")
        prior.append(json.loads(blob))
    require(d["schema_version"]=="locolemotion_creature_front_response_design_v4"
            and d["poses"]==list(POSES) and d["seed"]==SEED and d["sequence"]==list(ROLES)
            and d["slots"]=={k:[list(v)for v in assignments(k)]for k in ROLES}
            and d["controls"]==[None,141,135,222] and d["test_batch"]==[1131,3001,1131,3002]
            and d["budget"]["worlds"]==[40,80,80] and d["budget"]["commands_per_world"]==1440,
            "Changed response design")
    predecessor(*prior,files[1])
    checked_restart(d)
    return d


def file(role):
    require(role in ROLES,"Unknown front response role")
    return f"creature_front_response_{role}_v4.json"


def dependencies():
    source = [PLAN,*(HERE/file(k)for k in ROLES),*(ROOT/p["path"] for p in design()["antecedents"])]
    source += [ROOT/p["path"] for p in design()["restart"]["pins"].values()]
    source += [HERE/(name+".py") for name in (*PROGRAMS,*(g[1] for g in GATES[-6:]))]
    return list(dict.fromkeys([*previous.dependencies(),*source]))


def declaration(role):
    pilot = role=="route"
    spec = design()
    base = previous.declaration("route" if pilot else "main")
    base["safety_controls"].extend(dict(name=a,module=b,count=n) for a,b,n in GATES[-6:])
    base["production_entrypoints"].extend("sdk/discovery/"+n+".py" for n in PROGRAMS)
    if not pilot:
        base["ledger_scope"]["question_class"]="finite decision"
    base.update(study=STUDY,seed=SEED,campaign_id=Path(file(role)).stem,purpose=spec["question"]+" Group "+role,
                decision=spec,predecessor=spec["antecedents"][0],tuck_role=role,outer_steps=1440,
                minimum_free_storage_bytes=64*2**30,
                maximum_worker_wall_seconds=spec["budget"]["worker_s"],
                maximum_reader_wall_seconds=spec["budget"]["reader_s"],
                coverage=["two original bodies across five placements", "one reflected exact side",
                          "two copies of 1131 alongside both directions", "one brake and three original controls",
                          "ten four-slot pilot groups" if pilot else "twenty four-slot scored groups"],
                covered_code_path_risks=["uninterrupted reset and solve clocks", "observed pitch before movement",
                    "measured request and applied hip changes after slew", "unbroken full controller pairs",
                    "earlier joint violations and all six final standing conditions", "per-solve reactions and comparison"],
                not_covered=["fresh disturbances","later walking","new families","transfer","learning","release"]
                              +(["scored gain","four rotated repeats"]if pilot else []))
    return base


def validates_capture(c):
    role = c["tuck_role"]
    pilot = role=="route"
    require(c["study"]==STUDY and c["seed"]==SEED and c["campaign_id"]+".json"==file(role)
            and c["mode"]==("route_ghost" if pilot else "development_discovery")
            and c["capture_mode"]=="full" and c["maximum_worlds_per_batch"]==4 and c["outer_steps"]==1440
            and all(type(c.get(key)) is int and c[key]==10800
                    for key in ("maximum_worker_wall_seconds","maximum_reader_wall_seconds"))
            and c["internal_steps_per_outer"]==5 and c["timestep_s"]==1/600
            and c["batch_partition"]in ("single","body_shape") and same(c["tuck_reactions"],POLICY)
            and c["readback"]==dict(mode="shared_snapshot",reference_check=pilot)
            and c["maximum_trace_bytes_per_stream"]==268435456 and c["minimum_free_storage_bytes"]>=64*2**30
            and not any(k in c for k in ("compact_capture","post_worker","righting_spec","loaded_role",
                                         "loaded_reactions","admission","capture_reference")),
            "Unbound response capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c,declaration(c["tuck_role"])), "Front response inputs differ")


def expand(c):
    require(c["study"]==STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate response assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role,*item)for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.]*len(c["cells"])


def initial_arrays(creatures,c):
    positions = [starting_state(b,checked(k))for b,k in zip(creatures,c["cells"],strict=True)]
    return tuple(np.asarray(z,np.float32) for z in zip(*positions,strict=True))


def partitions(c,bindings):
    # Each block is shape-homogeneous already. Regrouping by global shape
    # would erase the reversed body order on turns one and three.
    from check_creature_catch_roster import crosscheck
    crosscheck(c,bindings)
    require(c["batch_partition"]=="body_shape" and c["maximum_worlds_per_batch"]==4, "Wrong response width")
    batches = []
    for i in range(0,len(bindings),4):
        require(len({b["body_shape_sha256"]for b in bindings[i:i+4]})==1, "Mixed response body shapes")
        batches.append(list(range(i,i+4)))
    return batches


def rehearsal(c,creatures,bindings):
    from check_creature_catch_roster import reset_evidence
    seen = set()
    batches = partitions(c,bindings)
    require(len(batches)==(10 if c["tuck_role"]=="route" else 20), "Wrong rehearsal denominator")
    for model,row in zip(creatures,c["cells"],strict=True):
        case = checked(row)
        spec = model["compiled"]["morphology"]["morphology_spec"]
        joint = spec["joints"][2*case["limb"]]["anchor_parent_m"]
        require(model["binding"]==case["binding"] and tuple(model["spec"]["geom_names"])==NAMES
                and (joint["x"],-joint["z"],joint["y"])==anchor(case)
                and tuple((a["lower_limit_rad"],a["upper_limit_rad"]) for a in spec["joints"])==RANGES
                and [a["maximum_target_speed_rad_s"] for a in spec["actuators"]]==[3.5]*8,
                "Different response model")
        p = row["pose"]
        if p not in seen:
            reset_evidence(model,case,*starting_state(model,case))
            seen.add(p)
    require(seen==set(POSES), "Missing response placement")


def coverage(folder,c,audit):
    from creature_catch_outcomes import inspect_role
    require(c["mode"]=="route_ghost" and c["tuck_role"]=="route", "Pilot coverage only")
    return inspect_role(Path(folder),c,audit)["coverage"]


def ready(proof):
    require(proof["complete"] is proof["route"] is proof["ready"] is True and proof["role"]=="route"
            and proof["worlds"]==40 and proof["commands"]==57600 and proof["steps"]==288000
            and proof["brakes"]==proof["brakes_on_target"]==5 and proof["active"]==proof["changed_active"]==35
            and proof["variants"]==proof["delivered"]==20 and proof["exact_side_exercised"]==[3001,3002],
            "Pilot did not exercise the front response")


def admit(evidence,folder,c,receipt):
    past = previous_owners(evidence,folder,c,receipt)
    if c["tuck_role"]!="route":
        route = evidence/past["route"]["owner"]/"receipt.json"
        content = route.read_bytes()
        require(hashlib.sha256(content).hexdigest()==past["route"]["sha256"], "Response pilot changed")
        ready(json.loads(content)["comparison_route_coverage"])
    return past
