"""Prove metered Jolt transport, clock, geometry and replay on artificial inputs only."""

import os
from pathlib import Path
import unittest

import creature_jolt_landing as policy
import creature_jolt_landing_contract as owner
import check_creature_jolt_landing_inputs as second
from creature_command_packet import encode
from run_creature_host_caps import load
from creature_stride_transfer_jobs import divide, collect, ordered_digest, verify_join
import struct
from actuation_recovery_mechanics import RigidTree
from creature_batch import bridge
from creature_command_observation import permitted_limit
from creature_jolt_measurement import SCHEMA, FIELDS, VERSION
from creature_jolt_landing import word, value, f32
from creature_jolt_landing_monitor import Monitor, shapes
from creature_feedback_replay import source_words
import creature_jolt_landing_grade as gr
from copy import deepcopy
import hashlib
import json
import math
from creature_feedback_replay import identity
import check_creature_jolt_landing_replay as audit
from creature_feedback_session import reply_bytes
from creature_jolt_landing_contacts import solved
from creature_rapier_landing_grade import verify_start
from run_creature_feedback import check_shutdown
from check_creature_feedback import reconstruct_shutdown


def synthetic(p):
    spec = p["morphology"]["morphology_spec"]
    q = p["reset"]["qpos"]
    tree = RigidTree(spec)
    data = tree.kinematics([0., q[2], 0.], [q[4], q[6], -q[5], q[3]], q[7:])

    def actor(point, frame):
        orient = bridge._quaternion_xyzw(frame)
        return dict(p=list(map(f32, point)), xyzw=[f32(orient[k]) for k in "xyzw"], v=[0.]*3, omega=[0.]*3)

    actors = [actor(pos, rotation) for pos, rotation in zip(data["positions"], data["rotations"], strict=True)]
    population = {"floor": 100, **{b["body_id"]:101+i for i, b in enumerate(spec["bodies"])}}
    motors = []
    for k, j in enumerate(spec["joints"]):
        stops = [permitted_limit(-j["upper_limit_rad"], False), permitted_limit(-j["lower_limit_rad"], True)]
        motors.append(dict(id=j["joint_id"], enabled=True, limits=stops, velocity=0, cap=p["godot_caps"][k]))
    reset = dict(cache=[[True,False,False],[True,False,False]], counts=[0]*9,motors=[False]*8,solved=False,frames=False,solver=False)
    positions = {"torso":[0.,q[2],0.]}
    joints = []
    for i,joint in enumerate(spec["joints"]):
        a,b = joint["parent_body_id"],joint["child_body_id"]
        pivot = [u+joint["anchor_parent_m"][k] for u,k in zip(positions[a],"xyz")]
        positions[b] = [v-joint["anchor_child_m"][k] for v,k in zip(pivot,"xyz")]
        joints.append(dict(parent=population[a], child=population[b], limited=True, id=330+i, pivot=pivot,
                           axes=[[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]]))
    later = [dict(p=positions[b["body_id"]], basis=[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]])for b in spec["bodies"]]
    reset["assembly"] = dict(nominal=later, before=joints)
    reset["after"] = deepcopy(joints)
    reset["basis"] = [[list(map(f32,col)) for col in audit.axes(b)] for b in actors]
    return dict(reset=reset, step=0, space=9901, bodies=actors, solids=shapes(spec), population=population, frame=11, delta=1./600, consumed="",
                motors=motors, joints=[[f32(x), 0., 0.] for x in q[7:]])


def impact(step, member=1, positive=True):
    # One known floor / body pair in alternating native order, or an empty space.
    clock = step
    base = dict(capture_space_step_sequence=clock, read_space_step_sequence=clock,
                missing_manifold_count=0, ccd_only_manifold_count=0, point_count_mismatch_count=0,
                captured_during_active_step=True, snapshot_is_current_space_step=True,
                nonfinite_impulse_count=0, complete=True)
    hits = []
    if member:
        point = dict(manifold_point_index=0)
        for i, body in enumerate(([member, 0] if step%2 else [0, member]), 1):
            origin = [0.,.05 if body else 0.,0.]
            sign = 1. if body else -1.
            point.update({f"body{i}_instance_id":100+body, f"body{i}_jolt_id":900+body,
                          f"shape{i}_index":0,f"subshape{i}_id":4294967295,
                          f"body{i}_transform_at_detection":[origin,[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]],
                          f"point{i}_body_local_m":[0.,-origin[1],.02],
                          f"point{i}_world_m":[0.,0.,.02],
                          f"normal{i}_world_unit":[0.,sign,0.],
                          f"impulse{i}_world_ns":[0.,.02*sign if positive else 0.,0.]})
        hits.append(point)
    size = len(hits)
    return dict(frames=dict(base, schema="sporespore.godot_jolt_contact_frames.v1",
                profile_id="godot_4_7_jolt_sporespore_contact_frames_v7", reported_point_count=size,
                missing_frame_count=0, duplicate_callback_count=0, invalid_frame_count=0,
                point_limit_exceeded=False, discrete_sampling_qualified=True,
                sampling_stage="contact_detection_before_integration", points=hits),
                audit=dict(base, schema="sporespore.godot_jolt_solved_contact_telemetry.v1",
                profile_id="godot_4_7_jolt_sporespore_solved_contact_telemetry_v1",
                reported_manifold_count=size, reported_contact_point_count=size,
                exact_manifold_count=size, exact_contact_point_count=size))


