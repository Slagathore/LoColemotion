"""World-free numerical replay on two disjoint partitions and on the complete pilot."""

import math

from audit_gpu_portable_search import validate_observation
from creature_batch import require
import creature_cpu_scoring as scoring
import creature_cpu_solver as diagnostics
import creature_cpu_trials as trials
from creature_point_history import array, equal, inventory, metadata, read, solve, stream
from creature_point_permit import identity, sha


def replay(path, core, claim, spec):
    inventory(path, claim, spec)
    trial = trials.ATTEMPTS[claim["attempt_id"]]
    cell = trials.controller(trial, core, spec)
    try:
        return examine(path, trial, spec, cell)
    finally:
        cell.close()


def command(record, tick, prior, cell, model):
    obs, cmd = record["native_observation"], record["command"]
    require(record["outer_step"] == tick and obs["time_s"] == prior["time_s"]
            and equal(obs["qpos"], prior["qpos"]) and equal(obs["qvel"], prior["qvel"]),
            "Crossed or stale CPU input")
    for field, width in (("xpos", 3), ("xmat", 9), ("xipos", 3), ("subtree_com", 3), ("cvel", 6)):
        array(obs[field], (10, width))
    for key in ("xanchor", "xaxis"):
        array(obs[key], (9, 3))
    validate_observation(dict(cmd, outer_step=tick, native_observation=obs), model, cell.creature["compiled"])
    value = cell.step(dict(cell_id=cell.cell_id, descriptor_sha256=cell.binding["descriptor_sha256"],
                           model_xml_sha256=cell.binding["model_xml_sha256"], state=cmd["request"]["state"],
                           stability=cmd["stability"], kinematics=cmd["kinematics"]))
    require(equal(record, dict(outer_step=tick, command=value, native_observation=obs)),
            "Different CPU controller or resolver result")
    return cmd, obs


def verify_reactions(sample):
    # Transpose each local basis and rotate the torque and force separately.
    expected = []
    for contact, force in zip(sample["contacts"], sample["reactions"], strict=True):
        basis = contact["frame"]
        rows = (basis[:3], basis[3:6], basis[6:])
        local = force["wrench"]
        require(len(local) == 6, "Missing force or moment")
        expected.append([math.fsum(a*b for a, b in zip(column, part, strict=True))
                         for part in (local[:3], local[3:]) for column in zip(*rows, strict=True)])
    require(equal(expected, sample["world_wrench_on_geom1"]), "CPU reaction frame mismatch")


