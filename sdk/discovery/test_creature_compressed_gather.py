"""Exercise the stroke, its guard cases and both independently evaluated pair reports."""

from copy import deepcopy
from itertools import combinations
import math
import unittest

import creature_compressed_gather as trial
import creature_compressed_evidence as evidence
import creature_compressed_readback as reader
import creature_drive_permit as gate
import creature_inverted_gather as base
from creature_point_history import encode
from test_creature_inverted_gather import Recording, fake


class Shots(Recording):
    def solve(self, k):
        row = super().solve(k)
        if k >= 601:
            assigned = {0, 1, 4, 5} if self.sign == 1 else {2, 3, 6, 7}
            x, y = {"lift": (2., 2.), "return": (1., 0.), "push": (2., 0.)}[self.key]
            row["ctrl"] = [x if i in assigned else y for i in range(8)]
            row["joint_force_nm"] = row["ctrl"][:]
            if k == 673:
                row["contacts"][-1]["geom"] = [0, 1]
        row["actuator_force_nm"] = row["ctrl"][:]
        return row


def traces(body, sign):
    paths = {k: Recording(k, sign) for k in base.ARMS}
    paths.update({k: Shots(k, sign) for k in trial.ARMS})
    a = evidence.observe(body, sign, paths)
    b = reader.contrasts(paths, sign, body)
    if encode(a) != encode(b):
        left, right = encode(a), encode(b)
        where = next((i for i, (x, y) in enumerate(zip(left, right)) if x != y), min(len(left), len(right)))
        raise ValueError(f"Compressed readers disagree at {where}: {left[where:where+76]!r}, {right[where:where+76]!r}")
    return a


def switch(side, a, b):
    bank = {0, 1, 4, 5} if side == 1 else {2, 3, 6, 7}
    axes = bank if a == "return" else set(range(8)) - bank if b == "push" else set(range(8))
    return dict(left=a, right=b, common_prefix=True, first=dict(command=601), changed=sorted(axes), delivered=True)


def clock(body, side):
    def records(names):
        return {name: dict(planned=dict(retained=False), observed=dict(retained=False)) for name in names}
    prior = dict(body=body, sign=side, onset=dict(direct=None, together=601, transfer=601),
                 delivered=True, windows=records(base.ARMS),
                 edges=[dict(left=a, right=b, delivered=True) for a, b in combinations(base.ARMS, 2)])
    return dict(body=body, sign=side, reference=prior, delivered=True, onset={k: 601 for k in trial.ARMS},
                windows=records(evidence.ORDER), edges=[switch(side, a, b) for a, b in combinations(trial.ARMS, 2)])


