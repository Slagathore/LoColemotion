"""Exercise paired eligibility, duplicate references and load diagnostics."""
import unittest

import creature_gait_pairing as scores
import creature_gait_transfer as g


def window():
    return [dict(step=i+361,ctrl=[-1.]*8,qvel=[1.]*14,contacts=[dict(geom=[0,3])],
                 on_force_cap=[True]*8) for i in range(180)]


def example(fail=lambda v:False):
    _,_,keys=g.panel(False)
    rows=[]
    mask=scores.archive.behavior([5]*1200+[10]*6000)
    for v in keys:
        ok=not fail(v)
        error=.1 if v["profile_id"]=="wave_0" else .2
        rows.append(dict(v,eligible=ok,failure_codes=[] if ok else ["tilt"],load=dict(cap=30,absent=60),
                         behavior=mask,velocity_error_m_s=error if ok else None,steady_error_m_s=error if ok else None))
    return rows,keys


class Pairing(unittest.TestCase):
    def test_window(self):
        z=window()
        self.assertEqual(scores.stance(z),dict(absent=180,cap=180,opposing=180,triple=180,left_front=180,
                                                right=0,first_return=None))

    def test_first_return(self):
        z=window()
        z[80]["contacts"]=[dict(geom=[9,0])]
        self.assertEqual(scores.stance(z)["first_return"],441)
        self.assertEqual(scores.stance(z)["absent"],179)

    def test_missing_window(self):
        with self.assertRaises(ValueError):scores.stance(window()[:-1])

    def test_wrong_clock(self):
        z=window()
        z[0]["step"]=0
        with self.assertRaises(ValueError):scores.stance(z)

    def test_all_common(self):
        q=scores.grade(*example())
        self.assertTrue(q["tracking_signal"])
        self.assertEqual((q["eligible"],q["passing_pairs"],q["map"]["eligible_pairs"]),(84,42,36))
        self.assertFalse(any(q["leads"].values()))

    def test_control_veto(self):
        for control in scores.PROGRAMS[:3]:
            q=scores.grade(*example(lambda z:z["arm"] in scores.PROGRAMS[:3] and z["arm"]!=control))
            self.assertFalse(any(q["leads"].values()))

    def test_fresh_lead(self):
        q=scores.grade(*example(lambda z:z["arm"] in scores.PROGRAMS[:3] and z["condition"]==1))
        self.assertEqual(q["selected"]["wave_0"],[2,4])
        self.assertEqual(q["missed_by_parent"]["wave_delay"],[])

    def test_lost_sign(self):
        q=scores.grade(*example(lambda v:v["profile_id"]=="wave_0" and v["start"]==0))
        self.assertFalse(q["tracking_signal"])
        self.assertFalse(q["passing"]["wave_0"][1])

    def test_child_only(self):
        q=scores.grade(*example(lambda v:v["condition"]==1 and v["profile_id"]!="wave_delay"))
        self.assertEqual(q["missed_by_parent"]["wave_delay"],[2,4])
        self.assertFalse(q["selected"]["wave_0"])

    def test_no_scores(self):
        q=scores.grade(*example(lambda v:True))
        self.assertFalse(q["tracking_signal"])
        self.assertIsNone(q["mean_then_median"]["wave_0_minus_fixed27"][1]["full"])

    def test_duplicate(self):
        v,x=example()
        v[1]=v[0]
        with self.assertRaises(ValueError):scores.grade(v,x)

    def test_new_load(self):
        v,x=example()
        for t in v:
            if t["profile_id"]=="coeff_unload":t["load"]=dict(cap=29,absent=59)
        self.assertEqual(scores.grade(v,x)["load_priority"]["coeff_unload"],[2,4])

    def test_lost_load_sign(self):
        v,x=example()
        for t in v:
            if t["profile_id"]=="coeff_unload" and t["start"]:t["load"]=dict(cap=0,absent=0)
        self.assertFalse(scores.grade(v,x)["load_priority"]["coeff_unload"])

    def test_mixed_arms(self):
        v,x=example()
        v[3]["arm"]="scheduler"
        with self.assertRaises(ValueError):scores.grade(v,x)