def solve(p, setup, step, targets, reply, body=1):
    data = {k:v for k,v in setup.items() if k not in ("population","motors","solids","reset")}
    motors = []
    for i, (m, target) in enumerate(zip(setup["motors"],targets,strict=True)):
        torque = p["reset"]["torque"][i]
        words = [word(1/600),target^0x80000000,torque^0x80000000,torque,0,0,0,0]
        if i == 2:
            words[4:] = [p["reset"]["impulse"][i], word(.125), word(.25), word(-.125)]
        telemetry = dict(schema=SCHEMA, telemetry_sequence=step, captured_during_active_step=True,
                         snapshot_is_current_space_step=True, motor_state="velocity",
                         capture_space_step_sequence=step, read_space_step_sequence=step)
        for field, item in zip(FIELDS, words, strict=True):
            telemetry[field] = {"_f64le":struct.pack("<d",value(item)).hex()}
        row = dict(telemetry=telemetry, words=words, ordinal=i, joint_id=m["id"])
        motors.append(dict(m,velocity=target,solver=row))
    trace = []
    for i,(info,node) in enumerate(zip(p["morphology"]["morphology_spec"]["bodies"],setup["bodies"],strict=True)):
        kg = f32(info["mass_kg"])
        basis = [list(map(f32,column)) for column in audit.axes(node)]
        trace.append(dict(id=101+i, count=step, dt=f32(1./600), kg=kg, inverse=f32(1./kg),
                          gravity=[0.,f32(-9.8),0.], columns=basis,
                          **{k:node[k].copy() for k in ("p","v","omega")}))
    solver = dict(schema="sporespore.godot_jolt_solver_energy_exchange_telemetry.v2",
                  profile_id="godot_4_7_jolt_sporespore_solver_energy_exchange_telemetry_v6",
                  telemetry_sequence=step, capture_space_step_sequence=step, read_space_step_sequence=step,
                  captured_during_active_step=True, snapshot_is_current_space_step=True, collision_step_count=1,
                  ccd_active_body_count=0, update_error_bits=0, source_measurement=True, complete=True)
    data.update(step=step, frame=11+step, motors=motors, consumed=reply, contacts=impact(step,body),
                solver=solver, direct=trace)
    return data


class Archive:
    def __init__(self, payload, name=None):
        self.data = payload
        self.name = name

    def __truediv__(self, key):
        return Archive(self.data, key)

    def iterdir(self):
        return [self/k for k in self.data]

    def read_bytes(self):
        return self.data[self.name]


def exchange(core, p):
    """Synthetic replay buffers only. No physics, disk files or process launch."""
    raw = {}
    initial = synthetic(p)
    motor = policy.Session(core, p)
    meta = dict(engine="godot_jolt", name=p["name"], gravity=9.8, backend="JoltPhysicsServer3D",
                native_steps=1320, commands=264, version=VERSION, worlds=1,
                cell_id=p["cell_id"], contact_stage="contact_detection_before_integration")
    answer = ""
    controls = []
    monitor = Monitor(p)
    for t in range(265):
        if t:
            if t == 3:
                # Supply a synthetic up crossing. This is a test signal only.
                # Move the complete articulated tree so all eight axes
                # and anchors remain consistent with the new orientation.
                tilted = deepcopy(p)
                tilted["reset"]["qpos"][3:7] = [math.sqrt(.75),0.,-.5,0.]
                initial = synthetic(tilted)
            seq = [solve(p,initial,n,targets,answer,int(n in (18,27))) for n in range(5*t-4,5*t+1)]
        else:
            seq = [initial]
        s = dict(tick=t, samples=seq, consumed_reply_sha256=answer)
        inp = identity(dict(snapshot=s,cell_id=p["cell_id"],attempt=p["attempt_id"]))
        raw["ask_%04d.json"%t] = inp
        monitor.accept(s, t, evt["reply"] if t else None, answer)
        if t == 264:
            break
        evt = motor.respond(s, hashlib.sha256(inp).hexdigest())
        controls.append(identity(evt)+b"\n")
        piece = identity(source_words(evt["reply"]))
        raw["reply_%04d.json"%t] = piece
        targets = evt["reply"]["words"]
        answer = hashlib.sha256(piece).hexdigest()
    motor.close()
    assert monitor.finish()["monitor"]["contacts"] == 2
    raw["control.jsonl"] = b"".join(controls)
    return Archive(raw), meta


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load(owner.PLAN)
        cls.core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.rev, cls.attempt = cls.cfg["source_parent_commit"], "artificial"
        cls.cases, cls.bodies = second.reconstruct(cls.core, cls.rev, True, cls.attempt)
        cls.inputs = list(cls.cases.values())


