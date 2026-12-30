"""Reconstruct a prepared Jolt record from the tagged native observations."""

import json
import math
import struct

from check_creature_rapier_landing_replay import assessment, reset, unit, verify_command, sha
from check_creature_jolt_landing_inputs import maximum
from creature_feedback_replay import identity, read_names, source_words
from creature_jolt_reconstruction import SCHEMA, word, decode, single
import creature_cpu_landing_readback as evaluator


VERSION = dict(major=4, minor=7, patch=0, hex=263936, status="stable", build="custom_build",
               hash="5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88", string="4.7-stable (custom_build)")


def vector(r, n=3):
    assert len(r) == n and type(r) is list
    assert all(type(v) in (float, int) and math.isfinite(v) for v in r)
    return r


def check_hit(record, seq, table, seen):
    contact, manifest = record["frames"], record["audit"]
    assert set(record) == {"frames","audit"}
    assert contact["schema"] == "sporespore.godot_jolt_contact_frames.v1"
    assert contact["profile_id"] == "godot_4_7_jolt_sporespore_contact_frames_v7"
    assert manifest["schema"] == "sporespore.godot_jolt_solved_contact_telemetry.v1"
    assert manifest["profile_id"] == "godot_4_7_jolt_sporespore_solved_contact_telemetry_v1"
    for receipt in (contact, manifest):
        assert receipt["snapshot_is_current_space_step"] is receipt["complete"] is True
        assert receipt["captured_during_active_step"] is True
        for key in ("read_space_step_sequence","capture_space_step_sequence"):
            assert type(receipt[key]) is int and seq == receipt[key]
        for key in ("missing_manifold_count","ccd_only_manifold_count","point_count_mismatch_count","nonfinite_impulse_count"):
            assert type(receipt[key]) is int and receipt[key] == 0
    assert contact["sampling_stage"] == "contact_detection_before_integration"
    assert contact["discrete_sampling_qualified"] is True and contact["point_limit_exceeded"] is False
    for label in ("missing_frame_count","duplicate_callback_count","invalid_frame_count"):
        assert type(contact[label]) is int and contact[label] == 0
    assert type(contact["reported_point_count"]) is int
    assert all(type(manifest[k]) is int for k in ("reported_contact_point_count","exact_contact_point_count",
               "reported_manifold_count","exact_manifold_count"))
    assert contact["reported_point_count"] == len(contact["points"]) == manifest["exact_contact_point_count"]
    assert manifest["reported_contact_point_count"] == manifest["exact_contact_point_count"]
    groups, surfaces, upward = {}, set(), []
    weights, locations = [], []
    for hit in contact["points"]:
        index = tuple(hit[k] for k in ("body1_jolt_id","subshape1_id","body2_jolt_id","subshape2_id"))
        groups.setdefault(index, []).append(hit["manifold_point_index"])
        bodies = []
        for i in (1,2):
            owner = hit[f"body{i}_instance_id"]
            no = hit[f"body{i}_jolt_id"]
            assert type(no) is int and no >= 0 and type(owner) is int and owner in table
            assert type(hit[f"shape{i}_index"]) is type(hit[f"subshape{i}_id"]) is int
            assert 0 <= hit[f"subshape{i}_id"]
            assert hit[f"shape{i}_index"] == 0 and seen.setdefault(owner,no) == no
            assert len(set(seen.values())) == len(seen)
            bodies.append(table.index(owner))
            x = vector(hit[f"point{i}_body_local_m"])
            pose = hit[f"body{i}_transform_at_detection"]
            assert len(pose) == 4
            origin, a, b, c = map(vector, pose)
            assert all(abs(math.sqrt(sum(q*q for q in v))-1.) < 1e-5 for v in (a,b,c))
            columns = (a, b, c)
            for side, column in enumerate(columns):
                other = columns[(side+1) % 3]
                assert abs(math.fsum(column[k]*other[k] for k in range(3))) < 1.e-5
            det = (a[0]*(b[1]*c[2]-b[2]*c[1]) - b[0]*(a[1]*c[2]-a[2]*c[1])
                   + c[0]*(a[1]*b[2]-a[2]*b[1]))
            assert det > 0.
            position = vector(hit[f"point{i}_world_m"])
            for key in (f"normal{i}_world_unit",f"impulse{i}_world_ns"):
                vector(hit[key])
            assert math.dist(position, [o+x[0]*u+x[1]*v+x[2]*w for o,u,v,w in zip(origin,a,b,c,strict=True)]) <= 1.e-6
            if owner == table[0]:
                assert math.dist(origin,[0.,0.,0.]) <= 1.e-6 and abs(position[1]) <= .00001
                for j, axis in enumerate((a,b,c)):
                    assert math.dist(axis,[int(k==j) for k in range(3)]) <= 1.e-6
                point = [position[0],-position[2],position[1]]
            else:
                force = hit[f"impulse{i}_world_ns"]
                normal = hit[f"normal{i}_world_unit"]
        assert min(bodies) == 0 < max(bodies)
        assert all(x == -y for x,y in zip(hit["impulse1_world_ns"], hit["impulse2_world_ns"], strict=True))
        assert all(abs(x+y) <= 1.e-6 for x,y in zip(hit["normal1_world_unit"],hit["normal2_world_unit"],strict=True))
        surfaces.add(sum(bodies))
        assert math.dist(normal, [0.,1.,0.]) <= 1.e-5
        upward.append((sum(bodies), force[1]))
        if force[1] > 0.:
            weights.append(force[1])
            locations.append(point)
    assert manifest["exact_manifold_count"] == len(groups) == manifest["reported_manifold_count"]
    for ids in groups.values():
        assert ids == list(range(len(ids))) and all(type(v) is int for v in ids)
    support = [i for i in range(1,10) if math.fsum(y for index,y in upward if index==i) > 0.]
    return sorted(surfaces), support, locations, weights


