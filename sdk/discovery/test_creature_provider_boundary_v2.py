"""Adversarial controls for the reset and signed-zero comparison."""
import copy
import itertools
import json
import unittest

import creature_provider_boundary_v2 as testee


class Controls(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(testee.PLAN.read_bytes())
        limits = [dict(previous_applied_correction_rad_s=.4,maximum_absolute_correction_rad_s=.5,
                       maximum_slew_per_step_rad_s=.2) for _ in range(8)]
        commands = [dict(actuator_id=str(i),combined_canonical_target_velocity_rad_s=-0.,
                         maximum_target_speed_rad_s=1.,valid_through_step=0) for i in range(8)]
        request = dict(provider_request=dict(safety_envelope=dict(ordered_actuator_limits=limits),
            deterministic_baseline=dict(safe_no_actuation=True,ordered_commands=commands),
            provider_memory=dict(sequence=1,reset_epoch=3)),provider_response=None)
        actual = [dict(actuator_id=str(i),maximum_target_speed_rad_s=1.,valid_through_step=0,
                    baseline_canonical_target_velocity_rad_s=-0.,proposed_correction_rad_s=0.,
                    applied_correction_rad_s=0.,final_canonical_target_velocity_rad_s=-0.,
                    absolute_correction_clamped=False,slew_clamped=False,final_speed_clamped=False) for i in range(8)]
        self.call = dict(safe_no_actuation=True,world_build_count=0,physics_state_modified=False,
           physical_acceptance_authority=False,fallback_reason="provider_absent",adaptation_applied=False,
           deterministic_baseline_fallback_used=True,ordered_commands=actual,
           provider_status=None,next_memory=dict(sequence=1,reset_epoch=3))
        self.row = dict(case="negative_zero",request=request,calls=[self.call,copy.deepcopy(self.call)])

    def faults(self):
        return testee.evaluate(self.row,"provider_absent")

    def test_design(self):
        self.assertEqual(len(self.plan["cases"]),36)
        self.assertEqual(set(testee.RESET.values()),set(itertools.product((0,1),repeat=3)))
        self.assertEqual(set(testee.SIGNED),set(self.plan["zero_sign_faults_expected_on_predecessors"]))

    def test_zero(self):
        self.assertEqual(self.faults(),[])

    def test_signed_change(self):
        for call in self.row["calls"]:
            call["ordered_commands"][7]["final_canonical_target_velocity_rad_s"]=0.
        self.assertEqual(self.faults(),["final_bits_7"])

    def test_unexpected_reset(self):
        self.call["next_memory"]["reset_epoch"]+=1
        self.assertIn("memory_or_status",self.faults())

    def test_unbound_fixture(self):
        self.row["request"]["provider_request"]["deterministic_baseline"]["ordered_commands"][0]["combined_canonical_target_velocity_rad_s"]=0.
        self.assertIn("signed_input_0",self.faults())

    def test_clamp_drift(self):
        self.call["ordered_commands"][0]["slew_clamped"]=True
        self.assertIn("command_fields_0",self.faults())

    def test_reason(self):
        self.call["fallback_reason"]="provider_unsupported"
        self.assertIn("reason_or_application",self.faults())

    def test_typed_error(self):
        self.row["calls"]=[{"failure_code":"ACTUATION_INVALID"}]*2
        self.assertEqual(testee.evaluate(self.row,"ACTUATION_INVALID"),[])
        self.assertIn("unexpected_host_error",self.faults())

    def test_changed_call(self):
        self.call["ordered_commands"][2]["baseline_canonical_target_velocity_rad_s"]=0.
        self.assertEqual(self.faults(),["not_repeatable","command_fields_2"])

    def test_early_refusal(self):
        with self.assertRaises(ValueError):
            testee.execute("other",None,"")
