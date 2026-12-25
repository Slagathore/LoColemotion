"""Exercise screen thresholds, full-grid accounting, geometry, and independent refusal checks."""

from copy import deepcopy
import math
import unittest

import check_creature_bearing_stride as verify
import creature_bearing_stride as sweep
from creature_bearing_inputs import GRID, LIMIT, bearing, bounds, case, velocity, word
from creature_stride_action import program


def example():
    q = [0., 0., math.sin(.125), math.cos(.125)]
    state = dict(base_pose_world=dict(position_m=[0.,0.,0.],orientation_xyzw=q),
                 ordered_contact_observations=[dict(contact_site_id=k, presence=k < 2, bears_support=k < 2,
                                                    normal_load_n=None) for k in range(4)])
    matrix = [dict(contact_site_id=j//2, joint_axis_world_unit=[0.,0.,1.],
                   joint_anchor_world_m=[0.,0.,0.], endpoint_world_m=[1.,-.4,1.]) for j in range(8)]
    return state, matrix


def panel():
    values = []
    for index in GRID:
        values.append(dict(index=index, changed=[] if index == 187 else [0], stronger=index in (110, 115, 122),
                           quieter=index in (115, 119, 120), right=1.+int(index==119), improvement=1.,
                           reduction=1.+int(index==120)))
    return [dict(grid=deepcopy(values)) for _ in range(8)]


