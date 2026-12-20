"""Synthetic paired-signed confirmation and exclusion controls."""
import json
import unittest
from unittest.mock import patch
import numpy as np

import creature_stand_entry as s


class StandEntryChecks(unittest.TestCase):
    def setUp(self):
        self.q = {k:json.loads((s.HERE/s.file(k)).read_bytes()) for k in s.ROLES}
        self.rows = {r:[dict(body_index=b,start_index=i,candidate_index=p,condition_index=0,
                roll_rad=x,roll_rate_rad_s=s.rate(r,x),steps=7200,violations=0,terminal=300,eligible=True)
                for b in range(3) for i,x in enumerate(s.ROLLS) for p in (0,1)] for r in s.ROLES[1:]}

    def test_roles(self):
        for role,c in self.q.items():
            s.validate(c)
            self.assertEqual(len(s.righting.expand(c["righting_spec"])["cells"]),8 if role=="route" else 24)
            self.assertEqual(s.file(role),c["campaign_id"]+".json")

    def test_fresh_speed_and_bend(self):
        for role in s.ROLES:
            c=dict(self.q[role],initial_roll_angles_rad=s.ROLLS)
            # Exercise the actual placement call without compiling a native model.
            with patch.object(s.righting,"ground_clearance",return_value=-.30):
                q,v=s.initial_arrays([{}]*4,c)
            self.assertEqual(q.dtype,np.float32)
            self.assertEqual(q.shape,(4,15))
            self.assertEqual(v.shape,(4,14))
            self.assertTrue(np.all(q[:,2]==np.float32(.305)))
            self.assertTrue(np.all(q[:,7:]==np.asarray(s.stand.START,np.float32)))
            self.assertEqual(np.count_nonzero(v),4)
            self.assertEqual(v[:,3].tolist(),dict(route=[-.25,.25,.25,-.25],inward=[-.25,.25,-.25,.25],
                                                  outward=[.25,-.25,.25,-.25])[role])

    def test_direction_or_angle(self):
        for role,x in (("other",.205),("route",.5),("outward",float("nan"))):
            with self.assertRaises(ValueError):
                s.rate(role,x)

    def test_contract_refusals(self):
        base=self.q["inward"]
        for k,v in dict(outer_steps=240,entry_role="outward",maximum_worlds_per_batch=8,seed=1,
                entry_rule=dict(s.RULE,minimum_terminal_samples=290),predecessor={},response_search={}).items():
            with self.subTest(k=k),self.assertRaises(ValueError):
                s.validate(dict(base,**{k:v}))

    def test_predecessor_and_unchanged_dwell(self):
        self.assertEqual(s.RULE["minimum_terminal_samples"],s.righting.SELECTION["required_terminal_dwell_steps"])
        self.assertEqual(s.RULE["maximum_joint_crossings"],0)
        q=self.q["outward"]
        q["righting_spec"]["descriptors"].reverse()
        with self.assertRaises(ValueError):
            s.validate(q)

    def test_fresh_route_refusal(self):
        for audit in (dict(ok=False),dict(ok=True,synthetic=True),dict(ok=True,synthetic=False,gpu_worlds=4)):
            with self.assertRaises(ValueError):
                s.coverage(s.HERE,self.q["route"],audit)

    def test_complete_denominator(self):
        z=s.evaluate(self.rows)
        self.assertEqual((z["eligible"],z["total"],z["confirmed_brake"],z["confirmed_neutral"]),(48,48,5,5))
        self.assertTrue(z["negative_control"]["brake"])
        self.assertFalse(z["negative_control"]["prior_lead"])

    def test_strict_sided_dwell(self):
        self.rows["inward"][2].update(eligible=False,terminal=299)
        z=s.evaluate(self.rows)
        self.assertEqual((z["confirmed_brake"],z["newly_covered_by_neutral"]),(4,1))

    def test_joint_breach(self):
        self.rows["outward"][1].update(eligible=False,violations=1)
        z=s.evaluate(self.rows)
        self.assertEqual((z["confirmed_neutral"],z["lost_by_neutral"]),(4,1))

    def test_crossed_pair(self):
        for k,v in dict(roll_rad=.18,roll_rate_rad_s=.25,eligible=False,steps=7199).items():
            old=self.rows["inward"][0]
            self.rows["inward"][0]=dict(old,**{k:v})
            with self.assertRaises(ValueError):
                s.evaluate(self.rows)
            self.rows["inward"][0]=old

    def test_missing_role(self):
        with self.assertRaises(ValueError):
            s.evaluate(dict(inward=self.rows["inward"]))

    def test_missing_or_repeated(self):
        self.rows["outward"].pop()
        with self.assertRaises(ValueError):
            s.evaluate(self.rows)
        self.rows["outward"].append(self.rows["outward"][0])
        with self.assertRaises(ValueError):
            s.evaluate(self.rows)


if __name__=="__main__":
    unittest.main()
