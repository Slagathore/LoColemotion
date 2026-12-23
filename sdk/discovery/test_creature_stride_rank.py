"""Unselected synthetic controls. All starts take part even in an empty ranking."""
import copy
import unittest

import check_creature_stride_sweep as reader
import creature_stride_rank as rank
import creature_stride_sweep as sweep


def example(file):
    identities = sweep.design()["body_identity"]
    bindings, metrics, proofs = [], [], []
    for r in sweep.panel(file)[2]:
        m = dict(minimum_height_m=.31, maximum_tilt_rad=.36, torso_contact_steps=0,
                 safe_no_actuation_steps=0, ground_contact_steps=850, nonzero_force_steps=950,
                 forward_displacement_m=.55, lateral_displacement_m=-.02)
        b = dict(identities[str(r["body"])], cell_id=r["cell_id"], candidate_id=r["profile_id"])
        # Give the first five alternatives identical favorable travel. Others tie the six controls.
        lead = r["index"] is not None and r["index"] < 5
        p = dict(cell_id=r["cell_id"], checked=list(reader.READ), changed=[240] if r["index"] is not None else [],
                 start=[.2 if lead else .3, -.01], end=[.55, -.02], first_crossing=None,
                 crossed_samples=0, peak_excess=0.)
        bindings.append(b)
        metrics.append(m)
        proofs.append(p)
    return rank.measure(file, metrics, bindings, proofs)


class Ranking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = {f: example(f) for f in sweep.FILES}

    def setUp(self):
        self.values = copy.deepcopy(self.reference)
        self.names = list(self.values)
        self.first = self.values[self.names[0]]

    def grade(self):
        p = rank.summarize(self.values)
        q = reader.outcome([dict(file=f, episodes=self.values[f]) for f in self.names])
        self.assertEqual(p, q)
        self.assertFalse(p["confirmed_gain"] or p["training_data_authority"] or p["automatic_adoption"]
                         or p["release_authority"])
        return p

    def candidate(self, i=0, start=0):
        return next(r for r in self.values[self.names[start]] if r["index"] == i)

    def modify(self, row, **changes):
        row["proof"].update(changes)
        row["window"] = rank.assess_window(row, row["proof"])

    def test_ranking_and_tie(self):
        value = self.grade()
        self.assertEqual(value["ranking"], [0, 1, 2, 3, 4])
        self.assertEqual(value["leads"], [0, 1, 2])
        self.assertEqual(value["failure_counts"], {"no_gain": 211})
        self.assertEqual(len(value["variants"]), 216)
        self.assertEqual(sum(r["matching_eligibility"] for r in value["control_agreement"]), 24)

    def test_smallest_gain_first(self):
        for j in range(4):
            self.modify(self.candidate(4, j), start=[.18, -.01])
        self.modify(self.candidate(1, 0), start=[-.1, -.01])
        self.modify(self.candidate(1, 3), start=[.21, -.01])
        self.assertEqual(self.grade()["ranking"], [4, 0, 2, 3, 1])

    def test_mean_gain_second(self):
        self.modify(self.candidate(4), start=[.1, -.01])
        self.assertEqual(self.grade()["ranking"], [4, 0, 1, 2, 3])

    def test_all_six_controls(self):
        control = next(r for r in self.first if r["arm"] == "rise_low" and r["group"] == 4)
        self.modify(control, start=[.18, -.01])
        self.assertEqual(self.grade()["leads"], [])

    def test_matching_opening_only(self):
        control = next(r for r in self.first if r["arm"] == "rise_mid")
        self.modify(control, start=[.1, -.01])
        self.assertEqual(self.grade()["leads"], [0, 1, 2])

    def test_fall_excluded(self):
        target = self.candidate()
        target["metrics"]["maximum_tilt_rad"] = .600001
        target.update(eligible=False, velocity_error_m_s=None, failure_codes=["tilt"])
        self.modify(target)
        value = self.grade()
        self.assertEqual(value["leads"], [1, 2, 3])
        self.assertIsNone(value["variants"][0]["score"])
        self.assertEqual(value["variants"][0]["reasons"], ["tilt"])

    def test_reference_failure(self):
        row = next(r for r in self.first if r["arm"] == "rise_low")
        row["metrics"]["torso_contact_steps"] = 1
        row.update(eligible=False, velocity_error_m_s=None, failure_codes=["torso_contact"])
        self.modify(row)
        value = self.grade()
        self.assertEqual(value["ranking"], [])
        self.assertEqual(value["failure_counts"]["reference_veto"], 108)

    def test_single_joint_excess(self):
        self.modify(self.candidate(), first_crossing=2600, crossed_samples=1, peak_excess=1.e-10)
        result = self.grade()
        self.assertEqual(result["variants"][0]["reasons"], ["joint"])
        self.assertFalse(0 in result["leads"])

    def test_reference_joint_excess(self):
        row = next(r for r in self.first if r["arm"] == "rise_low")
        self.modify(row, first_crossing=1, crossed_samples=2, peak_excess=.01)
        self.assertEqual(self.grade()["leads"], [])

    def test_changed_command_does_not_count(self):
        self.modify(self.candidate(), changed=[])
        self.assertEqual(self.grade()["variants"][0]["reasons"], ["no_delivery"])

    def test_no_progress(self):
        self.modify(self.candidate(), start=[.55, -.01])
        self.assertEqual(self.grade()["variants"][0]["reasons"], ["no_gain", "no_progress"])

    def test_overshoot_separate(self):
        self.modify(self.candidate(), start=[.01, -.01])
        self.assertGreater(self.candidate()["window"]["excess"], 0.)
        self.assertIsNotNone(self.candidate()["window"]["tracking"])

    def test_probes_changed(self):
        for changes in (dict(checked=list(reader.READ)[1:]), dict(changed=[180]), dict(changed=[193, 193]),
                        dict(changed=[220]), dict(cell_id="other"), dict(checked=[False])):
            with self.assertRaises(ValueError):
                row = self.candidate()
                rank.assess_window(row, dict(row["proof"], **changes))

    def test_wrong_bounds(self):
        for x in (dict(crossed_samples=-1), dict(first_crossing=True), dict(peak_excess=.01),
                  dict(crossed_samples=2, first_crossing=2600, peak_excess=.1), dict(end=[0., 0.]),
                  dict(start=[float("nan"), .5]), dict(start=[0.])):
            row = self.candidate()
            with self.assertRaises(ValueError):
                rank.assess_window(row, dict(row["proof"], **x))

    def test_missing_owner(self):
        del self.values[self.names[-1]]
        with self.assertRaises(ValueError):
            rank.summarize(self.values)

    def test_missing_start(self):
        self.first.pop()
        with self.assertRaises(ValueError):
            rank.summarize(self.values)

    def test_crossed_role(self):
        self.first[1], self.first[2] = self.first[2], self.first[1]
        with self.assertRaises(ValueError):
            rank.summarize(self.values)

    def test_false_eligible(self):
        self.candidate()["eligible"] = False
        with self.assertRaises(ValueError):
            rank.summarize(self.values)

    def test_unbound_body(self):
        self.candidate()["body_shape_sha256"] = "sha256:" + "a"*64
        with self.assertRaises(ValueError):
            rank.summarize(self.values)

    def test_false_speed_gain(self):
        self.candidate()["window"]["displacement"] += .1
        items = [dict(file=f, episodes=self.values[f]) for f in self.names]
        with self.assertRaises(ValueError):
            rank.summarize(self.values)
        with self.assertRaises(AssertionError):
            reader.outcome(items)
