"""Zero-world controls for the full pilot and the four exposed sweeps."""
from pathlib import Path
import unittest

import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_support_sweep as s
from audit_gpu_batch_execution import same_bits


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.file = next(iter(s.FILES))
        cls.main = s.declaration(cls.file)
        cls.pilot = s.declaration(s.ROUTE)

    def test_declarations(self):
        for file in [s.ROUTE, *s.FILES]:
            self.assertTrue(same_bits(s.read(file), s.declaration(file)))
            c = native.declaration(s.HERE/file)
            self.assertTrue(same_bits(c, s.expanded(file)))
            self.assertFalse(any(c[k] for k in native.FLAGS))
            self.assertIs(native.controller_types(c)[0], s.Batch)
            self.assertIs(native.controller_types(c)[1], s.Cell)

    def test_complete_groups(self):
        visits = {i:set() for i in range(216)}
        all_starts = set()
        for file, (b, phase) in s.FILES.items():
            cells, speeds, names = s.panel(file)
            self.assertEqual(set(speeds), {-.0045, .0045})
            self.assertEqual(len(names),252)
            self.assertEqual({n["body"] for n in names}, {b})
            self.assertEqual({n["condition"] for n in names}, {1})
            self.assertEqual({n["start"] for n in names}, {0, 1})
            for i, row in enumerate(names):
                start = (phase + i//28) % 2
                self.assertEqual(row["start"], start)
                self.assertEqual(speeds[i], (-.0045, .0045)[start])
                slot = row["index"] if row["arm"] == "candidate" else row["group"]
                all_starts.add((b, start, row["arm"], slot))
                if row["arm"] == "candidate":
                    visits[row["index"]].add(i%4)
            self.assertEqual(len({row["cell_id"] for row in cells}),252)
        self.assertEqual(len(all_starts), 1008)
        self.assertTrue(all(v == set(range(4)) for v in visits.values()))

    def test_repeat_inputs(self):
        for file in s.FILES:
            cells, _, names = s.panel(file)
            for i, item in enumerate(names):
                if item["arm"] == "fixed27":
                    self.assertEqual(names[i+4]["arm"], "repeat")
                    self.assertEqual(cells[i], dict(cells[i+4],cell_id=item["cell_id"]))

    def test_pilot_exercises_all_levels(self):
        _, _, names = s.panel(s.ROUTE)
        self.assertEqual(len(names),24)
        case = [s.policy.FACTORS[v["index"]] for v in names if v["arm"] == "candidate"]
        for i in range(6):
            self.assertEqual({v[i] for v in case}, {v[i] for v in s.policy.FACTORS})

    def test_exposure_only(self):
        spec = s.read(s.source.source.SOURCE)["population_spec"]
        for file in [s.ROUTE, *s.FILES]:
            cells, _, rows = s.panel(file)
            for v, name in zip(cells,rows,strict=True):
                self.assertIn(name["body"], (2,4))
                self.assertEqual(v["descriptor"],spec["descriptors"][name["body"]])
                self.assertEqual(v["motor_effectiveness"],spec["conditions"][1]["motor_effectiveness"])

    def test_protected_binding(self):
        for key in ("seed","outer_steps","coverage","study","decision","ledger_scope","predecessor",
                    "support_inputs","selection","safety_controls","maximum_trace_bytes_per_stream",
                    "controller_component","maximum_worlds_per_batch","runtime","compact_capture",
                    "readback","capture_reference","design_sha256"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                s.validate(dict(self.main, **{key:None}))

    def test_no_injected_population(self):
        for key in ("cells","initial_lateral_velocities_m_s","confirmation_spec","righting_spec",
                    "population_spec","admission","response_search","post_worker"):
            with self.assertRaises(ValueError):
                s.validate(dict(self.main, **{key:[]}))

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            s.panel("creature_support_sweep_b19_s0_v1.json")
        with self.assertRaises(ValueError):
            s.validate(dict(self.main,campaign_id="holdout"))

    def test_exclude_stopped_roles(self):
        for file in ("creature_support_sweep_route_v1.json", "creature_support_sweep_b2_s0_v1.json",
                     "creature_support_sweep_b4_s1_v1.json", "creature_support_sweep_b4_s0_v1.json",
                     "creature_support_sweep_b2_s1_v1.json", "creature_support_sweep_b19_p0_v2.json",
                     "creature_support_sweep_route_v2.json", "creature_support_sweep_b2_p1_v2.json",
                     "creature_support_sweep_b19_p0_v3.json"):
            with self.assertRaises(ValueError):
                s.panel(file)
            if "v1" in file:
                with self.assertRaises(ValueError):
                    native.declaration(s.HERE / file)

    def test_comparison_path(self):
        with self.assertRaises(ValueError):
            comparison.validate(self.main, s.HERE/s.ROUTE)
        with self.assertRaises(ValueError):
            comparison.validate(dict(self.main, study=None), s.HERE/self.file)

    def test_gate_parity(self):
        gates = native.gates(self.pilot)
        self.assertEqual(gates, native.gates(self.main))
        expected = {"comparison", "creature-capture", "creature-trajectory", "gait-transfer",
                    "gait-action", "support-feedback", "preventive-stroke", "support-sweep", "support-rank"}
        self.assertLessEqual(expected, {k for k, _, _ in gates})
        self.assertTrue(all(n > 0 for _, _, n in gates))

    def test_full_plus_projection(self):
        self.assertEqual(capture.options(self.pilot), {"active":True, "full":True})
        self.assertEqual(capture.options(self.main), {"active":True, "full":False})
        self.assertTrue(self.pilot["readback"]["reference_check"])
        self.assertFalse(self.main["readback"]["reference_check"])
        self.assertTrue(comparison.requires_route(self.main))

    def test_no_compact_pilot(self):
        with self.assertRaises(ValueError):
            comparison.validate(dict(self.pilot,capture_mode="compact_v1"),s.HERE/s.ROUTE)

    def test_unscoped_reference(self):
        for changes in (dict(study="gait_transfer_v1"),dict(campaign_id="other"),dict(mode="development_discovery")):
            with self.assertRaises(ValueError):
                capture.options(dict(self.pilot,**changes))

    def test_no_unmatched_canary(self):
        with self.assertRaises(ValueError):
            s.check_projection(s.expanded(self.file), {}, s.HERE/self.file)
        with self.assertRaises(ValueError):
            s.check_projection(s.expanded(self.file), {"contract":s.expanded(self.file)}, s.HERE/s.ROUTE)

    def test_reject_partial_pilot(self):
        with self.assertRaises(ValueError):
            s.coverage(s.HERE,s.expanded(s.ROUTE),{"ok":False})

    def pilot_receipt(self):
        c = s.expanded(s.ROUTE)
        controls = {k:v for k,_,v in native.gates(c)}
        n = s.PILOT_STEPS * 24
        return dict(contract=c, ok=True, source_commit="x", bindings={}, source_status=[],
                    zero_world_gate_passed=True, synthetic=False, physical_launch_requested=True,
                    physical_started=True, source_runtime_unchanged=True, safety_controls=controls,
                    comparison_route_coverage=dict(complete=True),
                    audit=dict(ok=True, synthetic=False, reader_world_build_count=0, gpu_worlds=24,
                               controller_rows_replayed=n, native_rows_verified=5*n))

    def test_projection_requires_complete_gate(self):
        v = self.pilot_receipt()
        s.check_projection(s.expanded(self.file), v, s.HERE/s.ROUTE)
        for k in ("physical_started","ok","zero_world_gate_passed","source_runtime_unchanged"):
            with self.assertRaises(ValueError):
                s.check_projection(s.expanded(self.file),dict(v,**{k:False}),s.HERE/s.ROUTE)

    def test_no_short_pilot(self):
        for key in ("gpu_worlds","controller_rows_replayed","native_rows_verified"):
            v = self.pilot_receipt()
            v["audit"][key] -= 1
            with self.assertRaises(ValueError):
                s.check_projection(s.expanded(self.file),v,s.HERE/s.ROUTE)

    def test_reject_mixed_owners(self):
        # A read-only fixture proves the identity comparison independently of
        # the owner checks that verify the complete archive and its contents.
        from unittest.mock import patch
        route = dict(archive_relative_path="a",receipt_sha256="a",coverage_complete=True)
        full = dict(receipt_path="receipt.json",receipt_sha256="a",within_run_projection_verified=True)
        def check(x, y):
            s.same_pilot(dict(comparison_route_prerequisite=x,capture_prerequisite=y))
        path = Path("a")/"receipt.json"
        with patch.object(Path,"resolve",return_value=path), patch.object(s,"digest",return_value="a"):
            check(route,full)
            for edit in (dict(archive_relative_path="b"), dict(receipt_sha256="b"), dict(coverage_complete=False)):
                with self.assertRaises(ValueError):
                    check(dict(route,**edit),full)
            with self.assertRaises(ValueError):
                check(route,dict(full,within_run_projection_verified=False))

    def test_independent_delivery_and_ranking_controls(self):
        import check_creature_support_sweep as independent
        self.assertTrue(__debug__, "The independent reader requires active assertions")
        self.assertGreater(independent.fixtures(), 1032)
