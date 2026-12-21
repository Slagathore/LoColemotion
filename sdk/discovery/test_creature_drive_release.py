"""Verify joint choices, causal delivery and paired windows without native worlds."""

import collections
from copy import deepcopy
from test_creature_drive_support import Stream, observed
import unittest
from unittest.mock import patch

import creature_drive_release as d
import creature_drive_permit as permit
import creature_release_readback as second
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

    def test_target_identity(self):
        for current, previous in zip(self.main, d.support.schedule(False), strict=True):
            if current["timing"] == "anchor":
                continue
            self.assertEqual(current["points"], previous["points"])
            side, mode = current["sign"], current["timing"]
            self.assertEqual(d.keep(mode, side), set(second.axes_for(mode, side)))
            phases = deepcopy(previous["declaration"]["profile"]["phases"])
            self.assertEqual(phases[0], current["declaration"]["profile"]["phases"][0])
            phases[1]["limb_delay_steps"] = [12,0]*2 if side == 1 else [0,12]*2
            for k in d.keep(mode, side):
                phases[1]["pose"][k] = phases[0]["pose"][k]
            self.assertEqual(phases, current["declaration"]["profile"]["phases"])

    def test_only_declared_routes(self):
        for name in ("sdk2-drive-release-v1", "sdk2-drive-release-route-v1"):
            self.assertIs(worker.authority(name), permit)
            self.assertIs(permit.select(name), d)
        self.assertIs(permit.select("sdk2-drive-support-v1"), d.support)
        with self.assertRaises(ValueError):
            permit.select("sdk2-drive-release-v2")

    def test_trial_controls(self):
        self.assertEqual(permit.gates(d)[:-1], permit.gates(d.support))
        self.assertEqual(permit.gates(d)[-1][:2], ("drive-release", "test_creature_drive_release"))

    def test_only_known_motor_groups(self):
        self.assertEqual(d.keep("retain_knee", -1), {3,7})
        self.assertEqual(d.keep("retain_hip", 1), {0,4})
        for args in (("keep_assigned", 1), ("release", True), ("retain_both", 0)):
            with self.assertRaises(ValueError):
                d.keep(*args)

    def test_legacy_attempt(self):
        with self.assertRaises(ValueError):
            d.transform(self.pilot[7])

    def test_signed_repeat(self):
        claimed = [x for x in self.pilot if x["repeat"]]
        self.assertEqual([(r["timing"], r["sign"]) for r in claimed], [("retain_hip", 1), ("retain_hip", -1)])
        for r in claimed:
            origin, = [x for x in self.pilot if not x["repeat"] and x["sign"] == r["sign"]
                       and x["start"] == r["start"] and x["timing"] == r["timing"]]
            self.assertEqual(r["declaration"]["profile"], origin["declaration"]["profile"])


def artificial_controls(r):
    phases = r["declaration"]["profile"]["phases"]
    rows = []
    for i in range(480):
        skill = "active" if i<336 else "brake" if i<360 else "stand"
        stage = 0 if i<92 else 1 if i<168 else 2 if i<238 else 3
        seq = phases[stage]
        pose = seq["pose"][:]
        if 92<=i<104:
            for k in d.support.banks(r["sign"])[0]:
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
        self.first = dict(command=521,force=521,prepared=522,contacts=525)
        self.axes = [0,4]
        self.starts = [521,None,None,None,521,None,None,None]

    def check(self, want):
        ok=d.delivered(self.t,self.t,self.first,self.axes,self.starts,{0,4},461)
        other=second.arrival(461,dict(release=self.t,retain_hip=self.t),self.first,
                             self.axes,self.starts,("release","retain_hip"),1)
        self.assertIs(ok,want)
        self.assertIs(other,want)

    def test_both_channels(self):
        self.check(True)

    def test_later_actuator(self):
        self.axes=[0]
        self.starts[4]=576
        self.check(True)

    def test_absent_channel(self):
        self.axes=[0]
        self.starts[4]=None
        self.check(False)

    def test_last_late_channel(self):
        self.axes=[0]
        self.starts[4]=581
        self.check(False)

    def test_half_interval(self):
        self.axes=[0]
        self.starts[4]=522
        self.check(False)

    def test_pre_release_command(self):
        self.first["command"]=516
        self.starts[0]=self.starts[4]=516
        self.check(False)

    def test_unassigned_actuator(self):
        self.starts[2]=521
        self.axes=[0,2,4]
        self.check(False)

    def test_initial_load_changed(self):
        self.first["load"]=520
        self.check(False)

    def test_prepared_drift(self):
        self.first["prepared"]=521
        self.check(False)

    def test_missed_catch(self):
        self.t.pop("catch")
        self.check(False)

    def test_early_catch(self):
        self.t["catch"]=580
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


