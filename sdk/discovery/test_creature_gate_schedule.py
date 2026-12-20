"""Synthetic dispatch controls. Each unit runs without a world or an engine."""
import threading
import unittest
import creature_gate_schedule as s


class GateChecks(unittest.TestCase):
    def setUp(self):
        self.plan = [(x,"suite_"+str(i),i+1)
                     for i,x in enumerate(("left","right","containment","a","b","packed-readback"))]
        self.counts = {}

    def test_sequential(self):
        steps = []
        s.dispatch(self.plan,steps.append,self.counts,1)
        self.assertEqual(steps,list(range(6)))
        self.assertEqual(self.counts,{n:v for n,_,v in self.plan})

    def test_inflight_bound_and_exclusive(self):
        entered = set()
        completed = set()
        lock = threading.Lock()
        barrier = threading.Barrier(2,timeout=10)
        def run(i):
            with lock:
                entered.add(i)
                self.assertLessEqual(len(entered),2)
                if i in (2,5):
                    self.assertEqual(entered,{i})
                    self.assertEqual(completed,set(range(i)))
            if i not in (2,5):
                barrier.wait()
            with lock:
                entered.remove(i)
                completed.add(i)
        s.dispatch(self.plan,run,self.counts,2)
        self.assertEqual(completed,set(range(6)))
        self.assertEqual(list(self.counts),[n for n,_,_ in self.plan])

    def test_drain_and_stop(self):
        closed = set()
        def run(i):
            try:
                if i==0:
                    raise ValueError("rejected")
            finally:
                closed.add(i)
        with self.assertRaisesRegex(RuntimeError,"rejected"):
            s.dispatch(self.plan,run,self.counts,2)
        self.assertEqual(closed,{0,1})
        self.assertEqual(self.counts,{"right":2})

    def test_both_fail(self):
        def run(i):
            raise ValueError(str(i))
        with self.assertRaisesRegex(RuntimeError,"left.*right"):
            s.dispatch(self.plan,run,self.counts,2)
        self.assertFalse(self.counts)

    def test_identity_and_population(self):
        for plan in ([],self.plan*2,[("a","same",2),("b","same",3)],[("a","x",True)]):
            with self.assertRaises(ValueError):
                s.dispatch(plan,self.fail,{},2)
        for width in (0,3,True,None):
            with self.assertRaises(ValueError):
                s.dispatch(self.plan,self.fail,{},width)
        with self.assertRaises(ValueError):
            s.dispatch(self.plan,self.fail,{"claimed":1},2)

    def data(self):
        return {t:dict(width=w,owner=x,gate=y,complete=True,fingerprint="fixture")
                for t,w,x,y in (("a1",1,100,80),("b1",2,80,64),("b2",2,80,64),("a2",1,100,80))}

    def test_two_matched_savings(self):
        self.assertTrue(s.evaluate(self.data())["signal"])
        for tag in ("b1","b2"):
            for field in ("owner","gate"):
                rows=self.data()
                rows[tag][field]+=.001
                self.assertFalse(s.evaluate(rows)["signal"])

    def test_identity_fidelity_and_order(self):
        for k,v in (("width",1),("owner",float("nan")),("gate",0),("complete",False),("fingerprint","other")):
            rows=self.data()
            rows["b1"][k]=v
            with self.assertRaises(ValueError):
                s.evaluate(rows)
        with self.assertRaises(ValueError):
            s.evaluate(dict(reversed(list(self.data().items()))))


    def test_synthetic_roles_never_launch(self):
        c=dict(study="stand_entry_v1",entry_role="inward",campaign_id="creature_stand_entry_inward_v1",
               admission={"width":1})
        plan=[(key,key,1) for key in s.COMMON]+[s.TESTS]
        for tag,n in zip(s.TAGS,(1,2,2,1),strict=True):
            self.assertEqual(s.mode(c,plan,False,tag),n)
            with self.assertRaises(ValueError):
                s.mode(c,plan,True,tag)
            with self.assertRaises(ValueError):
                s.mode(dict(c,entry_role="outward"),plan,False,tag)

    def test_no_implicit_adoption(self):
        c=dict(study="mass_files_v1",admission={"width":1})
        plan=[(key,key,1) for key in s.COMMON]+[s.TESTS]
        self.assertEqual(s.mode(c,plan,True,None),1)
        for row in ({"width":True},{"width":3},{"width":1,"basis":{}},{"width":2}):
            with self.assertRaises((ValueError,FileNotFoundError)):
                s.mode(dict(c,admission=row),plan,True,None)
        with self.assertRaises(ValueError):
            s.mode(dict(c,study="stand_v1"),plan,True,None)

    def test_serial_tail_and_same_indices(self):
        plan=[(k,k,i+1) for i,k in enumerate(s.COMMON)]+[s.TESTS]
        for width in (1,2):
            seen={}
            def invoke(i):
                if i>=len(s.COMMON):
                    self.assertEqual(len(seen),len(s.COMMON))
                self.assertNotIn(i,seen)
                seen[i]=plan[i][0]
            q={}
            s.execute(plan,invoke,q,width)
            self.assertEqual(q,{k:v for k,_,v in plan})
            self.assertEqual(set(seen.values()),set(q))

    def test_unverified_stage_order(self):
        plan=[(k,k,1) for k in reversed(s.COMMON)]+[s.TESTS]
        with self.assertRaises(ValueError):
            s.execute(plan,self.fail,{},2)
        with self.assertRaises(ValueError):
            s.trial_id("extra")


if __name__=="__main__":
    unittest.main()
