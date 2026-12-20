"""Measured two-start behavior archive for bounded development comparisons.

A proposal occupies a bin only after both starts pass on the target body.
A neighbor can supply a proposal, never a score. No history is fitted.
"""
import collections
import math
import statistics

from creature_batch import require

# Preserve contact count at the native stage. A stable touchdown needs
# three preceding off samples followed by three on samples (5 ms each).
# The order here is canonical, front left, front right, rear left, rear right.
MEASUREMENT = dict(solver_hz=600, warmup_steps=1200, stable_run_steps=3,
                   stance_bins_per_unit=20, lag_bin_steps=60,
                   support_lag="absolute nearest same-side rear touchdown per front touchdown",
                   missing_lag="no_pair", ignore_startup_for_eligibility=False)
ARMS = ("coefficient","scheduler")
CONTROLS = ("baseline","fixed27")


def behavior(masks):
    require(isinstance(masks,list) and len(masks)>1205 and
            all(type(v) is int and 0<=v<=15 for v in masks),"Measured support mask")
    duty=[0]*4
    strikes=[[] for _ in range(4)]
    # Only accept touchdown windows contained in the measured window.
    active=masks[1200:]
    histogram=[0]*16
    for step,value in enumerate(active):
        histogram[value]+=1
        for index in range(4):
            bit=1<<index
            if not value & bit:
                continue
            duty[index]+=1
            if (3<=step<len(active)-2 and
                    all(not active[i]&bit for i in range(step-3,step)) and
                    all(active[i]&bit for i in (step+1,step+2))):
                strikes[index].append(step+1201)
    lag=[min(abs(h-f) for h in strikes[side+2])
         for side in (0,1) if strikes[side+2] for f in strikes[side]]
    return dict(measured_samples=len(active),stance_steps=duty,stance_fraction=sum(duty)/(4*len(active)),
                contact_mask_counts=histogram,touchdown_steps=strikes,paired_landings=len(lag),
                lag_steps=statistics.median(lag) if lag else None)


