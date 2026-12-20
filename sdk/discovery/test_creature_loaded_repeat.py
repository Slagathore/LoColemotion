"""No-world controls for loaded perturbations, handoffs and paired decisions."""

import copy
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import creature_comparison as comparisons
import creature_loaded_repeat as m
import creature_native as native
import test_creature_righting as shared


class LoadedChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = shared.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.template = shared._fixture(cls.core)["provider_request"]["state"]
        cls.contracts = {k: m.pool.read(m.HERE / m.file(k)) for k in m.ROLES}

    def setUp(self):
        shared.RightingControls.setUp(self)
        self.doc = copy.deepcopy(self.contracts["route"])

    def batch(self):
        cells = m.righting.expand(m.population("route"))["cells"][:4]
        batch = m.Batch(self.core, cells, seed=1061257)
        self.addCleanup(batch.close)
        return batch

    def test_panel(self):
        counts = []
        for role, doc in self.contracts.items():
            m.validate(doc)
            loaded = native.declaration(native.HERE / m.file(role))
            self.assertEqual(loaded["ledger_scope"], doc["ledger_scope"])
            self.assertTrue(m.spread.contact.enabled(doc))
            self.assertIs(comparisons.lane(doc), m)
            expanded = m.righting.expand(doc["righting_spec"])
            counts.append(len(expanded["cells"]))
            self.assertEqual([p["id"] for p in doc["righting_spec"]["profiles"]], m.rule()["programs"])
        self.assertEqual(counts, [16] + [48] * 4 + [24] * 4)
        self.assertEqual(
            sum(n * d["outer_steps"] for n, d in zip(counts, self.contracts.values(), strict=True)), 153632
        )

    def test_unchanged_controls(self):
        for role in m.ROLES:
            self.assertEqual(m.population(role)["profiles"][:3], m.spread.population(False)["profiles"])
        self.assertFalse(self.doc["training_data_authority"])

    def test_changed_scope(self):
        for field, value in [
            ("seed", 1061256),
            ("loaded_role", m.ROLES[1]),
            ("maximum_worlds_per_batch", 3),
            ("outer_steps", 73),
            ("admission", {"width": 1}),
            ("righting_selection", {}),
            ("predecessor", {}),
            ("contact_reactions", {}),
            ("post_worker", {}),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                m.validate(dict(self.doc, **{field: value}))

    def test_projection(self):
        self.doc.update(m.righting.expand(self.doc["righting_spec"]))
        self.assertTrue(m.validates_capture(self.doc))
        self.doc["naconmax"] = len(self.doc["cells"]) * 64
        self.assertTrue(m.validates_capture(self.doc))
        for i in range(0, 16, 4):
            self.assertTrue(m.validates_capture(native.batch_contract(self.doc, list(range(i, i + 4)))))

    def test_mixed_projection(self):
        self.doc.update(m.righting.expand(self.doc["righting_spec"]))
        for group in ([0, 1], [1, 2, 3, 4], [0, 3, 2, 1], [0, 1, 2, 7]):
            with self.assertRaises(ValueError):
                m.validates_capture(native.batch_contract(self.doc, group))
        self.doc["cells"][1]["profile"]["position_gain_s_inv"] = 5.0
        with self.assertRaises(ValueError):
            m.validates_capture(native.batch_contract(self.doc, [0, 1, 2, 3]))

    def test_reaction_binding(self):
        with self.assertRaises(ValueError):
            m.spread.contact.enabled(dict(self.doc, study="retired"))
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

    def test_invalid_pose(self):
        for role, angle in [("route", -1.45), ("route", 0.0), (m.ROLES[-1], m.ANGLES[3]), ("?", 2.1)]:
            with self.assertRaises(ValueError):
                m.parameters(role, angle)

    def test_setup(self):
        with patch.object(m.righting, "ground_clearance", return_value=-0.14):
            for role in m.ROLES:
                angles = [item[0] for item in m.starts(role)]
                c = dict(loaded_role=role, initial_roll_angles_rad=angles)
                q, v = m.initial_arrays([{} for _ in angles], c)
                for i, a in enumerate(angles):
                    pose, rate = m.parameters(role, a)
                    np.testing.assert_array_equal(q[i, 7:], np.asarray(pose, dtype=np.float32))
                    self.assertAlmostEqual(q[i, 2], 0.145)
                    self.assertEqual(v[i].tolist(), [0.0] * 3 + [rate] + [0.0] * 10)

    def test_prefix(self):
        b = self.batch()
        for i in range(13):
            rows = b.step(shared.RightingControls.observations(self, b, i))
            v = rows[3]
            self.assertEqual(v["resolution"]["brief_brake"], i < 12)
            if i < 12:
                self.assertEqual(v["native_targets"], rows[0]["native_targets"])
                self.assertEqual(
                    v["resolution"]["ordered_commands"], rows[0]["resolution"]["ordered_commands"]
                )
            else:
                self.assertTrue(any(v["native_targets"]))
                self.assertTrue(all(abs(x) <= 0.1 for x in v["native_targets"]))
                self.assertEqual(v["resolution"]["previous_canonical_velocities_rad_s"], [0.0] * 8)

    def test_no_periodic_restart(self):
        b = self.batch()
        scalar = m.Cell(self.core, m.righting.expand(m.population("route"))["cells"][3], seed=1061257)
        self.addCleanup(scalar.close)
        for i in range(146):
            obs = shared.RightingControls.observations(self, b, i)
            rows = b.step(obs)
            self.assertEqual(rows[3], scalar.step(obs[3]))
            for k in [2, 3]:
                res = rows[k]["resolution"]
                self.assertEqual(res["spread_release"], i >= 72)
                targets = [v["target_position_rad"] for v in res["ordered_commands"]]
                expect = m.spread.START if (k == 2 or i >= 12) and i < 72 else [0.0] * 8
                np.testing.assert_allclose(targets, expect, atol=1e-12)
        self.assertEqual(b.controllers[3].candidate, m.population("route")["profiles"][3])

    def test_priority_upright(self):
        for first in (0, 5, 12, 48, 71):
            b = self.batch()
            for i in range(first + 3):
                obs = shared.RightingControls.observations(self, b, i, inverted=(i != first))
                res = b.step(obs)[3]["resolution"]
                self.assertEqual(res["spread_release"], i >= first)
                self.assertEqual(res["brief_brake"], i < min(first, 12))

    def test_atomic(self):
        b = self.batch()
        obs = shared.RightingControls.observations(self, b, 0, inverted=False)
        obs[-1]["cell_id"] = "crossed"
        with self.assertRaises(ValueError):
            b.step(obs)
        self.assertTrue(
            all(v.step_index == 0 and not v.released and not any(v.previous) for v in b.controllers)
        )

    def test_route_refusal(self):
        with self.assertRaises(ValueError):
            m.coverage(Path("."), self.doc, dict(ok=True, synthetic=False, gpu_worlds=15))

    def rows(self):
        data = {}
        for role in m.ROLES[1:]:
            steps = 1440 if role.startswith("long_") else 74
            rows = data[role] = []
            for b in range(3):
                for s, (theta, kind, _) in enumerate(m.starts(role)):
                    pose, rate = m.parameters(role, theta)
                    for p in range(4):
                        clean = b < 2 and kind == "prepared" and (p == 3 or p == 2 and abs(theta) == 1.45)
                        success = steps == 1440 and ((p == 2 and b == 1) or (p == 3 and kind == "prepared"))
                        rows.append(
                            dict(
                                body_index=b,
                                condition_index=0,
                                start_index=s,
                                candidate_index=p,
                                pose=pose,
                                roll_rad=theta,
                                roll_rate_rad_s=rate,
                                decisions=steps,
                                steps=5 * steps,
                                reactions=5 * steps,
                                eligible=success,
                                violations=0,
                                terminal=300 if success else 299,
                                release=72 if p >= 2 else None,
                                brake_steps=12 if p == 3 else 0,
                                divergences={str(r): {"ctrl": 1, "state": 1} for r in range(p)},
                                early=dict(complete_clean=clean, foot=20, crossing=None),
                            )
                        )
        return data

    def result(self, rows, stage=2, before=("prepared", 2), after=("prepared", 3), terminal=True):
        results = m.grade(rows)["comparisons"]
        found = [
            r
            for r in results
            if (r["angle_index"], tuple(r["before"]), tuple(r["after"]), r["terminal"])
            == (stage, before, after, terminal)
        ]
        self.assertEqual(len(found), 1)
        return found[0]

    def test_four_perturbations(self):
        rows = self.rows()
        got = m.grade(rows)
        self.assertEqual(len(got["comparisons"]), 104)
        self.assertTrue(got["repeated_hold"])
        self.assertTrue(self.result(rows)["priority"])
        self.assertEqual(self.result(rows)["body_changes"], [1, 0, 1])
        self.assertTrue(self.result(rows, 0, ("reference", 2), ("prepared", 2), False)["priority"])
        self.assertTrue(self.result(rows, 3, terminal=False)["priority"])
        self.assertFalse(any(q["terminal"] and q["angle_index"] != 2 for q in got["comparisons"]))

    def test_loss_of_one_sign(self):
        rows = self.rows()
        rows["long_prepared_inward"][3].update(terminal=299, eligible=False)
        self.assertFalse(self.result(rows)["priority"])
        rows["long_prepared_inward"][10].update(terminal=299, eligible=False)
        self.assertFalse(m.grade(rows)["repeated_hold"])

    def test_joint_crossing(self):
        rows = self.rows()
        x = rows["long_prepared_outward"][3]
        x.update(eligible=False, violations=1)
        x["early"]["crossing"] = 50
        self.assertFalse(self.result(rows)["priority"])
        r = self.result(rows, terminal=False)
        self.assertFalse(r["priority"])
        self.assertEqual((r["early_trial_crossings"], r["new_crossings"]), (0, 1))
        x["early"].update(crossing=49, complete_clean=False)
        self.assertEqual(self.result(rows, terminal=False)["early_trial_crossings"], 1)

    def test_individual_loss_veto(self):
        rows = self.rows()
        a = rows["long_prepared_inward"]
        a[10].update(eligible=False, terminal=299)
        a[15].update(eligible=False, terminal=299)
        r = self.result(rows)
        self.assertEqual(r["body_changes"], [1, 0, 1])
        self.assertEqual(r["lost_terminal_starts"], 1)
        self.assertFalse(r["priority"])
        self.assertFalse(self.result(rows, terminal=False)["priority"])

    def test_shortened_brake(self):
        rows = self.rows()
        rows["early_reference_outward"][11].update(release=7, brake_steps=7)
        self.assertFalse(self.result(rows, 3, terminal=False)["priority"])
        self.assertTrue(self.result(rows, 1, terminal=False)["priority"])

    def test_mixed_directions(self):
        rows = self.rows()
        case = next(
            r
            for r in rows["early_prepared_outward"]
            if r["body_index"] == 0 and r["candidate_index"] == 3 and r["roll_rad"] == -m.ANGLES[1]
        )
        self.assertLess(case["roll_rate_rad_s"], 0)
        case["early"]["complete_clean"] = False
        self.assertEqual(self.result(rows, 1, terminal=False)["body_changes"], [0, 1, 0])
        self.assertFalse(self.result(rows, 1, terminal=False)["priority"])

    def test_incomplete_panel(self):
        rows = self.rows()
        rows[m.ROLES[1]].pop()
        with self.assertRaises(ValueError):
            m.grade(rows)
        del rows[m.ROLES[1]]
        with self.assertRaises(ValueError):
            m.grade(rows)

    def test_delivery_precedes_state(self):
        rows = self.rows()
        sample = rows["long_prepared_inward"][3]
        sample["divergences"]["2"] = {"state": 2, "ctrl": 6}
        self.assertFalse(self.result(rows)["priority"])
        self.assertEqual(self.result(rows)["target_first"].count(False), 1)
        sample["divergences"]["2"] = {}
        self.assertFalse(self.result(rows)["priority"])
        sample["divergences"]["2"] = {"ctrl": 0}
        with self.assertRaises(ValueError):
            m.grade(rows)

    def test_wrong_fields(self):
        for key, value in (
            ("steps", 7199),
            ("decisions", 1439),
            ("roll_rate_rad_s", 0.0),
            ("pose", []),
            ("violations", True),
            ("eligible", True),
            ("candidate_index", 1),
            ("release", 3),
        ):
            rows = self.rows()
            rows["long_reference_inward"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.grade(rows)

    def test_crossed_cohort(self):
        rows = self.rows()
        a, b = m.ROLES[1:3]
        rows[a], rows[b] = rows[b], rows[a]
        with self.assertRaises(ValueError):
            m.grade(rows)


if __name__ == "__main__":
    unittest.main()
