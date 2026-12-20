"""Archive-only standing comparison fixtures and gate controls."""
import json
import math
import unittest

import creature_stand_reach as m


class ReachChecks(unittest.TestCase):
    def frame(self, lean=0., speed=0., q0=0., support=True, torso=False):
        q=[0.,0.,1.,math.cos(lean/2),math.sin(lean/2),0.,0.,q0]+[0.]*7
        pairs=[[0,x] for x in ((3,5,7,9) if support else (3,5,7))]
        if torso:
            pairs.append([0,1])
        return dict(qpos=q,qvel=[0.]*3+[speed]+[0.]*10,contacts=[dict(geom=p) for p in pairs])

    def screen(self, values):
        w=m.Screen(({3,5,7,9},[(-.5,.5)]*8,1.),.18,len(values))
        for k,args in enumerate(values,1):
            w.add(k,self.frame(**args))
        return w

    def test_successful_tenure(self):
        a=self.screen([{}]*300)
        self.assertEqual((a.dwell,a.longest,a.unsafe),(300,300,0))
        self.assertEqual(a.first["primary"],5)
        self.assertEqual(a.total["primary"],59)

    def test_late_and_between_boundary(self):
        a=self.screen([dict(lean=1.)]*4+[dict(lean=.3),{}]+[dict(lean=1.)]*3+[{}])
        self.assertEqual(a.first["loose_at_any_step"],5)
        self.assertEqual(a.first["body_at_any_step"],6)
        self.assertNotIn("primary",a.first)

    def test_prior_joint_breach(self):
        a=self.screen([dict(q0=.50001)]+[{}]*10)
        self.assertEqual(a.first["boundary"],5)
        self.assertNotIn("primary",a.first)
        self.assertIsNone(a.peaks["safe"])
        self.assertEqual(a.dwell,10)

    def test_rush_or_torso_contact(self):
        for v,limit in ((dict(speed=.51),"slow"),(dict(torso=True),"standing_contacts"),
                        (dict(support=False),"standing_contacts")):
            a=self.screen([v]*10)
            self.assertIn("primary",a.first)
            self.assertNotIn(limit,a.first)
            self.assertEqual(a.longest,0)

    def test_unobserved_missing_steps(self):
        for bad in ([],[b'{"cell":0,"step":2}'],[b'{"cell":1,"step":1}']):
            with self.assertRaises(ValueError):
                list(m.stream(bad,False,1,5))

    def test_compact_precedes_solved(self):
        v=dict(cell=0,outer_step=0,samples=[self.frame()]*5)
        seen=list(m.stream([json.dumps(v)],True,1,5))
        self.assertEqual([k for i,k,x in seen],[1,2,3,4,5])
        for patch in (dict(samples=v["samples"][:-1]),dict(outer_step=1)):
            with self.assertRaises(ValueError):
                list(m.stream([json.dumps(dict(v,**patch))],True,1,5))

    def test_reject_nonfinite(self):
        for v in (dict(q0=float("nan")),dict(speed=float("inf"))):
            with self.assertRaises(ValueError):
                self.screen([v])

    def test_reject_forged_contact(self):
        w=self.screen([])
        v=self.frame()
        v["contacts"][0]["geom"]=[3,3]
        with self.assertRaises(ValueError):
            w.add(1,v)

    def test_metric_recount(self):
        a=self.screen([{}]*10)
        met=dict(final_up_dot=1.,final_height_ratio=1.,final_angular_speed_rad_s=0.,
                 joint_limit_violation_steps=0,terminal_upright_dwell_steps=10,longest_upright_dwell_steps=10)
        self.assertEqual(a.finish(met)["dwell"],10)
        for key,value in met.items():
            with self.assertRaises(ValueError):
                a.finish(dict(met,**{key:value+1}))

    def test_pairs_only_and_crossed_identity(self):
        spec=m.read(m.BASE)["righting_spec"]
        rows=m.read(m.STAND)["all_owners"]["main"]["episodes"]
        self.assertEqual(sorted(m.radii(spec,rows).values()),[.18,.5,.5])
        rows[1]["body_id"]="mismatch"
        with self.assertRaises(ValueError):
            m.radii(spec,rows)


if __name__=="__main__":
    unittest.main()
