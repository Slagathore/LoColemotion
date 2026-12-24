"""Synthetic paired attacks on the recorded warning clock. Never constructs a world."""

from copy import deepcopy
import math
import struct
import unittest

import creature_rapier_warning as score
import check_creature_rapier_alarms as check


def history(a=(), r=(), e=(), d=None):
    return dict(actual=list(a), request=list(r), events=list(e), delivered=list(r if d is None else d),
                steps=1440, commands="a"*64)


def two():
    return {"rapier_parry_2_1_0_0":history(a=[[4,0,1]], e=[[4,0,1]]),
            "rapier_parry_2_1_1_0":history(r=[[4,2,-1]], e=[[4,2,-1]])}


def example():
    motors = [dict(id=str(i),rapier_force=1073741824) for i in range(8)]
    joints = [dict(joint_id=str(i),lower_limit_rad=-1.,upper_limit_rad=1.) for i in range(8)]
    p = dict(host="rapier_parry", frequency=120, decisions=145, attempt_id="x",
             cell_id="rapier_parry_2_1_6_1", envelope=dict(motors=motors),
             morphology=dict(morphology_spec=dict(joints=joints)))
    state = dict(ordered_joint_observations=[
        dict(joint_id=str(i), position_rad=0., velocity_rad_s=0., validity=dict(position=True,velocity=True))
        for i in range(8)])
    frame = dict(state=state, previous_update=dict(applications=8,impulse_violations=0),
                 motors=[dict(id=m["id"],force_bits=m["rapier_force"],bits=0) for m in motors])
    samples = [dict(deepcopy(frame),tick=i) for i in range(146)]
    reply = dict(attempt="x",cell_id=p["cell_id"],engine="rapier_parry",
                 canonical=[0.]*8,targets=[0.]*8,words=[0]*8)
    controls = [dict(reply=dict(deepcopy(reply),tick=t)) for t in range(145)]
    delivery = dict(failed={},complete=True)
    return p,samples,controls,delivery


def read(p,s,c,d):
    q = dict(p,targets=[r["reply"]["targets"] for r in c],target_bits=[r["reply"]["words"] for r in c])
    return check.recover(q,dict(samples=s),dict(delivery=d,gate_failures=["delivery"] if d["failed"] else []))


def point(s,k,i=0):
    return s[k]["state"]["ordered_joint_observations"][i]


