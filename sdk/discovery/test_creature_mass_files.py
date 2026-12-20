"""Two-world file controls for exposed and fresh development families."""
import copy
import itertools
import json
import unittest

import creature_mass_files as f


class MassFileChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows={k:json.loads((f.HERE/f.file(k)).read_bytes()) for k in f.ROLES}

    def test_population(self):
        for name,c in self.rows.items():
            f.validate(c)
            self.assertEqual(len(c["cells"]),8 if name=="route" else 64)

    def test_exact_earlier_cohort(self):
        old=json.loads((f.HERE/f.pilot.MAIN).read_bytes())
        c=self.rows["declared"]
        for name in ("cells","initial_lateral_velocities_m_s","mass_rule","selection","outer_steps",
                     "maximum_trace_bytes_per_stream","timestep_s","capture_mode","readback","controller_component"):
            self.assertEqual(c[name],old[name])
        self.assertNotEqual(c["campaign_id"],old["campaign_id"])
        self.assertEqual((old["maximum_worlds_per_batch"],c["maximum_worlds_per_batch"]),(4,2))

    def test_no_family_reuse(self):
        banned=f.groups.verify_reservation()
        earlier,fresh=[f.family_ids(self.rows[k]["cells"],banned) for k in ("declared","fresh")]
        self.assertTrue(earlier.isdisjoint(fresh))
        for keys in (earlier,fresh):
            self.assertEqual({tuple(int(x)>4 for x in key[:3]) for key in keys},set(itertools.product((True,False),repeat=3)))
            self.assertTrue(all(f.groups.split(key)=="development" for key in keys))

    def test_matching_pairs(self):
        for c in self.rows.values():
            for i in range(0,len(c["cells"]),2):
                a,b=c["cells"][i:i+2]
                self.assertEqual([a[k] for k in ("descriptor","profile","motor_effectiveness")],
                                 [b[k] for k in ("descriptor","profile","motor_effectiveness")])
                self.assertEqual(c["initial_lateral_velocities_m_s"][i:i+2],[-.004,.004])

    def test_cap_and_size_drift(self):
        for k,v in (("maximum_trace_bytes_per_stream",536870912),("maximum_worlds_per_batch",4),
                    ("outer_steps",954),("capture_mode","compact_v1"),("seed",1061171)):
            with self.subTest(k=k),self.assertRaises(ValueError):
                f.validate(dict(self.rows["declared"],**{k:v}))

    def test_capture_projections(self):
        v=json.loads((f.HERE/f.PRIOR).read_bytes())["incomplete_owner"]
        high=v["streams"]["controller"]["maximum_bytes"]
        self.assertGreater(v["overrun"]["four_world_mean_projection"],268435456)
        self.assertEqual(v["overrun"]["two_world_max_sampled_line_projection"],2*high*1440)
        self.assertLess(2*high*1440,268435456)

    def test_role_and_join(self):
        with self.assertRaises(ValueError):
            f.file("unknown")
        with self.assertRaises(ValueError):
            f.validate(dict(self.rows["fresh"],mass_role="declared"))
        with self.assertRaises(ValueError):
            f.validate(dict(self.rows["fresh"],cells=self.rows["declared"]["cells"]))

    def test_missing_geometry(self):
        with self.assertRaises(ValueError):
            f.family_ids(self.rows["fresh"]["cells"][:-1],f.groups.verify_reservation())

    def test_power_caps(self):
        c=copy.deepcopy(self.rows["declared"])
        c["cells"][2]["motor_effectiveness"][0]=1.
        with self.assertRaises(ValueError):
            f.validate(c)
        c=copy.deepcopy(self.rows["fresh"])
        c["mass_rule"]["minimum_weak_improvements"]=3
        with self.assertRaises(ValueError):
            f.validate(c)

    def test_incomplete_replay(self):
        for a in (dict(ok=False),dict(ok=True,synthetic=True),dict(ok=True,synthetic=False,gpu_worlds=4)):
            with self.assertRaises(ValueError):
                f.coverage(f.HERE,self.rows["route"],a)


if __name__=="__main__":
    unittest.main()
