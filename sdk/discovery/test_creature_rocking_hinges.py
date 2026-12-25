"""Analytic and refusal controls for the fixed-path recovery load question."""

import copy
from dataclasses import replace
from fractions import Fraction as Q
import math
import unittest
from unittest.mock import patch

import check_creature_rocking_hinges as verify
import creature_rocking_hinges as search
from creature_hinge_sources import (Command, Frame, Point, EPS, GEOMETRY, SCALE, BODIES, ARMS, SIGNS,
                                    case_id, finite)


ZERO = (Q(0),)*8
ONE = (Q(1),)*8


def point(arm, free, speed=0, hinge=0):
    return Point(Q(arm), Q(free), Q(speed), (Q(hinge), *ZERO[1:]))


def case(signs=(1,)*5, rising=False, rate=0, cap=1, power=1):
    samples = []
    for coeff in signs:
        first = point(0, 1)
        second = point(1, 0, int(rising), coeff)
        v = (Q(rate), *ZERO[1:])
        effort = min(Q(cap), max(Q(-cap), -10*Q(rate)))
        f = Frame((first, second), v, (effort, *ZERO[1:]), Q(-1, 6000), Q(power))
        samples.append(f)
    return Command(721, tuple(samples), ZERO, ONE, (Q(cap),)*8)


class HingeStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed = case()
        cls.opposite = case((1, -1, 1, -1, 1))
        cls.good = search.solve(cls.fixed)
        cls.bad = search.solve(cls.opposite)

    def test_common_target_survives(self):
        bounds = verify.evaluate(self.fixed, self.good)
        self.assertGreater(bounds[0], SCALE*49//6000)
        self.assertEqual(bounds[-1], math.ceil(Q(SCALE*5, 600)))

    def test_individually_possible_but_incompatible(self):
        lower, held, fresh, _ = verify.evaluate(self.opposite, self.bad)
        self.assertLessEqual(lower, held)
        self.assertLess(held, 1000)
        self.assertGreater(fresh, SCALE*49//6000)

    def test_power_veto(self):
        block = case(rising=True, power=0)
        self.assertEqual(verify.evaluate(block, search.solve(block)), [0]*4)

    def test_saturation(self):
        block = case(rate=-1, cap=1)
        found = search.solve(block)
        self.assertGreater(verify.evaluate(block, found)[0], 0)

    def test_limit_binding(self):
        block = case(cap=Q(1, 4))
        bounds = verify.evaluate(block, search.solve(block))
        self.assertLess(bounds[1], bounds[3])
        self.assertGreater(bounds[0], SCALE//500)

    def test_no_points(self):
        empty = Frame((), ZERO, ZERO, Q(0), Q(0))
        block = replace(case(), frames=(empty,)*5)
        self.assertEqual(verify.evaluate(block, search.solve(block)), [0]*4)

    def test_no_reserve(self):
        f = Frame((point(1, 0),), ZERO, ZERO, Q(0), Q(0))
        block = replace(case(), frames=(f,)*5)
        self.assertEqual(verify.evaluate(block, search.solve(block)), [0]*4)

    def test_mixture_price(self):
        f = Frame((point(0, 1, 0), point(1, 0, -1), point(3, 0, 1)), ZERO, ZERO, Q(0), Q(2))
        self.assertEqual(search.power_bound(f), verify.power_limit(f))
        self.assertEqual(search.repair(f, [0, 0, 1]), [0, Q(1, 2), Q(1, 2)])
        self.assertEqual(verify.transfer(f, [0, 0, 1]), [-1, Q(1, 2), Q(1, 2)])

    def test_price_sign_and_weak_duality(self):
        for i in (-2, -1, 0, 1, 2):
            h = [[Q(i), *ZERO[1:]] for _ in range(5)]
            powers = [Q(3, 4)]*5
            proposal = dict(status=0, power=[.75]*5, hinge=[[i, *([0]*7)] for _ in range(5)])
            for independent in (False, True):
                val = search.prices(self.fixed, powers, h, independent)
                self.assertGreaterEqual(val, 5)
                self.assertEqual(val, verify.certify(self.fixed, proposal, independent))

    def test_measured_target_is_valid(self):
        self.assertEqual(search.witness(self.fixed, [0.]*8, [[1., 0.]]*5), ("valid", 0))

    def test_reject_speed(self):
        self.assertEqual(search.witness(self.fixed, [-1.1]*8, [[1., 0.]]*5), ("speed", None))

    def test_reject_force_in_wrong_direction(self):
        test = dict(targets=[0.1]+[0.]*7, residuals=[[0., 1.]]*5)
        self.assertEqual(verify.earned(self.fixed, test), ("hinge_0_0", None))

    def test_exact_repair(self):
        f = self.fixed.frames[0]
        self.assertEqual(search.repair(f, [-1e-15, .25]), [0, 1])
        self.assertEqual(search.repair(f, [0., 0.]), [1, 0])
        self.assertRaises(ValueError, search.repair, f, [-1., float("inf")])

    def test_price_certificate_without_solver(self):
        for cmd, report in ((self.fixed, self.good), (self.opposite, self.bad)):
            with patch.object(search, "linprog", side_effect=AssertionError("Numerical solver in reader")):
                self.assertEqual(verify.evaluate(cmd, report), report["bounds"])

    def test_numerical_failure_does_not_exclude(self):
        failed = dict(status=4, iterations=0, message="fixture")
        with patch.object(search, "propose", side_effect=lambda c, mode, table: dict(failed, mode=mode)):
            proof = search.solve(self.fixed)
        lower, upper, fresh, cap = verify.evaluate(self.fixed, proof)
        self.assertEqual(lower, 0)
        self.assertEqual(upper, cap)
        self.assertGreater(fresh, 0)

    def test_partial_command(self):
        self.assertRaises(ValueError, search.solve, replace(self.fixed, frames=self.fixed.frames[:-1]))
        self.assertRaises(ValueError, verify.score, [self.fixed], [self.good])

    def test_changed_upper(self):
        report = copy.deepcopy(self.good)
        report["bounds"][1] += 1
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_changed_choice(self):
        self.assertRaises(ValueError, verify.evaluate, self.fixed, dict(self.good, selected="absent"))

    def test_changed_clock(self):
        self.assertRaises(ValueError, verify.evaluate, self.fixed, dict(self.good, first=726))

    def test_changed_arm(self):
        report = copy.deepcopy(self.good)
        report["moments"][0][0][0] += 2*float(GEOMETRY)
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_missing_site(self):
        report = copy.deepcopy(self.good)
        report["moments"][2].pop()
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_bad_torque(self):
        report = copy.deepcopy(self.good)
        report["proposals"][1]["targets"][0] = 5.
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_bad_dual(self):
        report = copy.deepcopy(self.good)
        report["proposals"][1]["power"][0] = -.2
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_reject_nonfinite(self):
        report = copy.deepcopy(self.good)
        report["proposals"][1]["hinge"][0][1] = float("nan")
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)
        self.assertRaises(ValueError, finite, [True], 1)

    def test_power_inconsistency(self):
        f = replace(self.fixed.frames[0], power_max=Q(1, 2))
        self.assertRaises(ValueError, search.power_bound, f)
        self.assertRaises(ValueError, verify.power_limit, f)

    def test_budget(self):
        report = copy.deepcopy(self.good)
        report["proposals"][0]["iterations"] = 20001
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_wrong_role(self):
        self.assertRaises(ValueError, case_id, (0, 1, "other"))
        self.assertRaises(ValueError, case_id, (0, 0, "push"))
        self.assertRaises(ValueError, case_id, (16, -1, "fore"))
        self.assertEqual(len({case_id((b, s, a)) for b in BODIES for s in SIGNS for a in ARMS}), 32)

    def test_wrong_record_order(self):
        report = copy.deepcopy(self.good)
        report["proposals"].reverse()
        self.assertRaises(ValueError, verify.evaluate, self.fixed, report)

    def test_price_breakpoint(self):
        # The derivative of support changes when a motor reaches its force cap.
        c = case(rate=Q(1, 20))
        cuts = search.knots(c, 0)
        self.assertIn(Q(-1, 20), cuts)
        self.assertLessEqual(cuts[0], 0)
        self.assertGreaterEqual(cuts[-1], 0)
        self.assertEqual(search.around([Q(0)], Q(1)), [0])

    def test_window_threshold(self):
        f = Frame((), ZERO, ZERO, Q(0), Q(0))
        block = replace(case(), frames=(f,)*5)
        epsilon = int(EPS*SCALE)
        for margin, label in ((0, "excluded"), (1, "witness")):
            bounds = [dict(bounds=[0]*4, first=721) for _ in range(72)]
            bounds[-1]["bounds"] = [epsilon+margin]*4
            self.assertEqual(search.windows([block]*72, bounds)["verdict"], label)
        bounds[-1]["bounds"][0] -= 1
        self.assertEqual(search.windows([block]*72, bounds)["verdict"], "open")

    def test_signed_decision(self):
        row = dict(verdict="witness", passes=[True]*4)
        scores = {case_id((b, s, a)): row for b in BODIES for a in ARMS for s in SIGNS}
        self.assertEqual(search.tally(scores)["next"], "causality")
        scores[case_id((1, 1, "counter"))] = dict(verdict="open", passes=[False, True, True, True])
        self.assertEqual(search.tally(scores)["next"], "tighten")
        scores[case_id((6, -1, "counter"))] = dict(verdict="excluded", passes=[False, False, True, True])
        self.assertEqual(search.tally(scores)["next"], "posture")

    def test_geometry(self):
        links = [(None, [0, 0, 0], None, None)]
        for j in range(8):
            links.append((0 if not j % 2 else j, [.1, -.2, .3], [.12, 0., 0.], [0., 1., 0.]))
        q = [0., 0., .5, .5, -.5, .5, .5]+[i*.2-.4 for i in range(8)]
        for body in range(9):
            args = (body, [.2, .3, -.1])
            a, b = [method(links, q)(*args) for method in (search.geometry, verify.geometry)]
            self.assertEqual(len(a), 14)
            self.assertLess(max(math.dist(i, j) for i, j in zip(a, b, strict=True)), 1e-13)

    def test_recorded_block_round_trip(self):
        for block, proof, expected in ((self.fixed, self.good, "witness"), (self.opposite, self.bad, "excluded")):
            blocks = [replace(block, start=721+5*i) for i in range(72)]
            reports = [dict(proof, first=c.start) for c in blocks]
            left = search.windows(blocks, reports)
            self.assertEqual(left, verify.score(blocks, reports))
            self.assertEqual(left["verdict"], expected)
            self.assertEqual([v["solves"] for v in left["windows"]], [360, 60])


if __name__ == "__main__":
    unittest.main()