def synthetic(i, sign):
    changes=[]
    for a,b in d.EDGES:
        changed=sorted(d.keep(a,sign)^d.keep(b,sign))
        changes.append(dict(left=a,right=b,changed=changed,first=dict(command=521,force=521,prepared=522),
                            axes=[521 if k in changed else None for k in range(8)],delivered=True))
    metrics = dict()
    for a in d.ARMS:
        track = [(False,{3,7,5,9},[.1,.2,.3,.4])]*2400
        t = d.support.windows(track,dict(windup=1,drive=461,catch=841,brake=1681),sign,461,[12.]*2400,[-1]*2400)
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

    def retain(self, indexes=(0,1), name="retain_hip", supported=True, side=None):
        for c in self.clocks:
            if c["index"] in indexes and side in (None,c["sign"]):
                data=c["observations"][name]
                for t in ("actual","common","released","through_release"):
                    n=data[t]["solves"]
                    data[t].update(rotation=True,assigned=supported,rotated=n,joint=supported,
                                   supporting=n if supported else 0,both_loaded=n if supported else 0)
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
        return next(v for v in self.grade()["comparisons"] if v["arm"]=="retain_hip" and v["against"]=="release")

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

    def test_hip_specificity(self):
        self.retain()
        self.assertFalse(self.grade()["hip_specific"])
        self.retain(name="retain_both")
        self.assertTrue(self.grade()["hip_specific"])

    def test_knee_specificity(self):
        self.retain(name="retain_knee")
        self.retain(name="retain_both")
        self.assertTrue(self.grade()["knee_specific"])

    def test_loss_veto(self):
        self.retain()
        self.retain((self.primary[2],),"release")
        self.assertFalse(self.selected()["rotation_priority"])

    def test_earlier_terminal(self):
        self.retain()
        self.change(2,"release",terminal=301,longest=301,eligible=True)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_crossing_veto(self):
        self.retain()
        self.change(3,"retain_hip",crossings=1)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_anchor_nonconvergence(self):
        self.retain()
        self.worker["reports"][0]["nonconvergence"]=1
        self.assertFalse(self.selected()["rotation_priority"])

    def test_unmatched_lead(self):
        self.change(0,"retain_hip",peak=17.)
        self.assertFalse(self.grade()["requires_confirmation"]["retain_hip"])

    def test_partial_advantage_needs_confirmation(self):
        for s in d.SIGNS:
            self.change(0,"retain_hip",s,peak=17.)
            self.change(0,"retain_knee",s,peak=17.)
        g=self.grade()
        self.assertEqual(g["requires_confirmation"]["retain_hip"],[0])
        self.assertFalse(g["peak_leads"]["retain_hip"])

    def test_all_arms_beaten(self):
        for s in d.SIGNS:
            self.change(0,"retain_both",s,peak=17.)
        self.assertEqual(self.grade()["peak_leads"]["retain_both"],[0])

    def test_terminal_pair_recorded(self):
        for s in d.SIGNS:
            self.change(0,"release",s,terminal=300,longest=300,eligible=True)
        g=self.grade()
        self.assertEqual(g["terminal_pairs"]["release"],[0])
        self.assertEqual(g["requires_confirmation"]["release"],[0])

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
        self.clocks[0]["observations"]["release"]["actual"]["joint"]=True
        with self.assertRaises(ValueError):
            self.grade()

    def test_substituted_pair(self):
        self.clocks[-1]=self.clocks[0]
        with self.assertRaises(ValueError):
            self.grade()

    def test_tampered_eligibility(self):
        self.change(0,"release",eligible=True)
        with self.assertRaises(ValueError):
            self.grade()

    def test_first_window_is_insufficient(self):
        self.retain()
        for c in self.clocks:
            if c["index"] in (0,1):
                v=c["observations"]["retain_hip"]
                v["released"].update(rotation=False,rotated=59,joint=False)
                v["through_release"].update(rotation=False,rotated=119,joint=False)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_both_feet_required_before_release(self):
        self.retain()
        for c in self.clocks:
            if c["index"] in (0,1):
                v=c["observations"]["retain_hip"]
                v["released"].update(both=False,assigned=False,joint=False,initial=[3])
        self.assertTrue(self.selected()["rotation_priority"])
        self.assertFalse(self.selected()["support_priority"])

    def test_broken_window_join(self):
        self.clocks[0]["observations"]["release"]["through_release"]["supporting"]-=1
        with self.assertRaises(ValueError):
            self.grade()

    def test_missing_axis_in_claimed_pair(self):
        self.clocks[0]["edges"][0]["axes"][4]=None
        with self.assertRaises(ValueError):
            self.grade()


