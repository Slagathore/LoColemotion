"""Adversarial schedule, force, motion and ranking checks with no solver calls."""

import math
import os
from pathlib import Path
import unittest

import check_creature_tuck_motion as replay
from creature_batch import bridge
import creature_tuck_motion as trial
import creature_tuck_outcomes as evaluate
from test_creature_tuck_motion import input_for


def panels():
    data = {}
    for role in replay.ORDER:
        group = data[role] = []
        for pose, slot, code in trial.assignments(role):
            value = 0. if code is None else .03
            group.append(dict(pose=pose, slot=slot, code=code, minimum=value, final_gain=.05,
                              gain_120=.06, gain_79=.08, admissible=True, vetoes=[],
                              cell_id=f"tuck_{role}_{pose}_{slot:03d}", seed=trial.SEED))
    return data


def synthetic_force():
    collision = dict(geom=[0, 2], native_index=0, position_m=[.1, .2, 0.],
                     frame=[0., 0., 1., 1., 0., 0., 0., 1., 0.])
    reaction = dict(efc_address=[0, 1, 2, -1], dim=3, native_index=0, force_world=[1., 0., 10., 0., 0., 0.])
    return (dict(contacts=[collision]), dict(schema_version="locolemotion_contact_reactions_v1",
            sampling_stage="completed_step_before_next_prepare", cone=1, contacts=[reaction],
            constraint_force=[10., 1.]+[0.]*126, center_of_mass=[0., 0., .2]))


class Outcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.decl = trial.declaration_for("route", 0, 1, 0)
        cell = trial.Cell(core, cls.decl, seed=trial.SEED)
        cls.body, cls.binding = cell.creature, cell.binding
        cls.case = trial.checked(cls.decl)
        q, v = trial.impact.reset(cls.body, cls.case)
        cls.initial = q, v
        cls.logs = logs = dict(controller=[], trace=[], reactions=[])
        try:
            for t in range(48):
                command = cell.step(input_for(cell, q, t))
                command.update(cell=0, outer_step=t, native_observation=dict(qpos=q, qvel=v))
                logs["controller"].append(command)
                for u in range(5):
                    step = t*5+u+1
                    native = dict(backend="gpu", cell=0, step=step, time_s=step/600., qpos=q, before_qpos=q,
                                  qvel=v, before_qvel=v, overflow=0, warnings=[], contacts=[],
                                  ctrl=[evaluate.f32(x) for x in command["native_targets"]])
                    load = dict(schema_version="locolemotion_contact_reactions_v1", cell=0, step=step,
                                time_s=step/600., binding=cls.case["binding"], cone=1,
                                sampling_stage="completed_step_before_next_prepare", contacts=[],
                                center_of_mass=[0., 0., .2], constraint_force=[0.]*128,
                                generalized_constraint_force=[0.]*14)
                    logs["trace"].append(native)
                    logs["reactions"].append(load)
        finally:
            cell.close()

    def history(self):
        h = evaluate.History(self.decl, 0)
        for t, cmd in enumerate(self.logs["controller"]):
            h.command(cmd)
            for k in range(5*t, 5*t+5):
                h.solve(self.logs["trace"][k], self.logs["reactions"][k])
        return h

    def test_two_readers_no_contact(self):
        row = self.history().finish()
        self.assertEqual(row["vetoes"], ["initial_load"])
        self.assertEqual(replay.replay_one(self.decl, self.case, self.body, self.binding,
                         self.logs, row, self.initial), row)

    def test_changed_score(self):
        row = dict(self.history().finish(), minimum=.1)
        with self.assertRaises(ValueError):
            replay.replay_one(self.decl, self.case, self.body, self.binding, self.logs, row, self.initial)

    def test_safe_command_is_veto(self):
        h = self.history()
        h.passive.append(2)
        self.assertIn("safe_no_actuation", h.finish()["vetoes"])

    def test_brief_peak_is_not_floor(self):
        h = self.history()
        h.gains[118] = -.9
        h.gains[119] = .02
        h.gains[120] = -.1
        h.gains[-1] = .5
        self.assertEqual(h.finish()["minimum_step"], 121)
        self.assertEqual(h.finish()["minimum"], -.1)

    def test_inclusive_start(self):
        h = self.history()
        h.gains[119] = -.01
        self.assertEqual(h.finish()["minimum_step"], 120)

    def test_inclusive_end(self):
        h = self.history()
        h.gains[239] = -.02
        self.assertEqual(h.finish()["minimum_step"], 240)

    def test_no_command_change(self):
        h = self.history()
        h.first_change = None
        self.assertIn("unchanged", h.finish()["vetoes"])

    def test_reject_missing_final_step(self):
        h = self.history()
        h.steps -= 1
        with self.assertRaises(ValueError):
            h.finish()

    def test_changed_force_sample(self):
        native, reaction = synthetic_force()
        reaction["constraint_force"][0] = .3
        with self.assertRaises(ValueError):
            replay.decoded(reaction, native)

    def test_invalid_address(self):
        native, reaction = synthetic_force()
        reaction["contacts"][0]["efc_address"][2] = 128
        with self.assertRaises(ValueError):
            replay.decoded(reaction, native)

    def test_reversed_force(self):
        native, reaction = synthetic_force()
        self.assertEqual(evaluate.loaded(native, reaction)[0], [2])
        self.assertEqual(replay.decoded(reaction, native)[0], [2])
        native["contacts"][0]["geom"].reverse()
        self.assertEqual(evaluate.loaded(native, reaction)[0], [])
        self.assertEqual(replay.decoded(reaction, native)[0], [])

    def test_initial_target_edges(self):
        edge = dict(bodies=[8], error_m=.00005, signed_arm_m=1.e-8)
        self.assertFalse(evaluate.at_hip(edge, 3))
        edge["signed_arm_m"] = 1.01e-8
        self.assertTrue(evaluate.at_hip(edge, 3))
        self.assertFalse(evaluate.at_hip(dict(edge, bodies=[8, 9]), 3))
        self.assertFalse(evaluate.at_hip(dict(edge, error_m=.00005001), 3))

    def test_first_contact_location(self):
        q = self.initial[0]
        native, reaction = synthetic_force()
        p = (evaluate.quat_vector(q[3:7], evaluate.ANCHORS[19])+q[:3]).tolist()
        native["contacts"][0]["position_m"] = p
        bodies, pts = evaluate.loaded(native, reaction)
        hit = evaluate.target(self.case, 3, q, reaction, bodies, pts)
        other = replay.first_impact(self.case, self.body, 3, {"before_qpos": q}, reaction,
                                    *replay.decoded(reaction, native))
        self.assertTrue(replay.agree_impact(hit, other))
        self.assertEqual(hit["error_m"], 0.)

    def test_strict_joint_guard(self):
        q = list(self.initial[0])
        q[7], q[14] = -.72, 1.1
        self.assertEqual(evaluate.violations(q), [])
        q[7] = math.nextafter(q[7], -math.inf)
        q[14] = math.nextafter(q[14], math.inf)
        self.assertEqual(evaluate.violations(q), [0, 7])

    def test_force_clock(self):
        h = evaluate.History(self.decl, 0)
        h.command(self.logs["controller"][0])
        with self.assertRaises(ValueError):
            h.solve(self.logs["trace"][0], self.logs["reactions"][1])

    def test_motor_readback(self):
        h = evaluate.History(self.decl, 0)
        h.command(self.logs["controller"][0])
        with self.assertRaises(ValueError):
            h.solve(dict(self.logs["trace"][0], ctrl=[0.]*8), self.logs["reactions"][0])

    def test_missing_reactions(self):
        h = self.history()
        with self.assertRaises(ValueError):
            replay.replay_one(self.decl, self.case, self.body, self.binding,
                              dict(self.logs, reactions=self.logs["reactions"][:-1]), h.finish(), self.initial)

    def test_bad_control_clock(self):
        h = evaluate.History(self.decl, 0)
        with self.assertRaises(ValueError):
            h.command(self.logs["controller"][1])

    def test_wrong_control_binding(self):
        h = evaluate.History(self.decl, 0)
        with self.assertRaises(ValueError):
            h.command(dict(self.logs["controller"][0], binding={}))

    def test_pilot_coverage(self):
        rows = [dict(code=v, hip_contact=True, first_command_change=0 if v is not None else None)
                for _, _, v in trial.assignments("route")]
        self.assertTrue(evaluate.coverage(rows, True)["complete"])
        rows[0]["hip_contact"] = False
        with self.assertRaises(ValueError):
            evaluate.coverage(rows, True)
        rows[0]["hip_contact"] = True
        rows[1]["first_command_change"] = None
        with self.assertRaises(ValueError):
            evaluate.coverage(rows, True)