def solve_motor(m, j, index, actuator, target, state):
    assert m["id"] == actuator["joint_id"] == j["joint_id"] and m["enabled"] is True
    assert m["cap"] == state["caps"][index][0] and m["velocity"] == target
    assert ("solver" in m) == bool(state["step"])
    for i,bound in enumerate((-j["upper_limit_rad"],-j["lower_limit_rad"])):
        narrowed = single(bound)
        if (i and narrowed > bound) or (not i and narrowed < bound):
            narrowed = decode(word(narrowed)+(1 if (bound < 0.) == bool(i) else -1))
        assert m["limits"][i] == narrowed
    if not state["step"]:
        return
    row = m["solver"]
    assert row["ordinal"] == index and row["joint_id"] == m["id"] and type(row["ordinal"]) is int
    assert set(row) == {"ordinal","joint_id","telemetry","words"}
    raw = row["telemetry"]
    if state["step"] == 1:
        state.setdefault("start", raw["read_space_step_sequence"])
        state["seq"].append(raw["telemetry_sequence"])
    begin, first = state["start"], state["seq"][index]
    assert type(begin) is type(first) is int and begin == first == 1
    seq = begin+state["step"]-1
    frame = dict(schema=SCHEMA, captured_during_active_step=True, snapshot_is_current_space_step=True,
                 motor_state="velocity", capture_space_step_sequence=seq, read_space_step_sequence=seq,
                 telemetry_sequence=first+state["step"]-1)
    _, maximum_word, limit = state["caps"][index]
    expected = [word(1/600),target ^ (1<<31),maximum_word | (1<<31), maximum_word]
    for field in ("signed_motor_impulse_nms","positive_motor_work_j","absorbed_motor_work_j","net_motor_work_j"):
        value, = struct.unpack("<d",bytes.fromhex(raw[field]["_f64le"]))
        assert math.isfinite(value) and single(value)==value
        expected.append(word(value))
    impulse, drive, absorb, net = map(decode, expected[4:])
    cap = decode(limit)
    assert abs(impulse) <= cap and 5*cap <= actuator["maximum_impulse_nms"]
    assert drive >= 0 and absorb >= 0 and single(drive-absorb)==net
    for field, bits in zip(("solver_step_s","target_angular_velocity_rad_s","min_torque_limit_nm",
            "max_torque_limit_nm","signed_motor_impulse_nms","positive_motor_work_j",
            "absorbed_motor_work_j","net_motor_work_j"), expected, strict=True):
        frame[field] = {"_f64le":struct.pack("<d", decode(bits)).hex()}
    assert identity(frame)==identity(raw) and identity(expected)==identity(row["words"])
    state["used"][index] += int(impulse != 0.)
    state["ratio"][index] = max(state["ratio"][index], abs(impulse)/cap)


