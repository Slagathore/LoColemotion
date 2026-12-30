"""Prepared starts on the Rapier velocity host. Keep each CPU assignment as the policy input."""

import math
import struct

from creature_batch import bridge, require
from creature_command_packet import encode
import creature_cpu_landing as trial
from creature_tuck_outcomes import f32


SCHEMA = "locolemotion_rapier_landing_input_v2"
IMAGE = "f88cb47a720802ac95d3f4553bd238f5812a6e9b291b17f5e2717708aa3d5b99"
HOST = "rapier_parry"
DT = f32(1./600)


def word(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]


def value(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def forces(motor):
    """Respect one nominal budget across both clocks and the rounded inner steps."""
    bound = motor["maximum_impulse_nms"]
    old = f32(1./120)
    require(1e-6 <= bound <= 1e4 and motor["maximum_target_speed_rad_s"] == 3.5,
            "Unexpected motor envelope")
    stock = word(bound/old)
    for n in range(2):
        scaled = value(stock-n)
        if max(scaled*old, f32(scaled*old)) <= bound:
            break
    else:
        raise ValueError("No inward stock projection")
    for candidate in range(stock-n, stock-n-4, -1):
        f = value(candidate)
        if max(f*DT*5, f32(f*DT/16)*80) <= bound:
            return [stock, candidate]
    raise ValueError("No five-step projection")


def reset(c, spec):
    q, v = trial.initial(c, spec)
    require(len(q) == 15 and len(v) == 14 and not any(v), "Invalid prepared state")
    model = c["compiled"]["morphology"]["morphology_spec"]
    return dict(qpos=list(map(float, q)), qvel=list(map(float, v)), dt=word(DT),
                qpos_words=list(map(word, q)), qvel_words=list(map(word, v)),
                force=[forces(m) for m in model["actuators"]])


def name(spec):
    return spec["declaration"]["cell_id"].replace("cpu_landing_", "rapier_landing_")


def packet(c, spec, rev, attempt):
    require(c["binding"] == spec["binding"], "Crossed nominal body")
    model = c["compiled"]["morphology"]
    return dict(schema_version=SCHEMA, floor="fixed_halfspace_y0",
                feedback_schema="locolemotion_prepared_transfer_session_v1",
                source_commit=rev, controller_sha256=IMAGE, attempt_id=attempt, host=HOST, cell_id=name(spec),
                name=c["descriptor"]["morphology_id"], descriptor=c["descriptor"], morphology=model,
                descriptor_sha256=c["binding"]["descriptor_sha256"], model_xml_sha256=c["binding"]["model_xml_sha256"],
                morphology_sha256=model["morphology_spec_sha256"], assignment=spec, reset=reset(c, spec),
                seed=trial.SEED, frequency=120, solver_hz=600, decisions=264, validate_only=False,
                training_data_authority=False, physical_acceptance_authority=False, release_authority=False)


def packets(plan, rev, route, attempt, core):
    require(plan["seed"] == trial.SEED and plan["controller_sha256"] == IMAGE
            and plan["steps"] == plan["route_steps"] == 264, "Changed transfer clock or core")
    rows = []
    for key in trial.order(route):
        spec = trial.declare(route, *key)
        cell = trial.Cell(core, spec["declaration"], trial.SEED)
        try:
            rows.append(packet(cell.creature, spec, rev, attempt))
        finally:
            cell.close()
    return rows


def coordinates(sample):
    """Map only the measured root and joint coordinates. Never re-pose a solved limb."""
    body = sample["bodies"][0]
    x, y, z = body["p"]
    a, b, c, w = body["xyzw"]
    length = math.sqrt(a*a+b*b+c*c+w*w)
    require(abs(length-1.) <= 1e-5, "Host orientation")
    q = [x, -z, y, w/length, a/length, -c/length, b/length] + [v[0] for v in sample["joints"]]
    # Continuity channel only. Keep both twists in SDK world axes.
    v = body["v"] + body["omega"] + [v[1] for v in sample["joints"]]
    return q, v


def observation(p, s, tick):
    # These fixed strokes consume only the root pose and the ordered hinge readings.
    # The contact history is measured separately. No virtual support flags.
    q, _ = coordinates(s)
    spec = p["assignment"]
    ids = p["morphology"]["ordered_joint_ids"]
    state = dict(semantic_step=tick, sample_time_s=tick*bridge.CONTROLLER_DT_S,
                 base_pose_world=dict(position_m=dict(zip("xyz", s["bodies"][0]["p"], strict=True)),
                                      orientation_xyzw=dict(x=q[4], y=q[6], z=-q[5], w=q[3])),
                 ordered_joint_observations=[
                     dict(joint_id=k, position_rad=j[0], velocity_rad_s=j[1])
                     for k, j in zip(ids, s["joints"], strict=True)])
    return dict(cell_id=spec["declaration"]["cell_id"], descriptor_sha256=p["descriptor_sha256"],
                model_xml_sha256=p["model_xml_sha256"], state=state, stability=None, kinematics=None)


def reply(packet, tick, digest, targets):
    require(type(tick) is int and 0 <= tick < 264 and len(targets) == 8 and len(digest) == 64
            and all(math.isfinite(v) and abs(v) <= 3.5 for v in targets), "Invalid landing speeds")
    caps = [m["maximum_target_speed_rad_s"] for m in packet["morphology"]["morphology_spec"]["actuators"]]
    require(caps == [3.5]*8, "Unbound velocity ceilings")
    return dict(limits=dict(step=tick, ids=packet["morphology"]["ordered_actuator_ids"], resolved=caps,
                            mapped=caps), tick=tick, cell_id=packet["cell_id"], attempt=packet["attempt_id"],
                engine=HOST, targets=targets, canonical=targets, sha256=digest, words=list(map(word, targets)))


class Session:
    def __init__(self, core, p):
        self.packet = p
        self.controller = trial.Cell(core, p["assignment"]["declaration"], p["seed"])
        self.index = 0
        require(encode(p) == encode(packet(self.controller.creature, p["assignment"],
                                           p["source_commit"], p["attempt_id"])), "Crossed prepared assignment")

    def respond(self, s, ticket):
        p, t = self.packet, self.index
        require(s["tick"] == t and s["samples"][-1]["step"] == 5*t, "Crossed observation time")
        cmd = self.controller.step(observation(p, s["samples"][-1], t))
        answer = reply(p, t, ticket, cmd["native_targets"])
        self.index += 1
        return dict(command=cmd, reply=answer)

    def close(self):
        self.controller.close()
