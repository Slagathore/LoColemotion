"""Production batch selection and synthetic refusal controls without worlds."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

import creature_capture_projection as guard
import creature_native as n

pool=guard.pool


class Groups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        protocol=pool.read(pool.DISTAL_PLAN)
        cls.plans=[key for block in (protocol["wider_repeat"],protocol)
                   for key in (block["route"],*block["main"])]
        cls.example=n.declaration(pool.HERE/(cls.plans[0]+".json"))

    def setUp(self):
        self.full=deepcopy(self.example)
        self.child=n.batch_contract(self.full,[0,1,2])

    def refused(self,doc):
        with self.assertRaises(ValueError):
            n.capture.streams(doc,True)

    def test_project_real_partitions(self):
        groups=worlds=0
        core=Path(os.environ["QUADRUPED_TEST_CORE"])
        for name in self.plans:
            path=pool.HERE/(name+".json")
            raw=pool.read(path)
            guard.validate(raw)
            self.assertTrue(pool.check_contract(raw))
            parent=n.declaration(path)
            pre=n.preflight(parent,core)
            self.assertEqual((pre["solver_steps"],pre["world_build_count"]),(0,0))
            for group in pre["batches"]:
                child=n.batch_contract(parent,group["cell_indices"])
                self.assertTrue(n.capture.options(child)["full"])
                self.assertEqual(n.readback.options(child)["mode"],"shared_snapshot")
                self.assertEqual(n.capture.streams(child,True),
                    ["controller","trace","timing","readback","reactions"])
                groups+=1
                worlds+=len(child["cells"])
        self.assertEqual((groups,worlds),(70,210))

    def test_no_child_can_admit_replay(self):
        with self.assertRaises(ValueError):
            pool.check_contract(self.child)
        with self.assertRaises(ValueError):
            n.comparison.validate(self.child,pool.HERE/(self.plans[0]+".json"))

    def test_original_not_reopened(self):
        for name in self.plans:
            doc=guard.original(name)
            with self.assertRaises(ValueError):
                guard.validate(doc)
            with self.assertRaises(ValueError):
                pool.check_contract(doc)

    def test_child_relabelled_as_parent(self):
        self.refused(dict(self.child,batch_partition="body_shape"))

    def test_parent_relabelled_as_child(self):
        self.refused(dict(self.full,batch_partition="single"))

    def test_duplicate(self):
        self.child["cells"][1]=deepcopy(self.child["cells"][0])
        self.refused(self.child)

    def test_omitted(self):
        self.refused(n.batch_contract(self.full,[0,1]))

    def test_shifted_window(self):
        self.refused(n.batch_contract(self.full,[1,2,3]))

    def test_permuted(self):
        self.refused(n.batch_contract(self.full,[0,2,1]))

    def test_crossed_signs(self):
        self.refused(n.batch_contract(self.full,[0,1,5]))

    def test_changed_control(self):
        self.child["cells"][0]["profile"]["id"]="unregistered"
        self.refused(self.child)

    def test_signed_zero(self):
        self.assertEqual(self.child["initial_lateral_velocities_m_s"][0],0.)
        self.child["initial_lateral_velocities_m_s"][0]*=-1.
        self.refused(self.child)

    def test_changed_metadata(self):
        self.child["righting_metadata"].reverse()
        self.refused(self.child)

    def test_initial_tilt(self):
        self.child["initial_roll_angles_rad"][1]*=-1
        self.refused(self.child)

    def test_contact_capacity(self):
        self.refused(dict(self.child,naconmax=191))

    def test_cannot_widen_pool(self):
        self.refused(dict(self.child,post_worker=dict(self.child["post_worker"],width=3)))

    def test_crossed_identity(self):
        self.refused(dict(self.child,campaign_id=self.plans[5]))

    def test_scope_expansion(self):
        self.refused(dict(self.child,training_data_authority=True))

    def test_duplicate_control_count(self):
        self.child["safety_controls"].append(self.child["safety_controls"][-1])
        self.refused(self.child)

    def test_unchanged_fields(self):
        for k in self.plans:
            doc=pool.read(pool.HERE/(k+".json"))
            old=guard.original(k)
            self.assertEqual(set(doc),set(old))
            self.assertEqual({a for a in doc if not pool.same_bits(doc[a],old[a])},
                {"safety_controls","production_entrypoints","post_worker","campaign_id"})
            self.assertEqual(doc["safety_controls"][:-2]+doc["safety_controls"][-1:],old["safety_controls"])
            for bad in (dict(doc,outer_steps=1),dict(doc,decision={}),dict(doc,predecessor={}),
                        dict(doc,maximum_reader_wall_seconds=42)):
                with self.assertRaises(ValueError):
                    guard.validate(bad)
