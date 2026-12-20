"""Distal pivot placement, frozen commands and signed-pair grading."""
import json
import unittest
from unittest.mock import patch

import numpy as np
import creature_distal_loading as m


class DistalChecks(unittest.TestCase):
    def setUp(self):
        self.specs={k:json.loads((m.HERE/m.file(k)).read_bytes()) for k in m.ROLES}
        self.rows={role:[dict(body_index=b,condition_index=0,start_index=s,candidate_index=p,
                    roll_rad=theta,pose=m.pose(role,theta),steps=2400,decisions=480,reactions=2400,
                    early=dict(complete_clean=True),terminal=300,violations=0,eligible=True)
                    for b in range(3) for s,theta in enumerate(m.tilts(role)) for p in range(3)]
                    for role in m.ROLES[1:]}

    def test_scope(self):
        for k,c in self.specs.items():
            m.validate(c)
            self.assertTrue(m.contact.enabled(c))
            self.assertEqual(len(m.righting.expand(c["righting_spec"])["cells"]),12 if k=="route" else 36)

    def test_precursor(self):
        with self.assertRaises(ValueError):
            m.validate(dict(self.specs["positive_reference"],predecessor={}))

    def test_capture(self):
        q=self.specs["positive_prepared"]
        for changed in (dict(q,study="other"),dict(q,contact_reactions=m.contact.POLICY),
                        dict(q,distal_reactions=dict(m.contact.POLICY,every_internal_step=False)),
                        dict(q,repeat_reactions=m.contact.POLICY),dict(q,wider_reactions=m.contact.POLICY),dict(q,post_worker={}),
                        dict(q,outer_steps=481),dict(q,maximum_worlds_per_batch=2)):
            with self.assertRaises(ValueError):
                m.contact.enabled(changed)

    def test_no_pose_leakage(self):
        for k,c in self.specs.items():
            profiles=c["righting_spec"]["profiles"]
            self.assertEqual(profiles,m.earlier.population(k=="route")["profiles"])
            self.assertEqual(profiles[2]["pose_a"],[.75,0.]*2+[-.75,0.]*2)

    def test_setup(self):
        for role in m.ROLES:
            angles=m.tilts(role)
            n=len(angles)
            with patch.object(m.righting,"ground_clearance",return_value=-.15) as bottom:
                q,v=m.initial_arrays([{}]*n,dict(self.specs[role],initial_roll_angles_rad=angles))
                self.assertEqual(bottom.call_args_list[-1].args[2],m.pose(role,angles[-1]))
            np.testing.assert_equal(v,np.zeros((n,14)))
            np.testing.assert_allclose(q[:,2],.155)
            np.testing.assert_allclose(q[:,7:],[m.pose(role,x) for x in angles])

    def test_mirror(self):
        for angle in m.ANGLES:
            for variant in ("prepared","reference"):
                right=m.pose("positive_"+variant,angle)
                left=m.pose("negative_"+variant,-angle)
                self.assertEqual(right,left[2:4]+left[:2]+left[6:]+left[4:6])
                for actual,limit in zip(right,[1.6,1.1]*4,strict=True):
                    self.assertLessEqual(abs(actual/limit),.9)

    def test_reference_link(self):
        x,y,z,t=m.ANGLES
        self.assertEqual(m.pose("positive_reference",x),[1.44,0.]*2+[-1.44,0.]*2)
        self.assertEqual(m.pose("positive_prepared",x),m.pose("positive_reference",y))
        self.assertEqual(m.pose("positive_prepared",y),m.pose("positive_reference",z))
        self.assertEqual(m.pose("positive_prepared",z),[0.,0.,1.44,.99,0.,0.,-1.44,-.99])

        self.assertEqual(m.pose("positive_prepared",t),[1.44,.99,0.,0.,-1.44,-.99,0.,0.])

    def test_start(self):
        for k,x in (("positive",1.45),("positive_reference",-1.45),("negative_prepared",-2.100001)):
            with self.assertRaises(ValueError):
                m.pose(k,x)

    def test_route_missing(self):
        with self.assertRaises(ValueError):
            m.coverage(None,self.specs["route"],dict(ok=False))

    def test_tie(self):
        g=m.grade(self.rows)
        self.assertEqual(g["eligible_starts"],144)
        self.assertFalse(g["stages"][2]["profiles"]["delayed"]["terminal"]["priority"])

    def test_gain_and_loss(self):
        for i in (2,14):
            self.rows["positive_reference"][i].update(eligible=False,terminal=299)
        def result():
            return m.grade(self.rows)["stages"][0]["profiles"]["delayed"]["terminal"]
        self.assertTrue(result()["priority"])
        self.rows["negative_prepared"][26].update(eligible=False,terminal=299)
        self.assertFalse(result()["priority"])
        self.assertEqual(result()["changes"],[1,1,-1])

    def test_crossing_on_tie(self):
        for i in (2,14,26):
            self.rows["negative_reference"][i].update(eligible=False,terminal=299)
        self.rows["positive_prepared"][26].update(eligible=False,violations=1)
        g=m.grade(self.rows)["stages"][0]["profiles"]["delayed"]["terminal"]
        self.assertEqual((g["wins"],g["losses"]),(2,0))
        self.assertFalse(g["priority"])

    def test_loading_separate(self):
        for k in (8,20):
            self.rows["negative_reference"][k]["early"]["complete_clean"]=False
        g=m.grade(self.rows)["stages"][2]["profiles"]["delayed"]
        self.assertTrue(g["loading"]["priority"])
        self.assertFalse(g["terminal"]["priority"])

    def test_duplicate(self):
        self.rows["positive_reference"][1]=self.rows["positive_reference"][0]
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_arm(self):
        self.rows["negative_prepared"][3]["roll_rad"]=m.ANGLES[1]
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_missing(self):
        self.rows["positive_prepared"].pop()
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_pose(self):
        self.rows["positive_prepared"][0]["pose"][0]=1.2
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_crossed(self):
        self.rows["positive_reference"][7]["violations"]=1
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_pool_binding(self):
        q=self.specs["positive_reference"]
        for fields in (dict(width=1),dict(evidence_sha256="1"*64),dict(serial_reference=True),
                       dict(protocol_sha256="a"*64),dict(width=True)):
            with self.assertRaises(ValueError):
                m.validate(dict(q,post_worker=dict(q["post_worker"],**fields)))

    def test_no_parallel_shortcut(self):
        q=self.specs["route"]
        with self.assertRaises(ValueError):
            m.validate(dict(q,post_worker=m.pool.distal_settings(False)))
        with self.assertRaises(ValueError):
            m.validate(dict(q,maximum_reader_wall_seconds=901))
