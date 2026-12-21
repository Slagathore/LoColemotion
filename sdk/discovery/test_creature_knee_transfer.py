"""Production transfer declarations, load timing and refusal fixtures, with no world creation."""

import copy
import math
import unittest
from unittest.mock import patch

import creature_knee_transfer as trial
import creature_native as native


def sample(t, mask=9, upward=(1.0, 0.0, 0.0, 1.0)):
    return (t, mask, list(upward), [1.0, -1.0, sum(upward)], math.fsum(max(v, 0) for v in upward))


def interval(count=4, rear=2.0):
    return [
        sample(t, 13, (1.0, 0.0, rear, 1.0)) if 405 <= t < 405 + count else sample(t)
        for t in range(300, 541)
    ]


def score(duration=4, rear=2.0, miss=None):
    failure = dict(step=miss) if miss else None
    return dict(first_miss=failure, transfer=trial.observe_window(interval(duration, rear), failure))


class Loading(unittest.TestCase):
    def test_coincident(self):
        t = score()["transfer"]
        self.assertTrue(t["simultaneous"] and t["clean"])
        self.assertEqual(t["contact_run"], 4)
        self.assertEqual(t["load_solves"], 4)
        self.assertEqual(t["first_contact"], 405)
        self.assertEqual(t["first_load"], 405)
        self.assertEqual(t["rear_ns"], 8 / 600)
        self.assertEqual(t["external_ns"], [0.4, -0.4, 488 / 600])
        self.assertEqual(t["share"], 0.5)

    def test_measured_zero(self):
        t = score(rear=0.0)["transfer"]
        self.assertEqual(t["at_contact_n"][2], 0.0)
        self.assertIsNone(t["first_load"])
        self.assertIsNone(t["share"])
        self.assertFalse(t["simultaneous"])

    def test_downward(self):
        t = score(rear=-1.0)["transfer"]
        self.assertIsNone(t["first_load"])
        self.assertEqual(t["contact_solves"], 4)

    def test_missing_foot(self):
        q = score(0)["transfer"]
        self.assertIsNone(q["first_contact"])
        self.assertIsNone(q["at_contact_n"])
        self.assertFalse(q["clean"])

    def test_zero_then_loaded(self):
        a = interval()
        a[105] = sample(405, 13)
        q = trial.observe_window(a, None)
        self.assertEqual(q["first_load"], 406)
        self.assertFalse(q["simultaneous"])

    def test_prior_gap(self):
        a = interval()
        a[104] = sample(404, 9, (1, 0, 0, 0))
        q = trial.observe_window(a, None)
        self.assertEqual(q["load_loss"], 404)
        self.assertIsNone(q["contact_loss"])
        self.assertTrue(q["simultaneous"])
        self.assertFalse(q["clean"])

    def test_missing_at_reference(self):
        a = interval()
        a[0] = sample(300, 8, (0, 0, 0, 1))
        self.assertFalse(trial.observe_window(a, None)["clean"])

    def test_already_present(self):
        a = interval()
        a[0] = sample(300, 13)
        self.assertFalse(trial.observe_window(a, None)["clean"])

    def test_gate_tie(self):
        self.assertFalse(score(miss=405)["transfer"]["clean"])
        self.assertTrue(score(miss=406)["transfer"]["clean"])

    def test_separate_runs(self):
        a = interval()
        a[106] = sample(406)
        q = trial.observe_window(a, None)
        self.assertEqual(q["load_solves"], 3)
        self.assertEqual(q["load_run"], 1)

    def test_cutoff(self):
        a = interval(0)
        a[-1] = sample(540, 15, (1, 2, 1, 1))
        q = trial.observe_window(a, None)
        self.assertEqual(q["first_load"], 540)
        self.assertEqual(q["share"], 0.2)
        self.assertTrue(q["clean"])

    def test_invalid_sample(self):
        for event in (
            sample(399), sample(400, 16), sample(400, 9, (1, 0, 1, 1)),
            sample(400, 0, (1, 0, 0, 0)), sample(400, 13, (1, 0, math.inf, 1)),
            (400, 9, [1.0]*3, [0.0]*3, 3.0),
            (400, 9, [1, 0, 0, 1], [0.0]*3, 1.0),
        ):
            a = interval()
            a[100] = event
            with self.assertRaises(ValueError):
                trial.observe_window(a, None)

    def test_missing_solve(self):
        with self.assertRaises(ValueError):
            trial.observe_window(interval()[1:], None)

    def test_effect(self):
        self.assertTrue(trial.transfer_effect(score(6), score(4), score(3), score(2))["improves"])

    def test_equal_repeat_spread(self):
        self.assertFalse(trial.transfer_effect(score(5), score(4), score(3), score(2))["improves"])

    def test_duration_without_impulse(self):
        self.assertFalse(trial.transfer_effect(score(9, .25), score(4), score(3), score(2))["improves"])

    def test_earlier_gate(self):
        self.assertFalse(trial.transfer_effect(score(9, miss=420), score(4), score(3), score(2))["improves"])


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = trial.declaration(True)
        cls.main = trial.declaration(False)

    def test_dispatch(self):
        for c in (self.route, self.main):
            trial.validate(c)
            self.assertEqual(native.controller_types(c), (trial.phase.Batch, trial.phase.Cell))
            self.assertTrue(native.reactions.enabled(c))
            self.assertTrue(trial.pool.check_contract(c))
            self.assertEqual(c["safety_controls"], [dict(name=a,module=b,count=n) for a,b,n in native.gates(c)])

    def test_all_projections(self):
        for c in (self.route, self.main):
            parent = dict(c, naconmax=64*len(c["cells"]))
            self.assertTrue(native.reactions.enabled(parent))
            for idx in range(0, len(c["cells"]), 4):
                one = native.batch_contract(parent, list(range(idx, idx+4)))
                self.assertTrue(native.reactions.enabled(one))
                self.assertEqual(native.controller_types(one), (trial.Batch, trial.Cell))

    def test_wrong_group(self):
        for numbers in ([1,2,3,4], [0,1,3,2], [0,1], [0,4,5,6]):
            bad = native.batch_contract(self.main, numbers)
            with self.assertRaises(ValueError):
                native.reactions.enabled(bad)

    def test_unbound_reactions(self):
        for item in ("knee_transfer", "knee_reactions"):
            with self.assertRaises(ValueError):
                native.reactions.enabled({item: {}})

    def test_telemetry_only(self):
        record = dict(self.route, knee_reactions=dict(self.route["knee_reactions"], controller_input=True))
        with self.assertRaises(ValueError):
            trial.validate(record)

    def test_explicit_gate(self):
        record = copy.deepcopy(self.main)
        record["safety_controls"].pop()
        with self.assertRaises(ValueError):
            trial.validate(record)

    def test_wrong_control(self):
        record = copy.deepcopy(self.route)
        record["cells"][-1]["profile"]["pulse"]["start"] = 1
        with self.assertRaises(ValueError):
            trial.validate(record)

    def test_bound_population(self):
        main = trial.panel(False)[2]
        self.assertEqual(len(main), 60)
        self.assertEqual(len(trial.panel(True)[2]), 8)
        self.assertEqual({(r["arm"], r["body"], r["condition"], r["start"]) for r in main},
                         {(a, b, p, t) for b in (2,4,19) for p in (0,1) for t in (0,1) for a in trial.PROFILES})

    def test_wrong_phase(self):
        with self.assertRaises(ValueError):
            trial.panel(1)
        with self.assertRaises(ValueError):
            trial.validate(trial.phase.declaration(True))

    def test_missing_pilot_load(self):
        with patch.object(trial.phase.parent, "pulse_coverage", return_value=dict(complete=True)):
            a = dict(native_rows_verified=4320,contact_reactions=dict(samples_verified=4319))
            with self.assertRaises(ValueError):
                trial.coverage(None, self.route, a)


