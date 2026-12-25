"""No-world duration controls. Synthetic clocks never provide motion credit."""

from collections import Counter
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import unittest

import numpy as np

from creature_batch import bridge
import creature_comparison as lane
import creature_contact_reactions as reactions
import creature_end_pitch as earlier
import creature_native as native
import creature_pitch_duration as trial
import creature_tuck_outcomes as history
import check_creature_tuck_motion as motor
import check_creature_pitch_duration as other
from test_creature_tuck_motion import input_for
from test_creature_end_pitch import samples, select


def refs(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)
        cls.pilot, cls.main = [native.declaration(trial.HERE/trial.file(r)) for r in trial.ROLES]
        cls.data = [json.loads((trial.HERE/("creature_"+name+"_result_v1.json")).read_bytes())
                    for name in ("end_pitch", "pitch_turn", "pitch_crossing")]

    def test_antecedents(self):
        trial.premise(*self.data)
        self.assertEqual(trial.design()["pitches_degrees"], [20, 80])

    def test_changed_outcome(self):
        changed = deepcopy(self.data)
        changed[0]["decision"]["pitch_leads"].append(141)
        with self.assertRaises(ValueError):
            trial.premise(*changed)

    def test_changed_clock(self):
        changed = deepcopy(self.data)
        changed[-1]["decision"]["steep_active"]["events"]["shallow"]["common"] = 120
        with self.assertRaises(ValueError):
            trial.premise(*changed)

    def test_dependencies(self):
        names = set(trial.dependencies())
        self.assertTrue(all(p.is_file() for p in names))
        self.assertTrue(set(earlier.dependencies()) < names)
        for c in (self.pilot, self.main):
            self.assertIn(trial.HERE/trial.file(c["tuck_role"]), names)
            self.assertEqual(len(native.gates(c)), 32)
            self.assertEqual(sum(n for _, _, n in native.gates(c)), 666+trial.GATES[-1][2])
            self.assertTrue(reactions.enabled(c))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))

    def test_roles(self):
        for c in (self.pilot, self.main):
            role = c["tuck_role"]
            self.assertEqual(list(other.slots(role)), trial.assignments(role))
            motor.crosscheck_schedule(c, refs(c))
            for cell in c["cells"]:
                pair = earlier.declaration_for(role, cell["pose"], cell["slot"], cell["code"])
                self.assertEqual(pair, dict(cell, cell_id=pair["cell_id"]))
                if cell["code"] is not None:
                    self.assertEqual(cell["profile"]["half_period_steps"], 18)

    def test_slots(self):
        self.assertEqual(Counter((r["pose"], r["code"], r["slot"] % 4) for r in self.main["cells"]),
                         Counter((i, k, j) for i in range(8) for k in (None, 141, 135, 222) for j in range(4)))

    def test_aliased_path(self):
        with self.assertRaises(ValueError):
            lane.validate(trial.declaration("route"), earlier.HERE/earlier.file("route"))

    def test_conflicting_readers(self):
        with self.assertRaises(ValueError):
            motor.review(None, {}, "", self.path, pitch=True, duration=True)
        with self.assertRaises(ValueError):
            motor.retained_review(repeat=True, duration=True)

    def test_partial_read(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"main": ()}, "", self.path, duration=True)
        with self.assertRaises(ValueError):
            motor.review(None, {"route": ()}, "", self.path, synthetic=True, duration=True)

    def test_altered_binding(self):
        bindings = refs(self.main)
        bindings[-1]["cell_id"] = "old"
        with self.assertRaises(ValueError):
            motor.crosscheck_schedule(self.main, bindings)

    def test_preflight(self):
        for c, n in ((self.pilot, 32), (self.main, 128)):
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
            history.LongHistory(self.pilot["cells"][0], 0, trial).finish()

    def test_phase_and_motor(self):
        for item in self.pilot["cells"]:
            unit = trial.Cell(self.core, item, trial.SEED)
            try:
                pose = trial.checked(item)
                q, v = trial.reset(unit.creature, pose)
                self.assertEqual(v, [0.]*14)
                last = [0.]*8
                for t in range(264):
                    out = unit.step(input_for(unit, q, t))
                    last, _ = motor.independent_motor(out, q, unit.candidate, t, last, unit.creature)
                    self.assertEqual(out["native_targets"], last)
            finally:
                unit.close()


