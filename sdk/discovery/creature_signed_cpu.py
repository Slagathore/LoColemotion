"""Fresh CPU signed starts. Original control model, independently bounded native XML.

This entry point deliberately shares the established transaction, retained
interval and five-solve path. Validate the signed input before making a
native world and verify the parsed arrays against the projected profile.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path

import mujoco as mj
import r10v_windows_job as jobs

from creature_batch import bridge, compile_creature, require
from creature_command_cpu import verify as legacy, snapshot
from creature_command_packet import encode
from creature_feedback_cpu import accept, controls as legacy_checks, exchange, guarded_interval, advance
from creature_native_model import robot_view
from creature_signed_inputs import check_packet
from motor_effectiveness_task import validate_native_profile
from run_creature_host_caps import ARCHIVE, sha


def validate(packet, creature):
    require(packet["host"] == "mujoco" and (packet["decisions"] != 145 or packet["envelope"]["body"] == 2),
            "Only signed CPU starts")
    if packet["schema_version"] == "locolemotion_stride_transfer_input_v1":
        from creature_stride_transfer_inputs import check_packet as stride_packet
        stride_packet(packet, creature)
    else:
        check_packet(packet, creature)
    envelope = packet["envelope"]
    native = deepcopy(creature)
    native["model_xml"] = envelope["cpu_xml"]
    native["spec"]["force_ranges"] = [[-m["cpu_force"], m["cpu_force"]] for m in envelope["motors"]]
    require(native["spec"]["velocity_gains"] == [m["cpu_gain"] for m in envelope["motors"]]
            and hashlib.sha256(native["model_xml"].encode()).hexdigest() == envelope["cpu_xml_sha256"]
            and envelope["cpu_xml_sha256"] != envelope["original_xml"], "Native CPU force or gain binding")
    # Keep the original controller binding entirely separate from native metadata.
    del native["binding"]
    return native


def checks(packet, creature):
    from unittest.mock import patch

    directory = ARCHIVE / "sdk2-feedback-walk-route-v5"
    original = directory / "probe-mujoco_0_baseline.json"
    require(sha(directory / "receipt.json") == "2f57178f7dbddc86a9dccc4ba3fad58004cad980326d20fe236fb87465909508"
            and sha(original) == "03193b37183b9e6c9f8e3d163cfcbd95d25b93a8e5c9230330d92372162f5fc8", "Old input fixture changed")
    with patch.object(mj, "MjModel", side_effect=AssertionError("Cannot build")), \
            patch.object(mj, "MjData", side_effect=AssertionError("Cannot allocate")):
        # Check the actual old fixture, including every response refusal, on its old route.
        old = json.loads(original.read_bytes())
        require(old["validate_only"] and legacy_checks(old) == dict(body=old["name"], controls=20, worlds=0),
                "Old parser or feedback boundary")
        try:
            legacy(packet)
        except ValueError:
            pass
        else:
            raise ValueError("Old CPU route accepted a signed packet")
        validate(packet, creature)
        variants = ()
        if "continuation" in packet:
            variants = (
                ("continuation.program", "v002"), ("continuation.repetition", 2),
                ("continuation.family", "unknown"), ("continuation.first_tick", 180),
                ("decisions", 145), ("controller_sha256", "wrong"),
                ("schema_version", "locolemotion_signed_feedback_input_v1"), ("continuation", {}),
            )
        for field, value in (
            *variants,
            ("host", "rapier_parry"), ("lateral_velocity_m_s", .001), ("decisions", 33),
            ("cell_id", "other"), ("morphology_sha256", "wrong"), ("target_bits", []),
            ("envelope.cpu_xml", ""), ("envelope.cpu_xml_sha256", "wrong"),
            ("envelope.motors.0.cpu_force", 0.), ("envelope.motors.1.cpu_gain", 10.),
            ("envelope.motors.2.factor", .75), ("assignment.motor_effectiveness.4", 1.),
            ("arm", "other"), ("feedback_schema", "locolemotion_feedback_session_v3"),
            ("seed", 0), ("envelope.physical_acceptance_authority", True),
        ):
            changed = deepcopy(packet)
            node = changed
            keys = field.split(".")
            for k in keys[:-1]:
                node = node[int(k) if k.isdigit() else k]
            last = keys[-1]
            node[int(last) if last.isdigit() else last] = value
            try:
                validate(changed, creature)
            except ValueError:
                continue
            raise ValueError("CPU accepted " + field)
        ids = packet["morphology"]["ordered_actuator_ids"]
        bounds = [3.5]*8
        vector = [.25, -.25]*4
        from creature_command_observation import bits
        answer = dict(limits=dict(ids=ids, mapped=bounds, resolved=bounds, step=0),
                      tick=0, cell_id=packet["cell_id"], attempt=packet["attempt_id"], engine="mujoco",
                      targets=vector, canonical=vector, words=list(map(bits, vector)), sha256="test")
        require(accept(packet, answer, 0, "test") == vector, "Signed reply")
        for key, wrong in (("attempt", ""), ("cell_id", "other"), ("words", []), ("tick", 1),
                           ("engine", "godot_jolt"), ("targets", [-.25]*8), ("sha256", "old")):
            try:
                accept(packet, dict(answer, **{key:wrong}), 0, "test")
            except ValueError:
                continue
            raise ValueError("Invalid response " + key)
    return dict(body=packet["name"], controls=20+2+16+8+len(variants), worlds=0)


def execute(packet, folder, core, native):
    require(packet["validate_only"] is False, "Test data cannot claim a world")
    stamp = sha(folder.parent / "consumed.json")
    require(stamp == os.environ["LOCO_FEEDBACK_CLAIM"], "CPU claim mismatch")
    claim = json.loads((folder.parent / "consumed.json").read_bytes())
    require(
        claim["gate_complete"] is True
        and claim["source_commit"] == packet["source_commit"]
        and claim["attempt_id"] == packet["attempt_id"]
        and claim["packets"][packet["cell_id"]] == os.environ["LOCO_ROUTE_SHA256"]
        and jobs.current_in_job(),
        "Missing single-use claim",
    )
    with (folder / "world-claimed.txt").open("x", encoding="ascii") as f:
        f.write(packet["name"])
    model = mj.MjModel.from_xml_string(native["model_xml"])
    actual = validate_native_profile(model, native["spec"])
    data = mj.MjData(model)
    morphology = packet["morphology"]
    motors, joints = morphology["ordered_actuator_ids"], morphology["ordered_joint_ids"]
    require(
        (model.nq, model.nv, model.nu, model.nbody, model.nsensor) == (15, 14, 8, 10, 16)
        and model.opt.timestep == 1.0 / 600.0
        and model.opt.gravity.tolist() == [0.0, 0.0, -9.8]
        and model.qpos0.tolist() == [0.0, 0.0, packet["height"], 1.0, 0.0, 0.0, 0.0] + [0.0] * 8,
        "Unexpected CPU initialization",
    )
    for i, (motor, joint) in enumerate(zip(motors, joints, strict=True)):
        require(
            model.actuator(i).name == motor
            and model.joint(i + 1).name == joint
            and [
                int(model.sensor_adr[model.sensor(motor + "_force").id]),
                int(model.sensor_adr[model.sensor(joint + "_actuator_force").id]),
            ]
            == [2 * i, 2 * i + 1],
            "Sensor or actuator permutation",
        )
    data.qvel[1] = packet["lateral_velocity_m_s"]
    view = robot_view(core, native, model, data)
    origin = bridge._mujoco_to_canonical(model.qpos0[:3])
    # Journal each integration before any later state preparation.
    receipt = ""
    with (folder / "samples.jsonl").open("xb") as journal:
        for tick in range(packet["decisions"] + 1):
            mj.mj_step1(model, data)
            state = snapshot(model, data, tick)
            support = view.stability_state(tick)
            state.update(
                consumed_reply_sha256=receipt,
                state=view.state_frame(tick, origin),
                stability=support,
                kinematics=view.endpoint_kinematics(support),
            )
            journal.write(encode(dict(snapshot=state)) + b"\n")
            journal.flush()
            response = exchange(folder, tick, packet, state)
            accepted = guarded_interval(data.ctrl, response, tick, packet["decisions"], folder, journal)
            if accepted is None:
                break
            expected, receipt = accepted
            advance(model, data, motors, joints, journal, tick, expected)
    return dict(
        engine="mujoco",
        cpu_xml_sha256=hashlib.sha256(native["model_xml"].encode()).hexdigest(),
        parsed_actuators=actual,
        name=packet["name"],
        cell_id=packet["cell_id"],
        worlds=1,
        descriptor_sha256=packet["descriptor_sha256"],
        native_steps=5 * packet["decisions"],
        contact_stage="before_control_and_retained_through_step2",
        dt=float(model.opt.timestep),
        ranges=model.actuator_forcerange.tolist(),
        forcelimited=model.actuator_forcelimited.tolist(),
        ctrllimited=model.actuator_ctrllimited.tolist(),
        ctrlrange=model.actuator_ctrlrange.tolist(),
        joint_ranges=model.jnt_range[1:].tolist(),
        gain=model.actuator_gainprm[:, 0].tolist(),
        geom_body=model.geom_bodyid.tolist(),
        bodies=[model.body(i).name for i in range(model.nbody)],
        gravity=model.opt.gravity.tolist(),
        friction=model.geom_friction.tolist(),
        integrator=int(model.opt.integrator),
        version=mj.__version__,
    )


def main():
    leaf = Path(os.environ["LOCO_ROUTE_LEAF"])
    raw = Path(os.environ["LOCO_ROUTE_INPUT"]).read_bytes()
    require(
        jobs.current_in_job()
        and (leaf / "contained.permit").is_file()
        and hashlib.sha256(raw).hexdigest() == os.environ["LOCO_ROUTE_SHA256"],
        "Uncontained CPU",
    )
    packet = json.loads(raw)
    image = Path(os.environ["LOCO_FEEDBACK_CORE"])
    require(sha(image) == packet["controller_sha256"], "Changed CPU image")
    core = bridge.LocomotionCore(image)
    creature = compile_creature(core, packet["descriptor"], packet["assignment"]["motor_effectiveness"])
    native = validate(packet, creature)
    if packet["validate_only"] is True:
        print("LOCO_ROUTE_CHECK", encode(checks(packet, creature)).decode(), flush=True)
    else:
        print("LOCO_ROUTE_RESULT", encode(execute(packet, leaf, core, native)).decode(), flush=True)


if __name__ == "__main__":
    main()
