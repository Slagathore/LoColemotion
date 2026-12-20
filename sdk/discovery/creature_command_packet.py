"""Sealed eight-command route, independent of response and engine choice."""
import json
import math
import struct
from xml.etree import ElementTree

from creature_batch import require
from creature_cap_contract import bits, single, word, authority


COMMON = {
    "schema_version": "sporespore_velocity_only_host_mapping_receipt_v1",
    "canonical_profile_id": "sporespore_complete_closed_loop_canonical_velocity_v1",
    "independent_native_position_feedback_applied": False,
    "native_position_stiffness": 0,
    "host_response_characterized_for_this_profile": False,
    "safe_no_actuation_preserved": True,
    "world_build_count": 0,
    "physics_state_modified": False,
    "physical_acceptance_authority": False,
}
PROFILES = {
    "mujoco": {
        "host_profile_id": "mujoco_per_actuator_force_limited_five_substep_development_v1",
        "adapter_id": "sporespore_mujoco_adapter",
        "engine_id": "mujoco",
        "canonical_to_host_velocity_sign": 1,
        "native_motor_model_id": "velocity_servo_per_actuator_force_limited_five_substep_development_v1",
    },
    "rapier_parry": {
        "host_profile_id": "rapier_force_based_velocity_only_v1",
        "adapter_id": "sporespore_rapier3d_adapter",
        "engine_id": "rapier3d",
        "canonical_to_host_velocity_sign": 1,
        "native_motor_model_id": "force_based_velocity_only",
    },
    "godot_jolt": {
        "host_profile_id": "godot_jolt_velocity_only_equivalence_v1",
        "adapter_id": "sporespore_godot_jolt_adapter",
        "engine_id": "godot_jolt",
        "canonical_to_host_velocity_sign": -1,
        "native_motor_model_id": "hinge_target_velocity_with_impulse_cap",
    },
}


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()


def godot_cap(impulse):
    """Do not round the authored impulse upwards in the binary32 motor."""
    require(type(impulse) in (int, float) and 0. < impulse < 1., "Invalid motor impulse")
    for candidate in range(bits(impulse), bits(impulse)-4, -1):
        cap = struct.unpack("<f", candidate.to_bytes(4, "little"))[0]
        if 0. < cap <= impulse and single(single(cap/(1./120)) * single(1./120)) <= impulse:
            return candidate
    raise ValueError("No conservative native motor limit")


def verify_frames(host, frames, targets, order):
    require(host in PROFILES and len(frames) == len(targets) == len(order) == len(set(order)) == 8,
            "Incomplete source or actuator population")
    fixed = {**COMMON, **PROFILES[host]}
    sign = fixed["canonical_to_host_velocity_sign"]
    words = []
    for tick, (frame, expected) in enumerate(zip(frames, targets, strict=True)):
        require(all(type(frame[k]) is type(v) if type(v) in (bool, str) else
                    type(frame[k]) in (int, float) for k, v in fixed.items()) and
                all(frame[k] == v for k, v in fixed.items()) and
                set(frame) == set(fixed) | {"ordered_commands", "semantic_step"} and
                type(frame["semantic_step"]) is int and frame["semantic_step"] == tick,
                "Host mapping identity")
        rows = frame["ordered_commands"]
        require(len(rows) == len(expected) == 8, "Wrong command count")
        targets32 = []
        for key, row, value in zip(order, rows, expected, strict=True):
            require(row["actuator_id"] == key and type(row["valid_through_step"]) is int and
                    row["valid_through_step"] >= tick and row["host_clamped"] is False and
                    row["native_target_position_rad"] is None and
                    row["position_target_role"] == "provenance_and_bounds_only", "Invalid motor mode")
            v = row["host_target_velocity_rad_s"]
            cap = row["maximum_host_target_speed_rad_s"]
            reference = row["canonical_target_velocity_rad_s"]
            require(all(type(x) in (int, float) and math.isfinite(x) for x in
                        (value, v, cap, reference, row["requested_target_position_rad"],
                         row["clamped_target_position_rad"])) and
                    0. < cap <= 3.5 and abs(v) <= cap and word(reference) == word(value) and
                    word(sign * value) == word(v), "Changed mapped velocity or bound")
            targets32.append(bits(v))
        words.append(targets32)
    return words


def compile_packets(plan, prepared, primary, replay, head):
    """Rejoin the two reconstructions by body, start, frame and host."""
    require(primary["failures"] == 0 and primary["controls"] == 10 and replay["usable"] is True and
            replay["mapped"] == dict.fromkeys(PROFILES, 128) and replay["substep_targets"] == 640 and
            not replay["differences"] and not replay["refused_or_missing"], "Unverified replay")
    catalog = {(z["body"], z["step"], z["host"]):z for z in primary["results"]}
    require(len(catalog) == len(primary["results"]) == 48 and len(prepared) == 2 and
            plan["hosts"] == list(PROFILES) and plan["bodies"] == [0,2] and plan["steps"] == 8,
            "Command population")
    streams = {q["body"]:q for q in replay["streams"]}
    require(len(streams) == len(replay["streams"]) == 2 and set(streams) == {0,2}, "Input streams")
    packets = []
    for host in plan["hosts"]:
        for n, source, name in zip(plan["bodies"], prepared, plan["body_ids"], strict=True):
            proof = streams[n]
            anchor = primary["keys"][str(n)]
            spec = source["morphology"]
            motors = authority(source)
            order = spec["ordered_actuator_ids"]
            require(source["body"] == anchor["descriptor"]["morphology_id"] == anchor["name"] ==
                    name == proof["name"] and order == anchor["ordered"], "Preparation and input differ")
            source_rows = [catalog[n, t, host] for t in range(8)]
            require([q["canonical"] for q in source_rows] == proof["canonical"] and
                    not any(q["misses"] for q in source_rows), "Disputed command frame")
            xml = ElementTree.fromstring(source["xml"])
            body = xml.find("worldbody/body")
            x, y, height = map(float, body.get("pos").split())
            require(body.get("name") == "torso" and x == y == 0. and
                    math.isfinite(height) and 0. < height < 2. and
                    source["timestep"] == 1./600., "Unverified initial torso or clock")
            frames = [z["mapping"] for z in source_rows]
            words = verify_frames(host, frames, proof["targets"], order)
            packets.append(dict(schema_version="locolemotion_motion_input_v1", host=host, name=name,
                cell_id=f"{host}_{n}", attempt_id=plan["id"], source_commit=head, seed=plan["seed"],
                descriptor=anchor["descriptor"], descriptor_sha256=source["descriptor_sha256"],
                morphology=spec, morphology_sha256=spec["morphology_spec_sha256"],
                height=height, lateral_velocity_m_s=.001, validate_only=False,
                xml=source["xml"], frames=frames, canonical=proof["canonical"],
                targets=proof["targets"], target_bits=words, controller=proof["controller"],
                trace=proof["trace"], godot_caps=[godot_cap(v["maximum_impulse_nms"]) for v in motors]))
    return packets
