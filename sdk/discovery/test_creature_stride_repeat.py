"""Protect the new full route and reject any crossing of historical and repeated programs."""

from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import mujoco

import check_creature_stride_repeat as check
import check_creature_stride_sweep as earlier
import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_stride_action as short
import creature_stride_delivery as delivery
import creature_stride_repeat as study
import creature_stride_repeat_action as action
import creature_support_delivery as support
from creature_batch import bridge
from gpu_quadruped_model import f32
import test_creature_batch as fixtures


class FullProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = study.design()
        cls.pilot = study.declaration(study.ROUTE)
        cls.main = study.declaration(check.FILES[0])

    def test_manifest(self):
        self.assertEqual(list(study.FILES), check.FILES)
        bucket = []
        for f in [study.ROUTE, *study.FILES]:
            c = native.declaration(study.HERE / f)
            self.assertEqual(c, study.expanded(f))
            self.assertEqual(study.panel(f)[2], check.verify_grid(f, c))
            bucket.extend(t["cell_id"] for t in c["cells"])
        self.assertEqual(len(set(bucket)), 144)
        self.assertEqual(len(bucket), 144)

    def test_reference_balance(self):
        counts = Counter()
        for f in study.FILES:
            names = study.panel(f)[2]
            for i, r in enumerate(names):
                if i % 2:
                    self.assertNotEqual(names[i-1]["start"], r["start"])
                    self.assertEqual(names[i-1]["arm"], r["arm"])
                    self.assertEqual(names[i-1]["index"], r["index"])
                counts[r["body"], r["start"], r["group"], r["index"] or -1-r["opening"]] += 1
        for b in (2, 4):
            for side in (0, 1):
                for k in range(3):
                    for role in (-1, -2, -3, -4, -6, -8, 187, 2, 109):
                        self.assertEqual(counts[b, side, k, role], 2 if role in (-6, -8) else 1)

    def test_pilot(self):
        self.assertFalse(comparison.requires_route(self.pilot))
        self.assertTrue(comparison.requires_route(self.main))
        self.assertEqual(self.pilot["readback"], dict(mode="shared_snapshot", reference_check=True))
        self.assertEqual(self.main["readback"], dict(mode="shared_snapshot", reference_check=False))
        self.assertEqual(native.controller_types(self.main), (action.Batch, action.Cell))

    def test_full_streams(self):
        for decl in (self.main, self.pilot):
            self.assertEqual(capture.options(decl), {"active": True, "full": True})
            self.assertEqual(set(capture.streams(decl, True)), {"trace", "controller", "compact", "readback", "timing"})
            self.assertNotIn("capture_reference", decl)

    def test_image_dispatch(self):
        for decl in (self.main, self.pilot):
            suites = native.gates(decl)
            self.assertEqual(study.base.gate_images(decl, suites), decl["gate_images"])
            for section in ("stride-repeat", "stride-retention", "stride-segments", "stride-images"):
                self.assertEqual(decl["gate_images"][section], decl["core_sha256"])
        with self.assertRaises(ValueError):
            study.base.gate_images(dict(self.main, stride_repeat={}), native.gates(self.main))

    def test_mutations(self):
        for key, value in (("capture_mode", "compact_v1"), ("maximum_worlds_per_batch", 4), ("outer_steps", 520),
                           ("safety_controls", self.main["safety_controls"][:-1]), ("minimum_free_storage_bytes", 0),
                           ("maximum_worker_wall_seconds", 3601), ("seed", True), ("mode", "route_ghost"),
                           ("capture_reference", {}), ("stride_inputs", {}), ("stride_repeat", {}),
                           ("readback", self.pilot["readback"]), ("core_sha256", self.main["baseline_core_sha256"])):
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.validate(dict(self.main, **{key: value}))

    def test_identity_downgrade(self):
        for c in (self.main, self.pilot):
            altered = c.copy()
            del altered["study"]
            with self.assertRaises(ValueError):
                comparison.validate(altered, study.HERE / (c["campaign_id"]+".json"))
            with self.assertRaises(ValueError):
                study.validate(dict(c, campaign_id=study.base.ROUTE[:-5]))

    def test_independent_assignment(self):
        for bad in (-1, True, 12, 21):
            with self.assertRaises(AssertionError):
                check.assignment(check.FILES[1], bad)
        with self.assertRaises(AssertionError):
            check.assignment(study.previous.ROUTE, 0)

    def test_changed_grid(self):
        c = study.expanded(study.ROUTE)
        for key in ("initial_lateral_velocities_m_s", "cells"):
            copy = deepcopy(c)
            copy[key][0], copy[key][1] = copy[key][1], copy[key][0]
            with self.assertRaises(AssertionError):
                check.verify_grid(study.ROUTE, copy)

    def test_unselected(self):
        for bad in ("repeat_2_0_0_v188_00", "repeat_4_1_0_v002_22", "repeat_4_1_3_r2_12", "stride_2_0_0_v002_000",
                    "repeat_4_1_1_r6_00", "repeat_1_0_3_r1_00"):
            with self.assertRaises(ValueError):
                action.parse(bad)

    def test_horizon(self):
        for tick in (True, -1, 1440):
            with self.assertRaises(ValueError):
                action.command(5, 2, tick)
        with self.assertRaises(ValueError):
            short.command(5, 2, 520)
        with self.assertRaises(ValueError):
            action.command(5, 1, 520)
        with self.assertRaises(ValueError):
            action.command(5, 187, 1439)

    def test_exact_prefix(self):
        for r in study.panel(study.ROUTE)[2]:
            for t in range(520):
                self.assertEqual(action.command(r["opening"], r["index"], t), short.command(r["opening"], r["index"], t))

    def test_long_probes(self):
        self.assertEqual(action.PROBES, earlier.LONG_READ)
        self.assertEqual(action.PROBES[:11], short.PROBES)
        self.assertEqual(action.PROBES[-1], 1439)
        for r in study.panel(study.ROUTE)[2]:
            for t in (*action.PROBES, 0, 72, 136, 521):
                cmd = earlier.request(r, t, repeat=True)
                self.assertEqual((cmd["gait_family_id"], cmd["gait_amplitude"]),
                                 action.command(r["opening"], r["index"], t))
                self.assertEqual(cmd["valid_through_step"], t)

    def test_old_pilot_cannot_supply_route(self):
        with self.assertRaises(ValueError):
            study.coverage(None, study.previous.expanded(study.previous.ROUTE), {})

    def test_missing_late_probes(self):
        witness = delivery.Delivery.__new__(delivery.Delivery)
        witness.program = action
        witness.read = list(short.PROBES)
        with self.assertRaises(ValueError):
            witness.finish()

    def test_no_pilot_alias(self):
        self.assertFalse(set(study.FILES) & set(study.previous.FILES))
        for file in [study.ROUTE, *study.FILES]:
            cell = study.panel(file)[0][0]
            with self.assertRaises(ValueError):
                short.parse(cell["cell_id"])


