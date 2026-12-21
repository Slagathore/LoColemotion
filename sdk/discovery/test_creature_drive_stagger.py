"""Verify staggered limb targets, causal delivery and paired windows without native worlds."""

import collections
from functools import lru_cache
from copy import deepcopy
from test_creature_drive_support import Stream, observed
import unittest
from unittest.mock import patch

import creature_drive_stagger as d
import creature_drive_permit as permit
import creature_stagger_readback as second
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

    def test_targets_by_sign(self):
        for current, prior in zip(self.main, d.earlier.schedule(False), strict=True):
            if current["timing"] == "anchor":
                continue
            side, mode = current["sign"], current["timing"]
            self.assertEqual(current["points"], prior["points"])
            self.assertEqual(d.keep(mode, side), set(second.axes_for(mode, side)))
            stages = deepcopy(prior["declaration"]["profile"]["phases"])
            for k in d.support.banks(side)[0]:
                stages[1]["pose"][k] = stages[0]["pose"][k]
            stages[2]["limb_delay_steps"] = d.delay(mode, side)
            self.assertEqual(stages, current["declaration"]["profile"]["phases"])

    def test_active_roles(self):
        for name in ("sdk2-drive-stagger-route-v1", "sdk2-drive-stagger-v1"):
            self.assertIs(worker.authority(name), permit)
            self.assertIs(permit.select(name), d)
        self.assertIs(permit.select("sdk2-drive-release-v1"), d.earlier)
        with self.assertRaises(ValueError):
            permit.select("sdk2-drive-stagger-v2")

    def test_inherited_controls(self):
        self.assertEqual(permit.gates(d)[:-1], permit.gates(d.earlier))
        self.assertEqual(permit.gates(d)[-1][:2], ("drive-stagger", "test_creature_drive_stagger"))

    def test_limb_groups(self):
        self.assertEqual(d.keep("front_late", -1), {2,3})
        self.assertEqual(d.keep("rear_late", 1), {4,5})
        self.assertEqual(d.delay("both_late", -1), [0,12,0,12])
        for args in (("retain_both", 1), ("together", True), ("both_late", 0)):
            with self.assertRaises(ValueError):
                d.keep(*args)

    def test_refuse_wrong_predecessor(self):
        with self.assertRaises(ValueError):
            d.transform(deepcopy(self.pilot[7]))

    def test_refuse_short_catch(self):
        item = d.earlier.schedule(True)[7]
        item["declaration"]["profile"]["phases"][2]["minimum_hold_steps"] = 23
        with self.assertRaises(ValueError):
            d.transform(item)

    def test_signed_repeat(self):
        claimed = [x for x in self.pilot if x["repeat"]]
        self.assertEqual([(r["timing"], r["sign"]) for r in claimed], [("front_late", 1), ("front_late", -1)])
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
        if 168<=i<180:
            for k in d.keep(r["timing"],r["sign"]):
                pose[k]=phases[1]["pose"][k]
        value=dict(phase_id=seq["id"],normalized_targets=pose)
        rows.append(dict(outer_step=i,skill=skill,command=dict(resolution=dict(phase="rest",sequence=value))))
    return rows


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = d.schedule(True)[-2]

    def setUp(self):
        self.t = dict(windup=1,drive=461,catch=841,withdraw=1191,brake=1681,stand=1801)
        self.first = dict(command=841,force=841,prepared=842,contacts=845)
        self.axes = [0,1]
        self.starts = [841,841,None,None,None,None,None,None]

    def check(self, want):
        ok=d.delivered(self.t,self.t,self.first,self.axes,self.starts,{0,1},461)
        other=second.arrival(461,dict(together=self.t,front_late=self.t),self.first,
                             self.axes,self.starts,("together","front_late"),1)
        self.assertIs(ok,want)
        self.assertIs(other,want)

    def test_both_channels(self):
        self.check(True)

    def test_later_actuator(self):
        self.axes=[0]
        self.starts[1]=896
        self.check(True)

    def test_absent_channel(self):
        self.axes=[0]
        self.starts[1]=None
        self.check(False)

    def test_last_late_channel(self):
        self.axes=[0]
        self.starts[1]=901
        self.check(False)

    def test_half_interval(self):
        self.axes=[0]
        self.starts[1]=842
        self.check(False)

    def test_pre_release_command(self):
        self.first["command"]=836
        self.starts[0]=self.starts[1]=836
        self.check(False)

    def test_unassigned_actuator(self):
        self.starts[2]=841
        self.axes=[0,1,2]
        self.check(False)

    def test_initial_load_changed(self):
        self.first["load"]=840
        self.check(False)

    def test_prepared_drift(self):
        self.first["prepared"]=841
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

    def test_withdrawal_inside_second_interval(self):
        self.t["withdraw"]=956
        self.check(False)

    def test_catch_changed_on_one_side(self):
        times=dict(self.t,catch=846)
        self.assertFalse(d.delivered(self.t,times,self.first,self.axes,self.starts,{0,1},461))
        self.assertFalse(second.arrival(461,dict(together=self.t,front_late=times),self.first,
                             self.axes,self.starts,("together","front_late"),1))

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

    def test_first_catch_hold(self):
        self.corrupt(168)

    def test_last_catch_hold(self):
        self.corrupt(179)

    def test_delayed_catch_release(self):
        self.corrupt(180)

    def test_changed_before_drive(self):
        self.corrupt(91)



