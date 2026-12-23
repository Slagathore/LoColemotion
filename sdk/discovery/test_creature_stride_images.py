"""Zero-world cross-checks for pinned fixtures and the opt-in stride image."""

from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import mujoco

import check_creature_stride_sweep as reader
import creature_native as native
import creature_stride_sweep as sweep
import gpu_batch_execution as graph
from gpu_quadruped_model import build_inputs
import motor_effectiveness_task as motor


class StrideImages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = (native.ROOT.parent / "SporeSpore_Evidence").resolve(strict=True)
        cls.c = sweep.declaration(sweep.ROUTE)
        cls.suites = native.gates(cls.c)
        cls.fixture = sweep.fixture_path(cls.c, os.environ["LOCO_STRIDE_FIXTURE_CORE"], cls.archive)
        cls.image = Path(os.environ["QUADRUPED_TEST_CORE"]).resolve(strict=True)
        cls.baseline = Path(os.environ["PORTABLE_BATCH_BASELINE_CORE"]).resolve(strict=True)
        if (os.environ["LOCO_STRIDE_TEST_DESIGN"] != sweep.DESIGN_SHA
                or native.sha(cls.image) != cls.c["core_sha256"]
                or native.sha(cls.baseline) != cls.c["baseline_core_sha256"]
                or native.sha(cls.fixture) != sweep.design()["prior_core_sha256"]):
            raise ValueError("Wrong comparison images")
        guards = ExitStack()
        cls.addClassCleanup(guards.close)
        for key in ("MjModel", "MjData", "mj_forward", "mj_step", "mj_step1", "mj_step2"):
            guards.enter_context(patch.object(mujoco, key, side_effect=AssertionError("Physics in image test")))

    def same(self, a, b):
        # Preserve type, signed zero and every field, even inside nested dictionaries.
        self.assertEqual(json.dumps(a, sort_keys=True, allow_nan=False), json.dumps(b, sort_keys=True, allow_nan=False))

    def test_manifest(self):
        for file in [sweep.ROUTE, *sweep.FILES]:
            c = sweep.declaration(file)
            m = c["gate_images"]
            self.assertEqual(m, sweep.gate_images(c, native.gates(c)))
            for key, count in [(self.fixture, 7), (self.baseline, 3), (self.image, len(self.suites)-10)]:
                self.assertEqual(sum(x == native.sha(key) for x in m.values()), count)
            self.assertEqual(m["stride-images"], native.sha(self.image))

    def test_missing_fixture(self):
        with self.assertRaises(ValueError):
            sweep.fixture_path(self.c, None, self.archive)

    def test_wrong_fixture(self):
        for image in self.baseline, self.image:
            with self.assertRaises(ValueError):
                sweep.fixture_path(self.c, image, self.archive)

    def test_wrong_root(self):
        with self.assertRaises(ValueError):
            sweep.fixture_path(self.c, self.fixture, native.ROOT)

    def test_swapped_or_replaced_image(self):
        for key, image in [("core_sha256", self.fixture), ("core_sha256", self.baseline),
                           ("baseline_core_sha256", self.image), ("baseline_core_sha256", self.fixture)]:
            with self.assertRaises(ValueError):
                sweep.gate_images(dict(self.c, **{key: native.sha(image)}), self.suites)

    def test_manifest_change(self):
        for suites in [self.suites[:-1], self.suites + self.suites[:1],
                       [("foreign", "test_unknown", 8), *self.suites[1:]]]:
            with self.assertRaises(ValueError):
                sweep.gate_images(self.c, suites)

    def test_changed_historical_protocol(self):
        suites = [(a, b, n + int(a == "motor-task")) for a, b, n in self.suites]
        controls = [dict(name=a, module=b, count=k) for a, b, k in suites]
        with self.assertRaises(ValueError):
            sweep.gate_images(dict(self.c, safety_controls=controls), suites)

    def test_unmodified_old_declarations_refuse_discovery(self):
        for c in graph.declaration(), motor.declaration():
            with self.assertRaisesRegex(ValueError, "Core image"):
                build_inputs(self.image, c)
        with self.assertRaisesRegex(ValueError, "Prospective runtime"):
            graph.preflight(self.image, self.baseline)
        old = native.declaration(native.HERE/"creature_route_v2.json")
        with self.assertRaisesRegex(ValueError, "Creature core"):
            native.preflight(old, self.image)

    def test_unmodified_new_declaration_refuses_fixture(self):
        with self.assertRaisesRegex(ValueError, "Creature core"):
            native.preflight(native.declaration(native.HERE/sweep.ROUTE), self.fixture)

    def test_compiler_and_host_batch(self):
        old = graph.declaration()
        # New paired fixture only. No prior file or validation rule is changed.
        paired = dict(old, core_sha256=self.c["core_sha256"])
        reference = build_inputs(self.fixture, old)
        compiled, xml, spec = build_inputs(self.image, paired)
        self.same(reference, (compiled, xml, spec))
        self.assertEqual(hashlib.sha256(xml.encode()).hexdigest(), old["model_xml_sha256"])
        self.assertEqual(compiled["descriptor_sha256"], old["descriptor_sha256"])
        self.assertEqual(compiled["world_build_count"], 0)
        core = graph.bridge.LocomotionCore(self.image)
        for width in (1, 4, 16):
            batch = graph.BatchController(core, compiled, paired, [i % 4 for i in range(width)])
            batch.close()

    def test_motor_conditions(self):
        old = motor.declaration()
        paired = dict(old, core_sha256=self.c["core_sha256"])
        self.assertEqual(len(old["conditions"]), 5)
        for condition in old["conditions"]:
            name = condition["condition_id"]
            a = motor.condition_inputs(self.fixture, old, name)
            b = motor.condition_inputs(self.image, paired, name)
            self.same(a, b)
            self.assertEqual(b[0]["world_build_count"], 0)
            self.assertEqual(b[2]["motor_condition"], condition)

    def test_creature_partitions(self):
        for name in ("creature_route_v2.json", "creature_readback_v1.json"):
            old = native.declaration(native.HERE / name)
            paired = dict(old, core_sha256=self.c["core_sha256"])
            a = native.preflight(old, self.fixture)
            b = native.preflight(paired, self.image)
            self.same(a, b)
            self.assertEqual(b["world_build_count"], 0)
            self.assertEqual(b["solver_steps"], 0)
            self.assertEqual(len(b["bindings"]), len(old["cells"]))

    def synthetic(self):
        paths = {native.sha(f): str(f) for f in (self.baseline, self.fixture, self.image)}
        observed = dict(self.c["gate_images"], runtime=native.sha(self.image))
        receipt = dict(contract=self.c, gate_images=observed, synthetic=True,
                       bindings=dict(runtime={p: h for h, p in paths.items()}))
        rows = {}
        for name, mod, _ in [*self.suites, ("runtime", None, 0)]:
            path = paths[observed[name]]
            argv = ["python", "-B"]
            argv += (["-m", "unittest", "-v", mod] if mod else
                     ["creature_native.py", "--core", path, "--check-only"])
            env = dict(QUADRUPED_TEST_CORE=path, SPORESPORE_LOCOMOTION_LIBRARY=path,
                       PORTABLE_BATCH_BASELINE_CORE=str(self.baseline))
            if path == str(self.image):
                env["LOCO_STRIDE_TEST_DESIGN"] = sweep.DESIGN_SHA
            if name == "stride-images":
                env["LOCO_STRIDE_FIXTURE_CORE"] = str(self.fixture)
            rows[name + "-gate"] = dict(command=argv, env=env)
        return rows, receipt

    def check(self, rows, receipt):
        with patch.object(sweep, "gate_launch", side_effect=lambda _, name: rows[name + "-gate"]):
            self.assertEqual(sweep.check_gate_images(Path("."), self.c, self.suites,
                                                     self.baseline, self.fixture, self.image), receipt["gate_images"])

    def replay(self, rows, receipt):
        decode = reader.j
        with patch.object(reader, "j", side_effect=lambda p: rows[p.parent.name] if p.name == "leaf.json" else decode(p)):
            reader.verify_images(Path("."), receipt)

    def test_recorded_commands(self):
        rows, receipt = self.synthetic()
        self.check(rows, receipt)
        self.replay(rows, receipt)

    def test_child_swaps(self):
        for role in ("runtime", "graph-execution", "measurement", "stride-rank"):
            rows, receipt = self.synthetic()
            env = rows[role + "-gate"]["env"]
            wrong = {"runtime": self.baseline, "stride-rank": self.fixture}.get(role, self.image)
            env["QUADRUPED_TEST_CORE"] = str(wrong)
            self.refused(rows, receipt)

    def test_wrong_runtime_argument(self):
        rows, receipt = self.synthetic()
        rows["runtime-gate"]["command"][-2] = str(self.fixture)
        self.refused(rows, receipt)

    def test_leaked_fixture(self):
        rows, receipt = self.synthetic()
        rows["runtime-gate"]["env"]["LOCO_STRIDE_FIXTURE_CORE"] = str(self.fixture)
        self.refused(rows, receipt)

    def refused(self, rows, receipt):
        with self.assertRaises(ValueError):
            self.check(rows, receipt)
        with self.assertRaises(AssertionError):
            self.replay(rows, receipt)
