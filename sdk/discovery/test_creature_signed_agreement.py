"""Synthetic inputs only. No engine, controller image or holdout is needed."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import math
import unittest
from xml.etree import ElementTree as ET

import creature_signed_envelope as limits
import creature_signed_agreement as vote
from check_creature_signed_agreement import check_statement


def original(power=1):
    exposure = [.75, .75, 1., 1.]*2 if power else [1.]*8
    acts = [dict(actuator_id=f"m{i}", joint_id=f"j{i}", maximum_impulse_nms=.0405) for i in range(8)]
    root = ET.Element("mujoco")
    group = ET.SubElement(root, "actuator")
    forces, gains = [], []
    for actuator, ratio in zip(acts, exposure, strict=True):
        force = .0405/(1/120)*ratio
        forces.append([-force, force])
        gains.append(10.*ratio)
        ET.SubElement(group, "velocity", name=actuator["actuator_id"], joint=actuator["joint_id"],
                      forcerange="%.17g %.17g" % (-force, force), kv="%.17g" % gains[-1])
    xml = ET.tostring(root, encoding="unicode")+"\n"
    cell = dict(cell_id=f"amplitude_2_{power}_4_0", descriptor=dict(shape=2),
                motor_effectiveness=exposure.copy(), profile=dict(id="joint_population_27"))
    m = dict(morphology_spec=dict(actuators=acts), ordered_actuator_ids=[z["actuator_id"] for z in acts],
             ordered_joint_ids=[z["joint_id"] for z in acts], morphology_spec_sha256="m")
    binding = dict(model_xml_sha256=hashlib.sha256(xml.encode()).hexdigest(), physical_acceptance_authority=False,
                   world_build_count=0, descriptor_sha256="t", morphology_spec_sha256="m")
    prepared = dict(binding=binding, model_xml=xml, descriptor=dict(shape=2),
                    compiled=dict(descriptor=dict(shape=2), world_build_count=0, descriptor_sha256="t", morphology=m),
                    spec=dict(ordered_actuators=m["ordered_actuator_ids"].copy(), ordered_joints=m["ordered_joint_ids"].copy(),
                              force_ranges=forces, velocity_gains=gains, effectiveness_factors=exposure))
    return cell, prepared


class Motor(unittest.TestCase):
    def test_inward(self):
        case, model = original()
        frozen = deepcopy(model)
        output = limits.signed_setup(case, -.0045, model)
        self.assertEqual(model, frozen)
        self.assertEqual(len(output["motors"]), 8)
        self.assertEqual(output["initial_z_bits"], limits.bits32(.0045))
        for k, motor in enumerate(output["motors"]):
            force = motor["cpu_force"]
            self.assertLessEqual(Fraction(force)*5*Fraction(1/600), Fraction(.0405)*Fraction(motor["factor"]))
            self.assertEqual(motor["cpu_gain"], 7.5 if k in (0,1,4,5) else 10.)
            self.assertEqual(limits.decoded(motor["rapier_damping"]), 10.)
            self.assertEqual(limits.decoded(motor["proposed_rapier_damping"]), motor["cpu_gain"])
            self.assertIsNone(motor["jolt_gain"])
            self.assertLessEqual(limits.decoded(motor["jolt_impulse"]), motor["desired_impulse"])
            self.assertLessEqual(limits.decoded(motor["rapier_force"])*limits.binary32(1/120), motor["desired_impulse"])
        self.assertEqual(output["motors"][1]["cpu_words"], 2)
        self.assertFalse(output["gain_equivalence"] or output["measured_impulse"])

    def test_speed(self):
        c, m = original(0)
        left = limits.signed_setup(c, -.0045, m)
        c["cell_id"] = "amplitude_2_0_4_1"
        right = limits.signed_setup(c, .0045, m)
        self.assertEqual(left["motors"], right["motors"])
        self.assertEqual(left["initial_z_bits"] ^ right["initial_z_bits"], 0x80000000)
        for wrong in (-.0045, .001, 0., math.nan):
            with self.assertRaises(ValueError):
                limits.signed_setup(c, wrong, m)

    def test_wrong_power(self):
        c, m = original()
        c["motor_effectiveness"][2] = True
        with self.assertRaises(ValueError):
            limits.signed_setup(c, -.0045, m)

    def test_misaligned(self):
        for change in ("gain", "order", "digest", "actuator", "force", "study", "program"):
            c, m = original()
            if change == "gain":
                m["spec"]["velocity_gains"][0] = 10.
            elif change == "order":
                m["spec"]["ordered_joints"].reverse()
            elif change == "digest":
                m["model_xml"] += " "
            elif change == "actuator":
                m["compiled"]["morphology"]["morphology_spec"]["actuators"].reverse()
            elif change == "force":
                m["spec"]["force_ranges"][2][1] += 1.
            elif change == "study":
                m["binding"]["physical_acceptance_authority"] = True
            else:
                c["profile"]["id"] = "baseline"
            with self.assertRaises(ValueError):
                limits.signed_setup(c, -.0045, m)

    def test_unsupported(self):
        for x in (0., True, math.nan, -1., 1.):
            with self.assertRaises(ValueError):
                limits.rapier_limit(x)
        with self.assertRaises(ValueError):
            limits.cpu_limit(100., .04, .75)
        with self.assertRaises(ValueError):
            limits.cpu_limit(3., .04, True)


def sample():
    panel = []
    rows = []
    for b in (2,4,19):
        for power in (0,1):
            for i in range(8):
                for s in range(2):
                    cell = f"amplitude_{b}_{power}_{i}_{s}"
                    panel.append(dict(cell_id=cell, index=i, body=b, condition=power, start=s,
                                      eligible=i >= 4 or power == 0 or b == 19, progress=True))
                    if power and b != 19 and i < 5:
                        for h in vote.ALL:
                            measured = h != vote.STOCK
                            verdict = ("eligible" if measured else "unknown") if i == 4 else "miss"
                            rows.append(dict(host=h, index=i, start=s, body=b, cell=cell, full_m=.2, late_m=.1,
                                             full_error=.1, late_error=.15, progress=True, verdict=verdict,
                                             unknown=[] if measured else ["nonzero_force"]))
    return rows, [deepcopy(panel) for _ in range(3)]


def one(rows, h, b, arm, side):
    result, = [r for r in rows if (r["host"], r["body"], r["index"], r["start"]) == (h,b,arm,side)]
    return result


class Agreement(unittest.TestCase):
    def setUp(self):
        self.rows, self.prior = sample()

    def check(self):
        result = vote.compare(self.rows, self.prior, [4])
        check_statement(result,self.rows,self.prior,[4])
        return result

    def test_complete(self):
        result = self.check()
        self.assertEqual(result["leads"], [4])
        self.assertEqual(result["joint_counts"], {"eligible":4, "miss":16})
        self.assertEqual(result["programs"][0]["common"], [2,4])
        self.assertEqual(len(result["fixed_copies"]),16)
        self.assertEqual(len(result["warp_comparisons"]),12)
        for r in result["warp_comparisons"]:
            self.assertEqual(r["agree"]+r["differ"]+r["unknown"],20)
            self.assertEqual(r["unknown"],4 if r["host"]==vote.STOCK else 0)
        self.assertFalse(result["confirmed_gain"] or result["training_data_authority"])

    def test_different_bodies(self):
        one(self.rows,"rapier_parry",2,4,0)["verdict"]="miss"
        one(self.rows,"mujoco",4,4,1)["verdict"]="miss"
        self.assertEqual(self.check()["leads"], [])

    def test_no_majority(self):
        for b in (2,4):
            one(self.rows,"godot_jolt_metered",b,4,0)["verdict"]="miss"
        self.assertEqual(self.check()["leads"], [])

    def test_loses_control(self):
        for s in (0,1):
            one(self.rows,"mujoco",2,1,s)["verdict"]="eligible"
        one(self.rows,"mujoco",2,4,0)["verdict"]="miss"
        self.assertEqual(self.check()["programs"][0]["common"], [4])
        self.assertEqual(self.check()["leads"], [])

    def test_unknown_reference(self):
        for b in (2,4):
            for s in (0,1):
                one(self.rows,"rapier_parry",b,2,s).update(verdict="unknown", unknown=["nonzero_force"])
        self.assertEqual(self.check()["leads"], [])

    def test_stall_elsewhere(self):
        for field in ("full_m","late_m"):
            self.setUp()
            r=one(self.rows,"rapier_parry",2,4,1)
            r.update(progress=False)
            r[field]=0.
            self.assertEqual(self.check()["programs"][0]["common"], [4])
            self.assertEqual(self.check()["leads"], [])

    def test_repeat_intersection(self):
        for repeat,b in zip(self.prior, (2,4,2), strict=True):
            for row in repeat:
                if row["body"]==b and row["index"]==4 and row["condition"]:
                    row["eligible"]=False
        self.assertEqual(self.check()["leads"], [])

    def test_missing_start(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_case(self):
        self.rows[0] = self.rows[2].copy()
        with self.assertRaises(ValueError):
            self.check()

    def test_invalid_label(self):
        for changes in [dict(cell="amplitude_2_1_0_0"), dict(progress=False), dict(full_m=math.nan),
                        dict(verdict="unknown"), dict(start=True), dict(host="ghost"), dict(full_error=-1.)]:
            self.setUp()
            one(self.rows,"mujoco",2,4,0).update(changes)
            with self.assertRaises(ValueError):
                self.check()

    def test_unknown_stock(self):
        one(self.rows,vote.STOCK,2,4,0).update(verdict="eligible", unknown=[])
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_repeat(self):
        self.prior[0].pop()
        with self.assertRaises(ValueError):
            self.check()

    def test_not_selected(self):
        for indices in ([], [3], [4,4], [5,4]):
            with self.assertRaises(ValueError):
                vote.compare(self.rows, self.prior, indices)

    def test_independent_refusals(self):
        for change in ("loss","timing","count","claim","history","program","agreement","missing"):
            data = self.check()
            if change=="loss":
                data["programs"][0]["panels"][0]["cases"][0]["lost"]=True
            elif change=="timing":
                data["programs"][0]["common"]=[4]
            elif change=="count":
                data["joint_counts"]["eligible"]+=1
            elif change=="claim":
                data["confirmed_gain"]=True
            elif change=="history":
                data["same_cases"][0]["warp"][0]=True
            elif change=="program":
                data["leads"]=[]
            elif change=="agreement":
                data["warp_comparisons"][0]["differ"]+=1
            else:
                data["same_cases"].pop()
            with self.assertRaises((AssertionError, ValueError)):
                check_statement(data,self.rows,self.prior,[4])
