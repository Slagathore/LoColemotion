"""No-world ascent controls. Synthetic clocks never provide motion credit."""

from collections import Counter
from copy import deepcopy
import os
from pathlib import Path
import unittest

import numpy as np

from creature_batch import bridge
import creature_comparison as lane
import creature_contact_reactions as reactions
import creature_pitch_duration as earlier
import creature_native as native
import creature_pitch_landing as trial
import creature_tuck_outcomes as history
import check_creature_tuck_motion as motor
import check_creature_pitch_landing as other
from test_creature_tuck_motion import input_for


def sensed_input(unit, q, t):
    message = input_for(unit, q, t)
    w, x, y, z = q[3:7]
    # Simulate the separate single precision matrix prepared by the host.
    frame = np.array([
        1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y),
        2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x),
        2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)], dtype=np.float32).tolist()
    message["state"]["base_pose_world"]["orientation_xyzw"] = bridge._quaternion_xyzw(
        bridge._canonical_rotation(frame))
    return message, dict(qpos=q, xmat=[[1., 0., 0., 0., 1., 0., 0., 0., 1.], frame])


def refs(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)
        cls.all = [native.declaration(trial.HERE/trial.file(r)) for r in trial.ROLES]
        cls.pilot, cls.main = cls.all[:2]

    def test_antecedents(self):
        spec = trial.design()
        self.assertEqual(spec["sequence"], list(other.SEQUENCE))
        self.assertEqual(len(spec["antecedents"]), 9)
        self.assertEqual(spec["grid"]["codes"], [1000, 1215])

    def test_grid(self):
        self.assertEqual(len(trial.GRID), 216)
        for limb in (0, 3):
            actions = set()
            for k in range(1000, 1216):
                a, t, pose = trial.program(k, limb)
                self.assertTrue(motor.strict((a, t, pose), other.decode(k, limb)))
                self.assertTrue(max(map(abs, pose)) <= .9)
                actions.add((a, t, tuple(pose)))
            self.assertEqual(len(actions), 216)

    def test_all_control_roles(self):
        for limb in (0, 3):
            for k in other.CONTROLS:
                self.assertEqual(trial.program(k, limb), (k, None, None))

    def test_reject_code(self):
        for k in (0, 142, False, 222., 999, 1216, 1000., "1000"):
            with self.assertRaises(ValueError):
                trial.program(k, 0)
            with self.assertRaises(ValueError):
                other.decode(k, 0)

    def test_reject_limb(self):
        for limb in (-1, 1, 2, False, 0.):
            with self.assertRaises(ValueError):
                trial.program(1111, limb)
            with self.assertRaises(ValueError):
                other.decode(1111, limb)

    def test_pilot(self):
        for p in range(4, 8):
            codes = [cell["code"] for cell in self.pilot["cells"] if cell["pose"] == p]
            self.assertEqual(codes[:4], other.CONTROLS)
            choices = [other.decode(k, 0) for k in codes[4:]]
            self.assertEqual({t for _, t, _ in choices}, {.04, .1, .16})
            self.assertEqual({a for a, _, _ in choices}, {141, 135, 222})
            self.assertEqual({g[1] for _, _, g in choices}, {0., .8})
            for index in (0, 4):
                self.assertTrue(min(g[index] for _, _, g in choices) < 0 < max(g[index] for _, _, g in choices))

    def test_roles(self):
        for c in self.all:
            role = c["tuck_role"]
            self.assertEqual(other.slots(role), trial.assignments(role))
            motor.crosscheck_schedule(c, refs(c))
            self.assertEqual(lane.requires_route(c), role != "route")
            self.assertTrue(all(d["pose"] >= 4 for d in c["cells"]))

    def test_slots(self):
        for c in self.all[1:]:
            self.assertEqual(Counter(r["code"] for r in c["cells"]),
                             Counter(range(1000, 1216)) + Counter(other.CONTROLS*10))
            for k in other.CONTROLS:
                self.assertEqual(sorted(Counter(r["slot"]%4 for r in c["cells"] if r["code"] == k).values()),
                                 [2, 2, 3, 3])

    def test_dependencies(self):
        names = set(trial.dependencies())
        self.assertTrue(all(p.is_file() for p in names))
        self.assertTrue(set(earlier.dependencies()) < names)
        for c in self.all:
            self.assertIn(trial.HERE/trial.file(c["tuck_role"]), names)
            self.assertEqual(len(native.gates(c)), 33)
            self.assertEqual(sum(n for _, _, n in native.gates(c)), 747+trial.GATES[-1][2])
            self.assertTrue(reactions.enabled(c))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))

    def test_aliased_path(self):
        with self.assertRaises(ValueError):
            lane.validate(trial.declaration("route"), earlier.HERE/earlier.file("route"))

    def test_conflicting_readers(self):
        with self.assertRaises(ValueError):
            motor.review(None, {}, "", self.path, pitch=True, landing=True)
        with self.assertRaises(ValueError):
            motor.retained_review(repeat=True, landing=True)

    def test_partial_read(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"main": ()}, "", self.path, landing=True)
        with self.assertRaises(ValueError):
            motor.review(None, {"route": ()}, "", self.path, synthetic=True, landing=True)

    def test_altered_binding(self):
        bindings = refs(self.main)
        bindings[-1]["cell_id"] = "old"
        with self.assertRaises(ValueError):
            motor.crosscheck_schedule(self.main, bindings)

    def test_preflight(self):
        for c, n in ((self.pilot, 32), (self.all[-1], 256)):
            report = native.preflight(c, self.path)
            self.assertEqual([g["cell_indices"] for g in report["batches"]], [list(range(i, i+4)) for i in range(0, n, 4)])
            self.assertEqual((report["world_build_count"], report["solver_steps"]), (0, 0))

    def test_old_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, self.main["cells"][1], earlier.SEED)

    def test_no_mixed_programs(self):
        c = deepcopy(self.main)
        c["cells"][1]["profile"]["half_period_steps"] = 24
        with self.assertRaises(ValueError):
            other.crosscheck(c, refs(self.main))
        with self.assertRaises(ValueError):
            trial.checked(c["cells"][1])

    def test_no_short_drill(self):
        with self.assertRaises(ValueError):
            trial.Record(self.pilot["cells"][0], 0, trial).finish()

    def test_planning(self):
        for item in self.pilot["cells"]:
            unit = trial.Cell(self.core, item, trial.SEED)
            try:
                case, code = trial.checked(item), item["code"]
                start, _ = trial.reset(unit.creature, case)
                check = other.Replay(case, code) if code not in other.CONTROLS else None
                last = [0.]*8
                for t in range(51):
                    q = list(start)
                    if t in (11, 20):
                        q[3:7] = [.8, .6, 0., 0.]
                    message, sensor = sensed_input(unit, q, t)
                    out = unit.plan(message)
                    self.assertEqual(unit.step_index, t)
                    self.assertEqual(unit.previous, last)
                    self.assertEqual(unit.latch, 11 if check and t > 11 else None)
                    if t in (0, 11, 12, 20):
                        self.assertTrue(motor.strict(out, unit.plan(message)))
                    proposal = unit.candidate
                    if check:
                        measured = dict(out, native_observation=sensor)
                        proposal = check.changed(measured, q, t, last, unit.creature)
                        if t == 0:
                            for field in ("matrix", "request", "up"):
                                broken = deepcopy(measured)
                                if field == "matrix":
                                    broken["native_observation"]["xmat"][1] = sensor["xmat"][0]
                                elif field == "request":
                                    broken["request"]["state"]["base_pose_world"]["orientation_xyzw"]["x"] += .001
                                else:
                                    broken["resolution"]["observed_up_dot"] += 1.e-8
                                with self.subTest(field=field, code=code), self.assertRaises(ValueError):
                                    other.Replay(case, code).changed(broken, q, t, last, unit.creature)
                        self.assertEqual(out["resolution"]["landing"]["latch"], 11 if t >= 11 else None)
                    else:
                        self.assertNotIn("landing", out["resolution"])
                    last, _ = motor.independent_motor(out, q, proposal, t, last, unit.creature)
                    unit.commit(out)
                if check:
                    self.assertTrue(check.differences)
                    self.assertGreaterEqual(check.differences[0]["command"], 11)
                    with self.assertRaises(ValueError):
                        check.summary()
            finally:
                unit.close()

    def test_crossed_latch(self):
        cell = self.pilot["cells"][4]
        unit = trial.Cell(self.core, cell, trial.SEED)
        try:
            q, _ = trial.reset(unit.creature, trial.checked(cell))
            cmd = unit.plan(input_for(unit, q, 0))
            cmd["resolution"]["landing"]["latch"] = 0
            with self.assertRaises(ValueError):
                unit.commit(cmd)
            self.assertEqual(unit.step_index, 0)
        finally:
            unit.close()


