"""Paired distal loading on previously exposed placed starts."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_spread as earlier
import creature_post_worker as pool
import creature_capture_projection as projection
import creature_righting as righting
from creature_spread import Batch, Cell, HOLD, has_support, contact

HERE=Path(__file__).resolve().parent

ROUTE="creature_distal_loading_route_v2.json"
PRIOR="creature_opposite_loading_result_v1.json"
EARLIER=("creature_unilateral_preparation_result_v1.json","creature_knee_preparation_result_v1.json","creature_distal_pivot_limit_result_v1.json",PRIOR)
RULE=json.loads(r'''{"schema_version":"locolemotion_distal_loading_v1","ledger_scope":{"subsystem":"discovery","engine_scope":"mujoco_warp","authority_mode":"development_discovery","question_class":"development"},"question":"For three projected expansions of the two-leg pivot and a fourth change of contact order near inversion, does the proposed preparation change loaded contact and can delayed extension finish on both signed starts?","mechanism":"At 1.45 rad compare symmetric and downhill-only 1.44 rad hip spreads with straight knees. At pi/2 compare downhill-only spread with straight knees against a longitudinal shank with knee magnitude pi/2 minus 1.44. At 2.10 rad compare that shank against a 0.99 rad knee bend. At pi minus .05 use the opposite bank, keeping the downhill legs neutral and comparing the same two knee angles. Only the first reference has both banks spread. The sign is positive for front and negative for rear. Hold 5 mm initial clearance and zero velocity. Keep brake, immediate neutral and the original 1.20 rad spread command with its unchanged release rule in every pair. Initial pose is the only intervention. All three bodies were exposed before the five-study freeze.","seed":1061227,"angles_rad":[1.45,1.5707963267948966,2.1,3.0915926535897933],"order":["positive_reference","positive_prepared","negative_prepared","negative_reference"],"unit":"Within each angle and each controller, require both roll signs on a body. Grade each transition separately. For delayed extension, prioritize a 12-second perturbed follow-up only for at least two new terminal pairs, no lost pair and no crossing in that prepared arm. Report every other gain, loss and crossing too. Preserve at least 300 consecutive terminal solver samples with the existing upright, height, all four feet, no torso, angular speed and whole-episode joint gates. A placement is never credit for acquiring the pose.","secondary":"The predeclared mechanism is loading before withdrawal. Reproduce the earlier strict clean window starting with the first strictly positive upward foot load. Require all 30 consecutive solved samples loaded, positive vertical lever and positive net roll impulse toward upright including upper and torso loads, no torso contact or crossing through the window. Missing, partial or interrupted windows fail. Prioritize a loading change only for two or more newly paired bodies and no loss for the delayed arm at that angle. Record the same contrasts for brake and immediate neutral regardless of eligibility. Report continuous impulses, first torso and limit crossings, closest tilt and actual support. If loading improves but terminal fails, isolate withdrawal or momentum. Otherwise inspect first load, force direction and loss of support.","budget":"One 12-world route on the first body with four starts and three profiles at 74 intervals. Then four 36-world groups, three profiles, three bodies and four distinct angles in each group at 480 intervals. Each reference and each preparation receives 288 aggregate simulated seconds. One development seed, 120 Hz control, five solver samples per decision, full reactions, width three, per-stream bound 256 MiB. Include full runtime and independent replay in cost.","stop":"Require every synthetic control, exact revision, independent route replay, every episode and all signed comparisons. Any invalid launch, missing data, cleanup failure, changed binding or disagreement blocks dependent interpretation. No tuning or challenge, qualification, cross-engine, reachability, training or release inference.","projection_commit":"6f25a44bcfde29ee91051512fead48864c33ae35","first_support":"At pi minus .05, count first positive vertical load by segment class. Require torso strictly before both other classes in the reference and distal strictly before both others in the preparation for each signed start to count an order change. Keep ties distinct and require all six order changes for the delayed arm to reproduce the projection. Keep this separate from the strict 30-sample and standing rules. Report first-stage center potential from the actual solver mass center and compiled mass with gravity 9.8. The prepared arm starts with more energy. A difference cannot identify the causal effect of contact ordering.","route_scope":"One prepared state at each angle and both roll signs across the four starts. Exercise the opposite and downhill banks, upright handoff command, loads and timing on one exposed body. Synthetic checks cover all eight reference and prepared angle combinations per sign. The route does not compare the variants."}''')
ROLES=("route",*RULE["order"])
ANGLES=(1.45,math.pi/2,2.10,math.pi-.05)
# All four start slots are used. Cover the opposite preparation, uphill
# extension, horizontal shank, full knee bend and both mirrored setups.
GHOST=(ANGLES[0],-ANGLES[1],ANGLES[2],-ANGLES[3])
GATES=[*earlier.GATES,("synthetic-schedule","test_creature_gate_schedule",11),("paired-replay","test_creature_post_worker",18),
       ("distal-loading","test_creature_distal_loading",20),projection.TEST]


def file(role):
    require(role in ROLES,"Distal loading role")
    return "creature_distal_loading_"+role+"_v2.json"


def dependencies():
    names=("creature_distal_loading.py","test_creature_distal_loading.py",*EARLIER,
           *[file(k) for k in ROLES])
    return [HERE/name for name in names]+projection.packages()+earlier.dependencies()+[
        pool.PROGRAM,pool.PROTOCOL,pool.BASIS,pool.DISTAL_PLAN,pool.DISTAL_BASIS,
        HERE/"test_creature_post_worker.py"]


def tilts(role):
    require(role in ROLES,"Distal roll group")
    if role=="route":
        return GHOST
    return tuple((1 if role.startswith("positive_") else -1)*a for a in ANGLES)


def population(role):
    spec=earlier.population(role=="route")
    spec["starts"]=[dict(id="pivot_"+str(i),roll_rad=x) for i,x in enumerate(tilts(role))]
    return spec


def pose(role,theta):
    require(theta in tilts(role),"Unexpected roll or sign")
    stage=ANGLES.index(abs(theta))
    new=role=="route" or role.endswith("_prepared")
    # Each adjacent pair differs in just one part of the placed posture.
    level=min(stage,2)+int(new)
    knee=(0.,0.,math.pi/2-1.44,.99)[level]
    front=[]
    for downhill in (theta<0,theta>0):
        front.extend([1.44,knee] if downhill!=(stage==3) or level==0 else [0.,0.])
    return front+[-x if x else 0. for x in front]


def validates_capture(c):
    role=c["distal_role"]
    route=role=="route"
    require(not any(k in c for k in ("wider_reactions","wider_rule","spread_rule","contact_reactions","schedule_reactions",
            "spread_reactions","repeat_reactions","repeat_rule","stand_rule","entry_rule","response_search",
            "compact_capture","trajectory_screen","selection"))
            and c["study"]=="distal_loading_v1" and projection.check(c) and c["campaign_id"]+".json"==file(role)
            and c["distal_rule"]==RULE and c["distal_reactions"]==contact.POLICY and c["seed"]==1061227
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["capture_mode"]=="full" and c["outer_steps"]==(HOLD+2 if route else 480)
            and c["maximum_worlds_per_batch"]==3 and c["righting_spec"]==population(role)
            and c["readback"]["reference_check"] is route and c["righting_selection"]==righting.SELECTION
            and c["maximum_trace_bytes_per_stream"]==268435456,"Distal comparison scope")
    return True



def validate(c):
    projection.validate(c)
    validates_capture(c)
    p=HERE/PRIOR
    require(c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(p.read_bytes()).hexdigest()),
            "Distal projection pin")
    prev=None
    for i,name in enumerate(EARLIER[:-1]):
        r=json.loads((HERE/name).read_bytes())
        require(r["source_commit"]==RULE["projection_commit"] and r["results"]["expanded"] is True
                and r["results"]["checked"]==len(r["cases"])==(90,60,96)[i]
                and r["world_build_count"]==r["solver_steps"]==0
                and {x["body"] for x in r["cases"]}=={d["morphology_id"] for d in population("positive_prepared")["descriptors"]},
                "Distal projected cases")
        if prev:
            require(r["parent"]["path"]=="sdk/discovery/"+prev.name and
                    r["parent"]["sha256"]==hashlib.sha256(prev.read_bytes()).hexdigest(),"Distal projection history")
        prev=HERE/name
    require(r["results"]["passes"]==dict(tangent=[6,6,6,6,0,0,0,0],maximum=[6,6,6,6,6,6,0,0]),
            "Distal loading projection")
    opposite=json.loads(p.read_bytes())
    require(opposite["parent"]["path"]=="sdk/discovery/"+prev.name and
            opposite["parent"]["sha256"]==hashlib.sha256(prev.read_bytes()).hexdigest() and
            opposite["source_commit"]==RULE["projection_commit"] and
            opposite["results"]["lead"] is True and opposite["results"]["changed"]==6 and
            opposite["world_build_count"]==opposite["solver_steps"]==0 and
            len(opposite["cases"])==12 and all(item["delta_j"]>0 for item in opposite["pairs"]),
            "Missing first-load projection")


def initial_arrays(creatures,c):
    q,v=righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for i,(z,theta) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        pos=pose(c["distal_role"],theta)
        q[i,2]=.005-righting.ground_clearance(z,theta,pos)
        q[i,7:]=pos
    return q,v


def coverage(folder,c,audit):
    require(c["mode"]=="route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==12 and audit["controller_rows_replayed"]==888
            and audit["native_rows_verified"]==4440 and audit["reader_world_build_count"]==0
            and audit["readback"]["reference_observations_checked"]==888
            and audit["contact_reactions"]["samples_verified"]==4440
            and audit["contact_reactions"]["controller_input"] is False
            and [g["cell_indices"] for g in audit["batches"]]==[list(range(j,j+3)) for j in range(0,12,3)],"Distal route replay")
    counts=[0]*12;first={};loaded=set();active=set()
    for group in audit["batches"]:
        ids=group["cell_indices"]
        root=folder/"native"/group["batch_id"]
        with (root/"controller.jsonl").open("rb") as stream:
            for line in stream:
                row=json.loads(line);i=ids[row["cell"]];step=counts[i]
                require(step==row["outer_step"],"Distal route order")
                if not step:
                    ob=row["native_observation"]
                    require(ob["qvel"]==[0.]*14 and ob["qpos"][7:]==np.array(
                        pose("route",GHOST[i//3]),dtype=np.float32).tolist(),"Distal route fresh pose")
                counts[i]+=1
                if any(row["native_targets"]):
                    active.add(i)
                if i%3==2:
                    if row["resolution"]["spread_release"]:
                        first.setdefault(i,step)
                    else:
                        require(i not in first and step<HOLD,"Distal handoff time")
        with (root/"reactions.jsonl").open("rb") as stream, (root/"trace.jsonl").open("rb") as trace:
            for line,raw in zip(stream,trace,strict=True):
                r=json.loads(line)
                if has_support(json.loads(raw),r):
                    loaded.add(ids[r["cell"]])
    require(counts==[74]*12 and set(first)=={2,5,8,11} and all(0<k<=HOLD for k in first.values()) and
            active=={i for i in range(12) if i%3} and loaded==set(range(12)),"Distal action or reaction path")
    return dict(complete=True,worlds=12,release_steps=[first[k] for k in sorted(first)],reaction_samples=4440,
                controller_input=False,physical_acceptance_authority=False)


def grade(arms):
    require(set(arms)==set(ROLES[1:]) and all(len(group)==36 for group in arms.values()),
            "Incomplete distal comparison")
    table={}
    for role,rows in arms.items():
        for row in rows:
            b,s,p=(row[k+"_index"] for k in ("body","start","candidate"))
            key=(role,b,s,p)
            require(all(type(k) is int and 0<=k<n for k,n in zip((b,s,p),(3,4,3),strict=True)) and key not in table
                    and row["condition_index"]==0 and row["roll_rad"]==tilts(role)[s]
                    and row["pose"]==pose(role,row["roll_rad"])
                    and row["steps"]==row["reactions"]==2400 and row["decisions"]==480,
                    "Distal episode identity")
            require(all(type(row[k]) is int and 0<=row[k]<=2400 for k in ("terminal","violations"))
                    and row["eligible"] is (row["terminal"]>=300 and row["violations"]==0)
                    and type(row["early"]["complete_clean"]) is bool,"Distal outcome")
            table[key]=row

    def compare(stage,profile,loading):
        def meets(row):
            return row["early"]["complete_clean"] if loading else row["eligible"]
        def both(arm):
            return [all(meets(table[side+"_"+arm,b,stage,profile]) for side in ("negative","positive"))
                    for b in range(3)]
        ref=both("reference")
        new=both("prepared")
        changes=[int(p)-int(c) for p,c in zip(new,ref,strict=True)]
        crossed=sum(table[role,b,stage,profile]["violations"]>0 for role in ROLES[1:]
                    if role.endswith("_prepared") for b in range(3))
        lead=changes.count(1)>=2 and -1 not in changes
        return dict(reference=ref,prepared=new,changes=changes,wins=changes.count(1),
                    ties=changes.count(0),losses=changes.count(-1),prepared_crossings=crossed,
                    priority=profile==2 and lead and (loading or not crossed))

    summaries=[]
    for stage,a in enumerate(ANGLES):
        profiles={}
        for i,name in enumerate(("brake","neutral","delayed")):
            profiles[name]=dict(terminal=compare(stage,i,False),loading=compare(stage,i,True))
        summaries.append(dict(angle_rad=a,profiles=profiles))
    return dict(stages=summaries,total_starts=len(table),eligible_starts=sum(r["eligible"] for r in table.values()),
                loaded_starts=sum(r["early"]["complete_clean"] for r in table.values()),
                crossing_starts=sum(r["violations"]>0 for r in table.values()),
                confirmation_required=True,recovery_established=False)