class Roster(Fixture):
    def test_agreement(self):
        owner.validate_plan(self.cfg)
        second.design(self.cfg)
        self.assertEqual(sum(n for _, _, n in owner.GATES), second.TOTAL)
        for route in (True, False):
            issued = owner.fresh_packets(self.cfg, self.rev, route, self.attempt)
            received, _ = second.reconstruct(self.core, self.rev, route, self.attempt)
            self.assertEqual(encode(issued), identity(list(received.values())))
            self.assertEqual(list(owner.keys(route)), list(received))

    def test_invalid_pilot_retired(self):
        old = load(owner.PLAN.with_name("creature_jolt_landing_v1.json"))
        with self.assertRaises(ValueError):
            owner.validate_plan(old)
        with self.assertRaises(AssertionError):
            second.design(old)
        self.assertTrue({old["route"],old["id"]}.isdisjoint((self.cfg["route"],self.cfg["id"])))
        with self.assertRaises((ValueError,AssertionError)):
            owner.linked_route(self.cfg, self.rev, old["route"]+"-verification-"+"3"*32)

    def test_floor_frame_and_unloaded_direction(self):
        order = list(range(100,110))
        for step in (1,2):
            floor = 3-step
            for positive in (True,False):
                for fault in ("old_origin", "tilted", "height"):
                    item = impact(step, 2, positive)
                    point = item["frames"]["points"][0]
                    # Keep both directions opposite, both witness transforms
                    # consistent and the moving side at its original height.
                    if fault == "old_origin":
                        point[f"body{floor}_transform_at_detection"][0][1] = -.05
                        point[f"point{floor}_body_local_m"][1] = .05
                    elif fault == "height":
                        point[f"point{floor}_world_m"][1] = .000011
                        point[f"point{floor}_body_local_m"][1] = .000011
                    else:
                        # Neither horizontal component alone exceeds the limit.
                        n = [8.e-6, math.sqrt(1.-2.*(8.e-6)**2), 8.e-6]
                        point[f"normal{step}_world_unit"] = n
                        point[f"normal{floor}_world_unit"] = [-x for x in n]
                    with self.assertRaises(ValueError):
                        solved(item,step,dict(zip(order,range(10))),{})
                    with self.assertRaises(AssertionError):
                        audit.check_hit(item,step,order,{})

    def test_plane_pilot_retired(self):
        prior = load(owner.PLAN.with_name("creature_jolt_landing_v2.json"))
        with self.assertRaises(ValueError):
            owner.validate_plan(prior)
        with self.assertRaises(AssertionError):
            second.design(prior)
        self.assertTrue({prior["route"],prior["id"]}.isdisjoint((self.cfg["route"],self.cfg["id"])))
        with self.assertRaises((ValueError,AssertionError)):
            owner.linked_route(self.cfg, self.rev, prior["route"]+"-verification-"+"4"*32)

    def test_cache_isolation(self):
        from run_creature_feedback import project_configuration
        old = project_configuration({"schema_version":"locolemotion_jolt_landing_design_v2"})
        self.assertEqual(hashlib.sha256(old).hexdigest(), "341ebbe33a23430239c22ace7957e995b062c04eee13da30b681c0224b90592a")
        for other in ({}, {"schema_version":"locolemotion_rapier_landing_design_v2"}, {"schema_version":"locolemotion_wave_tail_design_v1"}):
            self.assertEqual(project_configuration(other), old)
        fresh = project_configuration(self.cfg)
        self.assertEqual(fresh, old+b"jolt_physics_3d/simulation/body_pair_contact_cache_enabled=false\n")
        self.assertEqual(hashlib.sha256(fresh).hexdigest(), owner.PROJECT_SHA)
        second.check_project(fresh)
        for bad in (old, fresh.replace(b"false",b"true"), fresh.replace(b"false",b"0"),
                    fresh.replace(b"false",b'"false"'), fresh+fresh, fresh.replace(b"\n",b"\r\n"),
                    fresh+b"jolt_physics_3d/simulation/body_pair_contact_cache_enabled.windows=true\n"):
            with self.assertRaises(AssertionError):
                second.check_project(bad)

    def test_cache_binding(self):
        from run_creature_feedback import project_configuration
        for setting in (None, {}, True, 0, "false", {"key":"wrong","enabled":False}):
            bad = dict(self.cfg,contact_cache=setting)
            with self.assertRaises(ValueError):
                project_configuration(bad)
            with self.assertRaises(ValueError):
                owner.validate_plan(bad)
            with self.assertRaises(AssertionError):
                second.design(bad)

    def test_stop_proof(self):
        from run_creature_feedback import check_shutdown
        packet = self.inputs[0]
        proof = dict(cell=packet["cell_id"], tick=4, initial=11, terminal=31, empty=32,
                     finish=34, nodes=29, remaining=0)
        msg = "LOCO_ROUTE_SHUTDOWN "+json.dumps(proof)+"\n"
        with self.assertRaises(ValueError):
            check_shutdown(msg,packet)
        with self.assertRaises(ValueError):
            check_shutdown(msg+"LOCO_ROUTE_RESULT {}\n",packet)

    def test_admission(self):
        for stamp in ("", "sdk2-rapier-landing-route-v2-verification-"+"2"*32,
                          "../sdk2-jolt-landing-route-v3-verification-"+"2"*32):
            with self.assertRaises((ValueError,AssertionError)):
                owner.linked_route(self.cfg, self.rev, stamp)

    def test_gate(self):
        for route in (True,False):
            ids = owner.keys(route)
            untouched = dict(project={"project.godot":owner.PROJECT_SHA},
                             schema_version=owner.ATTEMPT,zero_world_gate_passed=True,route=route,
                             safety_controls={a:n for a,_,n in owner.GATES},adapter_controls=ids,
                             packets={k:"a"*64 for k in ids}, dispositions={k:"not_started" for k in ids},
                             physical_started=False,started_cells=[],observations={},
                             runtime_probes={"identity-godot_jolt":owner.expected_id(False),
                                             "identity-godot_jolt_metered":owner.expected_id(True)})
            owner.matches_gate(untouched)
            for field, bad in [("packets",{}),("safety_controls",{}),("route",not route),
                               ("runtime_probes",{}),("physical_started",True),("observations",{"bad":1}),
                               ("adapter_controls",{}),("zero_world_gate_passed",False),("project",{}),
                               ("project",{"project.godot":"341ebbe33a23430239c22ace7957e995b062c04eee13da30b681c0224b90592a"})]:
                with self.assertRaises(ValueError):
                    owner.matches_gate(dict(untouched,**{field:bad}))

    def test_workers(self):
        for route in (True,False):
            names = list(owner.keys(route))
            blocks = divide(names, route, landing=True)
            self.assertEqual([len(p) for p in blocks], [4 if route else 14]*4)
            rows = [{k:dict(count=264, grade={}, trace=None,signals=[None]*265) for k in g} for g in blocks]
            result = collect(names,route,rows,landing=True)
            self.assertEqual(list(result), names)
            expected = ordered_digest(result)
            payload = dict(order=names, cells={k:dict(request=dict(schema_version=policy.SCHEMA),
                           report={}, packet_sha256=k) for k in names})
            proof = dict(partition=dict(outputs=expected), route=route, verified={k:{} for k in names},
                         controls=len(names)*264)
            record = dict(observations=proof["verified"], packets={k:k for k in names})

            def recheck():
                return verify_join(proof, record, payload, rows, lean=False, timed=False, plant=False,
                                   tail=False, landing=True, metered=True)

            self.assertEqual(recheck(), expected)
            with self.assertRaises(AssertionError):
                collect(names,route,rows)
            payload["cells"][names[-1]]["request"]["schema_version"] = "locolemotion_rapier_landing_input_v2"
            with self.assertRaises(AssertionError):
                recheck()
            payload["cells"][names[-1]]["request"]["schema_version"] = policy.SCHEMA
            rows[0][names[0]]["count"] = 1440
            with self.assertRaises(AssertionError):
                recheck()

    def test_cases(self):
        self.assertEqual(len(self.inputs), 16)
        self.assertEqual([p["assignment"]["pose"] for p in self.inputs], [4]*8+[7]*8)
        for p in self.inputs:
            self.assertEqual(p["reset"]["qpos"], second.Q[p["assignment"]["pose"]-4])
            self.assertEqual(p["reset"]["qvel"], [0.]*14)
            self.assertEqual(p["reset"]["qvel_words"], [0]*14)
            c = self.bodies[p["assignment"]["body"]]
            caps = zip(p["godot_caps"], p["reset"]["torque"], p["reset"]["impulse"], strict=True)
            for x, m in zip(caps, c["compiled"]["morphology"]["morphology_spec"]["actuators"]):
                self.assertEqual(x, second.maximum(m))
                self.assertLessEqual(value(x[1])*policy.DT*5, m["maximum_impulse_nms"])
                self.assertLessEqual(value(x[0])*5, m["maximum_impulse_nms"])
                self.assertLessEqual(value(x[2])*5, m["maximum_impulse_nms"])
                self.assertEqual(word(value(x[1])*policy.DT),x[2])

    def test_source_mutation(self):
        for k in ("id","route","steps","seed","solver_hz","frequency","controller_sha256",
                  "reader_schedule","gate_only_controls","main_controls","gates","source_pins"):
            alt = dict(self.cfg)
            alt[k] = [] if k=="source_pins" else None
            with self.assertRaises((TypeError,ValueError,AssertionError)):
                owner.validate_plan(alt)
            with self.assertRaises((TypeError,ValueError,AssertionError)):
                second.design(alt)

    def test_marker(self):
        p = self.inputs[0]
        for x in (0., float("inf"), -1., 1e-9):
            with self.assertRaises(ValueError):
                policy.impulse(x)
        for t, ticket, speeds in [(0,"a"*64,[3.51]*8),(0,"a"*64,[0.]*7),(264,"a"*64,[0.]*8),
                                  (False,"a"*64,[0.]*8),(0,"a"*64,[math.nan]*8),(12,"bad",[.1]*8)]:
            with self.assertRaises(ValueError):
                policy.reply(p,t,ticket,speeds)


