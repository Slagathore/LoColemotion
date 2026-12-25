"""Check image provenance and actual failed inputs with physics entrypoints trapped."""

from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import mujoco

from audit_gpu_batch_execution import same_bits
import check_creature_stride_duration as audit
import check_creature_stride_sweep as reader
from creature_archive_location import archive_location
from creature_batch import bridge
import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_stride_clock as clock
import creature_stride_duration as old
import creature_stride_sweep as base


class Protocol(unittest.TestCase):
    def setUp(self):
        self.c = clock.declaration(clock.ROUTE)

    def test_all_files(self):
        for name in (clock.ROUTE, *clock.FILES):
            c = native.declaration(clock.HERE / name)
            self.assertTrue(same_bits(c, clock.expanded(name)))
            self.assertEqual(native.controller_types(c), (old.Batch, old.Cell))
            self.assertEqual(audit.grid(name, c), clock.panel(name)[2])
            self.assertEqual(native.gates(c), native.gates(old.declaration(clock.scoring_file(name))) + [clock.GATES[-1]])
            self.assertTrue(capture.options(c)["full"])
            self.assertEqual(comparison.requires_route(c), name != clock.ROUTE)

    def test_constant_panel(self):
        for name, prior in clock.LAYOUT.items():
            self.assertEqual(audit.layout(name), prior)
            self.assertEqual(clock.panel(name), old.panel(prior))
            self.assertTrue(same_bits(clock.declaration(name)["stride_inputs"], old.declaration(prior)["stride_inputs"]))

    def test_unknown_owner(self):
        for name in (old.ROUTE, "creature_stride_duration_b2_v2.json", "../" + clock.ROUTE):
            with self.assertRaises(ValueError):
                clock.declaration(name)

    def test_v1_cannot_satisfy_v2(self):
        with self.assertRaises(ValueError):
            clock.validate(old.declaration(old.ROUTE))
        with self.assertRaises(AssertionError):
            audit.grid(clock.ROUTE, old.expanded(old.ROUTE))
        with self.assertRaises(AssertionError):
            audit.grid(old.ROUTE, clock.expanded(clock.ROUTE))

    def test_old_receipt(self):
        with self.assertRaises(ValueError):
            comparison.ready(dict(contract=old.expanded(old.ROUTE)), "x", {}, clock.expanded(clock.ROUTE), {})

    def test_crossed_capture(self):
        with self.assertRaises(ValueError):
            capture.options(dict(self.c, campaign_id=old.ROUTE[:-5]))

    def test_horizon(self):
        for i in (0, 520, 1440, 1679, 1681):
            with self.assertRaises(ValueError):
                clock.validate(dict(self.c, outer_steps=i))

    def test_image_downgrade(self):
        for key in ("original", "discovery", "ordinary"):
            with self.assertRaises(ValueError):
                clock.validate(dict(self.c, core_sha256=clock.design()["images"][key]["sha256"]))

    def test_inherited_plan(self):
        with self.assertRaises(ValueError):
            clock.validate(dict(self.c, stride_duration=old.declaration(old.ROUTE)["stride_duration"]))

    def test_mutated_comparison(self):
        for key, value in (("seed", 1062260), ("capture_mode", "compact_v1"),
                           ("stride_inputs", {}), ("predecessor", {}), ("batch_partition", "all")):
            with self.assertRaises(ValueError):
                clock.validate(dict(self.c, **{key:value}))

    def test_changed_file(self):
        with patch.object(clock, "PLAN_SHA", "0"*64), self.assertRaises(ValueError):
            clock.design()

    def test_earlier_source(self):
        item, = [v for v in base.design()["sources"] if v["path"].endswith("/stride_discovery.rs")]
        path = clock.HERE.parent.parent / item["path"]
        base.validate_clock_source(path, item)
        for row in (dict(item, sha256=base.digest(path)), dict(item, byte_length=path.stat().st_size)):
            with self.assertRaises(ValueError):
                base.validate_clock_source(path, row)
        with patch("subprocess.check_output", return_value=path.read_bytes()), self.assertRaises(ValueError):
            base.validate_clock_source(path, item)
        with patch.object(base, "digest", return_value=item["sha256"]), self.assertRaises(ValueError):
            base.validate_clock_source(path, item)

        runtime, = [v for v in base.design()["sources"] if v["path"] == "sdk/core/src/runtime.rs"]
        extended, = [v for v in clock.design()["sources"] if v["path"] == item["path"]]
        for before in (runtime, extended):
            disk = clock.HERE.parent.parent / before["path"]
            base.validate_pre_reach(disk, before)
            for bad in (dict(before, sha256=base.digest(disk)), dict(before, byte_length=1), item,
                        dict(before, path="sdk/core/src/outer_reach_discovery.rs")):
                with self.assertRaises(ValueError):
                    base.validate_pre_reach(disk, bad)
            with patch.object(base, "digest", return_value=before["sha256"]), self.assertRaises(ValueError):
                base.validate_pre_reach(disk, before)
            with patch.object(base, "AFTER_REACH", base.BEFORE_REACH), self.assertRaises(ValueError):
                base.validate_pre_reach(disk, before)
            with patch.object(base, "BEFORE_REACH", base.AFTER_REACH), self.assertRaises(ValueError):
                base.validate_pre_reach(disk, before)

    def test_unbound_runtime(self):
        with self.assertRaises(ValueError):
            clock.image("ordinary")

    def test_missing_gate(self):
        for i in (0, 3, -1):
            controls = native.gates(self.c)
            del controls[i]
            with self.assertRaises(ValueError):
                base.gate_images(self.c, controls)

    def test_swapped_gate_image(self):
        for role in ("stride-clock", "stride-images", "graph-execution", "measurement"):
            changed = deepcopy(self.c)
            changed["gate_images"][role] = "0"*64
            with self.assertRaises(ValueError):
                clock.validate(changed)

    def test_mixed_panel(self):
        route = dict(file=clock.ROUTE, coverage=dict(complete=True), pilot_probes=[{}]*8)
        with self.assertRaises(AssertionError):
            audit.verified_panel(route, [dict(file=f) for f in old.FILES], "x")

    def test_wrong_order(self):
        route = dict(file=clock.ROUTE, coverage=dict(complete=True), pilot_probes=[{}]*8)
        with self.assertRaises(AssertionError):
            audit.verified_panel(route, [dict(file=f) for f in reversed(clock.FILES)], "x")


