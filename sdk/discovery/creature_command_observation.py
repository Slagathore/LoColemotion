"""Read the three native response formats without running an engine.

A response miss is retained per boundary. Structural faults are errors
because the requested comparison cannot be reconstructed from those logs.
"""
import math
import struct
from itertools import combinations

from creature_batch import require

AXES="xyz"
HOSTS=("mujoco","rapier_parry","godot_jolt")
STAGES=("before_control_and_retained_through_step2","active_pairs_after_pipeline",
        "monitor_at_next_physics_callback")


def bits(x):
    return int.from_bytes(struct.pack("<f",x),"little")


def single(word):
    return struct.unpack("<f",word.to_bytes(4,"little"))[0]


def rounded(x):
    return single(bits(x))


def permitted_limit(x,upper):
    f=rounded(x)
    if (upper and f>x) or (not upper and f<x):
        f=single(bits(f)+(1 if (f<0)==upper else -1))
    return f


def match64(a,b):
    return len(a)==len(b) and all(struct.pack("<d",x)==struct.pack("<d",y) for x,y in zip(a,b))


def vec(a,n=3):
    if isinstance(a,dict):
        keys="xyzw" if n==4 else AXES
        require(set(a)==set(keys),"Vector keys")
        a=[a[k] for k in keys]
    require(type(a) is list and len(a)==n and all(type(x) in (int,float) and math.isfinite(x) for x in a),
            "Nonfinite or incomplete vector")
    return a


def finite(value):
    if type(value) is list:
        for x in value:
            finite(x)
    elif isinstance(value,dict):
        for x in value.values():
            finite(x)
    elif type(value) is float:
        require(math.isfinite(value),"Nonfinite observation")


def canonical(v):
    x,y,z=vec(v)
    return [x,z,-y]


def quaternion(q):
    q=vec(q,4)
    require(abs(math.fsum(x*x for x in q)-1)<1e-4,"Invalid observed quaternion")
    return [-x for x in q] if q[3]<0 else q


def reference(packet):
    start={"torso":[0.,packet["height"],0.]}
    spec=packet["morphology"]["morphology_spec"]
    for j in spec["joints"]:
        parent=start[j["parent_body_id"]]
        require(j["child_body_id"] not in start,"Cyclic or repeated joint")
        start[j["child_body_id"]]=[x+y-z for x,y,z in zip(parent,vec(j["anchor_parent_m"]),
                                                          vec(j["anchor_child_m"]),strict=True)]
    require(len(start)==9 and set(start)=={v["body_id"] for v in spec["bodies"]},"Skeleton population")
    return start


def segment(p,q,v,w):
    return dict(p=vec(p),q=quaternion(q),v=vec(v),w=vec(w))


def ground(row,bodies,geom_body):
    require(row["ncon"]==len(row["contacts"]),"Partial contact log")
    hit=set()
    for i,c in enumerate(row["contacts"]):
        a,b=c["geom"]
        require(c["world"]==0 and c["native_index"]==i and 0<=a<len(geom_body) and 0<=b<len(geom_body)
                and a!=b and len(vec(c["position_m"]))==3 and len(vec(c["frame"],9))==9
                and type(c["distance_m"]) in (int,float),"Contact identity")
        if min(a,b)==0:
            hit.add(bodies[geom_body[max(a,b)]])
    return sorted(hit)


def signed_terms(packet):
    if packet.get("feedback_schema") != "locolemotion_signed_feedback_session_v1":
        return None
    tail = packet["schema_version"] in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1")
    lean = tail or packet["schema_version"] in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                          "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                        "locolemotion_neutral_return_input_v1")
    early = packet["schema_version"] == "locolemotion_jolt_lean_input_v1"
    stride = lean or early or packet["schema_version"] == "locolemotion_stride_transfer_input_v1"
    require((stride or packet["schema_version"] == "locolemotion_signed_feedback_input_v1")
            and ("continuation" in packet) == stride
            and (not lean or packet["host"] == "rapier_parry")
            and (not early or packet["host"] == "godot_jolt")
            and packet["decisions"] in ((300, 1440) if early else (1560, 2160) if tail else (1200, 1440) if lean
                                         else (209, 1440) if stride else (145, 1440))
            and packet["envelope"]["condition"] == 1,
            "Signed transfer observation")
    return packet["envelope"]["motors"]


