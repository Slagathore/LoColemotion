"""No-world controls for pitch placement, guarded commands and paired outcomes."""

from collections import Counter
from copy import deepcopy
from itertools import product
import json
import math
import os
from pathlib import Path
import unittest

import numpy as np

from creature_batch import bridge, compile_creature
import creature_comparison as lane
import creature_contact_reactions as reactions
import creature_end_pitch as trial
import creature_native as native
import creature_tuck_repeat as prior
import creature_tuck_outcomes as history
import check_creature_tuck_motion as motor
import check_creature_end_pitch as other
from test_creature_tuck_motion import input_for


def refs(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)
        cls.pilot, cls.main = [native.declaration(trial.HERE/trial.file(r)) for r in trial.ROLES]
        cls.repeat = json.loads((trial.HERE/"creature_tuck_repeat_result_v1.json").read_bytes())
        cls.pitches = json.loads((trial.HERE/"creature_end_support_result_v1.json").read_bytes())
        cls.cases = other.placements()
        cls.bodies = [compile_creature(cls.core, role["declaration"]["descriptor"], [1]*8) for role in cls.cases]

    def test_antecedents(self):
        trial.precedents(self.repeat, self.pitches)
        self.assertEqual(trial.design()["pitches_degrees"], [20, 80])

    def test_stale_motion(self):
        r = deepcopy(self.repeat)
        r["scored_rows"][1]["minimum"] = -1.
        with self.assertRaises(ValueError):
            trial.precedents(r, self.pitches)

    def test_changed_geometry(self):
        g = deepcopy(self.pitches)
        g["decision"]["nominated"] = 35
        with self.assertRaises(ValueError):
            trial.precedents(self.repeat, g)

    def test_dependencies(self):
        paths = set(trial.dependencies())
        self.assertTrue(all(p.is_file() for p in paths))
        self.assertTrue(set(prior.dependencies()) <= paths)
        for c in [self.pilot, self.main]:
            self.assertIn(trial.HERE/trial.file(c["tuck_role"]), paths)
            self.assertEqual(len(native.gates(c)), 31)
            self.assertEqual(sum(n for _, _, n in native.gates(c)), 586+trial.GATES[-1][2])
            self.assertTrue(reactions.enabled(c))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))
        self.assertFalse(lane.requires_route(self.pilot))
        self.assertTrue(lane.requires_route(self.main))

    def test_main_order(self):
        order = trial.assignments("main")
        found = Counter((p, label, i%4) for p, i, label in order)
        self.assertEqual(found, dict.fromkeys(product(range(8), (None, 141, 135, 222), range(4)), 1))
        self.assertEqual([p for p, s, k in order if s == 0], [0, 4, 5, 1, 2, 6, 7, 3])

    def test_independent_schedule(self):
        for c in (self.main, self.pilot):
            self.assertEqual(list(other.slots(c["tuck_role"])), trial.assignments(c["tuck_role"]))
            motor.crosscheck_schedule(c, refs(c))

    def test_old_role(self):
        with self.assertRaises(ValueError):
            trial.file("front_side")
        with self.assertRaises(ValueError):
            list(other.slots("front_side"))

    def test_aliased_path(self):
        with self.assertRaises(ValueError):
            lane.validate(trial.declaration("route"), trial.HERE/prior.file("route"))

    def test_compound_identity(self):
        with self.assertRaises(ValueError):
            reactions.enabled(dict(self.pilot, study=prior.STUDY))
        with self.assertRaises(ValueError):
            lane.lane(dict(self.main, study=None))

    def test_no_expanded_input(self):
        with self.assertRaises(ValueError):
            trial.expand(dict(self.pilot))

    def test_partial_owners(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"main": ()}, "", self.path, pitch=True)
        with self.assertRaises(ValueError):
            motor.review(None, {"route": ()}, "", self.path, synthetic=True, pitch=True)

    def test_mixed_reader(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"route": ()}, "", self.path, pitch=True, repeat=True)
        with self.assertRaises(ValueError):
            motor.retained_review(repeat=True, pitch=True)

    def test_unmatched_profiles(self):
        c = deepcopy(self.main)
        c["cells"][48]["profile"]["position_gain_s_inv"] = 999
        with self.assertRaises(ValueError):
            other.crosscheck(c, refs(self.main))

    def test_unmatched_binding(self):
        bound = refs(self.main)
        bound[4], bound[20] = bound[20], bound[4]
        with self.assertRaises(ValueError):
            other.crosscheck(self.main, bound)

    def test_preflight(self):
        for c, n in ((self.pilot, 32), (self.main, 128)):
            r = native.preflight(c, self.path)
            self.assertEqual([g["cell_indices"] for g in r["batches"]], [list(range(i, i+4)) for i in range(0, n, 4)])
            self.assertEqual((r["world_build_count"], r["solver_steps"]), (0, 0))

    def test_exact_low_control(self):
        for i in range(4):
            body, case = self.bodies[i], self.cases[i]
            self.assertEqual(trial.reset(body, case), trial.impact.reset(body, case))
            self.assertEqual(trial.reset(body, case)[0][7:], trial.reset(body, self.cases[i+4])[0][7:])

    def test_clearance(self):
        for i, case in enumerate(self.cases):
            b = self.bodies[i]
            item = other.check_reset(b, case, *trial.reset(b, case))
            self.assertEqual(item["geometry"], [2, 2, 8, 8, 1, 1, 8, 8][i])
            self.assertAlmostEqual(item["clearance"], .005, places=12)
            self.assertGreater(item["gap"], 1.e-8)

    def test_near_low_start_difference(self):
        for low, high in ((0, 4), (2, 6)):
            projected = [history.up(trial.reset(self.bodies[i], self.cases[i])[0]) for i in (low, high)]
            self.assertGreater(projected[0]-projected[1], .09)

    def test_wrong_pitch(self):
        case = self.cases[6]
        with self.assertRaises(ValueError):
            trial.reset(self.bodies[6], dict(case, pitch_degrees=79))
        with self.assertRaises(ValueError):
            other.check_reset(self.bodies[6], case, *trial.impact.reset(self.bodies[6], case))

    def test_inconsistent_role(self):
        with self.assertRaises(ValueError):
            trial.reset(self.bodies[2], dict(self.cases[2], arm="straight"))

    def test_overlap(self):
        from actuation_recovery_mechanics import RigidTree
        body = self.bodies[4]
        tree = RigidTree(body["compiled"]["morphology"]["morphology_spec"])
        tree.bodies[-1]["collision"]["radius_m"] = 1.5
        with self.assertRaises(ValueError):
            other.separation(tree, trial.reset(body, self.cases[4])[0][7:])

    def test_motor_continuity(self):
        for item in self.pilot["cells"]:
            unit = trial.Cell(self.core, item, trial.SEED)
            try:
                pose = trial.checked(item)
                q, v = trial.reset(unit.creature, pose)
                self.assertEqual(v, [0.]*14)
                last = [0.]*8
                for t in range(48):
                    out = unit.step(input_for(unit, q, t))
                    last, _ = motor.independent_motor(out, q, unit.candidate, t, last, unit.creature)
                    self.assertEqual(out["native_targets"], last)
                self.assertEqual(history.History(item, item["slot"], trial).bound, unit.binding)
            finally:
                unit.close()

    def test_native_arrays(self):
        bodies = [self.bodies[d["pose"]] for d in self.pilot["cells"]]
        q, v = native.initial_arrays(bodies, self.pilot)
        self.assertEqual(q.shape, (32, 15))
        self.assertEqual(v.shape, (32, 14))
        for i, cell in enumerate(self.pilot["cells"]):
            angles, _ = trial.reset(bodies[i], self.cases[cell["pose"]])
            self.assertEqual(q[i].tolist(), np.asarray(angles, np.float32).tolist())
            self.assertFalse(np.any(v[i]))

    def test_bad_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, self.main["cells"][2], prior.SEED)

    def test_edge(self):
        b, case = self.bodies[5], self.cases[5]
        q, _ = trial.reset(b, case)
        pts = [q[:3] + history.quat_vector(q[3:7], (trial.FRONT_BOX[0], trial.FRONT_BOX[1], z)) for z in (-.06, .06)]
        self.assertLess(trial.corner_error(q, [(p, 1.) for p in pts]), 1.e-12)
        self.assertEqual(other.box_error(b, q, pts), 0.)
        pts[0][0] += .00006
        self.assertGreater(other.box_error(b, q, pts), .00005)
        self.assertGreater(trial.corner_error(q, [(p, 1.) for p in pts]), .00005)

    def test_contact_policy(self):
        for i, case in enumerate(self.cases):
            geom = (2, 2, 8, 8, 1, 1, 8, 8)[i]
            impact = dict(bodies=[geom], error_m=5e-5, signed_arm_m=1.1e-8)
            target, m = trial.contact_grade(case, impact)
            self.assertTrue(target and m["target_contact"])
            self.assertEqual(m["torso_contact"], geom == 1)
            self.assertEqual(m["hip_contact"], geom > 1)
            for bad in (None, dict(impact, bodies=[1, 2]), dict(impact, bodies=[3]),
                        dict(impact, signed_arm_m=1.e-8), dict(impact, error_m=.000050001)):
                self.assertFalse(trial.contact_grade(case, bad)[0])

    def test_motion_projected_arm(self):
        b, case = self.bodies[4], self.cases[4]
        q, _ = trial.reset(b, case)
        point = history.quat_vector(q[3:7], trial.FRONT_BOX) + q[:3]
        reaction = dict(center_of_mass=[0., -.2, .1])
        measured = history.target(case, 19, q, reaction, [1], [(point, 5.)])
        checked = motor.first_impact(case, b, 19, dict(before_qpos=q), reaction, [1], [point], [5.])
        self.assertTrue(motor.agree_impact(measured, checked))
        self.assertAlmostEqual(checked["signed_arm_m"], (point[1]+.2)*math.cos(math.radians(80)), places=9)