def witness(p, initial, step):
    limits = [second.maximum(a) for a in p["morphology"]["morphology_spec"]["actuators"]]
    replica = dict(caps=limits, seq=[], used=[0]*8, ratio=[0.]*8, seen={}, gap=0., touches=[], hits=0)
    rows = []
    original = Monitor(p)
    trial = p["morphology"]["morphology_spec"]
    for data,ticket,words in ((initial,"",[0]*8),(step,"c"*64,[word(-.25)]*8)):
        loaded, points = original.solve(data,words,ticket)
        _,support,coords,amount = audit.read_sample(data,words,ticket,rows,replica,trial)
        if not data["step"]:
            first = audit.reset(p,dict(data,points=[]))
            assert first==original.levels
        assert loaded==support and points==list(zip(coords,amount,strict=True))
    return loaded, points


class Evidence(Fixture):
    def test_order_and_zero(self):
        p = self.inputs[1]
        initial = synthetic(p)
        for step in (1,2,3,4):
            for number in range(10):
                for loaded in (True, False):
                    record = impact(step,number,loaded)
                    indices = list(range(100,110))
                    actual = solved(record,step,dict(zip(indices,range(10))),{})
                    contacts, bearing, coords, weights = audit.check_hit(record,step,indices,{})
                    self.assertEqual(actual,(bearing,list(zip(coords,weights,strict=True)),contacts))
                    self.assertEqual(contacts,[number] if number else [])
                    self.assertEqual(bearing,[number] if number and loaded else [])
                    self.assertEqual(weights,[.02] if number and loaded else [])
        frame = solve(p,initial,1,[word(-.25)]*8,"c"*64)
        self.assertEqual(witness(p,initial,frame),([1],[([0.,-.02,0.],.02)]))

        # The native unsigned sentinel is 4294967295. Do not treat a
        # negative identifier on either side as an alternate encoding.
        for step in (1, 2):
            for surface in (1, 2):
                for invalid in (-1, -2147483648):
                    record = impact(step, 8)
                    record["frames"]["points"][0][f"subshape{surface}_id"] = invalid
                    with self.assertRaises(ValueError):
                        solved(record, step, dict(zip(indices, range(10))), {})
                    with self.assertRaises(AssertionError):
                        audit.check_hit(record, step, indices, {})

        # When local X is zero, changing only the X column preserves the
        # reported point. Exercise both body orders and both frame readers.
        for n in (1, 2):
            key = f"body{n}_transform_at_detection"
            for invalid in ([-1.,0.,0.], [0.,1.,0.], [0.,0.,1.],
                            [.6,.8,0.], [.6,0.,.8], [-.6,.8,0.]):
                record = impact(n,1)
                record["frames"]["points"][0][key][1] = invalid
                with self.assertRaises(ValueError):
                    solved(record,n,dict(zip(indices,range(10))),{})
                with self.assertRaises(AssertionError):
                    audit.check_hit(record,n,indices,{})
            rotated = impact(n,1)
            hit = rotated["frames"]["points"][0]
            hit[key][1:] = [[.6,0.,-.8], [0.,1.,0.], [.8,0.,.6]]
            hit[f"point{n}_body_local_m"] = [-.016,-.05,.012]
            self.assertEqual(solved(rotated,n,dict(zip(indices,range(10))),{}), ([1],[([0.,-.02,0.],.02)],[1]))
            self.assertEqual(audit.check_hit(rotated,n,indices,{}), ([1],[1],[[0.,-.02,0.]],[.02]))

        # Keep both impulse witnesses and sum on the moving side before
        # calling a body loaded. Preserve the positive weight separately.
        for n in (1,2):
            for y in (-.01,-.02,-.03):
                record = impact(n,1)
                duplicate = deepcopy(record["frames"]["points"][0])
                duplicate["manifold_point_index"] = 1
                duplicate["impulse1_world_ns"][1] = y if n==1 else -y
                duplicate["impulse2_world_ns"][1] = -duplicate["impulse1_world_ns"][1]
                record["frames"]["points"].append(duplicate)
                record["frames"]["reported_point_count"] = 2
                record["audit"].update(reported_contact_point_count=2,exact_contact_point_count=2)
                expected = [1] if y>-.02 else []
                self.assertEqual(solved(record,n,dict(zip(indices,range(10))),{}),
                                 (expected,[([0.,-.02,0.],.02)],[1]))
                self.assertEqual(audit.check_hit(record,n,indices,{}),([1],expected,[[0.,-.02,0.]],[.02]))

    def test_poses(self):
        packets,_ = second.reconstruct(self.core,self.rev,False,self.attempt)
        for p in packets.values():
            initial = synthetic(p)
            q = dict(initial, points=[])
            self.assertEqual(audit.reset(p,q),verify_start(p,q))
            q["bodies"][0]["xyzw"] = [-v for v in q["bodies"][0]["xyzw"]]
            self.assertEqual(audit.reset(p,q),verify_start(p,q))

            # Only the metered Jolt packet may recover a quaternion from a
            # basis in either hemisphere. Keep the Rapier journal rule.
            w, x, y, z = p["reset"]["qpos"][3:7]
            q["bodies"][0]["xyzw"] = list(map(f32, [-x, -z, y, -w]))
            self.assertEqual(audit.reset(p,q),verify_start(p,q))
            with self.assertRaises(AssertionError):
                audit.reset(dict(p, host="rapier_parry", schema_version="locolemotion_rapier_landing_input_v2"), q)

    def test_signs(self):
        p = self.inputs[0]
        for sign in (0., -0., 3.5, -3.5):
            item = policy.reply(p,0,"d"*64,[sign]*8)
            self.assertEqual(item["words"],[word(sign)^0x80000000]*8)
            self.assertEqual([word(x) for x in item["targets"]],item["words"])
            self.assertEqual([word(x) for x in item["canonical"]],[word(sign)]*8)
            self.assertEqual(item["engine"],"godot_jolt")
            self.assertEqual(identity(source_words(item)),reply_bytes(p,item))

    def test_monitor(self):
        for path,wrong in (
                (["reset","space"], 0),
                (["reset","reset","assembly","before",1,"parent"], 100),
                (["reset","reset","assembly","nominal",2,"p"], [.5,.6,.7]),
                (["reset","reset","assembly","nominal",8,"basis",1], [1.,0.,0.]),
                (["reset","reset","after",0,"child"], 100),
                (["reset","reset","after",1,"pivot"], [1.,1.,1.]),
                (["reset","reset","after",5,"axes",2], [0.,0.,-1.]),
                (["reset","reset","after",6,"limited"], False),
                (["reset","reset","after",7,"id"], 330),
                (["reset","reset","counts",8], False),
                (["reset","reset","counts",0], 1),
                (["reset","reset","basis",3,2], [0.,0.,0.]),
                (["reset","reset","frames"], True),
                (["reset","reset","solved"], True),
                (["reset","reset","solver"], True),
                (["reset","reset","motors",7], True),
                (["sample","space"], 9902),
                (["sample","direct"], []),
                (["sample","direct",2,"id"], 104),
                (["sample","direct",7,"count"], 2),
                (["sample","direct",8,"count"], 0),
                (["sample","direct",8,"count"], True),
                (["sample","direct",0,"dt"], 1./120),
                (["sample","direct",5,"gravity"], [0.,-9.81,0.]),
                (["sample","direct",3,"kg"], 0.),
                (["sample","direct",4,"inverse"], 0.),
                (["sample","direct",1,"p"], [1.,1.,1.]),
                (["sample","direct",7,"v",1], .1),
                (["sample","direct",7,"omega",2], .2),
                (["sample","direct",4,"columns",1], [0.,0.,0.]),
                (["sample","joints",0,0], -.14),
                (["sample","joints",1,1], -.14),
                (["sample","joints",2,2], .01),
                (["sample","solver","schema"], "foreign"),
                (["sample","solver","profile_id"], "unknown"),
                (["sample","solver","source_measurement"], 1),
                (["sample","solver","collision_step_count"], 2),
                (["sample","solver","capture_space_step_sequence"], 2),
                (["sample","solver","read_space_step_sequence"], 2),
                (["sample","solver","telemetry_sequence"], 2),
                (["sample","solver","captured_during_active_step"], False),
                (["sample","solver","snapshot_is_current_space_step"], False),
                (["sample","solver","update_error_bits"], 1),
                (["sample","solver","ccd_active_body_count"], 1)):
            with self.subTest(path=path,wrong=wrong):
                bad_sample(path,wrong)(self)
        p = self.inputs[0]
        raw = synthetic(p)
        first = dict(samples=[raw],tick=0,consumed_reply_sha256="")
        for obs,slot,reply,key in ((first,1,None,""),(first,0,None,"x"),
                (dict(first,samples=[]),0,None,""),(dict(first,tag=1),0,None,"")):
            with self.assertRaises(ValueError):
                Monitor(p).accept(obs,slot,reply,key)
        run = Monitor(p)
        run.accept(first,0,None,"")
        with self.assertRaises(ValueError):
            run.finish()
        with self.assertRaises(ValueError):
            run.block(first,0,[0]*8,"")
        step = solve(p,raw,1,[word(-.25)]*8,"d"*64)
        with self.assertRaises(ValueError):
            run.accept(dict(samples=[step]*4,tick=1,consumed_reply_sha256="d"*64),
                       1,dict(words=[word(-.25)]*8,tick=0),"d"*64)

    def test_shutdown(self):
        p = self.inputs[0]
        good = dict(initial=17,terminal=1337,empty=1339,finish=1341,cell=p["cell_id"],tick=264,nodes=29,remaining=0)
        for i in range(1,9):
            obs = dict(good,empty=1337+i,finish=1339+i)
            msg = "LOCO_ROUTE_SHUTDOWN " + json.dumps(obs) + "\nLOCO_ROUTE_RESULT {}\n"
            check_shutdown(msg,p)
            reconstruct_shutdown(msg,p)
        for k,v in (("terminal",281),("tick",1320),("empty",1346),("initial",18),("cell",""),
                    ("remaining",1),("nodes",28),("finish",1342)):
            msg = "LOCO_ROUTE_SHUTDOWN " + json.dumps(dict(good,**{k:v})) + "\nLOCO_ROUTE_RESULT {}\n"
            with self.assertRaises(ValueError):
                check_shutdown(msg,p)
            with self.assertRaises(AssertionError):
                reconstruct_shutdown(msg,p)


