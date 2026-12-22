"""Development correction from the public state alone. No force or future events."""
import copy
import itertools
import math

import creature_gait_action as wave
import creature_rear_cue as inputs
from creature_batch import require
from audit_gpu_batch_execution import same_bits


PROVIDER = "creature_corner_feedback"
VERSION = "untrained_support_v1"
KIND = "bounded_support_feedback_v1"
CLOCKS = ((336, 60, 72, 1450), wave.CLOCK, (384, 82, 108, 1950))
FACTORS = tuple(itertools.product(
    ("hip", "knee", "both"), range(3), (0, 40, 90), ("all", "stance"), (12, 36), (-1, 1),
))
FIELDS = ("joints", "clock", "lookahead_ms", "mask", "scale_mm", "polarity")


def profile(index):
    require(type(index) is int and 0 <= index < len(FACTORS), "Support factor index")
    return dict(id=f"support_{index:03d}", factor=0, ordered_coefficients=[0.] * 8,
                index=index, support=dict(zip(FIELDS, FACTORS[index], strict=True)))


def verify(value):
    require(type(value) is dict and same_bits(value, profile(value.get("index"))), "Support action identity")
    return value["support"]


def request_offsets(descriptor, state, settings):
    """A corner going down needs a foot to extend, provided the sign is effective.

    The opposing polarities test that hypothesis. Project the lever derivative
    into world height for each hinge, before the usual cap and slew resolver.
    """
    return correction(descriptor, *public_inputs(descriptor, state), settings)


def public_inputs(descriptor, state):
    """Validate all support inputs, including those a clock-only proposal ignores."""
    wave.validate_descriptor(descriptor)
    tick = state["semantic_step"]
    require(type(tick) is int and tick >= 0, "Unexpected support clock")
    angles = []
    for row, name in zip(state["ordered_joint_observations"], inputs.JOINTS, strict=True):
        require(row["joint_id"] == name and all(row["validity"][k] is True
                for k in ("position", "velocity", "anchor_error")), "Invalid support hinge")
        angles.append(inputs.finite(row["position_rad"]))
        inputs.finite(row["velocity_rad_s"])
        inputs.finite(row["anchor_error_m"])
    pose, twist = state["base_pose_world"], state["base_twist_world"]
    x, y, z, w = inputs.components(pose["orientation_xyzw"], "xyzw")
    wx, _, wz = inputs.components(twist["angular_velocity_rad_s"], "xyz")
    contacts = []
    for row, name in zip(state["ordered_contact_observations"], inputs.SITES, strict=True):
        contact = row["presence"]
        require(type(contact) is bool and row["bears_support"] is contact
                and row["contact_site_id"] == name + "_foot", "Invalid support contact")
        contacts.append(contact)
    require(abs(x*x + y*y + z*z + w*w - 1.) <= 2.e-5, "Invalid public rotation")
    return tick, angles, (x, y, z, w), (wx, wz), contacts


def correction(descriptor, tick, angles, orientation, rate, contacts, settings):
    x, y, z, w = orientation
    wx, wz = rate
    n = x*x + y*y + z*z + w*w
    require(abs(n - 1.) <= 2.e-5, "Support quaternion length")
    s = 2. / n
    # For a public local lever (X, 0, Z), its vertical offset is u.XZ.
    # In world coordinates its vertical speed relative to the torso center
    # is wz * world_x - wx * world_z. Common vertical motion cancels.
    ux, uy, uz = s*(x*y + z*w), 1. - s*(x*x + z*z), s*(y*z - x*w)
    span = descriptor["hip_span_scale"]
    upper = .35 * descriptor["upper_length_fraction"]
    lower = .35 - upper
    lead = settings["lookahead_ms"] / 1000.
    scale = settings["scale_mm"] / 1000.
    out = wave.wave_delta(tick, CLOCKS[settings["clock"]])
    for i, contact in enumerate(contacts):
        if settings["mask"] == "stance" and not contact:
            continue
        rx = (.20 if i < 2 else -.20) * span
        rz = (.18 if i % 2 else -.18) * span
        height = ux*rx + uz*rz
        gx = (1. - s*(y*y + z*z))*rx + s*(x*z + y*w)*rz
        gz = s*(x*z - y*w)*rx + (1. - s*(x*x + y*y))*rz
        response = settings["polarity"] * math.tanh(inputs.finite(height + lead*(wz*gx - wx*gz)) / scale)
        hip = angles[i*2]
        knee = hip + angles[i*2 + 1]
        dk = lower * (ux*math.cos(knee) + uy*math.sin(knee))
        dh = upper * (ux*math.cos(hip) + uy*math.sin(hip)) + dk
        for j, (joint, derivative) in enumerate((("hip", dh), ("knee", dk))):
            if settings["joints"] in ("both", joint):
                out[2*i+j] += .25 * response * math.tanh(derivative / .02)
    return [min(.25, max(-.25, inputs.finite(v))) for v in out]