def bad_plan(key, value):
    def reject(self):
        v = trial.declaration("main")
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
        cls.cell = trial.declaration_for("main", 4, 1, 141)
        cls.case = trial.checked(cls.cell)
        item = trial.Cell(core, cls.cell, trial.SEED)
        try:
            cls.body, cls.bound = item.creature, item.binding
            q0, v = trial.reset(item.creature, cls.case)
            cls.initial = (q0, v)
            walker = history.LongHistory(cls.cell, 1, trial)
            stream = dict(controller=[], trace=[], reactions=[])
            q = q0
            for step in range(1, 1321):
                t = (step-1)//5
                if step%5 == 1:
                    cmd = dict(item.step(input_for(item, q, t)), cell=1, outer_step=t,
                               binding=cls.bound, native_observation=dict(qpos=q, qvel=v))
                    walker.command(cmd)
                    stream["controller"].append(cmd)
                next_q = list(q0)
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
                                self.initial, trial.SEED, duration=True)

    def test_full_decoding(self):
        self.assertEqual(self.review(self.logs, self.outcome), self.outcome)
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


def signals(g, initial=0.):
    return trial.metrics(initial, g, [], (.02, 1, 0, .7))


class Clocks(unittest.TestCase):
    def test_single_last_peak(self):
        value = signals([0.]*1319+[.8])
        self.assertEqual((value["peak_step"], value["subsequent_step"]), (1320, 1320))
        self.assertEqual(value["absolute_events"][2], [1320, 1320, 1320])
        self.assertEqual(value["cycle_ends"], [0.]*5+[.8])

    def test_initial_peak(self):
        g = [1.]*240+[0.]*1080
        m = signals(g)
        self.assertEqual((m["peak_step"], m["subsequent_step"], m["drawdown"]), (240, 241, 1.))
        self.assertEqual((m["first_below_240"], m["first_loss"]), (241, 241))
        self.assertEqual(m["absolute_events"][3], [1, 240, None])

    def test_earlier_peak_excluded(self):
        g = [1.]*239+[.02]*1081
        self.assertEqual(signals(g)["peak"], .02)

    def test_all_six(self):
        g = [i/2000 for i in range(1, 1321)]
        self.assertEqual(signals(g)["cycle_ends"], [.21, .3, .39, .48, .57, .66])
        self.assertIsNone(signals(g)["first_below_240"])

    def test_last_cycle_left_closed(self):
        g = [.2]*1320
        g[1138:1140] = [-.01, .001]
        self.assertEqual(signals(g)["final_floor"], .001)

    def test_last_cycle_right_closed(self):
        self.assertEqual(signals([.6]*1319+[.1])["final_floor"], .1)

    def test_renewed_gain(self):
        g = [0., .3, .1]+[.3]*1317
        self.assertEqual(signals(g)["absolute_events"][0], [2, 1320, 4])

    def test_strict_loss(self):
        g = [0.]*240+[-.00001]*1079+[-.0000101]
        self.assertEqual(signals(g)["first_below_240"], 1320)

    def test_nonfinite(self):
        for x in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                signals([x]+[.1]*1319)

    def test_extra_solve(self):
        for n in (239, 240, 1319, 1321):
            with self.assertRaises(ValueError):
                signals([0.]*n)

    def test_extra_stance(self):
        for interval in ([264], [0, 0], [4, 2], [-1], [False]):
            with self.assertRaises(ValueError):
                trial.metrics(0., [.1]*1320, interval, (.02, 1, 0, .7))


def panel(role="main"):
    data = []
    for v in samples(role):
        start = dict(v, cell_id=v["cell_id"].replace("pitch_", "duration_"), first={}, minimum_step=120, seed=trial.SEED)
        gain = start["final_gain"]
        final = gain+.06 if v["pitch_degrees"] == 80 and v["code"] is not None else gain
        clock = dict(at_240=gain, cycle_ends=[final]*6, final_floor=final, peak=final, peak_step=420,
                     subsequent=final, subsequent_step=420, closest=[.02, 1, 0, .7])
        data.append(dict(start, prefix=start, minimum_step=240, final_gain=final, duration=clock))
    return data


def loss(row, value):
    row.update(minimum=value, minimum_step=250)


