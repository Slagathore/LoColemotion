"""Control and refusal cases for the single-mechanism selector comparison."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import creature_native as native
import creature_response_search as search
import creature_restoring_selector as subject
import test_creature_restoring_search as shared
from run_creature_native import source_paths
from test_portable_search import _fixture


class SelectorControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = search.probe.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.template = _fixture(cls.core)["provider_request"]["state"]
        cls.route = native.declaration(subject.ROOT / subject.ROUTE)
        cls.study = native.declaration(subject.ROOT / subject.SEARCH)

    setUp = shared.RestoringTrajectoryControls.setUp
    inputs = shared.RestoringTrajectoryControls.inputs
    prediction = staticmethod(shared.RestoringTrajectoryControls.prediction)
    control = shared.RestoringTrajectoryControls.control

    def cell(self, index=4):
        cell = search.SearchController(self.core, self.route["cells"][index], seed=subject.RECIPE["seed"])
        self.addCleanup(cell.close)
        return cell

    def screen(self, contract=None):
        c = contract or self.study
        groups = {}
        for m in c["righting_metadata"]:
            bi, si, pi = m["body_index"], m["start_index"], m["candidate_index"]
            g = groups.setdefault((bi, si), dict(body_index=bi, condition_index=0, start_index=si,
                reference_candidate_index=2, reference_candidate_id="response_unchanged", observations=[]))
            gain = 5. if pi in (3, 4) else 0.
            g["observations"].append(dict(m, peak_rotation_degrees=10.+gain,
                peak_gain_against_timed_degrees=gain, peak_gain_against_reference_degrees=gain,
                joint_limit_violation_steps=0, response_model_withdrawals=0))
        return dict(groups=list(groups.values()))

    def test_population(self):
        self.assertEqual(len(self.study["cells"]), 80)
        self.assertEqual(len(self.route["cells"]), 10)
        self.assertEqual(self.study["outer_steps"], 1440)
        self.assertEqual(self.study["righting_spec"]["profiles"], self.route["righting_spec"]["profiles"])
        origin = search.spec(protected=True)
        self.assertEqual(self.study["righting_spec"]["profiles"][3], origin["profiles"][6])
        self.assertEqual(sorted(sum(subject.RECIPE["prior_strata"].values(), [])), subject.RECIPE["source_body_indices"])

    def test_source_closure(self):
        sets = [set(source_paths(subject.ROOT/path, c)) for path, c in
                ((subject.ROUTE, self.route), (subject.SEARCH, self.study))]
        self.assertEqual(*sets)
        self.assertTrue(set(subject.source_dependencies()).issubset(sets[0]))
        self.assertTrue(all(p.is_file() for p in sets[0]))
        self.assertEqual(native.gates(self.route), native.gates(self.study))

    def test_declaration_drift(self):
        for key, wrong in (("outer_steps", 720), ("capture_mode", "compact_v1"), ("maximum_worlds_per_batch", 5),
                           ("seed", 0), ("trajectory_reference_by_body", [3]*8), ("response_confirmation", None)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                subject.validate(dict(self.study, **{key: wrong}))

    def test_selector_cannot_be_retuned(self):
        for key, v in (("direction", 1), ("replan_steps", 24), ("maximum_rate_rad_s", 2.),
                       ("feasibility", "interval"), ("withdrawal", "zero_velocity"), ("extra", False)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                search.policy(dict(subject.TREATMENT, **{key: v}))

    def test_treatment_does_not_replace_model_ranking(self):
        a, b = [self.control(self.cell(i)) for i in (3, 4)]
        left, right = [r["resolution"]["response_search"] for r in (a, b)]
        for k in ("applied_action", "selection_reason", "predictions", "state_after", "desired_angular_velocity_world_rad_s"):
            self.assertEqual(left[k], right[k])
        self.assertEqual(len(right["predictions"]), 9)
        self.assertEqual(a["native_targets"], b["native_targets"])
        self.assertEqual(right["selection_reason"], "replanned")

    def test_zero_and_inward(self):
        a, b = [self.control(self.cell(i), near=True) for i in (3, 4)]
        self.assertEqual(a["native_targets"], [0.]*8)
        self.assertLess(b["native_targets"][0], 0.)
        self.assertEqual(b["native_targets"][1:], [0.]*7)
        for row, key in ((a, "brakes"), (b, "restores")):
            metric = search.initial_metrics(self.route)
            search.measure_control(metric, row)
            self.assertEqual(metric["response_search_"+key], 1)
            self.assertEqual(metric["response_search_nonzero_restores"], int(key == "restores"))

    def test_hold_and_state_continuity(self):
        cell = self.cell()
        a = self.control(cell)["resolution"]["response_search"]
        b = self.control(cell, step=1)["resolution"]["response_search"]
        self.assertEqual(a["state_after"], b["state_before"])
        self.assertEqual(b["selection_reason"], "held_pattern")
        self.assertEqual(len(b["predictions"]), 1)

    def test_nonconvergence_keeps_zero_and_failure(self):
        row = self.control(self.cell(), near=True, converged=False)
        self.assertEqual(row["native_targets"], [0.]*8)
        metric = search.initial_metrics(self.route)
        search.measure_control(metric, row)
        self.assertEqual(metric["response_search_failures"], 1)
        self.assertEqual(metric["response_search_restores"], 0)

    def test_withdrawal_prediction_failure(self):
        cell = self.cell()
        o, n = self.inputs(cell, near=True)
        with patch.object(search.constraints, "response", side_effect=[self.prediction() for _ in range(10)]
                          + [self.prediction(False)]):
            row = cell.step(search.observe(cell, o, n))
        self.assertEqual(row["native_targets"], [0.]*8)
        self.assertEqual(row["resolution"]["response_search"]["selection_reason"], "model_nonconvergence")

    def test_crossed_forecast_and_hold(self):
        row = self.control(self.cell(), near=True)
        d = row["resolution"]["response_search"]
        with self.assertRaises(ValueError):
            subject.validate_decision(d, [0.]*8)
        with self.assertRaises(ValueError):
            subject.validate_decision(dict(d, held_value="targets"), row["native_targets"])

    def test_initialization(self):
        cell = self.cell()
        for c in (self.route, self.study):
            q, v = native.initial_arrays([cell.creature]*len(c["cells"]), c)
            self.assertFalse(np.any(v))
            for m, pose in zip(c["righting_metadata"], q, strict=True):
                self.assertEqual(bool(np.any(pose[7:])), c is self.route and m["start_index"] == 0)
                self.assertAlmostEqual(search.righting.ground_clearance(cell.creature,
                    subject.RECIPE["starts_rad"][m["start_index"]], pose[7:].tolist()) + pose[2], .005, places=6)

    def test_exact_margin_and_route_exclusion(self):
        result = subject.assess(self.study, self.screen())
        self.assertEqual(result["classifications"]["both"], 8)
        self.assertFalse(result["finite_screen_signal"])
        route = subject.assess(self.route, self.screen(self.route))
        self.assertEqual(sum(route["classifications"].values()), 0)
        self.assertFalse(route["finite_screen_signal"])

    def test_joint_repair_signal_and_regression(self):
        screen = self.screen()
        screen["groups"][0]["observations"][3]["joint_limit_violation_steps"] = 1
        result = subject.assess(self.study, screen)
        self.assertTrue(result["finite_screen_signal"])
        self.assertEqual(result["crossings_removed"], 1)
        screen["groups"][2]["observations"][4]["joint_limit_violation_steps"] = 1
        result = subject.assess(self.study, screen)
        self.assertFalse(result["finite_screen_signal"])
        self.assertEqual(result["crossings_added"], 1)

    def test_cannot_mix_starts(self):
        screen = self.screen()
        screen["groups"][0]["observations"][3]["joint_limit_violation_steps"] = 1
        screen["groups"][1]["observations"][4]["response_model_withdrawals"] = 1
        result = subject.assess(self.study, screen)
        self.assertEqual(result["classifications"]["neither"], 1)
        self.assertEqual(result["model_failure_intervals"], 1)
        self.assertFalse(result["finite_screen_signal"])

    def test_missing_duplicate_and_crossed_keys(self):
        for bad in ("group", "start", "candidate", "id", "reference"):
            screen = self.screen()
            groups = screen["groups"]
            obs = groups[0]["observations"]
            if bad == "group":
                groups.pop()
            if bad == "start":
                groups[-1] = groups[0]
            if bad == "candidate":
                obs[-1] = obs[3]
            if bad == "id":
                obs[2]["body_id"] = "other"
            if bad == "reference":
                groups[0]["reference_candidate_index"] = 3
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                subject.assess(self.study, screen)

    def test_recomputed_gains(self):
        for bad in ("peak_rotation_degrees", "peak_gain_against_timed_degrees",
                    "peak_gain_against_reference_degrees", "joint_limit_violation_steps"):
            screen = self.screen()
            screen["groups"][0]["observations"][4][bad] = -1
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                subject.assess(self.study, screen)

    def test_insufficient_progress(self):
        screen = self.screen()
        screen["groups"][0]["observations"][4].update(peak_rotation_degrees=14.99,
            peak_gain_against_timed_degrees=14.99-10., peak_gain_against_reference_degrees=14.99-10.)
        result = subject.assess(self.study, screen)
        self.assertEqual(result["classifications"]["zero_only"], 1)
        self.assertFalse(result["finite_screen_signal"])

    def test_route_needs_full_replay_and_actual_nonzero_targets(self):
        metrics = []
        for m in self.route["righting_metadata"]:
            v = dict(search.initial_metrics(self.route), joint_limit_violation_steps=0)
            pi = m["candidate_index"]
            if pi >= 2:
                v["response_search_rows"] = 2
                if pi == 2:
                    v["response_search_unchanged"] = 2
                else:
                    v["response_search_constraint_rows"] = 2
                    if m["start_index"] == 0:
                        v["response_search_"+("brakes" if pi == 3 else "restores")] = 2
                        v["response_search_nonzero_restores"] = 2 if pi == 4 else 0
                    else:
                        v["response_search_replans"] = v["response_search_holds"] = 1
            metrics.append(v)
        a = dict(ok=True, synthetic=False, gpu_worlds=10, controller_rows_replayed=20,
                 native_rows_verified=100, metrics=metrics)
        receipt = dict(contract=self.route, audit=a)
        self.assertTrue(subject.verify_route(receipt)["complete"])
        for key, bad in (("controller_rows_replayed", 19), ("synthetic", True), ("native_rows_verified", 99)):
            with self.assertRaises(ValueError):
                subject.verify_route(dict(receipt, audit=dict(a, **{key: bad})))
        metrics[4]["response_search_nonzero_restores"] = 0
        with self.assertRaises(ValueError):
            subject.verify_route(receipt)
