"""Synthetic command boundaries with diagnostic records only."""

import math
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from creature_batch import bridge
from creature_catch_roster import assignments, declared, placement
from creature_catch_action import Cell, Batch, SEED
from check_creature_catch_action import ControlReader
from creature_tuck_outcomes import NAMES, RANGES
from creature_tuck_motion import same


def fixture(pose):
    spec = dict(joints=[], actuators=[], contact_sites=[])
    ordered = []
    for j, (lo, hi) in enumerate(RANGES):
        key = "test_"+str(j)
        spec["joints"].append(dict(joint_id=key,lower_limit_rad=lo,upper_limit_rad=hi,axis_parent_unit=dict(x=0.,y=0.,z=1.)))
        spec["actuators"].append(dict(joint_id=key,actuator_id="a_"+str(j),maximum_target_speed_rad_s=3.5))
        ordered.append(key)
    spec["contact_sites"] = [dict(contact_site_id="site_"+str(j),body_id=NAMES[3+2*j][:-5])for j in range(4)]
    return dict(compiled=dict(geometry=dict(initial_torso_center_y_m=.436),morphology=dict(morphology_spec=spec)),
                spec=dict(ordered_joints=ordered,geom_names=list(NAMES)),binding=placement(pose)["binding"])


def cell_for(pose, treatment):
    cell = next(declared("route",p,k,c) for p,k,c in assignments("route") if p==pose and c==treatment)
    with patch("creature_tuck_motion.compile_creature",return_value=fixture(pose)):
        return Cell(None,cell,SEED),ControlReader(cell)


def sample(actor, *, rate=-.8, angle=.15, height=.4, feet=(2,3), q=None):
    # Native rotation about -Y. Canonical pitch is around Z.
    c, a = math.cos(angle), math.sin(angle)
    matrix = [c,0.,-a,0.,1.,0.,a,0.,c]
    values = bridge._quaternion_xyzw(bridge._canonical_rotation(matrix))
    delta = q if q is not None else [0.]*8
    step = actor.step_index
    native = dict(qpos=[0.,0.,height,math.cos(angle/2),0.,-math.sin(angle/2),0.]+delta,
                  xmat=[[0.]*9,matrix],qvel=[0.,0.,0.,0.,-rate,0.]+[0.]*8)
    sites = [dict(contact_site_id="site_"+str(i),presence=i in feet,bears_support=i in feet)for i in range(4)]
    joints = [dict(joint_id="test_"+str(i),position_rad=x,velocity_rad_s=0.)for i,x in enumerate(delta)]
    state = dict(semantic_step=step, sample_time_s=step*(1/120),
                 base_pose_world=dict(orientation_xyzw=values,position_m=dict(x=0.,y=height,z=0.)),
                 base_twist_world=dict(angular_velocity_rad_s=dict(x=0.,y=0.,z=rate)),
                 ordered_contact_observations=sites,ordered_joint_observations=joints)
    return dict(state=state,stability=None,kinematics=None,**{k:actor.binding[k] for k in
                ("cell_id","model_xml_sha256","descriptor_sha256")}), native


def run_tick(actor, proof, **inputs):
    obs, native = sample(actor,**inputs)
    a = actor.plan(obs)
    before = actor.stage, actor.latch, actor.step_index, actor.previous[:]
    assert same(a,actor.plan(obs)) and before == (actor.stage,actor.latch,actor.step_index,actor.previous)
    row = dict(a,outer_step=actor.step_index,native_observation=native)
    proof.accept(row,actor.creature)
    actor.commit(a)
    return row


