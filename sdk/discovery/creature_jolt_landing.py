"""Fixed prepared controller on the metered Jolt host. Use explicit native step budgets."""

import math
from creature_batch import require
from creature_command_packet import encode
import creature_cpu_landing as trial
from creature_tuck_outcomes import f32
from creature_rapier_landing import IMAGE, word, value, observation
from creature_rapier_landing import reply as canonical_reply


SCHEMA = "locolemotion_jolt_landing_input_v3"
ENGINE = "caf58a3c09a918be7328072a7c73b6d7b14642c01f643c5bc52a1dfbc9c39e97"
HOST = "godot_jolt_metered"
DT = f32(1./600)


def impulse(limit):
    """Select a single per-solve impulse that respects the five-step limit."""
    require(math.isfinite(limit) and 1e-6 <= limit <= 1e4, "Unexpected motor envelope")
    w = word(limit/5)
    for i in range(4):
        candidate = value(w-i)
        torque = f32(candidate / (1./600))
        allowance = f32(torque * DT)
        if max(candidate, allowance, torque*DT)*5 <= limit and allowance > 0.:
            return w-i, torque, allowance
    raise ValueError("No inward five-step budget")


def name(spec):
    return spec["declaration"]["cell_id"].replace("cpu_landing_", "godot_jolt_metered_landing_")


def packet(c, spec, rev, attempt):
    require(c["binding"] == spec["binding"], "Crossed nominal body")
    model = c["compiled"]["morphology"]
    actuators = model["morphology_spec"]["actuators"]
    require([v["maximum_target_speed_rad_s"] for v in actuators] == [3.5]*8, "Changed motor")
    q, v = trial.initial(c, spec)
    q, v = list(map(float, q)), list(map(float, v))
    require(len(q) == 15 and len(v) == 14 and not any(v), "Invalid prepared state")
    projection = [impulse(x["maximum_impulse_nms"]) for x in actuators]
    reset = dict(qpos=q, qvel=v, dt=word(DT), qpos_words=list(map(word, q)), qvel_words=list(map(word, v)),
                 torque=[word(t) for _, t, _ in projection], impulse=[word(i) for _, _, i in projection])
    return dict(schema_version=SCHEMA, feedback_schema="locolemotion_prepared_transfer_session_v1",
                engine_sha256=ENGINE, jolt_meter="motor_v2", jolt_contacts="contact_frames_v7",
                source_commit=rev, controller_sha256=IMAGE, attempt_id=attempt, host="godot_jolt", cell_id=name(spec),
                name=c["descriptor"]["morphology_id"], descriptor=c["descriptor"], morphology=model,
                descriptor_sha256=c["binding"]["descriptor_sha256"], model_xml_sha256=c["binding"]["model_xml_sha256"],
                morphology_sha256=model["morphology_spec_sha256"], assignment=spec, reset=reset,
                height=q[2], lateral_velocity_m_s=0., godot_caps=[x for x, _, _ in projection],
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


def reply(p, tick, ticket, targets):
    answer = canonical_reply(p, tick, ticket, targets)
    # The HingeJoint3D property takes the opposite signed velocity. Its
    # getter and the underlying Jolt solver target are read back separately.
    native = [-x for x in answer["canonical"]]
    return dict(answer, engine="godot_jolt", targets=native, words=list(map(word, native)))


class Session:
    def __init__(self, core, p):
        self.packet = p
        self.controller = trial.Cell(core, p["assignment"]["declaration"], p["seed"])
        self.index = 0
        require(encode(p) == encode(packet(self.controller.creature, p["assignment"],
                                           p["source_commit"], p["attempt_id"])), "Crossed Jolt assignment")

    def respond(self, s, ticket):
        p, t = self.packet, self.index
        require(s["tick"] == t and s["samples"][-1]["step"] == 5*t, "Crossed observation time")
        cmd = self.controller.step(observation(p, s["samples"][-1], t))
        answer = reply(p, t, ticket, cmd["native_targets"])
        self.index += 1
        return dict(command=cmd, reply=answer)

    def close(self):
        self.controller.close()
