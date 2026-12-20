"""Selector controller timing and exactness controls. No engine calls."""

import copy
import json
import unittest

import numpy as np

import creature_selector_cpu as cpu


class ReplayControls(unittest.TestCase):
    def test_plan_denominator_and_authority(self):
        p = json.loads(cpu.SPEC.read_bytes())
        cpu.validate(p)
        for k,v in (("clocked_controller_rows",1), ("orders",["ABCD"]*8),
                    ("world_build_count",1), ("default_changed",True), ("training_data_authority",True)):
            with self.assertRaises(ValueError):
                cpu.validate(dict(p,**{k:v}))

    def test_nested_ownership(self):
        row = {"a":[1,True,None,{"s":"k","v":-.0}],"b":[(1.,2.)]}
        owned = cpu.clone(row)
        self.assertEqual(owned,copy.deepcopy(row))
        owned["a"][-1]["v"] = 1.
        self.assertEqual(row["a"][-1]["v"],0.)
        self.assertTrue(np.signbit(row["a"][-1]["v"]))

    def test_alias_and_cycle(self):
        a = [7]
        v = [a,{"a":a}]
        a.append(v)
        result = cpu.clone(v)
        self.assertIs(result[0],result[1]["a"])
        self.assertIs(result[0][1],result)
        self.assertIsNot(result[0],a)

    def test_fallback_and_views(self):
        array = np.arange(6.,dtype=np.float64)[::2]
        obj = {7:array, (1,2):array}
        owned = cpu.clone(obj)
        self.assertIs(owned[7],owned[(1,2)])
        owned[7][0] = 9
        self.assertEqual(array[0],0)

    def test_cross_exact(self):
        rng = np.random.default_rng(1061162)
        for _ in range(60):
            a = rng.standard_normal(6)[::2]
            b = rng.standard_normal(3)
            for x,y in ((a,b),(b,a),(a,a),(a,np.asarray([0.,-.0,1.]))):
                self.assertEqual(cpu.cross(x,y).tobytes(),np.cross(x,y).tobytes())

    def test_general_cross(self):
        for a in (np.arange(3,dtype=np.float32),np.arange(6.).reshape(2,3),[1.,2.,3.]):
            self.assertEqual(cpu.cross(a,a).tobytes(),np.cross(a,a).tobytes())
        with self.assertRaises(ValueError):
            cpu.cross(np.arange(4.),np.arange(4.))

    def test_module_restoration_and_invalid_arm(self):
        import coupled_contact_response as coupled
        import creature_native as native
        original = copy.deepcopy, np.cross
        with self.assertRaisesRegex(ValueError, "fixture"):
            with cpu.variant("D"):
                self.assertIs(native.copy.deepcopy,cpu.clone)
                self.assertIs(coupled.np.cross,cpu.cross)
                self.assertEqual((copy.deepcopy,np.cross),original)
                raise ValueError("fixture")
        self.assertIs(native.copy,copy)
        self.assertIs(coupled.np,np)
        with self.assertRaises(ValueError):
            with cpu.variant("Z"):
                pass

    def test_selection_and_tie(self):
        v = [dict(A=10.,B=7.,C=7.,D=8.) for _ in range(8)]
        self.assertEqual(cpu.choose(v)[1],"B")
        v[0]["B"] = 11.
        self.assertEqual(cpu.choose(v)[1],"B")
        v[1]["B"] = 10.
        self.assertEqual(cpu.choose(v)[1],"C")

    def test_no_lead_and_incomplete(self):
        v = [dict(A=10.,B=9.1,C=10.,D=11.) for _ in range(8)]
        self.assertIsNone(cpu.choose(v)[1])
        for bad in (v[:-1],v+[v[0]],[{"A":10}]*8):
            with self.assertRaises(ValueError):
                cpu.choose(bad)

    def test_bad_cell(self):
        from types import SimpleNamespace
        batch = SimpleNamespace(controllers=[SimpleNamespace(cell_id="x")])
        record = [{"outer_step":0,"cell":0,"binding":{"cell_id":"y"}}]
        with self.assertRaisesRegex(ValueError,"cell order"):
            cpu.inputs(batch,record,0)


if __name__ == "__main__":
    unittest.main()
