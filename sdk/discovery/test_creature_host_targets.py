"""Delivery checks use synthetic receipts, never input from a challenge body."""
import copy
import math
import unittest
from unittest.mock import Mock

import creature_host_targets as targets


def packet(host="mujoco",active=False):
    common = dict(world_build_count=0,physics_state_modified=False,physical_acceptance_authority=False,
                  ordered_commands=[])
    frame = dict(copy.deepcopy(common),semantic_step=7,profile_id="canonical",safe_no_actuation=not active,
                 canonical_to_host_mapping_owned_by_adapter=True)
    request = dict(request_id="r",provider_id="p",state=dict(semantic_step=7),descriptor={},
                   deterministic_baseline=frame,safety_envelope=dict(ordered_actuator_limits=[]))
    p = targets.profile(host)
    mapping = {k:p[k] for k in ("adapter_id","engine_id","native_motor_model_id","canonical_to_host_velocity_sign",
               "independent_native_position_feedback_applied","native_position_stiffness",
               "host_response_characterized_for_this_profile")}
    mapping.update(copy.deepcopy(common),host_profile_id=p["profile_id"],canonical_profile_id="canonical",
                   semantic_step=7,safe_no_actuation_preserved=True)
    result = dict(copy.deepcopy(common),deterministic=True,canonical_to_host_mapping_owned_by_adapter=True,
                  request_id="r",provider_id="p",safe_no_actuation=not active,adaptation_applied=active,
                  deterministic_baseline_fallback_used=not active,fallback_reason="none" if active else "provider_absent")
    for j in range(8):
        label="axis"+str(j)
        v=(1. if j%2 else -.5) if active else (-0. if j%2 else 0.)
        limit=dict(actuator_id=label,maximum_absolute_correction_rad_s=.25,
                   previous_applied_correction_rad_s=.10,maximum_slew_per_step_rad_s=.02)
        request["safety_envelope"]["ordered_actuator_limits"].append(limit)
        frame["ordered_commands"].append(dict(actuator_id=label,combined_canonical_target_velocity_rad_s=v,
            valid_through_step=7,maximum_target_speed_rad_s=1.,position_target_role="provenance_and_bounds_only"))
        mapping["ordered_commands"].append(dict(actuator_id=label,canonical_target_velocity_rad_s=v,
            host_target_velocity_rad_s=mapping["canonical_to_host_velocity_sign"]*v,
            valid_through_step=7,native_target_position_rad=None,host_clamped=False,
            maximum_host_target_speed_rad_s=1.,position_target_role="provenance_and_bounds_only"))
        result["ordered_commands"].append(dict(actuator_id=label,baseline_canonical_target_velocity_rad_s=v,
            final_canonical_target_velocity_rad_s=min(v+.1,1.) if active else v,
            applied_correction_rad_s=.1 if active else 0.,proposed_correction_rad_s=.1 if active else 0.,
            valid_through_step=7,maximum_target_speed_rad_s=1.,absolute_correction_clamped=False,
            slew_clamped=False,final_speed_clamped=active and v==1.))
    return [host,request,mapping,result]


class DeliveryTests(unittest.TestCase):
    def test_ordered_active_and_limited_targets(self):
        for host,sign in [("mujoco",1.),("rapier_parry",1.),("godot_jolt",-1.)]:
            self.assertEqual(targets._targets(*packet(host,True)),[-.4*sign,sign]*4)

    def test_untouched_signed_fallback(self):
        for host in targets.PROFILES:
            args=packet(host)
            snapshot=copy.deepcopy(args)
            expected=[0.,-0.]*4 if host!="godot_jolt" else [-0.,0.]*4
            self.assertEqual(list(map(float.hex,targets._targets(*args))),list(map(float.hex,expected)))
            self.assertEqual(args,snapshot)

    def test_refusal_before_mapping(self):
        core=Mock()
        core.resolve_adaptation_v1.side_effect=ValueError("invalid")
        with self.assertRaisesRegex(ValueError,"invalid"):
            targets.deliver(core,{},"mujoco")
        core.canonical_velocity_host_map_v1.assert_not_called()

    def test_unknown_host(self):
        core=Mock()
        with self.assertRaisesRegex(targets.DeliveryError,"unknown_host"):
            targets.deliver(core,{},"rapier3d")
        core.resolve_adaptation_v1.assert_not_called()

    def test_preserve_baseline_receipt(self):
        host,request,mapping,result=packet("godot_jolt",True)
        core=Mock()
        core.resolve_adaptation_v1.return_value=result
        core.canonical_velocity_host_map_v1.return_value=mapping
        row=targets.deliver(core,dict(provider_request=request),host)
        self.assertEqual(row["targets"],[.4,-1.]*4)
        self.assertEqual(row["baseline_mapping"]["ordered_commands"][0]["host_target_velocity_rad_s"],.5)

    def changed(self,part,key,value,case,slot=None,active=False):
        args=packet(active=active)
        obj=args[part] if slot is None else args[part]["ordered_commands"][slot]
        obj[key]=value
        with self.assertRaisesRegex(targets.DeliveryError,case):
            targets._targets(*args)

    def test_sign_or_profile_changed(self):
        for key,x in (("canonical_to_host_velocity_sign",-1.),("adapter_id","other"),
                      ("native_position_stiffness",.1),("engine_id","godot_jolt")):
            self.changed(2,key,x,"host_identity")

    def test_world_authority(self):
        for part in (2,3):
            self.changed(part,"physics_state_modified",True,"invalid_authority")
            self.changed(part,"physical_acceptance_authority",True,"invalid_authority")

    def test_crossed_requests(self):
        self.changed(2,"semantic_step",6,"stale_identity")
        self.changed(3,"request_id","earlier","stale_identity")
        self.changed(3,"provider_id","foreign","stale_identity")

    def test_safe_active_rejected(self):
        self.changed(3,"safe_no_actuation",True,"fallback_status",active=True)
        self.changed(3,"fallback_reason","none","fallback_status")

    def test_missing_or_reordered_axis(self):
        self.changed(3,"ordered_commands",[],"command_count")
        self.changed(2,"actuator_id","axis2","command_binding",7)
        self.changed(3,"valid_through_step",8,"command_binding",7)

    def test_host_position_or_clamp(self):
        self.changed(2,"native_target_position_rad",0.,"position_or_host_clamp",1)
        self.changed(2,"host_clamped",True,"position_or_host_clamp",1)

    def test_sign_loss_in_either_receipt(self):
        self.changed(2,"host_target_velocity_rad_s",0.,"baseline_binding",7)
        self.changed(3,"final_canonical_target_velocity_rad_s",0.,"fallback_bits",7)
        self.changed(3,"baseline_canonical_target_velocity_rad_s",0.,"baseline_binding",7)

    def test_nonfinite_or_boolean_command(self):
        for scalar in (True,math.nan,math.inf):
            self.changed(3,"final_canonical_target_velocity_rad_s",scalar,"invalid_velocity",6)

    def test_correction_limit_and_recomposition(self):
        self.changed(3,"applied_correction_rad_s",.121,"correction_bound",6,True)
        self.changed(3,"applied_correction_rad_s",.3,"correction_bound",6,True)
        self.changed(3,"final_canonical_target_velocity_rad_s",.3,"resolved_velocity",6,True)

    def test_withdrawal_cannot_keep_correction(self):
        self.changed(3,"applied_correction_rad_s",.1,"fallback_bits",5)
        self.changed(3,"proposed_correction_rad_s",.1,"fallback_bits",5)
        self.changed(3,"slew_clamped",True,"fallback_bits",5)