class Schedule(unittest.TestCase):
    def test_roles(self):
        for route in (True, False):
            rows = trial.schedule(route)
            self.assertEqual(encode(rows), encode(reader.source_roles(route)))
            self.assertEqual(encode(rows[:17 if route else 80]), encode(base.schedule(route)))

    def test_repeat(self):
        pilot = trial.schedule(True)
        self.assertEqual([r["timing"] for r in pilot if r["repeat"]], ["transfer"]*2+["push"]*2)
        self.assertFalse(any(r["repeat"] for r in trial.schedule(False)))

    def test_bound(self):
        for sign in (1, -1):
            for name in trial.ARMS:
                phases = trial.phases(sign, name)
                self.assertEqual(encode(phases), encode(reader.targets(name, sign)))
                self.assertEqual([r["maximum_hold_steps"] for r in phases], [120, 96, 60, 240])
                self.assertEqual(phases[0]["pose"], [.825]*4 + [-.825]*4)
                for a, b in zip(phases, phases[1:] + phases[:1], strict=True):
                    gap = math.fsum(abs(u-v) for u, v in zip(a["pose"], b["pose"], strict=True))
                    self.assertGreaterEqual(gap/8, .05)

    def test_reject_alias(self):
        row = next(r for r in trial.schedule(True) if r["timing"] == "lift")
        profile = deepcopy(row["declaration"]["profile"])
        profile["phases"][1]["pose"] = base.pose(row["sign"], .9, .825)
        with self.assertRaises(ValueError):
            trial.original.righting.profile(profile)

    def test_mirror(self):
        for mode in trial.ARMS:
            for x, y in zip(trial.phases(1, mode), trial.phases(-1, mode), strict=True):
                self.assertEqual(x["pose"], [y["pose"][k ^ 2] for k in range(8)])

    def test_malformed(self):
        for s in (True, 1., 0, -2):
            with self.assertRaises(ValueError):
                trial.phases(s, "lift")
        with self.assertRaises(ValueError):
            trial.phases(1, "transfer")

    def test_limits(self):
        self.assertEqual(gate.total(True, trial), (27, 8802, 44010))
        self.assertEqual(gate.total(False, trial), (104, 49920, 249600))
        with self.assertRaises(ValueError):
            gate.total(1, trial)
        p = gate.load(trial.PLAN)
        gate.validate_design(p)
        for k, v in [("worlds", 80), ("reader_parts", 2), ("route_worlds", 17), ("serial_pilot_required", False)]:
            with self.assertRaises(ValueError):
                gate.validate_design(dict(p, **{k:v}))


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clocks = [traces(2, t) for t in (-1, 1)]

    def test_exposure(self):
        evidence.check(self.clocks, True)
        self.assertTrue(all(g["delivered"] for g in self.clocks))
        for record in self.clocks:
            self.assertTrue(all(len(edge["previous_move"]) == 2 for edge in record["edges"]))

    def test_breakdown(self):
        for q in self.clocks:
            for name in trial.ARMS:
                self.assertEqual(q["windows"][name]["observed"], q["windows"][name]["planned"])
                first, second = q["windows"][name]["observed"]["intervals"]
                self.assertEqual(first["sources_nms"]["torso"], 0.)
                self.assertNotEqual(second["sources_nms"]["torso"], 0.)
                for record in (first, second):
                    self.assertAlmostEqual(record["impulse_nms"], math.fsum(record["sources_nms"].values()))

    def test_omitted_clock(self):
        edits = deepcopy(self.clocks)
        edits[0]["edges"].pop()
        with self.assertRaises(ValueError):
            evidence.check(edits, True)

    def test_prior_ready(self):
        for v in self.clocks:
            for arm in trial.ARMS:
                self.assertTrue(v["windows"][arm]["observed"]["clear_four"])
                self.assertEqual(v["windows"][arm]["observed"]["prepared"], [3,5,7,9])

    def test_axes(self):
        for q in self.clocks:
            for e in q["edges"]:
                for i in e["changed"]:
                    item = dict(e, changed=[k for k in e["changed"] if k != i])
                    self.assertFalse(evidence.stroke(item, q["onset"], q["sign"]))

    def test_prefix(self):
        for q in self.clocks:
            for e in q["edges"]:
                self.assertFalse(evidence.stroke(dict(e, common_prefix=False), q["onset"], q["sign"]))
                self.assertFalse(evidence.stroke(e, dict(q["onset"], **{e["left"]: None}), q["sign"]))

    def test_early_motion(self):
        for f in (dict(pose=600), dict(contacts=601), dict(prepared=601), dict(signed_zero=601),
                  dict(force=600), dict(actuator=600), dict(load=600), dict(command=606)):
            for q in self.clocks:
                for e in q["edges"]:
                    self.assertFalse(evidence.stroke(dict(e, first=dict(e["first"], **f)), q["onset"], q["sign"]))

    def test_edited_delivery(self):
        changed = deepcopy(self.clocks)
        changed[0]["edges"][1]["changed"].pop()
        with self.assertRaises(ValueError):
            evidence.check(changed, True)


class Pairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schedule = trial.schedule(False)

    def setUp(self):
        self.clocks = [clock(b, s) for b in trial.BODIES for s in (-1, 1)]
        self.groups, self.refs, self.reports = {}, {}, []
        for spec in self.schedule:
            b, name, i = spec["body"], spec["timing"], spec["index"]
            row = fake(b, spec["program"])[int(spec["sign"] < 0)]
            row.update(cell=spec["declaration"]["cell_id"], label=spec["label"])
            self.reports.append(row)
            if name == "anchor":
                self.refs.setdefault((b, spec["label"]), []).append(row)
            else:
                self.groups.setdefault((i if name == "immediate" else b, name), []).append(row)

    def result(self):
        work = dict(route=False, design_sha256=trial.DESIGN_SHA, reports=self.reports)
        grade = evidence.reduce(work, self.clocks, self.schedule, trial.DESIGN_SHA)
        read = reader.decide(trial.design()["programs"], self.groups, self.refs, self.clocks)
        self.assertEqual(encode(grade), encode(read))
        return read

    def lift(self, bodies=(0, 1), name="push"):
        for b in bodies:
            for row in self.groups[b, name]:
                row.update(peak=15.)

    def test_best_peak(self):
        self.lift()
        grade = self.result()
        self.assertTrue(grade["priority"]["push"]["peak"])
        self.assertFalse(grade["earlier"]["peak_leads"] or grade["physical_acceptance_authority"])

    def test_previous_result(self):
        self.lift(name="transfer")
        self.lift()
        grade = self.result()
        self.assertTrue(grade["earlier"]["priority"]["transfer"]["peak"])
        self.assertFalse(grade["priority"]["transfer"]["peak"] or grade["priority"]["push"]["peak"])

    def test_negative(self):
        grade = self.result()
        self.assertFalse(grade["requires_confirmation"] or grade["terminal_pairs"])
        self.assertEqual(len(grade["outcomes"]), 24)

    def test_many_references_one_body(self):
        self.lift((6,))
        grade = self.result()
        self.assertEqual(grade["requires_confirmation"], [[6, "push"]])
        self.assertFalse(grade["priority"]["push"]["peak"])

    def test_short_one_sign(self):
        self.lift()
        self.groups[1, "push"][0]["peak"] = math.nextafter(15., 0.)
        self.assertFalse(self.result()["priority"]["push"]["peak"])

    def test_delivery_veto(self):
        self.lift()
        shadow = self.clocks[-1]
        shadow["edges"][2].update(delivered=False, common_prefix=False)
        shadow["delivered"] = False
        grade = self.result()
        self.assertFalse(grade["priority"]["push"]["peak"])
        self.assertEqual(grade["peak_leads"], [[0, "push"], [1, "push"]])

    def test_joint_veto(self):
        self.lift()
        self.groups[3, "return"][0]["crossings"] = 1
        self.assertFalse(self.result()["priority"]["push"]["peak"])

    def test_anchor_fault(self):
        self.lift()
        self.refs[6, trial.ANCHORS[0]][1]["nonconvergence"] = 1
        self.assertFalse(self.result()["priority"]["push"]["peak"])

    def test_stand_loss(self):
        self.lift()
        self.groups[3, "lift"][0].update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["push"]["peak"])

    def test_two_new_stands(self):
        for b in (0, 3):
            for row in self.groups[b, "return"]:
                row.update(eligible=True, terminal=300, longest=300)
        self.assertTrue(self.result()["priority"]["return"]["terminal"])
        for row in self.groups[3, "push"]:
            row.update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["return"]["terminal"])

    def test_missing_cell(self):
        self.reports.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_mixed_sign(self):
        self.groups[0, "push"][1]["sign"] = 1
        with self.assertRaises(ValueError):
            self.result()

    def test_nonfinite(self):
        self.groups[3, "push"][1]["peak"] = math.nan
        with self.assertRaises(ValueError):
            self.result()
