"""Exercise all reachable perturbations, refusal cases and skill continuity without a solver."""

import copy
import math
from pathlib import Path
import os
import unittest

import creature_control_points as t
import test_creature_restoring_search as previous


def simulated(s):
    z = dict(
        cell=s["declaration"]["cell_id"],
        label=s["label"],
        sign=s["sign"],
        body=s["body"],
        program=s["program"],
        decisions=s["decisions"],
        steps=s["decisions"] * 5,
    )
    level = 10 if s["label"] in t.ANCHORS else (s["index"] + 1) * 10
    z.update(
        eligible=False,
        nonconvergence=0,
        terminal=0,
        longest=0,
        positive_j=5.0,
        peak=level,
        finish=3.0,
        crossings=0,
    )
    return z


class Planning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = t.records()

    def setUp(self):
        self.samples = t.neighborhood(0, 0, t.NOMINAL)

        def pair(i):
            return [
                simulated(t.role(0, "fixed", s, self.original, cycle=0, index=i, knots=z))
                for z in [self.samples[i]]
                for s in t.SIGNS
            ]

        self.pairs = [pair(i) for i in range(3)]

    def test_all_profiles(self):
        cases = 0
        for b in (*t.BODIES, 2):
            desc, power, controls = t.basis(b, self.original)
            self.assertEqual(list(controls), list(t.ANCHORS))
            for v in controls.values():
                t.righting.profile(v)
            for center in t.neighborhood(b, 0, t.NOMINAL):
                for trial in t.neighborhood(b, 1, center):
                    for sign in t.SIGNS:
                        prof = t.program(trial, sign)
                        self.assertEqual([v["id"] for v in prof["phases"]], list(t.NAMES) + ["neutral"])
                        self.assertEqual(prof["response_search"]["withdrawal"], "restore_position")
                        cases += 1
        self.assertEqual(cases, 90)

    def test_signs(self):
        a, b = [t.program(t.NOMINAL, s)["phases"][0]["pose"] for s in t.SIGNS]
        self.assertEqual(a[:2], b[2:4])
        self.assertEqual(a[4:], [-v for v in a[:4]])

    def test_disallow_shape(self):
        for v in (-1, True, 23):
            with self.assertRaises(ValueError):
                t.basis(v, self.original)

    def test_splits(self):
        with self.assertRaises(ValueError):
            t.draw(0, 2)
        with self.assertRaises(ValueError):
            t.draw(100, 0)
        with self.assertRaises(ValueError):
            t.program(t.NOMINAL, True)

    def test_knot_bounds(self):
        for i, v in [(0, -0.91), (0, 1.0), (1, float("nan")), (0, 0.0), (4, 101), (4, 92.0)]:
            z = list(map(list, t.NOMINAL))
            z[0][i] = v
            with self.assertRaises(ValueError):
                t.projected(z)

    def test_seed(self):
        self.assertEqual(self.samples, t.neighborhood(0, 0, t.NOMINAL))
        self.assertNotEqual(self.samples, t.neighborhood(0, 1, t.NOMINAL))
        self.assertNotEqual(t.draw(1, 1), t.draw(0, 1))

    def test_role_duration(self):
        with self.assertRaises(ValueError):
            t.role(3, "side_timed", 1, self.original, steps=18)
        with self.assertRaises(ValueError):
            t.role(0, "side_timed", -1, self.original, start="upper")

    def test_no_missing_anchor(self):
        with self.assertRaises(ValueError):
            t.compare(self.pairs[0], self.pairs[1], {})

    def test_unsafe_pair(self):
        self.pairs[2][1]["crossings"] = 1
        self.assertEqual(t.choose(self.pairs), 1)
        with self.assertRaises(ValueError):
            t.preference(self.pairs[2])

    def test_failed_model(self):
        self.pairs[2][0]["nonconvergence"] = 1
        self.assertEqual(t.choose(self.pairs), 1)

    def test_dwell(self):
        for z in self.pairs[0]:
            z.update(terminal=300, longest=500, eligible=True)
        self.assertEqual(t.choose(self.pairs), 0)
        self.pairs[0][1]["terminal"] = 299
        with self.assertRaises(ValueError):
            t.choose(self.pairs)

    def test_fail_closed(self):
        for pair in self.pairs:
            pair[0]["crossings"] = 2
        val, ref = t.pivot("teacher", self.samples, self.pairs)
        self.assertEqual(ref, t.NOMINAL)
        self.assertIsNone(val["eligible_choice"])

    def test_no_sign_mixing(self):
        self.pairs[1][1]["sign"] = 1
        with self.assertRaises(ValueError):
            t.choose(self.pairs)

    def test_no_descriptor_pool(self):
        self.pairs[1][1]["body"] = 1
        with self.assertRaises(ValueError):
            t.choose(self.pairs)

    def test_no_knots_substitution(self):
        self.pairs[2][1]["program"] = "other"
        with self.assertRaises(ValueError):
            t.choose(self.pairs)

    def test_no_nonfinite(self):
        self.pairs[0][0]["finish"] = float("nan")
        with self.assertRaises(ValueError):
            t.choose(self.pairs)

    def test_exact_budget(self):
        for route, count, steps in [(True, 19, 5886), (False, 136, 65280)]:
            x = t.schedule(self.original, route, simulated)
            self.assertEqual(len(x["reports"]), count)
            if not route:
                result = t.outcome(x, True)
                self.assertTrue(result["complete_safe_comparison"])
                self.assertFalse(result["teacher_priority"])
                self.assertEqual(result["teacher_wins"], 0)
            self.assertEqual(sum(z["decisions"] for z in x["reports"]), steps)
            for name, w in x["plans"].items():
                self.assertEqual(w["center"], 2 if name.endswith("teacher") else 0)

    def test_repeat_is_not_another_vote(self):
        self.assertEqual(t.choose(self.pairs + copy.deepcopy(self.pairs)), 2)
        other = copy.deepcopy(self.pairs)
        other[2][0]["crossings"] = 1
        self.assertEqual(t.choose(self.pairs + other), 1)

    def test_ties(self):
        for group in self.pairs:
            for z in group:
                z.update(peak=22.0)
        self.assertEqual(t.choose(self.pairs), 0)
        self.pairs[1][1]["positive_j"] = 4.0
        self.assertEqual(t.choose(self.pairs), 1)

    def test_bad_schedule_reply(self):
        for key in ("cell", "label"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                t.schedule(self.original, True, lambda spec: dict(simulated(spec), **{key: "other"}))

    def test_two_sign_minimum(self):
        control = {a: self.pairs[0] for a in t.ANCHORS}
        self.assertTrue(t.compare(self.pairs[2], self.pairs[1], control)["advantage"])
        self.pairs[1][0]["peak"] = 25.001
        self.assertFalse(t.compare(self.pairs[2], self.pairs[1], control)["advantage"])

    def test_no_dwell_loss(self):
        control = {a: self.pairs[0] for a in t.ANCHORS}
        self.pairs[0][1].update(terminal=300, longest=300, eligible=True)
        self.assertFalse(t.compare(self.pairs[2], self.pairs[1], control)["advantage"])

    def test_no_reward_on_missing(self):
        control = {a: self.pairs[0] for a in t.ANCHORS}
        self.assertFalse(t.compare(self.pairs[2], None, control)["advantage"])
        self.assertFalse(t.compare(None, self.pairs[2], control)["advantage"])


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = t.response.probe.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.template = previous._fixture(cls.core)["provider_request"]["state"]

    def setUp(self):
        previous.RestoringTrajectoryControls.setUp(self)
        self.exposed = t.records()
        self.desc = t.role(0, "teacher", 1, self.exposed, cycle=0, index=0, knots=t.NOMINAL)
        self.policy = t.Policy(self.core, self.desc)
        self.addCleanup(self.policy.close)

    def sample(self, index, near=False):
        c = self.policy.controller
        x, n = previous.RestoringTrajectoryControls.inputs(self, c, index, near)
        return self.policy.step(x, n)

    def test_command_stage(self):
        v = self.sample(0)
        self.assertEqual(v["skill"], "active")
        self.assertEqual(v["command"]["binding"]["candidate_id"], "point_search")

    def test_crossed_clock(self):
        self.sample(0)
        with self.assertRaises(ValueError):
            self.sample(0)

    def test_brake_and_stand(self):
        for index, mode in ((336, "brake"), (360, "stand")):
            c = self.policy.controller
            c.previous = [0.5] * 8
            c.step_index = self.policy.tick = index
            r = self.sample(index)
            self.assertEqual(r["skill"], mode)
            self.assertEqual(r["command"]["resolution"]["previous_canonical_velocities_rad_s"], [0.5] * 8)
            if mode == "brake":
                self.assertEqual(r["command"]["native_targets"], [0.3] * 8)

    def test_initial_angles(self):
        q = t.initial(self.policy.creature, self.desc)
        self.assertEqual(q[7:], [0.0] * 8)
        self.assertAlmostEqual(math.hypot(*q[3:5]), 1.0)
        self.assertAlmostEqual(
            q[2] + t.righting.ground_clearance(self.policy.creature, math.pi - 0.05), 0.005
        )
        self.assertGreater(t.initial(self.policy.creature, dict(self.desc, start="upper"))[7], q[7])

    def test_upper_restore(self):
        cmd = self.sample(0, True)["command"]
        self.assertTrue(cmd["resolution"]["sequence"]["withdrawal_paused"])
        self.assertLess(cmd["native_targets"][0], 0.0)


if __name__ == "__main__":
    unittest.main()
