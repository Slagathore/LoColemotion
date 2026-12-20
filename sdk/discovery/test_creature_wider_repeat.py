"""Synthetic wider releases and replicated inputs, receipt and all-four scoring controls."""
import json
import unittest
from unittest.mock import patch

import numpy as np
import creature_wider_repeat as m


class WiderRepeatChecks(unittest.TestCase):
    def setUp(self):
        self.specs={k:json.loads((m.HERE/m.file(k)).read_bytes()) for k in m.ROLES}
        self.rows={role:[dict(body_index=b,condition_index=0,start_index=s,candidate_index=p,
                    roll_rad=theta,roll_rate_rad_s=m.rate(role,theta),pose=m.START[:],
                    steps=7200,decisions=1440,reactions=7200,terminal=300,violations=0,eligible=True)
                    for b in range(3) for s,theta in enumerate(m.TILTS) for p in range(3)]
                    for role in m.ROLES[1:3]}

    def test_scope(self):
        for k,c in self.specs.items():
            m.validate(c)
            self.assertTrue(m.contact.enabled(c))
            self.assertEqual(len(m.righting.expand(c["righting_spec"])["cells"]),6 if k=="route" or k.endswith("_check") else 18)

    def test_capture(self):
        q=self.specs["outward"]
        for changed in (dict(q,study="spread_v1"),dict(q,contact_reactions=m.contact.POLICY),
                        dict(q,wider_repeat_reactions=dict(m.contact.POLICY,every_internal_step=False)),
                        dict(q,spread_reactions=m.contact.POLICY),dict(q,post_worker={}),
                        dict(q,outer_steps=480),dict(q,maximum_worlds_per_batch=2)):
            with self.assertRaises(ValueError):
                m.contact.enabled(changed)

    def test_precursor(self):
        with self.assertRaises(ValueError):
            m.validate(dict(self.specs["inward"],predecessor={}))

    def test_rates(self):
        for role,signed in zip(m.ROLES[:3],[[-.25,-.25],[-.25,.25],[.25,-.25]],strict=True):
            with patch.object(m.righting,"ground_clearance",return_value=-.15):
                q,v=m.initial_arrays([{},{}],dict(self.specs[role],initial_roll_angles_rad=m.TILTS))
            np.testing.assert_equal(v[:,3],signed)
            np.testing.assert_equal(np.delete(v,3,axis=1),np.zeros((2,13)))
            np.testing.assert_allclose(q[:,2],.155)
            np.testing.assert_allclose(q[:,7:],[m.START]*2)

    def test_invalid_starts(self):
        for k,x in (("mild",1.225),("inward",.925),("outward",0)):
            with self.assertRaises(ValueError):
                m.rate(k,x)

    def test_route_requires_replay(self):
        with self.assertRaises(ValueError):
            m.coverage(None,self.specs["route"],dict(ok=False))

    def test_neutral_tie(self):
        g=m.grade(self.rows)
        self.assertTrue(g["whole_lead_repeated"])
        self.assertFalse(g["priority"])
        self.assertEqual(g["eligible_starts"],36)

    def miss(self,i,hits=0):
        self.rows["outward"][i].update(eligible=False,terminal=300 if hits else 299,violations=hits)

    def test_two_gains(self):
        for i in (1,7,14):
            self.miss(i)
        self.miss(13)
        r=m.grade(self.rows)
        self.assertEqual(r["compared_to_immediate"]["changes"],[1,1,0])
        self.assertTrue(r["priority"])
        self.assertFalse(r["whole_lead_repeated"])

    def test_no_gain_on_loss(self):
        for i in (1,7,17):
            self.miss(i)
        r=m.grade(self.rows)
        self.assertEqual(r["compared_to_immediate"]["changes"],[1,1,-1])
        self.assertFalse(r["priority"])

    def test_late_crossing(self):
        for i in (1,7,13):
            self.miss(i)
        self.miss(17,1)
        r=m.grade(self.rows)
        self.assertEqual((r["confirmed"],r["delayed_crossings"]),(2,1))
        self.assertFalse(r["priority"])

    def test_missing(self):
        self.rows["outward"].pop()
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_duplicate(self):
        self.rows["inward"][0]=self.rows["inward"][-1]
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_replayed_speed(self):
        self.rows["outward"][0]["roll_rate_rad_s"]=-.25
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_short(self):
        self.rows["inward"][0]["reactions"]-=1
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_wrong_pose(self):
        self.rows["inward"][3]["pose"][0]=.04
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_status(self):
        self.rows["inward"][17]["terminal"]=299
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def full(self):
        arms=dict(self.rows)
        for name,group in self.rows.items():
            for q in group:
                q.update(body_id=str(q["body_index"]),candidate_id=str(q["candidate_index"]),
                    condition_id="full",start_id=str(q["start_index"]),first_target=[0.]*8,
                    initial_height=.1,slot=q["candidate_index"],model_sha256="model")
            arms[name+"_check"]=[dict(z,body_index=0) for z in group if z["body_index"]==1]
        return arms

    def test_repeat_input(self):
        a=self.full()
        self.assertTrue(m.with_repeats(a)["repeated_all_three"])
        v=a["outward_check"][2]
        for k in ("body_id","slot","model_sha256","first_target","initial_height"):
            with patch.dict(v,{k:"changed"}),self.assertRaises(ValueError):
                m.with_repeats(a)

    def test_repeated_grade(self):
        self.miss(1)
        self.miss(7)
        a=self.full()
        a["inward_check"][0].update(eligible=False,terminal=299)
        g=m.with_repeats(a)
        self.assertTrue(g["primary"]["priority"])
        self.assertFalse(g["priority"])
        self.assertEqual(g["changed"],[["inward",0,0]])

    def test_repeated_late_crossing(self):
        a=self.full()
        a["outward_check"][5].update(violations=1,eligible=False)
        g=m.with_repeats(a)
        self.assertFalse(g["repeated_all_three"])
        self.assertEqual(g["repeated_second_body"],[True,True,False])
        self.assertTrue(g["changed_body"])
        self.assertEqual(g["extra_delayed_crossings"],1)

    def test_check_scope(self):
        ref=m.population("inward")["descriptors"][1]
        for k in m.ROLES[3:]:
            self.assertEqual(m.population(k)["descriptors"],[ref])
            for theta in m.TILTS:
                self.assertEqual(m.rate(k,theta),m.rate(k.split("_")[0],theta))
            with self.assertRaises(ValueError):
                m.validates_capture(dict(self.specs[k],righting_spec=m.population("inward")))

    def test_repeat_missing_or_duplicate(self):
        a=self.full()
        a["inward_check"][1]=a["inward_check"][2]
        with self.assertRaises(ValueError):
            m.with_repeats(a)
        del a["inward_check"]
        with self.assertRaises(ValueError):
            m.with_repeats(a)
