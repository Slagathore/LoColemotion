"""Exercise the two readers and real stopping proposals without building a world."""

from copy import deepcopy
from itertools import combinations
import math
import struct
import unittest

from creature_cpu_trials import STOP
from creature_cpu_contrasts import order
import creature_cpu_decisions as first
import creature_cpu_readback as reader
import creature_cpu_stopping_readback as second
from creature_cpu_stopping_grade import StoppingScore
from creature_point_history import encode
from creature_seek_stopping import speed, guarded
from test_creature_cpu_seek_duration import history
from test_creature_cpu_trials import reviews, effect


def crossing(sign, t=361, **events):
    hip = 1 + sign
    edge = effect(t, axis=hip, **events)
    edge["motors"][hip+4] = t
    edge["direction"][hip+4] = -1
    return edge


def population(route):
    specs = STOP.schedule(route)
    rows, groups = {}, []
    for s in specs:
        idx = s["index"]
        name = s["declaration"]["cell_id"]
        row = dict(cell_id=name, body=s["body"], sign=s["sign"], inward=s["inward"], repeat=s["repeat"],
                   arm=s["arm"], candidate_index=idx, steps=s["decisions"]*5, decisions=s["decisions"],
                   violations=0, terminal=0, longest=0, nonzero=10 if idx else 0,
                   brake_steps=12 if idx == 3 else 0, release=72 if idx in (2, 3) else None,
                   seek_release={1: 72, 4: 104, 5: 104}.get(idx), eligible=False, failure_codes=["terminal"])
        history(idx == 5, row)
        rows[name] = row
    for case, names in order(specs, STOP, route):
        edges = {}
        for i, j in combinations(range(len(names)), 2):
            a, b = rows[names[i]]["candidate_index"], rows[names[j]]["candidate_index"]
            if a == b:
                edge = effect()
            elif {a, b} in ({1, 5}, {4, 5}):
                edge = crossing(case[1])
            elif {a, b} == {1, 4}:
                # Preserve an original late contrast. It gives this arm no credit.
                edge = effect(381, command=361)
            else:
                edge = effect(1)
            edges[f"{i}:{j}"] = edge
        groups.append(dict(case=case, ids=names, edges=edges))
    return specs, rows, groups


class Mechanics(unittest.TestCase):
    def test_inversion(self):
        for cap in (.081, .1, .25, 1.94, 2.5):
            for sign in (-1., 1.):
                for k in range(26):
                    d = sign*k*(k+1)/2400
                    for delta in (d, math.nextafter(d, -1.), math.nextafter(d, 1.)):
                        a, b = speed(delta, cap), second.proposal(delta, cap)
                        self.assertEqual(struct.pack("d", a), struct.pack("d", b))
                        self.assertLessEqual(abs(a), cap)
                        travel = math.fsum(max(0., abs(a) - i*.1) for i in range(25))/120
                        self.assertLessEqual(travel, abs(delta)+1.e-14)
                        if abs(a) < cap:
                            self.assertAlmostEqual(travel, abs(delta), places=14)

    def test_guards(self):
        p = guarded(.5, 1.6, -1.6, 1.6, -2.5, 2.5)
        self.assertEqual(p["canonical_velocity_rad_s"], 0.)
        self.assertTrue(p["joint_guard_applied"] and p["slew_limited"])
        p = guarded(-2.45, .3, -1.6, 1.6, -2.75, 2.5)
        self.assertTrue(p["speed_limited"])
        self.assertFalse(p["slew_limited"] or p["joint_guard_applied"])
        self.assertEqual(p["canonical_velocity_rad_s"], -2.5)

    def test_refuse_floats(self):
        for bad in (math.nan, math.inf, -math.inf, True):
            with self.assertRaises(ValueError):
                speed(bad, 2.5)
            with self.assertRaises(ValueError):
                guarded(.1, bad, -1., 1., .1, .2)

    def test_refuse_limits(self):
        for args in ((.3, .1, -1., 1., .1, .2), (.2, 0., 0., 1., .1, .2),
                     (.2, .1, -1., 1., -.1, 2.51), (0., 0., -1., 1., 0., 0.)):
            with self.assertRaises(ValueError):
                guarded(*args)

    def test_exact_dwell(self):
        for count, expected in ((4, False), (5, True)):
            score = StoppingScore(dict(index=5, sign=1))
            score.release = 104
            for k in range(1, 526):
                q = [0.]*15
                if k > 520-count:
                    q[9], q[13] = 1.44, -1.44
                score.solve(dict(step=k, qpos=q), dict(up=.1, at_floor=set(), positive=set()))
            row = score.finish()
            self.assertEqual(row["candidate_index"], 5)
            self.assertEqual(row["approach"]["samples"], 520)
            self.assertIs(row["acquired"], expected)


