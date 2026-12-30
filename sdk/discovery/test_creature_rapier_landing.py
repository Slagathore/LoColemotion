"""Prove prepared-drop transport, clock, geometry and replay on artificial inputs only."""

import os
from pathlib import Path
import unittest

import creature_rapier_landing as policy
import creature_rapier_landing_contract as owner
import check_creature_rapier_landing_inputs as second
from creature_command_packet import encode
from run_creature_host_caps import load
from creature_stride_transfer_jobs import divide, collect, ordered_digest, verify_join
from actuation_recovery_mechanics import RigidTree
from creature_batch import bridge
from creature_rapier_landing import word, value, f32
import creature_rapier_landing_grade as gr
def synthetic(p):
    spec = p["morphology"]["morphology_spec"]
    q = p["reset"]["qpos"]
    tree = RigidTree(spec)
    data = tree.kinematics([0., q[2], 0.], [q[4], q[6], -q[5], q[3]], q[7:])

    def actor(point, frame):
        orient = bridge._quaternion_xyzw(frame)
        return dict(p=list(map(f32, point)), xyzw=[f32(orient[k]) for k in "xyzw"], v=[0.]*3, omega=[0.]*3)

    actors = [actor(pos, rotation) for pos, rotation in zip(data["positions"], data["rotations"], strict=True)]
    ids = p["morphology"]["ordered_actuator_ids"]
    motors = [dict(id=k, target=0, force=pair[1], damping=word(10.), stiffness=0, impulse=0.,
                   small_cap=word(f32(value(pair[1])*f32(1./600)/16)))
              for k, pair in zip(ids, p["reset"]["force"], strict=True)]
    return dict(step=0, floor=dict(kind="halfspace", origin=[0.]*3, axis=[0.,1.,0.], fixed=True),
                bodies=actors, points=[], motors=motors, joints=[[f32(x), 0., 0.] for x in q[7:]])

from copy import deepcopy
import hashlib
import json
import math
from creature_feedback_replay import identity
import check_creature_rapier_landing_replay as audit


