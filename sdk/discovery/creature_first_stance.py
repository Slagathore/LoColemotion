"""Test two matched pairs of early signed velocity corrections on exposed starts."""
import copy
import hashlib
import json

import creature_gait_transfer as parent
from creature_gait_schedule import HERE, action, archive, population, read
from creature_batch import require

ROUTE="creature_first_stance_route_v1.json"
MAIN="creature_first_stance_v1.json"
PREVIOUS="creature_gait_transfer_native_result_v1.json"
PLAN="creature_first_stance_design_v1.json"
WIDTH=4
GATES=parent.GATES+[("stance-pulse","test_creature_first_stance",24)]

PROVIDER="creature_stance_pulse"
VERSION="untrained_stance_pulse_v1"
KIND="bounded_creature_stance_pulse_v1"
CHANNELS={"diagonal":[0,6],"swing":[5]}
PROFILES=("fixed27","repeat","baseline","diagonal_minus","diagonal_plus","swing_minus","swing_plus")


def dependencies():
    return parent.dependencies()+[HERE/n for n in (ROUTE,MAIN,PLAN,PREVIOUS,
        "creature_first_stance.py","test_creature_first_stance.py")]


def candidate(value):
    require(isinstance(value,dict) and "pulse" in value,"Missing pulse")
    raw={k:v for k,v in value.items() if k!="pulse"}
    base=action.base.profile(raw)
    spec=value["pulse"]
    require(base["factor"]==0 and base["id"] in PROFILES[3:],"Stance identity")
    shape,sign=base["id"].split("_")
    require(isinstance(spec,dict) and spec==dict(channel=shape,polarity=-1 if sign=="minus" else 1,stop=60)
            and type(spec["polarity"]) is int and type(spec["stop"]) is int,"Stance pulse fields")
    return dict(base,pulse=copy.deepcopy(spec))


def proposal(core,request,value):
    value=candidate(value)
    action.validate_descriptor(request["descriptor"])
    command=request["command"]
    step=request["state"]["semantic_step"]
    model=dict(kind=KIND,candidate=value,trained=False)
    require(request["provider_id"]==request["provider_memory"]["provider_id"]==PROVIDER
            and request["expected_provider_version"]==VERSION
            and request["expected_model_id"]==value["id"]
            and request["expected_model_sha256"]==core.canonicalize_json(model)["sha256"]
            and request["expected_training_corpus_id"]=="untrained_no_training_corpus"
            and request["expected_training_corpus_sha256"]==core.canonicalize_json(action.base.EMPTY_CORPUS)["sha256"],
            "Stance binding")
    require(type(step) is int and step>=0 and command["valid_from_step"]==step==command["valid_through_step"]
            and command["phase_progression_mode"]=="clocked" and command["gait_family_id"]=="lateral_wave"
            and command["gait_amplitude"]==1. and command["speed_class"]=="walk"
            and command["desired_planar_velocity_task_m_s"]==dict(x=.2,y=0.,z=0.)
            and command["desired_heading_rad"]==0. and command["desired_yaw_rate_rad_s"] is None,
            "Stance command")
    rows=request["deterministic_baseline"]["ordered_commands"]
    limits=request["safety_envelope"]["ordered_actuator_limits"]
    require([x["actuator_id"] for x in rows]==action.MOTORS==[x["actuator_id"] for x in limits]
            and all(x["maximum_absolute_correction_rad_s"]==.25 and x["maximum_slew_per_step_rad_s"]==.02
                    for x in limits),"Stance envelope")
    pulse=value["pulse"]
    values=[]
    for i,(r,k) in enumerate(zip(rows,value["ordered_coefficients"],strict=True)):
        delta=k*r["combined_canonical_target_velocity_rad_s"]
        # Replace only the stated channels before the usual public resolver.
        if step<pulse["stop"] and i in CHANNELS[pulse["channel"]]:
            delta=.25*pulse["polarity"]
        values.append(dict(actuator_id=r["actuator_id"],canonical_velocity_delta_rad_s=delta))
    memory=copy.deepcopy(request["provider_memory"])
    memory["sequence"]+=1
    return dict(schema_version="sporespore_adaptation_provider_response_v1",
        request_id=request["request_id"],request_sha256=core.canonicalize_json(request)["sha256"],
        status="applied",confidence=1.,support_distance=0.,ordered_corrections=values,next_memory=memory,
        provenance=dict(provider_id=PROVIDER,provider_version=VERSION,
            model_id=request["expected_model_id"],model_sha256=request["expected_model_sha256"],
            training_corpus_id=request["expected_training_corpus_id"],
            training_corpus_sha256=request["expected_training_corpus_sha256"],seed=request["seed"],
            engine_specific_logic_used=False,direct_world_access_used=False,weights_mutated=False,
            physical_acceptance_authority=False),candidate_experience=None,
        diagnostics=["untrained first stance trial within declared walk support"],physical_acceptance_authority=False)


