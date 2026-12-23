"""Zero-world delivery, exact programs and sampled scalar reconstruction."""

from contextlib import ExitStack
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import mujoco

from audit_gpu_batch_execution import same_bits
import check_creature_stride_sweep as other
import creature_stride_action as action
from creature_batch import bridge
import creature_stride_delivery as delivery
import creature_stride_sweep as trial
import creature_support_delivery as support
from gpu_quadruped_model import f32
import test_creature_batch as fixtures


class Commands(unittest.TestCase):
    def test_historical_test_binding(self):
        with patch.dict(os.environ):
            os.environ.pop("LOCO_STRIDE_TEST_DESIGN", None)
            self.assertEqual(fixtures.expected_test_core(), fixtures.CORE_SHA)

    def test_stride_binding(self):
        with patch.dict(os.environ, LOCO_STRIDE_TEST_DESIGN=trial.DESIGN_SHA):
            self.assertEqual(fixtures.expected_test_core(), trial.design()["core_sha256"])

    def test_wrong_design(self):
        with patch.dict(os.environ, LOCO_STRIDE_TEST_DESIGN="0"*64), self.assertRaises(ValueError):
            fixtures.expected_test_core()

    def test_crossed_ordinary(self):
        plan = trial.design()
        for digest in (fixtures.CORE_SHA, plan["ordinary_core_sha256"]):
            with patch.dict(os.environ, LOCO_STRIDE_TEST_DESIGN=trial.DESIGN_SHA), patch.object(
                    trial, "design", return_value=dict(plan, core_sha256=digest)), self.assertRaises(ValueError):
                fixtures.expected_test_core()

    def test_crossed_baseline(self):
        with patch.dict(os.environ, LOCO_STRIDE_TEST_DESIGN=trial.DESIGN_SHA), patch.object(
                trial, "design", return_value=dict(trial.design(), prior_core_sha256="0"*64)), self.assertRaises(ValueError):
            fixtures.expected_test_core()

    def test_grid_identity(self):
        self.assertEqual(len(set(action.FACTORS)), 216)
        self.assertEqual([list(item) for item in action.FACTORS], [other.factors(i) for i in range(216)])

    def test_identity(self):
        self.assertEqual(action.parse("stride_2_1_5_v107_251"), (5, 107))
        self.assertEqual(action.parse("stride_4_0_3_v108_010"), (7, 108))
        for index in (0, 1, 2, 3, 5, 7):
            self.assertEqual(action.parse(f"stride_4_0_3_r{index}_010"), (index, None))

    def test_refuse_wrong_identity(self):
        value = "stride_2_1_5_v108_251"
        for old, new in (("stride", "support"), ("_2_", "_19_"), ("_1_", "_2_"), ("_5_", "_6_"),
                         ("251", "252"), ("v108", "v216"), ("v108", "v9"), ("v108", "r4")):
            with self.assertRaises(ValueError):
                action.parse(value.replace(old, new))

    def test_actual_program(self):
        for index in range(216):
            opening = action.FACTORS[index][0]
            role = dict(opening=opening, index=index)
            for tick in (0, 72, 73, 96, 135, 136, 180, 181, 211, 240, 519):
                cmd = other.request(role, tick)
                self.assertEqual(action.command(opening, index, tick), (cmd["gait_family_id"], cmd["gait_amplitude"]))

    def test_returns(self):
        for opening in action.REFERENCES:
            for tick in range(520):
                value = action.command(opening, None, tick)
                self.assertEqual(value, ("lateral_wave", action.amplitude.level(opening, min(287, tick))))

    def test_rejected_clock(self):
        for tick in (-1, True, 0., 520, 1410):
            with self.assertRaises(ValueError):
                action.command(5, 0, tick)

    def test_rejected_program(self):
        for args in ((True, None), (0, 2), (4, None), (5, True), (7, 216), (5, 108), (7, 107)):
            with self.assertRaises(ValueError):
                action.command(*args, 181)

    def test_rejected_provider(self):
        entry = trial.panel(trial.ROUTE)[0][12]
        for changed in (dict(entry, profile=dict(entry["profile"], id="baseline")),
                        dict(entry, cell_id="stride_4_0_3_r3_002")):
            with self.assertRaises(ValueError):
                action.Cell(None, changed, seed=1062259)

    def test_wrong_clock_or_seed(self):
        entry = trial.panel(trial.ROUTE)[0][12]
        for seed, mode in ((1062259, "contact_gated"), (1, "clocked"), (1062259., "clocked")):
            with self.assertRaises(ValueError):
                action.Cell(None, entry, seed=seed, phase_mode=mode)

    def test_probe_scope(self):
        row = dict(binding=dict(cell_id="stride_2_1_5_v108_251"), outer_step=188,
                   stride=dict(family="discovery_stride_180_300_8", amplitude=1., inputs=None))
        delivery.verify(row, [0.]*8)
        for change in (dict(family="lateral_wave"), dict(amplitude=.625), dict(inputs={}), dict(phase=0)):
            with self.assertRaises(ValueError):
                delivery.verify(dict(row, stride=dict(row["stride"], **change)), [0.]*8)
        with self.assertRaises(ValueError):
            delivery.verify(dict(row, outer_step=193), [0.]*8)

    def test_probe_must_finish(self):
        item = delivery.Delivery.__new__(delivery.Delivery)
        item.read = list(action.PROBES[:-1])
        with self.assertRaises(ValueError):
            item.finish()


