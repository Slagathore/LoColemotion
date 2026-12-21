"""Input, delivery, mechanical windows and priority controls without native worlds."""

import collections
from copy import deepcopy
from io import BytesIO
import json
import math
import unittest
from unittest.mock import patch

import creature_drive_support as d
import creature_drive_history as replay
import creature_drive_permit as permit
import creature_support_readback as second
import creature_point_native as worker
from creature_point_history import encode
from test_creature_drive_delay import row


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot, cls.main = d.schedule(True), d.schedule(False)

    def test_pilot(self):
        self.assertEqual(permit.total(True,d), (17,4926,24630))
        self.assertEqual(sum(r["decisions"] for r in self.pilot),4926)

    def test_main(self):
        self.assertEqual(permit.total(False,d),(104,49920,249600))
        self.assertEqual(len({r["declaration"]["cell_id"] for r in self.main}),104)

    def test_full_independent_reconstruction(self):
        for r, expected in [(True,self.pilot),(False,self.main)]:
            self.assertEqual(encode(expected),encode(list(second.source_roles(r))))

    def test_order_pins(self):
        for r, expected in [(True,self.pilot),(False,self.main)]:
            self.assertEqual(d.content_digest(expected),d.design()["input_digests"]["route" if r else "main"])

    def test_only_delays(self):
        bands=collections.defaultdict(list)
        for r in self.main:
            if r["timing"] in d.ARMS:
                bands[r["index"],r["sign"]].append(deepcopy(r))
        self.assertEqual(len(bands),16)
        for (_,s), group in bands.items():
            self.assertEqual(len(set(x["program"] for x in group)),4)
            for item in group:
                v=item["declaration"]["profile"]["phases"][1]
                self.assertEqual(v["limb_delay_steps"],second.delay(item["timing"],s))
                v["limb_delay_steps"]=[0]*4
                self.assertEqual(item["declaration"]["profile"],group[0]["declaration"]["profile"])
                self.assertEqual(item["precursor"],d.content_digest(item["points"]))

    def test_sides(self):
        self.assertEqual(d.keep("keep_assigned",1),{0,1,4,5})
        self.assertEqual(d.keep("keep_assigned",-1),{2,3,6,7})
        self.assertEqual(d.keep("keep_other",1),{2,3,6,7})

    def test_joint_hold_not_pose_alias(self):
        v=deepcopy(next(r for r in self.pilot if r["timing"]=="keep_both")["declaration"]["profile"])
        v["phases"][1]["pose"] = v["phases"][0]["pose"][:]
        with self.assertRaisesRegex(ValueError,"adjacent pose aliases"):
            d.original.righting.profile(v)

    def test_pilot_roles(self):
        self.assertEqual([r["start"] for r in self.pilot[5:7]],["upright","upper"])
        self.assertEqual([r["sign"] for r in self.pilot if r["repeat"]],[1,-1])

    def test_only_declared_owners(self):
        for ident in ("sdk2-drive-support-v1","sdk2-drive-support-route-v1"):
            self.assertIs(worker.authority(ident),permit)
            self.assertIs(permit.select(ident),d)
        with self.assertRaises(ValueError):
            permit.select("sdk2-drive-support-v2")

    def test_not_a_delay_trial(self):
        for ident in ("sdk2-drive-delay-v1","sdk2-drive-delay-route-v1"):
            self.assertIsNot(permit.select(ident),d)

    def test_reader_partition(self):
        for n in (17,104):
            self.assertEqual(sorted(replay.indices(0,n)+replay.indices(1,n)),list(range(n)))

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            d.schedule(1)

    def test_unknown_arm(self):
        with self.assertRaises(ValueError):
            d.keep("keep_neither",1)

    def test_unknown_sign(self):
        with self.assertRaises(ValueError):
            d.keep("switch",True)

    def test_unknown_partition(self):
        with self.assertRaises(ValueError):
            replay.indices(1,103)

    def test_repeat_on_wrong_body(self):
        with self.assertRaises(ValueError):
            d.sample(d.original.records(),1,1,"keep_assigned",0,d.original.NOMINAL,repeat=True)

    def test_ambiguous_report(self):
        data=[row(r) for r in self.pilot]
        data[8]=data[7]
        with self.assertRaises(ValueError):
            d.validate_report(self.pilot,data)


class Stream:
    def __init__(self, controls):
        self.controls = controls

    def open(self, mode):
        return BytesIO(b"".join(encode(c)+b"\n" for c in self.controls))

    def __truediv__(self, suffix):
        return self


