"""New release angles and paired slot placement. Reuse the selector gate."""
import copy
import math
import unittest

import creature_native as native
import creature_response_search as search
import creature_restoring_selector as selector
import test_creature_restoring_selector as originals
from run_creature_native import source_paths


class ConfirmationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = native.declaration(selector.ROOT/selector.CONFIRM_ROUTE)
        cls.study = native.declaration(selector.ROOT/selector.CONFIRM)
        cls.prior = search.source_document(selector.CONFIRM_SOURCE)

    screen = originals.SelectorControls.screen

    def bindings(self):
        return [dict(cell_id=m["cell_id"],body_shape_sha256=str(m["body_index"]))
                for m in self.study["righting_metadata"]]

    def test_every_lead(self):
        selector.validate_leads(self.prior)
        self.assertEqual([d["morphology_id"] for d in self.study["righting_spec"]["descriptors"]],
            [r["body_id"] for r in self.prior["outcomes"]["confirmation_leads"]])
        self.assertEqual((len(self.route["cells"]),len(self.study["cells"])),(10,70))

    def test_prior_cannot_be_filtered(self):
        for key in ("drop","substitute","invalidate"):
            p = copy.deepcopy(self.prior)
            if key=="drop":
                p["body_coverage"].pop()
            elif key=="substitute":
                p["body_coverage"][0]["classification"]="restore_only"
            else:
                p["outcomes"]["finite_screen_signal"]=False
            with self.assertRaises(ValueError):
                selector.validate_leads(p)

    def test_seed_and_angles(self):
        self.assertNotEqual(self.study["seed"],selector.RECIPE["seed"])
        self.assertEqual(set(self.study["initial_roll_angles_rad"]), {math.pi-.035,-math.pi+.035})
        self.assertTrue(set(selector.RECIPE["starts_rad"]).isdisjoint(self.study["initial_roll_angles_rad"]))
        self.assertEqual(self.study["outer_steps"],1440)
        self.assertEqual(self.study["righting_spec"]["profiles"],selector.spec(False)["profiles"])
        self.assertEqual(self.study["trajectory_reference_by_body"],[2]*7)

    def test_no_old_route_or_edited_angles(self):
        c = copy.deepcopy(self.route)
        c["righting_spec"]["starts"]=selector.spec(True)["starts"]
        with self.assertRaises(ValueError):
            selector.validate(c)
        for k,v in (("campaign_id","creature_restoring_selector_route_v1"),("predecessor",selector.SOURCE),
                    ("seed",selector.RECIPE["seed"]),("response_search",selector.RECIPE)):
            with self.assertRaises(ValueError):
                selector.validate(dict(self.route,**{k:v}))

    def test_binding_equality(self):
        paths = [set(source_paths(selector.ROOT/f,c)) for f,c in
            ((selector.CONFIRM_ROUTE,self.route),(selector.CONFIRM,self.study))]
        self.assertEqual(*paths)
        self.assertTrue(all(p.is_file() for p in paths[0]))
        self.assertTrue(set(selector.source_dependencies(self.study))<=paths[0])
        self.assertEqual(native.gates(self.study),native.gates(self.route))
        self.assertEqual(self.study["ledger_scope"]["question_class"],"finite decision")

    def test_pair_batch_and_slots(self):
        groups = native.partition(self.study,self.bindings())
        self.assertEqual(len(groups),21)
        meta = self.study["righting_metadata"]
        for i,g in enumerate(groups):
            ids = g["cell_indices"]
            self.assertEqual(set(meta[j]["body_index"] for j in ids),{i//3})
            observed = [(meta[j]["start_index"],meta[j]["candidate_index"]) for j in ids]
            if i%3 == 2:
                self.assertEqual(observed, ([(0,3),(0,4),(1,4),(1,3)] if (i//3)%2==0
                                            else [(0,4),(0,3),(1,3),(1,4)]))
            else:
                self.assertEqual(observed,[(i%3,k) for k in range(3)])

    def test_chunk_aliases_and_limit(self):
        bindings = self.bindings()
        bindings[-1]["body_shape_sha256"] = "0"
        with self.assertRaises(ValueError):
            native.partition(self.study,bindings)
        with self.assertRaises(ValueError):
            native.partition(dict(self.study,maximum_worlds_per_batch=5),self.bindings())

    def test_complete_pair_decision(self):
        screen = self.screen()
        screen["groups"][0]["observations"][3]["joint_limit_violation_steps"]=1
        v = selector.assess(self.study,screen)
        self.assertTrue(v["finite_screen_signal"])
        self.assertEqual([p["source_body_index"] for p in v["pairs"]],[1,2,3,4,6,8,16])
        self.assertEqual(v["classifications"],dict(both=6,restore_only=1,zero_only=0,neither=0))
        screen["groups"][2]["observations"][4]["response_model_withdrawals"]=1
        self.assertFalse(selector.assess(self.study,screen)["finite_screen_signal"])

    def test_missing_positive_cannot_pass(self):
        screen = self.screen()
        screen["groups"].pop(0)
        with self.assertRaises(ValueError):
            selector.assess(self.study,screen)

    def test_route_has_no_grade(self):
        result=selector.assess(self.route,self.screen(self.route))
        self.assertFalse(result["finite_screen_signal"] or sum(result["classifications"].values()))
