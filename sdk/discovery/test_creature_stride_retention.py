"""Keep both horizons, all repeats and every veto in the confirmation decision."""

from copy import deepcopy
import unittest

import check_creature_stride_repeat as independent
import creature_stride_repeat as plan
import creature_stride_retention as score


def role(file):
    n = 10 if "_s1_" in file else 12
    return dict(archive_relative_path=file[:-5] + "-123", file=file, validation_agreement=True, source_commit="a"*40,
                worlds=n, controller_rows_replayed=n*1440, native_samples_verified=n*7200,
                projected_rows=n*1440, projected_samples=n*7200, training_data_authority=False,
                confirmed_gain=False, release_authority=False, physical_acceptance_authority=False)


def example(file, route):
    body = plan.design()["body_identity"]
    bindings, prefix, full, proofs = [], [], [], []
    for r in plan.panel(file)[2]:
        lead = r["index"] is not None
        m = dict(minimum_height_m=.31, maximum_tilt_rad=.36, torso_contact_steps=0,
                 safe_no_actuation_steps=0, ground_contact_steps=850, nonzero_force_steps=950,
                 forward_displacement_m=.60 if lead else .55, lateral_displacement_m=-.02)
        final = dict(m, forward_displacement_m=2.6 if lead else 2.4, lateral_displacement_m=.02)
        p = dict(cell_id=r["cell_id"], checked=list(score.PROBES), changed=[240, 520] if lead else [],
                 start=[.2, -.01], screen_end=[m["forward_displacement_m"], -.02],
                 end=[final["forward_displacement_m"], .02], first_crossing=None, crossed_samples=0, peak_excess=0.)
        bindings.append(dict(body[str(r["body"])], cell_id=r["cell_id"], candidate_id=r["profile_id"]))
        prefix.append(m)
        full.append(final)
        proofs.append(p)
    proof = dict(archive_relative_path=route["archive_relative_path"], source_commit=route["source_commit"],
                 coverage_complete=True, route_worlds=12, receipt_sha256=route["owner_receipt"]["sha256"])
    return dict(role(file), route_prerequisite=proof, episodes=score.measure(file, full, prefix, bindings, proofs))