def bad_sample(path, value):
    def check(test):
        p = test.inputs[0]
        base = synthetic(p)
        words = [word(-.25)]*8
        step = solve(p,base,1,words,"c"*64)
        subject = base if path[0]=="reset" else step
        for k in path[1:-1]:
            subject = subject[k]
        assert identity(subject[path[-1]]) != identity(value)
        subject[path[-1]] = value
        model = p["morphology"]["morphology_spec"]
        live = Monitor(p)
        with test.assertRaises((ValueError,KeyError,TypeError)):
            live.solve(base,[0]*8,"")
            live.solve(step,words,"c"*64)
        mirror = dict(caps=[second.maximum(m) for m in model["actuators"]],seq=[],used=[0]*8,
                      ratio=[0.]*8,seen={},gap=0.,touches=[],hits=0)
        rows = []
        with test.assertRaises((AssertionError,KeyError,TypeError)):
            audit.read_sample(base,[0]*8,"",rows,mirror,model)
            audit.reset(p,dict(base,points=[]))
            audit.read_sample(step,words,"c"*64,rows,mirror,model)
    return check


CORRUPT = [
    (["reset", "frame"], -1),
    (["reset", "delta"], 0.008333333333333333),
    (["reset", "step"], 2),
    (["reset", "consumed"], "changed"),
    (["reset", "bodies"], []),
    (["reset", "motors"], []),
    (["reset", "joints"], []),
    (["reset", "bodies", 5,"p"], [0,1]),
    (["reset", "bodies", 5,"omega"], [0,0,False]),
    (["reset", "bodies", 5,"v"], [0,0]),
    (["reset", "bodies", 5,"xyzw"], [0,0,0,0]),
    (["reset", "motors", 3,"velocity"], 88888),
    (["reset", "motors", 3,"id"], ""),
    (["reset", "motors", 3,"cap"], 0),
    (["reset", "motors", 3,"enabled"], False),
    (["reset", "motors", 3,"limits"], [0,0]),
    (["reset", "joints", 6,2], -0.001),
    (["sample", "frame"], -1),
    (["sample", "delta"], 0.008333333333333333),
    (["sample", "step"], 2),
    (["sample", "consumed"], "changed"),
    (["sample", "bodies"], []),
    (["sample", "motors"], []),
    (["sample", "joints"], []),
    (["sample", "bodies", 5,"p"], [0,1]),
    (["sample", "bodies", 5,"omega"], [0,0,False]),
    (["sample", "bodies", 5,"v"], [0,0]),
    (["sample", "bodies", 5,"xyzw"], [0,0,0,0]),
    (["sample", "motors", 3,"velocity"], 88888),
    (["sample", "motors", 3,"id"], ""),
    (["sample", "motors", 3,"cap"], 0),
    (["sample", "motors", 3,"enabled"], False),
    (["sample", "motors", 3,"limits"], [0,0]),
    (["sample", "joints", 6,2], -0.001),
    (["reset", "population"], {}),
    (["reset", "solids", 0], ["box",0,word(20.),word(.1),word(20.)]),
    (["reset", "solids", 0,0], "box"),
    (["reset", "solids", 0,2], word(-1.)),
    (["reset", "solids", 0,4], word(.05)),
    (["reset", "solids", 0,6], word(-.05)),
    (["reset", "solids", 0,8], word(-1.)),
    (["reset", "solids", 0,18], word(.05)),
    (["reset", "solids", 0,28], word(-1.)),
    (["reset","reset","cache"], []),
    (["reset","reset","cache",0], [True,False]),
    (["reset","reset","cache",1], [True,False,False,False]),
    (["reset","reset","cache",0,0], False),
    (["reset","reset","cache",1,0], False),
    (["reset","reset","cache",0,1], True),
    (["reset","reset","cache",1,1], True),
    (["reset","reset","cache",0,2], True),
    (["reset","reset","cache",1,2], True),
    (["reset","reset","cache",0,1], 0),
    (["reset","reset","cache",1,2], 0),
    (["reset","reset","cache",0,0], 1),
    (["reset", "solids"], []),
    (["reset", "population", "floor"], 101),
    (["reset", "solids", 1,1], 24),
    (["reset", "solids", 6,2], 999),
    (["reset", "bodies", 0,"p", 1], 0.1),
    (["reset", "bodies", 7,"p", 0], 0.2),
    (["reset", "joints", 0,0], 0.1),
    (["sample", "motors", 3,"solver", "ordinal"], 7),
    (["sample", "motors", 3,"solver", "joint_id"], "other"),
    (["sample", "motors", 3,"solver", "words"], []),
    (["sample", "motors", 3,"solver", "telemetry"], {}),
    (["sample", "motors", 3,"solver", "telemetry", "captured_during_active_step"], False),
    (["sample", "motors", 3,"solver", "telemetry", "snapshot_is_current_space_step"], False),
    (["sample", "motors", 3,"solver", "telemetry", "schema"], "old"),
    (["sample", "motors", 3,"solver", "telemetry", "motor_state"], "off"),
    (["sample", "motors", 3,"solver", "telemetry", "capture_space_step_sequence"], 18),
    (["sample", "motors", 3,"solver", "telemetry", "read_space_step_sequence"], 18),
    (["sample", "motors", 3,"solver", "telemetry", "telemetry_sequence"], 0),
    (["sample", "motors", 3,"solver", "telemetry", "solver_step_s", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 0], 17),
    (["sample", "motors", 3,"solver", "telemetry", "target_angular_velocity_rad_s", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 1], 17),
    (["sample", "motors", 3,"solver", "telemetry", "min_torque_limit_nm", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 2], 17),
    (["sample", "motors", 3,"solver", "telemetry", "max_torque_limit_nm", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 3], 17),
    (["sample", "motors", 3,"solver", "telemetry", "signed_motor_impulse_nms", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 4], 17),
    (["sample", "motors", 3,"solver", "telemetry", "positive_motor_work_j", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 5], 17),
    (["sample", "motors", 3,"solver", "telemetry", "absorbed_motor_work_j", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 6], 17),
    (["sample", "motors", 3,"solver", "telemetry", "net_motor_work_j", "_f64le"], "000000000000f03f"),
    (["sample", "motors", 3,"solver", "words", 7], 17),
    (["sample", "contacts", "audit", "schema"], "old"),
    (["sample", "contacts", "audit", "profile_id"], "wrong"),
    (["sample", "contacts", "audit", "complete"], False),
    (["sample", "contacts", "audit", "snapshot_is_current_space_step"], False),
    (["sample", "contacts", "audit", "captured_during_active_step"], False),
    (["sample", "contacts", "audit", "capture_space_step_sequence"], 18),
    (["sample", "contacts", "audit", "read_space_step_sequence"], 18),
    (["sample", "contacts", "audit", "missing_manifold_count"], 1),
    (["sample", "contacts", "audit", "ccd_only_manifold_count"], 1),
    (["sample", "contacts", "audit", "nonfinite_impulse_count"], 1),
    (["sample", "contacts", "audit", "point_count_mismatch_count"], 1),
    (["sample", "contacts", "frames", "schema"], "old"),
    (["sample", "contacts", "frames", "profile_id"], "wrong"),
    (["sample", "contacts", "frames", "complete"], False),
    (["sample", "contacts", "frames", "snapshot_is_current_space_step"], False),
    (["sample", "contacts", "frames", "captured_during_active_step"], False),
    (["sample", "contacts", "frames", "capture_space_step_sequence"], 18),
    (["sample", "contacts", "frames", "read_space_step_sequence"], 18),
    (["sample", "contacts", "frames", "missing_manifold_count"], 1),
    (["sample", "contacts", "frames", "ccd_only_manifold_count"], 1),
    (["sample", "contacts", "frames", "nonfinite_impulse_count"], 1),
    (["sample", "contacts", "frames", "point_count_mismatch_count"], 1),
    (["sample", "contacts", "audit", "exact_manifold_count"], 0),
    (["sample", "contacts", "audit", "exact_contact_point_count"], 0),
    (["sample", "contacts", "audit", "reported_contact_point_count"], 0),
    (["sample", "contacts", "audit", "reported_manifold_count"], False),
    (["sample", "contacts", "frames", "reported_point_count"], True),
    (["sample", "contacts", "frames", "sampling_stage"], "predicted"),
    (["sample", "contacts", "frames", "missing_frame_count"], 1),
    (["sample", "contacts", "frames", "duplicate_callback_count"], 1),
    (["sample", "contacts", "frames", "invalid_frame_count"], 1),
    (["sample", "contacts", "frames", "discrete_sampling_qualified"], False),
    (["sample", "contacts", "frames", "point_limit_exceeded"], True),
    (["sample", "contacts", "frames", "points"], []),
    (["sample", "contacts", "frames", "points", 0,"manifold_point_index"], 1),
    (["sample", "contacts", "frames", "points", 0,"body1_instance_id"], 3),
    (["sample", "contacts", "frames", "points", 0,"body2_instance_id"], 104),
    (["sample", "contacts", "frames", "points", 0,"body1_jolt_id"], -1),
    (["sample", "contacts", "frames", "points", 0,"body2_jolt_id"], 901),
    (["sample", "contacts", "frames", "points", 0,"shape1_index"], 2),
    (["sample", "contacts", "frames", "points", 0,"shape2_index"], True),
    (["sample", "contacts", "frames", "points", 0,"subshape1_id"], "bad"),
    (["sample", "contacts", "frames", "points", 0,"normal1_world_unit"], [0,-1,0]),
    (["sample", "contacts", "frames", "points", 0,"normal2_world_unit"], [0,1,0]),
    (["sample", "contacts", "frames", "points", 0,"impulse1_world_ns"], [0,-0.02,0]),
    (["sample", "contacts", "frames", "points", 0,"impulse2_world_ns"], [0,0.04,0]),
    (["sample", "contacts", "frames", "points", 0,"point1_world_m"], [-0.2,0,0.02]),
    (["sample", "contacts", "frames", "points", 0,"point2_body_local_m"], [0.2,0.05,0.02]),
    (["sample", "contacts", "frames", "points", 0,"body1_transform_at_detection"], []),
    (["sample", "contacts", "frames", "points", 0,"body2_transform_at_detection"], []),
]

