"""Prospective full-duration checks, including both decision directions."""

import copy
import unittest

import creature_comparison as comparisons
import creature_loaded_hold as m
import creature_native as native


class HoldControls(unittest.TestCase):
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
            self.assertEqual(exp["seed"], 1061273)
            self.assertEqual(exp["righting_spec"]["profiles"], m.prior.population("route")["profiles"])
        self.assertEqual(counts, [16, 24, 48, 48, 24])

    def test_runtime_dispatch(self):
        # Exercise the same two type lookups as preflight and the replay reader.
        for role in m.ROLES:
            with self.subTest(role=role):
                contract = native.declaration(native.HERE / m.file(role))
                batch, cell = native.controller_types(contract)
                self.assertIs(batch, m.prior.Batch)
                self.assertIs(cell, m.prior.Cell)
                self.assertIs(batch.Controller, cell)

    def test_nomination(self):
        design = m.design()
        self.assertEqual(design["stages"], [0, 3])
        self.assertEqual(design["sequence"], list(m.ROLES[1:]))
        self.assertEqual(len(set(m.dependencies())), len(set(m.prior.dependencies())) + 10)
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
                # Both near-inverted starts came from the historical mixed short panel.
                parent = "reference" if abs(theta) > 3 else placement
                self.assertEqual(m.parameters(role, theta), m.prior.parameters(f"early_{parent}_{direction}", theta))

    def test_missing_route(self):
        with self.assertRaises(ValueError):
            m.coverage(None, self.doc, dict(ok=False))

    def test_projection(self):
        self.doc.update(m.prior.righting.expand(self.doc["righting_spec"]))
        self.assertTrue(m.validates_capture(self.doc))
        self.doc["naconmax"] = len(self.doc["cells"]) * 64
        self.assertTrue(m.validates_capture(self.doc))
        for i in range(0, 16, 4):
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
                        signal = p == (2 if abs(theta) < 2 else 3) and b < 2 and name == "prepared"
                        rows.append(dict(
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
        self.assertEqual(len(result["comparisons"]), 76)
        self.assertEqual(result["terminal_eligible"], 16)
        self.assertTrue(all(q["loading_confirmed"] and q["terminal_confirmed"] for q in result["decisions"]))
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
        doc["prepared_outward"][6]["early"]["complete_clean"] = False
        result = m.grade(doc)["decisions"]
        self.assertFalse(result[0]["loading_confirmed"])
        self.assertTrue(result[0]["terminal_confirmed"])
        self.assertTrue(result[1]["loading_confirmed"])

    def test_new_crossing(self):
        for i, changed in [(0, 34), (1, 43)]:
            doc = self.values()
            row = doc["prepared_inward"][changed]
            row["violations"] = 1
            row["early"]["crossing"] = 7200
            value = m.grade(doc)["decisions"][i]
            self.assertFalse(value["loading_confirmed"] or value["terminal_confirmed"])
            self.assertFalse(value["safety"])

    def test_lost_hold(self):
        for i, group, offset in [(0, "reference_inward", 18), (1, "prepared_inward", 42)]:
            doc = self.values()
            doc[group][offset].update(eligible=True, terminal=300)
            value = m.grade(doc)["decisions"][i]
            self.assertFalse(value["loading_confirmed"] or value["terminal_confirmed"])

    def test_wrong_precedence(self):
        doc = self.values()
        doc["prepared_inward"][11]["divergences"]["2"] = dict(ctrl=2, state=1)
        value = m.grade(doc)["decisions"][1]
        self.assertFalse(value["loading_confirmed"] or value["terminal_confirmed"])

    def test_short_brake(self):
        doc = self.values()
        doc["prepared_inward"][11].update(brake_steps=11, release=11)
        value = m.grade(doc)["decisions"][1]
        self.assertFalse(value["loading_confirmed"] or value["terminal_confirmed"])

    def test_no_short_credit(self):
        doc = self.values()
        doc["reference_outward"][0].update(steps=370, reactions=370, decisions=74)
        with self.assertRaises(ValueError):
            m.grade(doc)

    def test_authority(self):
        for k, v in m.grade(self.values()).items():
            if k.endswith("authority"):
                self.assertIs(v, False)