def artificial_controls(r):
    phases = r["declaration"]["profile"]["phases"]
    rows = []
    for i in range(480):
        skill = "active" if i<336 else "brake" if i<360 else "stand"
        stage = 0 if i<92 else 1 if i<168 else 2 if i<238 else 3
        seq = phases[stage]
        pose = seq["pose"][:]
        if 92<=i<104:
            for k in d.keep(r["timing"],r["sign"]):
                pose[k]=phases[0]["pose"][k]
        value=dict(phase_id=seq["id"],normalized_targets=pose)
        rows.append(dict(outer_step=i,skill=skill,command=dict(resolution=dict(phase="rest",sequence=value))))
    return rows


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = d.schedule(True)[-2]

    def setUp(self):
        self.t = dict(windup=1,drive=461,catch=841,withdraw=1191,brake=1681,stand=1801)
        self.first = dict(command=461,force=461,prepared=462,contacts=470)
        self.axes=[0,4]

    def check(self, want):
        ok=d.delivered(self.t,self.t,self.first,self.axes,d.ASSIGNED,461)
        check=second.arrival(461,dict(switch=self.t,keep_assigned=self.t),self.first,self.axes,("switch","keep_assigned"),1)
        self.assertIs(ok,want)
        self.assertIs(check,want)

    def test_delivered(self):
        self.check(True)

    def test_slew_difference_within_window(self):
        self.first=dict(command=516,prepared=517)
        self.check(True)

    def test_off_bank(self):
        self.axes.append(2)
        self.check(False)

    def test_noncommand_prepared_drift(self):
        self.first["prepared"]=461
        self.check(False)

    def test_changed_load_before(self):
        self.first["load"]=460
        self.check(False)

    def test_no_target_difference(self):
        self.axes=[]
        self.check(False)

    def test_no_catch(self):
        self.t.pop("catch")
        self.check(False)

    def test_short_drive(self):
        self.t["catch"]=576
        self.check(False)

    def test_after_release(self):
        self.first=dict(command=521)
        self.check(False)

    def test_between_decisions(self):
        self.first=dict(command=462)
        self.check(False)

    def test_moved_onset(self):
        self.t["drive"]=466
        self.check(False)

    def test_requested(self):
        stream=Stream(artificial_controls(self.r))
        self.assertEqual(d.requested(stream,self.r),self.t)
        with patch.object(second,"load",return_value=self.r):
            self.assertEqual(second.clocks(stream,self.r["timing"],1),self.t)

    def corrupt(self,tick):
        stream=Stream(artificial_controls(self.r))
        stream.controls[tick]["command"]["resolution"]["sequence"]["normalized_targets"][0] += .01
        with self.assertRaises(ValueError):
            d.requested(stream,self.r)
        with patch.object(second,"load",return_value=self.r),self.assertRaises(ValueError):
            second.clocks(stream,self.r["timing"],1)

    def test_drop_last_hold(self):
        self.corrupt(103)

    def test_late_resume(self):
        self.corrupt(104)

    def test_changed_before_drive(self):
        self.corrupt(91)

def observed(assigned=(3,7), up=4, reverse=False):
    v = dict(center_of_mass=[0,0,1],contacts=[],reactions=[],qpos=[0,0,0,.1,math.sqrt(.99),0,0])
    for geom in assigned:
        v["contacts"].append(dict(geom=[geom,0] if reverse else [0,geom],
            frame=[0,0,1,1,0,0,0,1,0],position_m=[0,2,0]))
        v["reactions"].append(dict(wrench=[up,0,3,0,2,0]))
    return v


