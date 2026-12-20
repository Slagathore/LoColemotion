"""Prepared hip angle bounds, fixed targets and full terminal grading."""
import json
import unittest
from unittest.mock import patch

import numpy as np
import creature_wider as m


class WiderChecks(unittest.TestCase):
    def setUp(self):
        self.specs={k:json.loads((m.HERE/m.file(k)).read_bytes()) for k in m.ROLES}
        self.rows={role:[dict(body_index=b,condition_index=0,start_index=s,candidate_index=p,
                    roll_rad=theta,pose=m.pose(role,theta),steps=2400,decisions=480,reactions=2400,
                    terminal=300,violations=0,eligible=True)
                    for b in range(3) for s,theta in enumerate(m.TILTS) for p in range(3)]
                    for role in m.ROLES[1:]}

    def test_scope(self):
        for k,c in self.specs.items():
            m.validate(c)
            self.assertTrue(m.contact.enabled(c))
            self.assertEqual(len(m.righting.expand(c["righting_spec"])["cells"]),6 if k=="route" else 18)

    def test_precursor(self):
        with self.assertRaises(ValueError):
            m.validate(dict(self.specs["original"],predecessor={}))

    def test_capture(self):
        q=self.specs["extended"]
        for changed in (dict(q,study="other"),dict(q,contact_reactions=m.contact.POLICY),
                        dict(q,wider_reactions=dict(m.contact.POLICY,every_internal_step=False)),
                        dict(q,repeat_reactions=m.contact.POLICY),dict(q,post_worker={}),
                        dict(q,outer_steps=481),dict(q,maximum_worlds_per_batch=2)):
            with self.assertRaises(ValueError):
                m.contact.enabled(changed)

    def test_no_pose_leakage(self):
        for k,c in self.specs.items():
            profiles=c["righting_spec"]["profiles"]
            self.assertEqual(profiles,m.earlier.population(k=="route")["profiles"])
            self.assertEqual(profiles[2]["pose_a"],[.75,0.]*2+[-.75,0.]*2)

    def test_setup(self):
        for k,angles in zip(m.ROLES,((1.2,1.45),(1.2,1.2),(1.45,1.45)),strict=True):
            with patch.object(m.righting,"ground_clearance",return_value=-.15) as bottom:
                q,v=m.initial_arrays([{},{}],dict(self.specs[k],initial_roll_angles_rad=m.TILTS))
                self.assertEqual(bottom.call_args_list[-1].args[2],m.pose(k,-1.2))
            np.testing.assert_equal(v,np.zeros((2,14)))
            np.testing.assert_allclose(q[:,2],.155)
            np.testing.assert_allclose(q[:,7:],[[a,0.]*2+[-a,0.]*2 for a in angles])

    def test_start(self):
        for k,x in (("inward",1.2),("original",.90),("extended",1.45)):
            with self.assertRaises(ValueError):
                m.pose(k,x)

    def test_route_missing(self):
        with self.assertRaises(ValueError):
            m.coverage(None,self.specs["route"],dict(ok=False))

    def test_tie(self):
        g=m.grade(self.rows)
        self.assertEqual(g["eligible_starts"],36)
        self.assertFalse(g["delayed"]["priority"])

    def test_gain_and_loss(self):
        for i in (2,11):
            self.rows["original"][i].update(eligible=False,terminal=299)
        self.assertTrue(m.grade(self.rows)["delayed"]["priority"])
        self.rows["extended"][14].update(eligible=False,violations=1)
        self.assertFalse(m.grade(self.rows)["delayed"]["priority"])

    def test_missing(self):
        self.rows["extended"].pop()
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_pose(self):
        self.rows["extended"][0]["pose"][0]=1.2
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_crossed(self):
        self.rows["original"][7]["violations"]=1
        with self.assertRaises(ValueError):
            m.grade(self.rows)
