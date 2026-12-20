"""Stand development contract and zero-world refusal controls."""
import json
import unittest

import creature_stand as st
import creature_righting as righting


class StandTests(unittest.TestCase):
    def setUp(self):
        self.c = json.loads((st.HERE/st.MAIN).read_bytes())
        self.r = json.loads((st.HERE/st.ROUTE).read_bytes())

    def test_population(self):
        for c,count in ((self.c,24),(self.r,4)):
            st.validate(c)
            self.assertEqual(len(righting.expand(c["righting_spec"])["cells"]),count)

    def test_zero_payload_control_and_active(self):
        x,y = self.c["righting_spec"]["profiles"]
        self.assertEqual(x["mode"],"zero_velocity_brake")
        self.assertEqual(y["mode"],"rock")
        self.assertEqual(x["pose_a"],y["pose_b"])
        self.assertEqual(y["position_gain_s_inv"],6)
        self.assertEqual(st.START,[.04,-.08]*4)

    def test_population_alias(self):
        self.c["righting_spec"]["descriptors"].reverse()
        with self.assertRaises(ValueError):
            st.validate(self.c)

    def test_both_signs(self):
        self.c["righting_spec"]["starts"][1]["roll_rad"] = .18
        with self.assertRaises(ValueError):
            st.validate(self.c)

    def test_original_dwell_and_seed(self):
        for field,value in (("seed",1),("outer_steps",241),
                            ("righting_selection",dict(righting.SELECTION,required_terminal_dwell_steps=299))):
            with self.assertRaises(ValueError):
                st.validate(dict(self.c,**{field:value}))

    def test_route_coverage_rejects_incomplete_and_synthetic(self):
        for audit in (dict(ok=False),dict(ok=True,synthetic=True),dict(ok=True,synthetic=False,gpu_worlds=3)):
            with self.assertRaises(ValueError):
                st.coverage(st.HERE,self.r,audit)

    def test_bend_refusal(self):
        with self.assertRaises(ValueError):
            st.initial_arrays([],dict(self.r,stand_rule=dict(st.RULE,start_joint_positions_rad=[0.]*8)))

    def fixture(self):
        return [dict(m,metrics=dict(joint_limit_violation_steps=0,terminal_upright_dwell_steps=300),eligible=True)
                for m in righting.expand(self.c["righting_spec"])["righting_metadata"]]

    def test_dwell_and_joint_failure(self):
        rows = self.fixture()
        self.assertEqual([r["label"] for r in st.grade(rows)],["both"]*6)
        rows[0]["metrics"]["terminal_upright_dwell_steps"] = 299
        rows[0]["eligible"] = False
        self.assertEqual(st.grade(rows)[0]["label"],"neutral_only")
        rows[3]["metrics"]["joint_limit_violation_steps"] = 1
        rows[3]["eligible"] = False
        self.assertEqual(st.grade(rows)[0]["label"],"neither")

    def test_missing_or_duplicate(self):
        rows = self.fixture()
        for bad in (rows[:-1],rows+[rows[0]],rows[:5]+rows[6:]+[rows[0]]):
            with self.assertRaises(ValueError):
                st.grade(bad)

    def test_crossed_or_false_grade(self):
        for k,v in (("condition_index",1),("eligible",False),("candidate_index",3)):
            rows = self.fixture()
            rows[0][k] = v
            with self.assertRaises(ValueError):
                st.grade(rows)


if __name__ == "__main__":
    unittest.main()
