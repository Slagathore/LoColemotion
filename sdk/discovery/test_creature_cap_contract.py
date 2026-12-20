"""Closed synthetic cases for the development host budget comparison."""
import math
import unittest

import creature_cap_contract as c


def controls():
    plan = dict(bodies=[0, 2], expected=["qsdk_r05_generated_s169", "route_shape_b"])
    raw = []
    a = dict(results=[])
    b = dict(results=[],controls=11)
    for name in plan["expected"]:
        ids = [f"act{i}" for i in range(8)]
        joints = [f"j{i}" for i in range(8)]
        values = [0.02 + .003 * v for v in range(8)]
        common = [dict(actuator_id=x, joint_id=y) for x,y in zip(ids,joints,strict=True)]
        authority = [dict(row,maximum_impulse_nms=value) for row,value in zip(common,values,strict=True)]
        mor = dict(morphology_spec_sha256="y", morphology_spec=dict(actuators=authority),
                   ordered_actuator_ids=ids, ordered_joint_ids=joints)
        root = dict(body=name,morphology=mor,descriptor_sha256="x",timestep=1./600,mujoco=[])
        native = dict(body=name,clock_bits=c.bits(1./120),world_build_count=0,
                      descriptor_sha256="x",morphology_sha256="y",rows=[])
        host = dict(body=name,rows=[],result=dict(ok=True,validated_actuator_count=8,
             world_build_count=0,world_attempt_count=0,model_construction_count=0,
             physics_state_modified=False,physical_acceptance_authority=False,
             override_applied=False,maximum_impulse_by_actuator_id=dict(zip(ids,values,strict=True))))
        for i,v in enumerate(values):
            gain = v / ((1. / 600) * 5)
            root["mujoco"].append(dict(common[i],force=[-gain,gain],gain=10.,limited="true"))
            force = c.bits(v/c.single(1./120))
            native["rows"].append(dict(common[i],outer_impulse_bits=str(int.from_bytes(bytes.fromhex(c.word(v)),"little")),
                force_bits=force,readback_bits=force,velocity_bits=c.bits(.125*(-1)**i),
                valid=True,force_based=True,stiffness=0.,damping=10.))
            host["rows"].append(dict(common[i],parsed_hex=c.word(v),resolved_hex=c.word(v),
                                     emitted=v,input_id=ids[i]))
        raw.append(root)
        a["results"].append(native)
        b["results"].append(host)
    return plan,raw,a,b


class HostBudgetTest(unittest.TestCase):
    def setUp(self):
        self.fixture = controls()
        _,self.root,r,g = self.fixture
        self.native = r["results"][0]
        self.host = g["results"][0]

    def test_exact(self):
        value = c.grade(*self.fixture)
        self.assertTrue(value["exact_preparation"])
        self.assertEqual(set(value["matched"].values()),{16})
        self.assertFalse(value["physical_acceptance_authority"])

    def test_malformed_caps(self):
        for n in (0.,-1.,math.inf,math.nan,True,"0.02"):
            self.root[0]["morphology"]["morphology_spec"]["actuators"][3]["maximum_impulse_nms"]=n
            with self.assertRaises(ValueError):
                c.grade(*self.fixture)

    def test_malformed_order(self):
        ids = self.root[0]["morphology"]["ordered_actuator_ids"]
        ids[2] = ids[0]
        with self.assertRaises(ValueError):
            c.grade(*self.fixture)

    def test_incomplete(self):
        self.native["rows"].pop()
        with self.assertRaises(ValueError):
            c.grade(*self.fixture)

    def test_crossed(self):
        self.host["body"] = self.root[1]["body"]
        with self.assertRaises(ValueError):
            c.grade(*self.fixture)

    def test_override(self):
        self.host["result"]["override_applied"] = True
        with self.assertRaises(ValueError):
            c.grade(*self.fixture)

    def test_clock_miss(self):
        self.native["clock_bits"] += 1
        self.assertEqual(c.grade(*self.fixture)["matched"]["rapier_parry"],8)

    def test_readback_miss(self):
        self.native["rows"][2]["readback_bits"] += 1
        self.assertEqual(c.grade(*self.fixture)["matched"]["rapier_parry"],15)

    def test_different_rapier_targets(self):
        self.native["rows"][2]["velocity_bits"] ^= 1 << 31
        self.assertEqual(c.grade(*self.fixture)["matched"]["rapier_parry"],15)

    def test_swapped_xml(self):
        m = self.root[0]["mujoco"]
        m[2],m[1] = m[1],m[2]
        self.assertEqual(c.grade(*self.fixture)["matched"]["mujoco"],14)

    def test_force_miss(self):
        m = self.root[0]["mujoco"][1]["force"]
        m[0] = math.nextafter(m[0],0.)
        self.assertEqual(c.grade(*self.fixture)["matched"]["mujoco"],15)

    def test_json_parser_miss(self):
        row = self.host["rows"][0]
        row["resolved_hex"] = row["parsed_hex"] = c.word(math.nextafter(row["emitted"],0.))
        t = c.grade(*self.fixture)
        self.assertEqual(t["results"][0]["commands"][0]["faults"]["godot_jolt"],["parse","transport"])
        self.assertEqual(t["matched"]["godot_jolt"],15)

    def test_unverified_host(self):
        self.host["result"]["world_build_count"]=1
        with self.assertRaises(ValueError):
            c.grade(*self.fixture)