class Controller(unittest.TestCase):
    def test_last_decision(self):
        # Full scalar and batch interface check on a real discovery image, zero worlds.
        with ExitStack() as trap:
            for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
                trap.enter_context(patch.object(mujoco, name, side_effect=AssertionError("No physics")))
            path = Path(os.environ["QUADRUPED_TEST_CORE"])
            self.assertEqual(study.base.digest(path), study.design()["core_sha256"])
            core = bridge.LocomotionCore(path)
            template = fixtures.fixture_methods._fixture(core)["provider_request"]["state"]
            cells, _, roles = study.panel(study.ROUTE)
            cell, role = cells[5], roles[5]
            batch = action.Batch(core, [cell], seed=1062259)
            trap.callback(batch.close)
            actor = batch.controllers[0]
            f = fixtures.fixture(actor.creature, template)
            obs = fixtures.fixture_methods.PortableSearchControls.native.__func__(f, "gpu", 0)
            meta = dict(ordered_bodies=f.names, body_rootid=[0]+[1]*(len(f.names)-1))
            witness = delivery.Delivery(core, cell, 1062259, meta, trap)
            second = earlier.Replay(core, cell, seed=1062259)
            trap.callback(second.close)
            motors = actor.creature["compiled"]["morphology"]["morphology_spec"]["actuators"]
            limits = [f32(item["maximum_target_speed_rad_s"]) for item in motors]
            prior, changes = [0.]*8, []
            for tick in range(1440):
                result, = batch.step([fixtures.observation(actor, f, tick)])
                result.update(outer_step=tick, native_observation=dict(obs, time_s=tick/120))
                row = dict(outer_step=tick, binding=actor.binding, prepared_qpos=obs["qpos"],
                           prepared_qvel=obs["qvel"], prepared_time_s=tick/120,
                           native_targets=[f32(x) for x in result["native_targets"]],
                           safe_no_actuation=result["resolution"]["safe_no_actuation"],
                           samples=[dict(qpos=obs["qpos"])]*5, delivery=support.project(result),
                           stride=delivery.project(result))
                delivery.verify(row, prior)
                witness.check(row)
                if earlier.replay(cell, role, row, prior, second, meta, limits, result, repeat=True):
                    changes.append(tick)
                prior = row["delivery"]["applied"]
            proof = witness.finish()
            self.assertEqual(proof["checked"], list(earlier.LONG_READ))
            self.assertEqual(proof["changed"], changes)
            self.assertTrue(any(180 < t < 520 for t in changes) and any(t >= 520 for t in changes))
            wrong = dict(row, stride=dict(row["stride"], inputs=None))
            with self.assertRaises(ValueError):
                delivery.verify(wrong, prior)
