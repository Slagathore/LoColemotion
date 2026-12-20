"""Disposable rehearsal of family assignments, commitments and challenge accounting."""
import itertools
import unittest
from unittest.mock import patch

import creature_challenge as s


class SplitControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = s.read(s.PROTOCOL)
        cls.bodies = list(range(100))
        cls.engines = cls.plan["engines"]
        cls.starts = cls.plan["starts_m_s"]
        # Never draw a real case, even for a positive test with a fixed seed.
        cls.banned = {f"{i:05d}" for i in range(1000,100000)}

    def test_design(self):
        s.validate(self.plan)
        for field in ("training_data_authority", "challenge_execution_authority", "release_authority"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                s.validate(dict(self.plan, **{field:True}))

    def test_budget_and_starts(self):
        for bad in (dict(self.plan, starts_m_s=[0]*5),
                    dict(self.plan, budget=dict(self.plan["budget"], bodies=99)),
                    dict(self.plan, family=dict(self.plan["family"],minimum_normalized_linf=0)),
                    dict(self.plan, evaluator=dict(self.plan["evaluator"],maximum_joint_limit_violations=1))):
            with self.assertRaises(ValueError):
                s.validate(bad)

    def test_domain_endpoints(self):
        self.assertEqual(s.family([x[0] for x in s.BOUNDS]), "00000")
        self.assertEqual(s.family([x[1] for x in s.BOUNDS]), "99999")
        with self.assertRaises(ValueError):
            s.family([1,1,.56,1,1])

    def test_key_aliases(self):
        for bad in ("1234","1234a","123456",12345,"0000\u0661"):
            with self.assertRaises(ValueError):
                s.split(bad)

    def test_near_boundary_guard(self):
        values = [(lo+hi)/2 for lo,hi in s.BOUNDS]
        banned = s.exclusion(values)
        self.assertTrue({"44444","55555","45454"} <= banned)
        self.assertNotIn("11111", banned)

    def test_neighboring_bins(self):
        for a,b in (("00000","10000"),("44444","44454"),("99998","99999")):
            x,y = [s.make_geometry(key,bytes(32)) for key in (a,b)]
            xx,yy = [s.coordinate([v[name] for name in s.AXES]) for v in (x,y)]
            self.assertGreater(max(abs(r-t) for r,t in zip(xx,yy,strict=True)), .05)
            self.assertNotIn(b, s.exclusion([x[k] for k in s.AXES]))

    def test_mass_and_name_alias(self):
        row = dict(s.make_geometry("45678", bytes(32)), front_limb_mass_scale=.95, morphology_id="a")
        role = s.split("45678")
        self.assertEqual(s.admit(row,role,set()), "45678")
        row.update(morphology_id="b", front_limb_mass_scale=1.05)
        self.assertEqual(s.admit(row,role,set()), "45678")
        with self.assertRaises(ValueError):
            s.admit(row,role,{"45678"})
        with self.assertRaises(ValueError):
            s.admit(row,next(k for k in s.SPLITS if k != role),set())

    def test_out_of_domain_or_outside_interior(self):
        row = dict(s.make_geometry("00000",bytes(32)),front_limb_mass_scale=.95)
        for field,value in ((s.MASS,float("nan")), (s.AXES[0],.9), (s.AXES[0],.89)):
            with self.subTest(key=field), self.assertRaises(ValueError):
                s.admit(dict(row,**{field:value}),s.split("00000"),set())

    def test_recursion_and_repeated_ids(self):
        row = dict(s.make_geometry("00000",bytes(32)),front_limb_mass_scale=.95)
        obj = dict(data=[row,dict(row,front_limb_mass_scale=1.05)], fixture=[None,{},[row]])
        self.assertEqual(len(set(s.geometries(obj))), 1)
        self.assertEqual(len(list(s.geometries(obj))), 3)

    @unittest.skipUnless(s.sys.platform == "win32", "Requires the named Windows reservation host")
    def test_profile_storage(self):
        fixture = bytes(range(32))
        protected = s.protect_seed(fixture)
        self.assertNotEqual(fixture,protected)
        self.assertEqual(s.protect_seed(protected,reopening=True),fixture)
        with self.assertRaises(ValueError):
            s.protect_seed(b"short")

    def test_commitment_only(self):
        a = s.commitment(b"a"*32,self.banned)
        self.assertEqual(a,s.commitment(b"a"*32,self.banned))
        self.assertNotEqual(a["ordered_cohort_commitment"],s.commitment(b"b"*32,self.banned)["ordered_cohort_commitment"])
        self.assertEqual(a["family_count"],100)
        self.assertEqual(a["emitted_descriptors"],0)
        self.assertFalse(any(k in str(a) for k in s.AXES))

    def test_exhaustion_and_input_size(self):
        with patch.object(s,"eligible_keys",return_value=[]):
            with self.assertRaises(ValueError):
                s.commitment(b"x"*32,set())
            with self.assertRaises(ValueError):
                s.mass_pilot_families(set())
        with self.assertRaises(ValueError):
            s.commitment(b"bad",set())

    def fixture(self):
        return [(b,v,e,"passed") for b,v,e in itertools.product(self.bodies,self.starts,self.engines)]

    def tally(self,rows):
        return s.tally_fixture(rows,self.bodies,self.starts,self.engines)

    def test_intersection_cannot_pool_engine_counts(self):
        rows = [(b,v,e,"failed" if b//5 == self.engines.index(e) and v==0 else grade)
                for b,v,e,grade in self.fixture()]
        result = self.tally(rows)
        self.assertEqual(list(result["per_engine"].values()),[95,95,95])
        self.assertEqual(result["intersection"],85)
        self.assertTrue(result["complete"])
        self.assertFalse(result["challenge_execution_authority"])

    def test_missing_or_refused_cases(self):
        rows = self.fixture()[1:]
        for i,code in enumerate(("invalid","unsupported","refused"),1):
            rows[15*i] = (*rows[15*i][:3],code)
        result = self.tally(rows)
        self.assertFalse(result["complete"])
        self.assertEqual(result["denominator"],100)
        self.assertEqual(result["missing"],1)
        self.assertEqual(result["intersection"],96)

    def test_duplicate_and_crossed_rows(self):
        rows = self.fixture()
        for bad in (rows[0], (100,0,self.engines[0],"passed"), (0,0,"other","invalid")):
            with self.assertRaises(ValueError):
                self.tally(rows+[bad])

    def test_independent_reconstruction_and_crossed_pool(self):
        seed = bytes(32)
        proof = s.commitment(seed,self.banned)
        self.assertTrue(s.recount(seed,self.banned,proof)["cohort_digest_matches"])
        with self.assertRaises(ValueError):
            s.recount(seed,self.banned | {f"{i:05d}" for i in range(800)},proof)

    def test_public_procedural_aliases(self):
        from showcase_model import generated
        for i in (42,169,6119,14172):
            origin = generated(i)
            for key,v in zip(s.AXES,s.explorer(i),strict=True):
                self.assertAlmostEqual(origin[key],v,places=14)
        self.assertEqual(s.explorer(169),s.shell(169))

    def test_inventory_and_disposable_keys(self):
        history = s.read(s.HISTORY)
        forbidden = s.bans(history)
        self.assertTrue(set(s.FIXTURES) | {f"{i:05d}" for i in range(1000)} <= forbidden)
        for v in [s.shell(1407),s.explorer(14172),(1.,.965,18/35,1.,1.),(.9,1.1,.55,.9,.9)]:
            self.assertTrue(s.exclusion(v) <= forbidden)
        with self.assertRaises(ValueError):
            s.bans(dict(history,excluded_count=0))

    def test_held_family_denied_to_development(self):
        key = next(s.eligible_keys("final",self.banned))
        row = dict(s.make_geometry(key,bytes(32)),front_limb_mass_scale=1.)
        for role in ("training","calibration","development","confirmation"):
            with self.assertRaises(ValueError):
                s.admit(row,role,set())


if __name__ == "__main__":
    unittest.main()