def examine(path, trial, spec, cell):
    c = cell.creature
    q, v = trials.initial(c, spec)
    meta = read(path / "metadata.json")
    require(equal(c, read(path / "creature.json")) and (path / "model.xml").read_bytes() == c["model_xml"].encode()
            and sha(path / "model.xml") == c["binding"]["model_xml_sha256"] and equal(v, meta["velocity"]),
            "Changed CPU model or approach velocity")
    model = metadata(meta, c, q)
    config = meta["diagnostics"]
    positions = diagnostics.indices(config)
    sites = c["compiled"]["morphology"]["morphology_spec"]["contact_sites"]
    feet = {model["ordered_geoms"].index(s["body_id"] + "_geom") for s in sites}
    require(feet == {3, 5, 7, 9}, "Unknown CPU contact site")
    if trial is trials.LANDING:
        from creature_cpu_landing_grade import Score, check_advance, PreparedFrame
        prepared_frame = PreparedFrame(c)
        score = Score(spec)
    elif trial is trials.IMPACT:
        from creature_cpu_impact_grade import Drop
        score = Drop(spec, c)
    elif trial in (trials.FOLD, trials.SIDE):
        from creature_cpu_fold_grade import SupportScore
        score = SupportScore(spec, c)
    elif trial is trials.TURN:
        from creature_prepared_cpu_grade import PreparedScore
        score = PreparedScore(spec, c)
    elif trial is trials.STOP:
        from creature_cpu_stopping_grade import StoppingScore
        score = StoppingScore(spec)
    else:
        score = (scoring.Approach if trial is trials.SEEK else scoring.Walking)(spec)
    prior = dict(qpos=q, qvel=v, time_s=0.)
    warm = [0.] * 14
    inputs = stream(path / "control.jsonl")
    frames = stream(path / "solves.jsonl")
    count = 0
    terminal = longest = violations = nonzero = 0
    residual = 0.
    peak_iterations = capped = 0
    first = {}
    positive = negative = 0.
    work = [0.] * 8
    charge = [0.] * 8
    active_joints = set()
    forces = [0.] * 10
    for t in range(spec["decisions"]):
        action, obs = command(next(inputs), t, prior, cell, model)
        targets = action["native_targets"]
        score.command(t, action, obs)
        if any(targets):
            nonzero += 1
            first.setdefault("control", t*5+1)
        for sub in range(5):
            count += 1
            r = next(frames)
            if sub == 0:
                require(equal(obs["contacts"], r["contacts"]) and equal(obs["subtree_com"][1], r["center_of_mass"]),
                        "Mismatched CPU prepare and first solve")
            phys = solve(r, count, prior, targets, c, feet)
            verify_reactions(r)
            if trial is trials.LANDING:
                check_advance(r, c["spec"], positions)
                prepared_frame.verify(r, obs if sub == 0 else None)
            error, it = diagnostics.verify(r["solver"], warm, positions, config, r["qfrc_constraint"])
            warm = r["solver"]["after"]
            residual = max(residual, error)
            peak_iterations = max(peak_iterations, it)
            capped += int(it == config["iterations"])
            if it == config["iterations"]:
                first.setdefault("iteration_cap", count)
            health = phys["valid"]
            terminal = terminal + 1 if health else 0
            longest = max(terminal, longest)
            if phys["out"]:
                first.setdefault("crossing", dict(step=count, joints=phys["out"]))
                violations += 1
            if phys["at_floor"]:
                first.setdefault("contact", count)
            if phys["positive"]:
                first.setdefault("load", count)
            if feet & phys["positive"]:
                first.setdefault("foot_load", count)
            if 1 in phys["at_floor"]:
                first.setdefault("torso", count)
            if terminal == 300:
                first.setdefault("stand", count)
            if any(r["actuator_force_nm"]):
                first.setdefault("actuator", count)
            for j, (a, b, f) in enumerate(zip(r["before_qpos"][7:], r["qpos"][7:], r["joint_force_nm"], strict=True)):
                work[j] += f * (b - a)
                charge[j] += max(0., f * (b - a))
                if f:
                    active_joints.add(j)
            for hit, wrench in zip(r["contacts"], r["world_wrench_on_geom1"], strict=True):
                a, b = hit["geom"]
                forces[a+b] += (wrench[2] if not a else -wrench[2])/600
            positive += phys["actions"][1]
            negative += phys["actions"][2]
            score.solve(r, phys)
            prior = r
    require(next(inputs, None) is None and next(frames, None) is None, "Additional CPU rows")
    summary = read(path / "summary.json")
    grade = dict(cell=cell.cell_id, decisions=spec["decisions"], steps=count, input_sha256=identity(spec),
                 controls_sha256=sha(path / "control.jsonl"), solves_sha256=sha(path / "solves.jsonl"))
    require(equal(summary["result"], grade) and 0. < summary["wall_s"] <= 3600, "CPU worker binding mismatch")
    result = dict(spec_sha256=identity(spec), cell_id=cell.cell_id, body=spec["body"], arm=spec["arm"],
                  condition=spec.get("condition", 0), start=spec.get("start"), repeat=spec["repeat"],
                  steps=count, decisions=spec["decisions"], first=first, nonzero=nonzero, terminal=terminal,
                  longest=longest, violations=violations, signed_work_j=work, joint_positive_j=charge,
                  sampled_positive_j=positive, sampled_negative_j=negative, active_motors=sorted(active_joints),
                  impulses_ns=forces, maximum_residual=residual, maximum_iterations=peak_iterations,
                  iteration_limit_samples=capped)
    if trial in (trials.SEEK, trials.TURN, trials.STOP, trials.FOLD, trials.SIDE):
        result.update(sign=spec["sign"], inward=spec["inward"], eligible=terminal >= 300 and not violations,
                      failure_codes=[k for k, bad in (("terminal", terminal < 300), ("joint", violations)) if bad])
    else:
        result.update(profile_id=spec["declaration"]["profile"]["id"])
    result.update(score.finish())
    if trial is trials.SIDE:
        result["tilt"] = spec["tilt"]
    return grade, result
