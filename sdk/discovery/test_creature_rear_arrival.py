"""Causal support correction, load duration, delivery and safety checks, with no world creation."""

import copy
import math
import unittest
from unittest.mock import patch

import creature_rear_arrival as trial
from creature_rear_cue import approaching, measure
import test_creature_batch as fixtures
import test_creature_gait_action as action_tests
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


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = trial.declaration(True)
        cls.main = trial.declaration(False)

    def test_dispatch(self):
        for c in (self.route, self.main):
            trial.validate(c)
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))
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
        for item in ("rear_arrival", "knee_transfer", "knee_reactions"):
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
        self.assertEqual(len(main), 84)
        self.assertEqual(len(trial.panel(True)[2]), 12)
        self.assertEqual({(r["arm"], r["body"], r["condition"], r["start"]) for r in main},
                         {(a, b, p, t) for b in (2,4,19) for p in (0,1) for t in (0,1) for a in trial.PROFILES})

    def test_wrong_phase(self):
        with self.assertRaises(ValueError):
            trial.panel(1)
        with self.assertRaises(ValueError):
            trial.validate(trial.phase.declaration(True))

    def test_missing_pilot_load(self):
        with patch.object(trial.phase.parent, "pulse_coverage", return_value=dict(complete=True)):
            a = dict(native_rows_verified=6480,contact_reactions=dict(samples_verified=6479))
            with self.assertRaises(ValueError):
                trial.coverage(None, self.route, a)


