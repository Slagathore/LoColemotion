"""No physical worlds. Compare two coupled placements with all four unchanged controls."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import creature_braced_evidence as signals
import creature_braced_pitch as base
import creature_braced_readback as read
import creature_drive_history as history
import creature_drive_permit as permit
import creature_leverage_pitch as test
import creature_leverage_readback as other
from creature_control_points import initial
from test_creature_braced_pitch import example, window


class Leverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route, cls.panel = test.schedule(True), test.schedule(False)

    def setUp(self):
        self.rows, self.samples, self.cases = example(False, deepcopy(self.panel))
        # Give the unchanged single-end preparations an effect of their own.
        for role, entry in zip(self.cases, self.samples, strict=True):
            name = role["timing"]
            if name in ("coupled_front", "coupled_rear"):
                end = name.split("_")[1]
                entry["windows"] = [dict(window(end, at), pitch=15. if end == "front" else -14.)
                                    for at in (120, 600)]

    def pilot(self):
        return example(True, deepcopy(self.route), repeat_count=12)[:4]

    def grade(self):
        result = signals.decide(self.rows, self.samples, self.cases, leverage=True)
        self.assertEqual(result, read.verdict(self.rows, self.samples, self.cases, leverage=True))
        self.assertFalse(result["automatic_adoption"] or result["release_authority"] or result["recovery_established"])
        return result["arms"]

    def change(self, name, sign=1, bodies=(0, 1, 3, 6), **update):
        for role, entry in zip(self.cases, self.samples, strict=True):
            if role["body"] in bodies and role["timing"] == name and role["sign"] == sign:
                for item in entry["windows"]:
                    item.update(update)

    def test_assignments(self):
        for route, n, commands in ((True, 26, 11556), (False, 48, 23040)):
            roles = test.schedule(route)
            self.assertEqual(roles, other.source_roles(route))
            self.assertEqual(permit.total(route, test), (n, commands, 5*commands))
            self.assertEqual(sum(spec["decisions"] for spec in roles), commands)
            self.assertEqual(sum(spec["repeat"] for spec in roles), 12 if route else 0)
            self.assertEqual(len({s["declaration"]["cell_id"] for s in roles}), n)

    def test_rotation(self):
        for i, b in enumerate((0, 1, 3, 6)):
            block = self.panel[12*i:12*i+12]
            self.assertTrue(all(x["body"] == b for x in block))
            self.assertEqual([x["sign"] for x in block], [1, -1]*6)
            self.assertEqual([x["timing"] for x in block[::2]], [test.PLACEMENTS[(j+i)%6] for j in range(6)])

    def test_historical_controls(self):
        profiles = {(s["sign"], s["body"], s["timing"]): s for s in base.schedule(False)}
        with patch.object(test.original.righting, "ground_clearance", return_value=-.06):
            for s in self.panel:
                self.assertEqual(s["declaration"]["profile"]["phases"], test.rocking.phases(s["sign"], "counter"))
                if s["timing"] in test.ANCHORS:
                    old = profiles[s["sign"], s["body"], s["timing"]]
                    self.assertNotEqual(s["declaration"]["cell_id"], old["declaration"]["cell_id"])
                    self.assertEqual(initial({}, s), initial({}, old))
                    self.assertEqual(s["declaration"]["profile"], old["declaration"]["profile"])

    def test_mirror(self):
        with patch.object(test.original.righting, "ground_clearance", return_value=-.06):
            for s in self.panel:
                if s["timing"] not in signals.COUPLED:
                    continue
                q = initial({}, s)
                angles = [1.54, .72]*2 + [-1.2, 0.]*2 if s["timing"] == "coupled_front" else [1.2, 0.]*2 + [-1.54, -.72]*2
                self.assertEqual(q[7:], angles)
                self.assertEqual(q[2], .065)
                with patch.object(other, "potential_energy") as check:
                    other.initial({}, s, q)
                    check.assert_called_once_with({}, s["sign"], q, angles)

    def test_placement_identity(self):
        first = self.panel[8]
        for key, x in (("timing", "front"), ("start", "braced_coupled_front"), ("sign", True), ("decisions", 18)):
            role = dict(first, **{key: x})
            with self.assertRaises(ValueError):
                initial({}, role)
            with self.assertRaises(ValueError):
                other.initial({}, role, [0.]*15)

    def test_plan(self):
        p = json.loads(test.PLAN.read_bytes())
        permit.validate_design(p)
        for key, bad in (("worlds", 32), ("route_worlds", 18), ("anchors", ["neutral"]), ("reader_parts", 2),
                         ("serial_pilot_required", False), ("gates", p["gates"][:-1]), ("release_authority", True)):
            with self.assertRaises(ValueError):
                permit.validate_design(dict(p, **{key: bad}))

    def test_source_change(self):
        with patch.object(test, "DESIGN_SHA", "0"*64), self.assertRaises(ValueError):
            test.schedule(True)

    def test_labels_do_not_select_old_owner(self):
        for route, n in ((True, 26), (False, 48)):
            name = "sdk2-drive-leverage-" + ("route-" if route else "") + "v1"
            self.assertIs(permit.select(name), test)
            claim = dict(attempt_id=name, route=route, world_limit=n)
            slots = [history.assigned(i, n, claim) for i in range(4)]
            self.assertEqual(sorted(sum(slots, [])), list(range(n)))
            for other_claim in (dict(claim, route=not route), dict(claim, attempt_id=name.replace("leverage", "braced"))):
                with self.assertRaises(ValueError):
                    history.assigned(0, n, other_claim)

    def test_pilot(self):
        self.assertTrue(test.coverage(*self.pilot())["complete"])

    def test_missing_repeat(self):
        rows, details, clocks, pairs = self.pilot()
        with self.assertRaises(ValueError):
            test.coverage(rows, details, clocks, pairs[:-1])

    def test_coupled_feedback(self):
        rows, details, clocks, pairs = self.pilot()
        for s in self.route:
            if s["timing"] == "coupled_rear":
                details[s["declaration"]["cell_id"]]["first"].clear()
        with self.assertRaises(ValueError):
            test.coverage(rows, details, clocks, pairs)

    def test_changed_energy(self):
        a = self.pilot()
        a[2][-1]["energy"] += 1.e-6
        with self.assertRaises(ValueError):
            test.coverage(*a)

    def test_loaded_turn(self):
        arms = self.grade()
        self.assertEqual(set(arms), {"coupled_front", "coupled_rear"})
        for arm in arms.values():
            self.assertTrue(arm["priority"])
            self.assertEqual(arm["pairs"], [0, 1, 3, 6])
            self.assertTrue(all(len(case["delta"]) == 5 for case in arm["cases"]))

    def test_existing_preparation_wins(self):
        self.change("front", pitch=15.1)
        a = self.grade()["coupled_front"]
        self.assertEqual(a["pairs"], [])
        self.assertFalse(a["priority"])
        self.assertTrue(a["cases"][0]["load"])

    def test_rear_boundary(self):
        self.change("coupled_rear", -1, pitch=-13.000000005)
        r = self.grade()["coupled_rear"]
        self.assertFalse(r["priority"])
        self.assertEqual(sum(c["boundary"] for c in r["cases"]), 4)

    def test_two_bodies(self):
        self.change("both", 1, [0, 3], pitch=12.)
        self.assertTrue(self.grade()["coupled_front"]["priority"])
        self.change("both", -1, [6], pitch=14.)
        self.assertFalse(self.grade()["coupled_front"]["priority"])

    def test_competing_arm(self):
        self.change("coupled_rear", pitch=12.)
        self.assertEqual(self.grade()["coupled_front"]["pairs"], [])

    def test_absolute_turn(self):
        for name in test.PLACEMENTS:
            self.change(name, pitch=4.99 if name == "coupled_front" else -8.)
        self.assertEqual(self.grade()["coupled_front"]["pairs"], [])

    def test_loaded_torso(self):
        self.change("coupled_front", first=dict(step=25, parts=["front", "torso"]))
        a = self.grade()["coupled_front"]
        self.assertFalse(a["priority"])
        self.assertTrue(all(c["moved"] for c in a["cases"]))

    def test_other_end_first(self):
        self.change("coupled_rear", -1, first=dict(step=25, parts=["front"]))
        # A contact with zero accumulated impulse is an invalid observation.
        with self.assertRaisesRegex(ValueError, "First-support clock or population"):
            signals.decide(self.rows, self.samples, self.cases, leverage=True)
        # Now make the wrong end touch first without removing the rear load advantage.
        impulse = dict(front=1., rear=5., torso=2., other=0.)
        self.change("coupled_rear", -1, impulse=impulse,
                    share={k: v/8 for k, v in impulse.items()})
        result = self.grade()["coupled_rear"]
        self.assertFalse(result["priority"])
        self.assertEqual(result["pairs"], [])

    def test_no_impulse(self):
        zero = dict.fromkeys(signals.GROUPS, 0.)
        self.change("both", total=0., impulse=zero, share=zero, first=None)
        self.assertFalse(self.grade()["coupled_rear"]["priority"])

    def test_veto_entire_panel(self):
        self.rows[-1]["crossings"] = 1
        self.assertFalse(any(x["priority"] for x in self.grade().values()))

    def test_nonconvergence(self):
        self.rows[5]["nonconvergence"] = 1
        self.assertFalse(any(x["priority"] for x in self.grade().values()))

    def test_loss_to_predecessor(self):
        self.rows[2].update(eligible=True, terminal=300, longest=300)
        a = self.grade()["coupled_front"]
        self.assertFalse(a["priority"])
        self.assertEqual(a["stand_losses"], [[0, 1]])

    def test_paired_loss(self):
        self.rows[0]["peak"] += 5.
        self.assertTrue(self.grade()["coupled_rear"]["priority"])
        self.rows[1]["peak"] += 5.
        self.assertEqual(self.grade()["coupled_rear"]["lost_peaks"], [0])
        self.assertFalse(self.grade()["coupled_rear"]["priority"])

    def test_old_count(self):
        for fn in (signals.decide, read.verdict):
            with self.assertRaises(ValueError):
                fn(self.rows[:32], self.samples[:32], self.cases[:32], leverage=True)

    def test_exchanged_clocks(self):
        self.samples[8], self.samples[10] = self.samples[10], self.samples[8]
        for fn in (signals.decide, read.verdict):
            with self.assertRaises(ValueError):
                fn(self.rows, self.samples, self.cases, leverage=True)

    def test_not_in_old_panel(self):
        with self.assertRaises(ValueError):
            signals.decide(self.rows, self.samples, self.cases)

    def test_bad_first(self):
        self.change("coupled_rear", first=dict(step=121, parts=["rear"]))
        with self.assertRaises(ValueError):
            self.grade()

    def test_broken_ledger(self):
        self.change("coupled_front", total=float("inf"))
        with self.assertRaises(ValueError):
            self.grade()