def axes(part):
    # Form the images of the three coordinate directions with q v q^-1.
    x,y,z,w = unit(part)
    return [[1.-2*(y*y+z*z),2*(x*y+w*z),2*(z*x-w*y)],
            [2*(y*x-w*z),1.-2*(x*x+z*z),2*(y*z+w*x)],
            [2*(x*z+w*y),2*(z*y-w*x),1.-2*(x*x+y*y)]]


def assembly(s, model):
    rec=s["reset"]["assembly"]
    assert set(rec)=={"before","nominal"} and len(rec["nominal"])==9 and len(rec["before"])==8
    assert identity(s["reset"]["after"])==identity(rec["before"])
    xyz=lambda v:[v[k]for k in "xyz"]
    positions={"torso":[0.,s["bodies"][0]["p"][1],0.]}
    used=set(s["population"].values())
    expected=[[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]]
    for joint,probe in zip(model["joints"],rec["before"],strict=True):
        parent,child=joint["parent_body_id"],joint["child_body_id"]
        assert set(probe)=={"parent","child","limited","pivot","axes","id"}
        assert probe["limited"]is True and type(probe["id"])is int and probe["id"] and probe["id"]not in used
        used.add(probe["id"])
        assert type(probe["parent"])is type(probe["child"])is int
        assert (probe["parent"],probe["child"])==(s["population"][parent],s["population"][child])
        assert [vector(v)for v in probe["axes"]]==expected
        pivot=[a+b for a,b in zip(positions[parent],xyz(joint["anchor_parent_m"]),strict=True)]
        assert math.dist(pivot,vector(probe["pivot"]))<1.e-6 and child not in positions
        positions[child]=[a-b for a,b in zip(pivot,xyz(joint["anchor_child_m"]),strict=True)]
    for item,b in zip(rec["nominal"],model["bodies"],strict=True):
        assert set(item)=={"basis","p"} and math.dist(positions[b["body_id"]],vector(item["p"]))<1.e-6
        assert [vector(v)for v in item["basis"]]==[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]


def delivery(s,run,model):
    count=run["step"]
    parts=s["bodies"]
    if not count:
        clean=dict(counts=[0]*9, motors=[False]*8, solved=False, frames=False, solver=False,
                   cache=[[True,False,False],[True,False,False]])
        initial=s["reset"].copy()
        assembly(s,model)
        initial.pop("assembly")
        initial.pop("after")
        basis=initial.pop("basis")
        assert identity(initial)==identity(clean)
        assert len(basis)==len(parts)
        for i,matrix in enumerate(basis):
            assert len(matrix)==3
            for col,ref in zip(matrix,axes(parts[i]),strict=True):
                assert all(abs(x-y)<1e-6 for x,y in zip(vector(col),ref,strict=True))
        return basis
    native=s["solver"]
    busy=native["ccd_active_body_count"]
    assert type(busy) is int and 0<=busy<=9
    assert type(native["complete"]) is bool and (busy==0 or not native["complete"])
    expected=dict(schema="sporespore.godot_jolt_solver_energy_exchange_telemetry.v2",
                  profile_id="godot_4_7_jolt_sporespore_solver_energy_exchange_telemetry_v6",
                  capture_space_step_sequence=count,read_space_step_sequence=count,
                  captured_during_active_step=True,snapshot_is_current_space_step=True,
                  telemetry_sequence=count,collision_step_count=1,ccd_active_body_count=busy,
                  update_error_bits=0,complete=native["complete"],source_measurement=True)
    assert identity(native)==identity(expected)
    assert len(s["direct"])==9
    basis=[]
    for k,cb in enumerate(s["direct"]):
        assert len(cb)==10 and type(cb["count"]) is type(cb["id"]) is int
        assert cb["count"]==count and cb["id"]==run["table"][k+1]
        body=parts[k]
        for key in ("omega","p","v"):
            assert vector(cb[key])==body[key]
        mass,inv,h=vector([cb["kg"], cb["inverse"], cb["dt"]])
        assert vector(cb["gravity"])==[0.,single(-9.8),0.] and h==single(1/600.)
        assert single(model["bodies"][k]["mass_kg"])==mass and abs(inv*mass-1.)<=2.e-6
        if count==1:
            run.setdefault("inverse",[]).append(inv)
        assert run["inverse"][k]==inv
        matrix=cb["columns"]
        assert len(matrix)==3
        for col,ref in zip(matrix,axes(body),strict=True):
            assert all(abs(x-y)<1e-6 for x,y in zip(vector(col),ref,strict=True))
        basis.append(matrix)
    return basis