class Approach(unittest.TestCase):
    setUpClass = classmethod(action_tests.GaitChecks.setUpClass.__func__)
    get = action_tests.GaitChecks.get
    observe = action_tests.GaitChecks.observe

    def setUp(self):
        action_tests.GaitChecks.setUp(self)
        self.cells = trial.panel(True)[0]
        self.left = self.cells[8]
        self.d = self.left["descriptor"]
        self.p = self.left["profile"]

    def pose(self, tick=60):
        b = self.get(trial.Batch, [self.left])
        state = self.observe(b, 0)[0]["state"]
        state["semantic_step"] = tick
        for k, x in enumerate(state["ordered_contact_observations"]):
            x["presence"] = x["bears_support"] = k in (0, 3)
        for item in state["ordered_joint_observations"]:
            item["position_rad"] = item["velocity_rad_s"] = 0.
        state["base_pose_world"] = dict(
            position_m=dict(x=0., y=.41+.04*self.d["foot_radius_scale"], z=0.),
            orientation_xyzw=dict(x=0., y=0., z=0., w=1.),
        )
        state["base_twist_world"] = dict(
            linear_velocity_m_s=dict(x=0., y=-.1, z=0.), angular_velocity_rad_s=dict(x=0., y=0., z=0.),
        )
        return state

    def packet(self):
        b = self.get(trial.Batch, [self.left])
        return b.step(self.observe(b, 0))[0]["resolution_request"]["provider_request"]

    def test_limits(self):
        for step in (59, 60, 107, 108):
            for mask in range(16):
                self.assertIs(approaching(step, mask, .02, -.1), step in (60, 107) and mask in (9, 11))

    def test_open_boundary(self):
        for gap, speed in ((0., -.1), (-.01, -.2), (.02000001, -.2), (.01, 0.), (.01, .1)):
            self.assertFalse(approaching(71, 9, gap, speed))

    def test_finite(self):
        for values in ((True, 9, .01, -.1), (61, 17, .01, -.1), (61, 9, math.nan, -.1),
                       (61, True, .01, -.1), (61, 9, .01, -math.inf)):
            with self.assertRaises(ValueError):
                approaching(*values)

    def test_flat(self):
        q = measure(self.d, self.pose())
        self.assertTrue(q["cue"])
        self.assertAlmostEqual(q["gap"], .01)
        self.assertAlmostEqual(q["speed"], -.1)

    def test_body_twist(self):
        state = self.pose()
        state["base_twist_world"]["angular_velocity_rad_s"].update(x=1., z=2.)
        q = measure(self.d, state)
        self.assertAlmostEqual(q["speed"], -.1-.22*self.d["hip_span_scale"])

    def test_clock(self):
        self.assertFalse(measure(self.d, self.pose(108))["cue"])

    def test_wrong_joint(self):
        v = self.pose()
        v["ordered_joint_observations"].reverse()
        with self.assertRaises(ValueError):
            measure(self.d, v)

    def test_missing_site(self):
        v = self.pose()
        v["ordered_contact_observations"].pop()
        with self.assertRaises(ValueError):
            measure(self.d, v)

    def test_contact_contradiction(self):
        v = self.pose()
        v["ordered_contact_observations"][3]["bears_support"] = False
        with self.assertRaises(ValueError):
            measure(self.d, v)

    def test_unusable_input(self):
        v = self.pose()
        v["ordered_joint_observations"][4]["validity"]["position"] = False
        with self.assertRaises(ValueError):
            measure(self.d, v)

    def test_invalid_rotation(self):
        v = self.pose()
        v["base_pose_world"]["orientation_xyzw"]["w"] = .01
        with self.assertRaises(ValueError):
            measure(self.d, v)

    def test_identity(self):
        for k, v in (("id", "cue_plus"), ("id", "miss"), ("factor", None), ("cue", None), ("foo", [])):
            with self.assertRaises(ValueError):
                trial.candidate(dict(self.p, **{k:v}))

    def test_altered_cue(self):
        for k, v in (("first", 59), ("stop", 109), ("clearance_m", .03), ("motor", 7), ("sign", True)):
            with self.assertRaises(ValueError):
                trial.candidate(dict(self.p, cue=dict(self.p["cue"], **{k:v})))

    def test_changed_pulse(self):
        for key, val in (("start", False), ("stop", 59), ("polarity", 1), ("channel", "later")):
            with self.assertRaises(ValueError):
                trial.candidate(dict(self.p, pulse=dict(self.p["pulse"], **{key:val})))

    def test_pulse_cannot_alias(self):
        trial.candidate(self.p)["cue"]["first"] = 0
        self.assertEqual(self.p["cue"]["first"], 60)

    def test_binding(self):
        p = self.packet()
        for k in ("provider_id", "expected_provider_version", "expected_model_sha256", "expected_model_id"):
            with self.assertRaises(ValueError):
                trial.proposal(self.core, dict(p, **{k:"changed"}), self.p)

    def test_stale(self):
        p = self.packet()
        p["command"]["valid_from_step"] += 1
        with self.assertRaises(ValueError):
            trial.proposal(self.core, p, self.p)

    def test_actual_cue_and_release(self):
        for slot, sign in ((8, -1), (9, 1)):
            item = self.cells[slot]
            b = self.get(trial.Batch, [item])
            v = b.step(self.observe(b, 0))[0]
            p = v["resolution_request"]["provider_request"]
            for t, active in ((59, False), (60, True), (107, True), (108, False)):
                p["command"].update(valid_from_step=t, valid_through_step=t)
                p["state"] = self.pose(t)
                got = trial.proposal(self.core, p, item["profile"])["ordered_corrections"]
                expected = p["deterministic_baseline"]["ordered_commands"]
                for i, (word, ref) in enumerate(zip(got, expected, strict=True)):
                    base = self.p["ordered_coefficients"][i] * ref["combined_canonical_target_velocity_rad_s"]
                    if i == 6 and active:
                        base = .25*sign
                    if i == 7 and t < 60:
                        base = -.25
                    self.assertEqual(word["canonical_velocity_delta_rad_s"], base)

    def test_original_controls(self):
        a = self.get(trial.Batch, self.cells[:4])
        b = self.get(trial.parent.Batch, self.cells[:4])
        for i in range(3):
            inputs = self.observe(a, i)
            fixtures.assert_bits(self, a.step(inputs), b.step(inputs))

    def test_scalar_matches_batch(self):
        sub = self.cells[8:]
        group = self.get(trial.Batch, sub)
        singles = [self.get(trial.Cell, item) for item in sub]
        records = [[] for _ in sub]
        for tick in range(62):
            inputs = self.observe(group, tick)
            lines = group.step(inputs)
            fixtures.assert_bits(self, lines, [c.step(z) for c, z in zip(singles, inputs, strict=True)])
            for buf, row, item in zip(records, lines, sub, strict=True):
                buf.append(trial.compare_request(dict(row, outer_step=tick), item["profile"]))
        self.assertTrue(all(len(x) == 62 for x in records))

    def test_no_stale_row(self):
        b = self.get(trial.Batch, [self.left])
        v = b.step(self.observe(b, 0))[0]
        v["outer_step"] = 1
        with self.assertRaises(ValueError):
            trial.compare_request(v, self.p)

    def test_changed_target(self):
        b = self.get(trial.Batch, [self.left])
        v = b.step(self.observe(b, 0))[0]
        v["outer_step"] = 0
        v["resolution_request"]["provider_response"]["ordered_corrections"][6]["canonical_velocity_delta_rad_s"] = .5
        with self.assertRaises(ValueError):
            trial.compare_request(v, self.p)


