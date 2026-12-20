"""Development delivery of resolved velocities to three existing host profiles.

Only the public core resolves the provider. Keep its baseline host receipt
intact and return a separate target vector, never a modified baseline receipt.
This module owns no worlds, solvers, replay state or provider memory.
"""
import math
import struct


PROFILES = {
    "mujoco": ("mujoco_per_actuator_force_limited_five_substep_development_v1",
               "sporespore_mujoco_adapter", "mujoco",
               "velocity_servo_per_actuator_force_limited_five_substep_development_v1", 1.0),
    "rapier_parry": ("rapier_force_based_velocity_only_v1",
                      "sporespore_rapier3d_adapter", "rapier3d",
                      "force_based_velocity_only", 1.0),
    "godot_jolt": ("godot_jolt_velocity_only_equivalence_v1",
                    "sporespore_godot_jolt_adapter", "godot_jolt",
                    "hinge_target_velocity_with_impulse_cap", -1.0),
}


class DeliveryError(ValueError):
    """Stop before any motor update when the two public receipts disagree."""


def check(ok, message):
    if not ok:
        raise DeliveryError(message)


def bits(value):
    check(type(value) in (float,int) and math.isfinite(value), "invalid_velocity")
    return struct.pack(">d", value)


def profile(host):
    check(host in PROFILES, "unknown_host")
    key, adapter, engine, motor, sign = PROFILES[host]
    return dict(schema_version="sporespore_velocity_only_host_profile_v1",
                profile_id=key, adapter_id=adapter, engine_id=engine, native_motor_model_id=motor,
                canonical_to_host_velocity_sign=sign, independent_native_position_feedback_applied=False,
                native_position_stiffness=0., retained_host_behavior_equivalence_target=host=="godot_jolt",
                host_response_characterized_for_this_profile=False, world_build_count=0,
                physical_acceptance_authority=False)


def _targets(host, request, mapping, resolution):
    """Internal checks on receipts returned directly by the same core call path."""
    p = profile(host)
    frame = request["deterministic_baseline"]
    step = frame["semantic_step"]
    sign = p["canonical_to_host_velocity_sign"]
    check(mapping["host_profile_id"] == p["profile_id"]
          and mapping["canonical_profile_id"] == frame["profile_id"]
          and all(mapping[k] == p[k] for k in ("engine_id","adapter_id","native_motor_model_id"))
          and bits(mapping["canonical_to_host_velocity_sign"]) == bits(sign)
          and bits(mapping["native_position_stiffness"]) == bits(0.)
          and mapping["independent_native_position_feedback_applied"] is False
          and mapping["host_response_characterized_for_this_profile"] is False
          and mapping["safe_no_actuation_preserved"] is True, "host_identity")
    check(all(x["world_build_count"] == 0 and x["physics_state_modified"] is False
              and x["physical_acceptance_authority"] is False for x in (mapping,frame,resolution))
          and all(x["canonical_to_host_mapping_owned_by_adapter"] is True for x in (resolution,frame))
          and resolution["deterministic"] is True, "invalid_authority")
    check(type(step) is int and step >= 0 and mapping["semantic_step"] == step
          and request["state"]["semantic_step"] == step
          and resolution["request_id"] == request["request_id"]
          and resolution["provider_id"] == request["provider_id"], "stale_identity")
    active = resolution["fallback_reason"] == "none"
    check(resolution["safe_no_actuation"] is frame["safe_no_actuation"]
          and resolution["adaptation_applied"] is active
          and resolution["deterministic_baseline_fallback_used"] is (not active)
          and not (active and frame["safe_no_actuation"]), "fallback_status")
    tables = [x["ordered_commands"] for x in (frame,mapping,resolution)]
    limits = request["safety_envelope"]["ordered_actuator_limits"]
    check(all(len(t)==8 for t in [*tables,limits])
          and len({q["actuator_id"] for q in tables[0]})==8, "command_count")
    out = []
    for raw,old,new,limit in zip(*tables,limits,strict=True):
        identity = raw["actuator_id"]
        expiry = raw["valid_through_step"]
        check(identity == old["actuator_id"] == new["actuator_id"] == limit["actuator_id"]
              and expiry == old["valid_through_step"] == new["valid_through_step"]
              and expiry >= step, "command_binding")
        check(old["native_target_position_rad"] is None and old["host_clamped"] is False
              and old["position_target_role"] == raw["position_target_role"], "position_or_host_clamp")
        baseline = raw["combined_canonical_target_velocity_rad_s"]
        cap = raw["maximum_target_speed_rad_s"]
        check(bits(baseline) == bits(old["canonical_target_velocity_rad_s"])
              == bits(new["baseline_canonical_target_velocity_rad_s"])
              and bits(sign*baseline) == bits(old["host_target_velocity_rad_s"])
              and bits(cap) == bits(old["maximum_host_target_speed_rad_s"])
              == bits(new["maximum_target_speed_rad_s"]) and abs(baseline) <= cap, "baseline_binding")
        applied = new["applied_correction_rad_s"]
        final = new["final_canonical_target_velocity_rad_s"]
        bits(applied)
        bits(final)
        if active:
            bound = limit["maximum_absolute_correction_rad_s"]
            prior = limit["previous_applied_correction_rad_s"]
            rate = limit["maximum_slew_per_step_rad_s"]
            check(abs(applied)<=bound and prior-rate<=applied<=prior+rate, "correction_bound")
            expected = baseline+applied
            if expected > cap:
                expected = cap
            elif expected < -cap:
                expected = -cap
            check(bits(final) == bits(expected), "resolved_velocity")
        else:
            check(applied == new["proposed_correction_rad_s"] == 0.
                  and not any(new[k] for k in ("absolute_correction_clamped","slew_clamped","final_speed_clamped"))
                  and bits(final) == bits(baseline), "fallback_bits")
        check(abs(final)<=cap and (not frame["safe_no_actuation"] or final == 0.), "host_speed")
        value = sign*final
        check(active or bits(value)==bits(old["host_target_velocity_rad_s"]), "fallback_host_bits")
        out.append(value)
    return out


def deliver(core, packet, host):
    """Resolve the whole request first. Refused packets cannot yield partial commands."""
    chosen = profile(host)
    result = core.resolve_adaptation_v1(packet)
    request = packet["provider_request"]
    baseline = core.canonical_velocity_host_map_v1(dict(
        schema_version="sporespore_canonical_velocity_host_map_request_v1",
        descriptor=request["descriptor"], canonical_actuation=request["deterministic_baseline"],
        host_profile=chosen))
    return dict(host=host,baseline_mapping=baseline,resolution=result,
                targets=_targets(host,request,baseline,result))
