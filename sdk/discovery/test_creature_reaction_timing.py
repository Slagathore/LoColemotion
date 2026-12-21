"""Finite approach, confirmation, delivery and refusal controls."""

import copy
import numpy as np
from test_creature_contact_reactions import fixture
import unittest
from unittest.mock import patch

import creature_comparison as comparisons
import creature_reaction_timing as m
import creature_native as native


class MomentControls(unittest.TestCase):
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
            self.assertEqual(exp["seed"], 1061347)
            expected = m.prior.population("route")["profiles"]
            self.assertEqual(exp["righting_spec"]["profiles"], expected)
        self.assertEqual(counts, [8] * 5)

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
        self.assertEqual(design["route_worlds"], 8)
        self.assertEqual(design["sequence"], list(m.ROLES[1:]))
        self.assertEqual(len(set(m.dependencies())), len(set(m.parent.dependencies())) + 9)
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
        contracts = [native.declaration(m.HERE / m.file(role)) for role in m.ROLES]
        for c in contracts[1:]:
            for item in ("cells", "initial_roll_angles_rad", "righting_spec", "initial_lateral_velocities_m_s"):
                self.assertTrue(m.pool.same_bits(c[item], contracts[0][item]))
            for angle in (-1.45, 1.45):
                self.assertEqual(m.parameters(c["loaded_role"], angle), m.parent.parameters("prepared_inward", angle))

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
                    pose, m.prior.placement.pose(("positive_" if angle > 0 else "negative_") + name, angle)
                )
                self.assertEqual(abs(rate), 0.25)
                self.assertEqual(angle * rate < 0, inward)


    def test_same_worker_not_same_readback(self):
        for role, method in zip(m.ROLES, ("dual", "original", "direct", "direct", "original"), strict=True):
            c = native.declaration(m.HERE / m.file(role))
            self.assertEqual(m.variant(c), method)
            self.assertIs(m.reactions.Reader.validate, m.reactions.verify)
            self.assertIsNot(m.WorkerReader.validate, m.reactions.verify)

    def test_binding(self):
        for key, change in (("mode", "development_discovery"), ("study", "loaded_hold_v1"),
                            ("loaded_role", "direct_first"), ("campaign_id", "creature_loaded_hold_route_v1")):
            with self.assertRaises(ValueError):
                m.variant(dict(self.doc, **{key: change}))

    def test_cross(self):
        points = np.array([[1., 0., 0.], [0., 1., 0.], [0., 0., 1.], [1., -2., .1],
                           [0., -0., 0.], [-0., 0., -0.], [1e-113, -7., -0.], [1e100, -2.4e20, -1e-110]])
        for a in points:
            for b in points:
                self.assertEqual(m._cross3(a, b).tobytes(), np.cross(a, b).tobytes())

    def test_balance(self):
        for order in (True, False):
            for angle in (0., 1.5, -1.5):
                row, native_row, bind, names = fixture(reverse=order, angle=angle)
                args = (row, native_row, bind, 1, names)
                self.assertEqual(m.words(m.verify(*args)), m.words(m.reactions.verify(*args)))
                self.assertEqual(len(m.words(m.verify(*args))), 496)
                for i in range(6):
                    change = copy.deepcopy(row)
                    change["generalized_constraint_force"][i] += .125
                    with self.assertRaisesRegex(ValueError, "free-root"):
                        m.verify(change, *args[1:])

    def test_refusals(self):
        row, v, bind, names = fixture()
        for name, value in (("step", 2), ("cell", 1), ("sampling_stage", "start"), ("cone", 0),
                            ("constraint_force", [float("inf")] * 128), ("contacts", []),
                            ("constraint_force", [0.] * 125), ("center_of_mass", [float("nan")] * 3)):
            for fn in (m.reactions.verify, m.verify):
                with self.assertRaises(ValueError):
                    fn(dict(row, **{name: value}), v, bind, 1, names)

    @staticmethod
    def reader(method):
        test = object.__new__(m.WorkerReader)
        test.calls = dict(variant=method, reference=0, direct=0, matched_words=0)
        test.method = method
        return test

    def test_call_counts(self):
        row, v, bind, names = fixture()
        args = (row, v, bind, 1, names)
        for key in ("dual", "original", "direct"):
            trial = self.reader(key)
            trial.validate(*args)
            self.assertEqual(trial.calls, dict(variant=key, direct=int(key != "original"),
                             reference=int(key != "direct"), matched_words=62 if key == "dual" else 0))

    def test_signed_zero_difference(self):
        row, v, bind, names = fixture()
        args = (row, v, bind, 1, names)
        result = m.verify(*args)
        values = result["force_by_geom"]
        self.assertEqual(values[0, 0], 0.)
        values[0, 0] = -values[0, 0]
        with patch.object(m, "verify", return_value=result):
            with self.assertRaisesRegex(ValueError, "Pilot validator difference"):
                self.reader("dual").validate(*args)

    def test_nonfinite_words(self):
        row, v, bind, names = fixture()
        result = m.verify(row, v, bind, 1, names)
        for key, change in (("moment_balance_error", float("nan")), ("force_balance_error", float("inf")),
                            ("force_by_geom", np.zeros((9, 3))), ("moment_by_geom", np.zeros((10, 3), "f4"))):
            with self.assertRaises(ValueError):
                m.words(dict(result, **{key: change}))

    def test_account(self):
        c = native.declaration(m.HERE / m.ROUTE)
        result = dict(variant="dual", direct=2960, reference=2960, matched_words=62 * 2960)
        self.assertEqual(m.check_account(c, result, dict(samples_verified=2960)), result)
        for name in result:
            with self.assertRaises(ValueError):
                m.check_account(c, dict(result, **{name: 0}), dict(samples_verified=2960))
        with self.assertRaises(ValueError):
            m.check_account(c, result, dict(samples_verified=2959))

    @staticmethod
    def measures():
        records = []
        for role in m.ROLES[1:]:
            times = [80., 180., 285.] if role.startswith("direct") else [100., 200., 300.]
            records.append(dict(role=role, archive_relative_path="job_" + role, solves=57600, commands=11520,
                                verified=True, **dict(zip(m.STAGES, times, strict=True))))
        return records

    def test_timing_boundary(self):
        self.assertTrue(m.grade(self.measures(), [True] * 6)["lead"])
        for slot in (1, 2):
            for k in m.STAGES:
                rows = self.measures()
                rows[slot][k] = m.math.nextafter(rows[slot][k], float("inf"))
                self.assertFalse(m.grade(rows, [True] * 6)["lead"])

    def test_same_arm_veto(self):
        for i in range(6):
            flags = [True] * 6
            flags[i] = False
            self.assertFalse(m.grade(self.measures(), flags)["lead"])

    def test_order_or_identity_drift(self):
        original = self.measures()
        for rows in (original[::-1], original[1:], original + original[:1],
                     [dict(original[0], archive_relative_path=original[-1]["archive_relative_path"]), *original[1:]]):
            with self.assertRaises(ValueError):
                m.grade(rows, [True] * 6)
        for flags in ([True] * 5, [True] * 7, [1] * 6):
            with self.assertRaises(ValueError):
                m.grade(original, flags)

    def test_missing_or_crossed_times(self):
        for k, v in (("solves", 57599), ("commands", 11519), ("verified", False),
                     (m.STAGES[0], float("nan")), (m.STAGES[1], 80.), (m.STAGES[2], -1.)):
            rows = self.measures()
            rows[0][k] = v
            with self.assertRaises(ValueError):
                m.grade(rows, [True] * 6)