def change(key, value, cell):
    def refuse(self):
        if cell:
            working = deepcopy(self.main["cells"][5])
            working[key] = value
            with self.assertRaises(ValueError):
                trial.checked(working)
        else:
            working = trial.declaration("route")
            working[key] = value
            with self.assertRaises(ValueError):
                trial.validate(working)
    return refuse


for field, invalid in dict(seed=prior.SEED, study=prior.STUDY, mode="development_discovery", decision={},
                            capture_mode="compact_v1", batch_partition="single", outer_steps=49,
                            maximum_worlds_per_batch=3, readback={}, safety_controls=[], post_worker={},
                            tuck_reactions={}, minimum_free_storage_bytes=1, challenge_execution_authority=True).items():
    setattr(Inputs, "test_reject_"+field, change(field, invalid, False))
for field, invalid in dict(cell_id="old", role="route", pose=True, slot=False, code=141,
                            profile={}, descriptor={}, motor_effectiveness=[1]*7+[0]).items():
    setattr(Inputs, "test_reject_cell_"+field, change(field, invalid, True))


def samples(role="main"):
    rows = []
    for p, s, k in other.slots(role):
        box = p in (4, 5)
        low = p < 4
        value = 0. if k is None else (.01 if low else .15)
        rows.append(dict(pose=p, slot=s, code=k, seed=1062545, cell_id=f"pitch_{role}_{p}_{s:03d}",
                         pitch_degrees=20 if low else 80, first_command_change=0 if k is not None else None,
                         initial_up=.1 if low else .02, first_joint_veto=None, vetoes=[], admissible=True,
                         target_contact=True, torso_contact=box, hip_contact=not box,
                         minimum=value, gain_79=value, gain_120=value, final_gain=value))
    return rows