def effective(packet, motor, index):
    budget = motor["maximum_impulse_nms"]
    terms = signed_terms(packet)
    if terms is None:
        return budget
    factor = (.75,.75,1.,1.)[index%4]
    require(terms[index]["id"] == motor["actuator_id"]
            and terms[index]["factor"] == factor
            and terms[index]["desired_impulse"] == budget * factor, "Wrong motor budget")
    return budget * factor


def native_mujoco(m,packet,mark,count=8):
    samples=m["samples"]
    updates=m["updates"]
    require(len(updates)==5*count and m["version"]=="3.11.0" and m["dt"]==1/600
            and len(m["bodies"])==len(m["geom_body"])==10 and m["geom_body"]==list(range(10)),
            "CPU clock or geometry")
    spec=packet["morphology"]["morphology_spec"]
    terms = signed_terms(packet)
    if terms is None:
        limits=[v["maximum_impulse_nms"]/(5*m["dt"]) for v in spec["actuators"]]
        gains = [10.]*8
    else:
        from motor_effectiveness_task import expected_actuator_arrays
        gains = [motor["cpu_gain"] for motor in terms]
        limits = [motor["cpu_force"] for motor in terms]
        setup = dict(velocity_gains=gains, force_ranges=[[-x,x] for x in limits])
        require(gains == [7.5,7.5,10.,10.]*2 and m["parsed_actuators"] == expected_actuator_arrays(setup)
                and m["cpu_xml_sha256"] == packet["envelope"]["cpu_xml_sha256"], "Parsed signed CPU model")
    joints=[[q[k+"_limit_rad"] for k in ("lower","upper")] for q in spec["joints"]]
    mark(m["gravity"]==[0,0,-9.8] and m["integrator"]==3,"settings",0)
    mark(m["ranges"]==[[-x,x] for x in limits] and m["gain"]==gains and
         m["forcelimited"]==[True]*8 and m["ctrllimited"]==[False]*8 and m["joint_ranges"]==joints,
         "motor_configuration",0)
    result=[];ratios=[]
    prior=None
    cpu_clock=0.
    for t,row in enumerate(samples):
        require((abs(row["time_s"]-t/120)<1e-13 if count==8 else row["time_s"]==cpu_clock) and row["warnings"] and not any(row["warnings"]),
                "CPU boundary clock or warning")
        q=vec(row["qpos"],15);v=vec(row["qvel"],14)
        if prior:
            require(q==prior["qpos"] and v==prior["qvel"],"CPU reset")
        poses={}
        for b in row["segments"]:
            w,x,y,z=vec(b["q"],4)
            poses[b["id"]]=segment(canonical(b["p"]),[x,z,-y,w],canonical(b["v"]),canonical(b["w"]))
        require(len(poses)==len(row["segments"])==9 and poses["torso"]["p"]==canonical(q[:3]),"CPU body join")
        contacts=ground(row,m["bodies"],m["geom_body"])
        result.append(dict(segments=poses,angle=q[7:],rate=v[6:],ground=contacts,command=None))
        if t==count:
            break
        group=updates[t*5:(t+1)*5]
        for step,r in enumerate(group,t*5+1):
            cpu_clock+=m["dt"]
            require(r["step"]==step and (abs(r["time_s"]-step/600)<1e-13 if count==8 else r["time_s"]==cpu_clock) and
                    r["before_qpos"]==q and r["before_qvel"]==v and r["warnings"] and
                    not any(r["warnings"]),"Unjoined CPU update")
            new=ground(r,m["bodies"],m["geom_body"])
            if step==t*5+1:
                require(new==contacts,"CPU changed prepared contacts")
            q=vec(r["qpos"],15);v=vec(r["qvel"],14)
            mark(match64(vec(r["ctrl"],8),packet["targets"][t]),"control",step)
            f=vec(r["actuator_force_nm"],8)
            require(vec(r["generalized"],14)[6:]==f and vec(r["sensors"],16)==[x for y in f for x in (y,y)],
                    "Unverified sensor projection")
            for i,(val,cap) in enumerate(zip(f,limits,strict=True)):
                ratios.append(abs(val)/cap)
                mark(abs(val)<=cap,"force",step,i)
                mark(joints[i][0]<=q[i+7]<=joints[i][1],"angle",step,i)
            prior=r
        result[-1]["command"]=group[0]["ctrl"]
    return result,dict(channel=f"All {5*count} solved actuator forces and joint sensors",observed=len(ratios),peak_fraction=max(ratios))