class RealInterface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trap = ExitStack()
        cls.addClassCleanup(trap.close)
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            trap.enter_context(patch.object(mujoco, name, side_effect=AssertionError("No worlds")))
        path = Path(os.environ["QUADRUPED_TEST_CORE"])
        if trial.digest(path) != trial.design()["core_sha256"]:
            raise ValueError("Wrong stride image")
        core = bridge.LocomotionCore(path)
        template = fixtures.fixture_methods._fixture(core)["provider_request"]["state"]
        cells, _, roles = trial.panel(trial.ROUTE)
        cls.cell, cls.role = cells[13], roles[13]
        batch = action.Batch(core, [cls.cell], seed=trial.SEED)
        trap.callback(batch.close)
        actor = batch.controllers[0]
        f = fixtures.fixture(actor.creature, template)
        native = fixtures.fixture_methods.PortableSearchControls.native.__func__(f, "gpu", 0)
        cls.metadata = dict(ordered_bodies=f.names, body_rootid=[0]+[1]*(len(f.names)-1))
        cls.checker = delivery.Delivery(core, cls.cell, trial.SEED, cls.metadata, trap)
        cls.auditor = other.Replay(core, cls.cell, seed=trial.SEED)
        trap.callback(cls.auditor.close)
        cls.motors = actor.creature["compiled"]["morphology"]["morphology_spec"]["actuators"]
        cls.snapshots = []
        prior = [0.]*8
        for tick in range(520):
            result, = batch.step([fixtures.observation(actor, f, tick)])
            result.update(outer_step=tick, native_observation=dict(native, time_s=tick/120))
            q = native["qpos"]
            row = dict(outer_step=tick, binding=actor.binding, prepared_qpos=q, prepared_qvel=native["qvel"],
                       prepared_time_s=tick/120, native_targets=[f32(x) for x in result["native_targets"]],
                       safe_no_actuation=result["resolution"]["safe_no_actuation"], samples=[dict(qpos=q)]*5,
                       delivery=support.project(result), stride=delivery.project(result))
            cls.snapshots.append((row, result, prior))
            prior = row["delivery"]["applied"]

    def test_replay_snapshots(self):
        maximum = [f32(item["maximum_target_speed_rad_s"]) for item in self.motors]
        alternate = []
        for row, result, prior in self.snapshots:
            delivery.verify(row, prior)
            self.assertTrue(same_bits(support.replay(row, self.cell, self.motors, prior), row["delivery"]["applied"]))
            self.checker.check(row)
            if other.replay(self.cell, self.role, row, prior, self.auditor, self.metadata, maximum, result):
                alternate.append(row["outer_step"])
        proof = self.checker.finish()
        self.assertEqual(proof["checked"], list(action.PROBES))
        self.assertEqual(proof["changed"], alternate)
        self.assertTrue(alternate and min(alternate) > 180)

    def test_reject_prior(self):
        row, _, prior = copy.deepcopy(self.snapshots[271])
        row["stride"]["inputs"]["stride_prior"]["previous"][0] += .01
        with self.assertRaises(ValueError):
            delivery.verify(row, prior)

    def test_reject_nondelivery(self):
        row, _, prior = copy.deepcopy(self.snapshots[303])
        row["stride"]["inputs"]["request"]["command"]["gait_family_id"] = "lateral_wave"
        with self.assertRaises(ValueError):
            delivery.verify(row, prior)

    def test_reject_bad_observation(self):
        row, _, prior = copy.deepcopy(self.snapshots[303])
        changed = row["prepared_qpos"].copy()
        changed[0] += 1.
        row["stride"]["inputs"]["native_observation"]["qpos"] = changed
        with self.assertRaises(ValueError):
            delivery.verify(row, prior)

    def test_reject_clock(self):
        _, actual, _ = copy.deepcopy(self.snapshots[181])
        actual["request"]["state"]["semantic_step"] = 180
        with self.assertRaises(ValueError):
            delivery.project(actual)

    def test_reject_non_probe_input(self):
        _, actual, _ = copy.deepcopy(self.snapshots[182])
        actual["stride_prior"] = {}
        with self.assertRaises(ValueError):
            delivery.project(actual)

    def test_reject_crossed_native_word(self):
        row, _, prior = copy.deepcopy(self.snapshots[519])
        row["native_targets"][4] += .005
        with self.assertRaises(ValueError):
            support.replay(row, self.cell, self.motors, prior)