def joints(s,model,basis):
    # Work in the parent's own coordinates, using the measured columns.
    bodies=s["bodies"]
    def tip(i,offset):
        return [d+offset["x"]*x+offset["y"]*y+offset["z"]*z
                for d,x,y,z in zip(bodies[i]["p"],*basis[i],strict=True)]
    for slot,row in enumerate(s["joints"]):
        parent=0 if slot%2==0 else slot
        child=slot+1
        j=model["joints"][slot]
        assert j["parent_body_id"]==model["bodies"][parent]["body_id"]
        assert j["child_body_id"]==model["bodies"][child]["body_id"]
        u,v,w=basis[parent]
        a=basis[child][0]
        x,y=[math.fsum(d*e for d,e in zip(a,b)) for b in (u,v)]
        scale=math.sqrt(x*x+y*y)
        angle,rate,separation=row
        assert -math.pi<=angle<=math.pi and scale>1e-3
        error=angle-math.atan2(y,x)
        assert abs(math.atan2(math.sin(error),math.cos(error)))*scale<=3.e-6
        delta=[b-a for a,b in zip(bodies[parent]["omega"],bodies[child]["omega"],strict=True)]
        assert abs(rate-sum(d*e for d,e in zip(w,delta)))<=2.e-6*max(math.hypot(*delta),1.)
        p=tip(parent,j["anchor_parent_m"])
        q=tip(child,j["anchor_child_m"])
        assert abs(math.dist(p,q)-separation)<=2.e-6*max([1.]+[abs(v) for v in p+q])


def momentum(s,run,rotation):
    before=run.get("previous")
    bodies=s["bodies"]
    run["previous"]=[(body["p"],basis,body["v"]) for body,basis in zip(bodies,rotation,strict=True)]
    if not run["step"]:
        run["ledger"]=[]
        return
    changes=[]
    for i,cb in enumerate(s["direct"]):
        left=before[i][2][1]
        right=bodies[i]["v"][1]
        changes.append((right-left-cb["gravity"][1]*cb["dt"])/run["inverse"][i])
    needed=math.fsum(changes)
    contacts=s["contacts"]["frames"]["points"]
    impulses=[]
    distance=orientation=0.
    for point in contacts:
        first=run["table"].index(point["body1_instance_id"])
        second=run["table"].index(point["body2_instance_id"])
        part=first+second-1
        k=2 if second else 1
        impulses.append(point[f"impulse{k}_world_ns"][1])
        pose=point[f"body{k}_transform_at_detection"]
        distance=max(distance,math.dist(before[part][0],pose[0]))
        for b in range(3):
            for a in range(3):
                orientation=max(orientation,abs(pose[b+1][a]-before[part][1][b][a]))
    applied=math.fsum(impulses)
    row=[len(impulses),sum(1 for x in impulses if x<0.),s["solver"]["ccd_active_body_count"],
         int(s["solver"]["complete"] is False),applied,needed,needed-applied,distance,orientation]
    run["ledger"].append(row)