class Mechanics(unittest.TestCase):
    def test_moment_includes_tangent_and_free_torque(self):
        v=observed((3,))
        loaded,x=d.partition(v,1)
        self.assertEqual(loaded,{3})
        self.assertEqual(x, [0,-13/600,0,0])
        self.assertEqual(second.site_sample(v,1)[3]["assigned"],x[1])

    def test_banks_and_links(self):
        v=observed((1,2,3,4,5,6,7,8,9))
        sites,axes=d.partition(v,-1)
        self.assertEqual(sites,set(range(1,10)))
        self.assertEqual(axes,[13/600,26/600,26/600,52/600])
        self.assertEqual(list(second.site_sample(v,-1)[3].values()),axes)

    def test_reversed_contact(self):
        v=observed((5,),up=-4,reverse=True)
        sites,axes=d.partition(v,1)
        self.assertEqual(sites,{5})
        self.assertEqual(axes,[0,0,-3/600,0])

    def test_no_load_at_zero(self):
        self.assertFalse(d.partition(observed(up=0),1)[0])

    def test_open_ground(self):
        self.assertEqual(d.partition(observed(()),1),(set(),[0,0,0,0]))

    def test_unknown_surface(self):
        with self.assertRaises(ValueError):
            d.partition(observed((10,)),1)

    def test_nan(self):
        with self.assertRaises(ValueError):
            d.partition(observed(up=math.nan),1)

    def test_no_torque_omission(self):
        x=observed()
        x["reactions"].pop()
        with self.assertRaises(ValueError):
            d.partition(x,1)

    def compare(self, trace, sign=1):
        stage=dict(windup=1,drive=461,catch=841)
        raw=[(a>=d.timing.LIMIT and s>0,l,list(i.values())) for a,s,l,i in trace]
        outcome=d.windows(raw,stage,sign,461,[r[0] for r in trace],[r[1] for r in trace])
        self.assertEqual(encode(outcome),encode(second.estimates(trace,stage,461,sign)))
        return outcome

    def track(self):
        return [second.site_sample(observed(),1)]*2400

    def test_joint_keep(self):
        result=self.compare(self.track())
        self.assertTrue(result["through_catch"]["joint"])
        self.assertEqual(result["actual"]["first_opposition"],461)

    def test_loss_at_last_solve(self):
        track=self.track()
        track[519]=second.site_sample(observed((5,9)),1)
        result=self.compare(track)
        self.assertFalse(result["common"]["joint"])
        self.assertEqual(result["common"]["first_transfer"],520)
        self.assertEqual(result["common"]["both_absent"],520)
        self.assertTrue(result["common"]["rotation"])

    def test_lost_at_release(self):
        track=self.track()
        track[520]=second.site_sample(observed((1,)),1)
        result=self.compare(track)
        self.assertTrue(result["actual"]["joint"])
        self.assertFalse(result["through_release"]["joint"])

    def test_initial_foot_required(self):
        track=self.track()
        track[459]=second.site_sample(observed((3,)),1)
        result=self.compare(track)
        self.assertEqual(result["common"]["supporting"],60)
        self.assertFalse(result["common"]["assigned"])

    def test_either_foot_after_onset(self):
        track=self.track()
        track[460]=second.site_sample(observed((3,)),1)
        result=self.compare(track)
        self.assertTrue(result["common"]["joint"])
        self.assertEqual(result["common"]["first_foot_loss"],461)
        self.assertEqual(result["common"]["both_loaded"],59)

    def test_wrong_direction(self):
        track=self.track()
        track[493]=second.site_sample(observed(),-1)
        result=self.compare(track)
        self.assertTrue(result["common"]["assigned"])
        self.assertFalse(result["common"]["rotation"])
        self.assertEqual(result["common"]["first_rotational_loss"],494)


def synthetic(i, sign):
    changes=[]
    for a,b in d.EDGES:
        changed=sorted(d.keep(a,sign)^d.keep(b,sign))
        changes.append(dict(left=a,right=b,changed=changed,first=dict(command=461,force=461,prepared=462),delivered=True))
    metrics = dict()
    for a in d.ARMS:
        track = [(False,{3,7,5,9},[.1,.2,.3,.4])]*2400
        t = d.windows(track,dict(windup=1,drive=461,catch=841,brake=1681),sign,461,[12.]*2400,[-1]*2400)
        metrics[a]=t
    return dict(sign=sign,index=i,observations=metrics,edges=changes,delivered=True)