def interior_force_words(packet,dt):
    """Check inward projections against the budget applicable on the named route."""
    motors=packet["morphology"]["morphology_spec"]["actuators"]
    words=[]
    for index,motor in enumerate(motors):
        maximum=effective(packet, motor, index)
        require(type(maximum) is float and math.isfinite(maximum) and 1e-6<=maximum<=1e4,
                "Unsupported impulse budget")
        old=bits(maximum/dt)
        k=old
        while max(single(k)*dt,rounded(single(k)*dt))>maximum:
            k-=1
            require(k>=old-1,"Unplanned force conversion")
        words.append(k)
    require(len(words)==8,"Bad motor count")
    return words


def native_rapier(m,packet,mark,count=8):
    require(len(m["updates"])==count and m["descriptor_sha256"]==packet["descriptor_sha256"],"Rapier identity")
    spec=packet["morphology"]["morphology_spec"]
    joints=spec["joints"]
    dt=rounded(1/120)
    terms = signed_terms(packet)
    stricter=packet.get("feedback_schema")=="locolemotion_feedback_session_v3" or terms is not None
    inner=interior_force_words(packet,dt) if stricter else None
    if stricter:
        require(m["force_projection"]==[[bits(v["maximum_impulse_nms"]/dt),k]
                for v,k in zip(spec["actuators"],inner,strict=True)],"Changed projected host forces")
    mark(m["clock_bits"]==bits(dt) and m["iterations"]==16 and
         [bits(v) for v in vec(m["gravity"])]==[0,bits(-9.8),0],"settings",0)
    result=[];ratios=[];authored=[];configured=[]
    for t,row in enumerate(m["samples"]):
        if terms is not None:
            require(row["damping_words"] == [bits(10.)]*8 == [x["rapier_damping"] for x in terms],
                    "Changed live Rapier damping")
        s=row["state"];snap=row["snapshot"]
        require(s["semantic_step"]==t and len(snap["ordered_bodies"])==9 and
                len(row["motors"])==8 and len(s["ordered_joint_observations"])==8,"Rapier frame")
        require(all(type(row[k]) is dict for row in snap["ordered_bodies"]
                    for k in ("position_m","orientation_xyzw","linear_velocity_m_s","angular_velocity_rad_s")),
                "Unnamed Rapier pose")
        poses={w["body_id"]:segment(w["position_m"],w["orientation_xyzw"],w["linear_velocity_m_s"],
                                   w["angular_velocity_rad_s"]) for w in snap["ordered_bodies"]}
        g=snap["ordered_body_ground_contacts"]
        require(len(g)==9 and [c["body_id"] for c in g]==list(poses)
                and all(type(c["present"]) is bool for c in g),"Rapier ground census")
        angles=[];rates=[]
        for joint,z in zip(joints,s["ordered_joint_observations"],strict=True):
            require(z["joint_id"]==joint["joint_id"] and z["validity"]["position"] is True
                    and z["validity"]["velocity"] is True,"Unobserved Rapier hinge")
            angles.append(z["position_rad"]);rates.append(z["velocity_rad_s"])
        result.append(dict(segments=poses,angle=angles,rate=rates,
             ground=sorted(c["body_id"] for c in g if c["present"]),command=None))
        applied=[]
        for i,(motor,w) in enumerate(zip(spec["actuators"],row["motors"],strict=True)):
            require(w["id"]==motor["actuator_id"],"Reordered Rapier motor")
            limit=effective(packet, motor, i)
            force=single(inner[i]) if stricter else rounded(limit/dt)
            step_cap=rounded(rounded(force*dt)/16)
            mark(w["force_bits"]==bits(force) and bits(w["small_step_limit"])==bits(step_cap),
                 "motor_configuration",t,i)
            mark(w["bits"]==(0 if not t else packet["target_bits"][t-1][i]),"control",t,i)
            applied.append(single(w["bits"]))
            if t:
                actual=abs(w["impulse"])
                ratios.append(actual/step_cap);authored.append(16*actual/limit)
                mark(actual<=step_cap,"motor_impulse",t,i)
                mark(16*actual<=limit,"authored_share",t,i)
            else:
                configured.append(force*dt-limit)
        if t:
            mark(m["updates"][t-1]==dict(applications=8,impulse_violations=0),"solver_application",t)
            result[t-1]["command"]=applied
    return result,dict(channel="Last solver substep motor impulse only",observed=len(ratios),peak_fraction=max(ratios),
        peak_authored_share=max(authored),configured_outer_delta_nms=configured,
        all_substep_impulses_observed=False)