def account(run,model):
    data=run["ledger"]
    assert len(data)==1320 and len(run["inverse"])==9
    free=[abs(r[6]) for r in data if r[0]==0]
    hit=[abs(r[6]) for r in data if r[0]>0]
    categories=dict(free=[len(free),math.fsum(free),max(free or [0.])],
                    contact=[len(hit),math.fsum(hit),max(hit or [0.])])
    residual=[abs(r[6]) for r in data]
    masses=[1./v for v in run["inverse"]]
    return dict(method="v3_signed_vertical_v7_detection",inverse_kg=run["inverse"],
                peak_mass_delta_kg=max(abs(masses[i]-b["mass_kg"]) for i,b in enumerate(model["bodies"])),
                points=sum(r[0] for r in data),negative_points=sum(r[1] for r in data),
                ccd_steps=sum(1 for r in data if r[2]),incomplete_energy_steps=sum(r[3] for r in data),
                solved_ns=math.fsum(r[4] for r in data),required_ns=math.fsum(r[5] for r in data),
                signed_residual_ns=math.fsum(r[6] for r in data),mean_absolute_ns=math.fsum(residual)/1320.,
                peak_step=residual.index(max(residual))+1,peak_absolute_ns=max(residual),absolute_by_presence=categories,
                prepared_delta=data[0][-2:],prior_callback_delta=[max(r[k] for r in data[1:]) for k in (7,8)],
                series_sha256=sha(identity(data)))


def read_sample(s, targets, receipt, context, run, model):
    t = len(context)
    run["step"] = t
    assert type(s["step"]) is type(s["frame"]) is int and s["step"] == t
    assert abs(s["delta"] - 1./600) <= 1e-10 and s["consumed"] == receipt
    expected = {"step","space","frame","delta","consumed","bodies","motors","joints"}
    expected.update(["contacts","direct","solver"] if t else ["population","solids","reset"])
    assert set(s)==expected and len(s["bodies"])==9 and len(s["joints"])==len(s["motors"])==8
    if not t:
        geometry=s["solids"]
        assert type(geometry) is list and len(geometry) == 10
        plane = ["plane",word(0.),word(1.),word(0.),word(0.)]
        for _ in range(2):
            plane.extend([word(0.)]*3)
            plane.extend(word(float(i==j)) for i in range(3) for j in range(3))
        assert identity(geometry[0]) == identity(plane)
        for g,b in zip(geometry[1:],model["bodies"],strict=True):
            collider=b["collision"]
            if collider["kind"]=="capsule":
                r=collider["radius_m"]
                expected=["capsule",word(.002),word(r),word(collider["length_m"]+r*2.)]
            else:
                assert collider["kind"]=="box"
                expected=["box",0,*map(word,[collider["size_m"][i] for i in "xyz"])]
            assert identity(g)==identity(expected)
        run["frame"]=s["frame"]
        run["space"]=s["space"]
        names=["floor"]+[b["body_id"] for b in model["bodies"]]
        assert set(s["population"])==set(names)
        run["table"]=[s["population"][k] for k in names]
        assert len(set(run["table"]))==10 and all(type(x) is int and x!=0 for x in run["table"])
    assert s["frame"]-t==run["frame"]>=0
    assert type(s["space"]) is int and s["space"]==run["space"]!=0
    for part in s["bodies"]:
        assert set(part)=={"p","xyzw","v","omega"}
        vector(part["xyzw"],4)
        unit(part)
        vector(part["v"])
        vector(part["omega"])
        vector(part["p"])
    for j in s["joints"]:
        assert vector(j)[2] >= 0.
        run["gap"]=max(run["gap"],j[2])
    basis=delivery(s,run,model)
    joints(s,model,basis)
    for i,motor in enumerate(s["motors"]):
        solve_motor(motor,model["joints"][i],i,model["actuators"][i],targets[i],run)
    if t:
        m=s["contacts"]
        touches,load,points,weights = check_hit(m,run["start"]+t-1,run["table"],run["seen"])
        run["hits"] += len(m["frames"]["points"])
        if not run["touches"] or run["touches"][-1][1]!=touches:
            run["touches"].append([t,touches])
    else:
        load,points,weights=[],[],[]
    momentum(s,run,basis)
    x,y,z = s["bodies"][0]["p"]
    a,b,c,d=unit(s["bodies"][0])
    q = [x,-z,y,d,a,-c,b]+[k[0] for k in s["joints"]]
    item=dict(step=t,bodies=s["bodies"],joints=s["joints"],solids=load,points=sorted(zip(points,weights,strict=True)))
    context.append(sha(identity(item)))
    return q,load,points,weights