@lru_cache(maxsize=24)
def inert_history(side, supported=True, skip_rotation=None, partial=None):
    # Change a solve, then independently rebuild every overlapping interval.
    moments = dict(windup=1, drive=461, catch=841, withdraw=1191, brake=1681)
    legs = {3, 7} if side == 1 else {5, 9}
    feet = legs if supported else set()
    track, other, signs = [], [], []
    for t in range(1, 2401):
        sign = -1 if t == skip_rotation else 1
        samples = {min(legs)} if t == partial else feet
        torques = [0., float(bool(samples)), 0., 0.]
        track.append((sign > 0, samples, torques))
        signs.append(sign)
        other.append((12., sign, samples, dict(zip(d.support.CATEGORIES, torques, strict=True))))
    value = d.support.windows(track, moments, side, 461, [12.] * 2400, signs, stagger=True)
    if encode(value) != encode(second.previous.estimates(other, moments, 461, side, stagger=True)):
        raise AssertionError("Synthetic catch clocks disagree")
    return value


def corrupt(clock, index):
    view = clock["observations"]["together"]
    changes = (
        ("actual", "both_absent", 461),
        ("drive", "first_rotational_loss", None),
        ("extended", "first_transfer", 460),
        ("post_delay", "first_opposition", 961),
        ("catch", "initial", []),
        ("through_catch", "first_transfer", 462),
        ("actual", "first_transfer", True),
        ("catch", "first_rotational_loss", 842),
    )
    window, key, value = changes[index]
    view[window][key] = value
    return clock


