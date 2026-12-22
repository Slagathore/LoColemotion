"""Exercise real input words, replay one measured control prefix and test refusal paths.

No solver, world or fresh hardware outcome is used. The only native calls
are controller and mapping computations with exposed development data.
"""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from creature_batch import bridge, compile_creature
from creature_command_packet import encode
from creature_command_observation import effective, interior_force_words, rounded
from creature_command_sources import checked
from creature_feedback_contract import controller_image, SELECTION
from creature_feedback_observation import screen
from creature_signed_contract import PLAN, validate_plan, keys
from creature_signed_cpu import validate
from creature_signed_comparison import value_difference
from creature_signed_envelope import bits32
from creature_signed_inputs import (ALL, roster, identity, source_histories, check_packet,
                                    packet_for, SignedSession)
from creature_signed_audit import archive_tables, audit_projection
from creature_signed_reconstruction import design, leaves
from run_creature_host_caps import ROOT, load


class Registered(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load(PLAN)
        cls.source = load(checked(ROOT,cls.plan["opening"]))
        cls.arms = cls.plan["survivors"]

    def test_full(self):
        validate_plan(self.plan)
        prior = design(self.plan)
        self.assertEqual(self.arms,prior["comparison"]["survivors"])
        self.assertEqual(self.arms,[4,5,6,7])
        self.assertEqual(self.plan["main_worlds"],128)
        self.assertEqual(self.plan["route_worlds"],64)

    def test_roles(self):
        for pilot in (False,True):
            table = roster(self.source,self.arms,pilot)
            self.assertEqual(len(table),16 if pilot else 32)
            self.assertEqual(list(keys(pilot)),[identity(h,n) for h in ALL for n in table])
            self.assertEqual(set(int(n.split("_")[1]) for n in table),{2} if pilot else {2,4})

    def test_truncation(self):
        for arms in ([],[0],[4,4],[4,3],[7,5],[4.,6],[5,True],[8]):
            with self.assertRaises(ValueError):
                roster(self.source,arms,True)

    def test_missing_lead(self):
        with self.assertRaises(ValueError):
            validate_plan(dict(self.plan,survivors=self.arms[1:]))

    def test_wrong_population(self):
        for name in ("amplitude_2_0_0_0","amplitude_19_1_4_0","amplitude_4_1_3_2","amplitude_20_1_7_1"):
            with self.assertRaises(ValueError):
                identity(ALL[0],name)

    def test_bad_anchor(self):
        for k, value in (("seed",1),("outer_steps",1440),("maximum_worlds_per_batch",2)):
            with self.assertRaises(ValueError):
                roster(dict(self.source,**{k:value}),self.arms,False)

    def test_bad_coverage(self):
        for tag in ("power","sign","duplicate"):
            source = deepcopy(self.source)
            index = next(i for i,c in enumerate(source["cells"]) if c["cell_id"] == "amplitude_2_1_7_0")
            if tag=="power":
                source["cells"][index]["motor_effectiveness"][5]=1.
            elif tag=="sign":
                source["initial_lateral_velocities_m_s"][index]*=-1
            else:
                source["cells"][index]["cell_id"]="amplitude_2_1_6_0"
            with self.assertRaises(ValueError):
                roster(source,self.arms,True)

    def test_bad_authority(self):
        for k in ("training_data_authority","release_authority","equivalence_authority",
                  "physical_acceptance_authority","automatic_adoption","challenge_execution_authority"):
            with self.assertRaises(ValueError):
                validate_plan(dict(self.plan,**{k:True}))


class Transfer(TestCase):
    @classmethod
    def setUpClass(cls):
        plan = load(PLAN)
        cls.core = bridge.LocomotionCore(controller_image(plan))
        cls.tables = archive_tables(plan)
        path = checked(ROOT,plan["opening"])
        records = roster(load(path),plan["survivors"],True)
        name = "amplitude_2_1_7_0"
        (cell,speed,retained,rows), = source_histories(path,plan["opening_result"],{name:records[name]})
        cls.model = compile_creature(cls.core,cell["descriptor"],cell["motor_effectiveness"])
        if encode(retained) != encode(cls.model):
            raise AssertionError("Original compilation mismatch")
        cls.rows = rows
        cls.packets = [packet_for(cls.core,cell,speed,cls.model,rows,h,"a"*40,True,
                                  "sdk2-signed-input-only",plan["controller_sha256"]) for h in ALL]

    def test_projections(self):
        for p in self.packets:
            check_packet(p,self.model)
            self.assertEqual(audit_projection(self.tables,p),p["envelope"])
            self.assertEqual(p["envelope"]["initial_z_bits"],bits32(.0045))
            self.assertFalse(p["validate_only"])

    def test_cpu(self):
        s = validate(self.packets[0],self.model)
        self.assertNotIn("binding",s)
        self.assertNotEqual(self.model["model_xml"],s["model_xml"])
        self.assertEqual(s["spec"]["velocity_gains"],[7.5,7.5,10.,10.]*2)
        self.assertEqual(self.packets[0]["xml"],self.model["model_xml"])

    def test_rapier(self):
        p = self.packets[1]
        entries = p["envelope"]["motors"]
        self.assertEqual(interior_force_words(p,rounded(1/120)),[m["rapier_force"] for m in entries])
        self.assertEqual([m["rapier_damping"] for m in entries],[0x41200000]*8)
        self.assertNotEqual([m["proposed_rapier_damping"] for m in entries],[0x41200000]*8)

    def test_jolt_sign(self):
        cpu, _, a, b = self.packets
        self.assertEqual(encode(a["frames"]),encode(b["frames"]))
        self.assertEqual(a["godot_caps"],b["godot_caps"])
        for q,w in zip(cpu["target_bits"],a["target_bits"],strict=True):
            self.assertEqual([x^0x80000000 for x in q],w)

    def test_cpu_rejects_other_hosts(self):
        for p in self.packets[1:]:
            with self.assertRaises(ValueError):
                validate(p,self.model)

    def test_host_cross(self):
        a,b = self.packets[2:]
        for p in (dict(a,cell_id=b["cell_id"]),dict(b,cell_id=a["cell_id"]),
                  dict(b,engine_sha256="wrong"),dict(b,jolt_meter="wrong"),dict(a,jolt_meter="motor_v2")):
            with self.assertRaises((ValueError,KeyError)):
                check_packet(p,self.model)

    def test_legacy(self):
        p = self.packets[0]
        for key,value in (("decisions",33),("seed",1061250),("frequency",120.),("lateral_velocity_m_s",.001),
                          ("controller_sha256","0"*64),("arm","baseline"),
                          ("schema_version","locolemotion_motion_input_v1"),("feedback_schema","locolemotion_feedback_session_v3")):
            with self.assertRaises(ValueError):
                check_packet(dict(p,**{key:value}),self.model)

    def test_solve_config(self):
        for key in ("cpu_force","cpu_gain","rapier_damping","rapier_force","jolt_impulse","proposed_rapier_damping"):
            p=deepcopy(self.packets[0])
            p["envelope"]["motors"][0][key]=0
            with self.assertRaises(ValueError):
                audit_projection(self.tables,p)
            with self.assertRaises(ValueError):
                check_packet(p,self.model)

    def test_effectiveness(self):
        p=deepcopy(self.packets[-1])
        nominal=p["morphology"]["morphology_spec"]["actuators"][0]
        self.assertEqual(effective(p,nominal,0),nominal["maximum_impulse_nms"]*.75)
        p["envelope"]["motors"][0]["factor"]=1.
        with self.assertRaises(ValueError):
            effective(p,nominal,0)

    def test_reordered(self):
        for key in ("targets","canonical","frames","target_bits"):
            p=deepcopy(self.packets[2])
            p[key].pop()
            with self.assertRaises(ValueError):
                check_packet(p,self.model)

    def test_changed_coefficients(self):
        p=deepcopy(self.packets[1])
        p["assignment"]["profile"]["ordered_coefficients"][1]=0.
        with self.assertRaises(ValueError):
            check_packet(p,self.model)

    def test_current_input(self):
        # Feed a measured, already exposed state prefix to the real resolver.
        # Only the host observation decoder is replaced in this fixture.
        for p in self.packets:
            ctrl = SignedSession(self.core,p)
            try:
                for t,r in enumerate(self.rows):
                    inputs = (deepcopy(r["request"]["state"]),deepcopy(r["stability"]),deepcopy(r["kinematics"]))
                    with patch("creature_feedback_session.feedback",return_value=inputs):
                        tx=ctrl.respond({"tick":t},"a"*64)
                    self.assertEqual(encode(tx["command"]["resolution"]),encode(r["resolution"]))
                    self.assertEqual(tx["reply"]["cell_id"],p["cell_id"])
                    self.assertEqual(tx["command"]["binding"]["cell_id"],p["assignment"]["cell_id"])
                    sign=-1. if p["host"]=="godot_jolt" else 1.
                    self.assertEqual(tx["reply"]["words"],[bits32(sign*q) for q in r["native_targets"]])
            finally:
                ctrl.close()

    def test_skipped_tick(self):
        ctrl=SignedSession(self.core,self.packets[0])
        try:
            with self.assertRaises(ValueError):
                ctrl.respond({"tick":1},"a"*64)
        finally:
            ctrl.close()


class Signals(TestCase):
    def test_leaves(self):
        for left,right,field in (([0.],[-0.],"value"),(dict(a=1),dict(b=1),"keys"),([1,2],[1],"length")):
            witness = value_difference([None,left],[None,right])
            path,kind,a,b = next(leaves([None,left],[None,right]))
            self.assertEqual(field,kind)
            self.assertEqual(encode(witness),encode(dict(path=list(path),field=kind,stock=a,instrumented=b)))

    def grade(self, *, motor=None, signed=True, ticks=145):
        sample = dict(ground=["foot"],segments=dict(torso=dict(p=[0.,.45,0.],q=[0.,0.,0.,1.])))
        c = dict(command=dict(resolution=dict(safe_no_actuation=False)))
        return screen(dict(engine="godot_jolt"),[sample]*(ticks+1),[c]*ticks,SELECTION,True,motor,signed=signed)

    def test_stock(self):
        result = self.grade()
        self.assertEqual(result["unknown"],["nonzero_force"])
        self.assertEqual(result["disposition"],"unknown")

    def test_measured(self):
        self.assertEqual(self.grade(motor=[145])["disposition"],"route_only")
        self.assertEqual(self.grade(motor=[])["disposition"],"miss")
        with self.assertRaises(ValueError):
            self.grade(motor=[0])

    def test_wrong_duration(self):
        for kw in (dict(signed=False),dict(ticks=33),dict(ticks=144),dict(ticks=146)):
            with self.assertRaises(ValueError):
                self.grade(**kw)