class Comparisons(unittest.TestCase):
    def setUp(self):
        rows = self.rows = trial.panel(False)[2]
        for item in rows:
            arm = item["arm"]
            negative = arm == "immediate_minus"
            clocks = {}
            if arm in trial.PROFILES[3:]:
                other = "immediate_plus" if negative else "immediate_minus"
                for name in ("fixed27","repeat",other):
                    clocks[name] = dict(motor=7, direction=-1 if negative else 1, target=1, control=1,
                                        prepared=2, state=1, force=1, feet=80, other=None)
            miss = item["body"] == 2 and item["condition"] == 1 and not negative
            item.update(
                early=dict(tilt=.1 if negative else .2, peak=.28 if negative else .42),
                first_differences=clocks, delivered=True, maximum_tilt_rad=.75 if miss else .5,
                steps=1440, decisions=288, eligible=not miss, failure_codes=["tilt"] if miss else [],
                **score(10 if negative else 3, miss=600 if miss else None),
            )

    def entry(self, name="immediate_minus", body=2):
        return next(r for r in self.rows if r["body"] == body and r["arm"] == name and r["condition"] == 1)

    def test_common_signal(self):
        g = trial.grade(self.rows)
        self.assertTrue(g["profiles"]["immediate_minus"]["mechanism"])
        self.assertFalse(g["profiles"]["immediate_plus"]["mechanism"])
        self.assertEqual(g["requires_confirmation"], [dict(arm="immediate_minus",body=2)])
        self.assertFalse(g["confirmed_gain"])

    def test_missing_reaction_improvement(self):
        self.entry().update(score(3))
        self.assertFalse(trial.grade(self.rows)["profiles"]["immediate_minus"]["mechanism"])

    def test_precedence(self):
        self.entry()["first_differences"]["fixed27"]["prepared"] = 1
        p = trial.grade(self.rows)["profiles"]["immediate_minus"]
        self.assertFalse(p["delivery"] or p["mechanism"] or p["priority"])

    def test_preserve_negative(self):
        self.entry(body=19).update(eligible=False, failure_codes=["tilt"])
        g = trial.grade(self.rows)
        p = g["profiles"]["immediate_minus"]
        self.assertIn([19,1], p["losses"])
        self.assertFalse(p["priority"])
        self.assertEqual(g["requires_confirmation"], [dict(arm="immediate_minus",body=2)])

    def test_repeated_profile_disagrees(self):
        self.entry("repeat", 4).update(eligible=False, failure_codes=["tilt"])
        p = trial.grade(self.rows)["profiles"]["immediate_minus"]
        self.assertFalse(p["priority"] or p["mechanism"])

    def test_only_one_start(self):
        self.entry().update(eligible=False, failure_codes=["tilt"])
        self.assertEqual(trial.grade(self.rows)["requires_confirmation"], [])

    def test_crossed_roles(self):
        self.rows[1], self.rows[0] = self.rows[0], self.rows[1]
        with self.assertRaises(ValueError):
            trial.grade(self.rows)

    def test_missing_sign(self):
        with self.assertRaises(ValueError):
            trial.grade(self.rows[:-1])
