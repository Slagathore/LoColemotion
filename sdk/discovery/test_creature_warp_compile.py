"""No execution of engine or compiler code in these controls."""
import unittest
import creature_warp_compile as check


class CompileChecks(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(mode=name,effective_mode=name,device="fixture",module_source="source",
                        world_build_count=0,solver_steps=0,compiled=True,stage="load_module",
                        physical_acceptance_authority=False,mixed_reduction=False,exception=None)
                   for name in check.MODES]

    def test_pair(self):
        self.assertEqual(check.classify(self.rows),"both_compiled_no_physical_inference")

    def test_specific_barrier(self):
        self.rows[1].update(compiled=False,exception="WarpCodegenError",mixed_reduction=True)
        self.assertEqual(check.classify(self.rows),"run_to_run_sensor_codegen_refused")

    def test_default_failure(self):
        self.rows[0].update(compiled=False)
        self.assertEqual(check.classify(self.rows),"inconclusive_default")

    def test_other_failure(self):
        self.rows[1].update(compiled=False,exception="TimeoutError",mixed_reduction=True)
        self.assertEqual(check.classify(self.rows),"inconclusive_other_failure")

    def test_diagnostic_fields(self):
        parts=["Deterministic mode","_sensor_tactile","mixing","max","add","sensordata_out"]
        self.assertTrue(check.refusal(" ".join(parts)))
        for p in parts:
            self.assertFalse(check.refusal(" ".join(k for k in parts if p!=k)))

    def test_scope_drift(self):
        for k,v in dict(device="crossed",module_source="drift",stage="import",world_build_count=1,
                        solver_steps=1,effective_mode="unknown",physical_acceptance_authority=True).items():
            with self.subTest(k=k),self.assertRaises(ValueError):
                check.classify([self.rows[0],dict(self.rows[1],**{k:v})])

    def test_order_and_denominator(self):
        for rows in (self.rows[::-1],[],self.rows[:1],self.rows*2):
            with self.assertRaises(ValueError):
                check.classify(rows)

    def test_package_pins(self):
        plan=check.read(check.PLAN)
        check.runtime(plan)
        check.check_inputs(plan)
        for bad in (dict(plan,source_pins=plan["source_pins"][:-1]),dict(plan,prerequisite="other")):
            with self.assertRaises(ValueError):
                check.check_inputs(bad)
        for field,item in (("interpreter","wrong"),("device","cpu"),("timeout_s",601)):
            with self.assertRaises(ValueError):
                check.runtime(dict(plan,**{field:item}))
        plan["package_files"]["mujoco_warp/_src/sensor.py"]="drift"
        with self.assertRaises(ValueError):
            check.runtime(plan)


if __name__=="__main__":
    unittest.main()