def bin_key(left,right):
    for row in (left,right):
        n=row["measured_samples"]
        duty=row["stance_steps"]
        lag=row["lag_steps"]
        require(type(n) is int and n>=6 and len(duty)==4 and
                all(type(i) is int and 0<=i<=n for i in duty) and
                row["stance_fraction"]==sum(duty)/(4*n) and
                ((lag is None and row["paired_landings"]==0) or
                 (type(lag) in (int,float) and 0<=lag<n and row["paired_landings"]>0)),
                "Measured descriptor bounds")
    require(left["measured_samples"]==right["measured_samples"],"Mismatched horizons")
    # Each start counts once. A missing lag gets its own explicit bin.
    stance=(sum(left["stance_steps"])+sum(right["stance_steps"]))*20//(8*left["measured_samples"])
    lags=[r["lag_steps"] for r in (left,right)]
    phase="no_pair" if None in lags else str(int(sum(lags)//120))
    return str(min(19,stance))+"_"+phase


def quality(pair):
    require(len(pair)==2 and all(v["eligible"] is True for v in pair),"Ineligible archive pair")
    errors=[r["velocity_error_m_s"] for r in pair]
    steady=[r["steady_error_m_s"] for r in pair]
    require(all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in errors+steady),
            "Invalid tracking score")
    return [max(errors),sum(errors)/2.,max(steady)]


def archive(rows,expected):
    """Reconstruct all paired dispositions before reducing any of the bins."""
    require(len(expected)==len(rows)>0 and len({t["cell_id"] for t in expected})==len(rows),
            "Gait episode population")
    groups=collections.defaultdict(dict)
    for x,binding in zip(rows,expected,strict=True):
        require(all(x[k]==v for k,v in binding.items()) and x["arm"] in ARMS+CONTROLS
                and x["condition"] in (0,1) and type(x["start"]) is int and x["start"] in (0,1)
                and type(x["eligible"]) is bool and x["eligible"]== (not x["failure_codes"]),
                "Crossed gait identity or disposition")
        if not x["eligible"]:
            require(x["velocity_error_m_s"] is None,"Scoring failed gait")
        key=(x["body"],x["condition"],x["arm"],x["profile_id"])
        require(x["start"] not in groups[key],"Gait duplicated start")
        groups[key][x["start"]]=x
    decisions=[]
    elites={}
    for (body,condition,arm,profile),cases in sorted(groups.items()):
        require(set(cases)=={0,1},"Gait missing start")
        pair=[cases[i] for i in range(2)]
        slot=bin_key(*(t["behavior"] for t in pair))
        ok=all(t["eligible"] for t in pair)
        result=dict(body=body,condition=condition,arm=arm,profile_id=profile,
                    cell_ids=[t["cell_id"] for t in pair],both_pass=ok,measured_bin=slot,
                    quality=quality(pair) if ok else None,kept=False)
        decisions.append(result)
        if not ok or arm in CONTROLS:
            continue
        index=(body,condition,arm,slot)
        previous=elites.get(index)
        if previous is None or (result["quality"],profile)<(previous["quality"],previous["profile_id"]):
            elites[index]=result
    for record in elites.values():
        record["kept"]=True
    return dict(dispositions=decisions,eligible_pairs=sum(r["both_pass"] for r in decisions),
                occupied_bins=len(elites),profiles_per_bin=1,training_data_authority=False,
                selection_benefit_established=False,physical_acceptance_authority=False)


def choice(table,body,arm):
    """Preselect one profile for both conditions. Never use fresh evaluation data."""
    require(arm in ARMS,"Unknown archive arm")
    pairs={(r["profile_id"],r["condition"]):r for r in table["dispositions"]
           if r["body"]==body and r["arm"]==arm}
    # A nominal loss disqualifies. Among behaviors retained in either map,
    # prefer weak coverage then tracking, with fixed predeclared tie breaks.
    ranking=[]
    for name in sorted({p for p,_ in pairs}):
        require(all((name,c) in pairs for c in (0,1)),"Missing condition")
        nominal,weak=(pairs[name,i] for i in (0,1))
        if not nominal["both_pass"] or not (nominal["kept"] or weak["kept"]):
            continue
        ranking.append((int(not weak["both_pass"]),weak["quality"] or [],nominal["quality"],name))
    return min(ranking)[-1] if ranking else "joint_population_27"


def screen(table,bodies):
    """Separate existence in this archive from the choice's later outcome."""
    slots=table["dispositions"]
    seen=set()
    by_body=[]
    for b in bodies:
        per_arm={}
        for arm in CONTROLS+ARMS:
            values={q:{} for q in (0,1)}
            for v in slots:
                if v["body"]!=b or v["arm"]!=arm:
                    continue
                key=(b,arm,v["condition"],v["profile_id"])
                require(key not in seen,"Duplicate walking comparison")
                seen.add(key)
                values[v["condition"]][v["profile_id"]]=v["both_pass"]
            nominal,weak=values[0],values[1]
            require(nominal.keys()==weak.keys() and len(nominal)==(1 if arm in CONTROLS else 4),
                    "Missing gait arm or condition")
            joined=sorted(n for n in nominal if nominal[n] and weak[n])
            per_arm[arm]=dict(both_condition_profiles=joined,
                nominal_pairs=sum(nominal.values()),weak_pairs=sum(weak.values()),
                proposal=choice(table,b,arm) if arm in ARMS else next(iter(nominal)))
        sched,coeff,control=(bool(per_arm[k]["both_condition_profiles"]) for k in ("scheduler","coefficient","fixed27"))
        by_body.append(dict(body=b,profiles=per_arm,
            scheduler_only_over_fixed_and_coefficients=sched and not (coeff or control),
            coefficient_only_over_fixed_and_scheduler=coeff and not (sched or control)))
    require(len(seen)==len(slots) and len(set(bodies))==len(bodies),"Body population drift")
    return dict(results=by_body,
        exposed_scheduler_leads=[v["body"] for v in by_body if v["body"] in (2,4) and v["scheduler_only_over_fixed_and_coefficients"]],
        exposed_coefficient_leads=[v["body"] for v in by_body if v["body"] in (2,4) and v["coefficient_only_over_fixed_and_scheduler"]],
        selected_benefit_proven=False,selection_measurement_requires_fresh_episodes=True)
