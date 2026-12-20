"""Offline geometric screen. Passing the broad envelope cannot establish a handoff."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from creature_batch import require
from creature_trajectory_diagnosis import Archive

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = ROOT.parent / "SporeSpore_Evidence"
PLAN = HERE / "creature_stand_reach_v1.json"
STAND = HERE / "creature_stand_native_result_v2.json"
BASE = HERE / "creature_stand_v2.json"
INPUTS = ("restoring_trajectory","restoring_selector","selector_confirmation")
COUNTS = (66,20,10)
BEND = [.04,-.08]*4


def read(p):
    return json.loads(p.read_bytes())


def check(p, expected):
    require(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==expected, "Reach input digest")


def radii(spec, episodes):
    bodies = spec["descriptors"]
    names = [v["morphology_id"] for v in bodies]
    require(len(names)==len(set(names))==3 and len(episodes)==24,"Stand population")
    table = {}
    for row in episodes:
        b,s,p = row["body_index"],row["start_index"],row["candidate_index"]
        key = (b,s,p)
        require(key not in table and row["body_id"]==names[b] and row["condition_index"]==0
                and row["roll_rad"]==spec["starts"][s]["roll_rad"] and row["steps"]==1200,
                "Stand identity")
        table[key] = row["violations"]==0 and row["terminal"]>=300
        require(table[key] is row["eligible"], "Stand result mismatch")
    require(set(table)=={(b,s,p) for b in range(3) for s in range(4) for p in range(2)},"Stand coverage")
    require([s["roll_rad"] for s in spec["starts"]]==[.18,-.18,.5,-.5],"Stand tilt order")
    result = {}
    for b,n in enumerate(names):
        hits = [spec["starts"][s]["roll_rad"] for s in (0,2) for p in (0,1)
                if table[b,s,p] and table[b,s+1,p]]
        require(hits,"Empty standing envelope")
        result[n]=max(hits)
    return result


def stream(lines, compact, size, steps):
    seen = [0]*size
    for line in lines:
        row = json.loads(line)
        i = row["cell"]
        require(type(i) is int and 0<=i<size,"Reach cell")
        if compact:
            require(row["outer_step"]*5==seen[i] and len(row["samples"])==5,"Reach compact order")
            values = row["samples"]
        else:
            require(row["step"]==seen[i]+1,"Reach full order")
            values = [row]
        for v in values:
            seen[i] += 1
            require(seen[i]<=steps, "Reach extra sample")
            yield i,seen[i],v
    require(seen==[steps]*size, "Reach incomplete sample stream")


def geometry(creature):
    spec = creature["compiled"]["morphology"]["morphology_spec"]
    feet = {creature["spec"]["geom_names"].index(v["body_id"]+"_geom") for v in spec["contact_sites"]}
    limits = [(v["lower_limit_rad"],v["upper_limit_rad"]) for v in spec["joints"]]
    height = creature["compiled"]["geometry"]["initial_torso_center_y_m"]
    require(len(feet)==4 and min(feet)>1 and len(limits)==8 and height>0, "Reach geometry")
    return feet,limits,height


class Screen:
    def __init__(self, geometry, radius, steps):
        self.feet,self.limits,self.height = geometry
        self.radius,self.steps = radius,steps
        self.calls=self.unsafe=self.dwell=self.longest=0
        self.peaks={"any":None,"boundary":None,"safe":None}
        self.first={}
        self.total=Counter()

    def add(self,k,v):
        q,vel = v["qpos"],v["qvel"]
        require(k==self.calls+1 and len(q)==15 and len(vel)==14
                and all(math.isfinite(x) for x in q+vel)
                and abs(sum(x*x for x in q[3:7])-1.)<=128*2**-23, "Reach pose or clock")
        self.calls=k
        up = 1.-2.*(q[4]**2+q[5]**2)
        speed = math.sqrt(sum(x*x for x in vel[3:6]))
        height = q[2]/self.height
        slack = min(min(a-lo,hi-a) for a,(lo,hi) in zip(q[7:],self.limits,strict=True))
        safe = slack>=0
        if not safe:
            self.unsafe+=1
            self.first.setdefault("crossing",k)
        pairs = [hit["geom"] for hit in v["contacts"]]
        require(all(len(p)==2 and p[0]!=p[1] for p in pairs), "Reach contact pair")
        support = self.feet & {max(p) for p in pairs if 0 in p}
        torso = any(1 in p for p in pairs)
        settled = height>=.75 and speed<=.5 and not torso and len(support)==4
        self.dwell = self.dwell+1 if settled and safe and up>=.95 else 0
        self.longest=max(self.longest,self.dwell)
        boundary = k%5==0 and k<self.steps
        intact = boundary and self.unsafe==0
        lean = up>=math.cos(self.radius)
        self.last=(up,height,speed)
        stages = {"loose_at_any_step":up>=math.cos(.50),"body_at_any_step":lean,
                  "boundary":boundary and lean,"primary":intact and lean,
                  "slow":intact and lean and speed<=.5,
                  "standing_contacts":intact and lean and settled,
                  "upright_sample":intact and settled and up>=.95}
        for label,ok in stages.items():
            if ok:
                self.first.setdefault(label,k)
                self.total[label]+=1
        for label,ok in (("any",True),("boundary",boundary),("safe",intact)):
            top=self.peaks[label]
            if ok and (top is None or up>top["up"]):
                angle=math.acos(max(-1.,min(1.,up)))
                self.peaks[label]=dict(step=k,up=up,lean_rad=angle,excess_over_body_radius_rad=angle-self.radius,
                    height_ratio=height,foot_ids=sorted(support),torso_contact=torso,
                    angular_speed_rad_s=speed,omega_rad_s=vel[3:6],
                    minimum_joint_margin_rad=slack,prior_or_current_crossing=self.unsafe>0,
                    maximum_joint_offset_rad=max(abs(x-y) for x,y in zip(q[7:],BEND,strict=True)),
                    maximum_joint_speed_rad_s=max(map(abs,vel[6:])),
                    linear_speed_m_s=math.sqrt(sum(x*x for x in vel[:3])))

    def finish(self,expected):
        require(self.calls==self.steps and self.steps>0,"Reach denominator")
        keys=("final_up_dot","final_height_ratio","final_angular_speed_rad_s")
        require(self.last==tuple(expected[k] for k in keys)
                and self.unsafe==expected["joint_limit_violation_steps"]
                and self.dwell==expected["terminal_upright_dwell_steps"]
                and self.longest==expected["longest_upright_dwell_steps"],"Reach metric mismatch")
        return dict(steps=self.steps,body_radius_rad=self.radius,unsafe=self.unsafe,dwell=self.dwell,longest=self.longest,
                    first=self.first,counts=dict(self.total),peaks=self.peaks)


def scan(closure, key, bodies, angles, expected, size, intervals):
    binding = closure["evidence"]["discovery" if key==INPUTS[0] else "study"]
    folder = ARCHIVE / binding["archive_relative_path"]
    require(folder.resolve().parent==ARCHIVE.resolve(), "Reach archive root")
    check(folder/"receipt.json",binding["owner_receipt"]["sha256"])
    receipt=read(folder/"receipt.json")
    require(receipt["source_commit"]==closure["source_commit"] and receipt["source_status"]==[]
            and receipt["source_runtime_unchanged"] and receipt["ok"] and receipt["physical_started"]
            and not receipt["synthetic"] and receipt["zero_world_gate_passed"], "Reach source or owner")
    arc=Archive(folder,receipt)
    require(len(arc.inventory)==len(receipt["artifacts"]), "Reach duplicate path")
    c=receipt["contract"]
    audit=arc.document("independent-audit.json")
    worker=arc.document("native/worker-result.json")
    require(audit==receipt["audit"] and worker==receipt["worker"] and worker["ok"]
            and audit["ok"] and not audit["synthetic"] and audit["reader_world_build_count"]==0
            and c["outer_steps"]==intervals and audit["gpu_worlds"]==size==len(c["cells"])==len(audit["metrics"])
            and worker["constructed_gpu_worlds"]==size, "Reach reader denominator")
    desc=c["righting_spec"]["descriptors"]
    meta=c["righting_metadata"]
    compact=key==INPUTS[0]
    require(c["capture_mode"]==("compact_v1" if compact else "full")
            and len(meta)==size==len({x["cell_id"] for x in meta}), "Reach identity")
    selected={i for i,m in enumerate(meta) if m["body_id"] in bodies}
    require(len(selected)==expected,"Reach matching bodies")
    for i in selected:
        m=meta[i]
        require(m["cell_id"]==c["cells"][i]["cell_id"] and m["condition_index"]==0
                and desc[m["body_index"]]==bodies[m["body_id"]]==c["cells"][i]["descriptor"]
                and c["cells"][i]["motor_effectiveness"]==[1.]*8, "Reach condition or descriptor drift")
    groups=audit["batches"]
    require(sorted(i for g in groups for i in g["cell_indices"])==list(range(size))
            and len({g["batch_id"] for g in groups})==len(groups), "Reach batch map")
    rows={}
    for g,w in zip(groups,worker["groups"],strict=True):
        ids=g["cell_indices"]
        require(ids==w["cell_indices"] and g["batch_id"]==w["batch_id"] and w["result"]["ok"],
                "Reach worker batch map")
        if not selected.intersection(ids):
            continue
        prefix="native/"+g["batch_id"]+"/"
        cells={}
        for local,i in enumerate(ids):
            if i in selected:
                obj=arc.document(prefix+f"cell_{local}/creature.json")
                binding0=receipt["preflight"]["bindings"][i]
                require(obj["descriptor"]==bodies[meta[i]["body_id"]] and binding0["cell_id"]==meta[i]["cell_id"]
                        and all(binding0[k]==v for k,v in obj["binding"].items()), "Reach compiled identity")
                cells[local]=Screen(geometry(obj),angles[meta[i]["body_id"]],5*intervals)
        stream_name=prefix+("compact.jsonl" if compact else "trace.jsonl")
        for local,k,sample in stream(arc.lines(stream_name),compact,len(ids),5*intervals):
            if local in cells:
                cells[local].add(k,sample)
        for local,screen in cells.items():
            i=ids[local]
            rows[i]=dict(meta[i],index=i,**screen.finish(audit["metrics"][i]))
    require(set(rows)==selected,"Reach selected count")
    return dict(study=key,source_commit=receipt["source_commit"],archive_relative_path=folder.name,
            owner_receipt=binding["owner_receipt"],capture_mode=c["capture_mode"],available_worlds=size,
            matched_worlds=len(rows),unmatched_geometry_worlds=size-len(rows),
            artifacts_verified=len(arc.verified),bytes_verified=sum(v["bytes"] for v in arc.verified.values()),
            episodes=[rows[i] for i in sorted(rows)])


def run():
    plan=read(PLAN)
    require(plan["evidence"]==list(INPUTS) and plan["expected_matching"]==list(COUNTS)
            and plan["matching_total"]==96 and plan["solver_samples"]==453600, "Reach plan scope")
    for entry in plan["inputs"]:
        check(ROOT/entry["path"],entry["sha256"])
    studies = [HERE/("creature_"+key+"_native_result_v1.json") for key in INPUTS]
    require([x["path"] for x in plan["inputs"]]==[f.relative_to(ROOT).as_posix() for f in [BASE,STAND,*studies]],
            "Reach source identity")
    spec=read(BASE)["righting_spec"]
    bodies={d["morphology_id"]:d for d in spec["descriptors"]}
    angles=radii(spec,read(STAND)["all_owners"]["main"]["episodes"])
    values=[scan(read(f),name,bodies,angles,n,s,t)
            for f,name,n,s,t in zip(studies,INPUTS,COUNTS,(528,80,70),(720,1440,1440),strict=True)]
    eps=[r for v in values for r in v["episodes"]]
    require(len(eps)==96 and sum(r["steps"] for r in eps)==453600, "Reach incomplete comparison")
    return dict(studies=values,radii=angles,steps=sum(r["steps"] for r in eps),
        matches=len(eps),primary=sum("primary" in r["first"] for r in eps),
        by_stage={k:sum(k in r["first"] for r in eps)
                  for k in ("loose_at_any_step","body_at_any_step","boundary","primary","slow","standing_contacts","upright_sample")})