def edge(motor=6, step=391, sign=-1):
    return dict(motor=motor, direction=sign, target=step, control=step, other=step+5,
                prepared=step+1, force=step, state=step, feet=None)


def event(t):
    return dict(tick=t, active=t in range(78, 85), resolved=True, cue=t in range(78, 85),
                distinct=t==78, cap=False, slew=True, applied=-.1, ordinary=0., actual=-.1)


class Results(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.lookup = {}
        for item in trial.panel(False)[2]:
            a = item["arm"]
            weak = item["body"] != 19 and item["condition"] == 1
            candidate = a == "cue_minus"
            ok = candidate or not weak
            current = dict(
                item, steps=1440, decisions=288, eligible=ok, failure_codes=[] if ok else ["tilt"],
                reaction_samples=1440, maximum_tilt_rad=.45 if ok else .8, early=dict(tilt=.2,peak=.4),
                delivered=True, first_differences={k:edge(7, 1) for k in ("fixed27", "repeat")},
                **score(10 if candidate else 4, 2., None if ok else 600),
            )
            if a in trial.PROFILES[5:]:
                alt = "cue_plus" if candidate else "cue_minus"
                current["hip"] = trial.evidence([event(t) for t in range(288)], 288)
                current["hip_differences"] = {k:edge(sign=-1 if candidate else 1)
                                              for k in ("immediate_minus", "knee_repeat", alt)}
            self.rows.append(current)
            self.lookup[a, item["body"], item["condition"], item["start"]] = current
        self.selected = self.lookup["cue_minus", 2, 1, 0]

    def grade(self):
        return trial.grade(self.rows)["profiles"]["cue_minus"]

    def test_opposed_sign(self):
        self.assertTrue(trial.clock_ok(edge(), 78, -1))
        self.assertFalse(trial.clock_ok(edge(), 78, 1))

    def test_mistiming(self):
        for field in ("target", "control", "other", "prepared", "feet", "force", "state"):
            self.assertFalse(trial.clock_ok(dict(edge(), **{field:390}), 78, -1))
        self.assertFalse(trial.clock_ok(dict(edge(), prepared=391), 78, -1))
        self.assertFalse(trial.clock_ok(dict(edge(), other=391), 78, -1))

    def test_invalid_clock(self):
        for change in (dict(motor=7), dict(target=True), dict(other=1441), dict(other=0), dict(extra=3)):
            with self.assertRaises(ValueError):
                trial.clock_ok(dict(edge(), **change), 78, -1)

    def test_no_cue(self):
        values = [dict(event(t), active=False, cue=False) for t in range(108)]
        trial_result = trial.evidence(values, 108)
        self.assertFalse(trial_result["started"] or trial_result["returned"])
        self.assertIsNone(trial_result["first_tick"])
        self.assertFalse(trial.clock_ok(edge(), None, -1))

    def test_handback(self):
        events = [event(t) for t in range(108)]
        self.assertTrue(trial.evidence(events, 108)["returned"])
        events[-1].update(active=True, cue=True)
        self.assertFalse(trial.evidence(events, 108)["returned"])

    def test_stale_trace(self):
        for i in (0, 59, 108):
            seq = [event(t) for t in range(288)]
            seq[i].update(active=True, cue=True)
            with self.assertRaises(ValueError):
                trial.evidence(seq, 288)
        with self.assertRaises(ValueError):
            trial.evidence([event(0)]*288, 288)

    def test_plateau_does_not_ensure_delivery(self):
        self.selected["hip"]["started"] = False
        self.assertFalse(self.grade()["priority"])

    def test_mixed_cues(self):
        self.lookup["cue_plus", 2, 1, 0]["hip"]["first_tick"] += 1
        self.assertFalse(self.grade()["delivery"])

    def test_positive(self):
        q = self.grade()
        self.assertTrue(q["priority"] and q["mechanism"])
        self.assertEqual(q["gains"], [2, 4])
        self.assertFalse(trial.grade(self.rows)["adoption"])

    def test_protected_loss(self):
        r = self.lookup["cue_minus", 19, 1, 0]
        r.update(eligible=False, failure_codes=["tilt"], first_miss=dict(step=501))
        q = self.grade()
        self.assertFalse(q["priority"] or q["mechanism"])
        self.assertEqual(q["losses"], [[19, 1]])
        self.assertEqual(len(trial.grade(self.rows)["requires_confirmation"]), 2)

    def test_repeat_flip(self):
        for arm in ("repeat", "knee_repeat"):
            r = self.lookup[arm, 19, 0, 0]
            r.update(eligible=False, failure_codes=["tilt"], first_miss=dict(step=501))
            q = self.grade()
            self.assertFalse(q["priority"] or q["mechanism"])
            r.update(eligible=True, failure_codes=[], first_miss=None)

    def test_first_run_only(self):
        self.selected["transfer"]["load_run"] = 4
        self.assertFalse(self.grade()["mechanism"])

    def test_earlier_miss(self):
        self.selected.update(eligible=False, failure_codes=["tilt"], first_miss=dict(step=510))
        q = self.grade()
        self.assertFalse(q["mechanism"])
        self.assertEqual(q["gains"], [4])

    def test_unloaded_contact(self):
        self.selected["transfer"]["clean"] = False
        self.assertFalse(self.grade()["mechanism"])

    def test_repeat_margin(self):
        self.lookup["knee_repeat", 2, 1, 0].update(score(7, 2., 600))
        q = self.grade()
        self.assertFalse(q["mechanism"])
        self.assertEqual(q["transfer"][0]["load_run"], dict(margin=3, spread=3, improves=False))

    def test_no_bonus_for_served_pair(self):
        for a in ("immediate_minus", "knee_repeat"):
            for t in range(2):
                self.lookup[a, 2, 1, t].update(eligible=True, first_miss=None, failure_codes=[])
        self.assertEqual(self.grade()["gains"], [4])

    def test_malformed_load(self):
        for field, value in (("load_run", 11), ("load_run", True), ("load_solves", 241),
                             ("load_solves", 0), ("rear_ns", math.nan), ("rear_ns", 0.)):
            y = self.selected["transfer"]
            original = y[field]
            y[field] = value
            with self.assertRaises(ValueError):
                self.grade()
            y[field] = original

    def test_no_clip(self):
        with self.assertRaises(ValueError):
            trial.grade(self.rows[:-1])
        with self.assertRaises(ValueError):
            trial.grade(self.rows[::-1])

    def test_missing_peer(self):
        self.selected["hip_differences"].pop("cue_plus")
        with self.assertRaises(ValueError):
            self.grade()
