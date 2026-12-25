"""Prepared impact contracts. Exercise contact reconstruction without creating a native world."""

from copy import deepcopy
from itertools import combinations
import math
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from creature_batch import bridge
import creature_cpu_contrasts as clocks
import creature_cpu_decisions as first
import creature_cpu_impact as impact
import creature_cpu_impact_grade as grade
import creature_cpu_impact_readback as other
import creature_cpu_readback as proof
import creature_cpu_reconstruction as independent
import creature_cpu_trials as trials
import creature_drive_permit as guard
from creature_point_history import quat_vector
import test_creature_restoring_search as controls


TRIAL = trials.IMPACT


def comparison(route):
    specs, rows, banks = TRIAL.schedule(route), {}, []
    for spec in specs:
        key = spec["declaration"]["cell_id"]
        i, j = spec["limb"], spec["index"]
        hit = dict(step=20, bodies=[2+2*i if j else 3+2*i], vertical_n=5., error_m=0.,
                   signed_arm_m=.03, normal_nm=.15, total_nm=.14)
        fields = dict(normal_nms=.015, total_nms=.009*j, rate_rad=.05*j, up_change=.04*j)
        data = dict(first=hit, target=bool(j), window=fields, limb=i, tilt=spec["tilt"], final_up_change=-.1,
                    supports=[[1, []], [20, hit["bodies"]], [80, []]])
        rows[key] = dict(cell_id=key, body=spec["body"], decisions=spec["decisions"], steps=5*spec["decisions"],
                         profile_id="zero_velocity_brake", eligible=True, nonzero=0, violations=0, failure_codes=[],
                         impact=data, arm=spec["arm"], repeat=spec["repeat"])
    for case, names in clocks.order(specs, TRIAL, route):
        edges = {}
        for a, b in combinations(range(len(names)), 2):
            gap = dict(prepared=1, observation=1, state=1) if a%2 != b%2 else {}
            edges[f"{a}:{b}"] = dict(first=gap, delivered=False, motors=[None]*8, direction=[0]*8)
        banks.append(dict(case=case, ids=names, edges=edges))
    return specs, rows, banks


def check(inputs, route=False):
    specs, rows, banks = inputs
    copies, coverage, decision = first.resolve(TRIAL, route, specs, rows, banks)
    if other.verdict(route, rows, banks, copies) != (coverage, decision):
        raise AssertionError("Independent decisions disagree")
    return coverage if route else decision


def packet(score, q, k, *, loaded=True, order=1, dy=.04, lateral=0., error=0., moment=0.):
    # Normal points along world Z. The two tangents point along X and Y.
    anchor = list(map(float, quat_vector(q[3:7], score.anchor) + q[:3]))
    p = [anchor[0]+error, anchor[1], 0.]
    center = [p[0], p[1]-score.sign*dy, .3]
    pair = [0, score.opt] if order > 0 else [score.opt, 0]
    hit = dict(position_m=p, geom=pair, frame=[0., 0., 1., 1., 0., 0., 0., 1., 0.])
    force = [order*x for x in [0., lateral*score.sign, 10., moment*score.sign, 0., 0.]]
    local = [force[i] for i in (2, 0, 1, 5, 3, 4)]
    return dict(step=k, before_qpos=q, qpos=q, qvel=[0.]*3+[score.sign*.3]+[0.]*10,
                center_of_mass=center, contacts=[hit] if loaded else [],
                reactions=[dict(dim=6, address=1)] if loaded else [], constraint=[1.e6]+local,
                world_wrench_on_geom1=[force] if loaded else [])