def native_godot(m,packet,mark,count=8):
    from creature_host_numbers import VERSION
    if "jolt_meter" in packet:
        from creature_jolt_measurement import VERSION as measured_version, measured
        require(measured(packet), "Unexpected Jolt instrument")
        VERSION = measured_version
    require(m["version"]==VERSION and m["backend"],"Godot runtime identity")
    mark(m["gravity"]==9.8,"settings",0)
    spec=packet["morphology"]["morphology_spec"]
    result=[];configured=[]
    initial=m["samples"][0]["frame"]
    for tick,frame in enumerate(m["samples"]):
        require(frame["frame"]==initial+tick and abs(frame["delta"]-1/120)<=1e-10
                and len(frame["hinges"])==8 and len(frame["segments"])==9,"Jolt clock or rows")
        poses={};contacts=[]
        for b in frame["segments"]:
            poses[b["id"]]=segment(b["p"],b["q"],b["v"],b["w"])
            require(type(b["ground"]) is bool and type(b["count"]) is int and 0<=b["count"]<64,
                    "Missing or potentially truncated Jolt contacts")
            if b["ground"]:
                contacts.append(b["id"])
        angle=[];rate=[];applied=[]
        for i,(row,j,a) in enumerate(zip(frame["hinges"],spec["joints"],spec["actuators"],strict=True)):
            require(row["id"]==j["joint_id"]==a["joint_id"],"Jolt hinge identity")
            angle.append(row["angle"]);rate.append(row["rate"])
            lo=permitted_limit(-j["upper_limit_rad"],False)
            hi=permitted_limit(-j["lower_limit_rad"],True)
            cap=single(row["cap"]);maximum=effective(packet, a, i)
            mark(row["enabled"] is True and row["cap"]==packet["godot_caps"][i] and
                 row["limits"]==[lo,hi] and 0<cap<=maximum and
                 rounded(rounded(cap/(1/120))*rounded(1/120))<=maximum,"motor_configuration",tick,i)
            if not tick:
                configured.append(cap-maximum)
            mark(row["velocity"]==(packet["target_bits"][tick-1][i] if tick else 0),"control",tick,i)
            applied.append(-single(row["velocity"]))
        if tick:
            result[-1]["command"]=applied
        result.append(dict(segments=poses,angle=angle,rate=rate,ground=sorted(contacts),command=None))
    return result,dict(channel="Configured motor impulse only",observed=0,peak_fraction=None,
                       configured_outer_delta_nms=configured,measured_impulse_available=False)