class Commands(TestCase):
    def test_all_programs_and_roles(self):
        for p,k,c in assignments("route"):
            unit, reader = cell_for(p,c)
            for i in range(51):
                values = dict(angle=-1.55) if i<12 else dict(angle=-1.1) if i<22 else dict(feet=(2,3) if i<36 else ())
                action = run_tick(unit,reader,**values)
                self.assertEqual("catch"in action["resolution"], c in (3001,3002))
            self.assertEqual(reader.t,51)
            self.assertEqual(reader.latch,12 if c in (1131,3001,3002) else None)

    def test_sign_and_reflection(self):
        for p in (7,8):
            for sign in (-1,1):
                for c in (3001,3002):
                    unit, proof = cell_for(p,c)
                    x = run_tick(unit,proof,angle=-sign*.15,rate=sign*.8)
                    value = (.2 if c==3001 else -.2) if sign==-1 else 0.
                    self.assertEqual(x["resolution"]["catch"]["changed"],[0,2] if sign==-1 else [])
                    for j,z in enumerate(x["native_targets"]):
                        self.assertAlmostEqual(z,value if j in (0,2) else 0.)

    def test_rear_contact_and_latch(self):
        unit, proof = cell_for(7,3001)
        for feet,status in [((),0),((0,1,2,3),0),((3,),0),((2,3),1),((2,3),1),((0,2,3),2),((2,3),2)]:
            run_tick(unit,proof,feet=feet)
            self.assertEqual(unit.stage,status)
        self.assertEqual(proof.status,(3,5))

    def test_thresholds(self):
        unit, proof = cell_for(7,3001)
        for inputs in (dict(angle=-.15),dict(angle=0.),dict(rate=-.5),dict(angle=.18),dict(height=.22)):
            run_tick(unit,proof,**inputs)
            self.assertEqual(unit.stage,0)
        run_tick(unit,proof,rate=-.50001)
        self.assertEqual(unit.stage,1)

    def test_slew_masks_proposal(self):
        unit, proof = cell_for(7,3001)
        angles = [.4,0.,.4,0.,0.,0.,0.,0.]
        action = run_tick(unit,proof,rate=-3.,q=angles)
        self.assertEqual(action["resolution"]["catch"]["velocity_bias"],1.2)
        self.assertEqual(action["resolution"]["catch"]["changed"],[])
        self.assertEqual(action["native_targets"][0],-.2)
        self.assertIsNone(proof.first_effect)

    def test_guard(self):
        unit, proof = cell_for(7,3001)
        unit.previous[0]=proof.velocities[0]=1.
        angles=[0.]*8
        angles[0]=.72
        record=run_tick(unit,proof,q=angles)
        self.assertEqual(record["native_targets"][0],0.)
        self.assertTrue(record["resolution"]["ordered_commands"][0]["joint_guard_applied"])

    def test_last_command(self):
        unit, proof = cell_for(7,3001)
        for t in range(1440):
            run_tick(unit,proof,feet=(2,3)if t in (1438,1439)else())
        self.assertEqual(proof.first_effect,1438)
        with self.assertRaises((ValueError,RuntimeError)):
            unit.plan(sample(unit)[0])

    def test_crossed_time(self):
        unit, proof = cell_for(7,3001)
        record = unit.plan(sample(unit)[0])
        unit.commit(record)
        with self.assertRaises((ValueError,RuntimeError)):
            unit.commit(record)

    def test_corrupted_commands(self):
        actor, proof = cell_for(7,3002)
        incoming, sensors = sample(actor)
        raw = dict(actor.plan(incoming),native_observation=sensors,outer_step=0)
        edits = [("catch","stage",2),("catch","condition",False),("catch","raw_command",1),
                 ("catch","pitch",.8),("catch","contribution",-.1),("catch","velocity_bias",.16),
                 ("catch","changed",[4]),("catch","same_input",[.1]*8),("landing","latch",22)]
        for p,k,value in edits:
            row = deepcopy(raw)
            row["resolution"][p][k] = value
            with self.assertRaises((ValueError,RuntimeError)):
                deepcopy(proof).accept(row,actor.creature)

    def test_atomic(self):
        cells = [declared("route",p,k,c) for p,k,c in assignments("route")if p==7][:4]
        with patch("creature_tuck_motion.compile_creature", return_value=fixture(7)):
            block = Batch(None,cells,seed=SEED)
        states = [sample(a)[0] for a in block.controllers]
        states[-1]["state"]["semantic_step"] = 1
        with self.assertRaises((ValueError,RuntimeError)):
            block.step(states)
        self.assertTrue(all(not a.step_index and not a.stage and a.latch is None for a in block.controllers))
        block.close()

    def test_profiles_are_mirrored(self):
        swap = (2,3,0,1,6,7,4,5)
        for code in (None,141,135,222,1131,3001,3002):
            first, reader = cell_for(7,code)
            other, mirror = cell_for(8,code)
            for tick in range(65):
                positions = [math.sin(i+tick*.1)*(.65 if i%2==0 else .15) for i in range(8)]
                initial = [positions[j] for j in swap]
                angle = (-1.57 if tick<23 else -.92 if tick < 41 else .14)
                a = run_tick(first,reader,q=positions,angle=angle)
                b = run_tick(other,mirror,q=initial,angle=angle)
                self.assertEqual([a["native_targets"][i] for i in swap], b["native_targets"])

    def test_proposal_edges_and_motor_rounding(self):
        import random
        rng = random.Random(84723)
        for code in (3001,3002):
            for t in range(300):
                actor, proof = cell_for(7,code)
                angle = rng.uniform(-.29,.29)
                spin = -math.copysign(rng.uniform(.50001,1.9),angle)
                angles = [rng.uniform(lo,hi) for lo,hi in RANGES]
                # Include values close to solver caps and signed zero.
                angles[0] = (rng.uniform(-.01,.01),.275,.3,-.31,-.72,.72,0.,-0.)[t%8]
                angles[2] = -.5*angles[0]
                actor.previous = proof.velocities = [rng.uniform(-3.5,3.5)for _ in range(8)]
                raw = run_tick(actor,proof,q=angles,rate=spin,angle=angle)
                self.assertTrue(all(abs(x)<=3.5 for x in raw["native_targets"]))
                self.assertTrue(all(j in (0,2) for j in raw["resolution"]["catch"]["changed"]))

    def test_first_catch_requires_rear_pair(self):
        for bits in range(16):
            unit, policy = cell_for(7,3001)
            feet = tuple(j for j in range(4) if bits & (1 << j))
            r = run_tick(unit,policy,feet=feet)
            self.assertEqual(r["resolution"]["catch"]["condition"], bits == 12)

    def test_corrupt_observation(self):
        unit, _ = cell_for(7,3001)
        good = sample(unit)[0]
        for index in range(5):
            bad = deepcopy(good)
            state = bad["state"]
            if index == 0:
                del state["ordered_contact_observations"][3]
            elif index == 1:
                state["ordered_contact_observations"][1]["bears_support"] = True
            elif index == 2:
                state["base_twist_world"]["angular_velocity_rad_s"]["z"] = float("nan")
            elif index == 3:
                state["ordered_contact_observations"][3]["presence"] = 1
            else:
                state["ordered_contact_observations"].reverse()
            with self.assertRaises((ValueError,RuntimeError)):
                unit.plan(bad)
            self.assertEqual((unit.step_index,unit.latch,unit.stage),(0,None,0))
