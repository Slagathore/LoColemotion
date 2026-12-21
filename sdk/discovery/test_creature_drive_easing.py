"""Joint-specific catch transitions, delivery and paired grades. No native starts."""

import collections
from copy import deepcopy
import itertools
import math
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import creature_drive_easing as study
import creature_drive_permit as permit
import creature_easing_readback as reader
import creature_righting_sequence as sequence
import creature_catch_curve as curve
import creature_righting as righting
from creature_batch import bridge
import creature_control_points as points_policy
import test_creature_restoring_search as restoring_tests
from test_portable_search import _fixture
from creature_point_history import encode
from test_creature_drive_delay import row
from test_creature_drive_stagger import inert_history, synthetic as base_windows
from test_creature_drive_support import Stream, observed
import creature_point_native as worker


def inputs(rows, arm, side):
    item, = [r for r in rows if r["start"] == "inverted" and r["timing"] == arm
             and r["sign"] == side and not r["repeat"]]
    return item


def command(points, index, clock):
    phase = points[index]
    previous = clock["held_pose"]
    values = [v if clock["elapsed"] >= phase["limb_delay_steps"][i//2] else previous[i]
              for i, v in enumerate(phase["pose"])]
    candidate = dict(phases=points)
    if curve.enabled(candidate):
        curve.apply(candidate, dict(phase_id=phase["id"], normalized_targets=values,
                                    state_after=dict(phase=index, elapsed=clock["elapsed"]+1, held_pose=previous)))
    return values


def control_rows(role):
    times = [0, 92, 168, 238]
    points = role["declaration"]["profile"]["phases"]
    records = []
    for tick in range(480):
        index = max(i for i, start in enumerate(times) if start <= tick)
        skill = "active" if tick < 336 else "brake" if tick < 360 else "stand"
        clock = dict(elapsed=tick-times[index], held_pose=points[index-1]["pose"])
        values = command(points, index, clock)
        clock["elapsed"] += 1
        decision = dict(phase_id=points[index]["id"], normalized_targets=values, state_after=clock)
        records.append(dict(outer_step=tick, skill=skill, command=dict(resolution=dict(phase="rest", sequence=decision))))
    return records


class Opening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = study.schedule(True)
        cls.main = study.schedule(False)

    def setUp(self):
        self.role = deepcopy(inputs(self.route, "dual_ease", 1))
        self.profile = self.role["declaration"]["profile"]
        self.catch = self.profile["phases"][2]

    def test_both_schedules(self):
        for route, rows, totals in ((True, self.route, (17, 4926, 24630)), (False, self.main, (104, 49920, 249600))):
            self.assertEqual(permit.total(route, study), totals)
            self.assertEqual(sum(r["decisions"] for r in rows), totals[1])
            self.assertEqual(len({r["declaration"]["cell_id"] for r in rows}), len(rows))
            self.assertEqual(encode(rows), encode(list(reader.source_roles(route))))

    def test_gate(self):
        self.assertEqual(permit.gates(study)[:-1], permit.gates(study.previous))
        for name in ("sdk2-drive-easing-route-v1", "sdk2-drive-easing-v1"):
            self.assertIs(worker.authority(name), permit)
            self.assertIs(permit.select(name), study)
        with self.assertRaises(ValueError):
            permit.select("sdk2-drive-easing-v2")

    def test_unchanged_before_catch(self):
        for now, old in zip(self.main, study.previous.schedule(False), strict=True):
            a, b = now["declaration"]["profile"], old["declaration"]["profile"]
            if now["timing"] == "anchor":
                self.assertEqual(a, b)
            else:
                altered = deepcopy(a)
                altered["phases"][2] = b["phases"][2]
                self.assertEqual(encode(altered), encode(b))
                self.assertEqual(a["phases"][2]["limb_delay_steps"], [0]*4)
                self.assertEqual(a["phases"][2]["pose"], b["phases"][2]["pose"])

    def test_assignment(self):
        for sign in study.SIGNS:
            combinations = set()
            for name in study.ARMS:
                x = inputs(self.route, name, sign)["declaration"]["profile"]
                self.assertEqual(sorted(study.axes(name, sign)), reader.selected(name, sign))
                combinations.add(righting.behavior_key(x))
            self.assertEqual(len(combinations), 4)

    def test_bad_side_or_factor(self):
        for pair in (("hip_ease", True), ("hip_ease", 0), ("both_late", 1), ("immediate", 2)):
            for fn in (reader.selected, study.axes):
                with self.assertRaises(ValueError):
                    fn(*pair)

    def test_mask(self):
        for bad in (None, True, [], [0], [1, 1], [4, 0], [2, 6], [1, 4], [False, 4], [0, 4.0], [0, 1, 2, 3]):
            self.catch["quadratic_catch_axes"] = bad
            with self.assertRaises(ValueError):
                righting.profile(self.profile)

    def test_clock(self):
        for key, bad in (("limb_delay_steps", [12, 0, 0, 0]), ("minimum_hold_steps", 23),
                         ("id", "late"), ("ramp_decisions", 12)):
            item = deepcopy(self.profile)
            item["phases"][2][key] = bad
            with self.assertRaises(ValueError):
                righting.profile(item)

    def test_shifted_phase(self):
        for i in (0, 1, 3, 4):
            item = deepcopy(self.profile)
            item["phases"][i]["quadratic_catch_axes"] = [0, 4]
            with self.assertRaises(ValueError):
                righting.profile(item)

    def test_drive_or_sign(self):
        a, b = self.profile["phases"][:2]
        for item in (dict(self.profile, axis_body=[1., 0., 0.]),
                     dict(self.profile, phases=[a, dict(b, limb_delay_steps=[0]*4), *self.profile["phases"][2:]])):
            with self.assertRaises(ValueError):
                righting.profile(item)

    def test_original_actuator_contract_remains_exact(self):
        from creature_native import ROOT, declaration
        declaration(ROOT / "sdk/discovery/creature_response_probe_v3.json")
        base = deepcopy(self.profile)
        del base["response_search"]
        with self.assertRaises(ValueError):
            sequence.profile(base)
        reference = deepcopy(inputs(self.route, "immediate", 1)["declaration"]["profile"])
        del reference["response_search"]
        self.assertEqual(sequence.profile(reference), righting.profile(reference))
        self.assertEqual(sequence.behavior_key(reference), righting.behavior_key(reference))

    def test_successor_owns_its_inputs(self):
        own = righting.profile(self.profile)
        self.assertEqual(encode(own), encode(self.profile))
        self.catch["quadratic_catch_axes"].clear()
        self.assertEqual(own["phases"][2]["quadratic_catch_axes"], [0, 1, 4, 5])
        with self.assertRaises(ValueError):
            righting.profile(self.profile)

    def test_catch_boundary_through_scalar_controller(self):
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        self.template = _fixture(core)["provider_request"]["state"]
        restoring_tests.RestoringTrajectoryControls.setUp(self)
        for side, role in itertools.product(study.SIGNS, study.ARMS):
            policy = points_policy.Policy(core, inputs(self.route, role, side))
            self.addCleanup(policy.close)
            cell = policy.controller
            points = cell.candidate["phases"]
            cell.sequence_state = dict(phase=1, elapsed=points[1]["maximum_hold_steps"],
                                       cycle=0, held_pose=points[0]["pose"][:])
            initial = encode(cell.candidate)
            for tick in range(24):
                item, native = restoring_tests.RestoringTrajectoryControls.inputs(self, cell, tick)
                item["state"]["base_pose_world"]["orientation_xyzw"] = dict(x=1., y=0., z=0., w=0.)
                record = policy.step(item, native)["command"]["resolution"]["sequence"]
                expected = reader.clock_targets(points, role, side, "catch", tick)
                self.assertEqual(encode(record["normalized_targets"]), encode(expected))
                self.assertEqual(cell.sequence_state["elapsed"], tick+1)
            self.assertEqual(encode(cell.candidate), initial)
            item, native = restoring_tests.RestoringTrajectoryControls.inputs(self, cell, 24)
            item["state"]["base_pose_world"]["orientation_xyzw"] = dict(x=0., y=0., z=0., w=1.)
            item["state"]["base_pose_world"]["position_m"]["y"] = cell.creature["compiled"]["geometry"]["initial_torso_center_y_m"]
            record = policy.step(item, native)["command"]["resolution"]["sequence"]
            self.assertEqual((record["normalized_targets"], cell.sequence_state["phase"]), ([0.]*8, 0))

    def test_invalid_extension_clock(self):
        for tick in (0, -1, True, 1.0):
            with self.assertRaises(ValueError):
                curve.apply(self.profile, dict(phase_id="catch", state_after=dict(phase=2, elapsed=tick)))

    def test_full_curve_and_exact_return(self):
        for role in self.main:
            if role["timing"] == "anchor":
                continue
            p = role["declaration"]["profile"]["phases"]
            for n in range(24):
                clock = dict(elapsed=n, held_pose=p[1]["pose"])
                v = command(p, 2, clock)
                q = reader.clock_targets(p, role["timing"], role["sign"], "catch", n)
                self.assertEqual(encode(v), encode(q))
                if n >= 11:
                    self.assertEqual(encode(v), encode(p[2]["pose"]))
                self.assertEqual(clock["elapsed"], n)

    def test_actual_clock(self):
        for arm, sign in itertools.product(study.ARMS, study.SIGNS):
            role = inputs(self.route, arm, sign)
            file = Stream(control_rows(role))
            with patch.object(reader, "load", return_value=role):
                second = reader.clocks(file, arm, sign)
            self.assertEqual(study.requested(file, role), second)
            self.assertEqual(second["catch"], 841)

    def reject(self, values):
        stream = Stream(values)
        with self.assertRaises(ValueError):
            study.requested(stream, self.role)
        with patch.object(reader, "load", return_value=self.role), self.assertRaises(ValueError):
            reader.clocks(stream, "dual_ease", 1)

    def test_one_word(self):
        for tick in (167, 168, 173, 178, 179, 180):
            values = control_rows(self.role)
            pose = values[tick]["command"]["resolution"]["sequence"]["normalized_targets"]
            pose[0] = math.nextafter(pose[0], math.inf)
            self.reject(values)

    def test_linear_forgery(self):
        values = control_rows(self.role)
        a, b = [p["pose"][4] for p in self.profile["phases"][1:3]]
        values[168]["command"]["resolution"]["sequence"]["normalized_targets"][4] = a + (b-a)/12
        self.reject(values)

    def test_paused_clock(self):
        values = control_rows(self.role)
        values[171]["command"]["resolution"]["sequence"]["state_after"]["elapsed"] -= 1
        self.reject(values)

    def test_held_pose(self):
        values = control_rows(self.role)
        values[169]["command"]["resolution"]["sequence"]["state_after"]["held_pose"] = [0.]*8
        self.reject(values)

    def test_truncated_history(self):
        self.reject(control_rows(self.role)[:-1])


class Delivery(unittest.TestCase):
    def verify(self, want, event=None, starts=None, change=None, marks=None):
        for sign, (left, right) in itertools.product(study.SIGNS, study.EDGES):
            phase = dict(windup=1, drive=461, catch=841, withdraw=1191)
            peer = dict(phase, **(marks or {}))
            allowed = study.axes(left, sign) ^ study.axes(right, sign)
            changes = dict(command=841, prepared=842, force=841)
            changes.update(event or {})
            axes = sorted(allowed)
            ticks = [841 if k in axes else None for k in range(8)]
            if starts:
                starts(ticks, axes)
            if change:
                change(axes)
            self.assertIs(study.delivered(phase, peer, changes, axes, ticks, allowed, 461), want)
            self.assertIs(reader.arrival(461, {left:phase, right:peer}, changes, axes, ticks, (left, right), sign), want)

    def test_exact_opening(self):
        self.verify(True)

    def test_earlier_divergence(self):
        for name in ("state", "command", "force", "prepared", "contact"):
            self.verify(False, event={name:840})

    def test_tied_prepared_state(self):
        self.verify(False, event={"prepared":841})

    def test_late_motor(self):
        self.verify(False, starts=lambda t, a: t.__setitem__(a[-1], 846), change=lambda x: x.pop())

    def test_omitted_axis(self):
        self.verify(False, starts=lambda t, a: t.__setitem__(a[0], None))

    def test_no_numeric_change(self):
        self.verify(False, change=lambda x: x.clear())

    def test_clock_shift(self):
        for q in (dict(drive=466), dict(catch=846), dict(withdraw=960), dict(windup=6)):
            self.verify(False, marks=q)


def clocks(i, sign):
    original = base_windows(i, sign)
    original["observations"] = dict(zip(study.ARMS, original["observations"].values(), strict=True))
    for item, (a, b) in zip(original["edges"], study.EDGES, strict=True):
        mask = study.axes(a, sign) ^ study.axes(b, sign)
        item.update(left=a, right=b, changed=sorted(mask), axes=[841 if k in mask else None for k in range(8)])
    return original


class Scores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = study.schedule(False)
        cls.baseline = study.execute(False, row)
        cls.observed = [clocks(i, sign) for i in range(8) for sign in study.SIGNS]

    def setUp(self):
        self.history = deepcopy(self.observed)
        self.worker = deepcopy(self.baseline)

    def count(self):
        prod = study.outcome(self.worker, self.history)
        groups, refs = collections.defaultdict(list), collections.defaultdict(list)
        for spec, value in zip(self.specs, self.worker["reports"], strict=True):
            if spec["timing"] == "anchor":
                refs[spec["body"], spec["label"]].append(value)
            else:
                groups[spec["index"], spec["timing"]].append(value)
        other = reader.decide(study.design()["programs"], groups, refs, self.history)
        self.assertEqual(encode(prod), encode(other))
        self.assertEqual((len(prod["comparisons"]), len(prod["windows"])), (12, 288))
        return prod

    def retain(self, arm):
        for rec in self.history:
            if rec["index"] in (0, 1):
                rec["observations"][arm] = deepcopy(inert_history(rec["sign"], True))

    def test_specificity(self):
        for on, off in (("hip", "knee"), ("knee", "hip")):
            self.setUp()
            self.retain(on + "_ease")
            self.assertFalse(self.count()[on + "_specific"])
            self.retain("dual_ease")
            result = self.count()
            self.assertTrue(result[on + "_specific"])
            self.assertFalse(result[off + "_specific"])

    def test_veto(self):
        self.retain("hip_ease")
        self.retain("dual_ease")
        self.worker["reports"][0]["nonconvergence"] = 1
        self.assertFalse(self.count()["hip_specific"])

    def test_sign_pair_loss(self):
        self.retain("dual_ease")
        self.retain("knee_ease")
        self.history[0] = deepcopy(self.observed[0])
        self.assertFalse(self.count()["knee_specific"])

    def test_first_interval_only(self):
        self.retain("dual_ease")
        report = self.history[0]["observations"]["dual_ease"]
        report["extended"]["rotated"] -= 1
        with self.assertRaises(ValueError):
            self.count()

    def test_preserve_terminal(self):
        for spec, grade in zip(self.specs, self.worker["reports"], strict=True):
            if spec["timing"] == "immediate" and spec["index"] == 0:
                grade.update(terminal=300, longest=300, eligible=True)
        result = self.count()
        self.assertEqual(result["terminal_pairs"]["immediate"], [0])
        self.assertEqual(result["requires_confirmation"]["immediate"], [0])

    def test_two_sign_peak(self):
        for spec, grade in zip(self.specs, self.worker["reports"], strict=True):
            if spec["timing"] == "dual_ease" and spec["index"] == 0:
                grade["peak"] = 17.
                self.history[int(spec["sign"] == -1)]["observations"]["dual_ease"]["peak"]["peak_angle"] = 17.
        self.assertEqual(self.count()["peak_leads"]["dual_ease"], [0])


class RetainedSeries:
    """Inert records. One flag can alter only the history at or just before C."""

    def __init__(self, role, fault):
        self.role = role
        self.fault = fault if role["timing"] == "dual_ease" else None

    def __truediv__(self, filename):
        if filename == "role.json":
            return self.role
        if filename == "control.jsonl":
            return Stream(control_rows(self.role))
        if filename != "solves.jsonl":
            raise AssertionError(filename)
        side = self.role["sign"]
        sample = observed((3, 7) if side == 1 else (5, 9))
        sample["qpos"][4] *= side
        active = study.axes(self.role["timing"], side)
        series = []
        for i in range(1, 2401):
            ctrl = [float(k in active and i >= 841) for k in range(8)]
            prior = [0.0] * 14
            if self.fault == "late" and 841 <= i < 846:
                ctrl[max(active)] = 0.
            if self.fault == "stale" and i == 841:
                prior[2] = 1e-25
            if self.fault == "early" and i == 840:
                ctrl[min(active)] = 1e-25
            series.append(dict(sample, step=i, time_s=i/600, ctrl=ctrl, actuator_force_nm=ctrl,
                               qvel=[0.0]*14, before_qvel=prior, before_qpos=sample["qpos"]))
        return Stream(series)


class CompleteHistories(unittest.TestCase):
    def compare(self, sign, fault=None):
        route = study.schedule(True)
        inputs_by_arm = {k: inputs(route, k, sign) for k in study.ARMS}
        paths = {k: RetainedSeries(v, fault) for k, v in inputs_by_arm.items()}
        a = dict(index=0, **study.history(paths, inputs_by_arm, sign))
        with patch.object(reader, "load", side_effect=lambda value: value):
            b = reader.contrasts(paths, sign, 0)
        self.assertEqual(encode(a), encode(b))
        study.validate_contrast(a, 0, sign)
        self.assertEqual(len(a["edges"]), 6)
        self.assertEqual(a["delivered"], fault is None)
        return a

    def test_positive_exposure(self):
        self.assertEqual(self.compare(1)["edges"][2]["changed"], [0, 1, 4, 5])

    def test_negative_exposure(self):
        self.assertEqual(self.compare(-1)["edges"][2]["changed"], [2, 3, 6, 7])

    def test_command_late(self):
        self.assertEqual(self.compare(-1, "late")["edges"][2]["axes"][7], 846)

    def test_prepared_speed(self):
        self.assertEqual(self.compare(1, "stale")["edges"][2]["first"]["prepared"], 841)

    def test_before_catch(self):
        self.assertEqual(self.compare(-1, "early")["edges"][2]["first"]["command"], 840)