class BearingGrid(unittest.TestCase):
    @staticmethod
    def motor_case(reduced):
        ids = ["motor_" + str(i) for i in range(8)]
        spec = dict(actuators=[dict(maximum_target_speed_rad_s=3.5) for _ in ids])
        packet = dict(morphology=dict(ordered_actuator_ids=ids, morphology_spec=spec))
        limits = [3. if i == reduced else 3.5 for i in range(8)]
        rows = [dict(actuator_id=k, valid_through_step=1080, maximum_target_speed_rad_s=cap)
                for k, cap in zip(ids, limits, strict=True)]
        host = [dict(actuator_id=k, valid_through_step=1080, maximum_host_target_speed_rad_s=cap)
                for k, cap in zip(ids, limits, strict=True)]
        return dict(packet=packet, tick=1080), dict(targets=limits, resolution=dict(ordered_commands=rows),
                  baseline_mapping=dict(semantic_step=1080, ordered_commands=host))

    def test_limits_follow_the_replayed_motion(self):
        original = bounds(*self.motor_case(3))
        changed = bounds(*self.motor_case(5))
        self.assertEqual(original["mapped"][3:6], [3., 3.5, 3.5])
        self.assertEqual(changed["mapped"][3:6], [3.5, 3.5, 3.])

    def test_reject_crossed_speed_receipt(self):
        entry, path = self.motor_case(3)
        path["baseline_mapping"] = self.motor_case(5)[1]["baseline_mapping"]
        self.assertRaises(ValueError, bounds, entry, path)

    def test_reject_over_active_limit(self):
        entry, path = self.motor_case(5)
        path["targets"][5] += .01
        self.assertRaises(ValueError, bounds, entry, path)

    def test_reject_wrong_speed_tick(self):
        entry, path = self.motor_case(3)
        entry["tick"] += 1
        self.assertRaises(ValueError, bounds, entry, path)

    def test_full_grid(self):
        families = [verify.family(i) for i in GRID]
        self.assertEqual(families, [program(7, i, 1080)[0] for i in GRID])
        self.assertEqual(len(set(families)), 108)
        self.assertEqual(families[79], "discovery_stride_260_420_9")
        self.assertEqual(verify.family(None), "lateral_wave")

    def test_unknown(self):
        for value in (True, 107, 216, 187., "187"):
            self.assertRaises(ValueError, verify.family, value)

    def test_assignment(self):
        self.assertEqual(case(4,1,"v187",0), "rapier_parry_4_1_7_1_v187_0")
        for bad in ((0,1,"v187",0),(2,2,"r7",0),(4,1,"v7",1),(4,0,"return",2)):
            self.assertRaises(ValueError, case, *bad)

    def test_common_basis(self):
        state, xyz = example()
        keys, terms = bearing(state,xyz,sweep.coefficient)
        self.assertEqual(keys,[0,1])
        self.assertAlmostEqual(terms[0][0], math.sin(.25))
        self.assertAlmostEqual(terms[0][1], math.sin(.25))
        self.assertEqual(terms[4:], [[0.,0.]]*4)
        self.assertEqual((keys,terms),bearing(state,xyz,verify.coefficient))

    def test_oblique(self):
        for k in range(1,40):
            q = [math.sin(i*k) for i in range(1,5)]
            args = [[x/math.hypot(*q) for x in q],[-.4,1.,.07],[.8,0.,.6],[.1,.2,.3],[.14,.25,-.1]]
            self.assertLess(math.dist(sweep.coefficient(*args),verify.coefficient(*args)),1e-13)

    def test_unmeasured_load(self):
        state, xyz = example()
        state["ordered_contact_observations"][0]["normal_load_n"] = 0.
        self.assertRaises(ValueError,bearing,state,xyz,sweep.coefficient)

    def test_incomplete_pair(self):
        state, xyz = example()
        self.assertRaises(ValueError,bearing,state,xyz[:-1],sweep.coefficient)
        xyz[2]["contact_site_id"] = 3
        self.assertRaises(ValueError,bearing,state,xyz,sweep.coefficient)

    def test_not_presence(self):
        state, xyz = example()
        state["ordered_contact_observations"][0]["presence"] = False
        self.assertRaises(ValueError,bearing,state,xyz,sweep.coefficient)

    def test_orientation(self):
        state, xyz = example()
        state["base_pose_world"]["orientation_xyzw"] = [0.,0.,0.,0.]
        self.assertRaises(ValueError,bearing,state,xyz,sweep.coefficient)

    def test_invalid_word(self):
        for v in (-1,2**32,True,0x7f800000,0xffc00000):
            self.assertRaises(ValueError,velocity,v)

    def test_zero_sign_is_not_motion(self):
        self.assertNotEqual(word(-0.),word(0.))
        x = sweep.evaluate(dict(words=[word(-0.)]*8),[word(0.)]*8,[[1.,0.]]*8)
        self.assertEqual(x,dict(changed=[],right=0.,transverse=0.))

    def test_float32_delivery(self):
        initial = [1.]*8
        altered = [1.+1e-10,2.,0.,1.,1.,1.,1.,1.]
        terms = [[0.,0.],[.2,.3],[-.4,.1]]+[[0.,0.]]*5
        row = sweep.evaluate(dict(words=list(map(word,altered))),list(map(word,initial)),terms)
        self.assertEqual(row["changed"],[1,2])
        self.assertAlmostEqual(row["right"],.6)
        self.assertAlmostEqual(row["transverse"],.2)
        verify.project(initial,list(map(lambda x:velocity(word(x)),altered)),terms,row)

    def test_projection_drift(self):
        row = dict(changed=[0],right=.3,transverse=0.)
        self.assertRaises(ValueError,verify.project,[0.]*8,[1.]+[0.]*7,[[.2,0.]]*8,row)

    def test_unchanged_target(self):
        row = sweep.criteria(dict(right=1.,transverse=0.,changed=[]),dict(right=0.,transverse=1.),["L"])
        self.assertFalse(row["stronger"] or row["quieter"])

    def test_strict_threshold(self):
        row = sweep.criteria(dict(right=LIMIT,transverse=0.,changed=[2]),dict(right=0.,transverse=1.),[1])
        self.assertFalse(row["stronger"] or row["quieter"])

    def test_no_contact(self):
        row = sweep.criteria(dict(right=1.,transverse=0.,changed=[0]),dict(right=0.,transverse=1.),[])
        self.assertFalse(row["stronger"] or row["quieter"])

    def test_orthogonal_veto(self):
        row = sweep.criteria(dict(right=1.,transverse=-1.,changed=[7]),dict(right=.1,transverse=.99),[1])
        self.assertFalse(row["stronger"] or row["quieter"])

    def test_reduction_only(self):
        row = sweep.criteria(dict(right=.01,transverse=.01,changed=[7]),dict(right=.1,transverse=-.99),[1])
        self.assertTrue(row["quieter"])
        self.assertFalse(row["stronger"])

    def test_improvement_only(self):
        row = sweep.criteria(dict(right=.31,transverse=.01,changed=[7]),dict(right=.1,transverse=-.01),[1])
        self.assertTrue(row["stronger"])
        self.assertFalse(row["quieter"])

    def test_tie_order(self):
        data = panel()
        result = verify.ordered(data)
        self.assertEqual(sweep.rank(data),result)
        self.assertEqual(result["stronger"],[110,115,122])
        self.assertEqual(result["quieter"],[120,119,115])

    def test_single_miss(self):
        data = panel()
        data[-1]["grid"][2]["stronger"] = False
        self.assertEqual(verify.ordered(data)["stronger"],[115,122])
        self.assertEqual(sweep.rank(data),verify.ordered(data))

    def test_reject_missing_repetition(self):
        for fn in (sweep.rank,verify.ordered):
            self.assertRaises(ValueError,fn,panel()[:-1])

    def test_reject_survivor_only(self):
        data = panel()
        data[-1]["grid"].pop()
        for fn in (sweep.rank,verify.ordered):
            self.assertRaises(ValueError,fn,data)

    def test_reject_crossed_factor(self):
        data = panel()
        data[6]["grid"][1]["index"] = 108
        for fn in (sweep.rank,verify.ordered):
            self.assertRaises(ValueError,fn,data)


if __name__ == "__main__":
    unittest.main()
