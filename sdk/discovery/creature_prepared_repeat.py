"""Twelve-second paired repeat of the prepared spread-to-extension lead."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_righting as righting
import creature_spread as spread
from creature_spread import Batch, Cell, HOLD, START, contact, has_support

HERE=Path(__file__).resolve().parent
ROLES=("route","inward","outward")
ROUTE="creature_prepared_repeat_route_v1.json"
PRIOR="creature_support_entry_native_result_v1.json"
TILTS=(.925,-.925)
SPEED=.25
RULE=json.loads(r'''{"schema_version":"locolemotion_prepared_support_confirmation_v1","ledger_scope":{"subsystem":"discovery","engine_scope":"mujoco_warp","authority_mode":"development_discovery","question_class":"finite decision"},"question":"Does the one-way spread-to-neutral controller reproduce its prepared-start standing advantage at twelve seconds on all three exposed bodies?","seed":1061221,"release_abs_rad":0.925,"initial_speed_rad_s":0.25,"clearance_m":0.005,"reference_roll_rad":0.9,"candidates":["brake","immediate_neutral","delayed"],"split":"All three prepared leads. Keep the same full profiles, starts with front and rear hip angles of +1.20 and -1.20 rad and zero knees, 5 mm clearance. Vary absolute roll from .90 to .925 rad. Keep both signs and cross them with inward and outward release velocities at .25 rad/s. New simulations and one initialization only. Do not fit these confirmation traces.","unit":"One body and controller. Require all four signed starts with at least 300 consecutive terminal upright samples and no joint limit violation across the full episode. Report individual and all-four outcomes and first losses independently. No recovery inference from initial stance.","priority":"Require at least two all-four gains over immediate extension, zero paired losses and no new crossing on a successful precursor for continued use as a target posture. Credit each exact repeat separately. Require all three to say the whole lead reproduced. Report the same comparisons against braking and report every nonconfirmation. Do not move thresholds on an inconclusive result.","budget":"Six route worlds on the first body at 74 intervals covering nonzero inward and outward rates and both roll signs with all three arms. Then 18 inward and 18 outward at 1440 intervals. Every decision at 120 Hz, five solver samples and full reaction capture per decision. Single serial owner per direction on a fixed source. Use at most three worlds per batch and no more than 256 MiB per stream.","stop":"Require preflight, route, complete replay and all 36 main results. Stop dependents on invalid start, changed bindings, missing or extra cells, budget overrun, cleanup failure, telemetry gap, nonfinite or disagreeing readback. Keep failures at the original threshold. No adoption, fitting, held-out, robustness or recovery claim.","authority":"Partial prepared starts only. No credit for reaching this posture."}''')
GATES=[*spread.GATES,("prepared-repeat","test_creature_prepared_repeat",16)]


def file(role):
    require(role in ROLES,"Prepared repeat role")
    return "creature_prepared_repeat_"+role+"_v1.json"


def dependencies():
    return [HERE/x for x in ("creature_prepared_repeat.py","test_creature_prepared_repeat.py",PRIOR,
                              *[file(k) for k in ROLES])]+spread.dependencies()


def population(route):
    spec=spread.population(route)
    spec["starts"]=[dict(id="release_"+str(i),roll_rad=x) for i,x in enumerate(TILTS)]
    return spec


def rate(role,theta):
    require(role in ROLES and theta in TILTS,"Prepared repeat state")
    # One route exercises release toward upright at positive tilt and away
    # at negative tilt. The experiment crosses both rates with both signs.
    inward=(theta>0) if role=="route" else role=="inward"
    return math.copysign(SPEED,-theta if inward else theta)


def validates_capture(c):
    role=c["repeat_role"]
    route=role=="route"
    require(not any(k in c for k in ("contact_reactions","schedule_reactions","spread_reactions",
            "compact_capture","stand_rule","entry_rule","spread_rule","response_search","selection",
            "trajectory_screen","post_worker")) and c["repeat_reactions"]==contact.POLICY
            and c["study"]=="prepared_repeat_v1" and c["campaign_id"]+".json"==file(role)
            and c["repeat_rule"]==RULE and c["seed"]==1061221
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["capture_mode"]=="full" and c["outer_steps"]==(HOLD+2 if route else 1440)
            and c["maximum_worlds_per_batch"]==3 and c["righting_spec"]==population(route)
            and c["readback"]["reference_check"] is route and c["righting_selection"]==righting.SELECTION
            and c["maximum_trace_bytes_per_stream"]==268435456, "Prepared repeat scope")
    return True


def validate(c):
    validates_capture(c)
    p=HERE/PRIOR
    result=json.loads(p.read_bytes())
    scores=spread.grade({k:result["all_owners"][k]["episodes"] for k in ("mild","spread")})
    require(c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            and result["status"]=="completed_finite_development_comparison"
            and all(result["scores"][k]==v for k,v in scores.items())
            and scores["delay_given_spread"]["changes"]==[1,1,1] and scores["eligible_starts"]==6
            and not result["active_acquisition_established"]
            and result["confirmation_capacity"]["recount"]["width"]==3,"Prepared repeat precursor")


def initial_arrays(creatures,c):
    require(c["repeat_rule"]==RULE,"Prepared initialization")
    return release_arrays(creatures,c,START,rate,c["repeat_role"])


def release_arrays(creatures,c,start,release_rate,role):
    q,v=righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for k,(z,theta) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        q[k,2]=.005-righting.ground_clearance(z,theta,start)
        q[k,7:]=start
        v[k,3]=release_rate(role,theta)
    return q,v


def coverage(folder,c,audit):
    return release_route(folder,c,audit,TILTS,START,rate)


def release_route(folder,c,audit,angles,start,release_rate):
    require(c["mode"]=="route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==6 and audit["controller_rows_replayed"]==444
            and audit["native_rows_verified"]==2220 and audit["reader_world_build_count"]==0
            and audit["readback"]["reference_observations_checked"]==444
            and audit["contact_reactions"]["samples_verified"]==2220
            and audit["contact_reactions"]["controller_input"] is False
            and [g["cell_indices"] for g in audit["batches"]]==[[0,1,2],[3,4,5]],"Prepared route replay")
    counts=[0]*6;first={};loaded=set();active=set()
    for group in audit["batches"]:
        ids=group["cell_indices"]
        root=folder/"native"/group["batch_id"]
        with (root/"controller.jsonl").open("rb") as stream:
            for line in stream:
                row=json.loads(line);i=ids[row["cell"]];step=counts[i]
                require(step==row["outer_step"],"Spread route order")
                if not step:
                    ob=row["native_observation"]
                    theta=angles[i//3]
                    require(ob["qvel"]==[0.]*3+[release_rate("route",theta)]+[0.]*10 and
                            ob["qpos"][7:]==np.array(start,dtype=np.float32).tolist() and
                            ob["qpos"][3:7]==np.array([math.cos(theta/2),math.sin(theta/2),0.,0.],
                                                     dtype=np.float32).tolist(),"Prepared route fresh start")
                counts[i]+=1
                if any(row["native_targets"]):
                    active.add(i)
                if i%3==2:
                    if row["resolution"]["spread_release"]:
                        first.setdefault(i,step)
                    else:
                        require(i not in first and step<HOLD,"Spread handoff time")
        with (root/"reactions.jsonl").open("rb") as stream, (root/"trace.jsonl").open("rb") as trace:
            for line,raw in zip(stream,trace,strict=True):
                r=json.loads(line)
                if has_support(json.loads(raw),r):
                    loaded.add(ids[r["cell"]])
    require(counts==[74]*6 and set(first)=={2,5} and all(0<k<=HOLD for k in first.values()) and
            active=={1,2,4,5} and loaded==set(range(6)),"Prepared action or reaction path")
    return dict(complete=True,worlds=6,release_steps=[first[2],first[5]],reaction_samples=2220,
                controller_input=False,physical_acceptance_authority=False)


def grade(arms):
    return release_grade(arms,TILTS,START,rate)


def release_grade(arms,angles,start,release_rate):
    require(set(arms)==set(ROLES[1:]) and all(len(v)==18 for v in arms.values()),"Prepared denominator")
    table={}
    for role,rows in arms.items():
        for row in rows:
            b,s,p=(row[k] for k in ("body_index","start_index","candidate_index"))
            key=(role,b,s,p)
            require(type(b) is int and 0<=b<3 and type(s) is int and s in (0,1)
                    and type(p) is int and 0<=p<3 and row["condition_index"]==0 and key not in table
                    and row["roll_rad"]==angles[s] and row["roll_rate_rad_s"]==release_rate(role,angles[s])
                    and row["pose"]==start and row["steps"]==row["reactions"]==7200 and row["decisions"]==1440
                    and all(type(row[k]) is int and 0<=row[k]<=7200 for k in ("terminal","violations")),
                    "Prepared identity, clock or outcome")
            good=row["terminal"]>=300 and row["violations"]==0
            require(row["eligible"] is good,"Prepared grade")
            table[key]=good
    pairs=[[all(table[r,b,s,p] for r in arms for s in (0,1)) for p in range(3)] for b in range(3)]
    def compare(other):
        diff=[int(z[2])-int(z[other]) for z in pairs]
        return dict(changes=diff,wins=diff.count(1),losses=diff.count(-1),ties=diff.count(0))
    neutral=compare(1)
    hits=sum(row["violations"]>0 for rows in arms.values() for row in rows if row["candidate_index"]==2)
    return dict(pairs=pairs,compared_to_braking=compare(0),compared_to_immediate=neutral,
        confirmed=sum(z[2] for z in pairs),denominator=3,eligible_starts=sum(table.values()),total_starts=len(table),
        delayed_crossings=hits,whole_lead_repeated=all(z[2] for z in pairs),
        priority=neutral["wins"]>=2 and neutral["losses"]==hits==0,recovery_established=False)
