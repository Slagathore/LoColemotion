"""Exercise the full controller and the pulse handback before a world can run."""

import copy
import unittest
from unittest.mock import patch

import creature_pulse_return as s
import test_creature_gait_action as action_tests
import test_creature_batch as fixtures


class Pulses(unittest.TestCase):
    setUpClass = classmethod(action_tests.GaitChecks.setUpClass.__func__)
    get = action_tests.GaitChecks.get
    observe = action_tests.GaitChecks.observe

    def setUp(self):
        action_tests.GaitChecks.setUp(self)
        self.route = s.panel(True)[0]
        self.profile = self.route[6]["profile"]

    def packet(self):
        batch = self.get(s.Batch, [self.route[6]])
        return batch.step(self.observe(batch, 0))[0]["resolution_request"]["provider_request"]

    def test_both_signs(self):
        self.assertEqual(
            [x["profile"]["id"] for x in self.route[-2:]], ["diagonal_minus_held", "swing_plus_held"]
        )
        self.assertEqual(
            [x["profile"]["pulse"]["polarity"] for x in self.route[6:]], [-1, 1, -1, 1, -1, 1, -1, 1, -1, 1]
        )

    def test_alias(self):
        a = s.candidate(self.profile)
        a["pulse"]["stop"] = 2
        self.assertEqual(self.profile["pulse"]["stop"], 60)

    def test_invalid_fields(self):
        for k, v in [
            ("extra", False),
            ("id", "swing_minus"),
            ("factor", None),
            ("pulse", None),
            ("ordered_coefficients", [0.251] * 8),
        ]:
            with self.assertRaises(ValueError):
                s.candidate(dict(self.profile, **{k: v}))

    def test_unversioned_pulse(self):
        for k, v in [
            ("stop", 61),
            ("stop", 60.0),
            ("polarity", True),
            ("polarity", 1),
            ("channel", "swing"),
        ]:
            with self.assertRaises(ValueError):
                s.candidate(dict(self.profile, pulse=dict(self.profile["pulse"], **{k: v})))

    def test_controls(self):
        a = self.get(s.action.base.CreatureBatch, self.route[:4])
        b = self.get(s.Batch, self.route[:4])
        for step, support in enumerate([True, False, None, True]):
            x = self.observe(a, step, support)
            fixtures.assert_bits(self, a.step(x), b.step(x))

    def test_public_resolver(self):
        cells = self.route[6:14]
        b = self.get(s.Batch, cells)
        single = [self.get(s.Cell, c) for c in cells]
        prev = [[0.0] * 8 for c in cells]
        reached = set()
        for step in range(112):
            obs = self.observe(b, step)
            values = b.step(obs)
            fixtures.assert_bits(self, [q.step(o) for q, o in zip(single, obs, strict=True)], values)
            for i, z in enumerate(values):
                p = cells[i]["profile"]
                active = s.CHANNELS[p["pulse"]["channel"]]
                request = z["resolution_request"]
                values2 = request["provider_response"]["ordered_corrections"]
                base = request["provider_request"]["deterministic_baseline"]["ordered_commands"]
                for k, v in enumerate(z["resolution"]["ordered_commands"]):
                    goal = (
                        p["ordered_coefficients"][k] * base[k]["combined_canonical_target_velocity_rad_s"]
                    )
                    if step < p["pulse"]["stop"] and k in active:
                        goal = p["pulse"]["polarity"] * 0.25
                    self.assertEqual(values2[k]["canonical_velocity_delta_rad_s"], goal)
                    x = v["applied_correction_rad_s"]
                    self.assertLessEqual(abs(x), 0.25)
                    if z["resolution"]["fallback_reason"] == "none":
                        self.assertLessEqual(abs(prev[i][k] - x), 0.020000000001)
                        if step == 40 and k in active and x == goal:
                            reached.add(i)
                    prev[i][k] = x
        self.assertEqual(reached, set(range(8)))

    def test_no_advance(self):
        b = self.get(s.Batch, [self.route[0], self.route[6]])
        before = fixtures.memories(b)
        with patch.object(s, "proposal", side_effect=ValueError("rejected")), self.assertRaises(ValueError):
            b.step(self.observe(b, 0))
        fixtures.assert_bits(self, before, fixtures.memories(b))

    def test_model(self):
        x = self.packet()
        for key in (
            "expected_model_sha256",
            "expected_model_id",
            "expected_training_corpus_id",
            "expected_training_corpus_sha256",
            "provider_id",
            "expected_provider_version",
        ):
            with self.assertRaises(ValueError):
                s.proposal(self.core, dict(x, **{key: "bad"}), self.profile)

    def test_header(self):
        x = self.packet()
        x["provider_memory"]["provider_id"] = "wrong"
        with self.assertRaises(ValueError):
            s.proposal(self.core, x, self.profile)

    def test_clock(self):
        x = self.packet()
        for key, value in (
            ("valid_through_step", 2),
            ("desired_heading_rad", 0.1),
            ("phase_progression_mode", "ungated"),
        ):
            obj = copy.deepcopy(x)
            obj["command"][key] = value
            with self.assertRaises(ValueError):
                s.proposal(self.core, obj, self.profile)

    def test_slew(self):
        x = self.packet()
        x["safety_envelope"]["ordered_actuator_limits"][2]["maximum_slew_per_step_rad_s"] = 0.3
        with self.assertRaises(ValueError):
            s.proposal(self.core, x, self.profile)

    def test_order(self):
        x = self.packet()
        x["deterministic_baseline"]["ordered_commands"].reverse()
        with self.assertRaises(ValueError):
            s.proposal(self.core, x, self.profile)