class Warnings(unittest.TestCase):
    def both(self, cases):
        value = score.panel(cases)
        self.assertEqual(value,check.readback(cases))
        return value

    def test_both_sides(self):
        for rule in (score.outward,lambda x,v,l,h:check.interval(l,h,x,v)):
            for side in (-1,1):
                self.assertEqual(rule(side,0.,-1.,1.),0)
                self.assertEqual(rule(.5*side,60*side,-1.,1.),0)
                self.assertEqual(rule(.5*side,math.nextafter(60.,math.inf)*side,-1.,1.),side)
                self.assertEqual(rule(1.001*side,-800*side,-1.,1.),0)

    def test_invalid_interval(self):
        for args in [(0.,0.,1.,1.),(0.,0.,2.,1.),(0.,math.inf,0.,1.),(math.nan,0.,0.,1.)]:
            with self.assertRaises(ValueError): score.outward(*args)
            with self.assertRaises(AssertionError): check.interval(*args[2:],*args[:2])

    def test_complement(self):
        answer = self.both(two())
        self.assertTrue(answer["diagnostic_lead"])
        self.assertEqual(answer["overall"]["channels"]["union"]["hits"],2)
        self.assertEqual(answer["unique"],1)
        self.assertEqual(answer["overall"]["worlds"],2)

    def test_no_first_crossing(self):
        result = self.both({"rapier_parry_2_1_0_0":history()})
        self.assertFalse(result["diagnostic_lead"])
        self.assertEqual(result["overall"]["at_risk"],1440)

    def test_strict_gain_required(self):
        cases = two()
        cases[next(iter(cases))]["request"] = [[4,0,1]]
        self.assertFalse(self.both(cases)["diagnostic_lead"])

    def test_never_crossed_alert(self):
        cases = two()
        cases["rapier_parry_4_1_6_0"] = history(r=[[0,0,1],[1,0,1]])
        result = self.both(cases)
        self.assertFalse(result["diagnostic_lead"])
        self.assertEqual(result["overall"]["channels"]["union"]["never"],1)
        self.assertEqual(result["overall"]["channels"]["union"]["false"],2)

    def test_wrong_side_or_joint(self):
        cases = two()
        cases[next(iter(cases))]["actual"] = [[4,0,-1],[4,1,1]]
        result = self.both(cases)
        self.assertFalse(result["diagnostic_lead"])
        self.assertEqual(result["overall"]["channels"]["union"]["false"],2)

    def test_earlier_is_false(self):
        value = self.both({"rapier_parry_4_1_4_1":
            history(a=[[t,4,-1] for t in (7,8,9,10)], e=[[10,4,-1]])})
        self.assertEqual(value["overall"]["channels"]["union"],
                         dict(hits=1,complete=1,false=3,never=0,post=0))

    def test_overlap(self):
        value = self.both({"rapier_parry_4_1_5_0":history(a=[[0,1,-1]],r=[[0,1,-1]],e=[[0,1,-1]])})
        self.assertEqual(value["overall"]["channels"]["union"]["hits"],1)
        self.assertFalse(value["diagnostic_lead"])

    def test_joint_ties(self):
        record = history(a=[[0,0,1]],r=[[0,1,1]],e=[[0,0,1],[0,1,1]])
        value = self.both({"rapier_parry_4_1_5_0":record})
        self.assertTrue(value["diagnostic_lead"])
        self.assertEqual(value["overall"]["events"],2)
        self.assertEqual(value["overall"]["starts"],1)
        self.assertEqual(value["overall"]["channels"]["actual"]["complete"],0)
        self.assertEqual(value["overall"]["channels"]["union"]["complete"],1)

    def test_after_event(self):
        item = history(a=[[1,1,-1]],e=[[0,0,1],[1,1,-1]])
        result = self.both({"rapier_parry_2_1_0_1":item})["overall"]
        self.assertEqual(result["channels"]["union"],dict(hits=0,complete=0,false=0,never=0,post=1))
        self.assertEqual((result["at_risk"],result["censored"]),(1,1439))

    def test_single_word_difference(self):
        p,s,c,d = example()
        x = math.nextafter(1.875, math.inf)
        w = struct.unpack("<I",struct.pack("<f",x))[0]
        point(s,44)["position_rad"] = 1-1/64
        r = c[44]["reply"]
        r["canonical"][0] = r["targets"][0] = x
        r["words"][0] = s[45]["motors"][0]["bits"] = w
        record = score.forecast(p,s,c,d)
        self.assertEqual(record,read(p,s,c,d))
        self.assertEqual(record["request"],[[44,0,1]])
        self.assertEqual(record["delivered"],[])
        self.assertEqual(self.both({p["cell_id"]:record})["overall"]["rounding"],1)

    def test_terminal_rate_cannot_warn(self):
        p,s,c,d = example()
        point(s,144)["position_rad"] = -1.
        point(s,145).update(position_rad=-1.1, velocity_rad_s=-3.)
        d["failed"] = dict(boundary_angle=[[145,0]])
        x = score.forecast(p,s,c,d)
        self.assertEqual(x,read(p,s,c,d))
        self.assertEqual(x["events"],[[144,0,-1]])
        self.assertEqual(x["actual"],[])
        point(s,144)["velocity_rad_s"] = -1.
        y = score.forecast(p,s,c,d)
        self.assertEqual(y,read(p,s,c,d))
        self.assertEqual(y["actual"],x["events"])

    def reject(self, edit):
        items = example()
        edit(*items)
        with self.assertRaises(ValueError): score.forecast(*items)
        with self.assertRaises(AssertionError): read(*items)

    def test_missing_terminal(self):
        self.reject(lambda p,s,c,d:s.pop())

    def test_order_change(self):
        self.reject(lambda p,s,c,d:s.reverse())

    def test_drop_reply(self):
        self.reject(lambda p,s,c,d:c.pop())

    def test_preexisting_failure(self):
        self.reject(lambda p,s,c,d:point(s,0).update(position_rad=2.))

    def test_crossed_motor(self):
        self.reject(lambda p,s,c,d:s[1]["motors"].reverse())

    def test_crossed_joints(self):
        self.reject(lambda p,s,c,d:point(s,30).update(joint_id="4"))

    def test_forged_word(self):
        self.reject(lambda p,s,c,d:s[66]["motors"][0].update(bits=0x80000000))

    def test_unreported_crossing(self):
        self.reject(lambda p,s,c,d:point(s,2).update(position_rad=-1.1))

    def test_false_crossing(self):
        self.reject(lambda p,s,c,d:d["failed"].update(boundary_angle=[[1,3]]))

    def test_fault_cannot_be_censored(self):
        self.reject(lambda p,s,c,d:d["failed"].update(wrong_force=[[9,4]]))

    def test_nonfinite_terminal(self):
        self.reject(lambda p,s,c,d:point(s,145).update(velocity_rad_s=math.nan))

    def test_crossed_reply(self):
        p,s,c,d = example()
        c[0]["reply"]["cell_id"] = "other"
        with self.assertRaises(ValueError): score.forecast(p,s,c,d)

    def test_reordered_submission(self):
        p,s,c,d = example()
        with self.assertRaises(ValueError): score.forecast(p,s,c[::-1],d)