class Retention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = dict(role(plan.ROUTE), pilot_probes=[{}]*12, coverage={"complete": True},
                         owner_receipt=dict(path="receipt.json", sha256="b"*64))
        cls.reference = [example(file, cls.route) for file in plan.FILES]

    def setUp(self):
        self.pilot = deepcopy(self.route)
        self.items = deepcopy(self.reference)
        self.records = [r for owner in self.items for r in owner["episodes"]]
        self.lead = next(r for r in self.records if r["index"] == 187)
        # validate receives the paired rows before measure removes the repeated cell identity.
        self.prefix = dict(self.lead["screen"], cell_id=self.lead["cell_id"])
        self.controls = [r for r in self.records if r["arm"] == "rise_mid" and
                         (r["body"], r["start"]) == (self.lead["body"], self.lead["start"])]

    def paired(self):
        return score.compare(self.lead, self.controls)

    def outcome(self):
        return independent.verified_repeats(self.pilot, self.items, "a"*40)

    def test_complete_both_readers(self):
        result = self.outcome()
        self.assertEqual(result["survivors"], [187, 2, 109])
        self.assertEqual([r["passes"] for r in result["programs"]], [12]*3)
        self.assertFalse(any(result[k] for k in ("release_authority", "transfer_established",
                                                 "training_data_authority", "automatic_adoption")))

    def test_no_missing_owner(self):
        self.items.pop()
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_reordered_owner(self):
        self.items.reverse()
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_no_wrong_route(self):
        self.items[3]["route_prerequisite"]["receipt_sha256"] = "d"*64
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_pilot_not_scored(self):
        self.pilot["episodes"] = []
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_no_partial_read(self):
        self.items[7]["projected_samples"] -= 1
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_no_disputed_role(self):
        self.items[0]["validation_agreement"] = False
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_duplicate_control(self):
        self.controls[-1] = self.controls[0]
        with self.assertRaises(ValueError):
            self.paired()

    def test_wrong_sign(self):
        self.controls[0]["start"] ^= 1
        with self.assertRaises(ValueError):
            self.paired()

    def test_short_screen_tie(self):
        self.controls[4]["screen"]["window"]["displacement"] = self.lead["screen"]["window"]["displacement"]
        result = self.paired()
        self.assertEqual(result["screen"]["reasons"], ["no_gain"])
        self.assertGreater(result["full"]["margin"], 0.)
        self.assertFalse(result["passed"])

    def test_late_tie(self):
        self.controls[5]["window"]["displacement"] = self.lead["window"]["displacement"]
        result = self.paired()
        self.assertFalse(result["passed"])
        self.assertEqual(result["full"], dict(reasons=["no_gain"], margin=0.))

    def test_bad_reference(self):
        self.controls[1]["window"]["safe"] = False
        self.assertEqual(self.paired()["full"], dict(reasons=["reference_veto"], margin=None))

    def test_late_veto(self):
        self.lead["proof"].update(first_crossing=2601, crossed_samples=1, peak_excess=1.e-10)
        self.lead["window"].update(safe=False, tracking=None, joint=True)
        result = self.outcome()
        self.assertEqual(result["survivors"], [2, 109])
        self.assertEqual(result["programs"][0]["passes"], 11)
        self.assertEqual(self.paired()["full"]["reasons"], ["joint"])
        self.assertEqual(self.paired()["screen"]["reasons"], [])

    def test_no_late_command(self):
        self.lead["proof"]["changed"] = [240]
        self.lead["window"]["delivered"] = False
        self.assertEqual(self.outcome()["survivors"], [2, 109])
        self.assertEqual(self.paired()["full"]["reasons"], ["no_delivery"])

    def test_safety_overrides_travel(self):
        self.lead["metrics"]["torso_contact_steps"] = 1
        self.lead.update(failure_codes=["torso_contact"], eligible=False, velocity_error_m_s=None)
        self.lead["window"].update(tracking=None, safe=False)
        self.assertEqual(self.paired()["full"]["reasons"], ["torso_contact"])
        self.assertEqual(self.outcome()["survivors"], [2, 109])

    def test_short_crossing_boundary(self):
        self.lead["proof"].update(first_crossing=2600, crossed_samples=2, peak_excess=.001)
        for value in (self.lead, self.lead["screen"]):
            value["window"].update(safe=False, tracking=None, joint=True)
        self.assertEqual(self.outcome()["programs"][0]["passes"], 11)
        self.assertEqual(self.paired()["screen"]["reasons"], ["joint"])

    def test_no_progress(self):
        self.lead["window"]["moving"] = False
        self.assertEqual(self.paired()["full"]["reasons"], ["no_progress"])

    def test_changed_metrics(self):
        self.lead["metrics"]["forward_displacement_m"] += .01
        with self.assertRaises(AssertionError):
            self.outcome()

    def test_wrong_probe_order(self):
        score.validate(self.lead, self.prefix, self.lead["proof"])
        with self.assertRaises(ValueError):
            score.validate(self.lead, dict(self.prefix, cell_id=self.controls[0]["cell_id"]), self.lead["proof"])
        self.lead["proof"]["checked"].reverse()
        with self.assertRaises(ValueError):
            score.validate(self.lead, self.prefix, self.lead["proof"])

    def test_missing_commands(self):
        for change in ([True], [180], [181, 181], [519, 321], [1440]):
            with self.assertRaises(ValueError):
                score.validate(self.lead, self.prefix, dict(self.lead["proof"], changed=change))

    def test_wrong_clock(self):
        for step in (0, True, 7201):
            with self.assertRaises(ValueError):
                score.validate(self.lead, self.prefix, dict(self.lead["proof"], first_crossing=step,
                                                                   crossed_samples=1, peak_excess=.05))

    def test_invalid_prefix(self):
        self.lead["screen"]["metrics"]["nonzero_force_steps"] += 1
        with self.assertRaises(ValueError):
            score.validate(self.lead, self.prefix, self.lead["proof"])

    def test_no_nearer_control_pick(self):
        self.controls[0]["window"]["displacement"] += .1
        self.controls[4]["window"]["displacement"] += .4
        self.assertLess(self.paired()["full"]["margin"], 0.)

    def test_clock_endpoints(self):
        for key in ("start", "screen_end", "end"):
            with self.assertRaises(ValueError):
                score.validate(self.lead, self.prefix, dict(self.lead["proof"], **{key: [float("nan"), 0.]}))
