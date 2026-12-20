"""Development test of three versus six intervals between scheduled decisions.

Both arms keep per-interval feasibility and withdrawal checks. A verified
route or rotation lead alone never establishes recovery.
"""
import copy
import hashlib
import json
import math
from pathlib import Path

from creature_batch import require
import creature_contact_reactions as reactions
import creature_restoring_selector as selector
import creature_post_worker as replay

HERE = Path(__file__).resolve().parent
ROUTE = "creature_selector_schedule_route_v1.json"
MAIN = "creature_selector_schedule_main_v1.json"
SOURCE = "creature_stand_reach_result_v1.json"
GATES = [("selector-schedule","test_creature_selector_schedule",20),
         ("paired-replay","test_creature_post_worker",18)]
RULE = json.loads(r'''{
  "schema_version": "locolemotion_held_pattern_trial_v1",
  "question": "Does replanning an inward selector every three intervals rather than six improve measured rotation on both starts without inducing crossings or losing the original progress signal?",
  "recipe": "All 9 candidates, model solver, scoring direction and magnitude, action bounds, forced replans, inward withdrawal and zero fallback unchanged. Only the maximum time before the next scheduled replan changes. Every interval rechecks the guarded action independently of the hold.",
  "unit": "Two exposed selector-development bodies in prior order, indices 0 and 1. One previous inward miss and one previous paired lead. Two signed starts 0.05 rad off inversion. Three live references and both active selectors on each. Keep the 0.035 rad confirmation separate. Fresh native states for all five arms. No training or challenge bodies.",
  "controls": "A separate 10-world four-interval route. Positive near-limit start checks nonzero inward withdrawal. Negative ordinary start checks both selectors replan first at zero, then the three-interval selector replans at interval three and the six-interval selector holds. Require all contact reactions, complete scalar replay, zero crossings and zero model failures on the route.",
  "budget": "20 study worlds by 1440 control intervals by five 1/600 s steps, 240 aggregate simulated seconds plus 1/3 second route. 48 seconds per arm. Width two for paired selectors, with swapped slots by body and sign. New starts and all comparators. Full capture, no reuse.",
  "criterion": "Require zero joint-bound crossings and zero model withdrawals in each lead. Retain the original five-degree peak rotation gain against both timed and unchanged references on both starts, using the same arm. To justify testing the shorter hold on new starts require at least one such paired lead also beating the six-interval inward arm by five degrees on both signs, no paired progress loss, no new model failure or crossing anywhere in the shorter arm, and no lost upright eligibility. Report the original terminal and joint grades separately. A valid failure is retained. No superiority or causal inference.",
  "diagnostics": "Compare prepared states before the first target difference. On each full clean prefix retain positive and negative signed actuator work, peak tilt from inversion, joint events, energy at twelve projected degrees if reached and change thereafter, first contact differences and signed impulses about the center by geometry including the torso. Include later crossings and every failed start. Apply actual solver-stage reactions only. A predicted score cannot rescue a measured miss.",
  "stop": "Refuse failed controls, source drift, different routes for comparison and response, missing arms, broken joins, malformed or incomplete telemetry or disagreement on replay. Stop the lane on an invalid run. A useful lead requires a separate fresh twelve-second perturbed confirmation. If no lead, use first divergence and retention to choose an event-triggered or staged teacher comparison at equal cost.",
  "maximum_steps": 1440,
  "zero_violation_steps": true,
  "automatic_adoption": false,
  "release_authority": false
}''')
RECIPE = dict(selector.RECIPE,schema_version=selector.SCHEDULE_STUDY,
              seed=1061231,route_outer_steps=4,source_body_indices=[0,1],
              original="rollneg_fixed_stopping_restore",shorter="rollneg_three_interval_inward")
for key in ("prior_strata","zero","restore"):
    del RECIPE[key]


def dependencies():
    return [HERE/f for f in (ROUTE,MAIN,SOURCE,"creature_selector_schedule.py","test_creature_selector_schedule.py",
            "test_creature_post_worker.py","creature_post_worker.py","creature_post_worker_v1.json",
            "creature_archived_replay_cost_v1.json")]


def population(route):
    # First two development bodies in source order. Never use confirmation starts.
    spec=selector.spec(route)
    n=1 if route else 2
    for key in ("descriptors","profiles_by_body"):
        spec[key]=spec[key][:n]
    original=spec["profiles"][4]
    require(original["response_search"]==selector.TREATMENT and original["id"]==RECIPE["original"],
            "Changed inward control")
    spec["profiles"][3]=copy.deepcopy(original)
    spec["profiles"][4]=dict(original,id=RECIPE["shorter"],response_search=copy.deepcopy(selector.SHORT))
    return spec


