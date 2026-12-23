"""No worlds. Exercise the delivery, impulse, eligibility and refusal boundaries."""

from copy import deepcopy
import json
import math
import unittest
from unittest.mock import patch

import creature_braced_pitch as trial
import creature_braced_evidence as metric
import creature_braced_readback as reader
import creature_drive_history as history
import creature_drive_permit as permit
from creature_control_points import initial


def report(spec):
    size = spec["decisions"]
    item = {k: spec[k] for k in ("body", "sign", "program", "label", "decisions")}
    return dict(item, cell=spec["declaration"]["cell_id"], steps=5*size, finish=0., peak=16.,
                terminal=0, longest=0, crossings=0, nonconvergence=0, eligible=False, positive_j=1.25)


def window(arm, time):
    impulse = dict.fromkeys(("torso", "front", "rear", "other"), 0.)
    impulse["torso"] = 8.
    if arm in ("front", "rear"):
        impulse["torso"] = 2.
        impulse[arm] = 6.
    turn = dict(front=9., rear=-8.).get(arm, 0.)
    leading = arm if arm in ("front", "rear") else "torso"
    return dict(impulse=impulse, share={k: v/8 for k, v in impulse.items()}, total=8., pitch=turn,
                first=dict(parts=[leading], step=25), at=time)


def data(spec):
    return dict(cell=spec["declaration"]["cell_id"], energy=6., height=.12,
                windows=[window(spec["timing"], i) for i in (120, 600)])


