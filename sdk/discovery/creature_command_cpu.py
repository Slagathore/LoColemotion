"""One freshly constructed development body in CPU MuJoCo.

Capture the prepared state before control and the measured forces after
each integration. The final read-only preparation is for kinematics and
contact detection only. It never advances a ninth controller interval.
"""
import hashlib
import json
import os
from pathlib import Path

import mujoco as mj
import numpy as np

from actuation_measurement import named_force_samples
from creature_batch import require
from creature_command_packet import encode, verify_frames
from gpu_portable_search import cpu_contacts
import r10v_windows_job as jobs


def snapshot(model, data, tick):
    segments = []
    for index in range(1, model.nbody):
        velocity = np.empty(6, dtype=np.float64)
        mj.mj_objectVelocity(model, data, mj.mjtObj.mjOBJ_XBODY, index, velocity, 0)
        segments.append(dict(id=model.body(index).name, p=data.xpos[index].tolist(),
                             q=data.xquat[index].tolist(), w=velocity[:3].tolist(),
                             v=velocity[3:].tolist()))
    return dict(tick=tick, time_s=float(data.time), segments=segments,
                qpos=data.qpos.tolist(), qvel=data.qvel.tolist(),
                warnings=[int(w.number) for w in data.warning],
                contacts=cpu_contacts(data, 0), ncon=int(data.ncon))


def verify(packet):
    require(packet["schema_version"] == "locolemotion_motion_input_v1" and
            packet["host"] == "mujoco" and packet["lateral_velocity_m_s"] == .001 and
            packet["descriptor"]["morphology_id"] == packet["name"] and
            packet["morphology_sha256"] == packet["morphology"]["morphology_spec_sha256"],
            "Motion identity")
    order = packet["morphology"]["ordered_actuator_ids"]
    require(verify_frames("mujoco", packet["frames"], packet["targets"], order) ==
            packet["target_bits"], "CPU mapped commands")


def only_checks(packet):
    from copy import deepcopy
    from unittest.mock import patch
    with patch.object(mj, "MjModel", side_effect=AssertionError("Cannot build")), \
            patch.object(mj, "MjData", side_effect=AssertionError("Cannot allocate")):
        verify(packet)
        for key, value in (("host","rapier_parry"), ("lateral_velocity_m_s",-.001),
                           ("morphology_sha256", "bad"), ("target_bits", [])):
            bad = deepcopy(packet)
            bad[key] = value
            try:
                verify(bad)
            except ValueError:
                continue
            raise ValueError("CPU accepted " + key)
    return dict(body=packet["name"], controls=5, worlds=0)


