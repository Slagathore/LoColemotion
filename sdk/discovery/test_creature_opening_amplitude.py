"""Prospective controls for matched requests, actual delivery and the paired decision."""

from copy import deepcopy
import io
import json
import unittest
from unittest.mock import patch

import creature_native as native
import creature_comparison as comparison
import creature_opening_amplitude as trial
import creature_amplitude_reconstruction as judge
import check_creature_opening_amplitude as independent
from creature_amplitude_action import level, parse, Cell, Batch
from audit_gpu_batch_execution import same_bits


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot = trial.declaration(trial.ROUTE)
        cls.main = trial.declaration(trial.MAIN)

    def test_contracts(self):
        for file, data in ((trial.ROUTE, self.pilot), (trial.MAIN, self.main)):
            self.assertTrue(same_bits(data, trial.read(file)))
            parsed = native.declaration(trial.HERE / file)
            self.assertEqual(parsed.pop("naconmax"), len(data["cells"])*data["naconmax_per_world"])
            self.assertTrue(same_bits(data, parsed))
            self.assertEqual(native.controller_types(data), (Batch, Cell))
            self.assertIs(comparison.lane(data), trial)
            self.assertFalse(any(parsed[k] for k in native.FLAGS))
            self.assertNotIn("compact_capture", data)

    def test_sources(self):
        files = trial.dependencies()
        self.assertTrue(all(p.is_file() for p in files))
        self.assertTrue(all(trial.HERE/f in files for f in (trial.PLAN, trial.ROUTE, trial.MAIN)))
        self.assertEqual(native.gates(self.pilot), native.gates(self.main))

    def test_route(self):
        self.assertTrue(comparison.requires_route(self.main))
        self.assertFalse(comparison.requires_route(self.pilot))
        with self.assertRaises(ValueError):
            comparison.ready(dict(contract=self.main), "missing", {}, self.pilot, {})

    def test_identity(self):
        for c in (self.pilot, self.main):
            lost = {k: v for k, v in c.items() if k != "study"}
            with self.assertRaises(ValueError):
                comparison.validate(lost, trial.HERE / (c["campaign_id"]+".json"))
        with self.assertRaises(ValueError):
            trial.declaration("creature_support_sweep_route_v3.json")

    def test_immutable(self):
        for name, value in (("core_sha256", "wrong"), ("seed", 5), ("outer_steps", 144),
                            ("training_data_authority", True), ("capture_mode", "compact_v1"),
                            ("maximum_worlds_per_batch", 8), ("safety_controls", []),
                            ("readback", self.pilot["readback"]), ("design_sha256", "wrong")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                trial.validate(dict(self.main, **{name: value}))

    def test_grid(self):
        for file, size, steps in ((trial.ROUTE, 16, 144), (trial.MAIN, 96, 288)):
            data = trial.declaration(file)
            cells, speeds, roles = trial.panel(file == trial.ROUTE)
            self.assertEqual(len(cells), size)
            self.assertEqual(data["outer_steps"], steps)
            self.assertEqual(len(set(x["cell_id"] for x in roles)), size)
            self.assertTrue(same_bits(roles, independent.identify(data, file == trial.ROUTE)))
            self.assertEqual(speeds, [(-.0045, .0045)[x["start"]] for x in roles])
            self.assertEqual(set(r["body"] for r in roles), {2} if size == 16 else {2, 4, 19})

    def test_slots(self):
        for pilot in (False, True):
            roles = trial.panel(pilot)[2]
            ids = {(v["body"], v["condition"], v["index"], v["start"]): i for i, v in enumerate(roles)}
            for (b, p, k, s), pos in ids.items():
                if k in (1, 5, 7):
                    other = ids[b, p, k-1, s]
                    self.assertEqual(pos % 4, other % 4)
                    self.assertNotEqual(pos // 4, other // 4)

    def test_swapped_power_or_role(self):
        for key in ("motor_effectiveness", "profile", "descriptor", "cell_id"):
            v = deepcopy(self.pilot)
            v["cells"][0][key] = None
            with self.assertRaises(ValueError):
                trial.validate(v)
            with self.assertRaises(AssertionError):
                independent.identify(v, True)

    def test_start_order(self):
        q = deepcopy(self.main)
        q["initial_lateral_velocities_m_s"].reverse()
        q["initial_lateral_velocities_m_s"][4] = .0
        with self.assertRaises(ValueError):
            trial.validate(q)
        with self.assertRaises(AssertionError):
            independent.identify(q, False)

    def test_wrong_assignment(self):
        q = deepcopy(self.main)
        q["cells"][3], q["cells"][2] = q["cells"][2], q["cells"][3]
        with self.assertRaises(AssertionError):
            independent.identify(q, False)
        with self.assertRaises(ValueError):
            trial.validate(q)

    def test_name(self):
        self.assertEqual(parse("amplitude_19_0_7_1"), (19, 0, 7, 1))
        for name in (None, "amplitude_9_0_7_1", "amplitude_19_0_8_1", "amplitude_2_0_4_1\n"):
            with self.assertRaises(ValueError):
                parse(name)

    def test_clock(self):
        for arm in range(8):
            for t in range(288):
                self.assertTrue(same_bits(level(arm, t), independent.amplitude(arm, t)))
        for i, first in ((5, .25), (7, .625)):
            self.assertEqual(level(i, 72), first)
            self.assertGreater(level(i, 73), first)
            self.assertLess(level(i, 135), 1.)
            self.assertEqual(level(i, 136), 1.)
            self.assertEqual(level(i-1, 287), first)

    def test_bad_clock(self):
        for args in ((True, 4), (0, False), (8, 25), (-1, 0), (5, 288), (5, -1)):
            with self.assertRaises(ValueError):
                level(*args)

    def test_public_request(self):
        cell = object.__new__(Cell)
        for k in range(8):
            cell.index = k
            expected = trial.wave.base.bridge._motion_command(93, "clocked")
            with patch.object(trial.wave.GaitCell, "check_observation", return_value={
                    "command": deepcopy(expected), "state": {"semantic_step": 93}}):
                actual = cell.check_observation({})["command"]
                self.assertTrue(same_bits(dict(expected, gait_amplitude=independent.amplitude(k, 93)), actual))

    def test_bad_provider_or_seed(self):
        for seed, clock, name in ((1, "clocked", 0), (trial.SEED, "other", 0), (trial.SEED, "clocked", 2)):
            with self.assertRaises(ValueError):
                Cell(None, dict(cell_id=f"amplitude_2_0_{name}_0", profile={"id": "joint_population_27"}),
                     seed=seed, phase_mode=clock)


def commands(arm, tick, value=.02, *, full=False):
    q = trial.wave.base.bridge._motion_command(tick, "clocked")
    q["gait_amplitude"] = independent.amplitude(arm, tick, full=full)
    source = trial.wave.PROVIDER if arm == 3 else trial.wave.base.PROVIDER_ID
    reply = None if arm == 2 else dict(provenance=dict(provider_id=source))
    return dict(request=dict(command=q, state=dict(semantic_step=tick)),
                resolution_request=dict(provider_request=dict(command=deepcopy(q)), provider_response=reply),
                resolution=dict(fallback_reason="provider_absent" if arm == 2 else "none", safe_no_actuation=False,
                                ordered_commands=[dict(applied_correction_rad_s=0. if arm == 2 else value)]*8))


def word(x):
    return dict(native_targets=[x]*8)


def hit(t):
    return dict(tick=t, directions=[1]*8)


class MemoryStream:
    def __init__(self, items, path=""):
        self.items = items
        self.path = path

    def __truediv__(self, name):
        return MemoryStream(self.items, self.path+"/"+name)

    def open(self, mode):
        if mode != "rb":
            raise ValueError(mode)
        return io.BytesIO(self.items[self.path])


def simulation_free(file=trial.ROUTE):
    c = native.declaration(trial.HERE/file)
    width, length = c["maximum_worlds_per_batch"], c["outer_steps"]
    full = c["study"] in ("amplitude_repeat_v2", "pair_clock_v1")
    cells, speeds, roles = trial.panel(True)
    batches = []
    items = {}
    for start in range(0, 16, width):
        name = f"batch_{start//width:03d}"
        indices = list(range(start, start+width))
        samples, rows, receipts = [], [], []
        for i in indices:
            k = roles[i]["index"]
            receipts.append(dict(cell_id=cells[i]["cell_id"], plans=length, opening=hit(0) if k >= 4 else None,
                                 restore=hit(73) if k in (5, 7) else None))
        for t in range(length):
            first = []
            for slot, i in enumerate(indices):
                v = roles[i]
                k = v["index"]
                q = commands(k, t, full=full)
                actual = [independent.amplitude(k, t, full=full)]*8
                q.update(native_targets=actual, cell=slot, outer_step=t,
                         binding=dict(cell_id=v["cell_id"], candidate_id=v["profile_id"]),
                         native_observation=dict(qvel=[0., speeds[i]], qpos=[0.]))
                rows.append(json.dumps(q))
                first.append(dict(before_qpos=[0.], before_qvel=[0., speeds[i]], ctrl=actual))
            for sub in range(5):
                for slot in range(width):
                    samples.append(json.dumps(dict(first[slot] if t+sub == 0 else {}, cell=slot, step=1+5*t+sub)))
        for key, data in (("trace", samples), ("controller", rows)):
            items[f"/native/{name}/{key}.jsonl"] = ("\n".join(data)+"\n").encode()
        batches.append(dict(batch_id=name, cell_indices=indices, audit=dict(amplitude_delivery=receipts)))
    audit = dict(batches=batches, ok=True, synthetic=False, gpu_worlds=16, metrics=[{}]*16,
                 reader_world_build_count=0, native_rows_verified=80*length, controller_rows_replayed=16*length,
                 readback=dict(reference_observations_checked=16*length))
    return MemoryStream(items), c, audit


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder, cls.data, cls.audit = simulation_free()

    def test_full_pilot(self):
        result = trial.coverage(self.folder, self.data, self.audit)
        self.assertEqual((result["controller_rows"], result["matched_repeats"], len(result["delivery"])), (2304, 2, 16))
        self.assertFalse(result["physical_acceptance_authority"])

    def test_partial_coverage(self):
        with self.assertRaises(ValueError):
            trial.coverage(self.folder, self.data, dict(self.audit, native_rows_verified=11519))

    def test_missing_effect(self):
        a = deepcopy(self.audit)
        row = next(x for g in a["batches"] for x in g["audit"]["amplitude_delivery"] if x["restore"])
        for v in (None, hit(72), hit(136), dict(tick=74, directions=[0]*8)):
            row["restore"] = v
            with self.assertRaises(ValueError):
                trial.coverage(self.folder, self.data, a)

    def test_corrupt_start_or_trace(self):
        for name, field in (("controller", "cell"), ("trace", "step")):
            items = self.folder.items.copy()
            path = f"/native/batch_000/{name}.jsonl"
            first, rest = items[path].split(b"\n", 1)
            items[path] = json.dumps(dict(json.loads(first), **{field: 99})).encode()+b"\n"+rest
            with self.assertRaises(ValueError):
                trial.coverage(MemoryStream(items), self.data, self.audit)

    def test_public_and_provider_commands(self):
        for k in range(8):
            trial.command(commands(k, 85), k, 85, [0.]*8)
            q = commands(k, 85)
            q["resolution_request"]["provider_request"]["command"]["gait_amplitude"] = .9
            with self.assertRaises(ValueError):
                trial.command(q, k, 85, [0.]*8)

    def test_wrong_slew_or_total(self):
        for prev, value in ((.0, .02001), (.25, .25001), (.0, float("nan"))):
            with self.assertRaises(ValueError):
                trial.command(commands(7, 85, value), 7, 85, [prev]*8)

    def test_fallback_and_veto(self):
        q = commands(6, 20, 0.)
        q["resolution"]["fallback_reason"] = "safe_no_actuation"
        with self.assertRaises(ValueError):
            trial.command(q, 6, 20, [0.]*8, pilot=False)
        q["resolution"]["safe_no_actuation"] = True
        self.assertEqual(trial.command(q, 6, 20, [.25]*8, pilot=False), [0.]*8)
        with self.assertRaises(ValueError):
            trial.command(q, 6, 20, [.25]*8)

    def test_signed_zero_and_float_words(self):
        for a, b in ((0., -.0), (-.0, 0.)):
            with self.assertRaises(ValueError):
                trial.event(word(a), word(b), 73, opening=False)
            with self.assertRaises(AssertionError):
                independent.native_event(word(a), word(b), 73)
        self.assertIsNone(trial.event(word(1.), word(1.+1.e-10), 73, opening=False))
        self.assertIsNone(independent.native_event(word(1.), word(1.+1.e-10), 73))

    def test_ramp_boundaries(self):
        for t in (73, 135):
            self.assertEqual(trial.event(word(.25), word(.5), t, opening=False), hit(t))
        for t in (0, 72, 136):
            with self.assertRaises(ValueError):
                trial.event(word(.25), word(.5), t, opening=False)
        for t, opening in ((0, True), (135, False)):
            with self.assertRaises(ValueError):
                trial.event(word(.25), word(.25), t, opening=opening)

    def test_probe_incomplete(self):
        probe = object.__new__(trial.Probe)
        probe.arm, probe.count, probe.opening, probe.restore, probe.name = 5, 144, hit(0), None, "example"
        with self.assertRaises(ValueError):
            probe.finish(144)
        probe.restore = hit(73)
        self.assertEqual(probe.finish(144)["plans"], 144)
        with self.assertRaises(ValueError):
            probe.finish(288)

    def test_unbound_solver(self):
        ctrl = dict(word(.5), native_observation=dict(qpos=[0.]*15, qvel=[0.]*14), cell=0, outer_step=0)
        trace = [dict(backend="gpu", cell=0, step=i+1, ctrl=[.5]*8, before_qpos=[0.]*15, before_qvel=[0.]*14,
                      qpos=[0.]*15, qvel=[0.]*14) for i in range(5)]
        for key, value in (("before_qpos", [1.]*15), ("step", 1), ("cell", 3), ("ctrl", [.51]*8)):
            rows = deepcopy(trace)
            rows[-1][key] = value
            with self.assertRaises(AssertionError):
                independent.window(ctrl, rows, 0, 0)


def sample(role, *, fail=False, dx=.24, early=.14):
    m = dict(minimum_height_m=.25, maximum_tilt_rad=.6000000000000001 if fail else .6,
             torso_contact_steps=0, safe_no_actuation_steps=0, ground_contact_steps=1, nonzero_force_steps=1,
             forward_displacement_m=dx, lateral_displacement_m=.02)
    return judge.episode(role, m, {"tilt": 10} if fail else {}, [early, .01])


class Screen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = trial.panel(False)[2]

    def panel(self, other=lambda v: False):
        rows = []
        for r in self.roles:
            gain = r["index"] == 4 and r["body"] == 2
            served = not r["condition"] or gain or other(r)
            rows.append(sample(r, fail=not served))
        return rows

    def checked(self, rows):
        result = judge.compare(rows)
        independent.verify_shortlist(rows, result)
        return result

    def test_lead_requires_confirmation(self):
        d = self.checked(self.panel())
        self.assertEqual(d["leads"], [4])
        self.assertFalse(d["confirmed_gain"] or d["automatic_adoption"])
        self.assertTrue(d["confirmation_required"])

    def test_no_motion_or_only_early(self):
        for full, prefix in ((.02, .02), (0., -.1), (.20, .21)):
            rows = self.panel()
            i = next(i for i, r in enumerate(rows) if r["index"] == 4 and r["body"] == 2 and r["condition"])
            rows[i] = sample(self.roles[i], dx=full, early=prefix)
            d = self.checked(rows)
            self.assertEqual(d["leads"], [])
            self.assertEqual(d["arms"][4]["without_progress"], [[2, 1]])

    def test_loss_on_different_body(self):
        rows = self.panel()
        i = next(i for i, v in enumerate(rows) if v["index"] == 4 and v["body"] == 19 and not v["condition"])
        rows[i] = sample(self.roles[i], fail=True)
        result = self.checked(rows)
        self.assertEqual(result["arms"][4]["lost"], [[19, 0]])
        self.assertEqual(result["leads"], [])

    def test_repeat_already_serves(self):
        result = self.checked(self.panel(lambda x: x["index"] == 1 and x["body"] == 2))
        self.assertEqual(result["leads"], [])
        self.assertEqual(result["pair_disagreement"], [[2, 1]])
        self.assertEqual(len(result["repeat_disagreement"]), 2)

    def test_keep_ties(self):
        result = self.checked(self.panel(lambda x: x["index"] in (5, 6) and x["body"] == 4))
        self.assertEqual(result["leads"], [4, 5, 6])

    def test_partial_pair(self):
        rows = self.panel()
        i = next(i for i, r in enumerate(rows) if r["index"] == 4 and r["body"] == 2 and r["condition"])
        rows[i] = sample(self.roles[i], fail=True)
        self.assertEqual(self.checked(rows)["leads"], [])

    def test_thresholds_and_ties(self):
        v = sample(self.roles[0])
        self.assertTrue(v["eligible"])
        m = dict(v["metrics"], minimum_height_m=.24999999999999997, maximum_tilt_rad=.6000000000000001,
                 torso_contact_steps=2, ground_contact_steps=0, nonzero_force_steps=0, safe_no_actuation_steps=1)
        row = judge.episode(self.roles[0], m, dict(tilt=3, height=3, torso_contact=5, safe_no_actuation=6), [.1, .1])
        self.assertEqual(row["first_ties"], ["height", "tilt"])
        self.assertEqual(len(row["failure_codes"]), 6)
        self.assertIsNone(row["velocity_error_m_s"])
        self.assertIsNone(row["post_velocity_error_m_s"])

    def test_no_observations_or_duplicate(self):
        rows = self.panel()
        for t in (rows[:-1], rows[1:]+[rows[1]], [dict(rows[0], start=True), *rows[1:]]):
            with self.assertRaises(ValueError):
                judge.compare(t)

    def test_breach_tamper(self):
        rows = self.panel()
        result = judge.compare(rows)
        result["leads"].append(6)
        with self.assertRaises(AssertionError):
            independent.verify_shortlist(rows, result)
        m = dict(rows[0]["metrics"], minimum_height_m=0.)
        with self.assertRaises(ValueError):
            judge.episode(self.roles[0], m, {}, [0., 0.])
        with self.assertRaises(ValueError):
            sample(self.roles[0], dx=float("nan"))
