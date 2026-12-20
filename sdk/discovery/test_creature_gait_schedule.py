"""Full budget and negative controls before any gait comparison."""
import unittest
from pathlib import Path

import creature_gait_schedule as g
import creature_gait_map as m
import creature_native as native


class GaitCoverage(unittest.TestCase):
    def test_assignments(self):
        cells,v,rows=g.panel(False)
        self.assertEqual(len({x["cell_id"] for x in cells}),120)
        for i in range(0,120,2):
            self.assertEqual(sorted(v[i:i+2]),[-.0035,.0035])
            self.assertEqual(cells[i]["descriptor"],cells[i+1]["descriptor"])
            self.assertEqual(cells[i]["profile"],cells[i+1]["profile"])
        for arm in m.ARMS:
            self.assertEqual(sum(t["arm"]==arm for t in rows)*768/120,307.2)

    def test_capacity(self):
        plan=g.read(g.PLAN)
        for n in ("2","4"):
            z=g.read(g.CAPACITY)
            z["projection"]["options"][n]["per_stream"]["controller" if n=="2" else "readback"]-=1
            with self.assertRaises(ValueError):
                g.check_budget(z,plan)
        for key,val in (("main_batches",1),("maximum_worlds_per_batch",3)):
            with self.assertRaises(ValueError):
                g.check_budget(g.read(g.CAPACITY),dict(plan,**{key:val}))

    def test_group_layout(self):
        for name in (g.ROUTE,g.MAIN):
            c=g.read(name)
            ids=[dict(cell_id=x["cell_id"],body_shape_sha256=x["descriptor"]["morphology_id"]) for x in c["cells"]]
            groups=native.partition(c,ids)
            self.assertEqual([x["cell_indices"] for x in groups],
                             [list(range(i,i+g.WIDTH)) for i in range(0,len(ids),g.WIDTH)])

    def test_routes(self):
        for tag,n in ((g.ROUTE,8),(g.MAIN,120)):
            plan=native.declaration(g.HERE/tag)
            g.validate(plan)
            self.assertEqual(len(plan["cells"]),n)
            self.assertEqual(plan["readback"]["reference_check"],n==8)

    def test_float_perturbation(self):
        d=g.read(g.MAIN)
        d["cells"][0]["motor_effectiveness"][0]-=.001
        with self.assertRaises(ValueError):
            g.validate(d)

    def test_selector_drift(self):
        d=g.read(g.MAIN)
        d["selection"]["minimum_height_m"]=.24
        with self.assertRaises(ValueError):
            g.validate(d)

    def test_clock_drift(self):
        c=g.read(g.MAIN)
        for k,x in (("outer_steps",767),("seed",1),("capture_mode","compact_v1"),
                    ("mass_rule",{}),("maximum_worlds_per_batch",3)):
            with self.assertRaises(ValueError):
                g.validate(dict(c,**{k:x}))

    def test_reject_dropped_candidate(self):
        c=g.read(g.MAIN)
        c["cells"].pop()
        with self.assertRaises(ValueError):
            g.validate(c)

    def test_route_refuses_missing_world(self):
        with self.assertRaises(ValueError):
            g.coverage(Path("."),g.read(g.ROUTE),dict(ok=True,synthetic=False,gpu_worlds=7))

    def fixture(self,passing):
        _,_,expected=g.panel(False)
        feature=m.behavior([0]*1203+[5]*20)
        rows=[]
        for t in expected:
            ok=passing(t)
            rows.append(dict(t,eligible=ok,behavior=feature,failure_codes=[] if ok else ["tilt"],
                            velocity_error_m_s=.09 if ok else None,steady_error_m_s=.1))
        return m.archive(rows,expected)

    def test_no_oracle_credit(self):
        table=self.fixture(lambda t: t["arm"]=="scheduler" or t["condition"]==0)
        outcome=m.screen(table,[2,4,19])
        self.assertEqual(outcome["exposed_scheduler_leads"],[2,4])
        self.assertFalse(outcome["selected_benefit_proven"])

    def test_reject_cross_profile_pair(self):
        # Each power has a passing profile, but they cannot serve both together.
        table=self.fixture(lambda t: t["arm"]=="scheduler" and t["profile_id"]=="wave_"+str(t["condition"]))
        self.assertEqual(m.screen(table,[2,4,19])["exposed_scheduler_leads"],[])
        self.assertEqual(m.choice(table,2,"coefficient"),"joint_population_27")

    def test_denominator_and_counterexample(self):
        table=self.fixture(lambda t:t["arm"]=="coefficient")
        self.assertEqual(m.screen(table,[2,4,19])["exposed_coefficient_leads"],[2,4])
        for bodies in ([2,4],[2,2,19],[2,4,19,25]):
            with self.assertRaises(ValueError):
                m.screen(table,bodies)


if __name__=="__main__":
    unittest.main()
