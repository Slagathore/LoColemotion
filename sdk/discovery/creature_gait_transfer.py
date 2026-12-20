"""Remeasure the first panel's two weak elites and their children on each task."""
import hashlib
import json
import struct
from pathlib import Path

import creature_gait_schedule as source
from creature_gait_schedule import HERE, read, action, archive, population
from creature_batch import require

ROUTE="creature_gait_transfer_route_v1.json"
MAIN="creature_gait_transfer_v1.json"
PREVIOUS="creature_gait_schedule_native_result_v1.json"
PLAN="creature_gait_transfer_design_v1.json"
WIDTH=2
GATES=source.GATES+[("gait-transfer","test_creature_gait_transfer",18),
                    ("gait-pairing","test_creature_gait_pairing",14)]


def dependencies():
    return source.dependencies()+[HERE/n for n in (ROUTE,MAIN,PREVIOUS,PLAN,
        "creature_gait_transfer.py","creature_gait_pairing.py",
        "test_creature_gait_transfer.py","test_creature_gait_pairing.py")]


def donors(previous):
    require(previous["status"]=="completed_finite_development_comparison"
            and previous["verified_all_declared_roles"] and previous["cost"]["worlds"]==128
            and previous["input_prefix"]["reconstruction"]["earlier_right"]
            and previous["entry_diagnosis"]["reconstruction"]["priority_on_stall"]=="load",
            "Missing support diagnosis")
    data=previous["all_owners"]["main"]
    table=data["evidence"]["map"]
    require(len(table["dispositions"])==60 and len(data["episodes"])==120
            and table["eligible_pairs"]==37 and table["occupied_bins"]==8,
            "Original gait population")
    selections={}
    for arm in archive.ARMS:
        options=[r for r in table["dispositions"] if r["arm"]==arm and r["kept"] and r["condition"]==1]
        require(len(options)==1 and options[0]["body"]==19 and options[0]["both_pass"]
                and options[0]["measured_bin"]=="13_0","Unverified donor")
        name=archive.choice(table,19,arm)
        require(name==options[0]["profile_id"] and sum(
            q["both_pass"] for q in table["dispositions"]
            if q["body"]==19 and q["arm"]==arm and q["profile_id"]==name)==2,"Ineligible donor")
        selections[arm]=name
    require(selections=={"coefficient":"coeff_2","scheduler":"wave_0"},"Wrong donor programs")
    return selections


def proposals(spec,selection):
    opts={x["id"]:x for _,x in source.profiles(spec)}
    coeff=opts[selection["coefficient"]]
    wave=opts[selection["scheduler"]]
    # This changes a correction coefficient. The controller still uses the
    # original host to enforce its 0.25 absolute cap and 0.02 per-step slew.
    values=coeff["ordered_coefficients"][:]
    values[4]-=.25
    unload=action.base.profile(dict(coeff,id="coeff_unload",ordered_coefficients=values))
    delay=action.candidate(dict(wave,id="wave_delay",schedule=dict(wave["schedule"],front_lag_steps=102)))
    return [("fixed27",opts["joint_population_27"]),("repeat",opts["joint_population_27"]),
            ("baseline",opts["baseline"]),("coefficient",coeff),("scheduler",wave),
            ("coefficient",unload),("scheduler",delay)]


def panel(route):
    spec=read(source.SOURCE)["population_spec"]
    opts=proposals(spec,donors(read(PREVIOUS)))
    cells=[];speeds=[];names=[]
    for b in ([2] if route else [2,4,19]):
        for c in ([1] if route else [0,1]):
            condition=spec["conditions"][c]
            # Both copies of 27 have identical starts, power and local slot.
            # Reverse the two search families across powers and bodies.
            order=[0,1,2,3,4] if route else ([0,1,2,3,4,5,6] if (b+c)%2 else [0,1,2,4,3,6,5])
            for k in order:
                arm,profile=opts[k]
                for t in ([0,1] if (b+c)%2 else [1,0]):
                    ident=f"transfer_{b}_{c}_{k}_{t}"
                    cells.append(dict(cell_id=ident,descriptor=spec["descriptors"][b],profile=profile,
                                      motor_effectiveness=condition["motor_effectiveness"]))
                    speeds.append((-.0045,.0045)[t])
                    names.append(dict(cell_id=ident,body=b,condition=c,start=t,arm=arm,profile_id=profile["id"]))
    return cells,speeds,names


def capacity(x):
    report=x["reconstruction"]
    require(x["controls"]==8 and report["matched"] and report["verified"]==120 and report["width"]==WIDTH,
            "Unverified file count")
    m=report["maxima"]
    for n in (1,2,4):
        limit=dict(controller=(m["controller"]+2048)*1440*n,readback=(m["readback"]+2048)*1440,
                   timing=(m["timing"]+256)*1440,trace=(m["trace"]+256)*7200*n)
        peak=max(limit.values())
        require(x["projection"][str(n)]==dict(streams=limit,peak=peak,accept=n<=WIDTH)
                and (peak*100<=96*2**28)==(n<=WIDTH),"Transfer capacity exceeded")


