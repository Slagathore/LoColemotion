"""Segmentation changes worker lifetimes, never the grid or its evaluator."""
import hashlib
import unittest

import check_creature_stride_sweep as readback
import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_stride_rank as rank
import creature_stride_segments as trial
import creature_stride_sweep as base
from test_creature_stride_rank import example


def evidence(name, n):
    label = "sdk2-" + name[:-5].replace("_", "-") + "-" + "e"*32
    return dict(file=name, worlds=n, source_commit="f"*40, archive_relative_path=label,
                validation_agreement=True, owner_receipt=dict(path="receipt.json", byte_length=80,
                sha256=hashlib.sha256(name.encode()).hexdigest()))


class Segments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.file = next(iter(trial.FILES))
        cls.short = trial.declaration(cls.file)
        cls.route = trial.expanded(trial.ROUTE)
        cls.record = evidence(trial.ROUTE, 32)
        cls.record["coverage"] = dict(complete=True)
        cls.ref = dict(archive_relative_path=cls.record["archive_relative_path"],
                       receipt_sha256=cls.record["owner_receipt"]["sha256"])
        cls.original = {f: example(f) for f in base.FILES}
        cls.sequence = []
        for name in trial.FILES:
            basis, first, past = trial.bounds(name)
            cls.sequence.append(dict(evidence(name, past-first), episodes=cls.original[basis][first:past],
                                     route_prerequisite=cls.ref))

    def test_population_and_order(self):
        self.assertEqual(trial.panel(trial.ROUTE), base.panel(base.ROUTE))
        combined = {f: ([], [], []) for f in base.FILES}
        for name in trial.FILES:
            basis, first, past = readback.read_bounds(name)
            self.assertEqual(trial.bounds(name), (basis, first, past))
            self.assertEqual(first % 4, 0)
            self.assertEqual(past % 4, 0)
            for group, part in zip(combined[basis], trial.panel(name), strict=True):
                self.assertEqual(first, len(group))
                group.extend(part)
                self.assertEqual(past, len(group))
        for name, rows in combined.items():
            self.assertEqual(rows, base.panel(name))

    def test_contracts_and_image_roles(self):
        for file in (trial.ROUTE, *trial.FILES):
            c = native.declaration(trial.HERE / file)
            self.assertEqual(c, trial.expanded(file))
            self.assertEqual(native.controller_types(c), (base.Batch, base.Cell))
            self.assertIs(comparison.lane(c), trial)
            self.assertIs(comparison.requires_route(c), file != trial.ROUTE)
            gates = native.gates(c)
            self.assertEqual(gates[:-1], native.gates(base.declaration(trial.bounds(file)[0])))
            self.assertEqual(sum(v for _, _, v in gates[:-1]), 414)
            self.assertEqual(c["gate_images"], base.gate_images(c, gates))
            self.assertEqual(c["gate_images"]["stride-segments"], c["core_sha256"])
            self.assertEqual(c["maximum_worker_wall_seconds"], 3600)
            self.assertEqual(c["maximum_reader_wall_seconds"], 3600)
            self.assertEqual(c["capture_mode"], "full" if file == trial.ROUTE else "compact_v1")
            self.assertEqual(c["maximum_worlds_per_batch"], 2 if file == trial.ROUTE else 4)
            self.assertEqual(readback.verify_grid(file, c), trial.panel(file)[2])

    def test_missing_marker(self):
        x = self.short.copy()
        x.pop("stride_segment")
        with self.assertRaises(ValueError):
            comparison.validate(x, trial.HERE / self.file)

    def test_foreign_segment(self):
        for name in (base.ROUTE, *base.FILES, self.file.replace("_s0_", "_s9_")):
            with self.assertRaises(ValueError):
                trial.bounds(name)
        with self.assertRaises(AssertionError):
            readback.read_bounds(self.file.replace("_s0_", "_s9_"))

    def test_segment_cut(self):
        for k, v in (("first_slot", 1), ("past_slot", 252), ("parent_panel", base.ROUTE),
                     ("sha256", "0"*64), ("segments", 0)):
            with self.assertRaises(ValueError):
                trial.validate(dict(self.short, stride_segment=dict(self.short["stride_segment"], **{k: v})))

    def test_original_controls_retained(self):
        for k, v in (("stride_inputs", {}), ("seed", 0), ("selection", {}), ("outer_steps", 521),
                     ("maximum_worlds_per_batch", 2), ("maximum_worker_wall_seconds", 3601),
                     ("maximum_reader_wall_seconds", 3601), ("safety_controls", []), ("gate_images", {}),
                     ("compact_capture", {}), ("core_sha256", "0"*64)):
            with self.assertRaises(ValueError):
                trial.validate(dict(self.short, **{k: v}))

    def test_capture_reference(self):
        with self.assertRaises(ValueError):
            trial.validate(dict(self.short, capture_reference=base.declaration(trial.bounds(self.file)[0])["capture_reference"]))
        with self.assertRaises(ValueError):
            capture.options(dict(self.route, campaign_id="unregistered"))

    def test_prerequisite(self):
        full = dict(contract=self.route, source_commit="x", bindings={}, ok=True, zero_world_gate_passed=True,
                    physical_launch_requested=True, physical_started=True, source_status=[], synthetic=False,
                    source_runtime_unchanged=True, comparison_route_coverage=dict(complete=True),
                    safety_controls={name: n for name, _, n in native.gates(self.route)},
                    audit=dict(ok=True, synthetic=False, reader_world_build_count=0, gpu_worlds=32,
                               controller_rows_replayed=16640, native_rows_verified=83200))
        c = trial.expanded(self.file)
        trial.check_projection(c, full, trial.HERE / trial.ROUTE)
        for altered in (dict(full, contract=base.expanded(base.ROUTE)), dict(full, synthetic=True),
                        dict(full, physical_started=False), dict(full, comparison_route_coverage=dict(complete=False))):
            with self.assertRaises(ValueError):
                trial.check_projection(c, altered, trial.HERE / trial.ROUTE)

    def test_fresh_pilot_required(self):
        with self.assertRaises(ValueError):
            trial.coverage(trial.HERE, base.expanded(base.ROUTE), dict(ok=False))

    def test_independent_slots(self):
        file = list(trial.FILES)[1]
        grid = trial.expanded(file)
        grid["cells"][0]["cell_id"] = grid["cells"][1]["cell_id"]
        with self.assertRaises(AssertionError):
            readback.verify_grid(file, grid)

    def test_preflight_ranker(self):
        for name in (trial.ROUTE, *trial.FILES):
            identities = base.design()["body_identity"]
            bindings = [dict(identities[str(r["body"])], cell_id=r["cell_id"], candidate_id=r["profile_id"])
                        for r in trial.panel(name)[2]]
            rank.rehearse(name, bindings)

    def test_reconstructed_selection(self):
        assembled = readback.verified_segments(self.record, self.sequence, self.record["source_commit"])
        self.assertEqual(assembled, rank.summarize(self.original))
        self.assertEqual(assembled["leads"], [0, 1, 2])

    def test_missing_duplicate_reversed(self):
        q = self.sequence
        for items in (q[:-1], q[1:]+q[1:2], list(reversed(q)), q+[q[0]]):
            with self.assertRaises(ValueError):
                trial.join(items)
            with self.assertRaises(AssertionError):
                readback.independent_groups(items)

    def test_wrong_join(self):
        items = list(self.sequence)
        items[0] = dict(items[0], episodes=list(reversed(items[0]["episodes"])))
        with self.assertRaises(AssertionError):
            readback.independent_groups(items)
        with self.assertRaises(ValueError):
            rank.summarize(trial.join(items))

    def test_stop_on_unverified_result(self):
        for key, bad in (("source_commit", "0"*40), ("worlds", 0), ("route_prerequisite", dict(self.ref, receipt_sha256="1"*64)),
                         ("validation_agreement", False), ("archive_relative_path", self.record["archive_relative_path"])):
            items = list(self.sequence)
            items[0] = dict(items[0], **{key: bad})
            with self.assertRaises(AssertionError):
                readback.verified_segments(self.record, items, self.record["source_commit"])

    def test_prior_pilot_refused(self):
        for wrong in (dict(self.record, file=base.ROUTE), dict(self.record, coverage=dict(complete=False))):
            with self.assertRaises(AssertionError):
                readback.verified_segments(wrong, self.sequence, self.record["source_commit"])
