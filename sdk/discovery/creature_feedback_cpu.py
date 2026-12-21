"""Controlled CPU session. The five inner solves share one live response."""

import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time

import mujoco as mj

from actuation_measurement import named_force_samples
from creature_batch import bridge, compile_creature, require
from creature_command_cpu import verify, only_checks, snapshot
from creature_command_packet import encode
from creature_command_observation import bits, match64
from creature_native_model import robot_view
from gpu_portable_search import cpu_contacts
from creature_feedback_session import check_speeds, published_bytes
import r10v_windows_job as jobs


def accept(packet, x, k, stamp):
    check_speeds(packet, x, k)
    controls = x["targets"]
    limits = packet["morphology"]["morphology_spec"]["actuators"]
    require(
        type(x["tick"]) is int
        and type(x["targets"]) is list
        and all(type(v) in (int, float) and math.isfinite(v) for v in controls + x["canonical"])
        and all(type(w) is int for w in x["words"])
        and x["attempt"] == packet["attempt_id"]
        and x["cell_id"] == packet["cell_id"]
        and x["tick"] == k
        and x["engine"] == "mujoco"
        and x["sha256"] == stamp
        and len(controls) == 8
        and match64(controls, x["canonical"])
        and x["words"] == [bits(t) for t in controls]
        and all(abs(v) <= a["maximum_target_speed_rad_s"] for a, v in zip(limits, controls, strict=True)),
        "CPU feedback response refused",
    )
    return controls


def controls(packet):
    answer = only_checks(packet)
    values = [0.0] * 8
    x = dict(
        attempt=packet["attempt_id"],
        cell_id=packet["cell_id"],
        engine="mujoco",
        tick=1,
        sha256="a",
        canonical=values,
        targets=values,
        words=[0] * 8,
        limits=dict(step=1, ids=packet["morphology"]["ordered_actuator_ids"], resolved=[3.5]*8, mapped=[3.5]*8),
    )
    accept(packet, x, 1, "a")
    for key, bad in (
        ("attempt", ""),
        ("cell_id", "other"),
        ("engine", "rapier_parry"),
        ("tick", 3),
        ("sha256", "stale"),
        ("targets", [-0.0] * 8),
        ("words", []),
    ):
        try:
            accept(packet, dict(x, **{key: bad}), 1, "a")
        except ValueError:
            continue
        raise ValueError("CPU accepted changed " + key)
    high = dict(x, targets=[3.5] * 8, canonical=[3.5] * 8, words=[bits(3.5)] * 8)
    accept(packet, high, 1, "a")
    for change in [
        dict(step=0), dict(ids=[]), dict(mapped=[]),
        dict(mapped=[3.] * 8, resolved=[3.] * 8),
        dict(mapped=[4.] * 8, resolved=[4.] * 8), dict(resolved=[3.] * 8),
    ]:
        try:
            accept(packet, dict(high, limits=dict(x["limits"], **change)), 1, "a")
        except ValueError:
            continue
        raise ValueError("CPU accepted wrong live limits")
    return dict(answer, controls=answer["controls"] + 15)


def exchange(folder, k, packet, state):
    path = folder / f"ask_{k:04d}.json"
    raw = encode(dict(attempt=packet["attempt_id"], cell_id=packet["cell_id"], snapshot=state))
    pending = path.with_suffix(".json.writing")
    require(not path.exists(), "Unexpected observation")
    with pending.open("xb") as stream:
        stream.write(raw)
    pending.rename(path)
    if k == packet["decisions"]:
        return None
    started = time.monotonic()
    end = started + 30.0
    response = folder / f"reply_{k:04d}.json"
    while not response.is_file():
        require(time.monotonic() < end and not (folder / "abort.txt").exists(), "Controller unavailable")
        time.sleep(0.0005)
    ack = published_bytes(response, end)
    stamp = hashlib.sha256(raw).hexdigest()
    targets = accept(packet, json.loads(ack), k, stamp)
    return targets, hashlib.sha256(ack).hexdigest(), started, stamp


def begin_interval(ctrl, response, tick, decisions, *, guard=None):
    """Copy the accepted motor words before assignment and keep the digest separate."""
    require(type(tick) is int and 0 <= tick <= decisions, "Invalid CPU command clock")
    if tick == decisions:
        require(response is None, "Unexpected terminal command")
        return None
    require(type(response) is tuple and len(response) == 2, "Missing CPU reply")
    targets, receipt = response
    require(
        type(targets) is list and len(targets) == 8
        and all(type(v) in (float, int) and math.isfinite(v) for v in targets)
        and type(receipt) is str and len(receipt) == 64
        and set(receipt) <= set("0123456789abcdef"),
        "Incomplete CPU exchange",
    )
    expected = tuple(targets)
    if guard is not None:
        guard()
    ctrl[:] = expected
    if guard is not None:
        guard()
    return expected, receipt


