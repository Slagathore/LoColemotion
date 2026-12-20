"""Full-duration development test of partial standing under signed roll rates."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_righting as righting
import creature_stand as stand

HERE = Path(__file__).resolve().parent
ROLES = ("route","inward","outward")
ROUTE = "creature_stand_entry_route_v1.json"
PRIOR = "creature_stand_native_result_v2.json"
ROLLS = (.205,-.205,.525,-.525)
SPEED = .25
RULE = dict(initial_bend=stand.START,clearance_m=.005,fresh_absolute_roll_rad=[.205,.525],
            speed_rad_s=SPEED,roles=list(ROLES),both_signs_and_rates=True,minimum_terminal_samples=300,
            maximum_joint_crossings=0,body_tilt_pairs=6,paired_leads=5,negative_controls=[[1,1]],
            maximum_worlds_per_batch=4,physical_recovery_established=False)
GATES = [("entry-stand","test_creature_stand_entry",12)]


def file(role):
    require(role in ROLES,"Unknown entry direction")
    return "creature_stand_entry_"+role+"_v1.json"


def dependencies():
    return [HERE/f for f in ("creature_stand_entry.py","test_creature_stand_entry.py",PRIOR,
                             *[file(k) for k in ROLES])] + stand.dependencies()


def population(route):
    spec = stand.population(route)
    spec["starts"] = [dict(id="release_"+str(i),roll_rad=x) for i,x in enumerate(ROLLS)]
    return spec


def rate(role,theta):
    require(role in ROLES and theta in ROLLS, "Entry rate scope")
    # The route exercises both directions and signs with one exposed descriptor.
    inward = (abs(theta)==ROLLS[0]) if role=="route" else role=="inward"
    return math.copysign(SPEED,-theta if inward else theta)


def validate(c):
    role=c["entry_role"]
    route=role=="route"
    p=HERE/PRIOR
    s=json.loads(p.read_bytes())
    require(s["scores"]["counts"]=={"both":5,"neither":1} and s["scores"]["eligible"]==20
            and s["all_owners"]["main"]["paired"]==stand.grade([
                dict(v,metrics=dict(terminal_upright_dwell_steps=v["terminal"],joint_limit_violation_steps=v["violations"]))
                for v in s["all_owners"]["main"]["episodes"]])
            and [i for i,g in enumerate(s["all_owners"]["main"]["paired"]) if g["label"]=="neither"]==[3],
            "Wrong entry precursor")
    require(c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            and c["campaign_id"]+".json"==file(role) and c["study"]=="stand_entry_v1"
            and c["seed"]==1061181 and c["entry_rule"]==RULE
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["outer_steps"]==(12 if route else 1440)
            and c["maximum_worlds_per_batch"]==4 and c["readback"]["reference_check"] is route
            and c["righting_spec"]==population(route) and c["righting_selection"]==righting.SELECTION
            and not any(k in c for k in ("response_search","trajectory_screen","compact_capture","stand_rule","selection")),
            "Wrong entry trial")


def initial_arrays(creatures,c):
    require(c["entry_rule"]==RULE, "Entry constraints")
    q,v=righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for i,(creature,theta) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        q[i,2] = .005-righting.ground_clearance(creature,theta,stand.START)
        q[i,7:] = stand.START
        v[i,3] = rate(c["entry_role"],theta)
    return q,v


def coverage(folder,c,audit):
    require(c["mode"]=="route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==8 and audit["controller_rows_replayed"]==96
            and audit["native_rows_verified"]==480 and audit["reader_world_build_count"]==0
            and audit["readback"]["reference_observations_checked"]==96 and len(audit["metrics"])==8
            and all(m["joint_limit_violation_steps"]==0 for m in audit["metrics"]), "Entry route replay")
    groups=audit["batches"]
    require([g["cell_indices"] for g in groups]==[list(range(4)),list(range(4,8))],"Entry layout")
    counts=[0]*8
    active,landed=set(),set()
    for group in groups:
        d=folder/"native"/group["batch_id"]
        ids=group["cell_indices"]
        with (d/"controller.jsonl").open("rb") as f:
            for line in f:
                row=json.loads(line)
                i=ids[row["cell"]]
                require(row["outer_step"]==counts[i],"Entry interval order")
                if not counts[i]:
                    theta=c["initial_roll_angles_rad"][i]
                    v=row["native_observation"]
                    require(v["qvel"]==[0.]*3+[rate("route",theta)]+[0.]*10
                            and v["qpos"][7:]==np.asarray(stand.START,np.float32).tolist()
                            and v["qpos"][3:7]==np.asarray([math.cos(theta/2),math.sin(theta/2),0.,0.],np.float32).tolist(),
                            "Entry fresh roll, speed and bend")
                if any(row["native_targets"]):
                    active.add(i)
                counts[i]+=1
        with (d/"trace.jsonl").open("rb") as f:
            for line in f:
                row=json.loads(line)
                if any(0 in z["geom"] for z in row["contacts"]):
                    landed.add(ids[row["cell"]])
    require(active=={1,3,5,7} and landed==set(range(8)) and counts==[12]*8, "Entry route contacts and feedback")
    return dict(complete=True,worlds=8,signed_rate_starts=4,nonzero_command_cells=sorted(active),
                contact_cells=sorted(landed),physical_acceptance_authority=False,recovery_benefit_established=False)


def evaluate(arms):
    require(set(arms)=={"inward","outward"}, "Entry role denominator")
    table = {}
    for role,episodes in arms.items():
        for row in episodes:
            b,s,p=row["body_index"],row["start_index"],row["candidate_index"]
            key=(role,b,s,p)
            require(key not in table and row["condition_index"]==0 and row["steps"]==7200
                    and row["roll_rad"]==ROLLS[s] and row["roll_rate_rad_s"]==rate(role,ROLLS[s]),
                    "Entry episode identity or clock")
            good=row["terminal"]>=300 and row["violations"]==0
            require(good is row["eligible"] and 0<=row["terminal"]<=7200 and 0<=row["violations"]<=7200,
                    "Entry grade")
            table[key]=good
    require(set(table)=={(r,b,s,p) for r in arms for b in range(3) for s in range(4) for p in range(2)},
            "Entry missing cases")
    pairs=[]
    for b in range(3):
        for t in range(2):
            good=[all(table[r,b,2*t+s,p] for s in (0,1) for r in arms) for p in (0,1)]
            pairs.append(dict(body=b,tilt_rad=ROLLS[2*t],precursor_tilt_rad=(.18,.5)[t],
                prior_lead=(b,t)!=(1,1),brake=good[0],neutral=good[1]))
    return dict(pairs=pairs,eligible=sum(table.values()),total=len(table),
            confirmed_brake=sum(v["prior_lead"] and v["brake"] for v in pairs),
            confirmed_neutral=sum(v["prior_lead"] and v["neutral"] for v in pairs),
            newly_covered_by_neutral=sum(v["prior_lead"] and v["neutral"] and not v["brake"] for v in pairs),
            lost_by_neutral=sum(v["prior_lead"] and v["brake"] and not v["neutral"] for v in pairs),
            lead_denominator=5,negative_control=pairs[3],recovery_established=False)
