"""Synthetic breadth panel, independent reconstruction and refusal paths."""

from collections import Counter
from copy import deepcopy
import unittest

from audit_gpu_batch_execution import same_bits
import check_creature_stride_breadth as reader
import creature_capture as capture
import creature_comparison as lanes
import creature_native as native
import creature_stride_breadth as plan
import creature_stride_delivery as delivery
import creature_stride_retention as score


def fixture(file, mutate=None):
    ids = plan.design()["body_identity"]
    inputs, metrics, prefix, proofs = [], [], [], []
    for role in plan.panel(file)[2]:
        candidate = role["arm"] == "candidate"
        s = dict(minimum_height_m=.33, maximum_tilt_rad=.25, torso_contact_steps=0,
                 safe_no_actuation_steps=0, ground_contact_steps=800, nonzero_force_steps=900,
                 forward_displacement_m=.6 if candidate else .4, lateral_displacement_m=.01)
        f = dict(s, forward_displacement_m=2.2 if candidate else 1.5)
        proof = dict(cell_id=role["cell_id"], checked=list(plan.PROBES), changed=[181, 720] if candidate else [],
                     start=[.1, .01], screen_end=[s["forward_displacement_m"], .01],
                     end=[f["forward_displacement_m"], .01], first_crossing=None, crossed_samples=0, peak_excess=0.)
        if mutate:
            mutate(role, s, f, proof)
        prefix.append(s)
        metrics.append(f)
        proofs.append(proof)
        inputs.append(dict(ids[str(role["body"])], cell_id=role["cell_id"], candidate_id=role["profile_id"]))
    reader.bindings(inputs, plan.panel(file)[2])
    return score.measure(file, metrics, prefix, inputs, proofs)


def item(file):
    n = 10 if file == plan.ROUTE else 22
    entry = dict(file=file, worlds=n, archive_relative_path=file[:-5], validation_agreement=True,
                 source_commit="a"*40, projected_rows=1440*n, controller_rows_replayed=1440*n,
                 projected_samples=7200*n, native_samples_verified=7200*n, training_data_authority=False,
                 confirmed_gain=False, release_authority=False, physical_acceptance_authority=False)
    if n == 10:
        return dict(entry, coverage=dict(complete=True), pilot_probes=[{}]*10, owner_receipt=dict(sha256="b"*64))
    return dict(entry, episodes=fixture(file), route_prerequisite=dict(coverage_complete=True, route_worlds=10,
                source_commit="a"*40, receipt_sha256="b"*64, archive_relative_path=plan.ROUTE[:-5]))


