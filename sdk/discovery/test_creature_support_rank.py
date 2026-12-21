"""Every rejected or unselected variant remains in the denominator."""
import copy
import math
import os
from pathlib import Path
import unittest

import creature_batch as compiler
import creature_support_rank as rank
import creature_support_sweep as sweep


def table(good=None):
    passing = set() if good is None else set(good)
    metrics = dict(minimum_height_m=.35, maximum_tilt_rad=.61, torso_contact_steps=0,
                   safe_no_actuation_steps=0, ground_contact_steps=15, nonzero_force_steps=5,
                   forward_displacement_m=.48, lateral_displacement_m=0.)
    result = {}
    for file in sweep.FILES:
        bindings, rows = [], []
        expected = sweep.read(sweep.PLAN)["body_identity"]
        for item in sweep.panel(file)[2]:
            b, start = item["body"], item["start"]
            reference = item["arm"] != "candidate"
            cell = item["arm"] if reference else item["index"]
            row = dict(metrics)
            if (b, start, cell) in passing:
                row["maximum_tilt_rad"] = .6
            bindings.append(dict(cell_id=item["cell_id"], candidate_id=item["profile_id"],
                                 **expected[str(b)]))
            rows.append(row)
        result[file] = rank.episodes(file, rows, bindings)
    return result


def both(b, *choices):
    return {(b, t, k) for k in choices for t in (0, 1)}