class RetainedSeries:
    """Inert trace with separate timestamps for the front and rear motor changes."""

    def __init__(self, item, miss):
        self.role = item
        self.miss = miss

    def __truediv__(self, file):
        if file == "control.jsonl":
            return Stream(artificial_controls(self.role))
        if file == "role.json":
            return self.role
        if file != "solves.jsonl":
            raise AssertionError(file)
        side = self.role["sign"]
        changed = d.keep(self.role["timing"], side)
        sample = observed((3, 7) if side == 1 else (5, 9))
        sample["qpos"][4] *= side
        series = []
        for i in range(1, 2401):
            ctrl = [float(k in changed and i >= (521 if k < 4 else self.miss)) for k in range(8)]
            series.append(dict(sample, step=i, time_s=i/600, ctrl=ctrl, actuator_force_nm=ctrl,
                               qvel=[0.0]*14, before_qvel=[0.0]*14, before_qpos=sample["qpos"]))
        return Stream(series)


class History(unittest.TestCase):
    def clocks(self, sign, second_onset):
        group = {r["timing"]:r for r in d.schedule(True)
                 if r["timing"] in d.ARMS and r["start"] == "inverted"
                 and not r["repeat"] and r["sign"] == sign}
        paths = {k:RetainedSeries(v, second_onset) for k,v in group.items()}
        a = dict(index=0, **d.history(paths, group, sign))
        with patch.object(second, "load", side_effect=lambda value: value):
            b = second.contrasts(paths, sign, 0)
        self.assertEqual(encode(a), encode(b))
        d.validate_contrast(a, 0, sign)
        return a

    def test_positive_joint_history(self):
        a = self.clocks(1, 526)
        self.assertTrue(a["delivered"])
        self.assertEqual(a["edges"][0]["axes"], [521,None,None,None,526,None,None,None])

    def test_negative_joint_history(self):
        a = self.clocks(-1, 576)
        self.assertTrue(a["delivered"])
        self.assertEqual(a["edges"][1]["axes"], [None,None,None,521,None,None,None,576])

    def test_partial_delivery(self):
        a = self.clocks(1, 581)
        self.assertFalse(a["delivered"])
        self.assertTrue(all(not q["delivered"] for q in a["edges"]))
