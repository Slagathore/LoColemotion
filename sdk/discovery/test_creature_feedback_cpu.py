"""Check the actual CPU interval with inert data and the archived interrupted reply."""

from io import BytesIO
import json
import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import creature_feedback_contract as contract
import creature_feedback_cpu as cpu
from creature_feedback_session import check_consumption


class Values(list):
    def tolist(self):
        return list(self)


def state():
    return SimpleNamespace(
        qpos=Values([0.0] * 15),
        qvel=Values([0.0] * 14),
        ctrl=Values([0.0] * 8),
        ncon=0,
        nefc=0,
        actuator_force=Values([0.0] * 8),
        qfrc_actuator=Values([0.0] * 14),
        sensordata=Values([0.0] * 16),
        warning=[SimpleNamespace(number=0) for _ in range(7)],
        time=0.0,
    )


class Interval(unittest.TestCase):
    def setUp(self):
        self.data = state()
        self.reply = ([0.5, -0.0, 0.25, 0.0, -0.9, -0.5, 1.75, -0.0], "a" * 64)
        self.stream = BytesIO()

    def begin(self, reply, step=0):
        return cpu.begin_interval(self.data.ctrl, reply, step, 33)

    def simulate(self, expected, change=None, tick=0):
        def step(model, data):
            data.time += 1.0 / 600
            if change:
                change(data)

        zero = dict(actuator_force_nm=0.0, joint_actuator_force_nm=0.0)
        with patch.object(cpu.mj, "mj_step1") as prepare, patch.object(cpu.mj, "mj_step2", step), \
                patch.object(cpu, "cpu_contacts", return_value=[]), \
                patch.object(cpu, "named_force_samples", return_value=zero):
            cpu.advance(None, self.data, range(8), range(8), self.stream, tick, expected)
        self.assertEqual(prepare.call_count, 4)
        return [json.loads(s)["update"] for s in self.stream.getvalue().splitlines()]

    def test_interrupted_first_update(self):
        root = contract.ARCHIVE / "sdk2-feedback-walk-route-v3"
        path = root / "motion-mujoco_0_baseline"
        plan = contract.load(contract.PLAN)["cpu_interval"]
        for name, digest in plan["fixture"].items():
            self.assertEqual(contract.sha(root / name), digest)
        request = path / "ask_0000.json"
        reply = path / "reply_0000.json"
        packet = contract.load(root / "motion-mujoco_0_baseline.json")
        targets = cpu.accept(packet, contract.load(reply), 0, contract.sha(request))
        response = targets, contract.sha(reply)
        old = [json.loads(x) for x in (path / "samples.jsonl").read_bytes().splitlines()]
        self.assertEqual(len(old), 2)
        sample = old[1]["update"]
        self.assertEqual(sample["step"], 1)
        self.assertFalse(cpu.match64(sample["ctrl"], response))
        expected, digest = self.begin(response)
        self.assertEqual(digest, contract.sha(reply))
        cpu.verify_step(sample, expected)
        self.assertTrue(cpu.match64(self.data.ctrl, expected))

    def test_exact_interval(self):
        expected, receipt = self.begin(self.reply)
        self.reply[0][0] = 0.0
        self.assertEqual(expected[0], 0.5)
        self.assertEqual(receipt, "a" * 64)
        rows = self.simulate(expected)
        self.assertEqual([r["step"] for r in rows], [1, 2, 3, 4, 5])
        self.assertTrue(all(cpu.match64(r["ctrl"], expected) for r in rows))

    def test_last_interval(self):
        expected, receipt = self.begin(self.reply, 32)
        self.assertEqual([v["step"] for v in self.simulate(expected, tick=32)], list(range(161, 166)))
        check_consumption(dict(tick=33, consumed_reply_sha256=receipt), self.reply[1])
        self.assertIsNone(self.begin(None, 33))

    def test_stale_digest(self):
        with self.assertRaises(ValueError):
            check_consumption(dict(tick=1, consumed_reply_sha256=self.begin(self.reply)[1]), "b" * 64)

    def test_refuse_pair_as_targets(self):
        self.begin(self.reply)
        with self.assertRaisesRegex(ValueError, "Unsafe CPU observation"):
            self.simulate(self.reply)
        self.assertEqual(len(self.stream.getvalue().splitlines()), 1)

    def test_retained_late_warning(self):
        expected, _ = self.begin(self.reply)

        def fault(d):
            if d.time > 4 / 600:
                d.warning[6].number = 1

        with self.assertRaisesRegex(ValueError, "Unsafe CPU observation"):
            self.simulate(expected, fault)
        self.assertEqual(len(self.stream.getvalue().splitlines()), 5)

    def test_missing_warnings(self):
        expected, _ = self.begin(self.reply)
        with self.assertRaises(ValueError):
            self.simulate(expected, lambda d: d.warning.clear())

    def test_changed_control(self):
        expected, _ = self.begin(self.reply)

        def fault(d):
            d.ctrl[0] = math.nextafter(d.ctrl[0], 1.0)

        with self.assertRaisesRegex(ValueError, "Unsafe CPU observation"):
            self.simulate(expected, fault)

    def test_negative_zero(self):
        expected, _ = self.begin(self.reply)
        self.data.ctrl[1] = 0.0
        with self.assertRaisesRegex(ValueError, "Unsafe CPU observation"):
            self.simulate(expected)

    def test_unexpected_terminal(self):
        with self.assertRaises(ValueError):
            self.begin(self.reply, 33)

    def test_reply_required(self):
        for x in (None, self.reply[0], (), self.reply + (9,), self.reply[::-1]):
            with self.assertRaises(ValueError):
                self.begin(x)
        self.assertEqual(self.data.ctrl, [0.0] * 8)

    def test_payload_shape(self):
        for word in (True, math.nan, math.inf, None):
            with self.assertRaises(ValueError):
                self.begin(([word] * 8, self.reply[1]))
        for count in (0, 7, 9):
            with self.assertRaises(ValueError):
                self.begin(([1.0] * count, self.reply[1]))

    def test_invalid_digest(self):
        for digest in ("", "a" * 63, "g" * 64, 123):
            with self.assertRaises(ValueError):
                self.begin((self.reply[0], digest))

    def test_clock(self):
        for k in (-1, 34, 0.0, True):
            with self.assertRaises(ValueError):
                self.begin(self.reply, k)
