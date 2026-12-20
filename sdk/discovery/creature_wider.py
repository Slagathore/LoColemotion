"""Prepared postures at a larger tilt, same commands and terminal rule."""
import hashlib
import json
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_spread as earlier
import creature_righting as righting
from creature_spread import Batch, Cell, HOLD, has_support, contact

HERE=Path(__file__).resolve().parent
ROUTE="creature_wider_route_v1.json"
PRIOR="creature_synchronized_preparation_result_v1.json"
ROLES=("route","original","extended")
TILTS=(1.2,-1.2)
RULE=json.loads(r'''{"schema_version":"locolemotion_wider_prepared_start_v1","ledger_scope":{"subsystem":"discovery","engine_scope":"mujoco_warp","authority_mode":"development_discovery","question_class":"development"},"question":"At 1.20 rad roll, does the 1.45 rad initial spread restore loaded support or a four-second delayed finish relative to 1.20 rad initial spread under exactly the same controllers?","mechanism":"Compare only starting hip angle. Hold the six M1 body-sign pairs, zero velocity, straight knees and 5 mm clearance. Braking, immediate neutral and spread then neutral are identical across starts. Keep the original 1.20 rad targets to isolate preparation. The wider pose is strictly inside the 1.60 rad joint range but exceeds the 1.44 rad maximum normalized target of this controller. Do not change any command bound. This is a placed start, not an acquired state.","seed":1061225,"poses":{"original":1.2,"extended":1.45},"roll_rad":[1.2,-1.2],"unit":"Three exposed bodies, both signs required. Primary contrast is extended minus original for the delayed arm. Also report brake, neutral and both within-pose delay contrasts. Require the original 300 terminal samples and zero joint violations for each start. Prioritize on two or more new pairs and zero lost pairs. Retain all negatives and any crossing. Only a distinct perturbed twelve-second follow-up can confirm any lead.","secondary":"At first strictly positive upward foot contact, compare a fixed next 30 solver samples including onset. Preserve all body and opposing contact moments. A clean loading signal needs positive vertical lever and positive total signed roll impulse toward upright, no torso contact or joint violation through this window and both signs. Report the number of changes without changing the terminal rule. Missing, interrupted or short windows remain failures. A positive signal with a failed delayed finish points to maintaining or releasing the posture. No signal points back to the validity of the projected geometric pivot.","budget":"Six route worlds on the first body cover both signs and both prepared postures with 74 intervals. Next two groups of 18 fresh worlds each, at 480 intervals. All cases with full reactions and scalar replay. Width three, per-file ceiling 256 MiB. No reuse of older baselines. One development seed and five native samples per interval.","stop":"Require complete admission controls, a fresh independently verified route on the same source, every batch and scalar replay with preserved identities. Any owner, model, measurement, reconstruction or cleanup error stops a dependent launch. No feedback from traces to control. No fitting, training, qualification, inversion, generic recovery or release inference."}''')
GATES=[*earlier.GATES,("wider","test_creature_wider",12)]


def file(role):
    require(role in ROLES,"Wider role")
    return "creature_wider_"+role+"_v1.json"


def dependencies():
    return [HERE/x for x in ("creature_wider.py","test_creature_wider.py",PRIOR,
                              *[file(k) for k in ROLES])]+earlier.dependencies()


def population(route):
    spec=earlier.population(route)
    spec["starts"]=[dict(id="slope_"+str(i),roll_rad=x) for i,x in enumerate(TILTS)]
    return spec


def validates_capture(c):
    role=c["wider_role"]
    route=role=="route"
    require(not any(k in c for k in ("post_worker","spread_rule","contact_reactions","schedule_reactions",
            "spread_reactions","repeat_reactions","repeat_rule","stand_rule","entry_rule","response_search",
            "compact_capture","trajectory_screen","selection"))
            and c["study"]=="wider_v1" and c["campaign_id"]+".json"==file(role)
            and c["wider_rule"]==RULE and c["wider_reactions"]==contact.POLICY and c["seed"]==1061225
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["capture_mode"]=="full" and c["outer_steps"]==(HOLD+2 if route else 480)
            and c["maximum_worlds_per_batch"]==3 and c["righting_spec"]==population(route)
            and c["readback"]["reference_check"] is route and c["righting_selection"]==righting.SELECTION
            and c["maximum_trace_bytes_per_stream"]==268435456,"Wider comparison scope")
    return True


def validate(c):
    validates_capture(c)
    p=HERE/PRIOR
    r=json.loads(p.read_bytes())
    require(c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            and r["status"]=="wider_pose_projects_support" and r["results"]["suggested"]=="extended"
            and r["results"]["passes"]==dict(prior=[0]*4,original=[6,0,0,0],extended=[6,6,0,0])
            and len(r["cases"])==72 and {x["body"] for x in r["cases"]}==
            {x["morphology_id"] for x in population(False)["descriptors"]},"Wider precursor")