class Cell(action.base.CreatureController):
    def __init__(self,core,declaration,*,seed,phase_mode="clocked"):
        require(phase_mode=="clocked","Pulse clock")
        value=declaration["profile"]
        self.active="pulse" in value
        if self.active:
            value=candidate(value)
            declaration=dict(declaration,profile={k:v for k,v in value.items() if k!="pulse"})
        super().__init__(core,declaration,seed=seed,phase_mode=phase_mode)
        if self.active:
            self.candidate=value
            self.contract["provider"]["kind"]=KIND
            self.provider_memory["provider_id"]=PROVIDER

    def proposal_input(self,core,request,baseline):
        packet=super().proposal_input(core,request,baseline)
        if self.active:
            packet.update(provider_id=PROVIDER,expected_provider_version=VERSION)
        return packet

    def proposal_output(self,core,packet):
        if self.active:
            return proposal(core,packet,self.candidate)
        return super().proposal_output(core,packet)


class Batch(action.base.CreatureBatch):
    Controller=Cell




def panel(route):
    spec=read(parent.source.SOURCE)["population_spec"]
    original,=[r for r in spec["profiles"] if r["id"]=="joint_population_27"]
    absent,=[r for r in spec["profiles"] if r["factor"] is None]
    profiles=[original,original,absent]
    for name in PROFILES[3:]:
        channel,sign=name.split("_")
        profiles.append(candidate(dict(original,id=name,
            pulse=dict(channel=channel,polarity=-1 if sign=="minus" else 1,stop=60))))
    cells=[];speeds=[];names=[]
    for b in ([2] if route else [2,4,19]):
        # Preserve both local slots and power order across the two controls.
        if route:
            layout=[(i,1,t) for i in (0,2,1,3,4) for t in (0,1)]+[(5,1,0),(6,1,1)]
        else:
            sequence=[0,1,2,3,4,5,6] if b==2 else [0,1,2,6,5,4,3]
            layout=[(i,p,t) for i in sequence for p in (0,1) for t in ((0,1) if (b+p)%2 else (1,0))]
        for i,p,t in layout:
            profile=profiles[i]
            ident=f"stance_{b}_{p}_{i}_{t}"
            cells.append(dict(cell_id=ident,descriptor=spec["descriptors"][b],profile=profile,
                              motor_effectiveness=spec["conditions"][p]["motor_effectiveness"]))
            speeds.append((-.0045,.0045)[t])
            names.append(dict(cell_id=ident,body=b,condition=p,start=t,arm=PROFILES[i],profile_id=profile["id"]))
    return cells,speeds,names


def validate(c):
    route=c["mode"]=="route_ghost"
    cells,speeds,_=panel(route)
    plan=read(PLAN)
    prior=read(PREVIOUS)
    previous=(HERE/PREVIOUS).read_bytes()
    require(c["predecessor"]==dict(path="sdk/discovery/"+PREVIOUS,sha256=hashlib.sha256(previous).hexdigest(),
                                  byte_length=len(previous))
            and prior["verified_all_declared_roles"] is True and prior["independent_native_replay"] is True
            and prior["first_stance"]["reconstruction_agrees"] is True
            and prior["first_stance"]["checked_solver_samples"]==460800,
            "Missing first stance evidence")
    for b in ("2","4"):
        initial=prior["first_stance"]["summary"][b][0]
        require(initial["weak"][1]["dominant"]=={"y-":20} and initial["weak"][1]["masks"]=={"9":20}
                and initial["cap"]["count"]==initial["absent"]["count"]==0,"Unmatched stance mechanism")
    budget=read(parent.PREVIOUS)["storage"]
    parent.capacity(budget)
    size=budget["reconstruction"]["maxima"]
    projected=max(size["controller"]+2048,size["readback"]+2048,size["timing"]+256,5*(size["trace"]+256))
    require(projected*WIDTH*288<.96*2**28,"First stance capacity")
    require(c.get("study")=="first_stance_v1" and c["campaign_id"]+".json"==(ROUTE if route else MAIN)
            and c["first_stance"]==plan and plan["profiles"]==list(PROFILES)
            and (plan["outer_steps"],plan["route_steps"])==(288,96)
            and plan["starts_m_s"]==[-.0045,.0045] and plan["seed"]==c["seed"]==1061227
            and c["readback"]["reference_check"] is route and c["outer_steps"]==(96 if route else 288)
            and c["maximum_worlds_per_batch"]==WIDTH and c["maximum_trace_bytes_per_stream"]==2**28
            and c["capture_mode"]=="full" and c["selection"]==population.DEFAULT_SELECTION
            and c["cells"]==cells and c["initial_lateral_velocities_m_s"]==speeds
            and len(cells)==(12 if route else 84) and c["maximum_worker_wall_seconds"]==(900 if route else 3600)
            and c["maximum_reader_wall_seconds"]==(900 if route else 3600)
            and not any(k in c for k in ("confirmation_spec","righting_spec","population_spec","response_probe",
                        "response_search","mass_rule","compact_capture","gait_design","gait_transfer","admission",
                        "post_worker")),"Changed first stance design")


