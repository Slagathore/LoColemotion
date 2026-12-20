"""Reject a different donor, a cheaper comparison or a mislabeled repeat."""
import unittest
from pathlib import Path

import creature_gait_transfer as g
import creature_native as native


class Transfer(unittest.TestCase):
    def test_unique_donors(self):
        self.assertEqual(g.donors(g.read(g.PREVIOUS)),g.read(g.PLAN)["choice"])

    def test_no_borrowed_score(self):
        p=g.read(g.PREVIOUS)
        q=next(r for r in p["all_owners"]["main"]["evidence"]["map"]["dispositions"]
               if r["arm"]=="scheduler" and r["body"]==19 and r["condition"] and r["kept"])
        q["both_pass"]=False
        with self.assertRaises(ValueError):g.donors(p)

    def test_missing_observations(self):
        p=g.read(g.PREVIOUS)
        p["all_owners"]["main"]["episodes"].pop()
        with self.assertRaises(ValueError):g.donors(p)

    def test_capacity(self):
        for n in ("1","2","4"):
            p=g.read(g.PREVIOUS)["storage"]
            g.capacity(p)
            p["projection"][n]["peak"]+=1
            with self.assertRaises(ValueError):g.capacity(p)

    def test_change_one_coordinate(self):
        p=g.proposals(g.read(g.source.SOURCE)["population_spec"],g.read(g.PLAN)["choice"])
        a,b=p[3][1],p[5][1]
        self.assertEqual([x-y for x,y in zip(a["ordered_coefficients"],b["ordered_coefficients"],strict=True)],
                         [0,0,0,0,.25,0,0,0])
        self.assertEqual(p[6][1]["schedule"],dict(p[4][1]["schedule"],front_lag_steps=102))
        self.assertEqual(g.action.schedule(p[6][1]["schedule"]),(348,72,102,1835))

    def test_budget(self):
        _,_,t=g.panel(False)
        self.assertEqual(len(t),84)
        for name in g.archive.ARMS:
            self.assertEqual(sum(v["arm"]==name for v in t)*12,288)

    def test_pair_slots(self):
        for ghost in (True,False):
            cells,speeds,labels=g.panel(ghost)
            pairs={}
            for i,t in enumerate(labels):
                key=t["body"],t["condition"],t["start"]
                self.assertEqual(speeds[i],(-.0045,.0045)[key[-1]])
                self.assertEqual(i%2,key[-1] if (key[0]+key[1])%2 else 1-key[-1])
                if t["arm"]=="fixed27":pairs[key]=cells[i]
                if t["arm"]=="repeat":self.assertEqual(cells[i],dict(pairs.pop(key),cell_id=t["cell_id"]))
            self.assertFalse(pairs)

    def test_group_layout(self):
        for name in (g.ROUTE,g.MAIN):
            c=g.read(name)
            ids=[dict(cell_id=x["cell_id"],body_shape_sha256=x["descriptor"]["morphology_id"]) for x in c["cells"]]
            self.assertEqual([x["cell_indices"] for x in native.partition(c,ids)],
                             [[i,i+1] for i in range(0,len(ids),2)])

    def test_original_evaluator(self):
        c=g.read(g.MAIN)
        c["selection"]["minimum_height_m"]=.24
        with self.assertRaises(ValueError):g.validate(c)

    def test_bound_contracts(self):
        for k in (g.ROUTE,g.MAIN):native.declaration(g.HERE/k)

    def test_refuse_drift(self):
        c=g.read(g.MAIN)
        for k,x in (("outer_steps",1439),("seed",1),("capture_mode","compact_v1"),
                    ("gait_design",{}),("maximum_worlds_per_batch",4),("admission",{})):
            with self.assertRaises(ValueError):g.validate(dict(c,**{k:x}))

    def test_missing_sign(self):
        c=g.read(g.MAIN)
        c["cells"].pop()
        with self.assertRaises(ValueError):g.validate(c)

    def test_power(self):
        c=g.read(g.ROUTE)
        c["cells"][0]["motor_effectiveness"][0]=1
        with self.assertRaises(ValueError):g.validate(c)

    def test_bad_lateral(self):
        c=g.read(g.ROUTE)
        c["initial_lateral_velocities_m_s"][0]=0.
        with self.assertRaises(ValueError):g.validate(c)

    def test_unsigned_repeat(self):
        v=dict(ctrl=[0.],before_qvel=[0.],before_qpos=[-.1])
        g.same_inputs(v,v.copy())
        for k in v:
            with self.assertRaises(ValueError):g.same_inputs(v,dict(v,**{k:[-0.]}))

    def test_length_drift(self):
        v=dict(ctrl=[1.],before_qvel=[0.],before_qpos=[])
        with self.assertRaises(ValueError):g.same_inputs(v,dict(v,ctrl=[]))

    def test_wrong_anchor(self):
        c=g.read(g.MAIN)
        c["predecessor"]["sha256"]="0"*64
        with self.assertRaises(ValueError):g.validate(c)

    def test_missing_route(self):
        with self.assertRaises(ValueError):
            g.coverage(Path("."),g.read(g.ROUTE),dict(ok=True,synthetic=False,gpu_worlds=9))