def validates_capture(c):
    role=c["schedule_role"];route=role=="route"
    require(role in ("route","main") and c["study"]=="selector_schedule_v1"
            and c["campaign_id"]+".json"==(ROUTE if route else MAIN)
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["schedule_reactions"]==reactions.POLICY and c["capture_mode"]=="full"
            and c["response_search"]==RECIPE and c["seed"]==RECIPE["seed"]
            and c["outer_steps"]==(4 if route else 1440) and c["schedule_rule"]==RULE
            and c["maximum_worlds_per_batch"]==2 and c["maximum_trace_bytes_per_stream"]==268435456
            and c["readback"]==dict(mode="shared_snapshot",reference_check=False)
            and c["retain_planning_state"] is True
            and not any(key in c for key in ("contact_reactions","spread_reactions","compact_capture",
                "response_confirmation","response_probe","post_native_path_screen","timing_trial","capture_reference")),
            "Selector schedule capture or identity")
    return True


def validate(c):
    require(replay.check_contract(c),"Missing replay schedule")
    validates_capture(c)
    path=HERE/SOURCE
    prior=json.loads(path.read_bytes())
    import creature_righting as righting
    route=c["schedule_role"]=="route"
    require(c["righting_spec"]==population(route) and c["righting_selection"]==righting.SELECTION
            and c["trajectory_reference_by_body"]==[2]*(1 if route else 2)
            and c["minimum_free_storage_bytes"]>=128*2**30
            and c["predecessor"]==dict(path="sdk/discovery/"+SOURCE,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            and prior["hold_timing"]["pairs"]==["early"]*8
            and prior["hold_timing"]["choice"]==prior["hold_timing"]["reconstruction"]["choice"]==3
            and prior["motor_balance"]["summary"][RECIPE["original"]]["counts"]=={"retention":8},
            "Selector schedule population or predecessor")


def expanded(c):
    import creature_response_search as search
    import creature_trajectory_search as trajectory
    validate(c)
    require(c["predictor_component"]==search.probe.ACTUATOR_COMPONENT and c["trajectory_screen"]==trajectory.POLICY
            and len(c["cells"])==(10 if c["schedule_role"]=="route" else 20),"Selector schedule expansion")
    search.source_document(selector.SOURCE)
    for pin in search.source_document(search.probe.ACTUATOR_COMPONENT)["source_pins"]:
        search.source_document_bytes(pin)


def batches(groups,metadata):
    result=[]
    require(len(groups) in (1,2) and len(metadata)==10*len(groups),"Selector schedule body count")
    for b,items in enumerate(groups.values()):
        require(items==list(range(10*b,10*b+10)),"Selector schedule body grouping")
        for s in range(2):
            idx=items[s*5:s*5+5]
            for p,i in enumerate(idx):
                m=metadata[i]
                require((m["body_index"],m["condition_index"],m["start_index"],m["candidate_index"])==(b,0,s,p),
                        "Selector schedule order")
            pair=idx[3:]
            if (s+b)%2:
                pair=pair[::-1]
            result.extend((idx[:2],idx[2:3],pair))
    return result


def status(row):
    a,b=row["peak_gain_against_timed_degrees"],row["peak_gain_against_reference_degrees"]
    require(all(type(v) in (float,int) and math.isfinite(v) for v in (a,b,row["peak_rotation_degrees"]))
            and all(type(row[k]) is int and row[k]>=0 for k in ("joint_limit_violation_steps","response_model_withdrawals")),
            "Selector schedule grade fields")
    reasons=[]
    if a<5:reasons.append("insufficient_gain_against_timed")
    if b<5:reasons.append("insufficient_gain_against_unchanged")
    if row["joint_limit_violation_steps"]:reasons.append("joint_limit_violation")
    if row["response_model_withdrawals"]:reasons.append("model_failure")
    return reasons


def assess(c,screen,original):
    route=c["schedule_role"]=="route"
    n=1 if route else 2
    meta={v["cell_id"]:v for v in c["righting_metadata"]}
    native={v["cell_id"]:v for v in original["episodes"]}
    require(len(meta)==len(native)==len(original["episodes"])==10*n==len(c["righting_metadata"])
            and set(meta)==set(native),"Selector schedule episode denominator")
    found={}
    for group in screen["groups"]:
        b,s=group["body_index"],group["start_index"]
        require(group["condition_index"]==0 and group["reference_candidate_index"]==2
                and (b,s) not in found and group["reference_candidate_id"]==RECIPE["references"][2],
                "Selector schedule group identity")
        entries={x["candidate_index"]:x for x in group["observations"]}
        require(len(group["observations"])==5 and set(entries)==set(range(5)),"Selector schedule complete arms")
        for pi,z in entries.items():
            ident=z["cell_id"]
            require(ident in meta and all(z[k]==v for k,v in meta[ident].items())
                    and all(native[ident][k]==v for k,v in meta[ident].items())
                    and (z["body_index"],z["condition_index"],z["start_index"])==(b,0,s)
                    and z["candidate_id"]==(*RECIPE["references"],RECIPE["original"],RECIPE["shorter"])[pi]
                    and z["peak_rotation_degrees"]-entries[1]["peak_rotation_degrees"]==z["peak_gain_against_timed_degrees"]
                    and z["peak_rotation_degrees"]-entries[2]["peak_rotation_degrees"]==z["peak_gain_against_reference_degrees"],
                    "Selector schedule reference or cell")
        six,three=entries[3],entries[4]
        found[b,s]=dict(six=status(six),three=status(three),
            gain_degrees=three["peak_rotation_degrees"]-six["peak_rotation_degrees"],
            lost_terminal=native[six["cell_id"]]["eligible"] and not native[three["cell_id"]]["eligible"],
            unsafe=bool(three["joint_limit_violation_steps"] or three["response_model_withdrawals"]))
    require(set(found)=={(b,s) for b in range(n) for s in range(2)},"Selector schedule missing start")
    pairs=[]
    for b in range(n):
        starts=[found[b,s] for s in range(2)]
        short=all(not z["three"] for z in starts)
        control=all(not z["six"] for z in starts)
        pairs.append(dict(body_index=b,starts=starts,original=control,shorter=short,
                          gain=short and all(z["gain_degrees"]>=5 for z in starts),
                          lost_progress=control and not short))
    advance=(not route and any(x["gain"] for x in pairs) and not any(x["lost_progress"] for x in pairs)
             and not any(x["unsafe"] or x["lost_terminal"] for x in found.values()))
    return dict(pairs=pairs,priority_for_confirmation=advance,
                recovery_benefit_established=False,controller_adopted=False,physical_acceptance_authority=False)


def check_route(rows,start,cadence):
    require(len(rows)==4 and all(x["policy"]==(selector.SHORT if cadence==3 else selector.TREATMENT)
            for x in rows),"Selector schedule route policy")
    reasons=[x["selection_reason"] for x in rows]
    if start==0:
        require(reasons[0]=="position_restoration","Selector schedule route withdrawal")
    else:
        require(reasons==["replanned","held_pattern","held_pattern",
                        "replanned" if cadence==3 else "held_pattern"]
                and rows[0]["state_after"]["next_replan_step"]==cadence
                and rows[3]["constraints"]["replan_trigger"]==("scheduled" if cadence==3 else "held_check"),
                "Selector schedule route interval coverage")
    return reasons


def coverage(folder,c,audit):
    import creature_response_search as search
    require(c["schedule_role"]=="route" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==len(audit["metrics"])==10
            and audit["controller_rows_replayed"]==40 and audit["native_rows_verified"]==200
            and audit["contact_reactions"]["samples_verified"]==200 and audit["reader_world_build_count"]==0,
            "Selector schedule route replay")
    lookup={}
    for group in audit["batches"]:
        ids=group["cell_indices"]
        with (Path(folder)/"native"/group["batch_id"]/"controller.jsonl").open("rb") as stream:
            for line in stream:
                packet=json.loads(line)
                index=ids[packet["cell"]];control=lookup.setdefault(index,[])
                require(packet["binding"]["cell_id"]==c["cells"][index]["cell_id"]
                        and packet["outer_step"]==len(control),"Selector schedule route join")
                control.append(packet["resolution"].get("response_search"))
    require(set(lookup)==set(range(10)) and all(len(seq)==4 for seq in lookup.values()),
            "Selector schedule route denominator")
    cases=[]
    for i,(m,z) in enumerate(zip(c["righting_metadata"],audit["metrics"],strict=True)):
        search.validate_metrics(c,m,z)
        require(z["response_search_failures"]==z["joint_limit_violation_steps"]==0,
                "Selector schedule invalid route")
        if m["candidate_index"] not in (3,4):
            continue
        if m["start_index"]==0:
            require(z["response_search_nonzero_restores"]>0,"Selector schedule missed inward targets")
        reasons=check_route(lookup[i],m["start_index"],6 if m["candidate_index"]==3 else 3)
        cases.append(dict(cell_id=m["cell_id"],reasons=reasons))
    require(len(cases)==4,"Selector schedule route cases")
    return dict(complete=True,worlds=10,rows=40,solved=200,cases=cases,
                recovery_benefit_established=False,physical_acceptance_authority=False)
