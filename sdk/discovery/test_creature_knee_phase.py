"""Exercise the full controller and the pulse handback before a world can run."""

import copy
import unittest
from unittest.mock import patch

import creature_knee_phase as s
import creature_native as native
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
        self.assertEqual([x["profile"]["id"] for x in self.route[-2:]], ["later_plus", "later_plus"])
        self.assertEqual([x["profile"]["pulse"]["polarity"] for x in self.route[6:]], [-1, 1, -1, -1, 1, 1])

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
            ("start", 12),
            ("start", False),
            ("start", 0.0),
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
        cells = self.route[6:]
        b = self.get(s.Batch, cells)
        single = [self.get(s.Cell, c) for c in cells]
        prev = [[0.0] * 8 for c in cells]
        reached = set()
        for step in range(74):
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
                    goal = p["ordered_coefficients"][k] * base[k]["combined_canonical_target_velocity_rad_s"]
                    if p["pulse"]["start"] <= step < p["pulse"]["stop"] and k in active:
                        goal = p["pulse"]["polarity"] * 0.25
                    self.assertEqual(values2[k]["canonical_velocity_delta_rad_s"], goal)
                    x = v["applied_correction_rad_s"]
                    self.assertLessEqual(abs(x), 0.25)
                    if z["resolution"]["fallback_reason"] == "none":
                        self.assertLessEqual(abs(prev[i][k] - x), 0.020000000001)
                        if step == 40 and k in active and x == goal:
                            reached.add(i)
                    prev[i][k] = x
        self.assertEqual(reached, set(range(6)))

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
            name=q["arm"]
            positive=name=="later_minus"
            start=12 if name.startswith("later_") else 0
            direction=-1 if name.endswith("_minus") else 1
            clocks={}
            if name in s.PROFILES[3:]:
                opposite=name.split("_")[0]+("_plus" if direction<0 else "_minus")
                peer=("immediate" if start else "later")+name[name.index("_"):]
                for ref in ("fixed27","repeat",opposite,peer):
                    first=61 if start and ref!=peer else 1
                    clocks[ref]=dict(motor=7,direction=-direction if start and ref==peer else direction,
                                     prepared=first+1,state=first,other=first+5,control=first,
                                     force=first,feet=first+2,target=first)
            ok = positive or not q["condition"] or q["body"] == 19
            self.rows.append(
                dict(
                    q,
                    eligible=ok,
                    failure_codes=[] if ok else ["tilt"],
                    steps=1440,
                    decisions=288,
                    delivered=True,
                    first_differences=clocks, first_miss=None if ok else dict(step=700,code="tilt"),
                    offsets=[.02,.03] if positive else [.04,.05],
                    timed_tilt=[.10,.14] if positive else [.20,.25],
                    maximum_tilt_rad=0.5 if ok else 0.66,
                    early=dict(tilt=0.1 if positive else 0.2, peak=0.31 if positive else 0.45),
                )
            )

    def entry(self, arm):
        return next(r for r in self.rows if r["arm"] == arm and r["body"] == 2 and r["condition"])

    def grade(self):
        return s.grade(self.rows)["profiles"]["later_minus"]

    def test_panel(self):
        for route in (True, False):
            doc = native.declaration(native.HERE / (s.ROUTE if route else s.MAIN))
            scope = doc["ledger_scope"]
            self.assertEqual(scope["question_class"], "development" if route else "finite decision")
            self.assertEqual(len(doc["cells"]), 12 if route else 84)
            scope["question_class"] = "finite decision" if route else "development"
            with self.assertRaises(ValueError):
                s.validate(doc)
        self.assertEqual(len({x["cell_id"] for x in self.rows}), 84)
        self.assertEqual(len({(x["body"], x["condition"], x["arm"]) for x in self.rows}), 42)

    def test_repeat_slot(self):
        for route in (True, False):
            v, w, k = s.panel(route)
            self.assertEqual(v[0]["profile"], v[4]["profile"])
            self.assertEqual((w[0], k[0]["condition"]), (w[4], k[4]["condition"]))

    def test_priority(self):
        a = self.grade()
        self.assertTrue(a["phase_priority"] and a["early_signal"])
        self.assertEqual(a["gains"], [2, 4])

    def test_no_carry(self):
        a = s.grade(self.rows)
        self.assertFalse(a["adoption"] or a["selection_benefit"] or a["confirmed_gain"])

    def test_either_start(self):
        self.entry("later_minus").update(eligible=False, failure_codes=["tilt"], maximum_tilt_rad=0.68)
        self.assertEqual(self.grade()["gains"], [4])

    def test_control_flip(self):
        self.entry("repeat").update(eligible=True, failure_codes=[], maximum_tilt_rad=0.48)
        self.assertFalse(self.grade()["phase_priority"])

    def test_regression(self):
        v = next(r for r in self.rows if r["arm"] == "later_minus" and r["body"] == 19)
        v.update(eligible=False, failure_codes=["tilt"], maximum_tilt_rad=0.68)
        self.assertFalse(self.grade()["phase_priority"])

    def test_margin(self):
        self.entry("repeat")["early"]["tilt"] = 0.15
        self.assertFalse(self.grade()["early_signal"])

    def test_opposite(self):
        self.entry("later_plus")["early"]["peak"] = 0.29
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

    def test_site_screen(self):
        self.assertTrue(self.grade()["mechanism"])
        for reference in ("fixed27", "repeat"):
            clock = self.entry("later_minus")["first_differences"][reference]
            with patch.dict(clock, prepared=1):
                self.assertFalse(self.grade()["mechanism"])
            with patch.dict(clock, target=6):
                self.assertFalse(self.grade()["mechanism"])
            with patch.dict(clock, motor=0), self.assertRaises(ValueError):
                self.grade()
            with patch.dict(clock, state=0), self.assertRaises(ValueError):
                self.grade()

    def test_response_delivery(self):
        self.entry("later_minus")["delivered"] = False
        self.assertFalse(self.grade()["mechanism"])
        self.assertTrue(self.grade()["screen_priority"])
        self.assertFalse(self.grade()["phase_priority"])

    def test_both_times(self):
        self.assertTrue(self.grade()["timing_priority"])
        self.entry("later_minus")["timed_tilt"][1]=.26
        self.assertFalse(self.grade()["timing_priority"])

    def test_off_bank_control(self):
        self.entry("later_minus")["first_differences"]["repeat"]["other"]=61
        self.assertFalse(self.grade()["phase_priority"])

    def test_preserve_missing_geometry(self):
        self.entry("immediate_minus")["offsets"][0]=None
        item=self.grade()
        self.assertFalse(item["timing_priority"])
        self.assertIsNone(item["timing"][0]["samples"][0]["offset_reduction_m"])

    def test_equal_to_spread(self):
        self.entry("fixed27")["timed_tilt"][0]=.30
        self.entry("repeat")["timed_tilt"][0]=.45
        self.assertFalse(self.grade()["timing_priority"])

    def test_earlier_failure(self):
        self.entry("later_minus").update(eligible=False,failure_codes=["tilt"],first_miss=dict(step=631))
        self.assertFalse(self.grade()["timing_priority"])

    def test_shifted_after_change(self):
        self.entry("later_minus")["first_differences"]["fixed27"]["prepared"]=41
        self.assertFalse(self.grade()["timing_priority"])

    def test_wrong_temporal_sign(self):
        self.entry("later_minus")["first_differences"]["immediate_minus"]["direction"]=-1
        self.assertTrue(self.grade()["mechanism"])
        self.assertFalse(self.grade()["phase_priority"])

    def test_already_served(self):
        for r in self.rows:
            if r["arm"]=="immediate_minus":
                r.update(eligible=True,failure_codes=[],first_miss=None,maximum_tilt_rad=.5)
        score=self.grade()
        self.assertEqual(score["screened_before"],[2,4])
        self.assertFalse(score["phase_gains"])
        self.assertFalse(score["phase_priority"])
        self.assertEqual(len(s.grade(self.rows)["requires_confirmation"]),4)

    def test_immediate_loss(self):
        for r in self.rows:
            if r["arm"]=="immediate_plus" and r["body"]==4:
                r.update(eligible=True,failure_codes=[],first_miss=None,maximum_tilt_rad=.5)
            if r["arm"]=="later_minus" and r["body"]==4 and r["condition"]:
                r.update(eligible=False,failure_codes=["tilt"],first_miss=dict(step=720),maximum_tilt_rad=.75)
        score=self.grade()
        self.assertEqual(score["immediate_losses"],[[4,1]])
        self.assertEqual(score["phase_gains"],[2])
        self.assertFalse(score["phase_priority"])

    def test_swaps_block_priority_but_retain_gain(self):
        self.entry("repeat").update(eligible=True,failure_codes=[],first_miss=None,maximum_tilt_rad=.5)
        self.assertFalse(self.grade()["timing_priority"])
        self.assertEqual(self.grade()["gains"],[2,4])
        self.assertEqual(len(s.grade(self.rows)["requires_confirmation"]),2)

    def test_omit_signed_rival(self):
        self.entry("later_minus")["first_differences"].pop("later_plus")
        with self.assertRaises(ValueError):
            self.grade()

    def test_nan_offset(self):
        self.entry("later_minus")["offsets"][1]=float("nan")
        with self.assertRaises(ValueError):
            self.grade()

    def test_omit_coverage(self):
        c=s.read(s.ROUTE)
        c["coverage"].pop()
        with self.assertRaises(ValueError):
            s.validate(c)

    def test_sites(self):
        self.assertEqual(s.CHANNELS, {"immediate":[7],"later":[7]})
        self.assertEqual(
            s.PROFILES[3:], tuple(name + "_" + sign for name in s.CHANNELS for sign in ("minus", "plus"))
        )
        cases = s.panel(False)[0]
        for row in cases:
            p = row["profile"]
            if "pulse" in p:
                self.assertEqual(p["ordered_coefficients"], cases[0]["profile"]["ordered_coefficients"])
                self.assertEqual(p["pulse"]["stop"]-p["pulse"]["start"], 60)
                with self.assertRaises(ValueError):
                    s.parent.candidate(p)

    def test_exact_source(self):
        for route in (False, True):
            obj = s.declaration(route)
            self.assertEqual(len(obj["cells"]), 12 if route else 84)
            self.assertEqual(obj["outer_steps"], 74 if route else 288)
            for field, change in (
                ("admission", {}),
                ("first_stance", {}),
                ("knee_phase", {}),
                ("predecessor", {}),
                ("post_worker", {}),
                ("naconmax", 1),
            ):
                with self.assertRaises(ValueError):
                    s.validate(dict(obj, **{field: change}))


if __name__ == "__main__":
    unittest.main()