class Breadth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = item(plan.ROUTE)
        cls.panel = [item(f) for f in plan.FILES]
        cls.file = reader.FILES[0]

    def replay(self, items, pilot=None):
        return reader.verified_panel(pilot or self.route, items, "a"*40)

    def changed(self, slot, **updates):
        def alter(r, s, f, p):
            if r["slot"] == slot:
                for k, v in updates.items():
                    (f if k in f else p)[k] = v
        rows = fixture(self.file, alter)
        answer = reader.evaluate(self.file, rows)
        self.assertTrue(same_bits(answer, plan.assess(rows)))
        return answer

    def test_contracts(self):
        self.assertEqual(reader.FILES, list(plan.FILES))
        all_ids = []
        for name in [plan.ROUTE, *plan.FILES]:
            c = native.declaration(plan.HERE/name)
            self.assertEqual(c, plan.expanded(name))
            self.assertEqual(plan.panel(name)[2], reader.grid(name, c))
            all_ids.extend(x["cell_id"] for x in c["cells"])
        self.assertEqual(len(set(all_ids)), 274)
        self.assertEqual(set(all_ids), set(plan.ROSTER))

    def test_pairing(self):
        for f in plan.FILES:
            records = plan.panel(f)[2]
            for left, right in zip(records[::2], records[1::2], strict=True):
                self.assertEqual(left["arm"], right["arm"])
                self.assertEqual({left["start"], right["start"]}, {0, 1})
            for sign in (0, 1):
                self.assertEqual(Counter(x["arm"] for x in records if x["start"] == sign),
                                 {"rise_mid": 6, "fixed27": 2, "candidate": 3})

    def test_dispatch(self):
        for name in (plan.ROUTE, self.file):
            c = plan.declaration(name)
            self.assertEqual(lanes.requires_route(c), name != plan.ROUTE)
            self.assertEqual(native.controller_types(c), (plan.Batch, plan.Cell))
            self.assertEqual(capture.options(c), dict(active=True, full=True))
            self.assertEqual(plan.base.gate_images(c, native.gates(c)), c["gate_images"])
            self.assertEqual(len(set(c["gate_images"].values())), 3)

    def test_commands(self):
        for r in plan.panel(self.file)[2]:
            program = delivery.schedule(r["cell_id"])
            self.assertIs(program, plan)
            args = program.parse(r["cell_id"])
            self.assertEqual(program.command(*args, 180)[0], "lateral_wave")
            for tick in (181, 519, 520, 1439):
                self.assertEqual(program.command(*args, tick)[0],
                                 "discovery_stride_260_420_9" if r["index"] else "lateral_wave")

    def test_unknown_cell(self):
        for s in ("breadth_2_1_0_0_v187_04", "breadth_0_1_0_0_v109_04", "breadth_0_1_0_0_v187_01"):
            with self.assertRaises(ValueError):
                plan.parse(s)

    def test_no_compact_or_short(self):
        for k, v in (("capture_mode", "compact_v1"), ("outer_steps", 520), ("stride_breadth", {}),
                     ("safety_controls", []), ("seed", 0), ("gate_images", {}), ("stride_inputs", {})):
            with self.assertRaises(ValueError):
                plan.validate(dict(plan.declaration(self.file), **{k: v}))

    def test_no_stripped_study(self):
        c = plan.declaration(self.file)
        del c["study"]
        with self.assertRaises(ValueError):
            lanes.validate(c, plan.HERE/self.file)

    def test_wrong_leg(self):
        c = plan.expanded(self.file)
        c["cells"][1]["motor_effectiveness"][0] = 1.
        with self.assertRaises(AssertionError):
            reader.grid(self.file, c)

    def test_wrong_start(self):
        c = plan.expanded(self.file)
        c["initial_lateral_velocities_m_s"][3] *= -1
        with self.assertRaises(AssertionError):
            reader.grid(self.file, c)

    def test_panel(self):
        self.assertEqual(self.replay(self.panel)["protected"], list(plan.BODIES))

    def test_pilot_excluded(self):
        with self.assertRaises(AssertionError):
            self.replay(self.panel, dict(self.route, episodes=[]))

    def test_incomplete_panel(self):
        with self.assertRaises(AssertionError):
            self.replay(self.panel[:-1])

    def test_wrong_prior(self):
        bad = deepcopy(self.panel)
        bad[0]["route_prerequisite"]["receipt_sha256"] = "c"*64
        with self.assertRaises(AssertionError):
            self.replay(bad)

    def test_no_alias(self):
        bad = deepcopy(self.panel)
        bad[-1]["archive_relative_path"] = bad[0]["archive_relative_path"]
        with self.assertRaises(AssertionError):
            self.replay(bad)

    def test_source_changed(self):
        with self.assertRaises(AssertionError):
            self.replay(self.panel, dict(self.route, source_commit="d"*40))

    def test_missing_native_sample(self):
        bad = deepcopy(self.panel)
        bad[1]["native_samples_verified"] -= 1
        with self.assertRaises(AssertionError):
            self.replay(bad)

    def test_mixed_conditions(self):
        bad = deepcopy(self.panel)
        bad[0]["episodes"][3] = bad[-1]["episodes"][3]
        with self.assertRaises(AssertionError):
            self.replay(bad)

    def test_imputed_gain(self):
        bad = deepcopy(self.panel)
        bad[0]["episodes"][4]["window"]["displacement"] += .001
        with self.assertRaises(AssertionError):
            self.replay(bad)

    def test_one_late_joint(self):
        a = self.changed(4, first_crossing=7200, crossed_samples=1, peak_excess=.00001)
        self.assertFalse(a["gain"])
        self.assertTrue(a["cases"][0]["loss"])
        self.assertEqual(a["cases"][0]["comparisons"][0]["full"]["reasons"], ["joint"])

    def test_failed_reference(self):
        a = self.changed(2, maximum_tilt_rad=.61)
        self.assertFalse(a["gain"])
        self.assertTrue(a["walking"])
        self.assertTrue(all(x["full"]["reasons"] == ["reference_veto"] for x in a["cases"][1]["comparisons"]))

    def test_late_tie(self):
        a = self.changed(2, forward_displacement_m=2.2, end=[2.2, .01])
        self.assertFalse(a["gain"])
        self.assertTrue(all(x["full"]["reasons"] == ["no_gain"] for x in a["cases"][1]["comparisons"]))

    def test_early_delivery_only(self):
        a = self.changed(4, changed=[181])
        self.assertFalse(a["walking"])
        self.assertFalse(a["gain"])

    def test_fixed_separate(self):
        a = self.changed(0, maximum_tilt_rad=.61)
        self.assertTrue(a["gain"])
        self.assertEqual(a["cases"][0]["counts"]["fixed27"], 1)

    def test_nominal_veto(self):
        bad = deepcopy(self.panel)
        def drop(r, s, f, p):
            if r["slot"] == 4:
                f["torso_contact_steps"] = 1
        bad[-1]["episodes"] = fixture(reader.FILES[-1], drop)
        result = self.replay(bad)
        self.assertTrue(result["decisions"][0]["gain"])
        self.assertEqual(result["protected"], list(plan.BODIES[1:]))
