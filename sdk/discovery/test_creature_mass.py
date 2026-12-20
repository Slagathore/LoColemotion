"""Mass contrast, real zero-world compiler and refusal controls."""
import copy
import json
import os
from pathlib import Path
import unittest

import creature_batch as batch
import creature_mass as mass


class MassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = batch.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        c = json.loads((mass.HERE/mass.ROUTE).read_bytes())
        b = mass.ControlledBatch(cls.core,c["cells"],seed=c["seed"])
        try:
            cls.compiled = [copy.deepcopy(v.creature) for v in b.controllers]
        finally:
            b.close()

    def setUp(self):
        self.route = json.loads((mass.HERE/mass.ROUTE).read_bytes())
        self.main = json.loads((mass.HERE/mass.MAIN).read_bytes())
        self.rows = [dict(key=[b,m,q,t],eligible=q==0 or (b<4 and m==1))
                     for b in range(8) for m in range(2) for q in range(2) for t in range(2)]

    def test_population(self):
        for c,n in ((self.route,8),(self.main,64)):
            mass.validate(c)
            self.assertEqual(len(c["cells"]),n)

    def test_exposure(self):
        self.main["cells"][0]["descriptor"] = self.route["cells"][0]["descriptor"]
        with self.assertRaises(ValueError):
            mass.validate(self.main)

    def test_opposite_starts(self):
        self.main["initial_lateral_velocities_m_s"][1] = -.004
        with self.assertRaises(ValueError):
            mass.validate(self.main)

    def test_route_compiles(self):
        mass.validate_compiled(self.compiled,self.route)
        for v in self.compiled:
            self.assertEqual(v["spec"]["common_force_caps_nm"],mass.CAPS)
            self.assertEqual(v["binding"]["inputs_sha256"],self.core.canonicalize_json(v["spec"])["sha256"])
            self.assertEqual(v["binding"]["world_build_count"],0)

    def test_mass_transfer(self):
        def front(v):
            return sum(x["mass_kg"] for x in v["compiled"]["morphology"]["morphology_spec"]["bodies"][1:5])
        self.assertAlmostEqual(front(self.compiled[4])-front(self.compiled[0]),.086,places=13)

    def test_unsupported_uprate(self):
        row=copy.deepcopy(self.compiled[0])
        row["spec"]["nominal_force_ranges"][0][1]=mass.CAPS[0]-.001
        with self.assertRaises(ValueError):
            mass.restrict(row,self.core)

    def test_weakness(self):
        group=copy.deepcopy(self.compiled)
        group[2]["spec"]["velocity_gains"][0]=10.
        with self.assertRaises(ValueError):
            mass.validate_compiled(group,self.route)

    def test_inertia(self):
        group=copy.deepcopy(self.compiled)
        group[4]["compiled"]["morphology"]["morphology_spec"]["bodies"][2]["inertia_diagonal_kg_m2"]["x"]*=1.01
        with self.assertRaises(ValueError):
            mass.validate_compiled(group,self.route)

    def test_decision_boundary(self):
        a=mass.contrast(self.rows)
        self.assertTrue(a["priority"])
        self.assertEqual((a["wins"],a["ties"],a["losses"]),(4,4,0))
        self.rows[7]["eligible"]=False
        self.assertFalse(mass.contrast(self.rows)["priority"])

    def test_loss(self):
        for i in (34,35):
            self.rows[i]["eligible"]=True
        a=mass.contrast(self.rows)
        self.assertEqual(a["losses"],1)
        self.assertFalse(a["priority"])

    def test_nominal_separation(self):
        self.rows[0]["eligible"]=False
        a=mass.contrast(self.rows)
        self.assertFalse(a["priority"])
        self.assertTrue(a["broader_load_test"])
        self.assertEqual(a["cells"][0]["interaction"],0)

    def test_disposition(self):
        for rows in (self.rows[:-1],self.rows+[self.rows[0]],[dict(self.rows[0],eligible=None)]+self.rows[1:]):
            with self.assertRaises(ValueError):
                mass.contrast(rows)
