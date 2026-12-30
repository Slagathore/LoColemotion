"""Contained CPU rollout leaf for the prospective control-point study."""

from pathlib import Path
import hashlib
import json
import math
import sys
import time

import mujoco as mj
import numpy as np

from actuation_measurement import named_force_samples
from creature_batch import bridge, require
from creature_native_model import native_metadata, robot_view
from gpu_portable_search import cpu_contacts, observation_native
import creature_control_points as study
from creature_control_points import righting, sequence
import creature_point_permit as permit


def serialize(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"


def exclusive(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def append(stream, x):
    line = serialize(x)
    require(stream.tell() + len(line) <= 2**28, "Control-point stream limit")
    stream.write(line)


def prepare(view, data, tick, cell):
    contacts = cpu_contacts(data, 0)
    native = observation_native(data, contacts)
    state = view.state_frame(tick, bridge._mujoco_to_canonical(cell.creature["spec"]["initial_qpos"][:3]))
    stability = view.stability_state(tick)
    incoming = dict(
        cell_id=cell.cell_id,
        descriptor_sha256=cell.binding["descriptor_sha256"],
        model_xml_sha256=cell.binding["model_xml_sha256"],
        state=state,
        stability=stability,
        kinematics=view.endpoint_kinematics(stability),
    )
    return incoming, native


def capture(model, d, k, names, before):
    hits = cpu_contacts(d, 0)
    require(
        len(hits) == d.ncon <= 256 and 0 <= d.nefc and len(d.efc_force) == d.nefc,
        "Contact capacity or force count",
    )
    reactions = []
    for i, z in enumerate(hits):
        h = d.contact[i]
        local = np.zeros(6, dtype=np.float64)
        mj.mj_contactForce(model, d, i, local)
        require(i == z["native_index"] and z["geom"].count(0) == 1, "Unexpected contact geometry")
        reactions.append(
            dict(
                index=i,
                address=int(h.efc_address),
                dim=int(h.dim),
                friction=h.friction.tolist(),
                wrench=local.tolist(),
            )
        )
    forces = []
    for i, (actuator, joint) in enumerate(names):
        x = named_force_samples(model, d, actuator, joint)
        require(
            x["actuator_force_nm"] == d.actuator_force[i]
            and x["joint_actuator_force_nm"] == d.qfrc_actuator[i + 6],
            "Sensor or channel drift",
        )
        forces.append(x["joint_actuator_force_nm"])
    row = dict(
        step=k,
        time_s=float(d.time),
        before_qpos=before[0],
        before_qvel=before[1],
        qpos=d.qpos.tolist(),
        qvel=d.qvel.tolist(),
        ctrl=d.ctrl.tolist(),
        actuator_force_nm=d.actuator_force.tolist(),
        joint_force_nm=forces,
        joint_generalized=d.qfrc_actuator.tolist(),
        sensors=d.sensordata.tolist(),
        contacts=hits,
        reactions=reactions,
        constraint=d.efc_force.tolist(),
        nefc=int(d.nefc),
        qfrc_constraint=d.qfrc_constraint.tolist(),
        center_of_mass=d.subtree_com[1].tolist(),
        warnings=[int(w.number) for w in d.warning],
        stage="completed_step_before_next_prepare",
    )
    return row


def authority(attempt):
    if attempt in ("sdk2-drive-delay-route-v1", "sdk2-drive-delay-v1",
                   "sdk2-drive-support-route-v1", "sdk2-drive-support-v1",
                   "sdk2-drive-release-route-v1", "sdk2-drive-release-v1",
                   "sdk2-drive-stagger-route-v1", "sdk2-drive-stagger-v1",
                   "sdk2-drive-easing-route-v1", "sdk2-drive-easing-v1",
                   "sdk2-drive-gather-route-v1", "sdk2-drive-gather-v1",
                   "sdk2-drive-compression-route-v1", "sdk2-drive-compression-v1",
                   "sdk2-cpu-stopping-route-v1", "sdk2-cpu-stopping-v1",
                   "sdk2-cpu-seek-duration-route-v2", "sdk2-cpu-seek-duration-v2",
                   "sdk2-cpu-prepared-release-route-v1", "sdk2-cpu-prepared-release-v1",
                   "sdk2-cpu-side-route-v1", "sdk2-cpu-side-v1",
                   "sdk2-cpu-impact-route-v1", "sdk2-cpu-impact-v1",
                   "sdk2-cpu-landing-route-v1", "sdk2-cpu-landing-v1",
                   "sdk2-cpu-fold-route-v1", "sdk2-cpu-fold-v1",
                   "sdk2-drive-rocking-route-v1", "sdk2-drive-rocking-v1",
                   "sdk2-drive-axial-route-v1", "sdk2-drive-axial-v1",
                   "sdk2-drive-braced-route-v1", "sdk2-drive-braced-v1",
                   "sdk2-drive-leverage-route-v1", "sdk2-drive-leverage-v1",
                   "sdk2-drive-reversal-route-v2", "sdk2-drive-reversal-v2",
                   "sdk2-cpu-arrival-route-v2", "sdk2-cpu-arrival-v2"):
        import creature_drive_permit
        return creature_drive_permit
    return permit


def episode(root, core, spec, attempt):
    declaration = spec["declaration"]
    key = declaration["cell_id"]
    dest = root / key
    dest.mkdir()
    exclusive(dest / "role.json", serialize(spec))
    policy = study.Policy(core, spec)
    start = time.perf_counter()
    try:
        c = policy.creature
        xml = c["model_xml"].encode()
        q = study.initial(c, spec)
        exclusive(dest / "model.xml", xml)
        exclusive(dest / "creature.json", serialize(c))
        require(hashlib.sha256(xml).hexdigest() == c["binding"]["model_xml_sha256"], "Compiler XML digest")
        before = authority(attempt).authorize(root.parent, attempt, True)
        require(
            before["world_limit"] >= sum(1 for _ in root.glob("*/world-claimed.json")) + 1,
            "Prospective world limit",
        )
        exclusive(
            dest / "world-claimed.json",
            serialize(
                dict(
                    attempt_id=attempt,
                    cell=key,
                    role_sha256=permit.sha(dest / "role.json"),
                    claim=permit.sha(root.parent / "consumed.json"),
                )
            ),
        )
        model = mj.MjModel.from_xml_string(c["model_xml"])
        d = mj.MjData(model)
        require(
            (model.nq, model.nv, model.nbody, model.nu, model.nsensor) == (15, 14, 10, 8, 16)
            and model.opt.timestep == 1.0 / 600.0
            and model.opt.gravity.tolist() == [0.0, 0.0, -9.8]
            and model.opt.cone == mj.mjtCone.mjCONE_ELLIPTIC
            and int(model.opt.integrator) == int(mj.mjtIntegrator.mjINT_IMPLICITFAST)
            and not any(d.qvel)
            and d.time == 0.0,
            "Unexpected CPU solver configuration",
        )
        d.qpos[:] = q
        meta = native_metadata(model, c, actuator_dynamics=True)
        names = list(zip(c["spec"]["ordered_actuators"], c["spec"]["ordered_joints"], strict=True))
        for i, (act, joint) in enumerate(names):
            require(
                model.actuator(i).name == act
                and model.joint(i + 1).name == joint
                and [
                    int(model.sensor_adr[model.sensor(name).id])
                    for name in (act + "_force", joint + "_actuator_force")
                ]
                == [2 * i, 2 * i + 1],
                "CPU sensor order",
            )
        exclusive(
            dest / "metadata.json",
            serialize(
                dict(
                    model=meta,
                    initial=q,
                    timestep=model.opt.timestep,
                    gravity=model.opt.gravity.tolist(),
                    cone=int(model.opt.cone),
                    integrator=int(model.opt.integrator),
                    channels=names,
                )
            ),
        )
        view = robot_view(core, c, model, d)
        metric = righting.initial_metrics()
        work = sequence.initial_work()
        best = -1.0
        failures = 0
        step = 0
        with (dest / "control.jsonl").open("xb") as commands, (dest / "solves.jsonl").open("xb") as solves:
            for tick in range(spec["decisions"]):
                mj.mj_step1(model, d)
                obs, native = prepare(view, d, tick, policy.controller)
                out = policy.step(obs, native)
                cmd = out["command"]
                row = dict(out, outer_step=tick, native_observation=native)
                append(commands, row)
                failures += int(
                    cmd["resolution"].get("response_search", {}).get("selection_reason")
                    == "model_nonconvergence"
                )
                for sub in range(5):
                    if sub:
                        mj.mj_step1(model, d)
                    prev = d.qpos.tolist(), d.qvel.tolist()
                    d.ctrl[:] = cmd["native_targets"]
                    mj.mj_step2(model, d)
                    step += 1
                    r = capture(model, d, step, names, prev)
                    append(solves, r)
                    require(
                        not any(r["warnings"]) and abs(r["time_s"] - step / 600.0) < 1e-10,
                        "Warning or clock",
                    )
                    righting.measure(metric, r, c)
                    sequence.measure_work(work, r)
                    best = max(best, metric["final_up_dot"])
        angle = lambda x: math.degrees(math.acos(max(-1.0, min(1.0, -x))))
        result = dict(
            body=spec["body"],
            cell=key,
            program=spec["program"],
            sign=spec["sign"],
            label=spec["label"],
            decisions=spec["decisions"],
            steps=step,
            nonconvergence=failures,
            crossings=metric["joint_limit_violation_steps"],
            peak=angle(best),
            finish=angle(metric["final_up_dot"]),
            terminal=metric["terminal_upright_dwell_steps"],
            longest=metric["longest_upright_dwell_steps"],
            positive_j=work["sampled_positive_joint_actuator_work_j"],
            eligible=metric["joint_limit_violation_steps"] == 0
            and metric["terminal_upright_dwell_steps"] >= 300,
        )
        exclusive(
            dest / "summary.json",
            serialize(dict(result=result, metrics=metric, work=work, wall_s=time.perf_counter() - start)),
        )
        return result
    finally:
        policy.close()


def execute(root, core_path, attempt):
    claim = authority(attempt).authorize(root.parent, attempt, True)
    require(
        root == root.parent / "episodes" and permit.sha(core_path) == claim["core_sha256"],
        "Worker identity",
    )
    core = bridge.LocomotionCore(core_path)
    def run(spec):
        if attempt.startswith("sdk2-cpu-") and authority(attempt) is not permit:
            from creature_cpu_episode import episode as cpu_episode
            return cpu_episode(root, core, spec, attempt, authority(attempt).select(attempt))
        return episode(root, core, spec, attempt)

    if authority(attempt) is permit:
        report = study.schedule(study.records(), claim["route"], run)
    else:
        report = authority(attempt).select(attempt).execute(claim["route"], run)
    require(len(report["reports"]) == claim["world_limit"], "Missing native roles")
    exclusive(root / "worker.json", serialize(report))


if __name__ == "__main__":
    execute(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True), sys.argv[3])