def bad_plan(key, value):
    def reject(self):
        v = trial.declaration("front_near")
        v[key] = value
        with self.assertRaises(ValueError):
            trial.validate(v)
    return reject


for field, invalid in dict(outer_steps=48, seed=earlier.SEED, study=earlier.STUDY, tuck_role="route", decision={},
                           capture_mode="compact", timestep_s=.001, internal_steps_per_outer=4, maximum_worlds_per_batch=8,
                           post_worker={}, compact_capture={}, righting_spec={}, admission={}, tuck_reactions={},
                           loaded_reactions={}, mode="route_ghost", campaign_id="creature_end_pitch_main_v1").items():
    setattr(Inputs, "test_reject_"+field, bad_plan(field, invalid))


def bad_cell(key, value):
    def reject(self):
        v = dict(self.main["cells"][1])
        v[key] = value
        with self.assertRaises(ValueError):
            trial.checked(v)
    return reject


for k, v in dict(cell_id="pitch_main_0_001", role="route", pose=True, slot=False, code=222,
                 profile={}, descriptor={}, motor_effectiveness=[.75]*8).items():
    setattr(Inputs, "test_cell_"+k, bad_cell(k, v))


class Capture(unittest.TestCase):
    """Drive both readers with explicit records. No physical start or forecast."""

    @classmethod
    def setUpClass(cls):
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.cell = trial.declaration_for("route", 4, 4, 1000)
        cls.case = trial.checked(cls.cell)
        item = trial.Cell(core, cls.cell, trial.SEED)
        try:
            cls.body, cls.bound = item.creature, item.binding
            q0, v = trial.reset(item.creature, cls.case)
            cls.initial = (q0, v)
            walker = trial.Record(cls.cell, 1, trial)
            stream = dict(controller=[], trace=[], reactions=[])
            q = q0
            for step in range(1, 1321):
                t = (step-1)//5
                if step%5 == 1:
                    message, sensor = sensed_input(item, q, t)
                    cmd = dict(item.step(message), cell=1, outer_step=t,
                               binding=cls.bound, native_observation=dict(sensor, qvel=v))
                    walker.command(cmd)
                    stream["controller"].append(cmd)
                next_q = list(q0)
                if step == 55:
                    next_q[3:7] = [.8, .6, 0., 0.]
                if step == 241:
                    next_q[7] = -.7201
                if 500 <= step < 700:
                    next_q[2:7] = [1., 1., 0., 0., 0.]
                record = dict(step=step, cell=1, time_s=step/600, contacts=[])
                sample = dict(record, before_qpos=q, before_qvel=v, qpos=next_q, qvel=v, backend="gpu",
                              ctrl=[history.f32(x) for x in cmd["native_targets"]], overflow=False, warnings=[])
                load = dict(record, schema_version=reactions.SCHEMA, binding=cls.case["binding"],
                            sampling_stage=reactions.POLICY["sampling_stage"], cone=1, center_of_mass=[0.]*3,
                            constraint_force=[0.]*128, generalized_constraint_force=[0.]*14)
                walker.solve(sample, load)
                stream["trace"].append(sample)
                stream["reactions"].append(load)
                q = next_q
            cls.logs, cls.outcome = stream, walker.finish()
        finally:
            item.close()

    def review(self, logs, proposed):
        return motor.replay_one(self.cell, self.case, self.body, self.bound, logs, proposed,
                                self.initial, trial.SEED, duration=True, landing=True)

    def test_full_decoding(self):
        self.assertEqual(self.review(self.logs, self.outcome), self.outcome)
        self.assertEqual(self.outcome["landing"]["latch"], 11)
        self.assertTrue(self.outcome["landing"]["delivered"])
        self.assertEqual(self.outcome["vetoes"], ["initial_load", "joint"])
        self.assertEqual(self.outcome["prefix"]["vetoes"], ["initial_load"])

    def test_single_solve_breach(self):
        self.assertEqual(self.outcome["first_joint_veto"]["step"], 241)
        self.assertEqual(self.outcome["joint_limit_steps"], 1)
        self.assertEqual(self.outcome["duration"]["closest"][1:3], [241, 0])
        self.assertIsNone(self.outcome["prefix"]["first_joint_veto"])

    def test_stance(self):
        self.assertEqual(self.outcome["duration"]["stance_changes"], [[0, False], [100, True], [140, False]])
        self.assertEqual(self.outcome["duration"]["absolute_events"][3], [500, 699, None])

    def test_truncated(self):
        for stream in self.logs:
            with self.assertRaises(ValueError):
                self.review(dict(self.logs, **{stream: self.logs[stream][:-1]}), self.outcome)

    def test_terminal_corruption(self):
        wrong = dict(self.logs)
        wrong["trace"] = self.logs["trace"][:-1]+[dict(self.logs["trace"][-1], ctrl=[99.]*8)]
        with self.assertRaises(ValueError):
            self.review(wrong, self.outcome)

    def test_wrong_prefix(self):
        early = dict(self.outcome["prefix"], vetoes=[])
        with self.assertRaises(ValueError):
            self.review(self.logs, dict(self.outcome, prefix=early))

    def test_later_omission(self):
        with self.assertRaises(ValueError):
            self.review(self.logs, dict(self.outcome, first_joint_veto=None))

    def test_ignored_stance(self):
        with self.assertRaises(ValueError):
            self.review(self.logs, dict(self.outcome, duration=dict(self.outcome["duration"], stance_commands=0)))

    def test_dropped_switch(self):
        with self.assertRaises(ValueError):
            self.review(self.logs, dict(self.outcome, landing=None))


