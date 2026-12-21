"""Enforce both contact identities and the CPU write window without constructing a world."""

from copy import deepcopy
from io import BytesIO
import json
import math
import struct
from pathlib import Path
import unittest
from unittest.mock import patch

import creature_feedback_contract as guard
import creature_feedback_cpu as cpu
import creature_feedback_observation as owner
import creature_feedback_replay as reader
import creature_feedback_session as session
from creature_host_numbers import numeric


class ContactPoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = guard.ARCHIVE / "sdk2-feedback-walk-v4"
        packet = root / "motion-godot_jolt_0_baseline.json"
        ask = root / "motion-godot_jolt_0_baseline" / "ask_1365.json"
        assert guard.sha(packet) == "7d62d2769620fbd267cc07041b045cf0acf3ff6687f40ed69fdebee1e0d76aa4"
        assert guard.sha(ask) == "7fd2db37e9a2e95f0408085d8a48eee6bb150bbc4b9b3c69a4c1c273f8cda9b0"
        # Requests are ordinary observation JSON. Host setup uses tagged binary64 words.
        def decode(entry):
            return struct.unpack("<d", bytes.fromhex(numeric(entry)))[0] if "_f64le" in entry else entry

        cls.packet = json.loads(packet.read_bytes(), object_hook=decode)
        assert reader.source_words(cls.packet) == guard.load(packet)
        cls.original = session.read_request(ask.read_bytes(), cls.packet, 1365)

    def setUp(self):
        self.frame = deepcopy(self.original)
        for row in self.frame["feedback"]:
            info = row["controller"]["provenance"]
            row["point_ids"] = info["engine_contact_ids"]
            info["engine_contact_ids"] = sorted(set(row["point_ids"]))
        self.row = self.frame["feedback"][3]
        self.name = "rear_right_distal"
        self.foot, = [b for b in self.frame["segments"] if b["id"] == self.name]

    def reject(self):
        with self.assertRaises((KeyError, ValueError, TypeError)):
            session.witnessed_contact(self.name, self.foot, self.row, 1365)
        with self.assertRaises((AssertionError, KeyError, TypeError)):
            reader.point_history(self.name, self.foot, self.row, 1365)

    def test_original_refusal(self):
        with self.assertRaisesRegex(ValueError, "Jolt observation stage mismatch"):
            session.sampled_contact(self.foot, self.original["feedback"][3], 1365)

    def test_projected_observation(self):
        self.assertEqual(len(self.row["point_ids"]), 2)
        self.assertEqual(len(self.row["samples"]), 2)
        state, support, _ = session.feedback(self.packet, self.frame)
        reader.point_history(self.name, self.foot, self.row, 1365)
        a = state["ordered_contact_observations"][3]["provenance"]["engine_contact_ids"]
        self.assertEqual(a, self.row["point_ids"][:1])
        self.assertEqual(a, support["ordered_support_contacts"][3]["engine_contact_ids"])

    def test_missing_point(self):
        self.row["point_ids"].pop()
        self.reject()

    def test_extra_point(self):
        self.row["point_ids"].append(self.row["point_ids"][0])
        self.reject()

    def test_missing_geometry(self):
        self.row["samples"].pop()
        self.reject()

    def test_stale_callback(self):
        for v in (1364, 1366, 1365.0, True):
            self.row["callback_count"] = v
            self.reject()

    def test_different_body(self):
        self.name = "rear_left_distal"
        self.reject()

    def test_forged_pair(self):
        for slot in (0, 1):
            self.row["point_ids"][slot] = "same_floor_wrong_foot"
            self.reject()

    def test_changed_shapes(self):
        for k in ("local", "floor"):
            for v in (1, False, 0.0):
                self.row["samples"][0][k] = v
                self.reject()
            self.row["samples"][0][k] = 0

    def test_nonfinite_and_incomplete(self):
        for key in ("n", "p", "v"):
            sample = self.row["samples"][1]
            saved = sample[key]
            for bad in ([0, 1], [1, 1, math.inf], [True, 1, 0]):
                sample[key] = bad
                self.reject()
            sample[key] = saved

    def test_changed_point(self):
        self.row["samples"][0]["p"][1] += .1
        with self.assertRaisesRegex(ValueError, "Jolt contact aggregate"):
            session.feedback(self.packet, self.frame)

    def test_duplicate_group(self):
        self.row["contact"]["engine_contact_ids"] = self.row["point_ids"]
        self.row["controller"]["provenance"]["engine_contact_ids"] = self.row["point_ids"]
        self.reject()

    def test_forged_same_group(self):
        self.row["point_ids"] = ["other", "other"]
        self.row["contact"]["engine_contact_ids"] = ["other"]
        self.row["controller"]["provenance"]["engine_contact_ids"] = ["other"]
        self.reject()

    def test_unbound_counts(self):
        for v in (True, 2.0, 1, 3):
            self.foot["count"] = v
            self.reject()

    def test_overflow(self):
        self.foot["count"] = 64
        self.row["samples"] *= 32
        self.row["point_ids"] *= 32
        self.reject()

    def test_provenance(self):
        info = self.row["controller"]["provenance"]
        for key in ("quality", "aggregation_rule_id", "adapter_id"):
            old = info[key]
            info[key] = "unknown"
            self.reject()
            info[key] = old

    def test_extra_field(self):
        self.row["discarded"] = []
        self.reject()