class Outcome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs=d.schedule(False)
        cls.baseline=d.execute(False,row)
        cls.evidence=[synthetic(i,s) for i in range(8) for s in (1,-1)]

    def setUp(self):
        self.worker=deepcopy(self.baseline)
        self.clocks=deepcopy(self.evidence)
        self.primary=[i for i,x in enumerate(d.design()["programs"]) if x["phase"]=="drive"]

    def retain(self, indexes=(0,1), name="keep_assigned", supported=True, side=None):
        for c in self.clocks:
            if c["index"] in indexes and side in (None,c["sign"]):
                data=c["observations"][name]
                for t in ("actual","common"):
                    data[t].update(rotation=True,assigned=supported,rotated=60,joint=supported,
                                   supporting=60 if supported else 10)
                data["peak"].update(retained=True,samples_above=60)

    def change(self,i,arm,side=1,**kwargs):
        for x,grade in zip(self.specs,self.worker["reports"],strict=True):
            if x["index"]==i and x["timing"]==arm and x["sign"]==side:
                grade.update(kwargs)
                self.clocks[2*i+int(side==-1)]["observations"][arm]["peak"]["peak_angle"]=grade["peak"]
                return
        raise AssertionError("missing example")

    def grade(self):
        score=d.outcome(self.worker,self.clocks)
        groups,refs=collections.defaultdict(list),collections.defaultdict(list)
        for s,r in zip(self.specs,self.worker["reports"],strict=True):
            if s["timing"]=="anchor":
                refs[s["body"],s["label"]].append(r)
            else:
                groups[s["index"],s["timing"]].append(r)
        expected=second.decide(d.design()["programs"],groups,refs,self.clocks)
        self.assertEqual(encode(score),encode(expected))
        self.assertEqual(len(score["windows"]),160)
        self.assertEqual(len(score["comparisons"]),12)
        return score

    def selected(self):
        return next(v for v in self.grade()["comparisons"] if v["arm"]=="keep_assigned" and v["against"]=="switch")

    def test_no_gain(self):
        self.assertFalse(self.selected()["rotation_priority"])

    def test_two_bodies(self):
        self.retain()
        result=self.selected()
        self.assertTrue(result["support_priority"])
        self.assertEqual(result["gains"],[0,1])

    def test_support_not_required_for_temporal(self):
        self.retain(supported=False)
        result=self.selected()
        self.assertTrue(result["rotation_priority"])
        self.assertFalse(result["support_priority"])

    def test_only_one_sign(self):
        self.retain(side=1)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_repeated_body(self):
        self.retain((1,2))
        self.assertFalse(self.selected()["rotation_priority"])

    def test_specificity_control_excluded(self):
        self.retain((0,next(i for i in range(8) if i not in self.primary)))
        self.assertFalse(self.selected()["rotation_priority"])

    def test_assigned_specificity(self):
        self.retain()
        self.assertFalse(self.grade()["assigned_specific"])
        self.retain(name="keep_both")
        self.assertTrue(self.grade()["assigned_specific"])

    def test_opposite_specificity(self):
        self.retain(name="keep_other")
        self.retain(name="keep_both")
        self.assertTrue(self.grade()["opposite_specific"])

    def test_loss_veto(self):
        self.retain()
        self.retain((self.primary[2],),"switch")
        self.assertFalse(self.selected()["rotation_priority"])

    def test_earlier_terminal(self):
        self.retain()
        self.change(2,"switch",terminal=301,longest=301,eligible=True)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_crossing_veto(self):
        self.retain()
        self.change(3,"keep_assigned",crossings=1)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_anchor_nonconvergence(self):
        self.retain()
        self.worker["reports"][0]["nonconvergence"]=1
        self.assertFalse(self.selected()["rotation_priority"])

    def test_unmatched_lead(self):
        self.change(0,"keep_assigned",peak=17.)
        self.assertFalse(self.grade()["requires_confirmation"]["keep_assigned"])

    def test_partial_advantage_needs_confirmation(self):
        for s in d.SIGNS:
            self.change(0,"keep_assigned",s,peak=17.)
            self.change(0,"keep_other",s,peak=17.)
        g=self.grade()
        self.assertEqual(g["requires_confirmation"]["keep_assigned"],[0])
        self.assertFalse(g["peak_leads"]["keep_assigned"])

    def test_all_arms_beaten(self):
        for s in d.SIGNS:
            self.change(0,"keep_both",s,peak=17.)
        self.assertEqual(self.grade()["peak_leads"]["keep_both"],[0])

    def test_terminal_pair_recorded(self):
        for s in d.SIGNS:
            self.change(0,"switch",s,terminal=300,longest=300,eligible=True)
        g=self.grade()
        self.assertEqual(g["terminal_pairs"]["switch"],[0])
        self.assertEqual(g["requires_confirmation"]["switch"],[0])

    def test_wrong_delivery(self):
        self.clocks[0]["edges"][0]["first"]["load"]=1
        with self.assertRaises(ValueError):
            self.grade()

    def test_missing_command(self):
        self.retain()
        c=self.clocks[0]
        c["edges"][0].update(first={},changed=[],delivered=False)
        c["delivered"]=False
        self.assertFalse(self.selected()["rotation_priority"])

    def test_wrong_support(self):
        self.clocks[0]["observations"]["switch"]["actual"]["joint"]=True
        with self.assertRaises(ValueError):
            self.grade()

    def test_substituted_pair(self):
        self.clocks[-1]=self.clocks[0]
        with self.assertRaises(ValueError):
            self.grade()

    def test_tampered_eligibility(self):
        self.change(0,"switch",eligible=True)
        with self.assertRaises(ValueError):
            self.grade()


if __name__ == "__main__":
    unittest.main()