def propose(core, packet, value):
    settings = verify(value)
    return checked_response(core, packet, value, settings, request_offsets, KIND, PROVIDER, VERSION,
                            "untrained development support feedback within declared command scope")


def checked_response(core, packet, value, settings, action, kind, provider, version, diagnostic):
    """Bind the selected action to this provider and the original walking envelope."""
    sha = lambda v: core.canonicalize_json(v)["sha256"]
    model = dict(kind=kind, candidate=value, trained=False)
    require(packet["provider_id"] == packet["provider_memory"]["provider_id"] == provider
            and packet["expected_provider_version"] == version and packet["expected_model_id"] == value["id"]
            and packet["expected_model_sha256"] == sha(model)
            and packet["expected_training_corpus_id"] == "untrained_no_training_corpus"
            and packet["expected_training_corpus_sha256"] == sha(wave.base.EMPTY_CORPUS),
            "Support provider binding")
    command, state = packet["command"], packet["state"]
    require(type(command["valid_from_step"]) is int and type(command["valid_through_step"]) is int
            and command["valid_from_step"] == state["semantic_step"] == command["valid_through_step"]
            and command["phase_progression_mode"] == "clocked" and command["gait_family_id"] == "lateral_wave"
            and command["speed_class"] == "walk" and inputs.finite(command["gait_amplitude"]) == 1.
            and inputs.components(command["desired_planar_velocity_task_m_s"], "xyz") == [.2, 0., 0.]
            and inputs.finite(command["desired_heading_rad"]) == 0. and command["desired_yaw_rate_rad_s"] is None,
            "Outside support feedback command scope")
    limits = packet["safety_envelope"]["ordered_actuator_limits"]
    rows = packet["deterministic_baseline"]["ordered_commands"]
    require([v["actuator_id"] for v in rows] == wave.MOTORS == [v["actuator_id"] for v in limits]
            and all(v["maximum_absolute_correction_rad_s"] == .25
                    and v["maximum_slew_per_step_rad_s"] == .02 for v in limits), "Support envelope")
    offsets = action(packet["descriptor"], state, settings)
    memory = copy.deepcopy(packet["provider_memory"])
    memory["sequence"] += 1
    return dict(
        schema_version="sporespore_adaptation_provider_response_v1",
        request_id=packet["request_id"], request_sha256=sha(packet), status="applied",
        confidence=1., support_distance=0., next_memory=memory,
        ordered_corrections=[dict(actuator_id=k, canonical_velocity_delta_rad_s=v)
                             for k, v in zip(wave.MOTORS, offsets, strict=True)],
        provenance=dict(
            provider_id=provider, provider_version=version, model_id=packet["expected_model_id"],
            model_sha256=packet["expected_model_sha256"], training_corpus_id=packet["expected_training_corpus_id"],
            training_corpus_sha256=packet["expected_training_corpus_sha256"], seed=packet["seed"],
            engine_specific_logic_used=False, direct_world_access_used=False, weights_mutated=False,
            physical_acceptance_authority=False,
        ),
        candidate_experience=None, physical_acceptance_authority=False,
        diagnostics=[diagnostic],
    )


class Cell(wave.GaitCell):
    FIELD, KIND, PROVIDER, VERSION = "support", KIND, PROVIDER, VERSION
    check_profile = staticmethod(verify)
    respond = staticmethod(propose)

    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        value = declaration["profile"]
        self.feedback = self.FIELD in value
        if self.feedback:
            self.check_profile(value)
            declaration = dict(declaration, profile={k: v for k, v in value.items() if k not in (self.FIELD, "index")})
        super().__init__(core, declaration, seed=seed, phase_mode=phase_mode)
        if self.feedback:
            self.candidate = copy.deepcopy(value)
            self.contract["provider"]["kind"] = self.KIND
            self.provider_memory["provider_id"] = self.PROVIDER

    def proposal_input(self, core, request, baseline):
        packet = super().proposal_input(core, request, baseline)
        if self.feedback:
            packet.update(provider_id=self.PROVIDER, expected_provider_version=self.VERSION)
        return packet

    def proposal_output(self, core, packet):
        if self.feedback:
            return self.respond(core, packet, self.candidate)
        return super().proposal_output(core, packet)


class Batch(wave.base.CreatureBatch):
    Controller = Cell