class Delivery(unittest.TestCase):
    def setUp(self):
        self.stream = BytesIO()
        self.ctrl = [0.0]*8
        self.words = [-0.0, .2, .25, 1., 0., -.25, -1., 0.]
        self.message = (self.words, "1"*64, 100., "a"*64)
        self.args = (0, "a"*64, "1"*64, self.words, 98.)

    def assign(self, times=(100., 101.), flags=(False, False)):
        with patch.object(Path, "exists", side_effect=flags):
            return cpu.guarded_interval(
                self.ctrl, self.message, 0, 2, Path("."), self.stream, clock=iter(times).__next__,
            )

    def read(self):
        self.assign()
        return json.loads(self.stream.getvalue())

    def reject(self, record):
        for evaluate in (owner.check_copy, reader.delivery_clock):
            with self.assertRaises((KeyError, ValueError, TypeError, AssertionError)):
                evaluate(record, *self.args)

    def test_copied_once(self):
        row = self.read()
        self.assertEqual(self.stream.getvalue().count(b"\n"), 1)
        self.assertEqual(owner.check_copy(row, *self.args), 101.)
        self.assertEqual(reader.delivery_clock(row, *self.args), 101.)
        self.assertTrue(cpu.match64(self.ctrl, self.words))

    def test_latest_allowed_tick(self):
        last = math.nextafter(130., 0.)
        result = self.assign((last, last))
        self.assertEqual(result, (tuple(self.words), "1"*64))

    def test_pre_copy_window(self):
        for t in (99.99, 130., 131., math.inf, math.nan, True):
            with self.assertRaises(ValueError):
                self.assign((t, t))
            self.assertTrue(cpu.match64(self.ctrl, [0.0]*8))
            self.assertFalse(self.stream.getvalue())

    def test_post_copy_window(self):
        for t in (100., 130., 131., math.inf, math.nan, True):
            with self.assertRaises(ValueError):
                self.assign((102., t))
            self.assertTrue(cpu.match64(self.ctrl, self.words))
            self.assertFalse(self.stream.getvalue())

    def test_abort_before(self):
        with self.assertRaisesRegex(ValueError, "Cancelled"):
            self.assign(flags=(True,))
        self.assertTrue(cpu.match64(self.ctrl, [0.0]*8))

    def test_abort_during(self):
        with self.assertRaisesRegex(ValueError, "Cancelled"):
            self.assign(flags=(False, True))
        self.assertTrue(cpu.match64(self.ctrl, self.words))
        self.assertFalse(self.stream.getvalue())

    def test_corrupted_copy(self):
        class Faulty(list):
            def __setitem__(self, index, value):
                super().__setitem__(index, value)
                super().__setitem__(0, 0.0)

        self.ctrl = Faulty(self.ctrl)
        with self.assertRaisesRegex(ValueError, "differs"):
            self.assign()

    def test_terminal_clock(self):
        self.assertIsNone(cpu.guarded_interval(self.ctrl, None, 2, 2, Path("."), self.stream))
        self.assertFalse(self.stream.getvalue())

    def test_missing_witness(self):
        for bad in ({}, {"update": {}}, {"delivery": {}}):
            self.reject(bad)

    def test_unbound_pair(self):
        self.message = self.message[:2]
        with self.assertRaises(ValueError):
            self.assign()

    def test_changed_evidence(self):
        record = self.read()
        for key in ("tick", "request_sha256", "reply_sha256", "applied_f64le"):
            for bad in (False, 1, ""):
                self.reject(dict(delivery=dict(record["delivery"], **{key:bad})))

    def test_changed_sign_zero(self):
        record = self.read()
        self.words[0] = 0.0
        self.reject(record)

    def test_deadline_proof(self):
        row = self.read()["delivery"]
        for bad in (dict(started=97.), dict(before=99.), dict(after=99.),
                    dict(before=100), dict(after=130.), dict(after=math.nan), dict(after=math.inf)):
            self.reject(dict(delivery=dict(row, **bad)))

    def test_out_of_order(self):
        row = self.read()
        self.args = (*self.args[:-1], 100.00001)
        self.reject(row)

    def test_malformed_digest(self):
        self.message = (*self.message[:3], "x"*64)
        with self.assertRaises(ValueError):
            self.assign()