class Rank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.empty = table()
        cls.all = table(both(2, 2, 7, 9) | both(4, 11, 9, 21))

    def test_keep_every_failure(self):
        summary = rank.summarize(self.empty)
        self.assertEqual(summary["screened"], 1008)
        self.assertEqual(summary["failure_counts"], {"tilt": 1008})
        self.assertFalse(summary["leads"])
        for body in summary["bodies"].values():
            self.assertEqual(len(body["references"]), 36)
            self.assertEqual(len(body["candidates"]), 216)
            self.assertTrue(all(v["mean_error_m_s"] is None for v in body["candidates"]))

    def test_real_compiler_to_both_readers(self):
        import check_creature_support_sweep as independent
        core_path = Path(os.environ["QUADRUPED_TEST_CORE"])
        core = compiler.bridge.LocomotionCore(core_path)
        completed = []
        for file in (sweep.ROUTE, *sweep.FILES):
            cells, _, metadata = sweep.panel(file)
            bindings = []
            for cell in cells:
                raw = compiler.compile_creature(core, cell["descriptor"], cell["motor_effectiveness"])
                self.assertEqual(raw["binding"]["world_build_count"], 0)
                bindings.append(dict(raw["binding"], cell_id=cell["cell_id"], candidate_id=cell["profile"]["id"]))
            rank.rehearse(file, bindings)
            independent.verify_bindings(bindings, metadata)
            if file != sweep.ROUTE:
                metrics = [v["metrics"] for v in self.all[file]]
                rows = rank.episodes(file, metrics, bindings)
                self.assertEqual(rows, self.all[file])
                completed.append(dict(file=file, episodes=rows, validation_agreement=True, confirmed_gain=False))
        self.assertEqual(independent.verified_ranking(completed)["leads"], [2, 7, 9, 11])

    def test_no_aliases_of_compiler_digests(self):
        import check_creature_support_sweep as independent
        first = next(iter(sweep.FILES))
        records = sweep.panel(first)[2]
        rows = [dict(x, candidate_id=x["profile_id"]) for x in self.empty[first]]
        for key in ("descriptor_sha256", "body_shape_sha256"):
            v = rows[0][key]
            for bad in (v[7:], v.upper(), v + "0", v + "\n", v[:-1], v.replace("sha256", "sha512"),
                        "sha256:" + "g"*64, None, 0, False, b"", {}, []):
                with self.subTest(field=key, value=bad):
                    forged = [dict(rows[0], **{key: bad}), *rows[1:]]
                    with self.assertRaises(ValueError):
                        rank.validate_bindings(forged, records)
                    with self.assertRaises(AssertionError):
                        independent.verify_bindings(forged, records)

    def test_crossed_body_throughout(self):
        import check_creature_support_sweep as independent
        roles = copy.deepcopy(self.all)
        crossed = {b: independent.expected_digests(6 - b) for b in (2, 4)}
        for group in roles.values():
            for row in group:
                row.update(crossed[row["body"]])
        with self.assertRaises(ValueError):
            rank.summarize(roles)
        with self.assertRaises(AssertionError):
            independent.outcome([dict(file=f, episodes=group, validation_agreement=True, confirmed_gain=False)
                                 for f, group in roles.items()])

    def test_preflight_and_cell_order(self):
        file = list(sweep.FILES)[1]
        rows = [dict(x, candidate_id=x["profile_id"]) for x in self.empty[file]]
        for candidate in (rows[:-1], rows + rows[:1], rows[::-1],
                          [*rows[:-1], dict(rows[-1], candidate_id="other")]):
            with self.assertRaises(ValueError):
                rank.rehearse(file, candidate)

    def test_pilot_cannot_be_ranked(self):
        rows = self.empty[next(iter(sweep.FILES))]
        with self.assertRaises(ValueError):
            rank.episodes(sweep.ROUTE, [r["metrics"] for r in rows], rows)

    def test_order_and_ties(self):
        r = rank.summarize(self.all)
        self.assertEqual(r["bodies"]["2"]["ordered_eligible"], [2,7,9])
        self.assertEqual(r["bodies"]["4"]["ordered_eligible"], [9,11,21])
        self.assertEqual(r["leads"], [2,7,9,11])
        self.assertEqual(sum(v["comparisons"] for v in r["control_agreement"]), 36)
        for flag in ("training_data_authority", "physical_acceptance_authority", "confirmed_gain",
                     "automatic_adoption", "equivalence_authority", "release_authority"):
            self.assertFalse(r[flag])

    def test_need_both_signs_on_one_body(self):
        self.assertEqual(rank.summarize(table({(2,1,3),(4,0,3)}))["leads"], [])

    def test_any_passing_reference_prevents_new_pair(self):
        for arm in ("fixed27", "repeat", "baseline", "scheduler"):
            with self.subTest(arm=arm):
                self.assertFalse(rank.summarize(table(both(2, 17, arm)))["leads"])

    def test_disagreement_visible(self):
        out = rank.summarize(table({(4,1,"fixed27")}))
        self.assertEqual(sum(v["matching_eligibility"] for v in out["control_agreement"]), 27)

    def test_missing_role(self):
        d = dict(self.empty)
        del d[next(iter(d))]
        with self.assertRaises(ValueError):
            rank.summarize(d)

    def test_missing_start(self):
        d = copy.deepcopy(self.empty)
        next(iter(d.values())).pop()
        with self.assertRaises(ValueError):
            rank.summarize(d)

    def test_drift(self):
        for key, value in (("body", 19), ("eligible", True), ("cell_id", "alias"),
                ("failure_codes", []), ("velocity_error_m_s", 0.), ("profile_id","swap"),
                ("descriptor_sha256","c"*64), ("body_shape_sha256","a"*64), ("seed",1)):
            with self.subTest(key=key):
                d = copy.deepcopy(self.empty)
                next(iter(d.values()))[1][key] = value
                with self.assertRaises(ValueError):
                    rank.summarize(d)

    def test_no_borrowed_cost(self):
        d = copy.deepcopy(self.all)
        row = next(row for rows in d.values() for row in rows if row["eligible"])
        row["velocity_error_m_s"] = .002
        with self.assertRaises(ValueError):
            rank.summarize(d)

    def test_all_vetoes(self):
        d = next(iter(self.empty.values()))
        file = next(iter(self.empty))
        metrics = [x["metrics"] for x in d]
        changes = [("minimum_height_m", .2499, "height"), ("maximum_tilt_rad", .60001, "tilt"),
                   ("torso_contact_steps", 1, "torso_contact"), ("safe_no_actuation_steps", 1, "safe_no_actuation"),
                   ("ground_contact_steps", 0, "no_ground_contact"), ("nonzero_force_steps", 0, "no_actuator_force")]
        for field, value, failure in changes:
            rows = list(metrics)
            rows[0] = dict(metrics[0], maximum_tilt_rad=.6)
            rows[0][field] = value
            item = rank.episodes(file,rows,[dict(x,candidate_id=x["profile_id"]) for x in d])[0]
            self.assertEqual(item["failure_codes"], [failure])
            self.assertIsNone(item["velocity_error_m_s"])

    def test_invalid_metric(self):
        for field, value in (("forward_displacement_m",math.nan), ("lateral_displacement_m",math.inf),
                             ("safe_no_actuation_steps",289), ("nonzero_force_steps",1441)):
            d = copy.deepcopy(self.empty)
            next(iter(d.values()))[0]["metrics"][field] = value
            with self.assertRaises(ValueError):
                rank.summarize(d)
