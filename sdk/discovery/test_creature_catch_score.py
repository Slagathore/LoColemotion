"""Synthetic comparisons of both directions, every copy, and failed inputs."""

from unittest import TestCase
from copy import deepcopy
import random

from creature_catch_roster import assignments
from creature_catch_score import assess, coverage_metrics
from check_creature_catch_score import independent_assessment, independently_count


def example(which,win):
    rows = []
    for pose,slot,arm in assignments(which):
        hit = win(pose,slot,arm)
        name = f"catch_{which}_{pose}_{slot:03d}"
        m = dict(cell_id=name,seed=1062602,code=arm,pose=pose,slot=slot,vetoes=[],admissible=True,
                 first_command_change=None if arm is None else 0)
        r = dict(m,pitch_degrees=80,valid_stand=hit,target_contact=True,joint_limit_steps=0,
                 prefix=deepcopy(m),followup=deepcopy(m),
                 standing=dict(stood=hit,windows={"7200": dict(supported=dict(terminal=300 if hit else 0),
                                     loaded=dict(first=900 if hit else None,count=int(hit)),joint_solves=0,joint_first=None)}))
        if arm in (3001,3002,1131):
            r.update(landing=dict(first=47,delivered=True))
        rows.append(r)
    for i in range(0,len(rows),8):
        group = rows[i:i+8]
        originals = [r["cell_id"] for r in group if r["code"]==1131]
        positive = next(r["cell_id"]for r in group if r["code"]==3001)
        for r in group:
            if r["cell_id"]==originals[1]:
                r.update(replicate=dict(control=originals[0]))
            if r["code"] in (3001,3002):
                r.update(pairs=[dict(control=k,identified=True,effect_command=160)for k in originals],
                         response=dict(first=160,trigger=159,count=1,stop=161),both_identified=True)
            if r["code"]==3002:
                r.update(reversal=dict(control=positive,identified=True))
    return rows


def fixture(win=lambda p,k,c:p>6 and c==3001):
    return {role:example(role,win)for role in ("first","second")}


def refuse(row,reason):
    row.update(vetoes=[reason],admissible=False,valid_stand=False)


