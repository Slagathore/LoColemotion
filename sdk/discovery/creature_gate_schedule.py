"""Bounded dispatch of synthetic zero-world gates within one locked owner."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import math
import hashlib
import json
from pathlib import Path

from creature_batch import require

# Retain the full stage and original process wrapper for every check.
# The containment fixtures intentionally kill descendants. Keep them alone.
EXCLUSIVE = frozenset(("stage-lifecycle", "containment", "packed-readback"))


def groups(plan):
    work = []
    for i,(name,_,_) in enumerate(plan):
        if name in EXCLUSIVE:
            if work:
                yield work
                work = []
            yield [i]
        else:
            work.append(i)
    if work:
        yield work


def dispatch(plan, run, counts, width):
    """Only the coordinator publishes completion. Never queue more than width."""
    require(type(width) is int and width in (1,2) and not counts and plan
            and len({n for n,_,_ in plan})==len(plan) and len({m for _,m,_ in plan})==len(plan)
            and all(type(k) is int and k>0 for _,_,k in plan), "Synthetic admission plan")
    if width == 1:
        for i,(name,_,count) in enumerate(plan):
            run(i)
            counts[name] = count
        return
    complete = set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        for chunk in groups(plan):
            pending, errors = {}, []
            todo = iter(chunk)
            while True:
                while len(pending) < 2 and not errors:
                    i = next(todo,None)
                    if i is None:
                        break
                    pending[pool.submit(run,i)] = i
                if not pending:
                    break
                done,_ = wait(pending,return_when=FIRST_COMPLETED)
                for item in done:
                    i = pending.pop(item)
                    try:
                        item.result()
                        complete.add(i)
                    except BaseException as error:
                        errors.append((i,error))
            # Preserve plan order even if the workers complete out of order.
            for i in chunk:
                name,_,count = plan[i]
                if i in complete:
                    counts[name] = count
            if errors:
                details = [(plan[i][0],type(e).__name__,str(e)) for i,e in sorted(errors)]
                raise RuntimeError("Synthetic admission failure " + str(details)) from errors[0][1]
    require(counts == {name:n for name,_,n in plan},"Incomplete dispatch")


def evaluate(rows):
    order = ("a1","b1","b2","a2")
    require(list(rows)==list(order), "Admission comparison order")
    first = rows["a1"]
    for tag,row in rows.items():
        require(row["width"]==(1 if tag[0]=="a" else 2)
                and row["complete"] is True and row["fingerprint"]==first["fingerprint"]
                and all(type(row[k]) in (float,int) and math.isfinite(row[k]) and row[k]>0
                        for k in ("owner","gate")) and row["gate"]<=row["owner"], "Admission fidelity")
    pairs = []
    for i in (1,2):
        a,b = rows["a"+str(i)],rows["b"+str(i)]
        pairs.append({k:1.-b[k]/a[k] for k in ("owner","gate")})
    passed = all(rows["b"+str(i)][k]<=.80*rows["a"+str(i)][k] for i in (1,2) for k in ("owner","gate"))
    return dict(signal=passed,paired_reductions=pairs,physical_acceptance_authority=False,release_authority=False)


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE/"creature_gate_schedule_v1.json"
RESULT = HERE/"creature_gate_schedule_result_v1.json"
STUDIES = ("stand_entry_v1","mass_files_v1","gait_schedule_v1")
TAGS = ("a1","b1","b2","a2")
COMMON = ("measurement","quadruped","portable","host-batch","graph-execution","motor-task","motor-route",
          "stage-lifecycle","containment","provider","creature-controller","creature-native")
TESTS = ("synthetic-schedule","test_creature_gate_schedule",11)


def pin(p):
    return dict(path=p.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def dependencies(c):
    if c.get("study") not in STUDIES:
        return []
    return [PLAN,HERE/"creature_gate_schedule.py",HERE/"test_creature_gate_schedule.py",
            *([RESULT] if c.get("admission",{}).get("width")==2 else [])]


def trial_id(tag):
    require(tag in TAGS,"Gate study role")
    return "sdk2-development-admission-"+tag+"-v1"


def mode(c, plan, run, trial):
    """A benchmark argument can never change access to the physical lane."""
    selected = c.get("study") in STUDIES
    if not selected:
        require(trial is None and "admission" not in c,"Schedule outside successor")
        return 1
    require(tuple(v[0] for v in plan[:len(COMMON)])==COMMON and TESTS in plan,
            "Changed common checks")
    basis = json.loads(PLAN.read_bytes())
    require(basis["arms"]==list(TAGS) and basis["minimum_paired_gate_reduction"]==.20
            and basis["minimum_paired_owner_reduction"]==.20 and basis["max_synthetic_children"]==2,
            "Changed scheduling rule")
    if trial is not None:
        require(trial in TAGS and not run and c["study"]=="stand_entry_v1" and c["entry_role"]=="inward"
                and c["campaign_id"]=="creature_stand_entry_inward_v1"
                and c["admission"]=={"width":1}, "Synthetic trial identity or launch")
        return 1 if trial.startswith("a") else 2
    w=c["admission"]["width"]
    require(type(w) is int and w in (1,2),"Admission width")
    if w==1:
        require(c["admission"]=={"width":1},"Unexpected evidence on serial owner")
        return w
    require(c["admission"]==dict(width=2,basis=pin(RESULT)),"Missing paired evidence")
    prior=json.loads(RESULT.read_bytes())
    require(prior["plan"]==pin(PLAN) and prior["controls"]==[list(q) for q in plan[:len(COMMON)]]
            and prior["checks_complete"] is True and prior["unresolved_errors"]==[]
            and prior["eligible"] is True and prior["decision"]==evaluate(prior["measurements"])
            and prior["decision"]["signal"] and not prior["physical_acceptance_authority"],
            "Paired schedule unproved")
    for item in prior["implementation"]:
        p=(ROOT/item["path"]).resolve(strict=True)
        require(p.is_relative_to(ROOT) and item==pin(p),"Stale gate code")
    require({q["path"] for q in prior["implementation"]} >= {"sdk/discovery/"+s for s in
             ("creature_gate_schedule.py","test_creature_gate_schedule.py","run_creature_native.py",
              "creature_native.py","run_contact_sequence_native_v2.py","contained_stage_owner_v2.py",
              "run_residual_native.py")}, "Incomplete gate code binding")
    return w


def execute(plan, run, counts, width):
    prefix=len(COMMON)
    require(tuple(v[0] for v in plan[:prefix])==COMMON,"Common safety gate order")
    dispatch(plan[:prefix],run,counts,width)
    for i in range(prefix,len(plan)):
        key,_,n=plan[i]
        run(i)
        counts[key]=n
    require(counts=={n:k for n,_,k in plan}, "Incomplete serial tail")