def point_fixture(state, impulse=.5):
    # A persistent point and a selected contact with known solver parameters.
    # These witnesses only exercise the reader. No engine computes this impulse.
    pos = state["bodies"][0]["p"]
    tip = [pos[0], pos[1], pos[2]]
    return dict(body=1, manifold=0, point=0, body_first=True, enabled=True, count=1, last=0.,
                gap=pos[1], normal=[0.,1.,0.], ground=[pos[0], 0., pos[2]],
                local=[0.,0.,0.], impulse=f32(impulse),
                solver=dict(slot=0, id=0, mid=[pos[0], f32(tip[1]/2), pos[2]],
                            dist=pos[1], mu=f32(.95), restitution=0., incoming=0.))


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
    step = synthetic(p)
    motor = policy.Session(core, p)
    meta = dict(mass_kg=[f32(v["mass_kg"]) for v in p["morphology"]["morphology_spec"]["bodies"]],
                body_ids=p["morphology"]["ordered_body_ids"], engine=policy.HOST, name=p["name"], clock_bits=word(policy.DT),
                iterations=16, pgs=3, stabilization=5, gravity=[0., f32(-9.8), 0.], friction=f32(.95),
                force_projection=p["reset"]["force"], descriptor_sha256=p["descriptor_sha256"],
                worlds=1, native_steps=1320, cell_id=p["cell_id"], contact_stage="post_pipeline")
    answer, previous = "", None
    controls = []
    for t in range(265):
        if t:
            for m, b in zip(step["motors"], targets, strict=True):
                m["target"] = b
            if t == 3:
                # Supply a synthetic up crossing. This is a test signal only.
                fixture = deepcopy(p)
                fixture["reset"]["qpos"][3:7] = [math.sqrt(.75), 0., -.5, 0.]
                step["bodies"] = synthetic(fixture)["bodies"]
            seq = [dict(step,step=n) for n in range(5*t-4,5*t+1)]
            if t in (4,6):
                seq[2]["points"] = [point_fixture(seq[1], .01)]
        else:
            seq = [step]
        s = dict(tick=t, samples=seq, previous_update=previous, consumed_reply_sha256=answer)
        inp = identity(dict(snapshot=s,cell_id=p["cell_id"],attempt=p["attempt_id"]))
        raw["ask_%04d.json"%t] = inp
        if t == 264:
            break
        evt = motor.respond(s, hashlib.sha256(inp).hexdigest())
        controls.append(identity(evt)+b"\n")
        piece = identity(evt["reply"])
        raw["reply_%04d.json"%t] = piece
        targets = evt["reply"]["words"]
        answer = hashlib.sha256(piece).hexdigest()
        previous = dict(tick=t, integrations=5, applications=40)
    motor.close()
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
        # Comparison 68 bound every discovery module at b5266b49. Both
        # validators must refuse that declaration against a larger checkout.
        # Exercise packet construction on a separate, non-runnable fixture.
        self.assertEqual(hashlib.sha256(owner.PLAN.read_bytes()).hexdigest(),
                         "d337151c7afab5a2b60c700e8e5d0569d17f0a8462d2edc0c1c81cc75f9318be")
        frozen = sorted(row["path"] for row in self.cfg["source_pins"]
                        if Path(row["path"]).parent == Path("sdk/discovery") and row["path"].endswith(".py"))
        self.assertEqual(hashlib.sha256("\n".join(frozen).encode()).hexdigest(),
                         "584757212f113069459bf86f51275ac08ba541b02ea3390ca70a2f9f796c23b5")
        current = {p.relative_to(owner.ROOT).as_posix(): p for p in owner.D.glob("*.py")}
        self.assertTrue(set(frozen) <= current.keys())
        added = sorted(current.keys() - set(frozen))
        self.assertTrue(added)
        with self.assertRaisesRegex(ValueError, "Incomplete files"):
            owner.validate_plan(self.cfg)
        with self.assertRaises(AssertionError):
            second.design(self.cfg)

        extra = [dict(path=k, sha256=hashlib.sha256(current[k].read_bytes()).hexdigest(),
                      byte_length=current[k].stat().st_size) for k in added]
        trial = dict(self.cfg, source_pins=sorted(self.cfg["source_pins"] + extra, key=lambda r: r["path"]),
                     binding_digest="0"*64)
        owner.validate_plan(trial)
        second.design(trial)
        self.assertEqual(sum(n for _, _, n in owner.GATES), second.TOTAL)
        for route in (True, False):
            issued = owner.fresh_packets(trial, self.rev, route, self.attempt)
            received, _ = second.reconstruct(self.core, self.rev, route, self.attempt)
            self.assertEqual(encode(issued), identity(list(received.values())))
            self.assertEqual(list(owner.keys(route)), list(received))

    def test_admission(self):
        for stamp in ("", "sdk2-cpu-landing-route-v1-verification-"+"2"*32,
                          "../sdk2-rapier-landing-route-v2-verification-"+"2"*32):
            with self.assertRaises((ValueError,AssertionError)):
                owner.linked_route(self.cfg, self.rev, stamp)

    def test_gate(self):
        for route in (True,False):
            ids = owner.keys(route)
            untouched = dict(schema_version=owner.ATTEMPT,zero_world_gate_passed=True,route=route,
                             safety_controls={a:n for a,_,n in owner.GATES},adapter_controls=ids,
                             packets={k:"a"*64 for k in ids}, dispositions={k:"not_started" for k in ids},
                             physical_started=False,started_cells=[],observations={},
                             runtime_probes={"identity-godot_jolt":owner.expected_id(False),
                                             "identity-godot_jolt_metered":owner.expected_id(True)})
            owner.matches_gate(untouched)
            for field, bad in [("packets",{}),("safety_controls",{}),("route",not route),
                               ("runtime_probes",{}),("physical_started",True),("observations",{"bad":1}),
                               ("adapter_controls",{}),("zero_world_gate_passed",False)]:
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
                                   tail=False, landing=True)

            self.assertEqual(recheck(), expected)
            with self.assertRaises(AssertionError):
                collect(names,route,rows)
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
            for x, m in zip(p["reset"]["force"], c["compiled"]["morphology"]["morphology_spec"]["actuators"]):
                self.assertEqual(x, second.maximum(m))
                self.assertLessEqual(value(x[1])*policy.DT*5, m["maximum_impulse_nms"])
                self.assertLessEqual(f32(value(x[1])*policy.DT/16)*80, m["maximum_impulse_nms"])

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
                policy.forces(dict(maximum_impulse_nms=x, maximum_target_speed_rad_s=3.5))
        for t, ticket, speeds in [(0,"a"*64,[3.51]*8),(0,"a"*64,[0.]*7),(264,"a"*64,[0.]*8),
                                  (False,"a"*64,[0.]*8),(0,"a"*64,[math.nan]*8),(12,"bad",[.1]*8)]:
            with self.assertRaises(ValueError):
                policy.reply(p,t,ticket,speeds)