class Impact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.fake = SimpleNamespace(template=controls._fixture(cls.core)["provider_request"]["state"])
        cls.pilot, cls.main = TRIAL.schedule(True), TRIAL.schedule(False)
        cls.cells = {}
        for s in cls.main:
            if s["body"] not in cls.cells:
                cell = trials.controller(TRIAL, cls.core, s)
                cls.cells[s["body"]] = cell.creature
                cell.close()

    def setUp(self):
        self.spec = deepcopy(self.pilot[1])
        self.model = self.cells[self.spec["body"]]
        self.q, self.v = trials.initial(self.model, self.spec)
        self.data = comparison(False)
        self.before, self.after = [self.data[1][k] for k in self.data[2][0]["ids"]]

    def stream(self, role=None, begin=20, finish=79, breach=False, **kwargs):
        role = role or self.spec
        c = self.cells[role["body"]]
        q, _ = trials.initial(c, role)
        score = grade.Drop(role, c)
        memory = dict(role=role, cross=int(breach))
        cmd = dict(native_targets=[0.]*8, resolution=dict(mode="zero_velocity_brake", safe_no_actuation=False))
        for k in range(1, role["decisions"]*5+1):
            if k%5 == 1:
                score.command((k-1)//5, cmd, dict(time_s=(k-1)/600))
            sample = packet(score, q, k, loaded=begin <= k <= finish, **kwargs)
            score.solve(sample, dict(out=breach and k == 97))
            other.trace(sample, c, memory)
        primary = dict(score.finish(), profile_id="zero_velocity_brake")
        self.assertEqual(primary, other.finish(memory))
        grade.validate_drop(dict(primary, violations=int(breach), nonzero=0), role)
        return primary

    def brake(self):
        cell = trials.controller(TRIAL, self.core, self.spec)
        try:
            obs, _ = controls.RestoringTrajectoryControls.inputs(self.fake, cell)
            for j, p in zip(obs["state"]["ordered_joint_observations"], self.q[7:], strict=True):
                j["position_rad"] = p
            return cell.step(obs)
        finally:
            cell.close()

    def test_assignments(self):
        for route in (True, False):
            rows = TRIAL.schedule(route)
            self.assertEqual(rows, proof.IMPACT.source_roles(route))
            self.assertEqual(clocks.order(rows, TRIAL, route), list(independent.grouped(proof.IMPACT, route, rows)))

    def test_all_walkers(self):
        for s in self.main + self.pilot:
            c = self.cells[s["body"]]
            other.placement(c, s, *trials.initial(c, s))
            self.assertNotIn("recovery_compilation", c)

    def test_prerequisites(self):
        gates = guard.gates(TRIAL)
        self.assertEqual(len(set(x[1] for x in gates)), len(gates))
        for predecessor in (trials.ARRIVAL, trials.SIDE):
            self.assertTrue(set(guard.gates(predecessor)).issubset(set(gates)))

    def test_probe_brake(self):
        self.assertEqual(other.motor(self.brake(), self.spec, 0, [0.]*8, {}, self.model, self.q), [0.]*8)

    def test_perturbed_brake(self):
        cmd = self.brake()
        cmd["native_targets"][3] = 1.e-6
        with self.assertRaises(ValueError):
            other.motor(cmd, self.spec, 0, [0.]*8, {}, self.model, self.q)

    def test_crossed_motor(self):
        cmd = self.brake()
        cmd["resolution"]["ordered_commands"].reverse()
        with self.assertRaises(ValueError):
            other.motor(cmd, self.spec, 0, [0.]*8, {}, self.model, self.q)

    def test_preparation_drift(self):
        for key, value in (("sign", -1), ("end", -1), ("limb", 4), ("tilt", False), ("index", 0), ("repeat", 1)):
            with self.assertRaises(ValueError):
                trials.initial(self.model, dict(self.spec, **{key: value}))

    def test_non_nominal(self):
        with self.assertRaises(ValueError):
            trials.initial(dict(self.model, recovery_compilation={}), self.spec)
        self.spec["declaration"]["motor_effectiveness"][0] = .5
        with self.assertRaises(ValueError):
            trials.controller(TRIAL, self.core, self.spec)

    def test_altered_body(self):
        with self.assertRaises(ValueError):
            trials.initial(self.cells[0], self.spec)
        with self.assertRaises(ValueError):
            trials.initial(dict(self.model, model_xml=self.model["model_xml"]+" "), self.spec)

    def test_drop_limits(self):
        for i in (2, 3, 7, 14):
            q = self.q[:]
            q[i] += .00001
            with self.assertRaises(ValueError):
                other.placement(self.model, self.spec, q, self.v)
        with self.assertRaises(ValueError):
            other.placement(self.model, self.spec, self.q, [1.]+self.v[1:])

    def test_moment_signs(self):
        for s in self.pilot[1::4]:
            m = self.stream(role=s)["impact"]
            self.assertTrue(m["target"])
            self.assertAlmostEqual(m["window"]["total_nms"], .04*math.cos(math.pi/9))
            self.assertAlmostEqual(m["window"]["rate_rad"], .03)

    def test_swapped_geoms(self):
        self.assertEqual(self.stream(), self.stream(order=-1))

    def test_opposing_friction(self):
        r = self.stream(lateral=-2.)["impact"]
        self.assertGreater(r["window"]["normal_nms"], 0.)
        self.assertLess(r["window"]["total_nms"], 0.)

    def test_contact_couple(self):
        self.assertAlmostEqual(self.stream(moment=.2)["impact"]["first"]["total_nm"], .6*math.cos(math.pi/9))

    def test_wrong_side_of_mass(self):
        self.assertFalse(self.stream(dy=-.03)["impact"]["target"])

    def test_error_boundary(self):
        self.assertTrue(self.stream(error=5e-5)["impact"]["target"])
        self.assertFalse(self.stream(error=5.01e-5)["impact"]["target"])

    def test_truncated_window(self):
        self.assertEqual(self.stream(begin=62)["failure_codes"], ["window"])
        self.assertTrue(self.stream(begin=61)["eligible"])

    def test_without_load(self):
        self.assertEqual(self.stream(begin=200)["failure_codes"], ["load", "window"])

    def test_later_joint_crossing(self):
        self.assertEqual(self.stream(breach=True)["failure_codes"], ["joint"])

    def test_single_pulse(self):
        r = self.stream(finish=20)["impact"]
        self.assertEqual(r["supports"], [[1, []], [20, [2]], [21, []]])
        self.assertAlmostEqual(r["window"]["normal_nms"], .4*math.cos(math.pi/9)/600.)

    def test_route_coverage(self):
        report = check(comparison(True), True)
        self.assertEqual((report["duplicates"], report["windows"]), (8, 16))

    def test_duplicate_diverged(self):
        data = comparison(True)
        data[2][0]["edges"]["1:3"]["first"]["solver"] = 99
        with self.assertRaises(ValueError):
            check(data, True)

    def test_changed_grade_between_duplicates(self):
        data = comparison(True)
        data[1][data[2][0]["ids"][2]]["impact"]["final_up_change"] += 1.e-4
        with self.assertRaises(ValueError):
            check(data, True)

    def test_shared_success(self):
        r = check(self.data)
        self.assertTrue(r["common_turn"] and r["common_load"])
        self.assertEqual((r["admissible"], r["turns"], r["loaded"]), (64, 64, 64))

    def test_gap_must_beat_straight(self):
        self.before["impact"]["window"]["up_change"] = .05
        r = check(self.data)
        self.assertTrue(r["common_load"])
        self.assertFalse(r["common_turn"])
        self.assertEqual(r["turns"], 63)

    def test_each_motion_required(self):
        for name in ("rate_rad", "total_nms", "up_change"):
            win = self.after["impact"]["window"]
            old = win[name]
            win[name] = 1e-8
            self.assertEqual(check(self.data)["turns"], 63)
            win[name] = old

    def test_crossed_at_any_time(self):
        self.before.update(violations=1, eligible=False, failure_codes=["joint"])
        r = check(self.data)
        self.assertEqual((r["loaded"], r["turns"], r["admissible"]), (64, 63, 63))

    def test_no_credit_for_same_cap(self):
        self.before["impact"] = deepcopy(self.after["impact"])
        self.assertEqual(check(self.data)["loaded"], 63)

    def test_multiple_loaded(self):
        self.after["impact"]["first"]["bodies"].append(3)
        self.after["impact"]["target"] = False
        self.assertEqual(check(self.data)["loaded"], 63)

    def test_unknown_timeline(self):
        self.after["impact"]["supports"].append([81, []])
        with self.assertRaises(ValueError):
            check(self.data)

    def test_nonfinite(self):
        self.after["impact"]["window"]["up_change"] = math.inf
        with self.assertRaises(ValueError):
            check(self.data)

    def test_changed_veto(self):
        self.after["violations"] = 1
        with self.assertRaises(ValueError):
            check(self.data)

    def test_nonzero_control(self):
        self.data[2][0]["edges"]["0:1"]["first"]["control"] = 1
        with self.assertRaises(ValueError):
            check(self.data)

    def test_wrong_initial_boundary(self):
        self.data[2][0]["edges"]["0:1"]["first"]["observation"] = 6
        with self.assertRaises(ValueError):
            check(self.data)

    def test_missing_pair(self):
        self.data[2].pop()
        with self.assertRaises(ValueError):
            check(self.data)

    def test_assignment_permutation(self):
        self.data[2][0]["ids"].reverse()
        with self.assertRaises(ValueError):
            check(self.data)