def damaged_signal(field, value):
    def reject(self):
        commands = self.logs["controller"][:]
        cmd = deepcopy(commands[11])
        cmd["resolution"]["landing"][field] = value
        commands[11] = cmd
        with self.assertRaises(ValueError):
            self.review(dict(self.logs, controller=commands), self.outcome)
    return reject


for field, value in dict(code=1111, opening=222, level=.16, latch=10, changed=[99], original=[99.]*8).items():
    setattr(Capture, "test_signal_"+field, damaged_signal(field, value))


def panel(role, schedule=other.slots, seed=trial.SEED, label="landing"):
    data = []
    for p, slot, code in schedule(role):
        active = code is not None
        trial_value = code not in other.CONTROLS
        gain = .125 if active else 0.
        end = .25 if trial_value else gain
        prefix = dict(cell_id=f"{label}_{role}_{p}_{slot:03d}", seed=seed, pose=p, slot=slot, code=code,
                      pitch_degrees=80, initial_up=0., first={}, first_command_change=0 if active else None,
                      target_contact=True, vetoes=[], admissible=True, minimum_step=120, minimum=gain,
                      gain_79=gain, gain_120=gain, final_gain=gain)
        time = dict(at_240=gain, cycle_ends=[end]*6, final_floor=end, peak=end, peak_step=420,
                    subsequent=end, subsequent_step=420, closest=[.02, 1, 0, .7])
        r = dict(prefix, prefix=prefix, duration=time, minimum_step=240, final_gain=end, vetoes=[])
        if trial_value:
            opening, level, _ = other.decode(code, 0)
            first = dict(command=47, indices=[0], old=[0.]*8, actual=[1.]+[0.]*7)
            r["landing"] = dict(opening=opening, level=level, latch=46, first=first, count=1, delivered=True)
        data.append(r)
    return data