def pose(role,theta):
    require(role in ROLES and theta in TILTS,"Wider pose")
    alpha=1.45 if role=="extended" or (role=="route" and theta<0) else 1.20
    return [alpha,0.]*2+[-alpha,0.]*2


def initial_arrays(creatures,c):
    q,v=righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for i,(z,theta) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        pos=pose(c["wider_role"],theta)
        q[i,2]=.005-righting.ground_clearance(z,theta,pos)
        q[i,7:]=pos
    return q,v


def coverage(folder,c,audit):
    require(c["mode"]=="route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==6 and audit["controller_rows_replayed"]==444
            and audit["native_rows_verified"]==2220 and audit["reader_world_build_count"]==0
            and audit["readback"]["reference_observations_checked"]==444
            and audit["contact_reactions"]["samples_verified"]==2220
            and audit["contact_reactions"]["controller_input"] is False
            and [g["cell_indices"] for g in audit["batches"]]==[[0,1,2],[3,4,5]],"Wider route replay")
    counts=[0]*6;first={};loaded=set();active=set()
    for group in audit["batches"]:
        ids=group["cell_indices"]
        root=folder/"native"/group["batch_id"]
        with (root/"controller.jsonl").open("rb") as stream:
            for line in stream:
                row=json.loads(line);i=ids[row["cell"]];step=counts[i]
                require(step==row["outer_step"],"Wider route order")
                if not step:
                    ob=row["native_observation"]
                    require(ob["qvel"]==[0.]*14 and ob["qpos"][7:]==np.array(
                        pose("route",TILTS[i//3]),dtype=np.float32).tolist(),"Wider route fresh pose")
                counts[i]+=1
                if any(row["native_targets"]):
                    active.add(i)
                if i%3==2:
                    if row["resolution"]["spread_release"]:
                        first.setdefault(i,step)
                    else:
                        require(i not in first and step<HOLD,"Wider handoff time")
        with (root/"reactions.jsonl").open("rb") as stream, (root/"trace.jsonl").open("rb") as trace:
            for line,raw in zip(stream,trace,strict=True):
                r=json.loads(line)
                if has_support(json.loads(raw),r):
                    loaded.add(ids[r["cell"]])
    require(counts==[74]*6 and set(first)=={2,5} and all(0<k<=HOLD for k in first.values()) and
            active=={1,2,4,5} and loaded==set(range(6)),"Wider action or reaction path")
    return dict(complete=True,worlds=6,release_steps=[first[2],first[5]],reaction_samples=2220,
                controller_input=False,physical_acceptance_authority=False)


def grade(arms):
    require(set(arms)=={"original","extended"} and all(len(x)==18 for x in arms.values()),
            "Wider population")
    table={}
    for role,rows in arms.items():
        for row in rows:
            b,s,p=(row[k] for k in ("body_index","start_index","candidate_index"))
            require(type(b) is int and 0<=b<3 and type(s) is int and s in (0,1)
                    and type(p) is int and 0<=p<3 and row["condition_index"]==0
                    and row["roll_rad"]==TILTS[s] and row["pose"]==pose(role,TILTS[s])
                    and row["steps"]==row["reactions"]==2400 and row["decisions"]==480,
                    "Wider episode identity")
            key=(role,b,s,p)
            require(key not in table and all(type(row[k]) is int and 0<=row[k]<=2400
                    for k in ("terminal","violations")),"Duplicate or malformed spread result")
            ok=row["terminal"]>=300 and row["violations"]==0
            require(row["eligible"] is ok,"Spread status mismatch")
            table[key]=ok
    pairs={k:[[all(table[k,b,s,p] for s in (0,1)) for p in range(3)] for b in range(3)]
           for k in ("original","extended")}
    def contrast(one,i,two,j):
        changes=[int(pairs[one][b][i])-int(pairs[two][b][j]) for b in range(3)]
        return dict(changes=changes,wins=changes.count(1),ties=changes.count(0),losses=changes.count(-1),
                    priority=changes.count(1)>=2 and -1 not in changes)
    return dict(pairs=pairs,eligible_starts=sum(table.values()),total_starts=len(table),
        delayed=contrast("extended",2,"original",2),neutral=contrast("extended",1,"original",1),
        brake=contrast("extended",0,"original",0),delay_original=contrast("original",2,"original",1),
        delay_extended=contrast("extended",2,"extended",1),
        prior_to_confirmation=True,recovery_established=False)