def validate(c):
    route=c["mode"]=="route_ghost"
    cells,speeds,_=panel(route)
    plan=read(PLAN)
    previous=read(PREVIOUS)
    capacity(previous["storage"])
    require(c["predecessor"]["sha256"]==hashlib.sha256((HERE/PREVIOUS).read_bytes()).hexdigest()
            and c["study"]=="gait_transfer_v1" and c["campaign_id"]+".json"==(ROUTE if route else MAIN)
            and c["gait_transfer"]==plan and plan["choice"]==donors(previous)
            and plan["outer_steps"]==1440 and plan["study_episodes"]==84 and plan["main_batches"]==42
            and plan["maximum_worlds_per_batch"]==WIDTH and plan["measurement"]==archive.MEASUREMENT
            and plan["starts_m_s"]==[-.0045,.0045] and plan["seed"]==c["seed"]==1061227
            and plan["conditions"]==read(source.SOURCE)["population_spec"]["conditions"]
            and c["readback"]["reference_check"] is route and c["outer_steps"]==(18 if route else 1440)
            and c["maximum_worlds_per_batch"]==WIDTH and c["maximum_trace_bytes_per_stream"]==2**28
            and c["capture_mode"]=="full" and c["selection"]==population.DEFAULT_SELECTION
            and c["cells"]==cells and c["initial_lateral_velocities_m_s"]==speeds
            and len(cells)==(10 if route else 84)
            and not any(k in c for k in ("confirmation_spec","righting_spec","population_spec","response_probe",
                        "response_search","mass_rule","compact_capture","gait_design","admission")),
            "Changed gait transfer design")


def same_inputs(x,y):
    for key in ("before_qpos","before_qvel","ctrl"):
        require(len(x[key])==len(y[key]) and all(struct.pack("<f",a)==struct.pack("<f",b)
                for a,b in zip(x[key],y[key],strict=True)),"Unequal repeat input")


def coverage(folder,c,a):
    require(c["mode"]=="route_ghost" and a["ok"] and not a["synthetic"]
            and a["gpu_worlds"]==10 and a["controller_rows_replayed"]==180
            and a["native_rows_verified"]==900 and a["reader_world_build_count"]==0
            and a["readback"]["reference_observations_checked"]==180
            and len(a["metrics"])==10 and [b["cell_indices"] for b in a["batches"]]==
            [list(range(k,k+WIDTH)) for k in range(0,10,WIDTH)],"Incomplete transfer route")
    cells,speeds,names=panel(True)
    applied=set();counts=[0]*10;limited=set();absent=set()
    previous=[[0.]*8 for _ in cells]
    first={};models={}
    for batch in a["batches"]:
        path=folder/"native"/batch["batch_id"]
        if batch["cell_indices"][0]<4:
            for slot,i in enumerate(batch["cell_indices"]):
                m=json.loads((path/f"cell_{slot}/creature.json").read_bytes())
                models[i]=[m[k] for k in ("descriptor","compiled","model_xml","spec")]
            with (path/"trace.jsonl").open("rb") as traces:
                for line in traces:
                    z=json.loads(line)
                    if z["step"]==1:first[batch["cell_indices"][z["cell"]]]=z
        with (path/"controller.jsonl").open("rb") as stream:
            for line in stream:
                row=json.loads(line)
                i=batch["cell_indices"][row["cell"]]
                require(counts[i]==row["outer_step"] and row["binding"]["cell_id"]==names[i]["cell_id"]
                        and row["binding"]["candidate_id"]==names[i]["profile_id"],"Gait route row identity")
                if not counts[i]:
                    require(abs(row["native_observation"]["qvel"][1]-speeds[i])<1e-8,
                            "Gait lateral initialization")
                counts[i]+=1
                resolved=row["resolution"]
                reply=row["resolution_request"]["provider_response"]
                arm=names[i]["arm"]
                if arm=="baseline":
                    require(reply is None,"Absent route provider")
                    if resolved["fallback_reason"]=="provider_absent":
                        absent.add(i)
                else:
                    require(reply["provenance"]["provider_id"]==(action.PROVIDER if arm=="scheduler"
                            else action.base.PROVIDER_ID),"Gait provider path")
                current=[r["applied_correction_rad_s"] for r in resolved["ordered_commands"]]
                require(len(current)==8 and all(abs(x)<=.25 for x in current),"Gait correction limits")
                if resolved["fallback_reason"]=="none":
                    for old,x in zip(previous[i],current,strict=True):
                        require(abs(x-old)<=.02000000000001,"Gait resolution slew")
                        if abs(x-old)>=.01999999999:
                            limited.add(i)
                    if any(current):
                        applied.add(i)
                else:
                    require(not any(current),"Gait fallback command")
                previous[i]=current
    for i in (0,1):
        require(models[i]==models[i+2] and first[i]["cell"]==first[i+2]["cell"]==i,"Route model drift")
        same_inputs(first[i],first[i+2])
    require(counts==[18]*10 and absent=={4,5} and applied==set(range(10))-absent
            and {8,9}<=limited,"Route did not exercise transfer arms")
    return dict(complete=True,worlds=10,controller_rows=sum(counts),fallback_cells=sorted(absent),
                active_cells=sorted(applied),slew_limited_cells=sorted(limited),matched_initial=2,
                physical_acceptance_authority=False,selection_benefit_established=False)
