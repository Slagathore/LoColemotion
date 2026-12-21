"""Zero-world duration controls on both signs, both rates and the complete body criterion."""

from copy import deepcopy
from itertools import combinations
import math
import unittest

from creature_cpu_trials import SEEK
import creature_cpu_decisions as first
import creature_cpu_readback as reader
import creature_cpu_scoring as scoring
from creature_cpu_contrasts import order
from creature_cpu_verdict import verdict
from creature_point_history import encode
from test_creature_cpu_trials import reviews, effect


def history(hit, row, t=515):
    end = row["seek_release"] or row["release"] or 72
    point = dict(error=.05 if hit else .06, step=t if hit else 1)
    row.update(acquired=hit, approach=dict(first_five=t if hit else None, closest=point, samples=end*5,
               longest=5 if hit else 0, tail=0, at_hit=point if hit else None))


def trial(route):
    specs = SEEK.schedule(route)
    data, groups = {}, []
    for s in specs:
        arm = s["index"]
        cell = s["declaration"]["cell_id"]
        data[cell] = row = dict(cell_id=cell, candidate_index=arm, sign=s["sign"], inward=s["inward"],
            body=s["body"], arm=s["arm"], repeat=s["repeat"], seek_release={1:72,4:104}.get(arm),
            release=72 if arm in (2,3) else None, brake_steps=12 if arm == 3 else 0, violations=0, terminal=0,
            nonzero=0 if not arm else 10, longest=0, decisions=s["decisions"], steps=5*s["decisions"],
            eligible=False, failure_codes=["terminal"])
        history(arm == 4, row)
    for case, names in order(specs, SEEK, route):
        edges = {}
        for i, j in combinations(range(len(names)), 2):
            edges[f"{i}:{j}"] = effect(None if i == 4 else 361 if i == 1 and j >= 4 else 1)
        groups.append(dict(ids=names, edges=edges, case=case))
    return specs, groups, data


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = list(reviews(SEEK))

    def test_actual_release(self):
        self.assertEqual([p[4].get("withdraw") for p in self.samples], [None,72,72,72,104,104]*2)

    def test_signed_rates(self):
        for index, (s, q, v, _, _, _) in enumerate(self.samples):
            self.assertEqual(q[3:7], [math.cos(.725), s["sign"]*math.sin(.725), 0., 0.])
            self.assertEqual(v[3], .25*s["sign"]*(-1 if s["inward"] else 1))
            self.assertEqual(s["inward"], index < 6)

    def test_command_prefix(self):
        for i in (0, 6):
            long = self.samples[i+4][3]
            short = self.samples[i+1][3]
            self.assertEqual(encode(long[:72]), encode(short[:72]))
            self.assertNotEqual(long[72], short[72])
            self.assertEqual(encode(long), encode(self.samples[i+5][3]))

    def test_brake(self):
        for i in (0, 6):
            self.assertFalse(any(map(any, self.samples[i][3])))
            self.assertEqual(self.samples[i+3][4]["brake"], 12)

    def test_polarity(self):
        self.assertNotEqual(self.samples[4][3][0], self.samples[10][3][0])

    def test_dwell_cutoff(self):
        score = scoring.Approach(dict(index=4, sign=1))
        score.release = 104
        for i in range(1,526):
            q = [0.]*15
            if i > 516:
                q[9], q[13] = 1.44, -1.44
            score.solve(dict(step=i, qpos=q), dict(up=.1, at_floor=set(), positive=set()))
        result = score.finish()
        self.assertFalse(result["acquired"])
        self.assertEqual(result["approach"]["longest"], 4)
        self.assertEqual(result["approach"]["samples"], 520)

    def test_every_axis(self):
        for axis in range(8):
            score = scoring.Approach(dict(index=4, sign=-1))
            score.release = 104
            for i in range(1,521):
                q = [0.]*7 + score.goal
                if i % 5 == 1:
                    q[7+axis] += .05001
                score.solve(dict(step=i, qpos=q), dict(up=.5, at_floor=set(), positive=set()))
            self.assertFalse(score.finish()["acquired"])


class Duration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = trial(True)
        cls.main = trial(False)

    def setUp(self):
        self.specs, self.groups, self.rows = deepcopy(self.main)

    def result(self, route=False):
        specs, groups, rows = (self.specs, self.groups, self.rows)
        pairs, gate, report = first.resolve(SEEK, route, specs, rows, groups)
        self.assertEqual(encode([gate, report]), encode(verdict(reader.SEEK, route, rows, groups, pairs)))
        return gate if route else report

    def cell(self, case, slot):
        return self.rows[self.groups[case]["ids"][slot]]

    def test_positive(self):
        r = self.result()
        self.assertEqual(r["counts"], [0,0,0,0,12])
        self.assertTrue(r["priority"])

    def test_just_two(self):
        history(False, self.cell(0,4))
        self.assertTrue(self.result()["priority"])

    def test_one_body(self):
        for i in (0,2):
            history(False, self.cell(i,4))
        self.assertFalse(self.result()["priority"])

    def test_no_lost_body(self):
        for i in (0,1,6,7):
            history(True, self.cell(i,1), 360)
        history(False, self.cell(0,4))
        self.assertFalse(self.result()["priority"])

    def test_veto_reference(self):
        for i in (0,1,6,7,2,3,8,9):
            history(True, self.cell(i,2), 360)
        result = self.result()
        self.assertTrue(result["records"][1]["priority"])
        self.assertFalse(result["priority"])

    def test_stand_loss(self):
        self.cell(2,3).update(eligible=True, failure_codes=[], terminal=300, longest=300)
        self.assertFalse(self.result()["priority"])

    def test_crossing(self):
        self.cell(1,4).update(violations=1)
        self.assertFalse(self.result()["priority"])

    def test_pose_before_deadline(self):
        self.groups[3]["edges"]["1:4"] = effect(361, state=360)
        self.assertFalse(self.result()["priority"])

    def test_early(self):
        self.groups[0]["edges"]["1:4"] = effect(356)
        self.assertFalse(self.result()["priority"])

    def test_late(self):
        self.groups[9]["edges"]["1:4"] = effect(366)
        self.assertFalse(self.result()["priority"])

    def test_no_control(self):
        self.groups[5]["edges"]["3:4"] = effect()
        self.assertFalse(self.result()["priority"])

    def test_early_neutral(self):
        row = self.cell(2,4)
        row.update(seek_release=72)
        history(True, row, 360)
        self.assertFalse(self.result()["priority"])

    def test_pose_false_positive(self):
        self.cell(4,4)["approach"]["closest"]["error"] = math.nextafter(.05, 1.)
        with self.assertRaises(ValueError):
            self.result()

    def test_incomplete(self):
        self.groups.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_pilot(self):
        self.specs, self.groups, self.rows = deepcopy(self.route)
        self.assertEqual(self.result(True)["changes"], [361,361])

    def test_pilot_refusal(self):
        self.specs, self.groups, self.rows = deepcopy(self.route)
        self.groups[0]["edges"]["4:5"] = effect(361)
        with self.assertRaises(ValueError):
            self.result(True)

    def test_pilot_timing(self):
        self.specs, self.groups, self.rows = deepcopy(self.route)
        self.groups[1]["edges"]["1:4"] = effect(361, geometry=20)
        with self.assertRaises(ValueError):
            self.result(True)

    def test_swapped_rate(self):
        self.groups[0], self.groups[6] = self.groups[6], self.groups[0]
        with self.assertRaises(ValueError):
            self.result()
