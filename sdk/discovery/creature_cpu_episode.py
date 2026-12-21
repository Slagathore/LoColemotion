"""Newly constructed single-start CPU runs for the duration and rear-hip panels."""

import hashlib
import time

import mujoco as mj

from creature_batch import require
from creature_cpu_trials import controller, initial
import creature_cpu_solver as solver
import creature_drive_permit as authority
from creature_native_model import native_metadata, robot_view
from creature_point_native import exclusive, append, prepare, capture, serialize
import creature_point_permit as permit


def episode(root, core, spec, attempt, trial):
    declaration = spec["declaration"]
    key = declaration["cell_id"]
    dest = root / key
    dest.mkdir()
    exclusive(dest / "role.json", serialize(spec))
    policy = controller(trial, core, spec)
    start = time.perf_counter()
    try:
        c = policy.creature
        xml = c["model_xml"].encode()
        q, v = initial(c, spec)
        exclusive(dest / "model.xml", xml)
        exclusive(dest / "creature.json", serialize(c))
        require(hashlib.sha256(xml).hexdigest() == c["binding"]["model_xml_sha256"], "Compiler XML digest")
        before = authority.authorize(root.parent, attempt, True)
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
        d.qvel[:] = v
        config = solver.layout(model)
        addresses = solver.indices(config)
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
                    velocity=v,
                    diagnostics=config,
                    timestep=model.opt.timestep,
                    gravity=model.opt.gravity.tolist(),
                    cone=int(model.opt.cone),
                    integrator=int(model.opt.integrator),
                    channels=names,
                )
            ),
        )
        view = robot_view(core, c, model, d)
        step = 0
        with (dest / "control.jsonl").open("xb") as commands, (dest / "solves.jsonl").open("xb") as solves:
            for tick in range(spec["decisions"]):
                mj.mj_step1(model, d)
                obs, native = prepare(view, d, tick, policy)
                cmd = policy.step(obs)
                require(len(cmd["native_targets"]) == 8, "Missing CPU target")
                append(commands, dict(command=cmd, outer_step=tick, native_observation=native))
                for sub in range(5):
                    if sub:
                        mj.mj_step1(model, d)
                    prev = d.qpos.tolist(), d.qvel.tolist()
                    warm = d.qacc_warmstart.tolist()
                    d.ctrl[:] = cmd["native_targets"]
                    mj.mj_step2(model, d)
                    step += 1
                    r = capture(model, d, step, names, prev)
                    r["solver"] = solver.snapshot(d, warm, addresses)
                    r["world_wrench_on_geom1"] = solver.reactions(r)
                    append(solves, r)
                    require(not any(r["warnings"]) and abs(r["time_s"] - step / 600.) < 1e-10,
                            "CPU warning or clock")
        result = dict(cell=key, decisions=spec["decisions"], steps=step,
                      input_sha256=permit.identity(spec), controls_sha256=permit.sha(dest / "control.jsonl"),
                      solves_sha256=permit.sha(dest / "solves.jsonl"))
        exclusive(dest / "summary.json", serialize(dict(result=result, wall_s=time.perf_counter() - start)))
        return result
    finally:
        policy.close()
