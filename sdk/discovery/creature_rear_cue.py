"""Sense the arriving rear-left foot from the causal provider packet only."""

import math

from creature_batch import require, validate_descriptor

SITES = ("front_left", "front_right", "rear_left", "rear_right")
JOINTS = tuple(name + role for name in SITES for role in ("_hip", "_knee"))


def finite(value):
    require(type(value) in (float, int) and math.isfinite(value), "Invalid rear cue value")
    return value


def components(value, fields):
    require(type(value) is dict and set(value) == set(fields), "Rear cue vector order")
    return [finite(value[k]) for k in fields]


def approaching(step, mask, gap, speed):
    require(type(step) is int and step >= 0 and type(mask) is int and mask in range(16), "Rear cue clock")
    gap = finite(gap)
    speed = finite(speed)
    return 60 <= step < 108 and mask in (9, 11) and 0.0 < gap <= .02 and speed < 0.0


def measure(descriptor, state):
    # The provider has no simulator coordinates, reaction estimates or future
    # event time. Reconstruct the capsule in the public Y-up frame.
    validate_descriptor(descriptor)
    tick = state["semantic_step"]
    bits = 0
    for index, (contact, name) in enumerate(zip(state["ordered_contact_observations"], SITES, strict=True)):
        present = contact["presence"]
        require(
            contact["contact_site_id"] == name + "_foot" and type(present) is bool
            and contact["bears_support"] is present,
            "Unusable rear cue contact",
        )
        bits |= int(present) << index
    angles, speeds = [], []
    for item, name in zip(state["ordered_joint_observations"], JOINTS, strict=True):
        require(
            item["joint_id"] == name and item["validity"]["position"] is True
            and item["validity"]["velocity"] is True and item["validity"]["anchor_error"] is True,
            "Unusable rear cue hinge",
        )
        angles.append(finite(item["position_rad"]))
        speeds.append(finite(item["velocity_rad_s"]))
        finite(item["anchor_error_m"])

    pose = state["base_pose_world"]
    twist = state["base_twist_world"]
    _, origin, _ = components(pose["position_m"], "xyz")
    _, vy, _ = components(twist["linear_velocity_m_s"], "xyz")
    wx, _, wz = components(twist["angular_velocity_rad_s"], "xyz")
    x, y, z, w = components(pose["orientation_xyzw"], "xyzw")
    norm2 = x*x + y*y + z*z + w*w
    require(abs(norm2 - 1.0) <= 2e-5, "Rear cue orientation")
    scale = 2.0 / norm2
    forward = (1-scale*(y*y+z*z), scale*(x*y-z*w), scale*(x*z+y*w))
    up = (scale*(x*y+z*w), 1-scale*(x*x+z*z), scale*(y*z-x*w))
    across = (scale*(x*z-y*w), scale*(y*z+x*w), 1-scale*(x*x+y*y))

    # Match the bounded quadruped dimensions from core/src/quadruped.rs.
    span = descriptor["hip_span_scale"]
    a = .35 * descriptor["upper_length_fraction"]
    b = .35 * (1.0 - descriptor["upper_length_fraction"])
    radius = .04 * descriptor["foot_radius_scale"]

    def leg(index, side):
        hip = angles[index]
        knee = hip + angles[index + 1]
        dx = a * math.sin(hip) + b * math.sin(knee)
        dy = -a * math.cos(hip) - b * math.cos(knee)
        local = (dx - .20*span, dy - .05, side * .18*span)

        def project(row):
            return math.fsum(value*r for value, r in zip(local, row, strict=True))

        dh = -up[0]*dy + up[1]*dx
        dk = b * (up[0]*math.cos(knee) + up[1]*math.sin(knee))
        rate = vy + wz*project(forward) - wx*project(across) + dh*speeds[index] + dk*speeds[index+1]
        return finite(origin + project(up) - radius), finite(rate), finite(dh)

    gap, rate, _ = leg(4, -1)
    _, _, derivative = leg(6, 1)
    return dict(
        mask=bits, gap=gap, speed=rate, derivative=derivative,
        cue=approaching(tick, bits, gap, rate),
    )
