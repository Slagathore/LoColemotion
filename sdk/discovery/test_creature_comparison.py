"""Refusal controls for the shared full-capture route prerequisite."""
from pathlib import Path
import unittest

import creature_comparison as m


class ComparisonChecks(unittest.TestCase):
    def setUp(self):
        self.c = dict(mode="route_ghost",cells=[{}]*4,outer_steps=12,study="stand_v1")
        self.r = dict(contract=self.c,source_commit="frozen",source_status=[],bindings={"source":{}},
            ok=True,physical_started=True,physical_launch_requested=True,synthetic=False,
            source_runtime_unchanged=True,zero_world_gate_passed=True,safety_controls={"demo":2},
            audit=dict(ok=True,synthetic=False,reader_world_build_count=0,gpu_worlds=4,
                       controller_rows_replayed=48,native_rows_verified=240))

    def check(self):
        m.ready(self.r,"frozen",{"source":{}},self.c,{"demo":2})

    def test_legacy_disjoint(self):
        self.assertIsNone(m.lane({}))
        self.assertFalse(m.requires_route(self.c))
        self.assertTrue(m.requires_route(dict(self.c,mode="development_discovery")))
        self.assertEqual(m.dependencies({}),[])

    def test_unknown_or_missing(self):
        with self.assertRaises(ValueError):
            m.lane({"study":"other"})
        with self.assertRaises(ValueError):
            m.validate({"campaign_id":"creature_stand_v1"},Path("alias.json"))

    def test_ready(self):
        self.check()

    def test_drift(self):
        for k,v in (("source_commit","other"),("source_status",["edit"]),("bindings",{}),("contract",{})):
            with self.subTest(field=k),self.assertRaises(ValueError):
                self.r[k] = v
                self.check()
            self.setUp()

    def test_never_ran(self):
        for k,v in (("ok",False),("physical_started",False),("synthetic",True),
                    ("physical_launch_requested",False),("source_runtime_unchanged",False)):
            with self.subTest(field=k),self.assertRaises(ValueError):
                self.r[k] = v
                self.check()
            self.setUp()

    def test_gate(self):
        self.r["safety_controls"] = {"demo":1}
        with self.assertRaises(ValueError):
            self.check()
        self.setUp()
        self.r["zero_world_gate_passed"] = False
        with self.assertRaises(ValueError):
            self.check()

    def test_incomplete_replay(self):
        for k,v in (("controller_rows_replayed",47),("native_rows_verified",239),
                    ("gpu_worlds",5),("synthetic",True),("reader_world_build_count",1),("ok",False)):
            with self.subTest(field=k),self.assertRaises(ValueError):
                self.r["audit"][k] = v
                self.check()
            self.setUp()

    def test_outside_archive(self):
        with self.assertRaisesRegex(ValueError,"archive boundary"):
            m.route_receipt(Path(__file__),dict(self.c,mode="development_discovery"),"frozen",{},m.ROOT)


if __name__ == "__main__":
    unittest.main()
