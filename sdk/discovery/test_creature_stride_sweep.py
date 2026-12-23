"""Check scope, required canary, counterbalancing and withheld-role behavior before launch."""

from collections import Counter, defaultdict
import unittest
from unittest.mock import patch

import check_creature_stride_sweep as replay
import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_stride_sweep as sweep


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot = sweep.declaration(sweep.ROUTE)
        cls.file = next(iter(sweep.FILES))
        cls.main = sweep.declaration(cls.file)
        cls.grid = {name: sweep.panel(name) for name in [sweep.ROUTE, *sweep.FILES]}

    def test_owners(self):
        for file in self.grid:
            loaded = native.declaration(sweep.HERE/file)
            self.assertEqual(loaded, sweep.expanded(file))
            self.assertEqual(native.controller_types(loaded), (sweep.Batch, sweep.Cell))
            self.assertIs(comparison.requires_route(loaded), file != sweep.ROUTE)

    def test_coverage(self):
        results = defaultdict(set)
        slots = defaultdict(list)
        controls = Counter()
        for file in sweep.FILES:
            seen = set()
            for i, row in enumerate(self.grid[file][2]):
                if row["index"] is None:
                    controls[row["body"], row["start"], row["arm"]] += 1
                    continue
                self.assertNotIn(row["index"], seen)
                seen.add(row["index"])
                results[row["index"]].add((row["body"], row["start"]))
                slots[row["index"]].append(i % 4)
            self.assertEqual(seen, set(range(216)))
        self.assertEqual(len(controls), 24)
        self.assertTrue(all(n == 6 for n in controls.values()))
        for i in range(216):
            self.assertEqual(results[i], set(sweep.TARGETS))
            self.assertEqual(sorted(slots[i]), [0, 1, 2, 3])

    def test_assignments(self):
        for file, (_, _, records) in self.grid.items():
            self.assertEqual(replay.verify_grid(file, sweep.expanded(file)), records)

    def test_body_split(self):
        spec = sweep.read(sweep.source.source.SOURCE)["population_spec"]
        for cells, speeds, roles in self.grid.values():
            for c, v, r in zip(cells, speeds, roles, strict=True):
                self.assertIn(r["body"], (2, 4))
                self.assertEqual(r["condition"], 1)
                self.assertEqual(c["descriptor"], spec["descriptors"][r["body"]])
                self.assertEqual(c["motor_effectiveness"], spec["conditions"][1]["motor_effectiveness"])
                self.assertEqual(v, (.0045 if r["start"] else -.0045))

    def test_matched_repeat(self):
        cells, speeds, roles = self.grid[sweep.ROUTE]
        for i in (0, 1, 16, 17):
            left, right = cells[i], cells[i+4]
            self.assertNotEqual(left["cell_id"], right["cell_id"])
            self.assertEqual(dict(left, cell_id=right["cell_id"]), right)
            self.assertEqual(speeds[i], speeds[i+4])
            self.assertEqual([roles[k]["arm"] for k in (i, i+4)], ["fixed27", "repeat"])

    def test_gate_parity(self):
        first = native.gates(self.pilot)
        self.assertEqual(len(first), len({x[0] for x in first}))
        for file in sweep.FILES:
            self.assertEqual(first, native.gates(sweep.declaration(file)))
        for control in sweep.original.support.GATES + sweep.original.TESTS + sweep.TESTS:
            self.assertIn(control, first)

    def test_no_mixed_modes(self):
        self.assertEqual(capture.options(self.pilot), dict(active=True, full=True))
        self.assertEqual(capture.options(self.main), dict(active=True, full=False))
        for c, file in ((self.pilot, sweep.ROUTE), (self.main, self.file)):
            mode = "compact_v1" if file == sweep.ROUTE else "full"
            with self.assertRaises(ValueError):
                comparison.validate(dict(c, capture_mode=mode), sweep.HERE/file)

    def test_wrong_width(self):
        self.assertEqual(self.pilot["maximum_worlds_per_batch"], 2)
        self.assertEqual(self.main["maximum_worlds_per_batch"], 4)
        with self.assertRaises(ValueError):
            sweep.validate(dict(self.pilot, maximum_worlds_per_batch=4))
        with self.assertRaises(ValueError):
            sweep.validate(dict(self.main, maximum_worlds_per_batch=2))

    def test_missing_study(self):
        for c, name in ((self.pilot, sweep.ROUTE), (self.main, self.file)):
            altered = dict(c)
            del altered["study"]
            with self.assertRaises(ValueError):
                comparison.validate(altered, sweep.HERE/name)

    def test_unknown_file(self):
        with self.assertRaises(ValueError):
            sweep.panel("creature_stride_sweep_b19_p0_v1.json")
        with self.assertRaises(ValueError):
            comparison.validate(self.main, sweep.HERE/sweep.ROUTE)

    def test_predecessor_and_grid(self):
        for k, value in (("seed", 0), ("outer_steps", 519), ("core_sha256", sweep.design()["prior_core_sha256"]),
                         ("safety_controls", []), ("stride_inputs", {}), ("selection", {}), ("cells", [])):
            with self.assertRaises(ValueError):
                sweep.validate(dict(self.main, **{k: value}))

    def test_wrong_design(self):
        with patch.object(sweep, "DESIGN_SHA", "0"*64), self.assertRaises(ValueError):
            sweep.design()

    def test_pilot_bounds(self):
        selectors = [r["index"] for r in self.grid[sweep.ROUTE][2] if r["index"] is not None]
        self.assertEqual(len(selectors), 8)
        for i, axis in enumerate(sweep.policy.AXES):
            self.assertEqual({min(axis), max(axis)}, {replay.factors(k)[i] for k in selectors})

    def test_control_binding(self):
        data = sweep.expanded(self.file)
        data["cells"][0], data["cells"][1] = data["cells"][1], data["cells"][0]
        with self.assertRaises(AssertionError):
            replay.verify_grid(self.file, data)

    def test_capture_omitted(self):
        with self.assertRaises(ValueError):
            capture.options(dict(self.main, compact_capture=None))

    def test_unscoped_pilot(self):
        for change in (dict(mode="development_discovery"), dict(campaign_id="unbound"), dict(study="other")):
            with self.assertRaises(ValueError):
                capture.options(dict(self.pilot, **change))

    def test_incomplete_pilot(self):
        with self.assertRaises(ValueError):
            sweep.coverage(sweep.HERE, sweep.expanded(sweep.ROUTE), {"ok": False})

    def test_verified_pilot(self):
        p = sweep.expanded(sweep.ROUTE)
        v = dict(contract=p, source_commit="ref", source_status=[], bindings={}, ok=True,
                 zero_world_gate_passed=True, synthetic=False, physical_launch_requested=True,
                 physical_started=True, source_runtime_unchanged=True, comparison_route_coverage=dict(complete=True),
                 safety_controls={name: count for name, _, count in native.gates(p)},
                 audit=dict(ok=True, synthetic=False, reader_world_build_count=0, gpu_worlds=32,
                            controller_rows_replayed=16640, native_rows_verified=83200))
        current = sweep.expanded(self.file)
        sweep.check_projection(current, v, sweep.HERE/sweep.ROUTE)
        for k in ("ok", "physical_started", "source_runtime_unchanged", "zero_world_gate_passed"):
            with self.assertRaises(ValueError):
                sweep.check_projection(current, dict(v, **{k: False}), sweep.HERE/sweep.ROUTE)
        for k in ("native_rows_verified", "controller_rows_replayed"):
            with self.assertRaises(ValueError):
                sweep.check_projection(current, dict(v, audit=dict(v["audit"], **{k: 1})), sweep.HERE/sweep.ROUTE)

    def test_broken_identity(self):
        with self.assertRaises(ValueError):
            sweep.check_projection(sweep.expanded(self.file), {}, sweep.HERE/self.file)
