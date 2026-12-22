"""Retain and verify delivery on every compact walking step, including fallbacks."""
import math

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from gpu_quadruped_model import f32
import creature_support_feedback as provider


def project(control):
    resolved = control["resolution"]
    commands = resolved["ordered_commands"]
    reply = control["resolution_request"]["provider_response"]
    state = control["request"]["state"]
    require(state["semantic_step"] == control["outer_step"]
            and [x["position_rad"] for x in state["ordered_joint_observations"]]
            == control["native_observation"]["qpos"][7:], "Sweep prepared joint or clock mismatch")
    require([x["actuator_id"] for x in commands] == provider.wave.MOTORS, "Sweep resolution order")
    if reply is not None:
        require([x["actuator_id"] for x in reply["ordered_corrections"]] == provider.wave.MOTORS
                and reply["status"] == "applied", "Sweep provider order or status")
    return dict(
        source=None if reply is None else [reply["provenance"][k] for k in ("provider_id", "model_id")],
        proposed=None if reply is None else [x["canonical_velocity_delta_rad_s"] for x in reply["ordered_corrections"]],
        reason=resolved["fallback_reason"],
        baseline=[x["baseline_canonical_target_velocity_rad_s"] for x in commands],
        applied=[x["applied_correction_rad_s"] for x in commands],
        limit=[x["maximum_target_speed_rad_s"] for x in commands],
        orientation=[state["base_pose_world"]["orientation_xyzw"][k] for k in "xyzw"],
        rate=[state["base_twist_world"]["angular_velocity_rad_s"][k] for k in "xz"],
        contacts=[row["presence"] for row in state["ordered_contact_observations"]],
    )


def vector(value, count):
    return type(value) is list and len(value) == count and all(
        type(x) in (int, float) and math.isfinite(x) for x in value)


def expected(cell, row, item):
    profile, step = cell["profile"], row["outer_step"]
    if profile["factor"] is None:
        return None, None
    if "stroke" in profile:
        import creature_stroke_action as stroke
        proposal = stroke.request(step, stroke.verify(profile))
        source = stroke.PROVIDER
    elif "support" in profile:
        settings = provider.verify(profile)
        proposal = provider.correction(cell["descriptor"], step, row["prepared_qpos"][7:],
            item["orientation"], item["rate"], item["contacts"], settings)
        source = provider.PROVIDER
    else:
        proposal = [k*x for k, x in zip(profile["ordered_coefficients"], item["baseline"], strict=True)]
        source = provider.wave.base.PROVIDER_ID
        if "schedule" in profile:
            clock = tuple(profile["schedule"][k] for k in provider.wave.PARAMETERS)
            extra = provider.wave.wave_delta(step, clock)
            proposal = [x+y for x, y in zip(proposal, extra, strict=True)]
            source = provider.wave.PROVIDER
    return [source, profile["id"]], proposal


def replay(row, cell, motors, previous):
    """Recover proposed, slew-limited and velocity-limited words in that order."""
    v = row["delivery"]
    require(type(v) is dict and set(v) == {"source", "proposed", "reason", "baseline",
            "applied", "limit", "orientation", "rate", "contacts"}, "Sweep delivery fields")
    require(vector(v["orientation"], 4) and vector(v["rate"], 2)
            and abs(sum(x*x for x in v["orientation"]) - 1.) <= 2.e-5
            and type(v["contacts"]) is list and len(v["contacts"]) == 4
            and all(type(x) is bool for x in v["contacts"]), "Sweep delivery inputs")
    require(all(vector(a, 8) for a in (v["baseline"], v["limit"], v["applied"], previous))
            and (v["proposed"] is None or vector(v["proposed"], 8))
            and vector(row["prepared_qpos"], 15) and vector(row["native_targets"], 8)
            and type(row["safe_no_actuation"]) is bool, "Sweep delivery vectors")
    source, request = expected(cell, row, v)
    reason = "provider_absent" if source is None else (
        "safe_no_actuation" if row["safe_no_actuation"] else "none")
    require(v["source"] == source and same_bits(v["proposed"], request) and v["reason"] == reason,
            "Sweep wrong provider, request or fallback")

    def bound(x, lo, hi):
        return lo if x < lo else hi if x > hi else x

    correction, targets = [], []
    for i, motor in enumerate(motors):
        limit = v["limit"][i]
        require(0 < limit <= motor["maximum_target_speed_rad_s"] and abs(v["baseline"][i]) <= limit,
                "Sweep command cap")
        target = v["baseline"][i]
        if reason == "none":
            a = bound(request[i], -.25, .25)
            a = bound(a, previous[i] - .02, previous[i] + .02)
            change = bound(a, -.25, .25)
            target += change
        else:
            change = 0.
        correction.append(change)
        targets.append(f32(bound(target, -limit, limit)))
    require(same_bits(correction, v["applied"]) and same_bits(targets, row["native_targets"]),
            "Sweep applied correction or native target mismatch")
    return correction
