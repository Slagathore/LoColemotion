"""Fixed synthetic scheduling trial and monotonic stage accounting."""
import json
import math
import time

from creature_batch import require
from creature_gate_schedule import COMMON, TAGS, HERE, ROOT, evaluate, execute, pin
import creature_gate_schedule as prefix

PLAN=HERE/"creature_gate_schedule_v2.json"
RESULT=HERE/"creature_gate_schedule_result_v2.json"
STUDIES=("distal_loading_v1","wider_repeat_v1")
TESTS=("owner-intervals","test_creature_admission",14)
REQUIRED=("creature_admission.py","test_creature_admission.py",
          "creature_gate_schedule.py","test_creature_gate_schedule.py",
          "run_creature_native.py","creature_comparison.py","creature_native.py",
          "run_contact_sequence_native_v2.py","contained_stage_owner_v2.py","run_residual_native.py")
PHASES=("source","tests","runtime","prelaunch","worker","freshness","replay","assessment")


def dependencies(c):
    require(c.get("study") in STUDIES,"Unexpected scheduled study")
    return [PLAN,prefix.PLAN,HERE/"creature_admission.py",HERE/"test_creature_admission.py",
            HERE/"creature_gate_schedule.py",HERE/"test_creature_gate_schedule.py",
            *([RESULT] if c["admission"].get("width")==2 else [])]


def trial_id(tag):
    require(tag in TAGS,"Unregistered timing role")
    return "sdk2-development-admission-"+tag+"-v2"


def mode(c,plan,run,trial):
    require(c.get("study") in STUDIES and tuple(g[0] for g in plan[:12])==COMMON and
            prefix.TESTS in plan and TESTS in plan,"Admission outside registered checks")
    basis=json.loads(PLAN.read_bytes())
    require(basis["arms"]==list(TAGS) and basis["prospective_users"]==list(reversed(STUDIES)) and basis["max_synthetic_children"]==2 and
            basis["minimum_paired_gate_reduction"]==basis["minimum_paired_owner_reduction"]==.20,
            "Modified timing comparison")
    if trial is not None:
        require(trial in TAGS and run is False and c["study"]=="distal_loading_v1"
                and c["campaign_id"]=="creature_distal_loading_positive_reference_v1"
                and "sdk/discovery/"+c["campaign_id"]+".json"==basis["contract"]
                and c["distal_role"]=="positive_reference" and c["admission"]=={"width":1}
                and type(c["admission"]["width"]) is int,"Benchmark cannot run a world")
        return 1 if trial.startswith("a") else 2
    w=c["admission"]["width"]
    require(type(w) is int and w in (1,2),"Invalid admission width")
    if w==1:
        require(c["admission"]=={"width":1},"Serial trial has extra settings")
        return 1
    require(c["admission"]==dict(width=2,basis=pin(RESULT)),"Missing schedule proof")
    r=json.loads(RESULT.read_bytes())
    require(r["plan"]==pin(PLAN) and r["checks_complete"] is True and not r["unresolved_errors"]
            and r["controls"]==[list(k) for k in plan[:len(COMMON)]]
            and r["decision"]==evaluate(r["measurements"]) and r["decision"]["signal"] is True
            and r["eligible"] is True and r["world_build_count"]==r["solver_steps"]==0
            and not r["physical_acceptance_authority"] and not r["release_authority"],
            "Paired evidence required")
    for item in r["implementation"]:
        p=(ROOT/item["path"]).resolve(strict=True)
        require(p.is_relative_to(ROOT) and item==pin(p),"Scheduling source mismatch")
    names={v["path"] for v in r["implementation"]}
    require(names>={"sdk/discovery/"+n for n in REQUIRED} and len(names)==len(r["implementation"]),
            "Incomplete scheduling implementation")
    return 2


class Clock:
    """Record nonoverlapping intervals. A failed stage never receives a completion mark."""
    def __init__(self,started,run,receipt):
        require(type(run) is bool and "owner_offsets_s" not in receipt,"Invalid timing scope")
        self.start=started
        self.schedule=PHASES if run else PHASES[:4]
        self.ends={}
        receipt["owner_offsets_s"]=self.ends

    def mark(self,name):
        index=len(self.ends)
        require(index<len(self.schedule) and self.schedule[index]==name,"Incorrect timing sequence")
        now=time.monotonic()-self.start
        require(math.isfinite(now) and now>=max(self.ends.values(),default=0.),"Invalid elapsed time")
        self.ends[name]=now

    def complete(self):
        require(tuple(self.ends)==self.schedule,"Missing stage time")


def intervals(r):
    """Use only complete owners. Clock order is defined here even in sorted JSON."""
    require(r["ok"] is True and type(r["synthetic"]) is bool,"No timing credit for invalid attempt")
    seq=PHASES[:4] if r["synthetic"] else PHASES
    ends=r["owner_offsets_s"]
    require(set(ends)==set(seq),"Unexpected stage set")
    last=0.
    out={}
    for key in (*seq,"remaining"):
        end=r["wall_s"] if key=="remaining" else ends[key]
        require(type(end) in (int,float) and math.isfinite(end) and end>=last,"Invalid owner timing")
        out[key]=end-last
        last=end
    require(out["tests"]>0 and 0<r["gate_wall_s"]<=out["tests"]+1e-6 and
            math.isclose(math.fsum(out.values()),r["wall_s"],abs_tol=1e-6),"Owner gate clock disagreement")
    if not r["synthetic"]:
        require(out["worker"]>0 and out["replay"]>0 and 0<r["worker"]["wall_s"]<=out["worker"]+.05,
                "Worker scope exceeds enclosing clock")
    return out