def execute(packet, folder):
    require(packet["validate_only"] is False, "Test data cannot claim a world")
    claim = json.loads((folder.parent/"consumed.json").read_bytes())
    require(claim["gate_complete"] is True and claim["source_commit"] == packet["source_commit"]
            and claim["attempt_id"] == packet["attempt_id"] and
            claim["packets"][packet["cell_id"]] == os.environ["LOCO_ROUTE_SHA256"] and
            jobs.current_in_job(), "Missing single-use claim")
    with (folder/"world-claimed.txt").open("x", encoding="ascii") as f:
        f.write(packet["name"])
    model = mj.MjModel.from_xml_string(packet["xml"])
    data = mj.MjData(model)
    morphology = packet["morphology"]
    motors, joints = morphology["ordered_actuator_ids"], morphology["ordered_joint_ids"]
    require((model.nq, model.nv, model.nu, model.nbody, model.nsensor) == (15,14,8,10,16) and
            model.opt.timestep == 1./600. and model.opt.gravity.tolist() == [0.,0.,-9.8] and
            model.qpos0.tolist() ==
            [0., 0., packet["height"], 1., 0., 0., 0.] + [0.]*8, "Unexpected CPU initialization")
    for i, (motor, joint) in enumerate(zip(motors, joints, strict=True)):
        require(model.actuator(i).name == motor and model.joint(i+1).name == joint and
                [int(model.sensor_adr[model.sensor(motor + "_force").id]),
                 int(model.sensor_adr[model.sensor(joint + "_actuator_force").id])] ==
                [2*i, 2*i+1], "Sensor or actuator permutation")
    data.qvel[1] = packet["lateral_velocity_m_s"]
    samples, updates = [], []
    # Journal each integration before any later state preparation.
    with (folder/"samples.jsonl").open("xb") as journal:
        for tick in range(9):
            mj.mj_step1(model, data)
            state = snapshot(model, data, tick)
            samples.append(state)
            journal.write(encode(dict(snapshot=state)) + b"\n")
            journal.flush()
            if tick == 8:
                break
            data.ctrl[:] = [r["host_target_velocity_rad_s"]
                            for r in packet["frames"][tick]["ordered_commands"]]
            for sub in range(5):
                if sub:
                    mj.mj_step1(model, data)
                before = dict(before_qpos=data.qpos.tolist(), before_qvel=data.qvel.tolist())
                mj.mj_step2(model, data)
                row = dict(**before, step=tick*5+sub+1, time_s=float(data.time),
                    qpos=data.qpos.tolist(), qvel=data.qvel.tolist(), ctrl=data.ctrl.tolist(),
                    contacts=cpu_contacts(data,0), ncon=int(data.ncon), nefc=int(data.nefc),
                    actuator_force_nm=data.actuator_force.tolist(), generalized=data.qfrc_actuator.tolist(),
                    sensors=data.sensordata.tolist(), warnings=[int(w.number) for w in data.warning])
                for i, (motor, joint) in enumerate(zip(motors, joints, strict=True)):
                    sensed = named_force_samples(model, data, motor, joint)
                    require(sensed["actuator_force_nm"] == row["actuator_force_nm"][i]
                            and sensed["joint_actuator_force_nm"] == row["generalized"][6+i],
                            "Declared CPU sensor channel changed")
                updates.append(row)
                journal.write(encode(dict(update=row)) + b"\n")
                journal.flush()
                require(not any(row["warnings"]) and row["ctrl"] == packet["targets"][tick],
                        "Unsafe CPU observation")
    return dict(engine="mujoco", name=packet["name"], cell_id=packet["cell_id"], worlds=1,
                descriptor_sha256=packet["descriptor_sha256"], native_steps=40, samples=samples,
                updates=updates, contact_stage="before_control_and_retained_through_step2",
                dt=float(model.opt.timestep), ranges=model.actuator_forcerange.tolist(),
                forcelimited=model.actuator_forcelimited.tolist(),
                ctrllimited=model.actuator_ctrllimited.tolist(), ctrlrange=model.actuator_ctrlrange.tolist(),
                joint_ranges=model.jnt_range[1:].tolist(), gain=model.actuator_gainprm[:,0].tolist(),
                geom_body=model.geom_bodyid.tolist(), bodies=[model.body(i).name for i in range(model.nbody)],
                gravity=model.opt.gravity.tolist(), friction=model.geom_friction.tolist(),
                integrator=int(model.opt.integrator), version=mj.__version__)


def main():
    leaf = Path(os.environ["LOCO_ROUTE_LEAF"])
    raw = Path(os.environ["LOCO_ROUTE_INPUT"]).read_bytes()
    require(jobs.current_in_job() and (leaf/"contained.permit").is_file() and
            hashlib.sha256(raw).hexdigest() == os.environ["LOCO_ROUTE_SHA256"], "Uncontained CPU")
    packet = json.loads(raw)
    verify(packet)
    if packet["validate_only"] is True:
        print("LOCO_ROUTE_CHECK", encode(only_checks(packet)).decode(), flush=True)
    else:
        print("LOCO_ROUTE_RESULT", encode(execute(packet, leaf)).decode(), flush=True)


if __name__ == "__main__":
    main()
