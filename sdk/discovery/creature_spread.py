"""Finite tests of downhill support while extending a sagittally spread pose."""
import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_contact_reactions as contact
import creature_righting as righting
import creature_stand as standing

HERE=Path(__file__).resolve().parent
ROUTE="creature_support_entry_route_v1.json"
PRIOR="creature_support_lever_result_v1.json"
ROLES=("route","mild","spread")
HOLD=72
TILTS=(.90,-.90)
START=[1.20,0.]*2+[-1.20,0.]*2
PROFILE="spread_then_extend"
RULE=dict(tilt_rad=list(TILTS),signed_release_speed_rad_s=0.,mild=standing.START,spread=START,clearance_m=.005,
          release_by_step=HOLD,earlier_release="original upright stance predicate",allow_reentry=False,
          minimum_terminal_samples=300,maximum_joint_limit_steps=0,acceptance_authority=False)
GATES=[*standing.GATES,("spread","test_creature_spread",17)]


def file(role):
    require(role in ROLES,"Spread role")
    return "creature_support_entry_"+role+"_v1.json"


def dependencies():
    return [HERE/x for x in ("creature_spread.py","test_creature_spread.py",PRIOR,*[file(k) for k in ROLES])]+standing.dependencies()


def population(route):
    # Use the same three descriptors and the two untouched original arms.
    spec=standing.population(False)
    if route:
        spec["descriptors"]=spec["descriptors"][:1]
    spec["starts"]=[dict(id="tilt_"+str(i),roll_rad=x) for i,x in enumerate(TILTS)]
    spec["profiles"].append(dict(spec["profiles"][1],id=PROFILE,pose_a=[.75,0.]*2+[-.75,0.]*2,
                                 half_period_steps=HOLD))
    return spec


def validates_capture(c):
    role=c["spread_role"]
    route=role=="route"
    require("contact_reactions" not in c and c["spread_reactions"]==contact.POLICY
            and c["study"]=="spread_v1" and c["campaign_id"]+".json"==file(role)
            and c["spread_rule"]==RULE and c["seed"]==1061211
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["capture_mode"]=="full" and c["outer_steps"]==(HOLD+2 if route else 480)
            and c["maximum_worlds_per_batch"]==3 and c["righting_spec"]==population(route)
            and c["readback"]["reference_check"] is route and c["righting_selection"]==righting.SELECTION,
            "Spread reaction capture scope")
    return True


def validate(c):
    validates_capture(c)
    prior=HERE/PRIOR
    signal=json.loads(prior.read_bytes())
    require(signal["status"]=="all_six_signed_levers_reversed" and signal["xml_reconstruction"]["reversals"]==6
            and signal["query"]["roll_rad"]==list(TILTS) and signal["query"]["poses"]==[standing.START,START]
            and {x["body"] for x in signal["records"]}==
                {d["morphology_id"] for d in population(False)["descriptors"]}
            and c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(prior.read_bytes()).hexdigest())
            and not any(k in c for k in ("stand_rule","entry_rule","response_search","selection","trajectory_screen"))
            and c["maximum_trace_bytes_per_stream"]==268435456,"Unsupported spread comparison")


def pose(role,roll):
    require(role in ROLES and roll in TILTS,"Spread start")
    return START[:] if role=="spread" or (role=="route" and roll<0) else standing.START[:]


def initial_arrays(creatures,c):
    q,v=righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for k,(z,theta) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        position=pose(c["spread_role"],theta)
        q[k,2]=.005-righting.ground_clearance(z,theta,position)
        q[k,7:]=position
    return q,v


