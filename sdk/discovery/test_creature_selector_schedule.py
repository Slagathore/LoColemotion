"""Original controller paths, exact time of the change, and refusal controls."""
import copy
import os
import unittest
from pathlib import Path

import creature_native as native
import creature_response_search as search
import creature_selector_schedule as study
import test_creature_restoring_selector as shared


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=search.probe.bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        cls.template=shared._fixture(cls.core)["provider_request"]["state"]
        cls.route=native.declaration(study.HERE/study.ROUTE)
        cls.study=native.declaration(study.HERE/study.MAIN)

    inputs=shared.SelectorControls.inputs
    control=shared.SelectorControls.control
    prediction=staticmethod(shared.SelectorControls.prediction)

    def setUp(self):
        shared.SelectorControls.setUp(self)
        self.c=copy.deepcopy(self.study)
        self.s=shared.SelectorControls.screen(self,self.c)
        self.e=dict(episodes=[dict(z,eligible=False) for z in self.c["righting_metadata"]])
        for g in self.s["groups"]:
            g["observations"][4].update(peak_rotation_degrees=20.,
                    peak_gain_against_timed_degrees=10.,peak_gain_against_reference_degrees=10.)

    def cell(self,i):
        ctrl=search.SearchController(self.core,self.route["cells"][i],seed=study.RECIPE["seed"])
        self.addCleanup(ctrl.close)
        return ctrl

    def run_four(self,pi):
        ctrl=self.cell(pi)
        return [self.control(ctrl,step=i)["resolution"]["response_search"] for i in range(4)]

    def priority(self):
        return study.assess(self.c,self.s,self.e)["priority_for_confirmation"]

    def test_exact_arms(self):
        self.assertEqual(len(self.route["cells"]),10)
        self.assertEqual(len(self.c["cells"]),20)
        a,b=self.c["righting_spec"]["profiles"][3:]
        self.assertEqual(dict(a,id=b["id"],response_search=study.selector.SHORT),b)
        self.assertEqual(dict(b["response_search"],schema_version=study.selector.SCHEMA,
                              replan_steps=6),a["response_search"])

    def test_no_other_policy(self):
        for change in (dict(replan_steps=6),dict(replan_steps=3.),dict(maximum_rate_rad_s=1.),
                       dict(feasibility="interval"),dict(withdrawal="brake"),dict(extra=3)):
            with self.assertRaises(ValueError):
                search.policy(dict(study.selector.SHORT,**change))

    def test_cannot_retune_previous(self):
        with self.assertRaises(ValueError):
            search.policy(dict(study.selector.TREATMENT,replan_steps=3))

    def test_exact_branches(self):
        for i,steps in ((3,6),(4,3)):
            rows=self.run_four(i)
            self.assertEqual(len(study.check_route(rows,1,steps)),4)
            self.assertEqual([len(x["predictions"]) for x in rows],[9,1,1,9 if steps==3 else 1])

    def test_unchanged_first_action(self):
        a,b=[self.control(self.cell(pi)) for pi in (3,4)]
        self.assertEqual(a["native_targets"],b["native_targets"])
        self.assertEqual(a["resolution"]["response_search"]["predictions"],
                         b["resolution"]["response_search"]["predictions"])

    def test_withdrawals(self):
        for i in (3,4):
            row=self.control(self.cell(i),near=True)
            metric=search.initial_metrics(self.route)
            search.measure_control(metric,row)
            self.assertEqual(metric["response_search_nonzero_restores"],1)
            self.assertLess(row["native_targets"][0],0.)

    def test_convergence_failure(self):
        row=self.control(self.cell(4),near=True,converged=False)
        self.assertEqual(row["native_targets"],[0.]*8)
        self.assertEqual(row["resolution"]["response_search"]["selection_reason"],"model_nonconvergence")

    def test_route_wrong_branch(self):
        rows=self.run_four(4)
        rows[-1]["constraints"]["replan_trigger"]="held_became_infeasible"
        with self.assertRaises(ValueError):
            study.check_route(rows,1,3)

    def test_pair_order(self):
        groups={0:list(range(10)),1:list(range(10,20))}
        slots=study.batches(groups,self.c["righting_metadata"])
        self.assertEqual(slots[2::3],[[3,4],[9,8],[14,13],[18,19]])
        self.assertEqual(sorted(sum(slots,[])),list(range(20)))
        self.assertLessEqual(max(map(len,slots)),2)

    def test_shape_alias(self):
        with self.assertRaises(ValueError):
            study.batches({0:list(range(20))},self.c["righting_metadata"])

    def test_capture_binding(self):
        for change in (dict(schedule_reactions={}),dict(capture_mode="compact_v1"),
                       dict(maximum_worlds_per_batch=4),dict(contact_reactions=study.reactions.POLICY),
                       dict(seed=0),dict(outer_steps=1439),dict(schedule_rule={})):
            with self.assertRaises(ValueError):
                study.validates_capture(dict(self.c,**change))

    def test_reject_population_change(self):
        self.c["righting_spec"]["starts"][0]["roll_rad"]-=.01
        with self.assertRaises(ValueError):
            study.validate(self.c)

    def test_exact_margin(self):
        self.assertTrue(self.priority())
        self.assertFalse(study.assess(self.c,self.s,self.e)["recovery_benefit_established"])

    def test_no_mixing_signs(self):
        for k in (0,3):
            self.s["groups"][k]["observations"][4].update(peak_rotation_degrees=19.999,
                peak_gain_against_timed_degrees=19.999-10.,peak_gain_against_reference_degrees=19.999-10.)
        self.assertFalse(self.priority())

    def test_crossing_blocks_signal(self):
        self.s["groups"][0]["observations"][4]["joint_limit_violation_steps"]=1
        self.assertFalse(self.priority())

    def test_model_failure_blocks_signal(self):
        self.s["groups"][0]["observations"][4]["response_model_withdrawals"]=1
        self.assertFalse(self.priority())

    def test_no_terminal_loss(self):
        self.e["episodes"][3]["eligible"]=True
        self.assertFalse(self.priority())

    def test_crossed_or_missing(self):
        for change in ("cross","missing","duplicate"):
            s=copy.deepcopy(self.s)
            if change=="cross":s["groups"][0]["observations"][4]["start_index"]=1
            if change=="missing":s["groups"][0]["observations"].pop()
            if change=="duplicate":s["groups"][1]=s["groups"][0]
            with self.assertRaises(ValueError):
                study.assess(self.c,s,self.e)

    def test_forged_gain(self):
        self.s["groups"][0]["observations"][3]["peak_gain_against_timed_degrees"]=5.1
        with self.assertRaises(ValueError):
            self.priority()

    def test_nonfinite(self):
        bad=dict(self.s["groups"][0]["observations"][3],peak_rotation_degrees=float("nan"))
        with self.assertRaises(ValueError):
            study.status(bad)