class Scoring(TestCase):
    def compare(self,panels):
        original = deepcopy(panels)
        a,b = assess(panels),independent_assessment(panels)
        self.assertEqual(a,b)
        self.assertEqual(panels,original)
        return a

    def test_directions(self):
        for sign in (3001,3002):
            data = fixture(lambda p,k,c:p>6 and c==sign)
            report = self.compare(data)
            self.assertEqual(report["valid_stands"],8)
            self.assertTrue(report["signs"][sign-3001]["isolated_gain"])
            self.assertFalse(report["signs"][3002-sign]["isolated_gain"])

    def test_both_directions(self):
        results = self.compare(fixture(lambda p,k,c:c in (3001,3002)))
        self.assertTrue(all(k["repeated_on_both_sides"]for k in results["signs"]))
        self.assertFalse(any(k["isolated_gain"]for k in results["signs"]))

    def test_other_pose_interruption(self):
        x = self.compare(fixture(lambda p,k,c:(p==5 and c==222)or(p>6 and c==3001)))
        self.assertFalse(x["signs"][0]["isolated_gain"])
        self.assertEqual(x["signs"][0]["cases"][1]["loss"],4)

    def test_no_best_copy(self):
        for veto in (False,True):
            for i in (0,1):
                x = fixture()
                both = [r for r in x["second"]if r["pose"]==8 and r["code"]==1131]
                if veto:
                    refuse(both[i],"initial_load")
                else:
                    both[i]["valid_stand"]=both[i]["standing"]["stood"]=True
                    both[i]["standing"]["windows"]["7200"]["supported"]["terminal"]=300
                z = self.compare(x)["signs"][0]
                self.assertFalse(z["isolated_gain"])
                self.assertEqual(z["cases"][-1]["win"],3)

    def test_changed_or_missing_alignment(self):
        for arm in (3001,3002):
            for slot in range(2):
                groups = fixture()
                changed = next(r for r in groups["first"] if r["pose"]==7 and r["code"]==arm)
                changed["pairs"][slot]["identified"]=changed["both_identified"]=False
                self.assertFalse(self.compare(groups)["signs"][0]["isolated_gain"])

    def test_no_treatment(self):
        for arm in (3001,3002):
            rows = example("route",lambda *v:False)
            for r in rows:
                if r["pose"] in (7,8) and r["code"]==arm:
                    refuse(r,"missing_response")
                    r["response"].update(first=None,count=0)
                    r["both_identified"]=False
                    for pair in r["pairs"]:
                        pair.update(effect_command=None,identified=False)
            check = coverage_metrics(rows,"route")
            self.assertEqual(independently_count(rows,"route"),check)
            self.assertFalse(check["ready"])
            self.assertTrue(check["complete"])

    def test_pilot(self):
        rows = example("route",lambda *v:False)
        self.assertTrue(coverage_metrics(rows,"route")["ready"])
        self.assertEqual(coverage_metrics(rows,"route"),independently_count(rows,"route"))
        with self.assertRaises((RuntimeError,ValueError)):
            assess(dict(route=rows))

    def test_false_credit(self):
        for channel in ("valid_stand","admissible","both_identified"):
            panels = fixture()
            r = next(u for u in panels["first"]if u["code"]==3001)
            r[channel]=not r[channel]
            with self.assertRaises((RuntimeError,ValueError)):
                assess(panels)

    def test_prior_switch(self):
        rows = example("route",lambda *v:False)
        r = next(q for q in rows if q["code"]==1131)
        r["landing"].update(first=48,delivered=False)
        refuse(r,"late_or_missing_switch")
        a,b = coverage_metrics(rows,"route"),independently_count(rows,"route")
        self.assertEqual(a,b)
        self.assertFalse(a["ready"])

    def test_false_switch(self):
        rows = example("route",lambda *v:False)
        r = next(q for q in rows if q["code"]==3001)
        for wrong in (-1,48,None):
            r["landing"]["first"]=wrong
            with self.assertRaises((RuntimeError,ValueError)):
                coverage_metrics(rows,"route")

    def test_direct_match(self):
        panels = fixture()
        other = next(x for x in panels["first"] if x["pose"]==8 and x["code"]==3002)
        other["reversal"]["identified"] = False
        r = self.compare(panels)["signs"][0]
        self.assertTrue(r["repeated_on_both_sides"])
        self.assertFalse(r["isolated_gain"])
        self.assertEqual(r["cases"][-1]["isolated_win"],3)

    def test_safety_veto(self):
        for arm in (1131,3002):
            data = fixture()
            r = next(x for x in data["second"] if x["pose"]==7 and x["code"]==arm)
            refuse(r,"safe_no_actuation")
            a = self.compare(data)["signs"][0]
            self.assertTrue(a["repeated_on_both_sides"])
            self.assertFalse(a["isolated_gain"])

    def test_balance(self):
        for move in (lambda d:d.pop("second"), lambda d:d["first"].pop(),
                     lambda d:d["second"].reverse(),lambda d:d["first"].__setitem__(0,d["first"][4])):
            data = fixture()
            move(data)
            for name in (assess,independent_assessment):
                with self.assertRaises((RuntimeError,ValueError)):
                    name(data)

    def test_mixed(self):
        rand = random.Random(1062602)
        for _ in range(18):
            groups = fixture(lambda *x: rand.random()<.25)
            for rows in groups.values():
                for r in rows:
                    if rand.random()<.06:
                        refuse(r,"joint")
                        r["standing"]["windows"]["7200"].update(joint_first=128,joint_solves=1)
                        r["standing"]["stood"]=False
                        r["joint_limit_steps"]=1
            self.compare(groups)
