"""Disposable mutation checks for the public adapter boundary evaluator."""
import copy
import unittest

import creature_provider_boundary as b


class BoundaryTests(unittest.TestCase):
    def fixture(self):
        commands = [dict(actuator_id=str(i),combined_canonical_target_velocity_rad_s=.8,
                         maximum_target_speed_rad_s=1.) for i in range(8)]
        source = dict(safe_no_actuation=False,ordered_commands=commands)
        reply = dict(fallback_reason="provider_absent",adaptation_applied=False,
            deterministic_baseline_fallback_used=True,safe_no_actuation=False,world_build_count=0,
            physics_state_modified=False,physical_acceptance_authority=False,
            ordered_commands=[dict(actuator_id=str(i),applied_correction_rad_s=0.,
                final_canonical_target_velocity_rad_s=.8) for i in range(8)])
        return dict(case="absent",request=dict(provider_request=dict(deterministic_baseline=source)),
                    calls=[reply,copy.deepcopy(reply)])

    def test_pass(self):
        self.assertEqual(b.grade(self.fixture(),"provider_absent"),[])

    def test_zero_sign(self):
        self.assertFalse(b.exact(-0.,0.))

    def test_missing_command(self):
        v = self.fixture()
        for x in v["calls"]:
            x["ordered_commands"].pop()
        self.assertIn("denominator",b.grade(v,"provider_absent"))

    def test_bad_reason(self):
        self.assertIn("reason_or_application",b.grade(self.fixture(),"provider_refused"))

    def test_unstable_or_wrong_correction(self):
        v = self.fixture()
        v["calls"][0]["ordered_commands"][0]["applied_correction_rad_s"] = .2
        self.assertEqual(b.grade(v,"provider_absent"),["not_repeatable","applied_delta_0"])

    def test_different_final_bits(self):
        v = self.fixture()
        for x in v["calls"]:
            x["ordered_commands"][7]["final_canonical_target_velocity_rad_s"] = .8000000000000002
        self.assertEqual(b.grade(v,"provider_absent"),["final_bits_7"])

    def test_host_error(self):
        v = dict(case="invalid_authority",calls=[dict(failure_code="ACTUATION_INVALID")]*2)
        self.assertEqual(b.grade(v,"ACTUATION_INVALID"),[])
        self.assertEqual(b.grade(v,"provider_absent"),["wrong_host_error"])

    def test_exact_clamp(self):
        v = self.fixture()
        v["case"] = "clamp"
        for x in v["calls"]:
            x.update(fallback_reason="none",adaptation_applied=True,deterministic_baseline_fallback_used=False)
            for cmd in x["ordered_commands"]:
                cmd.update(applied_correction_rad_s=.2,final_canonical_target_velocity_rad_s=1.)
        self.assertEqual(b.grade(v,"none"),[])


if __name__ == "__main__":
    unittest.main()