class Ranking(unittest.TestCase):
    def test_two_rankings_and_final_tie(self):
        data = panels()
        result = evaluate.rank(data)
        self.assertEqual(result, replay.independent_rank(data))
        self.assertEqual(result["repeat"], [0, 1, 2])
        self.assertEqual(result["leads"], list(range(243)))

    def test_raw_brake_cannot_be_dropped(self):
        data = panels()
        data["front_near"][0].update(minimum=.04, vetoes=["joint"], admissible=False)
        result = evaluate.rank(data)
        self.assertEqual(result["leads"], [])
        self.assertEqual(result["strongest_raw_brake"][0], .04)
        self.assertEqual(result, replay.independent_rank(data))

    def test_joint_veto_on_one_pose(self):
        data = panels()
        item = next(row for row in data["rear_side"] if row["code"] == 0)
        item.update(vetoes=["joint"], admissible=False)
        result = evaluate.rank(data)
        self.assertNotIn(0, result["leads"])
        self.assertEqual(result["ranking"][-1]["code"], 0)
        self.assertEqual(result["repeat"], [1, 2, 3])
        self.assertEqual(result, replay.independent_rank(data))

    def test_no_admissible_body_set(self):
        data = panels()
        for item in data["rear_near"]:
            item.update(vetoes=["joint"], admissible=False)
        result = evaluate.rank(data)
        self.assertEqual(result["repeat"], [])
        self.assertEqual(result["leads"], [])
        self.assertEqual(len(result["ranking"]), 243)

    def test_epsilon_equality(self):
        data = panels()
        data["rear_side"][1]["minimum"] = .00001
        self.assertNotIn(data["rear_side"][1]["code"], evaluate.rank(data)["leads"])

    def test_missing_pose(self):
        data = panels()
        del data["front_near"]
        for rank in (evaluate.rank, replay.independent_rank):
            with self.assertRaises(ValueError):
                rank(data)

    def test_missing_brake(self):
        data = panels()
        data["front_side"].pop(0)
        with self.assertRaises(ValueError):
            evaluate.rank(data)

    def test_repeated_program(self):
        data = panels()
        data["rear_side"][1]["code"] = data["rear_side"][2]["code"]
        for rank in (evaluate.rank, replay.independent_rank):
            with self.assertRaises(ValueError):
                rank(data)

    def test_false_eligibility(self):
        data = panels()
        data["front_side"][12]["vetoes"].append("joint")
        with self.assertRaises(ValueError):
            evaluate.rank(data)

    def test_wrong_seed(self):
        data = panels()
        data["rear_near"][12]["seed"] = 0
        with self.assertRaises(ValueError):
            evaluate.rank(data)

    def test_nonfinite(self):
        data = panels()
        for value in (math.inf, -math.inf, math.nan):
            data["front_near"][2]["minimum"] = value
            with self.assertRaises(ValueError):
                evaluate.rank(data)

    def test_terminal_before_code(self):
        data = panels()
        for group in data.values():
            for row in group:
                if row["code"] == 99:
                    row["final_gain"] = .09
        result = evaluate.rank(data)
        self.assertEqual(result["repeat"], [99, 0, 1])
        self.assertEqual(result, replay.independent_rank(data))