def example(route, specs, *, repeat_count=8):
    rows = [report(s) for s in specs]
    readings = [data(s) for s in specs if s["decisions"] == 480]
    if not route:
        return rows, readings, specs
    pairs = [dict(reference=rows[i+2]["cell"], repeat=rows[i+2+repeat_count]["cell"], grade_equal=True,
                  changed_eligibility=False, first={}) for i in range(repeat_count)]
    boundaries = [("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)]
    details = {}
    for i, r in enumerate(rows):
        event = ("upright", "withdrawal")[i] if i < 2 else "contact_feedback"
        details[r["cell"]] = dict(first={event: 2},
                                  stages={k: dict(at=s, solves=n) for k, s, n in boundaries},
                                  boundaries={k: dict(first_solve=5*s+1) for k, s, n in boundaries})
    return rows, details, readings, pairs, specs


def contact(geom=(0, 3), normal=2.):
    return dict(contacts=[dict(geom=list(geom), world=0, native_index=0,
                               frame=[0., 0., 1., 1., 0., 0., 0., 1., 0.])],
                reactions=[dict(index=0, wrench=[normal, 0., 0., 0., 0., 0.])])


class PlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = trial.design()
        cls.main = trial.schedule(False)
        cls.pilot = trial.schedule(True)

    def setUp(self):
        self.rows, self.readings, self.specs = example(False, deepcopy(self.main))
        self.fixture = example(True, deepcopy(self.pilot))

    def verdict(self):
        a = metric.decide(self.rows, self.readings, self.specs)
        b = reader.verdict(self.rows, self.readings, self.specs)
        self.assertEqual(a, b)
        self.assertFalse(a["recovery_established"] or a["automatic_adoption"] or a["release_authority"])
        return a["arms"]["front"]

    def flip(self, body, sign, arm, key, value):
        i, = [i for i, s in enumerate(self.specs)
              if (s["body"], s["sign"], s["timing"]) == (body, sign, arm)]
        for window_ in self.readings[i]["windows"]:
            window_[key] = deepcopy(value)

    def test_independent_assignments(self):
        self.assertEqual(reader.source_roles(True), self.pilot)
        self.assertEqual(reader.source_roles(False), self.main)
        self.assertEqual(self.design["source"], json.loads(trial.PLAN.read_bytes())["source_parent_commit"])

    def test_panel_size(self):
        for flag, specs, n, m in ((True, self.pilot, 18, 7716), (False, self.main, 32, 15360)):
            self.assertEqual(len({r["declaration"]["cell_id"] for r in specs}), n)
            self.assertEqual(permit.total(flag, trial), (n, m, 5*m))
            self.assertEqual(sum(x["decisions"] for x in specs), m)
            self.assertEqual(sum(s["repeat"] for s in specs), 8 if flag else 0)

    def test_single_controller(self):
        for side in (1, -1):
            profiles = [s["declaration"]["profile"] for s in self.main if s["sign"] == side]
            self.assertEqual(len(profiles), 16)
            for profile in profiles:
                self.assertEqual(profile["phases"], trial.rocking.phases(side, "counter"))

    def test_rotation_and_pairs(self):
        for b in range(4):
            cases = self.main[b*8:(b+1)*8]
            self.assertEqual([x["sign"] for x in cases], [1, -1]*4)
            self.assertEqual([x["timing"] for x in cases[::2]], [trial.PLACEMENTS[(b+i)%4] for i in range(4)])
            self.assertTrue(all(x["body"] == (0, 1, 3, 6)[b] for x in cases))

    def test_unchanged_initial_controls(self):
        with patch.object(trial.original.righting, "ground_clearance", return_value=-.06):
            for s in self.main:
                q = initial({}, s)
                front = s["timing"] in ("front", "both")
                rear = s["timing"] in ("rear", "both")
                self.assertEqual(q[7:11], [1.44, .9]*2 if front else [0.]*4)
                self.assertEqual(q[11:], [-1.44, -.9]*2 if rear else [0.]*4)
                self.assertEqual(q[2], .065)
                self.assertAlmostEqual(q[4], s["sign"]*math.cos(.025))

    def test_misbound_placement(self):
        for prop, value in (("timing", "both"), ("start", "braced_other"), ("sign", True), ("decisions", 479)):
            with self.assertRaises(ValueError):
                initial({}, dict(self.main[0], **{prop: value}))
        trial_case = deepcopy(self.main[0])
        trial_case["declaration"]["cell_id"] = "rocking_old"
        with self.assertRaises(ValueError):
            initial({}, trial_case)

    def test_attempt_binding(self):
        for flag, size in [(True, 18), (False, 32)]:
            attempt = "sdk2-drive-braced-" + ("route-" if flag else "") + "v1"
            self.assertIs(permit.select(attempt), trial)
            self.assertEqual(history.reader_count(attempt), 4)
            claim = dict(route=flag, attempt_id=attempt, world_limit=size)
            batches = [history.assigned(i, size, claim) for i in range(4)]
            self.assertEqual(sorted(sum(batches, [])), list(range(size)))
            for slot, n, doc in [(4, size, claim), (False, size, claim), (1, size-1, claim),
                                 (0, size, dict(claim, route=not flag))]:
                with self.assertRaises(ValueError):
                    history.assigned(slot, n, doc)

    def test_plan_drift(self):
        plan = json.loads(trial.PLAN.read_bytes())
        permit.validate_design(plan)
        for name, value in (("worlds", 31), ("brake", 23), ("reader_parts", 2), ("training_data_authority", True),
                            ("seed", 0), ("maximum_bytes", 2**29), ("route_worlds", 16), ("gates", [])):
            with self.assertRaises(ValueError):
                permit.validate_design(dict(plan, **{name: value}))

    def test_plan_stop_on_source_change(self):
        with patch.object(trial, "DESIGN_SHA", "0"*64), self.assertRaises(ValueError):
            trial.design()
        with self.assertRaises(ValueError):
            trial.schedule(1)

    def test_height_and_pitch_sign(self):
        for angle in (-.4, 0., .2):
            q = [0.]*3 + [math.cos(angle/2), 0., -math.sin(angle/2), 0.] + [0.]*8
            self.assertAlmostEqual(metric.pitch(q), math.degrees(angle))
        for q in [[0.]*14, [float("inf")]*15, [0.]*15]:
            with self.assertRaises(ValueError):
                metric.pitch(q)

    def test_constraint_orientation(self):
        for part, kind in enumerate([None, "torso", "other", "front", "other", "front", "other", "rear", "other", "rear"]):
            if part:
                self.assertEqual(list(metric.support(contact((0, part)))), [(kind, 2.)])
                self.assertEqual(list(metric.support(contact((part, 0), -2.))), [(kind, 2.)])
        self.assertEqual(list(metric.support(contact((0, 1), -1.))), [])
        self.assertEqual(list(metric.support(contact(normal=0.))), [])

    def test_wrong_contacts(self):
        for pair in ((-1, 0), (0, 0), (1, 3), (0, 10), (0, True)):
            with self.assertRaises(ValueError):
                list(metric.support(contact(pair)))
        for k, v in (("world", 1), ("native_index", 1), ("frame", [0.]*8)):
            doc = contact()
            doc["contacts"][0][k] = v
            with self.assertRaises(ValueError):
                list(metric.support(doc))
        with self.assertRaises(ValueError):
            list(metric.support(contact(normal=float("nan"))))
        with self.assertRaises(ValueError):
            list(metric.support(dict(contact(), reactions=[])))

    def test_pilot_delivery(self):
        out = metric.coverage(*self.fixture)
        self.assertTrue(out["complete"])
        self.assertEqual(out["counts"]["feedback"], 16)

    def test_pilot_guard(self):
        rows, notes, *_ = self.fixture
        notes[rows[1]["cell"]]["first"].clear()
        with self.assertRaises(ValueError):
            metric.coverage(*self.fixture)

    def test_feedback_by_placement(self):
        rows, notes, _, _, specs = self.fixture
        for row, role in zip(rows, specs, strict=True):
            if role["timing"] == "front":
                notes[row["cell"]]["first"].clear()
        with self.assertRaises(ValueError):
            metric.coverage(*self.fixture)

    def test_pilot_handoff(self):
        rows, notes, *_ = self.fixture
        notes[rows[5]["cell"]]["boundaries"]["brake"]["first_solve"] += 1
        with self.assertRaises(ValueError):
            metric.coverage(*self.fixture)

    def test_rejected_repeat(self):
        self.fixture[3][-1]["first"] = dict(qpos=1102)
        with self.assertRaises(ValueError):
            metric.coverage(*self.fixture)

    def test_changed_repeat_load(self):
        self.fixture[2][-2]["energy"] += .01
        with self.assertRaises(ValueError):
            metric.coverage(*self.fixture)

    def test_both_ends_retained(self):
        self.assertEqual(self.verdict()["pairs"], [0, 1, 3, 6])
        result = metric.decide(self.rows, self.readings, self.specs)
        self.assertTrue(all(a["priority"] for a in result["arms"].values()))

    def test_no_turn(self):
        for body in trial.BODIES:
            self.flip(body, 1, "front", "pitch", 1.)
        arm = self.verdict()
        self.assertFalse(arm["priority"])
        self.assertEqual(arm["pairs"], [])
        self.assertTrue(arm["cases"][0]["load"])

    def test_boundaries_withhold(self):
        for i, body in enumerate(trial.BODIES):
            self.flip(body, -1, "front", "pitch", [5., 5.000000005, 4.999999999, 5.000001][i])
        arm = self.verdict()
        self.assertEqual(arm["pairs"], [6])
        self.assertEqual(sum(x["boundary"] for x in arm["cases"]), 3)

    def test_two_bodies_required(self):
        for body in [0, 3]:
            self.flip(body, 1, "both", "pitch", 7.)
        self.assertTrue(self.verdict()["priority"])
        self.flip(6, -1, "neutral", "pitch", 5.)
        self.assertFalse(self.verdict()["priority"])

    def test_load_lost_despite_turn(self):
        for body in trial.BODIES:
            self.flip(body, -1, "front", "first", dict(step=25, parts=["front", "torso"]))
        arm = self.verdict()
        self.assertFalse(arm["pairs"])
        self.assertTrue(all(v["moved"] for v in arm["cases"]))

    def test_zero_load_is_not_success(self):
        for body in trial.BODIES:
            for k in ("impulse", "share"):
                self.flip(body, 1, "rear", k, dict.fromkeys(metric.GROUPS, 0.))
            self.flip(body, 1, "rear", "total", 0.)
            self.flip(body, 1, "rear", "first", None)
        self.assertEqual(self.verdict()["pairs"], [])

    def test_share_tie(self):
        table = {x: window(x, 120) for x in metric.NAMES}
        table["neutral"]["share"].update(front=.75-1e-10, torso=.25+1e-10)
        self.assertFalse(metric.score("front", table)["load"])

    def test_crossing_anywhere(self):
        self.rows[-1]["crossings"] = 1
        arm = self.verdict()
        self.assertEqual(len(arm["pairs"]), 4)
        self.assertFalse(arm["priority"])

    def test_correction_veto(self):
        self.rows[0]["nonconvergence"] = 1
        self.assertFalse(self.verdict()["priority"])

    def test_lose_one_stand(self):
        self.rows[0].update(eligible=True, terminal=300, longest=300)
        result = self.verdict()
        self.assertEqual(result["stand_losses"], [[0, 1]])
        self.assertFalse(result["priority"])

    def test_lost_neutral_peak(self):
        self.rows[0]["peak"] += 5.
        self.assertTrue(self.verdict()["priority"])
        self.rows[1]["peak"] += 5.
        self.assertEqual(self.verdict()["lost_peaks"], [0])
        self.assertFalse(self.verdict()["priority"])

    def test_short_dwell(self):
        self.rows[0].update(eligible=True, terminal=299, longest=1200)
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_crossed_order(self):
        self.readings[1], self.readings[2] = self.readings[2], self.readings[1]
        for grade in (metric.decide, reader.verdict):
            with self.assertRaises(ValueError):
                grade(self.rows, self.readings, self.specs)

    def test_missing_sign(self):
        with self.assertRaises(ValueError):
            metric.decide(self.rows[:-1], self.readings[:-1], self.specs[:-1])

    def test_nonfinite_evidence(self):
        self.readings[0]["windows"][0]["pitch"] = float("nan")
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_no_future_support(self):
        self.readings[0]["windows"][0]["first"]["step"] = 121
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_missing_first(self):
        self.readings[0]["windows"][1]["first"] = None
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_changed_share(self):
        self.readings[4]["windows"][0]["share"]["rear"] += .01
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_shrinking_window(self):
        last = self.readings[0]["windows"][1]
        last["impulse"]["torso"] -= .5
        last["total"] -= .5
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)

    def test_missing_clock(self):
        self.readings[1]["windows"][1]["at"] = 599
        with self.assertRaises(ValueError):
            metric.decide(self.rows, self.readings, self.specs)