class Decisions(unittest.TestCase):
    def decide(self, data):
        native_score = trial.assess(data)
        self.assertTrue(motor.strict(native_score, other.independent_assessment(data)))
        self.assertFalse(native_score["physical_acceptance_authority"] or native_score["qualification_authority"])
        return native_score

    def test_technical_role(self):
        c = trial.coverage_metrics(panel("route"), True)
        self.assertEqual([c[k] for k in ("commands", "steps", "active", "brakes")], [8448, 42240, 24, 8])
        self.assertEqual(c["prefix"]["commands"], 1536)

    def test_both_controls(self):
        c = trial.coverage_metrics(panel(), False)
        self.assertEqual([c[k] for k in ("commands", "steps", "active", "brakes")], [33792, 168960, 96, 32])
        self.assertTrue(c["complete"])

    def test_short_prefix(self):
        data = panel("route")
        data[1]["prefix"]["first_command_change"] = None
        with self.assertRaises(ValueError):
            trial.coverage_metrics(data, True)

    def test_two_distinct_decisions(self):
        d = self.decide(panel())
        self.assertEqual(d["persistent"], [141, 135, 222])
        self.assertEqual(d["progress"], d["persistent"])
        self.assertEqual(d["prefix"]["pitch_leads"], d["persistent"])

    def test_late_loss(self):
        rows = panel()
        loss(select(rows), -.02)
        d = self.decide(rows)
        self.assertEqual(d["prefix"]["pitch_leads"], [141, 135, 222])
        self.assertEqual(d["persistent"], [135, 222])
        self.assertEqual(d["progress"], [135, 222])

    def test_strict_final(self):
        rows = panel()
        r = select(rows)
        r["duration"]["final_floor"] = r["duration"]["at_240"]
        d = self.decide(rows)
        self.assertIn(141, d["persistent"])
        self.assertNotIn(141, d["progress"])

    def test_later_joint_crossing(self):
        rows = panel()
        r = select(rows, 6, 222, 3)
        r.update(vetoes=["joint"], admissible=False, first_joint_veto=dict(step=1320, slots=[2]))
        r["duration"]["closest"] = [-.0001, 1320, 2, .7201]
        d = self.decide(rows)
        self.assertNotIn(222, d["persistent"])
        self.assertIn(222, d["prefix"]["pitch_leads"])

    def test_later_vetoed_brake(self):
        rows = panel()
        r = select(rows, 5, None, 2)
        r.update(vetoes=["joint"], admissible=False, first_joint_veto=dict(step=1222, slots=[3]))
        r["duration"]["closest"] = [-.0001, 1222, 3, 1.1001]
        self.assertEqual(self.decide(rows)["persistent"], [141, 135, 222])

    def test_prefix_versus_later(self):
        rows = panel()
        r = select(rows)
        r["prefix"]["minimum"] = -.02
        d = self.decide(rows)
        self.assertNotIn(141, d["prefix"]["pitch_leads"])
        self.assertIn(141, d["persistent"])

    def test_absolute_rule(self):
        rows = panel()
        loss(select(rows), .07)
        d = self.decide(rows)
        self.assertTrue(d["followup"]["arms"][5]["sustained"])
        self.assertNotIn(141, d["persistent"])

    def test_raw_control_included(self):
        rows = panel()
        r = select(rows, 4, None, 3)
        r.update(minimum=.15, final_gain=.15, admissible=False, first_joint_veto=dict(step=265), vetoes=["joint"])
        r["prefix"]["final_gain"] = .15
        r["duration"].update(at_240=.15, cycle_ends=[.15]*6, peak=.15, subsequent=.15, final_floor=.15,
                             closest=[-.01, 265, 4, -.73])
        d = self.decide(rows)
        self.assertEqual(d["persistent"], [])
        self.assertEqual(d["followup"]["strongest_raw_brake"][4], .15)

    def test_veto_ignored(self):
        rows = panel()
        r = select(rows)
        r["prefix"].update(vetoes=["joint"], admissible=False, first_joint_veto=dict(step=240))
        for fn in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                fn(rows)

    def test_roster(self):
        rows = panel()
        for data in (rows[:-1], rows+[rows[0]], rows[::-1]):
            for fn in (trial.assess, other.independent_assessment):
                with self.assertRaises(ValueError):
                    fn(data)

    def test_pilot_veto(self):
        a = panel("route")
        a[0]["target_contact"] = False
        with self.assertRaises(ValueError):
            trial.coverage_metrics(a, True)


def invalid_metric(field, x):
    def reject(self):
        rows = panel()
        select(rows)["duration"][field] = x
        for fn in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                fn(rows)
    return reject


for name, invalid in dict(at_240=.149, peak_step=239, subsequent_step=1321, peak=-1., final_floor=.29,
                          closest=[-.01, 500, 0, .73], cycle_ends=[.2]*6, subsequent=-.2).items():
    setattr(Decisions, "test_changed_"+name, invalid_metric(name, invalid))


if __name__ == "__main__":
    unittest.main()
