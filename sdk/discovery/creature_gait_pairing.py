"""Paired full-window scores for the two previously selected gait programs.

Keep duplicate references outside the map. They still have full veto power
over a development lead, including any loss of a previously passing pair.
"""
from collections import Counter
from statistics import mean, median

import creature_gait_map as archive
from creature_batch import require

BODIES=(2,4,19)
PROGRAMS=("baseline","fixed27","repeat","coeff_2","wave_0","coeff_unload","wave_delay")
FAMILIES=("baseline","fixed27","repeat","coefficient","scheduler","coefficient","scheduler")


def label(r):
    return r["arm"] if r["arm"] in PROGRAMS[:3] else r["profile_id"]


def stance(window):
    """A fixed clock window independent of failure or contact times."""
    require(len(window)==180 and all(r["step"]==361+i for i,r in enumerate(window)),"Gait load window")
    events=[]
    for v in window:
        feet={max(c["geom"]) for c in v["contacts"] if 0 in c["geom"]}
        events.append((not bool({5,9}&feet),bool(v["on_force_cap"][4]),v["ctrl"][4]*v["qvel"][10]<0,3 in feet))
    absent,capped,reversed_rate,left_front=zip(*events)
    return dict(absent=sum(absent),cap=sum(capped),opposing=sum(reversed_rate),
                triple=sum(a and b and c for a,b,c,_ in events),left_front=sum(left_front),
                right=sum(not a for a in absent),first_return=next(
                    (361+i for i in range(1,len(absent)) if absent[i-1] and not absent[i]),None))


def grade(rows,expected):
    require(len(rows)==len(expected)==84 and len({x["cell_id"] for x in rows})==84,"Transfer population")
    units={}
    for r,binding in zip(rows,expected,strict=True):
        key=(r["body"],r["condition"],label(r),r["start"])
        require(all(r[k]==v for k,v in binding.items()) and key not in units
                and key[0] in BODIES and key[1] in (0,1) and type(key[3]) is int and key[3] in (0,1)
                and key[2] in PROGRAMS and r["arm"]==FAMILIES[PROGRAMS.index(key[2])]
                and r["profile_id"]==("joint_population_27" if key[2] in ("fixed27","repeat") else key[2])
                and r["eligible"] is (not r["failure_codes"]),"Changed program or sign")
        units[key]=r
    # A repeated control has the original profile identifier. Never allow it
    # into an archive under a new identifier or use it to replace a failure.
    original=[v for v in rows if v["arm"]!="repeat"]
    table=archive.archive(original,[v for v in expected if v["arm"]!="repeat"])
    pairs={(b,p,n):all(units[b,p,n,t]["eligible"] for t in (0,1))
           for b in BODIES for p in (0,1) for n in PROGRAMS}
    passing={n:[[b for b in BODIES if pairs[b,p,n]] for p in (0,1)] for n in PROGRAMS}
    leads={n:[b for b in (2,4) if all(pairs[b,p,n] for p in (0,1))
              and not any(pairs[b,1,a] for a in PROGRAMS[:3])] for n in PROGRAMS[3:]}
    priority={}
    for child,parent in zip(PROGRAMS[5:],PROGRAMS[3:5],strict=True):
        priority[child]=[b for b in (2,4) if all(
            units[b,1,child,t]["load"][k]<units[b,1,parent,t]["load"][k]
            for t in (0,1) for k in ("absent","cap")) and all(
            units[b,p,child,t]["eligible"] or not units[b,p,parent,t]["eligible"]
            for p in (0,1) for t in (0,1))]
    def compare(n,a,p):
        common=[b for b in BODIES if pairs[b,p,n] and pairs[b,p,a]]
        record=dict(bodies=common,starts=2*len(common),
            lost=[b for b in BODIES if not pairs[b,p,n] and pairs[b,p,a]],
            gained=[b for b in BODIES if pairs[b,p,n] and not pairs[b,p,a]])
        for metric,key in (("velocity_error_m_s","full"),("steady_error_m_s","steady")):
            v=[(units[b,p,n,t][metric],units[b,p,a,t][metric]) for b in common for t in (0,1)]
            record[key]=None if not v else {k:[mean(vals),median(vals)] for k,vals in (
                ("first",[x for x,y in v]),("reference",[y for x,y in v]),("paired",[x-y for x,y in v]))}
        return record
    tasks=[("wave_0",a) for a in ("fixed27","repeat","coeff_2")]+[
        ("coeff_unload","coeff_2"),("wave_delay","wave_0"),("repeat","fixed27")]
    tracking={n+"_minus_"+a:[compare(n,a,p) for p in (0,1)] for n,a in tasks}
    signal=all(z["starts"] and not z["lost"] and all(z[k]["first"][0]<z[k]["reference"][0]
             for k in ("full","steady")) for a in ("fixed27","repeat") for z in tracking["wave_0_minus_"+a])
    return dict(map=table,passing=passing,leads=leads,selected={n:leads[n] for n in PROGRAMS[3:5]},
        missed_by_parent={c:sorted(set(leads[c])-set(leads[p])) for c,p in tasks[3:5]},
        load_priority=priority,mean_then_median=tracking,tracking_signal=signal,
        events=dict(Counter(k for r in rows for k in r["failure_codes"])),
        eligible=sum(r["eligible"] for r in rows),passing_pairs=sum(pairs.values()),
        selection_benefit_proven=False,qualification=False)
