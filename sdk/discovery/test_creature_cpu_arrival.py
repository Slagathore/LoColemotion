"""Lateral transfer, duplicate baselines, onset and walking vetoes on inert inputs."""

from copy import deepcopy
from itertools import combinations
import math
import unittest

from creature_cpu_trials import ARRIVAL
from creature_cpu_contrasts import order
import creature_cpu_readback as proof
import creature_cpu_scoring as scoring
from creature_cpu_verdict import verdict
from creature_point_history import encode
from creature_rear_arrival import native, observe_window
from test_creature_cpu_trials import reviews, effect
import creature_cpu_decisions as first


def eligibility(row, ok):
    row.update(eligible=ok, failure_codes=[] if ok else ["tilt"],
               maximum_tilt_rad=.39 if ok else .61,
               first_miss=None if ok else dict(code="tilt", step=610))


def cohort(pilot):
    cases = ARRIVAL.schedule(pilot)
    rows, groups = {}, []
    for s in cases:
        k, b, start, power = s["index"], s["body"], s["start"], s["condition"]
        key = s["declaration"]["cell_id"]
        value = 6 if k == 5 else 4
        n = s["decisions"]
        rows[key] = row = dict(cell_id=key, arm=s["arm"], condition=power, start=start, body=b, repeat=s["repeat"],
            decisions=n, steps=n*5, reaction_samples=n*5, delivered=k >= 3, early=dict(tilt=.15, peak=.22),
            profile_id=s["declaration"]["profile"]["id"], provider_absent=n if k == 2 else 0,
            fallback={"provider_absent" if k == 2 else "none":n}, hip=dict(first_tick=67 if k > 4 else None,
                started=k > 4, returned=k > 4, all_resolved=k > 4),
            transfer=dict(clean=k == 5, load_run=value, load_solves=value+1, rear_ns=value/4))
        eligibility(row, b == 19 or not power or k == 5)
    for x, ids in order(cases, ARRIVAL, pilot):
        edges = {}
        for a, b in combinations(range(7), 2):
            if (a, b) in ((0,1), (3,4)):
                e = effect()
            elif a >= 3 and b >= 5:
                e = effect(336, axis=6, sign=-1 if b == 5 else 1)
            else:
                e = effect(1, axis=7, sign=-1)
            edges[f"{a}:{b}"] = e
        groups.append(dict(ids=ids, edges=edges, case=x))
    return cases, groups, rows


class Observations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = list(reviews(ARRIVAL))

    def test_motor_count(self):
        self.assertEqual(len(self.items), 14)
        for role, _, vel, commands, _, _ in self.items:
            self.assertEqual(vel[1], (-.0045, .0045)[role["start"]])
            self.assertTrue(all(len(v) == 8 for v in commands))
            self.assertEqual(role["declaration"]["motor_effectiveness"], [.75, .75, 1, 1]*2)

    def test_absent(self):
        for role, _, _, _, receipt, _ in self.items:
            self.assertEqual(receipt["fallback"], {"provider_absent" if role["index"] == 2 else "none":108})

    def test_knee_commands(self):
        for role, _, _, _, data, score in self.items:
            self.assertEqual(data["knee"], 60 if role["index"] >= 3 else 0)
            self.assertEqual(sum(score.plateau), data["knee"])

    def test_actual_trigger_both_signs(self):
        for s, _, _, _, data, score in self.items:
            self.assertEqual(score.hip_actions, data["hip"])
            if s["index"] >= 5:
                self.assertEqual([v[0] for v in score.hip_actions], [60, 61, 86])
                sign = -1 if s["index"] == 5 else 1
                self.assertGreater((data["hip"][0][1] - data["hip"][0][2]) * sign, 0.)
            else:
                self.assertEqual(data["hip"], [])

    def test_equal_prefix(self):
        for lateral in (0,1):
            words = {s["index"]:v for s, _, _, v, _, _ in self.items if s["start"] == lateral}
            for a, b in ((0,1), (3,4)):
                self.assertEqual(encode(words[a]), encode(words[b]))
            for k in (5,6):
                self.assertEqual(encode(words[3][:60]), encode(words[k][:60]))
                self.assertEqual([i for i in range(8) if words[3][60][i] != words[k][60][i]], [6])

    def test_cpu_precision(self):
        values = [item[1] for role, _, _, _, data, _ in self.items for item in data["hip"]]
        self.assertTrue(any(native(x) != x for x in values))
        self.assertEqual(native(.5), native(math.nextafter(.5, 1.)))
        self.assertNotEqual(encode(.5), encode(math.nextafter(.5, 1.)))

    def test_signed_sums(self):
        point = dict(step=310, contacts=[dict(geom=list(g)) for g in ((0,3),(0,7),(7,0),(9,0),(0,1))],
                     world_wrench_on_geom1=[[0.,0.,z,0.,0.,0.] for z in (1.,2.,2.,-3.,1.)])
        self.assertEqual(scoring.transfer_point(point), (310,13,[1.,0.,0.,3.],[0.,0.,5.],5.))

    def window(self, first_load=308, release=320, miss=None, geometric=False):
        panel = []
        for i in range(300,541):
            feet = 9 if i < release else 1
            if i >= first_load:
                feet |= 4
            rear = float(not geometric and first_load <= i)
            z = [1., 0., rear, float(i < release)]
            panel.append((i, feet, z, [0., 0., sum(z)], sum(z)))
        one = observe_window(panel, miss)
        self.assertEqual(encode(one), encode(proof.transfer([(s[1], s[2], s[4], s[3]) for s in panel], miss)))
        return one

    def test_clean(self):
        result = self.window()
        self.assertTrue(result["clean"])
        self.assertEqual(result["load_run"], 12)
        self.assertEqual(result["rear_ns"], 12/600.)

    def test_geometry_only(self):
        self.assertFalse(self.window(geometric=True)["clean"])

    def test_same_solve(self):
        self.assertFalse(self.window(miss=dict(step=308))["clean"])

    def test_already_on_floor(self):
        self.assertFalse(self.window(first_load=300)["clean"])

    def test_lost_diagonal(self):
        self.assertFalse(self.window(release=301)["clean"])


