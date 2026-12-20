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


class WorkerReadbackChecks(unittest.TestCase):
    """Run the real worker through its first journal with inert model and device doubles."""

    def first_journal(self, file, grouped):
        from contextlib import ExitStack
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        import sys
        import creature_native as worker
        import creature_packed_readback as trial
        from creature_readback import PreparedReadback

        c = worker.declaration(m.HERE / file)
        # The engine model intentionally has no buffer methods. A collision must fail here.
        engine = object()
        wp, mjw, mj, batch = (MagicMock() for _ in range(4))
        data = mjw.put_data.return_value
        data.qpos.numpy.return_value = [0]
        data.qvel.numpy.return_value = [0]
        data.time.numpy.return_value = [0]
        spec = dict(ordered_actuators=[], ordered_joints=[], initial_qpos=[0,0,0])
        creature = dict(model_xml="inert", binding={}, spec=spec)
        cell = SimpleNamespace(creature=creature, cell_id="stub",
                               binding=dict(descriptor_sha256="stub", model_xml_sha256="stub"))
        batch.controllers = [cell]
        lease = PreparedReadback(None)
        with ExitStack() as stack:
            def stub(module, key, **kw):
                return stack.enter_context(patch.object(module, key, **kw))
            # Keep real containment checks. No constructor, integration or device operation escapes.
            stack.enter_context(patch.dict(sys.modules, {"warp":wp, "mujoco_warp":mjw}))
            stub(worker, "mujoco", new=mj)
            stub(worker, "bridge")
            stub(worker, "controller_types", return_value=(lambda *a, **kw: batch,))
            for key in ("write_new", "model_snapshot", "native_metadata", "validate_model_evidence",
                        "robot_view", "SubstepHistory", "integration_sequence", "StreamValidator",
                        "bind_contact_compatibility_view", "verify_view", "observation_native"):
                stub(worker, key)
            stub(worker, "initial_arrays", return_value=([0],[0]))
            stub(worker, "pack_models", return_value=(engine, {"source_models":[{}]}))
            stub(worker, "read_snapshot", return_value={"contacts":[[]]})
            ordinary = stub(worker.readback, "PreparedReadback", return_value=lease)
            factory = stub(trial, "Buffers")
            buffers = factory.return_value
            buffers.begin.return_value = lease
            buffers.finish.return_value = {"step":0}
            capture = stub(worker, "prepared_step", side_effect=ValueError("journal reached"))
            with self.assertRaisesRegex(ValueError, "journal reached"):
                worker.run_batch(MagicMock(), c, "no-core")
            mjw.step1.assert_called_once_with(engine, data)
            capture.assert_called_once()
            record = capture.call_args.kwargs["readback_journal"]
            self.assertTrue(lease.used)
            self.assertFalse(lease.active)
            self.assertEqual(len(record["reference"]), int(c["readback"]["reference_check"]))
            if grouped:
                factory.assert_called_once_with()
                ordinary.assert_not_called()
                buffers.begin.assert_called_once_with(data, 0)
                buffers.finish.assert_called_once_with(data, lease, 0)
                self.assertEqual(record["transfer"], {"step":0})
            else:
                ordinary.assert_called_once_with(data)
                factory.assert_not_called()
                self.assertNotIn("transfer", record)

    def test_stand_shared_lease(self):
        import creature_stand as stand
        self.first_journal(stand.ROUTE, False)

    def test_transfer_common_control(self):
        import creature_packed_readback as trial
        self.first_journal(trial.file("a1"), False)

    def test_transfer_candidate(self):
        import creature_packed_readback as trial
        self.first_journal(trial.ROUTE, True)


if __name__ == "__main__":
    unittest.main()