class Motors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = {}

        def observe(cmd, spec, tick, old, ledger, creature, q):
            if spec["index"] == 5 and not spec["repeat"] and tick in (72, 104):
                cls.saved[spec["sign"], tick] = deepcopy((cmd, spec, tick, old, ledger, creature, q))

        cls.data = list(reviews(STOP, observe=observe))

    def test_arms(self):
        self.assertEqual([rec[4].get("withdraw") for rec in self.data], [None, 72, 72, 72, 104, 104, 104, 104]*2)
        for i, (spec, q, v, _, stats, _) in enumerate(self.data):
            self.assertEqual(q[3:7], [math.cos(.725), spec["sign"]*math.sin(.725), 0., 0.])
            self.assertEqual(v[3], .25*spec["sign"]*(-1 if i < 8 else 1))
            self.assertEqual(stats["brake"], 12 if spec["index"] == 3 else 0)

    def test_actual_motor_changes(self):
        for base in (0, 8):
            current = self.data[base+5][3]
            for j in (1, 4):
                other = self.data[base+j][3]
                self.assertEqual(encode(other[:72]), encode(current[:72]))
                axes = [k for k in range(8) if current[72][k] != other[72][k]]
                self.assertEqual(axes, [2, 6] if not base else [0, 4])
            for j in (4, 5):
                self.assertEqual(encode(self.data[base+j][3]), encode(self.data[base+j+2][3]))

    def test_invalid_native_word(self):
        for args in self.saved.values():
            copy = deepcopy(args)
            cmd = copy[0]
            cmd["native_targets"][0] = math.nextafter(cmd["native_targets"][0], 1.)
            with self.assertRaises(ValueError):
                second.stopping_motor(*copy)

    def test_previous_word(self):
        for args in self.saved.values():
            copy = deepcopy(args)
            copy[3][1] = -math.copysign(0., copy[3][1])
            with self.assertRaises(ValueError):
                second.stopping_motor(*copy)

    def test_phase_or_proposal(self):
        for args in self.saved.values():
            copy = deepcopy(args)
            copy[0]["resolution"]["approach_neutral"] = copy[2] == 72
            with self.assertRaises(ValueError):
                second.stopping_motor(*copy)
            copy = deepcopy(args)
            axis = 2 if copy[1]["sign"] > 0 else 0
            item = copy[0]["resolution"]["ordered_commands"][axis]
            item["proposed_velocity_rad_s"] += 1.e-12
            with self.assertRaises(ValueError):
                second.stopping_motor(*copy)


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot = population(True)
        cls.main = population(False)

    def setUp(self):
        self.specs, self.rows, self.groups = deepcopy(self.main)

    def result(self, route=False):
        pairs, gate, report = first.resolve(STOP, route, self.specs, self.rows, self.groups)
        independent = second.verdict(route, self.rows, self.groups, pairs)
        self.assertEqual(encode([gate, report]), encode(independent))
        return gate if route else report

    def cell(self, case, index):
        return self.rows[self.groups[case]["ids"][index]]

    def test_agreement(self):
        for route in (True, False):
            self.assertEqual(encode(STOP.schedule(route)), encode(reader.STOP.source_roles(route)))
        self.assertEqual(len(self.pilot[0]), 16)
        self.assertEqual(len(self.main[0]), 72)

    def test_positive(self):
        result = self.result()
        self.assertEqual(result["counts"], [0, 0, 0, 0, 0, 12])
        self.assertTrue(result["priority"])
        self.assertFalse(result["recovery_established"] or result["release_authority"])

    def test_two_complete_bodies(self):
        history(False, self.cell(3, 5))
        self.assertTrue(self.result()["priority"])
        history(False, self.cell(10, 5))
        self.assertFalse(self.result()["priority"])

    def test_no_lost_body(self):
        for i in (0, 1, 6, 7):
            history(True, self.cell(i, 4))
        history(False, self.cell(7, 5))
        self.assertFalse(self.result()["priority"])

    def test_no_lost_terminal(self):
        self.cell(9, 2).update(eligible=True, failure_codes=[], longest=300, terminal=300)
        result = self.result()
        self.assertTrue(result["records"][0]["priority"])
        self.assertFalse(result["priority"])

    def test_unchanged_previous(self):
        for i in (0, 1, 6, 7, 2, 3, 8, 9):
            history(True, self.cell(i, 1), 360)
        result = self.result()
        self.assertTrue(result["records"][4]["priority"])
        self.assertFalse(result["records"][1]["priority"] or result["priority"])

    def test_joint_limit(self):
        self.cell(5, 5)["violations"] = 1
        self.assertFalse(self.result()["priority"])

    def test_boundary(self):
        for ref in (1, 4):
            for event in (crossing(1, 356), crossing(1, 366), crossing(1, command=356),
                          crossing(1, prepared=361), crossing(1, warm=356), crossing(1, signed_zero=361)):
                self.groups[0]["edges"][f"{ref}:5"] = event
                self.assertFalse(self.result()["priority"])
            self.groups[0]["edges"][f"{ref}:5"] = crossing(1)

    def test_both_axes(self):
        for e in (effect(361, 6), crossing(-1), crossing(1)):
            if e["motors"][2]:
                e["motors"][3], e["direction"][3] = 361, 1
            self.groups[0]["edges"]["4:5"] = e
            self.assertFalse(self.result()["priority"])

    def test_control_missing(self):
        self.groups[8]["edges"]["2:5"] = effect()
        self.assertFalse(self.result()["priority"])

    def test_early_handoff(self):
        row = self.cell(9, 5)
        row["seek_release"] = 72
        history(True, row, 357)
        self.assertFalse(self.result()["priority"])

    def test_crossed_and_missing(self):
        self.groups[3]["case"][2] = True
        self.groups[0]["ids"][1], self.groups[0]["ids"][4] = self.groups[0]["ids"][4], self.groups[0]["ids"][1]
        with self.assertRaises(ValueError):
            self.result()
        self.specs, self.rows, self.groups = deepcopy(self.main)
        self.groups.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_grade_changed(self):
        self.cell(2, 5)["acquired"] = False
        with self.assertRaises(ValueError):
            self.result()

    def test_route(self):
        self.specs, self.rows, self.groups = deepcopy(self.pilot)
        gate = self.result(True)
        self.assertTrue(gate["complete"])
        self.assertEqual((gate["repeat_pairs"], gate["worlds"]), (4, 16))
        self.assertFalse(gate["endpoint_authority"] or gate["release_authority"])

    def test_one_repeat_changed(self):
        for slot in (6, 7):
            self.specs, self.rows, self.groups = deepcopy(self.pilot)
            self.cell(0, slot)["nonzero"] += 1
            with self.assertRaises(ValueError):
                self.result(True)

    def test_pilot_late(self):
        self.specs, self.rows, self.groups = deepcopy(self.pilot)
        self.groups[1]["edges"]["1:5"] = crossing(-1, 366)
        with self.assertRaises(ValueError):
            self.result(True)

    def test_missing_repeat(self):
        self.specs, self.rows, self.groups = deepcopy(self.pilot)
        self.specs[7]["repeat"] = False
        with self.assertRaises(ValueError):
            self.result(True)