def synthetic(i, sign):
    changes=[]
    for a,b in d.EDGES:
        changed=sorted(d.keep(a,sign)^d.keep(b,sign))
        changes.append(dict(left=a,right=b,changed=changed,first=dict(command=841,force=841,prepared=842),
                            axes=[841 if k in changed else None for k in range(8)],delivered=True))
    metrics = dict()
    for a in d.ARMS:
        track = [(False,{3,7,5,9},[.1,.2,.3,.4])]*2400
        t = d.support.windows(track,dict(windup=1,drive=461,catch=841,withdraw=1191,brake=1681),
                              sign,461,[12.]*2400,[-1]*2400,stagger=True)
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

    def retain(self, indexes=(0,1), name="front_late", supported=True, side=None):
        for c in self.clocks:
            if c["index"] in indexes and side in (None,c["sign"]):
                c["observations"][name] = deepcopy(inert_history(c["sign"], supported))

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
        self.assertEqual(len(score["windows"]),288)
        self.assertEqual(len(score["comparisons"]),12)
        return score

    def selected(self):
        return next(v for v in self.grade()["comparisons"] if v["arm"]=="front_late" and v["against"]=="together")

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

    def test_front_specificity(self):
        self.retain()
        self.assertFalse(self.grade()["front_specific"])
        self.retain(name="both_late")
        self.assertTrue(self.grade()["front_specific"])

    def test_rear_specificity(self):
        self.retain(name="rear_late")
        self.retain(name="both_late")
        self.assertTrue(self.grade()["rear_specific"])

    def test_loss_veto(self):
        self.retain()
        self.retain((self.primary[2],),"together")
        self.assertFalse(self.selected()["rotation_priority"])

    def test_earlier_terminal(self):
        self.retain()
        self.change(2,"together",terminal=301,longest=301,eligible=True)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_crossing_veto(self):
        self.retain()
        self.change(3,"front_late",crossings=1)
        self.assertFalse(self.selected()["rotation_priority"])

    def test_anchor_nonconvergence(self):
        self.retain()
        self.worker["reports"][0]["nonconvergence"]=1
        self.assertFalse(self.selected()["rotation_priority"])

    def test_unmatched_lead(self):
        self.change(0,"front_late",peak=17.)
        self.assertFalse(self.grade()["requires_confirmation"]["front_late"])

    def test_partial_advantage_needs_confirmation(self):
        for s in d.SIGNS:
            self.change(0,"front_late",s,peak=17.)
            self.change(0,"rear_late",s,peak=17.)
        g=self.grade()
        self.assertEqual(g["requires_confirmation"]["front_late"],[0])
        self.assertFalse(g["peak_leads"]["front_late"])

    def test_all_arms_beaten(self):
        for s in d.SIGNS:
            self.change(0,"both_late",s,peak=17.)
        self.assertEqual(self.grade()["peak_leads"]["both_late"],[0])

    def test_terminal_pair_recorded(self):
        for s in d.SIGNS:
            self.change(0,"together",s,terminal=300,longest=300,eligible=True)
        g=self.grade()
        self.assertEqual(g["terminal_pairs"]["together"],[0])
        self.assertEqual(g["requires_confirmation"]["together"],[0])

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
        self.clocks[0]["observations"]["together"]["actual"]["joint"]=True
        with self.assertRaises(ValueError):
            self.grade()

    def test_substituted_pair(self):
        self.clocks[-1]=self.clocks[0]
        with self.assertRaises(ValueError):
            self.grade()

    def test_tampered_eligibility(self):
        self.change(0,"together",eligible=True)
        with self.assertRaises(ValueError):
            self.grade()

    def test_first_window_is_insufficient(self):
        self.retain()
        for c in self.clocks:
            if c["index"] in (0,1):
                c["observations"]["front_late"] = deepcopy(inert_history(c["sign"], skip_rotation=580))
        self.assertFalse(self.selected()["rotation_priority"])

    def test_both_feet_required_before_release(self):
        self.retain()
        for c in self.clocks:
            if c["index"] in (0,1):
                c["observations"]["front_late"] = deepcopy(inert_history(c["sign"], partial=520))
        self.assertTrue(self.selected()["rotation_priority"])
        self.assertFalse(self.selected()["support_priority"])

    def test_broken_window_join(self):
        self.clocks[0]["observations"]["together"]["through_release"]["supporting"]-=1
        with self.assertRaises(ValueError):
            self.grade()

    def test_missing_axis_in_claimed_pair(self):
        self.clocks[0]["edges"][0]["axes"][1]=None
        with self.assertRaises(ValueError):
            self.grade()


    def test_catch_transient(self):
        self.retain()
        for c in self.clocks:
            if c["index"] in (0,1):
                c["observations"]["front_late"] = deepcopy(inert_history(c["sign"], skip_rotation=960))
        self.assertFalse(self.selected()["rotation_priority"])

    def test_needs_both_feet_before_catch(self):
        self.retain()
        for c in self.clocks:
            if c["index"]==0:
                c["observations"]["front_late"] = deepcopy(inert_history(c["sign"], partial=840))
        self.assertTrue(self.selected()["rotation_priority"])
        self.assertFalse(self.selected()["support_priority"])

    def test_second_interval_reports_two_foot_readiness(self):
        self.retain()
        for c in self.clocks:
            if c["index"]==0:
                c["observations"]["front_late"] = deepcopy(inert_history(c["sign"], partial=900))
        score=self.grade()
        period=next(r for r in score["windows"] if r["arm"]=="front_late" and r["period"]=="post_delay" and r["index"]==0)
        self.assertFalse(period["support"])
        self.assertTrue(self.selected()["support_priority"])

    def test_absence_despite_full_support(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 0), 0, 1)

    def test_missing_first_reversal(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 1), 0, 1)

    def test_early_transfer(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 2), 0, 1)

    def test_late_opposition(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 3), 0, 1)

    def test_false_initial_support(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 4), 0, 1)

    def test_crossed_external_event(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 5), 0, 1)

    def test_boolean_event_time(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 6), 0, 1)

    def test_impossible_event_after_all_losses(self):
        with self.assertRaises(ValueError):
            d.validate_contrast(corrupt(self.clocks[0], 7), 0, 1)

    def test_wrong_window_end(self):
        self.clocks[0]["observations"]["rear_late"]["extended"]["last"] -= 1
        with self.assertRaises(ValueError):
            self.grade()

    def test_post_delay_count_mismatch(self):
        self.clocks[0]["observations"]["rear_late"]["post_delay"]["rotated"] += 1
        with self.assertRaises(ValueError):
            self.grade()

    def test_full_phase_loss_is_distinct(self):
        self.retain()
        self.clocks[0]["observations"]["front_late"] = deepcopy(inert_history(1, skip_rotation=1190))
        score=self.grade()
        period=next(r for r in score["windows"] if r["index"]==0 and r["arm"]=="front_late" and r["period"]=="through_phase")
        self.assertFalse(period["joint"])
        self.assertTrue(self.selected()["support_priority"])


class RetainedSeries:
    """Inert trace with separate timestamps for the hip and knee command changes."""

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
            ctrl = [float(k in changed and i >= (841 if k % 2 == 0 else self.miss)) for k in range(8)]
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
        a = self.clocks(1, 846)
        self.assertTrue(a["delivered"])
        self.assertEqual(a["edges"][0]["axes"], [841,846,None,None,None,None,None,None])

    def test_negative_joint_history(self):
        a = self.clocks(-1, 896)
        self.assertTrue(a["delivered"])
        self.assertEqual(a["edges"][1]["axes"], [None,None,None,None,None,None,841,896])

    def test_partial_delivery(self):
        a = self.clocks(1, 901)
        self.assertFalse(a["delivered"])
        self.assertTrue(all(not q["delivered"] for q in a["edges"]))