def guarded_interval(ctrl, message, tick, decisions, folder, journal, *, clock=time.monotonic):
    """Bracket the actual write. An expired post-check always stops before the first solve."""
    if tick == decisions:
        return begin_interval(ctrl, message, tick, decisions)
    require(type(message) is tuple and len(message) == 4, "Missing CPU timing evidence")
    targets, receipt, started, stamp = message
    require(
        type(started) is float and 0.0 <= started < started + 30.0 and math.isfinite(started + 30.0)
        and type(stamp) is str and len(stamp) == 64 and set(stamp) <= set("0123456789abcdef"),
        "Invalid CPU observation or clock",
    )
    times = []
    abort = folder / "abort.txt"

    def guard():
        require(not abort.exists(), "Cancelled CPU copy")
        now = clock()
        require(
            type(now) is float and (times[-1] if times else started) <= now < started + 30.0,
            "Expired or reversed CPU copy clock",
        )
        times.append(now)

    accepted = begin_interval(ctrl, (targets, receipt), tick, decisions, guard=guard)
    require(len(times) == 2 and match64(ctrl, accepted[0]), "CPU copy differs from reply")
    evidence = dict(
        tick=tick, request_sha256=stamp, reply_sha256=receipt, started=started,
        before=times[0], after=times[1], applied_f64le=struct.pack("<8d", *ctrl).hex(),
    )
    journal.write(encode(dict(delivery=evidence)) + b"\n")
    journal.flush()
    return accepted


def verify_step(row, expected):
    require(
        type(expected) is tuple and len(expected) == 8
        and len(row["warnings"]) == 7 and not any(row["warnings"])
        and match64(row["ctrl"], expected),
        "Unsafe CPU observation",
    )


def advance(model, data, motors, joints, journal, tick, expected):
    for sub in range(5):
        if sub:
            mj.mj_step1(model, data)
        before = dict(before_qpos=data.qpos.tolist(), before_qvel=data.qvel.tolist())
        mj.mj_step2(model, data)
        row = dict(
            **before,
            step=tick * 5 + sub + 1,
            time_s=float(data.time),
            qpos=data.qpos.tolist(),
            qvel=data.qvel.tolist(),
            ctrl=data.ctrl.tolist(),
            contacts=cpu_contacts(data, 0),
            ncon=int(data.ncon),
            nefc=int(data.nefc),
            actuator_force_nm=data.actuator_force.tolist(),
            generalized=data.qfrc_actuator.tolist(),
            sensors=data.sensordata.tolist(),
            warnings=[int(w.number) for w in data.warning],
        )
        for i, (motor, joint) in enumerate(zip(motors, joints, strict=True)):
            sensed = named_force_samples(model, data, motor, joint)
            require(
                sensed["actuator_force_nm"] == row["actuator_force_nm"][i]
                and sensed["joint_actuator_force_nm"] == row["generalized"][6 + i],
                "Declared CPU sensor channel changed",
            )
        journal.write(encode(dict(update=row)) + b"\n")
        journal.flush()
        verify_step(row, expected)


def execute(packet, folder):
    require(packet["validate_only"] is False, "Test data cannot claim a world")
    image = Path(os.environ["LOCO_FEEDBACK_CORE"])
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    require(
        digest(folder.parent / "consumed.json") == os.environ["LOCO_FEEDBACK_CLAIM"]
        and digest(image) == packet["controller_sha256"],
        "CPU image or claim mismatch",
    )
    core = bridge.LocomotionCore(image)
    creature = compile_creature(core, packet["descriptor"])
    require(
        creature["model_xml"] == packet["xml"]
        and creature["compiled"]["morphology"] == packet["morphology"],
        "CPU feedback model mismatch",
    )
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
    model = mj.MjModel.from_xml_string(packet["xml"])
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
    view = robot_view(core, creature, model, data)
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
    verify(packet)
    require(
        packet["feedback_schema"] == "locolemotion_feedback_session_v3"
        and packet["decisions"] in (33, 1440)
        and packet["frequency"] == 120
        and packet["input_only_controls"] == 8
        and packet["arm"] in ("baseline", "joint_population_27"),
        "CPU feedback scope",
    )
    if packet["validate_only"] is True:
        print("LOCO_ROUTE_CHECK", encode(controls(packet)).decode(), flush=True)
    else:
        print("LOCO_ROUTE_RESULT", encode(execute(packet, leaf)).decode(), flush=True)


if __name__ == "__main__":
    main()