def coverage(folder,c,a):
    require(c["mode"]=="route_ghost" and a["ok"] and not a["synthetic"]
            and a["gpu_worlds"]==12 and a["controller_rows_replayed"]==1152
            and a["native_rows_verified"]==5760 and a["reader_world_build_count"]==0
            and a["readback"]["reference_observations_checked"]==1152
            and len(a["metrics"])==12 and [b["cell_indices"] for b in a["batches"]]==
            [list(range(k,k+WIDTH)) for k in range(0,12,WIDTH)],"Incomplete pulse route")
    cells,speeds,names=panel(True)
    applied=set();counts=[0]*12;limited=set();absent=set()
    previous=[[0.]*8 for _ in cells]
    first={};models={};returned=set();held=set()
    for batch in a["batches"]:
        path=folder/"native"/batch["batch_id"]
        if batch["cell_indices"][0]<8:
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
                    require(reply["provenance"]["provider_id"]==(PROVIDER if arm in PROFILES[3:]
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
                if arm in PROFILES[3:]:
                    step=row["outer_step"]
                    pulse=cells[i]["profile"]["pulse"]
                    changes=reply["ordered_corrections"]
                    indices=CHANNELS[pulse["channel"]]
                    if step==40 and all(current[k]==.25*pulse["polarity"] for k in indices):
                        held.add(i)
                    if step==60:
                        old=row["resolution_request"]["provider_request"]["deterministic_baseline"]["ordered_commands"]
                        coeff=cells[i]["profile"]["ordered_coefficients"]
                        require(all(z["canonical_velocity_delta_rad_s"]==k*v["combined_canonical_target_velocity_rad_s"]
                                    for z,k,v in zip(changes,coeff,old,strict=True)),"Pulse did not end")
                        returned.add(i)
                previous[i]=current
    for i in (0,1):
        require(models[i]==models[i+4] and first[i]["cell"]==first[i+4]["cell"]==i,"Route model drift")
        parent.same_inputs(first[i],first[i+4])
    pulses=set(range(6,12))
    require(counts==[96]*12 and absent=={2,3} and applied==set(range(12))-absent
            and held==returned==pulses and pulses<=limited,"Missing pulse entry or return")
    return dict(complete=True,worlds=12,controller_rows=sum(counts),fallback_cells=sorted(absent),
                active_cells=sorted(applied),slew_limited_cells=sorted(limited),matched_initial=2,
                pulse_reached=sorted(held),pulse_ended=sorted(returned),
                physical_acceptance_authority=False,selection_benefit_established=False)


def grade(rows):
    expected=panel(False)[2]
    require(len(rows)==len(expected),"Incomplete pulse results")
    keys={}
    for r,s in zip(rows,expected,strict=True):
        require(all(r[k]==v for k,v in s.items()) and r["steps"]==1440 and r["decisions"]==288
                and r["eligible"] is (not r["failure_codes"]),"Unmatched pulse trial")
        t=r["early"]
        require(0<=t["tilt"]<=t["peak"]<=r["maximum_tilt_rad"]<=3.142,"Nonphysical pulse tilt")
        keys[r["arm"],r["body"],r["condition"],r["start"]]=r

    bodies=(2,4,19)
    def pair(a,b,p):
        return all(keys[a,b,p,t]["eligible"] for t in (0,1))

    passed={a:[[b for b in bodies if pair(a,b,p)] for p in (0,1)] for a in PROFILES}
    protected=[(b,p) for b in bodies for p in (0,1) if any(pair(a,b,p) for a in PROFILES[:3])]
    swaps=[(b,p,t) for b in bodies for p in (0,1) for t in (0,1)
           if keys["fixed27",b,p,t]["eligible"]!=keys["repeat",b,p,t]["eligible"]]
    tests={}
    for n,a in enumerate(PROFILES[3:]):
        opposite=PROFILES[3+(n^1)]
        gains=[b for b in bodies[:2] if (b,1) not in protected and pair(a,b,0) and pair(a,b,1)]
        losses=[list(index) for index in protected if not pair(a,*index)]
        contrasts=[]
        for b in bodies[:2]:
            for t in (0,1):
                x,y,u,v=[keys[name,b,1,t]["early"] for name in ("fixed27","repeat",a,opposite)]
                gap=abs(x["tilt"]-y["tilt"])
                initial=min(q["tilt"] for q in (x,y,v))-u["tilt"]
                peak=min(q["peak"] for q in (x,y,v))-u["peak"]
                contrasts.append(dict(body=b,start=t,repeat_difference=gap,initial=initial,peak=peak,
                                      improves=initial>gap and peak>0))
        tests[a]=dict(gains=gains,losses=losses,priority=bool(gains and not losses and not swaps),
                      contrasts=contrasts,early_signal=all(u["improves"] for u in contrasts))
    return dict(passing=passed,swaps=[list(x) for x in swaps],profiles=tests,
                confirmed_gain=False,selection_benefit=False,adoption=False)