class Geometry(Fixture):
    def check_rotating_hinges(self, p):
        # A common spin disappears in the relative rate. The added turn
        # follows the tilted limb, so world Z alone gives the wrong answer.
        row = synthetic(p)
        row["step"] = 1320
        for b in row["bodies"]:
            b["omega"] = [.25, -.5, 1.]
        for leg in range(4):
            i = 2*leg
            upper = row["bodies"][i+1]
            lower = row["bodies"][i+2]
            axis = [r[2] for r in audit.axes(upper)]
            rate = (leg-1.5)*.5
            lower["omega"] = [f32(v+rate*x) for v, x in zip(upper["omega"], axis)]
            row["joints"][i+1][1] = rate
            upper["xyzw"] = [-v for v in upper["xyzw"]]
        self.assertEqual(gr.inspect(p, row, 1320, [0]*8), ([], []))
        audit.read_sample(p, row, 1320, [0]*8)
        for index in range(8):
            for axis in range(3):
                with self.subTest(stale=index, component=axis):
                    alt = deepcopy(row)
                    alt["joints"][index][axis] = f32(alt["joints"][index][axis]+.0005)
                    with self.assertRaises(ValueError):
                        gr.inspect(p, alt, 1320, [0]*8)
                    with self.assertRaises(AssertionError):
                        audit.read_sample(p, alt, 1320, [0]*8)
        stale = deepcopy(row)
        stale["bodies"][3]["p"][0] = f32(stale["bodies"][3]["p"][0]+.01)
        with self.assertRaises(ValueError):
            gr.inspect(p, stale, 1320, [0]*8)
        with self.assertRaises(AssertionError):
            audit.read_sample(p, stale, 1320, [0]*8)

    def test_poses(self):
        for p in (self.inputs[0], self.inputs[-1]):
            self.check_rotating_hinges(p)
        packets, _ = second.reconstruct(self.core, self.rev, False, self.attempt)
        for key, p in packets.items():
            sample = synthetic(p)
            self.assertEqual(gr.inspect(p, sample, 0, [0]*8), ([],[]))
            first = gr.verify_start(p, sample)
            self.assertEqual(first, audit.reset(p, sample))
            self.assertEqual(first.index(min(first)), 0 if p["assignment"]["pose"] < 6 else 7)
            self.assertLess(abs(min(first)-.005), 1e-6)

    def test_plane_identity(self):
        p = self.inputs[0]
        row = synthetic(p)
        for field, value in (("fixed", False), ("fixed", 1), ("kind", "cuboid"),
                             ("origin", [0., -f32(.05), 0.]), ("axis", [f32(1.e-7), 1., 0.]),
                             ("axis", [0., 1., math.nan]), ("axis", [0., 1.]), ("extra", 0)):
            with self.subTest(field=field, value=value):
                changed = dict(row, floor=dict(row["floor"], **{field:value}))
                with self.assertRaises(ValueError):
                    gr.inspect(p, changed, 0, [0]*8)
                with self.assertRaises(AssertionError):
                    audit.read_sample(p, changed, 0, [0]*8)
        old = dict(p, floor="slab")
        with self.assertRaises(ValueError):
            gr.inspect(old, row, 0, [0]*8)
        with self.assertRaises(AssertionError):
            audit.read_sample(old, row, 0, [0]*8)

    def test_original_plane_limits(self):
        p = self.inputs[0]
        tree = p["morphology"]["morphology_spec"]
        before = synthetic(p)

        def check(normal, height, x, valid, impulse):
            state = deepcopy(before)
            state["bodies"][0]["p"][0] = x
            point = point_fixture(state, impulse)
            point["normal"] = normal
            point["ground"][1] = height
            point["solver"]["mid"][1] = f32((state["bodies"][0]["p"][1]+height)/2)
            row = dict(before, step=1, points=[point])
            if valid:
                first = gr.inspect(p, row, 1, [0]*8, state)
                second = audit.support(row, tree, state)
                self.assertEqual(first[0], second[0])
                self.assertEqual(first[1], list(zip(second[1], second[2], strict=True)))
            else:
                with self.assertRaisesRegex(ValueError, "Non-floor selected contact"):
                    gr.inspect(p, row, 1, [0]*8, state)
                with self.assertRaises(AssertionError):
                    audit.support(row, tree, state)

        up = [0., 1., 0.]
        for impulse in (.5, 0.):
            check(up, 0., 0., True, impulse)
            # The exact binary32 direction rejected at solve 93 stays outside.
            check([value(928777525), 1., value(3077778989)], 0., 0., False, impulse)
            for sign in (-1., 1.):
                for valid, d in [(True, 9.99e-6), (False, 1.01e-5)]:
                    change = f32(sign*d)
                    check(up, change, 0., valid, impulse)
                    check([0., 1., change], 0., 0., valid, impulse)
                    check([change, 1., 0.], 0., 0., valid, impulse)
                check(up, 0., sign*10., False, impulse)
                check(up, 0., sign*9.5, True, impulse)

    def test_pair_queries(self):
        sample = dict(points=1, normal=[0., 1., 0.], height=0.)
        rows = [dict(solve=v["solve"], pose=v["pose"], body_first=b, halfspace=sample, slab=sample)
                for v in self.cfg["floor_check"]["cases"] for b in (False, True)]
        second.check_floor_queries(self.cfg, rows)
        for changed in (rows[1:], rows[::-1], rows+[rows[0]]):
            with self.assertRaises((AssertionError, ValueError)):
                second.check_floor_queries(self.cfg, changed)
        for key, bad in (("height", f32(.05)), ("points", 0), ("normal", [0., 1., f32(1.1e-5)])):
            changed = dict(rows[1], halfspace=dict(sample, **{key:bad}))
            with self.assertRaises(AssertionError):
                second.check_floor_queries(self.cfg, [rows[0], changed, *rows[2:]])

    def test_ground_witness(self):
        p = self.inputs[0]
        tree = p["morphology"]["morphology_spec"]
        prior = synthetic(p)
        row = dict(prior, step=1)
        witness = point_fixture(prior)

        def verify(point, weight, second=None):
            row.update(points=[point] if second is None else [point, second])
            solids, points = gr.inspect(p, row, 1, [0]*8, prior)
            ids, loc, weights, _ = audit.support(row, tree, prior)
            self.assertEqual(solids, ids)
            self.assertEqual(solids, [1] if weight else [])
            self.assertEqual(weights, [weight] if weight else [])
            self.assertEqual(points, list(zip(loc, weights, strict=True)))

        def refuse(point, other=None):
            row.update(points=[point] if other is None else [point, other])
            with self.assertRaises((AssertionError, ValueError)):
                gr.inspect(p, row, 1, [0]*8, prior)
            with self.assertRaises(AssertionError):
                audit.support(row, tree, prior)

        verify(witness, .5)
        verify(dict(witness, impulse=0.), 0.)
        stale = dict(witness, count=0, solver=None)
        verify(stale, 0.)
        verify(dict(stale, enabled=False), 0.)
        verify(witness, .5, dict(stale, count=1, point=1))
        solver = witness["solver"]
        verify(dict(witness, solver=dict(solver, incoming=.375), last=.03125), .125)
        verify(dict(witness, solver=dict(solver, incoming=.5)), 0.)
        for field, bad in [("body",0), ("normal",[0.,-1.,0.]), ("ground",[0.,f32(.05),0.]),
                           ("local",[.1,0.,0.]), ("impulse",-.5), ("manifold",-1), ("last",.75),
                           ("enabled",False), ("point",1), ("count",2), ("count",True)]:
            with self.subTest(field=field):
                refuse(dict(witness, **{field:bad}))
        for field, bad in [("slot",1), ("id",False), ("mid",[2.,2.,2.]), ("dist",-.25),
                           ("mu",.5), ("restitution",.5), ("incoming",.75), ("incoming",-.125)]:
            with self.subTest(field=field):
                refuse(dict(witness, solver=dict(solver, **{field:bad})))
        refuse(witness, witness)
        refuse(dict(witness, count=2), dict(witness, count=2, point=1, solver=dict(solver,id=1)))

    def test_divergence(self):
        reports, series, records = {}, {}, {}
        for key, pack in self.cases.items():
            s = pack["assignment"]
            slot = s["index"]
            command = 0 if slot else None
            switch = None
            if slot >= 4:
                switch = dict(opening=(135, 141, 222)[slot-4], delivered=True, latch=10, first=dict(command=11))
            item = dict(landing=switch, pose=s["pose"], code=s["code"], first_command_change=command,
                        target_contact=True)
            reports[key] = dict(grade=dict(landing=item))
            v = [[.1 if slot else 0.]*8 for _ in range(264)]
            if switch:
                v[11][6] = .2
            series[key] = dict(state=["x"]*1321, numeric=v, words=[[word(z) for z in r] for r in v])
            records[key] = dict(rows=series[key]["state"], actions=series[key]["words"])

        def verified(ok):
            result = gr.decision(self.inputs, reports, series, True)
            independent = audit.assessment(self.cases, reports, records, True)
            self.assertEqual(encode(result), encode(independent))
            self.assertIs(result["pilot"]["complete"], True)
            self.assertIs(result["route_ready"], ok)
            self.assertIsNone(result["assessment"])

        verified(True)
        name = next(k for k, p in self.cases.items() if p["assignment"]["code"] == 1072)
        records[name]["rows"][54] = "early"
        verified(False)
        records[name]["rows"][54] = "x"
        records[name]["actions"][3][2] = word(-0.)
        series[name]["numeric"][3][2] = -0.
        verified(False)
        records[name]["actions"][3][2] = word(.1)
        series[name]["numeric"][3][2] = .1
        verified(True)
        brake = next(k for k, p in self.cases.items() if p["assignment"]["code"] is None)
        records[brake]["actions"][0][0] = word(.01)
        series[brake]["numeric"][0][0] = .01
        verified(False)

        for step in (1,2,5,6,52,1300,1320):
            n = (step-1)//5
            left = dict(state=["x"]*1321,numeric=[[0]*8]*264,words=[[0]*8]*264)
            right = deepcopy(left)
            right["state"][step] = "y"
            right["numeric"][n] = [.5]*8
            right["words"][n] = [word(.5)]*8
            if n > 0:
                right["words"][0] = [word(-0.)]*8
            data = [dict(rows=s["state"],actions=s["words"]) for s in (left,right)]
            first = gr.contrasts(left,right)
            self.assertEqual(first, audit.onset(*data))
            self.assertEqual((first["state"],first["numeric"]), (step, 5*n+1))

    def test_cannot_replace_reset(self):
        for p in (self.inputs[4],self.inputs[9]):
            for field in ("p","omega","xyzw","v"):
                for i in (0,2,8):
                    sample = synthetic(p)
                    sample["bodies"][i][field][0] += .01
                    with self.assertRaises(ValueError):
                        gr.verify_start(p, sample)
                    with self.assertRaises(AssertionError):
                        audit.reset(p, sample)