class Cell(righting.RightingController):
    released=False

    def plan(self,observation):
        if self.candidate["id"]!=PROFILE:
            return super().plan(observation)
        # Never mutate the published candidate or commit memory during planning.
        view=copy.copy(self)
        extend=self.released or self.step_index>=HOLD
        if extend:
            view.candidate=dict(self.candidate,pose_a=[0.]*8)
        row=righting.RightingController.plan(view,observation)
        posture=row["resolution"]
        posture["spread_release"]=extend or posture["phase"]=="upright_stance"
        if posture["spread_release"]:
            require(all(cmd["target_position_rad"]==0 for cmd in posture["ordered_commands"]),
                    "Nonzero pose on spread release")
            posture["phase"]="extension"
        return row

    def commit(self,row):
        release=row["resolution"].get("spread_release",False)
        require(not self.released or release,"Spread reentry")
        super().commit(row)
        self.released=release


class Batch(righting.RightingBatch):
    Controller=Cell


def has_support(sample,reaction):
    """The recorded world force acts on the second geometry of a contact."""
    require(all(sample[k]==reaction[k] for k in ("step","cell","time_s")),
            "Mismatched load clock")
    supported=False
    for source,applied in zip(sample["contacts"],reaction["contacts"],strict=True):
        pair=source["geom"]
        require(source["native_index"]==applied["native_index"]
                and len(pair)==2 and pair.count(0)==1,"Invalid load join")
        sign=1 if pair[0]==0 else -1
        supported |= sign*applied["force_world"][2]>0
    return supported


def coverage(folder,c,audit):
    require(c["mode"]=="route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"]==6 and audit["controller_rows_replayed"]==444
            and audit["native_rows_verified"]==2220 and audit["reader_world_build_count"]==0
            and audit["readback"]["reference_observations_checked"]==444
            and audit["contact_reactions"]["samples_verified"]==2220
            and audit["contact_reactions"]["controller_input"] is False
            and [g["cell_indices"] for g in audit["batches"]]==[[0,1,2],[3,4,5]],"Spread route replay")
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
                    require(ob["qvel"]==[0.]*14 and ob["qpos"][7:]==np.array(
                        pose("route",TILTS[i//3]),dtype=np.float32).tolist(),"Spread route fresh pose")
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
            active=={1,2,4,5} and loaded==set(range(6)),"Spread action or reaction path")
    return dict(complete=True,worlds=6,release_steps=[first[2],first[5]],reaction_samples=2220,
                controller_input=False,physical_acceptance_authority=False)


def grade(arms):
    require(set(arms)=={"mild","spread"} and all(len(x)==18 for x in arms.values()),
            "Spread population")
    table={}
    for role,rows in arms.items():
        for row in rows:
            b,s,p=(row[k] for k in ("body_index","start_index","candidate_index"))
            require(type(b) is int and 0<=b<3 and type(s) is int and s in (0,1)
                    and type(p) is int and 0<=p<3 and row["condition_index"]==0
                    and row["roll_rad"]==TILTS[s] and row["pose"]==pose(role,TILTS[s])
                    and row["steps"]==row["reactions"]==2400 and row["decisions"]==480,
                    "Spread episode identity")
            key=(role,b,s,p)
            require(key not in table and all(type(row[k]) is int and 0<=row[k]<=2400
                    for k in ("terminal","violations")),"Duplicate or malformed spread result")
            ok=row["terminal"]>=300 and row["violations"]==0
            require(row["eligible"] is ok,"Spread status mismatch")
            table[key]=ok
    pairs={k:[[all(table[k,b,s,p] for s in (0,1)) for p in range(3)] for b in range(3)]
           for k in ("mild","spread")}
    def contrast(one,i,two,j):
        changes=[int(pairs[one][b][i])-int(pairs[two][b][j]) for b in range(3)]
        return dict(changes=changes,wins=changes.count(1),ties=changes.count(0),losses=changes.count(-1),
                    priority=changes.count(1)>=2 and -1 not in changes)
    return dict(pairs=pairs,eligible_starts=sum(table.values()),total_starts=len(table),
        pose_neutral=contrast("spread",1,"mild",1),delay_given_spread=contrast("spread",2,"spread",1),
        delay_given_mild=contrast("mild",2,"mild",1),pose_brake=contrast("spread",0,"mild",0),
        prior_to_confirmation=True,recovery_established=False)
