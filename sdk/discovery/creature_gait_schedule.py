"""Full-capture route and exposed first generation of the gait comparison."""
import json
from pathlib import Path

import creature_gait_action as action
import creature_gait_map as archive
import creature_population as population
from creature_batch import require

HERE=Path(__file__).resolve().parent
ROUTE="creature_gait_schedule_route_v1.json"
MAIN="creature_gait_schedule_v1.json"
PLAN="creature_gait_design_v1.json"
SOURCE="creature_breadth_v1.json"
CAPACITY="creature_gait_capture_budget_v1.json"
WIDTH=4
GATES=[("gait-action","test_creature_gait_action",11),
       ("gait-map","test_creature_gait_map",14),
       ("gait-coverage","test_creature_gait_schedule",12)]
# Four changes in cadence, stance, fore/hind delay and clearance, applied
# as isolated changes first. Signs and magnitudes are fixed before running.
WAVES=((348,72,90,1835),(360,60,90,1835),(360,72,76,1835),(360,72,90,1585))
# Equal count of coefficient-only trials. Contrast front and rear, left
# and right hip/knee groupings while preserving the original profile bounds.
PERTURB=((1,1,1,1,-1,-1,-1,-1),(-1,-1,-1,-1,1,1,1,1),
         (1,-1,0,0,1,-1,0,0),(-1,1,0,0,-1,1,0,0))


def read(f):
    return json.loads((HERE/f).read_bytes())


def dependencies():
    return [HERE/f for f in (ROUTE,MAIN,PLAN,CAPACITY,SOURCE,"creature_confirmation_native_result_v1.json",
        "creature_gait_schedule.py","creature_gait_action.py","creature_gait_map.py",
        "test_creature_gait_schedule.py","test_creature_gait_action.py","test_creature_gait_map.py")]


def profiles(spec):
    absent,=[v for v in spec["profiles"] if v["factor"] is None]
    seed,=[v for v in spec["profiles"] if v["id"]=="joint_population_27"]
    values=[("baseline",absent),("fixed27",seed)]
    for i,(direction,params) in enumerate(zip(PERTURB,WAVES,strict=True)):
        coeff=[min(.25,max(-.25,k+.125*sign)) for k,sign in zip(seed["ordered_coefficients"],direction,strict=True)]
        values.append(("coefficient",action.base.profile(dict(seed,id="coeff_"+str(i),ordered_coefficients=coeff))))
        values.append(("scheduler",action.candidate(dict(seed,id="wave_"+str(i),
                       schedule=dict(zip(action.PARAMETERS,params,strict=True))))))
    require(len({str((v["factor"],v["ordered_coefficients"],v.get("schedule"))) for _,v in values})==10,
            "Duplicated gait proposal")
    return values


def panel(route):
    spec=read(SOURCE)["population_spec"]
    opts=profiles(spec)
    cells=[];speed=[];expected=[]
    for b in ([2] if route else [2,4,19]):
        descriptor=spec["descriptors"][b]
        # Counterbalance the order of the two starts within a pair.
        for k,(arm,profile) in enumerate(opts):
            if route and k>3:
                continue
            for c,condition in enumerate(spec["conditions"]):
                if route and c!=k%2:
                    continue
                for t in ([0,1] if (b+c+k)%2==0 else [1,0]):
                    ident=f"gait_{b}_{k}_{c}_{t}"
                    cells.append(dict(cell_id=ident,descriptor=descriptor,profile=profile,
                                      motor_effectiveness=condition["motor_effectiveness"]))
                    speed.append((-.0035,.0035)[t])
                    expected.append(dict(cell_id=ident,body=b,condition=c,start=t,arm=arm,profile_id=profile["id"]))
    return cells,speed,expected


def check_budget(report,plan):
    d=report["projection"]
    require(report["verified_streams"]==257 and report["status"]=="bounded_forecast_only"
            and report["declaration"]["maximum_bytes"]==268435456
            and report["declaration"]["alternatives"]==[2,4]
            and report["declaration"]["margin_percent"]==4
            and plan["maximum_worlds_per_batch"]==WIDTH==d["width"]
            and WIDTH*plan["main_batches"]==120, "Gait capacity declaration")
    accepted=[]
    for n in (2,4):
        s=d["options"][str(n)]
        largest=report["maximum_measured_bytes"]
        bound={"controller":(largest["controller"]+2048)*768*n,
               "trace":(largest["trace"]+256)*3840*n,
               "readback":(largest["readback"]+2048)*384*n,
               "timing":(largest["timing"]+256)*768}
        valid=max(bound.values())*100<=268435456*96
        require(bound==s["per_stream"] and s["peak"]==max(bound.values())
                and s["accept"] is valid and s["controller_rows"]==92160
                and s["batches"]*n==120 and s["batch_intervals"]*n==92160, "Unverified capture margin")
        if valid:
            accepted.append(n)
    require(accepted and max(accepted)==WIDTH, "Unsupported capture grouping")


def validate(c):
    route=c["mode"]=="route_ghost"
    cells,speed,_=panel(route)
    plan=read(PLAN)
    check_budget(read(CAPACITY),plan)
    require(c["study"]=="gait_schedule_v1" and c["campaign_id"]+".json"==(ROUTE if route else MAIN)
            and c["seed"]==1061201 and c["readback"]["reference_check"] is route
            and c["outer_steps"]==(18 if route else 768)
            and c["maximum_worlds_per_batch"]==WIDTH and c["maximum_trace_bytes_per_stream"]==268435456
            and c["capture_mode"]=="full" and c["selection"]==population.DEFAULT_SELECTION
            and c["cells"]==cells and c["initial_lateral_velocities_m_s"]==speed
            and len(cells)==(8 if route else 120) and c["gait_design"]==plan
            and plan["study_episodes"]==120 and plan["outer_steps"]==768
            and plan["measurement"]==archive.MEASUREMENT
            and not any(k in c for k in ("confirmation_spec","righting_spec","population_spec",
                       "response_probe","response_search","mass_rule","compact_capture")),
            "Changed gait design, powers or controls")


def coverage(folder,c,a):
    require(c["mode"]=="route_ghost" and a["ok"] and not a["synthetic"]
            and a["gpu_worlds"]==8 and a["controller_rows_replayed"]==144
            and a["native_rows_verified"]==720 and a["reader_world_build_count"]==0
            and a["readback"]["reference_observations_checked"]==144
            and len(a["metrics"])==8 and [b["cell_indices"] for b in a["batches"]]==
                 [list(range(j,j+WIDTH)) for j in range(0,8,WIDTH)], "Incomplete gait route")
    cells,speeds,names=panel(True)
    applied=set();counts=[0]*8;limited=set();absent=set()
    previous=[[0.]*8 for _ in cells]
    for batch in a["batches"]:
        with (folder/"native"/batch["batch_id"]/"controller.jsonl").open("rb") as stream:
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
    require(counts==[18]*8 and absent=={0,1} and applied==set(range(2,8))
            and {6,7}<=limited, "Gait path coverage or clamp exercise")
    return dict(complete=True,worlds=8,controller_rows=sum(counts),fallback_cells=sorted(absent),
                active_cells=sorted(applied),slew_limited_cells=sorted(limited),
                physical_acceptance_authority=False,selection_benefit_established=False)