class Panel(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for q in s.panel(False)[2]:
            positive = q["arm"] == "diagonal_minus"
            ok = positive or not q["condition"] or q["body"] == 19
            self.rows.append(
                dict(
                    q,
                    eligible=ok,
                    failure_codes=[] if ok else ["tilt"],
                    steps=1440,
                    decisions=288,
                    duration=dict(peak=0.29, absence=445, limit=None if ok else 495, delivered=True),
                    maximum_tilt_rad=0.5 if ok else 0.66,
                    early=dict(tilt=0.1 if positive else 0.2, peak=0.31 if positive else 0.45),
                )
            )

    def entry(self, arm):
        return next(r for r in self.rows if r["arm"] == arm and r["body"] == 2 and r["condition"])

    def grade(self):
        return s.grade(self.rows)["profiles"]["diagonal_minus"]

    def test_panel(self):
        self.assertEqual(len({x["cell_id"] for x in self.rows}), 132)
        self.assertEqual(len({(x["body"], x["condition"], x["arm"]) for x in self.rows}), 66)

    def test_repeat_slot(self):
        for route in (True, False):
            v, w, k = s.panel(route)
            self.assertEqual(v[0]["profile"], v[4]["profile"])
            self.assertEqual((w[0], k[0]["condition"]), (w[4], k[4]["condition"]))

    def test_priority(self):
        a = self.grade()
        self.assertTrue(a["priority"] and a["early_signal"])
        self.assertEqual(a["gains"], [2, 4])

    def test_no_carry(self):
        a = s.grade(self.rows)
        self.assertFalse(a["adoption"] or a["selection_benefit"] or a["confirmed_gain"])

    def test_either_start(self):
        self.entry("diagonal_minus")["duration"]["limit"] = 496
        self.entry("diagonal_minus").update(eligible=False, failure_codes=["tilt"], maximum_tilt_rad=0.68)
        self.assertEqual(self.grade()["gains"], [4])

    def test_control_flip(self):
        self.entry("repeat")["duration"]["limit"] = None
        self.entry("repeat").update(eligible=True, failure_codes=[], maximum_tilt_rad=0.48)
        self.assertFalse(self.grade()["priority"])

    def test_regression(self):
        v = next(r for r in self.rows if r["arm"] == "diagonal_minus" and r["body"] == 19)
        v.update(eligible=False, failure_codes=["tilt"], maximum_tilt_rad=0.68)
        self.assertFalse(self.grade()["priority"])

    def test_margin(self):
        self.entry("repeat")["early"]["tilt"] = 0.15
        self.assertFalse(self.grade()["early_signal"])

    def test_opposite(self):
        self.entry("diagonal_plus")["early"]["peak"] = 0.29
        self.assertFalse(self.grade()["early_signal"])

    def test_missing(self):
        with self.assertRaises(ValueError):
            s.grade(self.rows[:-1])

    def test_alias(self):
        self.rows[1] = self.rows[0]
        with self.assertRaises(ValueError):
            self.grade()

    def test_invalid(self):
        self.rows[0]["early"]["peak"] = float("nan")
        with self.assertRaises(ValueError):
            self.grade()

    def winning(self):
        for q in self.rows:
            if q["arm"] == "diagonal_minus" and q["condition"] and q["body"] in (2, 4):
                q.update(eligible=False, failure_codes=["tilt"], maximum_tilt_rad=0.66)
                q["duration"]["limit"] = 495
            if q["arm"] == "diagonal_minus_held":
                q["duration"].update(peak=0.19, absence=491, limit=607 if not q["eligible"] else None)
                q["early"]["tilt"] = 0.1
        return self.rows

    def delayed(self):
        return s.grade(self.rows)["duration"]["diagonal_minus_held"]["signal"]

    def test_extension(self):
        self.winning()
        self.assertTrue(self.delayed())
        self.assertFalse(self.grade()["losses"])

    def test_tie_is_not_later(self):
        self.winning()
        self.entry("diagonal_minus_held")["duration"]["absence"] = 445
        self.assertFalse(self.delayed())

    def test_right_censor(self):
        self.winning()
        self.entry("diagonal_minus_held")["duration"]["absence"] = None
        self.assertTrue(self.delayed())
        self.entry("diagonal_minus")["duration"]["absence"] = None
        self.assertFalse(self.delayed())

    def test_before_switch_difference(self):
        self.winning()
        self.entry("diagonal_minus_held")["early"]["tilt"] = 0.25
        self.assertFalse(self.delayed())

    def test_after_switch_noise(self):
        self.winning()
        self.entry("fixed27")["duration"]["peak"] = 0.40
        self.assertFalse(self.delayed())

    def test_extension_needs_delivery(self):
        self.winning()
        self.entry("diagonal_minus")["duration"]["delivered"] = False
        self.assertFalse(self.delayed())

    def test_missing_limit(self):
        self.entry("diagonal_minus_held")["duration"]["limit"] = None
        with self.assertRaises(ValueError):
            self.delayed()

    def test_unverified_stop(self):
        a = s.panel(True)[0][10]["profile"]
        self.assertEqual(a["pulse"]["stop"], 108)
        for stop in (60, 107, 109, 108.0):
            with self.assertRaises(ValueError):
                s.candidate(dict(a, pulse=dict(a["pulse"], stop=stop)))

    def test_contract(self):
        for file in (s.ROUTE, s.MAIN):
            c = s.read(file)
            self.assertTrue(s.check_schedule(c))
            s.validate(c)
            for field, value in (
                ("outer_steps", 143),
                ("maximum_worlds_per_batch", 5),
                ("mode", "other"),
                ("batch_partition", "single"),
                ("post_worker", dict(c["post_worker"], width=3)),
            ):
                with self.assertRaises(ValueError):
                    s.validate(dict(c, **{field: value}))

    def test_power_or_sign_drift(self):
        c = s.read(s.MAIN)
        c["initial_lateral_velocities_m_s"][0] *= -1
        with self.assertRaises(ValueError):
            s.validate(c)
        c = s.read(s.MAIN)
        c["cells"][0]["motor_effectiveness"][0] = 0.1
        with self.assertRaises(ValueError):
            s.validate(c)

    def test_refuses_bad_role(self):
        c = s.read(s.ROUTE)
        for name in (s.MAIN[:-5], "creature_first_stance_route_v1"):
            with self.assertRaises(ValueError):
                s.check_schedule(dict(c, campaign_id=name))

    def test_old_pulse_clock(self):
        current = s.panel(True)[0]
        earlier = s.parent.panel(True)[0]
        for cell in current[6:10]:
            original = next(v for v in earlier if v["profile"]["id"] == cell["profile"]["id"])
            self.assertEqual(original["profile"], cell["profile"])
            self.assertEqual(
                cell["profile"]["ordered_coefficients"], current[0]["profile"]["ordered_coefficients"]
            )


if __name__ == "__main__":
    unittest.main()