def read_case(where,p,body,metadata):
    proof=dict(engine="godot_jolt",name=p["name"],cell_id=p["cell_id"],version=VERSION,
               native_steps=1320,commands=264,gravity=9.8,worlds=1,backend=metadata["backend"],
               contact_stage="contact_detection_before_integration")
    assert p["solver_hz"]==600 and metadata["backend"] and identity(metadata)==identity(proof)
    names=[v.name for v in where.iterdir()]
    exceptions=read_names(names,lambda n:(where/n).read_bytes(),264,"godot_jolt")
    model=p["morphology"]["morphology_spec"]
    one=[maximum(m) for m in model["actuators"]]
    assert [v[0] for v in one]==p["godot_caps"]
    assert all(not any(s["center_of_mass_local_m"].values()) for s in model["bodies"])
    weight=[b["mass_kg"] for b in model["bodies"]]
    run=dict(caps=one,seq=[],used=[0]*8,ratio=[0.]*8,seen={},gap=0.,touches=[],hits=0)
    memory=dict(cross=0,role=p["assignment"])
    commands=(where/"control.jsonl").read_bytes().splitlines(keepends=True)
    assert len(commands)==264
    rows,actions=[],[]
    demand,high=[],0
    old,targets,consumed=[0.]*8,[0]*8,""
    for k in range(265):
        raw=(where/("ask_%04d.json"%k)).read_bytes()
        demand.append(len(raw))
        doc=json.loads(raw)
        sequence=doc["snapshot"]["samples"]
        witness=dict(samples=sequence, tick=k, consumed_reply_sha256=consumed)
        assert identity(doc)==identity(dict(cell_id=p["cell_id"], attempt=p["attempt_id"], snapshot=witness))
        assert len(sequence)==(5 if k else 1)
        for record in sequence:
            t=len(rows)
            q,loaded,points,amount=read_sample(record,targets,consumed,rows,run,model)
            if t==0:
                levels=reset(p,dict(record,points=[]))
            else:
                high=max(high,len(record["contacts"]["frames"]["points"]))
                pos=math.fsum(-b["p"][2]*m for b,m in zip(previous["bodies"],weight,strict=True))/math.fsum(weight)
                measure=dict(step=t,qpos=q,before_qpos=start,center_of_mass=[None,pos,None])
                evaluator.evaluate(measure,body,memory,loaded,points,amount)
                breach=memory["study"]["out"]
                memory["cross"]+=int(bool(breach and breach[-1]["step"]==t))
            start,previous=q,record
        assert len(rows)==5*k+1
        if k<264:
            event,old=verify_command(p,body,previous,start,k,old,commands[k],memory,sha(raw))
            inverse=[-float(v) for v in old]
            targets=list(map(word,inverse))
            response=dict(attempt=p["attempt_id"],cell_id=p["cell_id"],engine="godot_jolt",sha256=sha(raw),
                          tick=k,targets=inverse,canonical=old,words=targets,limits=dict(step=k,resolved=[3.5]*8,
                          mapped=[3.5]*8,ids=p["morphology"]["ordered_actuator_ids"]))
            msg=identity(source_words(response))
            assert identity(event["reply"])==identity(response) and msg==(where/("reply_%04d.json"%k)).read_bytes()
            consumed=sha(msg)
            actions.append(targets)
    assert len(run["seq"])==8 and run["hits"]>0 and run["touches"]
    tally=dict(first_frame=run["frame"],first_space=run["start"],first_motor=run["seq"],maximum_gap=run["gap"],
               nonzero=run["used"],contacts=run["hits"],touches=run["touches"],maximum_fractions=run["ratio"])
    result=evaluator.finish(memory)
    if result["landing"]["first"]:
        item=result["landing"]["first"]
        item["vertical_impulse_weight"]=item.pop("vertical_n")
    largest=max(range(265),key=lambda i:demand[i])
    traffic=dict(ask_bytes=sum(demand),largest_bytes=demand[largest],largest_command=largest,max_points=high)
    return dict(grade=result,metadata=proof,clearance=levels,access=exceptions,monitor=tally,traffic=traffic,
                balance=account(run,model)), dict(rows=rows,actions=actions)