for index, (field, value_at) in enumerate(CORRUPT):
    setattr(Evidence, 'test_refuse_%03d_%s' % (index, '_'.join(map(str,field))),bad_sample(field,value_at))


class Exchange(Fixture):
    def test_both_readers(self):
        for i in (4,10):
            p = self.inputs[i]
            c = self.bodies[p["assignment"]["body"]]
            store, meta = exchange(self.core,p)
            owner_case, signals = gr.case(store,p,meta,self.core)
            recovered, history = audit.read_case(store,p,c,meta)
            self.assertEqual(identity(owner_case),identity(recovered))
            ledger = owner_case["balance"]
            self.assertEqual(ledger["points"],2)
            self.assertEqual(ledger["solved_ns"],.04)
            self.assertEqual(ledger["absolute_by_presence"]["free"][0],1318)
            self.assertEqual(ledger["absolute_by_presence"]["contact"][0],2)
            self.assertEqual(ledger["ccd_steps"],0)
            self.assertEqual(ledger["incomplete_energy_steps"],0)
            self.assertEqual(owner_case["grade"]["failure_codes"],["initial_load"])
            self.assertEqual(signals["state"],history["rows"])
            self.assertEqual(signals["words"],history["actions"])
            for key in ("reply_0000.json","ask_0001.json","control.jsonl"):
                before = store.data[key]
                store.data[key] = b"{}"
                with self.assertRaises((ValueError,AssertionError,KeyError)):
                    gr.case(store,p,meta,self.core)
                with self.assertRaises((ValueError,AssertionError,KeyError)):
                    audit.read_case(store,p,c,meta)
                store.data[key] = before
