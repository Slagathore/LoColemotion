"""Paired episode, behavior and archive refusal controls."""
import math
import unittest

import creature_gait_map as m


class ArchiveChecks(unittest.TestCase):
    def setUp(self):
        self.policy=[]
        self.rows=[]
        for arm,name in (("baseline","b"),("fixed27","f"),("coefficient","c"),
                         ("scheduler","w1"),("scheduler","w2")):
            for q in (0,1):
                for t in (0,1):
                    ident=dict(cell_id=f"walk_{name}_{q}_{t}",body=4,condition=q,arm=arm,profile_id=name,start=t)
                    self.policy.append(ident)
                    self.rows.append(dict(ident,behavior=m.behavior([0]*1203+[5]*8),eligible=True,
                                          failure_codes=[],velocity_error_m_s=.1,steady_error_m_s=.2))

    def run_map(self):
        return m.archive(self.rows,self.policy)

    def test_ticks(self):
        v=m.behavior([15]*1200+[0]*3+[4]*3+[5]*3+[7]*3)
        self.assertEqual(v["touchdown_steps"],[[1207],[1210],[1204],[]])
        self.assertEqual(v["lag_steps"],3)
        self.assertEqual(v["stance_steps"],[6,3,9,0])
        self.assertEqual(m.bin_key(v,v),"7_0")

    def test_short_hits_are_still_stance(self):
        v=m.behavior([0]*1203+[15]*2+[0]*4)
        self.assertIsNone(v["lag_steps"])
        self.assertEqual(v["stance_fraction"],2/9)
        self.assertEqual(m.bin_key(v,v),"4_no_pair")

    def test_no_implicit_touchdown(self):
        v=m.behavior([15]*1220)
        self.assertEqual(m.bin_key(v,v),"19_no_pair")
        self.assertEqual(v["paired_landings"],0)

    def test_scope(self):
        for seq in ([0]*1205,[0]*1210+[True],[0]*1210+[16],[0]*1210+[-1]):
            with self.assertRaises(ValueError):
                m.behavior(seq)

    def test_lower_edge(self):
        v=m.behavior([0]*1203+[4]*60+[5]*30)
        self.assertEqual(v["lag_steps"],60)
        self.assertEqual(m.bin_key(v,v).split("_")[1],"1")
        w=m.behavior([0]*1293)
        self.assertTrue(m.bin_key(v,w).endswith("_no_pair"))

    def test_binding(self):
        for key,value in (("body",7),("condition",1),("start",1),("cell_id","x"),
                          ("profile_id","wi"),("arm","coefficient"),("eligible",False)):
            with self.subTest(field=key),self.assertRaises(ValueError):
                m.archive([dict(self.rows[0],**{key:value})]+self.rows[1:],self.policy)

    def test_pairing(self):
        with self.assertRaises(ValueError):
            m.archive(self.rows[:-1],self.policy)
        with self.assertRaises(ValueError):
            m.archive(self.rows[:-1],self.policy[:-1])
        with self.assertRaises(ValueError):
            m.archive(self.rows+[self.rows[-1]], self.policy+[self.policy[-1]])

    def test_quality_identity_and_tie(self):
        z=self.run_map()
        self.assertEqual((z["eligible_pairs"],z["occupied_bins"]),(10,4))
        self.assertEqual({a["profile_id"] for a in z["dispositions"] if a["kept"]},{"c","w1"})
        self.assertEqual(m.choice(z,4,"scheduler"),"w1")
        self.rows[-1]["velocity_error_m_s"]=.01
        self.assertEqual(m.choice(self.run_map(),4,"scheduler"),"w2")

    def test_split_bins(self):
        self.rows[-1]["behavior"]=m.behavior([15]*1211)
        z=self.run_map()
        self.assertEqual(z["occupied_bins"],5)

    def test_both_starts(self):
        self.rows[-1].update(eligible=False,failure_codes=["tilt"],velocity_error_m_s=None)
        self.rows[-2]["velocity_error_m_s"]=0
        z=self.run_map()
        self.assertEqual(z["eligible_pairs"],9)
        self.assertEqual(m.choice(z,4,"scheduler"),"w1")
        self.rows[-1]["velocity_error_m_s"]=0
        with self.assertRaises(ValueError):
            self.run_map()

    def test_safe_choice(self):
        for r in self.rows:
            if r["condition"]==0 and r["arm"]=="scheduler":
                r.update(eligible=False,failure_codes=["height"],velocity_error_m_s=None)
        self.assertEqual(m.choice(self.run_map(),4,"scheduler"),"joint_population_27")
        self.assertEqual(m.choice(self.run_map(),4,"coefficient"),"c")

    def test_bad_tracking(self):
        for x in (None,-.1,True,math.inf,math.nan):
            for key in ("velocity_error_m_s","steady_error_m_s"):
                with self.assertRaises(ValueError):
                    m.archive([dict(self.rows[0],**{key:x})]+self.rows[1:],self.policy)

    def test_bad_descriptor(self):
        v=self.rows[-1]["behavior"]
        for edit in ({"measured_samples":10},{"stance_fraction":2},{"stance_steps":[-1]*4},
                     {"lag_steps":None},{"lag_steps":math.nan}):
            with self.assertRaises(ValueError):
                m.bin_key(v,dict(v,**edit))

    def test_absent_condition(self):
        z=self.run_map()
        z["dispositions"]=[r for r in z["dispositions"] if r["condition"]==0]
        with self.assertRaises(ValueError):
            m.choice(z,4,"scheduler")


if __name__=="__main__":
    unittest.main()