class Images(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = clock.declaration(clock.ROUTE)
        cls.suites = native.gates(cls.c)
        cls.current = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.earlier = clock.image("original")
        cls.baseline = Path(os.environ["PORTABLE_BATCH_BASELINE_CORE"])
        cls.root = archive_location(clock.HERE.parent.parent.parent / "SporeSpore_Evidence")
        item = clock.design()["batch_fixture"]
        cls.fixture = base.fixture_path(cls.c, cls.root / item["path"], cls.root)
        if (cls.current != clock.image("duration") or os.environ.get("LOCO_DURATION_TEST_DESIGN") != clock.PLAN_SHA
                or "LOCO_STRIDE_TEST_DESIGN" in os.environ or os.environ["SPORESPORE_LOCOMOTION_LIBRARY"] != str(cls.current)
                or native.sha(cls.baseline) != cls.c["baseline_core_sha256"] or native.sha(cls.fixture) != item["sha256"]):
            raise ValueError("Wrong duration environment")

    def synthetic(self):
        paths = {native.sha(p): str(p) for p in (self.baseline, self.fixture, self.earlier, self.current)}
        observed = dict(self.c["gate_images"], runtime=native.sha(self.current))
        receipt = dict(contract=self.c, gate_images=observed, synthetic=True,
                       bindings=dict(runtime={p:h for h,p in paths.items()}))
        rows = {}
        for name, mod, _ in [*self.suites, ("runtime", None, 0)]:
            path = paths[observed[name]]
            argv = ["python", "-B"]
            argv += (["-m", "unittest", "-v", mod] if mod else ["creature_native.py", "--core", path, "--check-only"])
            env = dict(QUADRUPED_TEST_CORE=path, SPORESPORE_LOCOMOTION_LIBRARY=path,
                       PORTABLE_BATCH_BASELINE_CORE=str(self.baseline))
            if path == str(self.earlier):
                env["LOCO_STRIDE_TEST_DESIGN"] = base.DESIGN_SHA
            if path == str(self.current):
                env["LOCO_DURATION_TEST_DESIGN"] = clock.PLAN_SHA
            if name == "stride-images":
                env["LOCO_STRIDE_FIXTURE_CORE"] = str(self.fixture)
            rows[name + "-gate"] = dict(command=argv, env=env)
        return rows, receipt

    def check(self, rows, receipt):
        with patch.object(base, "gate_launch", side_effect=lambda _, name: rows[name + "-gate"]):
            checks = base.check_gate_images(Path("."), self.c, self.suites, self.baseline, self.fixture, self.current)
            self.assertEqual(checks, receipt["gate_images"])

    def replay(self, rows, receipt):
        decode = reader.j
        with patch.object(reader, "j", side_effect=lambda p: rows[p.parent.name] if p.name == "leaf.json" else decode(p)):
            reader.verify_images(Path("."), receipt)

    def refused(self, rows, receipt):
        with self.assertRaises(ValueError):
            self.check(rows, receipt)
        with self.assertRaises(AssertionError):
            self.replay(rows, receipt)

    def test_recorded_commands(self):
        records = self.synthetic()
        self.check(*records)
        self.replay(*records)

    def test_wrong_image(self):
        for role, path in (("stride-images", self.current), ("stride-clock", self.earlier),
                           ("runtime", self.earlier), ("measurement", self.fixture), ("graph-execution", self.current)):
            rows, r = self.synthetic()
            rows[role + "-gate"]["env"].update(QUADRUPED_TEST_CORE=str(path), SPORESPORE_LOCOMOTION_LIBRARY=str(path))
            self.refused(rows, r)

    def test_leaked_design(self):
        for role, key in (("runtime", "LOCO_STRIDE_TEST_DESIGN"), ("stride-repeat", "LOCO_DURATION_TEST_DESIGN")):
            rows, r = self.synthetic()
            rows[role + "-gate"]["env"][key] = clock.PLAN_SHA
            self.refused(rows, r)

    def test_incorrect_runtime_argument(self):
        rows, r = self.synthetic()
        rows["runtime-gate"]["command"][-2] = str(self.earlier)
        self.refused(rows, r)

    def test_incorrect_design(self):
        rows, r = self.synthetic()
        rows["runtime-gate"]["env"]["LOCO_DURATION_TEST_DESIGN"] = base.DESIGN_SHA
        self.refused(rows, r)

    def test_missing_runtime_file(self):
        rows, r = self.synthetic()
        del r["bindings"]["runtime"][str(self.earlier)]
        with self.assertRaises(ValueError):
            self.replay(rows, r)

    def replay_inputs(self):
        prior = clock.read("creature_stride_duration_refusal_v1.json")
        folder = self.root / prior["attempt"]["archive_relative_path"]
        self.assertEqual(folder.resolve(strict=True), folder)
        self.assertEqual(folder.parent, self.root)
        self.assertEqual(base.digest(folder / "receipt.json"), prior["attempt"]["receipt"]["sha256"])
        pilot = json.loads((folder / "receipt.json").read_bytes())
        self.assertFalse(pilot["ok"])
        self.assertTrue(same_bits(old.expanded(old.ROUTE), pilot["contract"]))
        self.assertEqual(pilot["worker"]["controller_rows"], 9600)
        location = folder / "native" / "batch_002"
        trace = location / "controller.jsonl"
        refused = location / "failed-prepared-observations.json"
        for file in (trace, refused):
            item, = [r for r in pilot["artifacts"] if r["path"] == file.relative_to(folder).as_posix()]
            self.assertEqual(file.resolve(strict=True), file)
            self.assertEqual(file.stat().st_size, item["bytes"])
            self.assertEqual(base.digest(file), item["sha256"])
        with trace.open("rb") as stream:
            from collections import deque
            delivered = list(map(json.loads, deque(stream, maxlen=2)))
        event = json.loads(refused.read_bytes())
        self.assertEqual(event["outer_step"], 1440)
        self.assertIn("CAPABILITY_UNSUPPORTED", event["error"])
        self.assertEqual([r["cell"] for r in delivered], [0, 1])
        self.assertEqual([r["outer_step"] for r in delivered], [1439, 1439])
        return delivered, event["observations"]

    def test_original_refusal_and_extended_batch(self):
        # Reconstruct both signs. The next command uses the actual two inputs
        # that failed, before any fallback or synthetic change of pose.
        from collections import Counter
        saved, observations = self.replay_inputs()
        cells, _, roles = clock.panel(clock.ROUTE)
        seen = Counter()
        with ExitStack() as stack:
            for key in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
                stack.enter_context(patch.object(mujoco, key, side_effect=AssertionError("No physics")))
            for path in (self.earlier, self.current):
                core = bridge.LocomotionCore(path)
                batch = clock.Batch(core, cells[4:6], seed=1062259)
                stack.callback(batch.close)
                prior = []
                for actor, row in zip(batch.controllers, saved, strict=True):
                    actor.memory = deepcopy(row["request"]["memory"])
                    values = row["stride_prior"]
                    actor.composition_memory = bridge.CompositionMemory(**deepcopy(values["composition"]))
                    actor.provider_memory = deepcopy(values["provider"])
                    actor.previous = list(values["previous"])
                    prior.append(dict(cell_id=actor.cell_id, state=row["request"]["state"],
                        stability=row["stability"], kinematics=row["kinematics"],
                        descriptor_sha256=row["binding"]["descriptor_sha256"],
                        model_xml_sha256=row["binding"]["model_xml_sha256"]))
                previous = batch.step(prior)
                self.assertTrue(all(same_bits(v, r[k]) for out, r in zip(previous, saved, strict=True) for k,v in out.items()))
                if path == self.earlier:
                    with self.assertRaisesRegex(ValueError, "CAPABILITY_UNSUPPORTED"):
                        batch.step(observations)
                    continue
                tail = batch.step(observations)
                for index, row in enumerate(tail):
                    role = roles[index+4]
                    self.assertEqual(row["binding"]["cell_id"], role["cell_id"])
                    scalar = reader.Replay(core, cells[index+4], seed=1062259)
                    stack.callback(scalar.close)
                    cmd = reader.request(role, 1440, repeat=True, duration=True)
                    actual = scalar.evaluate(row, cmd)
                    self.assertTrue(same_bits(actual["native_targets"], row["native_targets"]))
                    self.assertFalse(actual["resolution"]["safe_no_actuation"])
                    self.assertEqual(row["request"]["command"]["gait_family_id"], "discovery_stride_260_420_9")
                    seen[role["start"]] += 1
        self.assertEqual(seen, {0:1, 1:1})