def grid():
    return {role: panel(role) for role in other.SEQUENCE[1:]}


def select(panels, code=1000, role="rear_side"):
    return next(r for r in panels[role] if r["code"] == code)


def change_last(r, value):
    r["duration"].update(final_floor=value, cycle_ends=[value]*6, peak=value, subsequent=value)
    r.update(final_gain=value)


class Decisions(unittest.TestCase):
    def decide(self, panels):
        report = trial.assess(panels)
        self.assertTrue(motor.strict(report, other.independent_assessment(panels)))
        self.assertFalse(report["physical_acceptance_authority"] or report["qualification_authority"])
        return report

    def test_route(self):
        c = trial.coverage_metrics(panel("route"), True)
        self.assertEqual((c["worlds"], c["brakes"], c["variants"], c["delivered"]), (32, 4, 16, 16))
        self.assertEqual((c["commands"], c["steps"]), (8448, 42240))

    def test_main(self):
        for role in other.SEQUENCE[1:]:
            c = trial.coverage_metrics(panel(role), False)
            self.assertEqual((c["worlds"], c["brakes"], c["variants"], c["delivered"]), (256, 10, 216, 216))
            self.assertEqual((c["commands"], c["steps"]), (67584, 337920))

    def test_all_pass(self):
        r = self.decide(grid())
        self.assertEqual(r["screen_leads"], list(range(1000, 1216)))
        self.assertEqual(r["top_three"], [1000, 1001, 1002])

    def test_larger_worst_margin(self):
        rows = grid()
        for role in rows:
            change_last(select(rows, 1003, role), .5)
        r = self.decide(rows)
        self.assertEqual(r["top_three"], [1003, 1000, 1001])

    def test_weakest_pose_counts(self):
        rows = grid()
        change_last(select(rows), .2)
        self.assertEqual(self.decide(rows)["ranking"][-1]["code"], 1000)

    def test_one_loss(self):
        rows = grid()
        select(rows).update(minimum=0., minimum_step=301)
        r = self.decide(rows)
        self.assertEqual(r["ranking"][-1]["finish"], 3)
        self.assertEqual(r["screen_leads"], list(range(1001, 1216)))

    def test_early_zero(self):
        rows = grid()
        select(rows)["prefix"]["minimum"] = 0.
        self.assertEqual(self.decide(rows)["ranking"][-1]["local"], 3)

    def test_early_exact(self):
        rows = grid()
        select(rows)["prefix"]["minimum"] = .00001
        self.assertEqual(self.decide(rows)["ranking"][-1]["local"], 3)

    def test_long_exact(self):
        rows = grid()
        select(rows)["minimum"] = .00001
        self.assertEqual(self.decide(rows)["ranking"][-1]["local"], 3)

    def test_stronger_last_control(self):
        rows = grid()
        change_last(select(rows, 222), .25)
        r = self.decide(rows)
        self.assertFalse(r["screen_leads"])
        self.assertEqual(r["ranking"][0]["local"], 4)
        self.assertEqual(r["ranking"][0]["finish"], 3)

    def test_self_comparison(self):
        rows = grid()
        select(rows)["duration"]["at_240"] = select(rows)["prefix"]["final_gain"] = .25
        self.assertNotIn(1000, self.decide(rows)["screen_leads"])

    def test_late_veto(self):
        rows = grid()
        r = select(rows)
        r.update(admissible=False, vetoes=["joint"])
        r["duration"]["closest"][0] = -.001
        self.assertEqual(self.decide(rows)["ranking"][-1]["admissible"], 3)

    def test_vetoed_control(self):
        rows = grid()
        old = select(rows, 141)
        old.update(admissible=False, vetoes=["joint"])
        old["duration"]["closest"][0] = -.001
        change_last(old, .30001)
        self.assertFalse(self.decide(rows)["screen_leads"])

    def test_late_switch(self):
        rows = grid()
        r = select(rows)
        r.update(admissible=False, vetoes=["late_or_missing_switch"])
        r["landing"].update(delivered=False)
        r["landing"]["first"]["command"] = 48
        self.assertNotIn(1000, self.decide(rows)["screen_leads"])

    def test_missed_switch(self):
        rows = grid()
        r = select(rows)
        r.update(admissible=False, vetoes=["late_or_missing_switch"])
        r["landing"].update(delivered=False, count=0, latch=None, first=None)
        self.assertEqual(self.decide(rows)["ranking"][-1]["local"], 3)

    def test_missing_pose(self):
        rows = grid()
        rows.pop("front_near")
        for check in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                check(rows)

    def test_mixed_roles(self):
        rows = grid()
        rows["rear_side"] = rows["front_side"]
        for check in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                check(rows)

    def test_duplicate(self):
        rows = grid()
        rows["front_near"][5] = rows["front_near"][4]
        for check in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                check(rows)

    def test_missing_control(self):
        rows = grid()
        rows["rear_side"].pop()
        for check in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                check(rows)

    def test_invalid_switch(self):
        rows = grid()
        select(rows)["landing"]["first"]["command"] = 48
        with self.assertRaises(ValueError):
            trial.assess(rows)


def bad_route(index, key, value):
    def reject(self):
        pilot = panel("route")
        pilot[index][key] = value
        with self.assertRaises(ValueError):
            trial.coverage_metrics(pilot, True)
    return reject


for key, value in dict(admissible=False, seed=12, slot=1, code=123, pose=5, target_contact=False,
                       pitch_degrees=20, first_command_change=99, minimum_step=120, landing={}).items():
    setattr(Decisions, "test_pilot_"+key, bad_route(0, key, value))


def bad_delivery(key, value):
    def reject(self):
        pilot = panel("route")
        pilot[4]["landing"][key] = value
        with self.assertRaises(ValueError):
            trial.coverage_metrics(pilot, True)
    return reject


for key, value in dict(opening=222, level=.16, latch=48, first=None, count=264, delivered=False).items():
    setattr(Decisions, "test_pilot_delivery_"+key, bad_delivery(key, value))