class Verdict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main, cls.pilot = cohort(False), cohort(True)

    def setUp(self):
        self.specs, self.groups, self.rows = deepcopy(self.main)

    def get(self, start=(2,1,0)):
        return next(g for g in self.groups if g["case"] == list(start))

    def cell(self, k, start=(2,1,0)):
        return self.rows[self.get(start)["ids"][k]]

    def outcome(self, route=False):
        copies, gate, report = first.resolve(ARRIVAL, route, self.specs, self.rows, self.groups)
        expected = verdict(proof.ARRIVAL, route, self.rows, self.groups, copies)
        self.assertEqual(encode([gate,report]), encode(expected))
        return gate if route else report

    def trial(self):
        return self.outcome()["profiles"]["cue_minus"]

    def test_primary(self):
        result = self.trial()
        self.assertEqual(result["gains"], [2,4])
        self.assertTrue(result["mechanism"] and result["priority"])

    def test_reference_dose(self):
        for k in (3,4):
            for lateral in (0,1):
                eligibility(self.cell(k, (2,1,lateral)), True)
        result = self.outcome()
        self.assertEqual(result["profiles"]["cue_minus"]["gains"], [4])
        self.assertEqual(result["profiles"]["immediate_minus"]["gains"], [2])
        self.assertIn(dict(arm="knee_repeat", body=2), result["requires_confirmation"])

    def test_transfer_is_not_gait(self):
        for b in (2,4):
            eligibility(self.cell(5, (b,1,0)), False)
        result = self.trial()
        self.assertTrue(result["mechanism"])
        self.assertFalse(result["priority"])

    def test_early_history(self):
        self.get()["edges"]["3:5"] = effect(336, axis=6, sign=-1, geometry=11)
        result = self.trial()
        self.assertTrue(result["original_delivery"])
        self.assertFalse(result["delivery"])

    def test_wrong_direction(self):
        self.get()["edges"]["3:5"] = effect(336, axis=6, sign=1)
        self.assertFalse(self.trial()["delivery"])

    def test_wrong_actuator(self):
        self.get()["edges"]["4:5"] = effect(336, axis=7, sign=-1)
        self.assertFalse(self.trial()["delivery"])

    def test_paired_trigger_missing(self):
        self.cell(6)["hip"]["first_tick"] = 68
        self.assertFalse(self.trial()["delivery"])

    def test_return(self):
        self.cell(5)["hip"]["returned"] = False
        self.assertFalse(self.trial()["delivery"])

    def test_either_knee(self):
        self.get()["edges"]["1:5"] = effect(1, axis=7, sign=1)
        self.assertFalse(self.trial()["delivery"])

    def test_plateau(self):
        self.cell(5)["delivered"] = False
        self.assertFalse(self.trial()["delivery"])

    def test_tie(self):
        self.cell(6)["transfer"]["load_run"] = 6
        self.cell(6)["transfer"]["load_solves"] = 7
        self.assertFalse(self.trial()["mechanism"])

    def test_equal_repeat_margin(self):
        self.cell(0)["transfer"]["rear_ns"] = .5
        r = self.trial()
        self.assertFalse(r["mechanism"])
        self.assertTrue(r["priority"])

    def test_protected_regression(self):
        eligibility(self.cell(5, (19,1,1)), False)
        r = self.outcome()
        self.assertFalse(r["profiles"]["cue_minus"]["priority"])
        self.assertEqual(r["profiles"]["cue_minus"]["losses"], [[19,1]])
        self.assertIn(dict(arm="cue_minus", body=2), r["requires_confirmation"])

    def test_duplicate_flip(self):
        eligibility(self.cell(4), True)
        self.assertFalse(self.trial()["priority"])

    def test_late(self):
        self.get()["edges"]["3:5"] = effect(341, axis=6, sign=-1)
        self.assertFalse(self.trial()["delivery"])

    def test_missing_contact(self):
        self.cell(5)["transfer"]["clean"] = False
        self.assertFalse(self.trial()["mechanism"])

    def test_one_later_reference_vetoes(self):
        # Three controls fail sooner, but the fourth survives past the proposed change.
        eligibility(self.cell(5), False)
        self.cell(5)["first_miss"]["step"] = 620
        self.cell(4)["first_miss"]["step"] = 621
        self.assertFalse(self.trial()["mechanism"])

    def test_lost_gate(self):
        eligibility(self.cell(5), False)
        self.cell(5)["first_miss"]["step"] = 510
        self.assertFalse(self.trial()["mechanism"])

    def test_missing_member(self):
        self.groups.pop()
        with self.assertRaises(ValueError):
            self.outcome()

    def test_route(self):
        self.specs, self.groups, self.rows = deepcopy(self.pilot)
        self.assertEqual(self.outcome(True)["changes"], [67,67])

    def test_route_duplicate(self):
        self.specs, self.groups, self.rows = deepcopy(self.pilot)
        self.get()["edges"]["3:4"] = effect(1)
        with self.assertRaises(ValueError):
            self.outcome(True)

    def test_no_fallback(self):
        self.specs, self.groups, self.rows = deepcopy(self.pilot)
        self.cell(5)["fallback"] = {"none":107,"safe_no_actuation":1}
        with self.assertRaises(ValueError):
            self.outcome(True)
