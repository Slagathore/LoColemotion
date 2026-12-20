"""No-world controls for a one-way spread-to-extension controller."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import creature_spread as m
import test_creature_righting as shared


class SpreadChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=shared.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.template=shared._fixture(cls.core)["provider_request"]["state"]

    def setUp(self):
        shared.RightingControls.setUp(self)
        self.specs={k:json.loads((m.HERE/m.file(k)).read_bytes()) for k in m.ROLES}
        self.rows={k:[dict(body_index=b,condition_index=0,start_index=s,candidate_index=p,
                         roll_rad=roll,pose=m.pose(k,roll),steps=2400,decisions=480,reactions=2400,
                         terminal=300,violations=0,eligible=True) for b in range(3)
                         for s,roll in enumerate(m.TILTS) for p in range(3)]
                   for k in ("mild","spread")}

    def batch(self):
        cells=m.righting.expand(m.population(True))["cells"][:3]
        b=m.Batch(self.core,cells,seed=1061211)
        self.addCleanup(b.close)
        return b

    def test_stages(self):
        for role,c in self.specs.items():
            m.validate(c)
            self.assertTrue(m.contact.enabled(c))
            self.assertEqual(len(m.righting.expand(c["righting_spec"])["cells"]),6 if role=="route" else 18)

    def test_refuse_changed_reactions(self):
        q=self.specs["spread"]
        for changed in (dict(q,contact_reactions=m.contact.POLICY),dict(q,study="other"),
                        dict(q,spread_reactions=dict(m.contact.POLICY,every_internal_step=False))):
            with self.assertRaises(ValueError):
                m.contact.enabled(changed)

    def test_legacy_route_only(self):
        q=dict(mode="development_discovery",capture_mode="full",righting_spec={},
               contact_reactions=m.contact.POLICY)
        with self.assertRaises(ValueError):
            m.contact.enabled(q)
        self.assertTrue(m.contact.enabled(dict(q,mode="route_ghost")))

    def test_binding(self):
        q=self.specs["spread"]
        for v in (dict(q,seed=5),dict(q,outer_steps=479),dict(q,capture_mode="compact_v1"),
                  dict(q,spread_role="mild"),dict(q,predecessor={})):
            with self.assertRaises(ValueError):
                m.validate(v)

    def test_initial(self):
        for role,c in self.specs.items():
            with patch.object(m.righting,"ground_clearance",return_value=-.14):
                q,v=m.initial_arrays([{},{}],dict(c,initial_roll_angles_rad=m.TILTS))
            self.assertEqual(q.shape,(2,15))
            self.assertFalse(np.any(v))
            for k,theta in enumerate(m.TILTS):
                want=m.START if role=="spread" or (role=="route" and k==1) else m.standing.START
                np.testing.assert_array_equal(q[k,7:],np.asarray(want,dtype=np.float32))
                self.assertAlmostEqual(q[k,2],.145)

    def test_malformed_start(self):
        for role,x in (("mild",0.),("invalid",.90)):
            with self.assertRaises(ValueError):
                m.pose(role,x)

    def test_batch_scalar(self):
        b=self.batch()
        single=[m.Cell(self.core,c,seed=1061211) for c in m.righting.expand(m.population(True))["cells"][:3]]
        for cell in single:
            self.addCleanup(cell.close)
        for step in range(148):
            obs=shared.RightingControls.observations(self,b,step)
            rows=b.step(obs)
            self.assertEqual(rows,[cell.step(v) for cell,v in zip(single,obs,strict=True)])
            self.assertFalse(any(rows[0]["native_targets"]))
            self.assertEqual(rows[2]["resolution"]["spread_release"],step>=72)
            self.assertFalse("spread_release" in rows[1]["resolution"])
            if step>=72:
                self.assertTrue(all(item["target_position_rad"]==0 for item in rows[2]["resolution"]["ordered_commands"]))

    def test_early_release_latches(self):
        b=self.batch()
        for step in range(4):
            obs=shared.RightingControls.observations(self,b,step,inverted=step!=1)
            z=b.step(obs)[2]["resolution"]
            self.assertEqual(z["spread_release"],step>=1)

    def test_atomic(self):
        b=self.batch()
        rows=shared.RightingControls.observations(self,b,0,inverted=False)
        rows[-1]["cell_id"]="crossed"
        with self.assertRaises(ValueError):
            b.step(rows)
        self.assertTrue(all(v.step_index==0 and not v.released for v in b.controllers))

    def test_coverage_refusal(self):
        with self.assertRaises(ValueError):
            m.coverage(Path("."),self.specs["route"],dict(ok=True,synthetic=False,gpu_worlds=5))

    def test_support_order(self):
        for pair,force in (([0,3],10.),([3,0],-10.)):
            sample=dict(step=7,time_s=.25,cell=0,contacts=[dict(native_index=1,geom=pair)])
            reaction=dict(sample,contacts=[dict(native_index=1,force_world=[0.,0.,force,0.,0.,0.])])
            self.assertTrue(m.has_support(sample,reaction))
            reaction["contacts"][0]["force_world"][2]*=-1
            self.assertFalse(m.has_support(sample,reaction))

    def test_support_join(self):
        z=dict(step=7,time_s=.25,cell=0,contacts=[dict(native_index=1,geom=[0,1])])
        r=dict(z,contacts=[dict(native_index=1,force_world=[0.,0.,10.,0.,0.,0.])])
        for v in (dict(z,time_s=.2),dict(z,contacts=[]),
                  dict(z,contacts=[dict(native_index=2,geom=[0,1])]),
                  dict(z,contacts=[dict(native_index=1,geom=[1,2])])):
            with self.assertRaises(ValueError):
                m.has_support(v,r)

    def test_no_unique_gain(self):
        score=m.grade(self.rows)
        self.assertEqual(score["eligible_starts"],36)
        self.assertEqual(score["pose_neutral"]["ties"],3)
        self.assertFalse(score["delay_given_mild"]["priority"])

    def test_signed_dwell(self):
        for index in (1,7):
            self.rows["mild"][index].update(terminal=299,eligible=False)
        result=m.grade(self.rows)
        self.assertTrue(result["delay_given_mild"]["priority"])
        self.assertTrue(result["pose_neutral"]["priority"])
        self.rows["spread"][13].update(violations=1,eligible=False)
        self.assertFalse(m.grade(self.rows)["pose_neutral"]["priority"])

    def test_crossing(self):
        self.rows["spread"][5].update(terminal=2000,violations=1,eligible=False)
        self.assertEqual(m.grade(self.rows)["delay_given_spread"]["losses"],1)
        self.rows["spread"][5].update(eligible=True)
        with self.assertRaises(ValueError):
            m.grade(self.rows)

    def test_duplicate_or_missing(self):
        s=self.rows["mild"]
        for rows in (s[:-1],s[1:]+[s[-1]]):
            with self.assertRaises(ValueError):
                m.grade(dict(self.rows,mild=rows))

    def test_changed_time_or_pose(self):
        row=self.rows["mild"][1]
        for change in ({"pose":m.START},{"reactions":2399},{"roll_rad":-.90},{"decisions":100}):
            with self.assertRaises(ValueError):
                m.grade(dict(self.rows,mild=[self.rows["mild"][0],dict(row,**change)]+self.rows["mild"][2:]))


if __name__=="__main__":
    unittest.main()
