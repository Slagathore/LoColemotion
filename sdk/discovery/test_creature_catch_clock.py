import unittest
import struct

from creature_catch_clock import Timeline, compare
from check_creature_catch_clock import clocks


class Alignment(unittest.TestCase):
    @staticmethod
    def fixtures():
        t=Timeline()
        t.commands=[(b"a",struct.pack("<8f",*([0.]*8)))]*1440
        t.start=b"pose"
        t.states=[(b"unchanged",.5,(7,9),(.08,.05))]*7200
        return t

    def read(self,a,b,when):
        first=compare(a,b,when)
        self.assertEqual(first,clocks(a,b,when))
        return first

    def test_timing(self):
        from copy import deepcopy
        for k in (0,1,241,1439,None):
            a,b=self.fixtures(),self.fixtures()
            sample=self.read(a,b,k)
            self.assertTrue(sample["exact_inputs_and_states"])
            self.assertFalse(sample["identified"])
            if k is None:
                self.assertEqual(sample["before"]["count"],7200)
                self.assertEqual(sample["after"]["count"],0)
                continue
            b.commands[k]=(b"a",struct.pack("<8f",*[.2 if j in (0,2)else 0. for j in range(8)]))
            at=k*5
            b.states[at]=(b"changed",.4998,(3,5,7,9),None)
            r=self.read(a,b,k)
            self.assertTrue(r["identified"])
            self.assertEqual(r["first_possible_step"],at+1)
            self.assertEqual(r["first"]["state"],at+1)
            self.assertEqual(r["first"]["numeric"],k)
            self.assertEqual(r["before"]["count"],at)
            for key in ("first_alignment","first_support","first_undefined"):
                self.assertEqual(r["after"][key],at+1)
            if k:
                for mark,permit in [
                    ((b"changed",.5,(7,9),(.08,.05)),True),
                    ((b"unchanged",.4999,(7,9),(.08,.05)),False),
                    ((b"unchanged",.5,(7,),(.08,.05)),False),
                    ((b"unchanged",.5,(7,9),(.08,.05002)),False),
                    ((b"unchanged",.5,(7,9),None),False)]:
                    copy=deepcopy(b)
                    copy.states[at-1]=mark
                    result=self.read(a,copy,k)
                    self.assertIs(result["within_envelope"],permit)
                    self.assertFalse(result["identified"])
            b.commands[k]=(b"b",b.commands[k][1])
            self.assertFalse(self.read(a,b,k)["identified"])

    def test_signed_zero(self):
        a,b=self.fixtures(),self.fixtures()
        b.commands[20]=(b"a",struct.pack("<8f", *([-0.]*8)))
        b.commands[21]=(b"a",struct.pack("<8f", *([.015]*8)))
        summary=self.read(a,b,21)
        self.assertEqual((summary["first"]["word"],summary["first"]["numeric"]),(20,21))
        self.assertFalse(summary["identified"])

    def test_no_effect(self):
        a,b=self.fixtures(),self.fixtures()
        b.states[-1]=(b"changed",.5,(),None)
        result=self.read(a,b,None)
        self.assertEqual(result["before"]["first_undefined"],7200)
        self.assertFalse(result["identified"])
        self.assertIsNone(result["first_possible_step"])

    def test_reset_changes(self):
        a,b=self.fixtures(),self.fixtures()
        b.start=b"different"
        for method in (compare,clocks):
            with self.assertRaises((ValueError,RuntimeError)):
                method(a,b,0)
        b.start=a.start
        b.states.pop()
        for method in (compare,clocks):
            with self.assertRaises((ValueError,RuntimeError)):
                method(a,b,0)
