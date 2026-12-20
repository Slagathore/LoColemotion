"""Refuse crossed snapshots, partial comparisons and clock fabrication."""
import json
import unittest
from unittest.mock import patch

import creature_admission as a


class Timing(unittest.TestCase):
    def setUp(self):
        self.c=dict(study="distal_loading_v1",campaign_id="creature_distal_loading_positive_reference_v1",
                    distal_role="positive_reference",admission=dict(width=1))
        self.plan=[(k,k,1) for k in a.COMMON]+[a.prefix.TESTS,a.TESTS]
        self.r=dict(ok=True,synthetic=False,owner_offsets_s=dict(zip(a.PHASES,range(1,9))),
                    gate_wall_s=.9,wall_s=9.,worker=dict(wall_s=.8))

    def test_complete(self):
        self.assertEqual(sum(a.intervals(self.r).values()),9.)

    def test_synthetic(self):
        r={}
        clock=a.Clock(3.,False,r)
        with patch.object(a.time,"monotonic",side_effect=[4.,5.,6.,7.]):
            for k in a.PHASES[:4]:
                clock.mark(k)
        clock.complete()
        self.assertEqual(a.intervals(dict(r,ok=True,synthetic=True,gate_wall_s=1.,wall_s=4.))["remaining"],0.)

    def test_missing(self):
        with self.assertRaises(ValueError):
            a.Clock(0.,True,{}).complete()
        self.r["owner_offsets_s"].pop("worker")
        with self.assertRaises(ValueError):
            a.intervals(self.r)

    def test_duplicate(self):
        clock=a.Clock(0.,True,{})
        clock.mark("source")
        with self.assertRaises(ValueError):
            clock.mark("source")

    def test_nonfinite_or_backwards(self):
        for x in (.1,1.5,float("nan"),float("inf"),True):
            self.r["owner_offsets_s"]["tests"]=x
            with self.assertRaises(ValueError):
                a.intervals(self.r)

    def test_invalid_total(self):
        for x in (0.,2.,float("nan")):
            with self.assertRaises(ValueError):
                a.intervals(dict(self.r,gate_wall_s=x))
        with self.assertRaises(ValueError):
            a.intervals(dict(self.r,wall_s=7.))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            a.intervals(dict(self.r,ok=False))
        with self.assertRaises(ValueError):
            a.intervals(dict(self.r,worker=dict(wall_s=2.)))

    def test_fresh_roles(self):
        self.assertEqual([a.mode(self.c,self.plan,False,k) for k in a.TAGS],[1,2,2,1])
        self.assertTrue(all(a.trial_id(k)!=a.prefix.trial_id(k) for k in a.TAGS))

    def test_trial_isolation(self):
        for k in a.TAGS:
            with self.assertRaises(ValueError):
                a.mode(self.c,self.plan,True,k)
            with self.assertRaises(ValueError):
                a.mode(dict(self.c,distal_role="negative_reference"),self.plan,False,k)

    def test_changed_order(self):
        for p in (list(reversed(self.plan)),self.plan[:-1],self.plan[:-2]+[a.TESTS]):
            with self.assertRaises(ValueError):
                a.mode(self.c,p,False,None)

    def test_serial(self):
        self.assertEqual(a.mode(self.c,self.plan,True,None),1)
        for opts in (dict(width=True),dict(width=1,basis={}),dict(width=3)):
            with self.assertRaises(ValueError):
                a.mode(dict(self.c,admission=opts),self.plan,True,None)

    def test_no_proof(self):
        with self.assertRaises((ValueError,FileNotFoundError)):
            a.mode(dict(self.c,admission={"width":2}),self.plan,True,None)

    def test_cross_study(self):
        with self.assertRaises(ValueError):
            a.mode(dict(self.c,study="stand_entry_v1"),self.plan,False,None)
        with self.assertRaises(ValueError):
            a.trial_id("a3")

    def test_decision(self):
        pairs={k:dict(width=1 if k[0]=="a" else 2,gate=5 if k[0]=="a" else 4,
                      owner=10 if k[0]=="a" else 8,complete=True,fingerprint="a") for k in a.TAGS}
        self.assertTrue(a.evaluate(pairs)["signal"])
        pairs["b2"]["gate"]=4.01
        self.assertFalse(a.evaluate(pairs)["signal"])
        pairs["a2"]["fingerprint"]="different"
        with self.assertRaises(ValueError):
            a.evaluate(pairs)