def assess_one(m,packet,*,count=8):
    """Return the unfiltered samples and every failed predicate, in native units."""
    finite(m)
    fresh = (packet.get("feedback_schema") in ("locolemotion_feedback_session_v2","locolemotion_feedback_session_v3")
             and packet.get("decisions") == count == 33)
    if signed_terms(packet) is not None:
        require(type(count) is int and count == packet["decisions"], "Transfer observation length")
    else:
        require(type(count) is int and (count in (8,18,1440) or fresh),"Unknown observation protocol")
    host=packet["host"];steps=5*count if host=="mujoco" else count
    require(host in HOSTS and m["engine"]==host and m["worlds"]==1 and m["name"]==packet["name"] and
            m["cell_id"]==packet["cell_id"] and m["native_steps"]==steps and
            m["contact_stage"]==STAGES[HOSTS.index(host)] and
            [r["tick"] for r in m["samples"]]==list(range(count+1)),"Route population or stage")
    failures={}
    def mark(value,field,tick,index=None):
        if value:
            return
        failures.setdefault(field,[]).append([tick,index])
    start=reference(packet)
    spec=packet["morphology"]["morphology_spec"]
    survey=(native_mujoco,native_rapier,native_godot)[HOSTS.index(host)]
    samples,load=survey(m,packet,mark,count)
    initial=samples[0]
    tol=1e-6 if host!="mujoco" else 1e-12
    worst=0.;margin=math.inf;motion=[];support=[]
    for tick,r in enumerate(samples):
        require(set(r["segments"])==set(start) and set(r["ground"])<=set(start),"Body identity")
        if tick<count:
            vec(r["command"],8)
        for i,(j,a) in enumerate(zip(spec["joints"],vec(r["angle"],8),strict=True)):
            b=min(a-j["lower_limit_rad"],j["upper_limit_rad"]-a)
            mark(b>=0,"boundary_angle",tick,i)
            margin=min(margin,b)
        vec(r["rate"],8)
        if tick:
            motion.append(max(abs(a-b) for a,b in zip(r["angle"],initial["angle"],strict=True)))
        if r["ground"]:
            support.append(tick)
    for name,pos in start.items():
        body=initial["segments"][name]
        expected=segment(pos,[0.,0.,0.,1.],[0.,0.,-packet["lateral_velocity_m_s"]],[0.,0.,0.])
        for field,values in expected.items():
            error=max(abs(x-y) for x,y in zip(values,body[field],strict=True))
            mark(error<=tol,"initial_"+field,0,name)
            worst=max(worst,error)
    mark(all(abs(x)<=tol for x in initial["angle"]+initial["rate"]),"initial_joints",0)
    mark(max(motion)>0,"no_joint_response",count)
    return samples,dict(cell_id=m["cell_id"],host=host,body=m["name"],complete=True,eligible=not failures,
            failed=failures,failure_clock=("1-based solve for control, force and angle, boundary otherwise"
                    if host=="mujoco" else "boundary with initial sample 0"),
            boundaries=count+1,native_steps=steps,contact_stage=m["contact_stage"],
            initial_max_component_error=worst,min_boundary_joint_margin_rad=margin,
            max_boundary_joint_change_rad=max(motion),first_ground_tick=min(support,default=None),
            first_motion_tick=next((i+1 for i,z in enumerate(motion) if z>0),None),
            ground_by_boundary=[r["ground"] for r in samples],
            height_by_boundary=[r["segments"]["torso"]["p"][1] for r in samples],load=load)


def compare(packets,observed):
    """Describe the first difference at common semantic ticks, never pool loads."""
    ids=[p["cell_id"] for p in packets]
    require(ids==[f"{host}_{b}" for host in HOSTS for b in (0,2)] and set(ids)==set(observed),
            "Incomplete comparison")
    cases={};data={};bodies={};contrasts=[]
    for k,p in zip(ids,packets,strict=True):
        data[k],cases[k]=assess_one(observed[k],p)
    for body in (0,2):
        keys=[f"{h}_{body}" for h in HOSTS]
        names={cases[k]["body"] for k in keys}
        require(len(names)==1 and not names.intersection(bodies),"Mismatched response population")
        bodies[names.pop()]=[k for k in keys if cases[k]["eligible"]]
        for a,b in combinations(keys,2):
            x,y=data[a],data[b]
            projected=lambda row:{k:row[k] for k in ("command","angle","rate","ground")} | {
                "height":row["segments"]["torso"]["p"][1],"orientation":row["segments"]["torso"]["q"]}
            fields=projected(x[0])
            first={k:next((t for t in range(9) if projected(x[t])[k]!=projected(y[t])[k]),None)
                   for k in fields}
            contrasts.append(dict(left=a,right=b,first=first))
    return dict(complete=True,cases=cases,hosts_by_body=bodies,
        matches=sum(1 for v in cases.values() if v["eligible"]),
        shared_bodies=[k for k,v in bodies.items() if len(v)==3],
        compared=contrasts,worlds=6,steps=sum(v["native_steps"] for v in cases.values()),
        control_updates=48,all_routes=all(v["eligible"] for v in cases.values()),
        equivalence_authority=False,physical_acceptance_authority=False,release_authority=False)