def corrupted(path, bad):
    def refuse(test):
        p = test.inputs[4]
        sample = synthetic(p)
        current = sample
        for token in path[:-1]:
            current = current[token]
        current[path[-1]] = bad
        with test.assertRaises((ValueError,AssertionError,KeyError,TypeError)):
            gr.inspect(p, sample, 0, [0]*8)
            gr.verify_start(p, sample)
        with test.assertRaises((AssertionError,ValueError,KeyError,TypeError)):
            audit.read_sample(p, sample, 0, [0]*8)
            audit.reset(p, sample)
    return refuse


def denials():
    yield ("step",), 1
    for k in ("bodies","motors","joints"):
        yield (k,), []
    for i in range(8):
        yield ("joints",i,0), .25
        yield ("joints",i,1), -.5
        yield ("joints",i,2), .125
        yield ("motors",i,"target"), word(.125)
        yield ("motors",i,"force"), 0
        yield ("motors",i,"impulse"), .25
    for key in ("damping","small_cap","id","stiffness"):
        yield ("motors",3,key), 1
    for i in (0,5,8):
        yield ("bodies",i,"v",1), .01
        yield ("bodies",i,"p",1), .25
        yield ("bodies",i,"xyzw",3), float("nan")


for n, (keys,bad) in enumerate(denials()):
    setattr(Geometry, "test_reject_"+"_".join(map(str,keys)), corrupted(keys,bad))


class Exchange(Fixture):
    def test_both_readers(self):
        for i in (4,10):
            p = self.inputs[i]
            c = self.bodies[p["assignment"]["body"]]
            store, meta = exchange(self.core,p)
            owner_case, signals = gr.case(store,p,meta,self.core)
            recovered, history = audit.read_case(store,p,c,meta)
            self.assertEqual(identity(owner_case),identity(recovered))
            self.assertEqual(owner_case["grade"]["failure_codes"],["initial_load"])
            self.assertEqual(owner_case["vertical"]["sums"]["positive"], 2)
            self.assertEqual(owner_case["vertical"]["sums"]["corrected_ns"], 2*f32(.01))
            for alt in (dict(meta, mass_kg=[0.]*9), dict(meta, body_ids=list(reversed(meta["body_ids"])))):
                with self.assertRaises(ValueError):
                    gr.case(store,p,alt,self.core)
                with self.assertRaises(AssertionError):
                    audit.read_case(store,p,c,alt)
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