def select(rows, p=4, code=141, index=0):
    return [r for r in rows if r["pose"] == p and r["code"] == code][index]


def set_score(row, value):
    row.update(minimum=value, gain_120=value, final_gain=value)


def veto(row):
    row.update(admissible=False, vetoes=["joint"], first_joint_veto=dict(step=235, slots=[0]))


class Outcome(unittest.TestCase):
    def decide(self, data):
        verdict = trial.assess(data)
        self.assertTrue(motor.strict(verdict, other.independent_assessment(data)))
        return verdict

    def test_route_only(self):
        data = samples("route")
        pilot = trial.coverage_metrics(data, True)
        self.assertEqual((pilot["brakes_at_target"], pilot["brakes_at_torso"], pilot["changed_active"]), (8, 2, 24))
        with self.assertRaises(ValueError):
            self.decide(data)

    def test_main_contact_miss(self):
        data = samples()
        select(data, code=None).update(target_contact=False, torso_contact=False)
        self.assertEqual(trial.coverage_metrics(data, False)["brakes_at_target"], 31)

    def test_bad_route_contact(self):
        data = samples("route")
        select(data, code=None).update(target_contact=False, torso_contact=False)
        with self.assertRaises(ValueError):
            trial.coverage_metrics(data, True)

    def test_active_brake(self):
        data = samples()
        select(data, code=None)["first_command_change"] = 2
        with self.assertRaises(ValueError):
            trial.coverage_metrics(data, False)

    def test_no_pilot_change(self):
        data = samples("route")
        select(data)["first_command_change"] = None
        with self.assertRaises(ValueError):
            trial.coverage_metrics(data, True)

    def test_full_advantage(self):
        r = self.decide(samples())
        self.assertEqual(r["pitch_leads"], [141, 135, 222])
        self.assertEqual(len(r["ranges"]), 32)
        self.assertFalse(any(r[k] for k in r if k.endswith("_authority") or k == "automatic_adoption"))
        self.assertFalse(any(arm["lead"] for arm in r["arms"] if arm["pitch_degrees"] == 20))

    def test_moving_shallow_control(self):
        data = samples()
        row = select(data, p=0, index=3)
        set_score(row, .09)
        veto(row)
        r = self.decide(data)
        self.assertTrue(r["arms"][5]["sustained"])
        self.assertEqual(r["pitch_leads"], [135, 222])

    def test_lower_start(self):
        data = samples()
        set_score(select(data), .05)
        for j in range(4):
            set_score(select(data, p=0, index=j), -.2)
        r = self.decide(data)
        self.assertTrue(r["arms"][5]["sustained"])
        self.assertFalse(r["arms"][5]["absolute_advantage"])
        self.assertGreater(r["arms"][5]["contrasts"][0][0], 0.)

    def test_brake_with_crossing(self):
        data = samples()
        row = select(data, code=None, index=2)
        set_score(row, .151)
        veto(row)
        r = self.decide(data)
        self.assertFalse(r["pitch_leads"])
        self.assertEqual(r["strongest_raw_brake"][4], .151)

    def test_zero_strict_margin(self):
        data = samples()
        set_score(select(data), .00001)
        self.assertFalse(self.decide(data)["arms"][5]["repeated_margin"])

    def test_strict_gain(self):
        data = samples()
        set_score(select(data), .00001)
        for i in range(4):
            set_score(select(data, code=None, index=i), -.2)
        result = self.decide(data)["arms"][5]
        self.assertTrue(result["repeated_margin"])
        self.assertFalse(result["sustained"])

    def test_joint_single_miss(self):
        data = samples()
        veto(select(data, p=7, code=135, index=3))
        result = self.decide(data)
        self.assertEqual(result["arms"][6]["admissible"], 15)
        self.assertEqual(result["pitch_leads"], [141, 222])

    def test_upper_hit_missing(self):
        data = samples()
        select(data, p=6, code=222).update(target_contact=False, hip_contact=False, vetoes=["initial_load"],
                                           admissible=False)
        self.assertEqual(self.decide(data)["pitch_leads"], [141, 135])

    def test_drop_last(self):
        for fn in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                fn(samples()[:-1])

    def test_mixed_order(self):
        data = samples()
        data[0], data[-1] = data[-1], data[0]
        for fn in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                fn(data)


def invalid_field(k, value):
    def refuse(self):
        data = samples()
        select(data)[k] = value
        for fn in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                fn(data)
    return refuse


for field, invalid in dict(pose=0, pitch_degrees=20, slot=True, code=222, seed=prior.SEED, minimum=.17,
                            initial_up=math.nan, gain_79=math.inf, gain_120=.12, final_gain=0.,
                            target_contact=False, hip_contact=True, torso_contact=False, admissible=False,
                            cell_id="old", first_joint_veto={"step": 199}).items():
    setattr(Outcome, "test_bad_"+field, invalid_field(field, invalid))


if __name__ == "__main__":
    unittest.main()
