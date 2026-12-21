"""Finite approach, confirmation, delivery and refusal controls."""

import copy
import unittest
from unittest.mock import patch

import creature_comparison as comparisons
import creature_loaded_reach as m
import creature_native as native


class ReachControls(unittest.TestCase):
    def setUp(self):
        self.doc = m.pool.read(m.HERE / m.ROUTE)

    def test_population(self):
        counts = []
        for role in m.ROLES:
            doc = m.pool.read(m.HERE / m.file(role))
            m.validate(doc)
            self.assertIs(comparisons.lane(doc), m)
            exp = native.declaration(native.HERE / m.file(role))
            self.assertTrue(m.prior.spread.contact.enabled(exp))
            counts.append(len(exp["cells"]))
            self.assertEqual(exp["outer_steps"], 74 if role == "route" else 1440)
            self.assertEqual(exp["seed"], 1061339)
            expected = m.prior.population("route")["profiles"]
            expected[1] = m.approach_profile()
            self.assertEqual(exp["righting_spec"]["profiles"], expected)
        self.assertEqual(counts, [8, 24, 24, 24, 24])

    def test_runtime_dispatch(self):
        # Exercise the same two type lookups as preflight and the replay reader.
        for role in m.ROLES:
            with self.subTest(role=role):
                contract = native.declaration(native.HERE / m.file(role))
                batch, cell = native.controller_types(contract)
                self.assertIs(batch, m.Batch)
                self.assertIs(cell, m.Cell)
                self.assertIs(batch.Controller, cell)

    def test_nomination(self):
        design = m.design()
        self.assertEqual(design["stages"], [0])
        self.assertEqual(design["sequence"], list(m.ROLES[1:]))
        self.assertEqual(len(set(m.dependencies())), len(set(m.parent.dependencies())) + 10)
        self.assertFalse(design["challenge_execution_authority"])
        self.assertFalse(design["release_authority"])

    def test_unchanged(self):
        for key, changed in (("seed", 1061257), ("study", "loaded_repeat_v1"), ("outer_steps", 73),
                             ("capture_mode", "reduced"), ("training_data_authority", True),
                             ("maximum_worlds_per_batch", 5), ("admission", {"width": 2})):
            with self.assertRaises(ValueError):
                m.validate(dict(self.doc, **{key: changed}))

    def test_invalid_angles(self):
        for role, angle in [("route", -2.1), ("reference_inward", m.ANGLES[3]),
                            ("prepared_inward", 0.), ("other", 1.45)]:
            with self.assertRaises(ValueError):
                m.parameters(role, angle)

    def test_same_starts(self):
        for role in m.ROLES[1:]:
            placement, direction = role.split("_")
            for theta, _, _ in m.starts(role):
                self.assertEqual(m.parameters(role, theta), m.parent.parameters(role, theta))

    def test_missing_route(self):
        with self.assertRaises(ValueError):
            m.coverage(None, self.doc, dict(ok=False))

    def test_projection(self):
        self.doc.update(m.prior.righting.expand(self.doc["righting_spec"]))
        self.assertTrue(m.validates_capture(self.doc))
        self.doc["naconmax"] = len(self.doc["cells"]) * 64
        self.assertTrue(m.validates_capture(self.doc))
        for i in range(0, 8, 4):
            self.assertTrue(m.validates_capture(native.batch_contract(self.doc, list(range(i, i + 4)))))

    def test_mixed_projection(self):
        self.doc.update(m.prior.righting.expand(self.doc["righting_spec"]))
        for group in ([0, 1], [1, 2, 3, 4], [0, 3, 2, 1], [0, 1, 2, 7]):
            with self.assertRaises(ValueError):
                m.validates_capture(native.batch_contract(self.doc, group))
        self.doc["cells"][1]["profile"]["position_gain_s_inv"] = 5.0
        with self.assertRaises(ValueError):
            m.validates_capture(native.batch_contract(self.doc, [0, 1, 2, 3]))

    def test_reaction_binding(self):
        with self.assertRaises(ValueError):
            m.prior.spread.contact.enabled(dict(self.doc, study="retired"))
        self.doc["loaded_reactions"]["controller_input"] = True
        with self.assertRaises(ValueError):
            m.validates_capture(self.doc)

    def test_schedule(self):
        self.assertIsNone(comparisons.schedule(self.doc))
        self.assertTrue(m.pool.check_contract(self.doc))
        for key, value in [("serial_reference", False), ("width", 3), ("protocol_sha256", "x")]:
            with self.assertRaises(ValueError):
                m.pool.check_contract(
                    dict(self.doc, post_worker=dict(self.doc["post_worker"], **{key: value}))
                )

    def test_pose_and_direction(self):
        for role in m.ROLES:
            for angle, name, inward in m.starts(role):
                pose, rate = m.parameters(role, angle)
                self.assertEqual(
                    pose, m.placement.pose(("positive_" if angle > 0 else "negative_") + name, angle)
                )
                self.assertEqual(abs(rate), 0.25)
                self.assertEqual(angle * rate < 0, inward)


    @staticmethod
    def values():
        out = {}
        for role in m.ROLES[1:]:
            rows = out[role] = []
            for b in range(3):
                for i, (theta, name, _) in enumerate(m.starts(role)):
                    pose, rate = m.parameters(role, theta)
                    for p in range(4):
                        signal = p == 3 and b < 2 and name == "prepared"
                        reached = name == "reference" and p == 1 and b < 2
                        rows.append(dict(
                            approach=dict(samples=360, longest=5 if reached else 0,
                                          first_five=360 if reached else None,
                                          closest=dict(error=.05 if reached else .051, step=360)),
                            seek_release=72 if p == 1 else None,
                            body_index=b, condition_index=0, start_index=i, candidate_index=p,
                            decisions=1440, steps=7200, reactions=7200, roll_rad=theta, pose=pose,
                            roll_rate_rad_s=rate, release=72 if p >= 2 else None,
                            brake_steps=12 if p == 3 else 0, eligible=signal, violations=0,
                            terminal=300 if signal else 299, early=dict(complete_clean=signal, crossing=None, foot=1),
                            divergences={str(k): {"ctrl": 1, "state": 1} for k in range(p)},
                        ))
        return out

    def test_positive(self):
        result = m.grade(self.values())
        self.assertEqual(len(result["comparisons"]), 56)
        self.assertEqual(result["terminal_eligible"], 8)
        self.assertTrue(result["terminal_confirmed"])
        self.assertTrue(result["approach"]["priority"])
        self.assertEqual(result["approach"]["count"], 8)
        self.assertTrue(result["previous_brake_veto_retained"])
        self.assertFalse(result["recovery_established"])

    def test_no_replacement(self):
        for mode in ("missing", "extra", "duplicate", "other_rate", "reordered"):
            rows = self.values()
            sample = rows["reference_inward"]
            if mode == "missing":
                del rows["prepared_inward"]
            if mode == "extra":
                rows["another"] = list(sample)
            if mode == "duplicate":
                sample[0] = copy.deepcopy(sample[1])
            if mode == "other_rate":
                sample[0]["roll_rate_rad_s"] *= -1
            if mode == "reordered":
                sample.reverse()
            with self.assertRaises(ValueError):
                m.grade(rows)

    def test_clock(self):
        for k in ("steps", "reactions", "decisions", "terminal", "condition_index"):
            data = self.values()
            data["prepared_outward"][0][k] = -1
            with self.assertRaises(ValueError):
                m.grade(data)

    def test_missed_sign(self):
        doc = self.values()
        doc["prepared_outward"][7].update(eligible=False, terminal=299)
        self.assertFalse(m.grade(doc)["terminal_confirmed"])

    def test_new_crossing(self):
        doc = self.values()
        row = doc["prepared_inward"][19]
        row["violations"] = 1
        row["early"]["crossing"] = 7200
        self.assertFalse(m.grade(doc)["terminal_confirmed"])

    def test_lost_hold(self):
        doc = self.values()
        doc["prepared_inward"][18].update(eligible=True, terminal=300)
        self.assertFalse(m.grade(doc)["terminal_confirmed"])

    def test_wrong_precedence(self):
        doc = self.values()
        doc["prepared_inward"][11]["divergences"]["2"] = dict(ctrl=2, state=1)
        self.assertFalse(m.grade(doc)["terminal_confirmed"])

    def test_short_brake(self):
        doc = self.values()
        doc["prepared_inward"][11].update(brake_steps=11, release=11)
        self.assertFalse(m.grade(doc)["terminal_confirmed"])

    def test_no_short_credit(self):
        doc = self.values()
        doc["reference_outward"][0].update(steps=370, reactions=370, decisions=74)
        with self.assertRaises(ValueError):
            m.grade(doc)

    def test_authority(self):
        for k, v in m.grade(self.values()).items():
            if k.endswith("authority"):
                self.assertIs(v, False)

    def test_only_unprepared(self):
        doc = self.values()
        for arm, rows in doc.items():
            for row in rows:
                if arm.startswith("reference"):
                    row["approach"].update(first_five=None, longest=0, closest=dict(step=1, error=.08))
                else:
                    row["approach"].update(first_five=5, longest=15, closest=dict(step=1, error=0.))
        self.assertEqual(m.grade(doc)["approach"]["count"], 0)

    def test_window_denominator(self):
        for k, v in (("samples", 359), ("longest", 361), ("longest", 4),
                     ("first_five", 4), ("first_five", 361), ("first_five", None),
                     ("closest", dict(step=0, error=.05)), ("closest", dict(step=5, error=float("nan")))):
            doc = self.values()
            doc["reference_outward"][1]["approach"][k] = v
            with self.assertRaises(ValueError):
                m.grade(doc)

    def test_one_failed_sign(self):
        doc = self.values()
        doc["reference_inward"][1]["approach"].update(first_five=None, longest=4)
        result = m.grade(doc)
        self.assertTrue(result["terminal_confirmed"])
        self.assertFalse(result["approach"]["priority"])

    def test_control_hit(self):
        for other in (0, 2, 3):
            doc = self.values()
            for role in ("reference_outward", "reference_inward"):
                for i in (other, other + 4):
                    doc[role][i]["approach"].update(first_five=5, longest=5, closest=dict(step=2, error=0.))
            self.assertFalse(m.grade(doc)["approach"]["priority"])

    def test_control_terminal_loss(self):
        for other in (0, 2, 3):
            doc = self.values()
            doc["reference_inward"][other].update(eligible=True, terminal=300)
            self.assertFalse(m.grade(doc)["approach"]["priority"])

    def test_approach_target_late(self):
        for i in (1, 2, 3):
            doc = self.values()
            doc["reference_inward"][i]["divergences"][str(int(i > 1))] = dict(ctrl=7, state=1)
            self.assertFalse(m.grade(doc)["approach"]["priority"])

    def test_approach_unsafe_elsewhere(self):
        doc = self.values()
        doc["reference_inward"][17]["violations"] = 1
        doc["reference_inward"][17]["early"]["crossing"] = 7200
        self.assertFalse(m.grade(doc)["approach"]["priority"])

    def test_geometry(self):
        for angle in (1.45, -1.45):
            for sign in (1., -1.):
                q = dict(x=sign * m.math.sin(angle / 2), y=0., z=0., w=sign * m.math.cos(angle / 2))
                key = m.signed_choice(q)
                desired = m.approach_profile()[key]
                for r, goal in zip(desired, m.goal(angle), strict=True):
                    self.assertAlmostEqual(r * 1.6, goal)

    def test_unusable_orientation(self):
        for q in ({}, dict(x=.7, y=0., z=0., w=.7), dict(x=0., y=0., z=0., w=1.),
                  dict(x=float("nan"), y=0., z=0., w=1.), dict(x=True, y=0., z=0., w=0.)):
            with self.assertRaises(ValueError):
                m.signed_choice(q)

    @staticmethod
    def minimal():
        view = object.__new__(m.Cell)
        view.candidate = m.approach_profile()
        view.step_index = 0
        view.previous = [0.] * 8
        return view

    def test_planning_is_not_commit(self):
        view = self.minimal()
        obs = dict(state=dict(base_pose_world=dict(orientation_xyzw=dict(x=.8, y=0., z=0., w=.6))))
        expected = copy.deepcopy(view.__dict__)
        with patch.object(m.righting.RightingController, "plan", return_value=dict(
            resolution=dict(phase="rock"), native_targets=[0.] * 8,
        )):
            row = view.plan(obs)
        self.assertEqual(view.__dict__, expected)
        view.commit(row)
        self.assertEqual(view.approach_side, "pose_a")
        self.assertFalse(view.neutral)
        self.assertEqual(view.step_index, 1)

    def test_reentry(self):
        view = self.minimal()
        view.approach_side, view.step_index = "pose_b", 2
        view.neutral = True
        for side, neutral in (("pose_a", True), ("pose_b", False), ("unknown", True), ("pose_b", 1)):
            with self.assertRaises(ValueError):
                view.commit(dict(resolution=dict(approach_side=side, approach_neutral=neutral)))
            self.assertEqual(view.step_index, 2)

    def test_early_and_deadline(self):
        for i, phase in ((4, "upright_stance"), (72, "rock"), (73, "rock")):
            view = self.minimal()
            view.approach_side, view.step_index = "pose_a", i
            res = dict(phase=phase, ordered_commands=[dict(target_position_rad=0.) for _ in range(8)])
            with patch.object(m.righting.RightingController, "plan",
                              return_value=dict(resolution=res, native_targets=[0.] * 8)):
                row = view.plan({})
            self.assertTrue(row["resolution"]["approach_neutral"])
            view.commit(row)
            self.assertTrue(view.neutral)
