"""Read sealed prepared strokes again from the input, force and state streams."""

import hashlib
from itertools import product
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import bridge, compile_creature, require
import creature_cpu_impact_readback as placement
from creature_trajectory_diagnosis import Archive
from run_contact_sequence_native_v2 import validate_cleanup
from run_residual_native import verify_tests


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORDER = ("front_near", "front_side", "rear_near", "rear_side")
EFFECTORS = ("front_left", "front_right", "rear_left", "rear_right")
CODES = tuple(product((-1, 0, 1), (-1, 0, 1), (-1, 0, 1), range(3), (18, 24, 120)))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict(left, right):
    return json.dumps(left, allow_nan=False, sort_keys=True) == json.dumps(right, allow_nan=False, sort_keys=True)


def cases():
    observed = placement.roles(False)
    keys = [(19, 0, 0), (19, 1, 0), (1, 0, 3), (1, 1, 3)]
    return [next(x for x in observed if x["arm"] == "tuck" and (x["body"], x["tilt"], x["limb"]) == key)
            for key in keys]


def slots(role):
    if role == "route":
        return list(product(range(4), enumerate((None, 0, 121, 242))))
    p = ORDER.index(role)
    seq = []
    current = (1062512+41*p) % 243
    for i in range(256):
        if (i <= 231 and i%21 == 0) or i == 255:
            seq.append((p, (i, None)))
        else:
            seq.append((p, (i, current)))
            current = (current + 53) % 243
    return seq


def policy(case, code):
    if code is None:
        return case["declaration"]["profile"]
    i = case["limb"]
    same, other, diagonal, bend, length = CODES[code]
    hips = [1, other, same, diagonal] if i == 0 else [diagonal, same, other, 1]
    a, b = [], []
    for leg, factor in enumerate(hips):
        away = ((leg % 2) != (i % 2))
        sign = -1 if leg < 2 else 1
        flexion = .9 if leg != i and (bend == 2 or (bend == 1 and away)) else 0.
        a.extend([float(.9*sign*factor) if factor else 0., flexion])
        b.extend([.55*sign if leg == i else (-.9*sign*factor if factor else 0.), 0.])
    return dict(id="stroke_%s_%03d" % (i, code), mode="rock", pose_a=a, pose_b=b, half_period_steps=length,
                position_gain_s_inv=12., maximum_speed_rad_s=3.5, maximum_slew_rad_s_per_step=.2)


def crosscheck_schedule(c, bindings):
    if c.get("study") == "rear_start_v2":
        from check_creature_rear_start import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "front_response_v4":
        from check_creature_catch_roster import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "landing_repeat_v2":
        from check_creature_landing_repeat import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "pitch_landing_v1":
        from check_creature_pitch_landing import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "pitch_duration_v1":
        from check_creature_pitch_duration import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "end_pitch_v1":
        from check_creature_end_pitch import crosscheck
        return crosscheck(c, bindings)
    if c.get("study") == "tuck_repeat_v1":
        from check_creature_tuck_repeat import crosscheck
        return crosscheck(c, bindings)
    role, poses = c["tuck_role"], cases()
    require(c["seed"] == 1062512 and c["outer_steps"] == 48 and c["internal_steps_per_outer"] == 5
            and c["timestep_s"] == 1/600 and c["readback"]["reference_check"] is (role == "route")
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and "post_worker" not in c, "Prepared read schedule")
    for (p, (s, code)), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        original = poses[p]
        program = policy(original, code)
        key = "tuck_%s_%d_%03d" % (role, p, s)
        expected = dict(cell_id=key, role=role, pose=p, slot=s, code=code,
                        descriptor=original["declaration"]["descriptor"], motor_effectiveness=[1]*8, profile=program)
        require(strict(cell, expected) and strict(bound, dict(original["binding"], cell_id=key,
                candidate_id=program["id"])), "Unmatched prepared input or nominal binding")


def independent_motor(record, q, candidate, at, previous, body):
    """Rebuild targets from native positions, including the precedence of the joint guard."""
    w, x, y, z = q[3:7]
    level = 1.-2.*(x*x+y*y)/(w*w+x*x+y*y+z*z)
    stance = level >= .9 and q[2] >= .6*body["compiled"]["geometry"]["initial_torso_center_y_m"]
    odd = at % (2*candidate["half_period_steps"]) >= candidate["half_period_steps"]
    goal = [0.]*8 if stance else candidate["pose_b" if odd else "pose_a"]
    phase = "upright_stance" if stance else ("rock_1" if odd else "rock_0")
    resolution = record["resolution"]
    require(resolution["phase"] == phase and resolution["previous_canonical_velocities_rad_s"] == previous
            and resolution["mode"] == candidate["mode"] and type(resolution["safe_no_actuation"]) is bool
            and not resolution["trained"] and record["request"]["state"]["semantic_step"] == at,
            "Prepared stroke phase or order")
    shape = body["compiled"]["morphology"]["morphology_spec"]
    guarded, requests, breaches = 0, [], []
    for v, actual, past, joint, motor, cmd, obs in zip(
            goal, q[7:], previous, shape["joints"], shape["actuators"], resolution["ordered_commands"],
            record["request"]["state"]["ordered_joint_observations"], strict=True):
        lo, hi = joint["lower_limit_rad"], joint["upper_limit_rad"]
        pos = abs(v)*(hi if v >= 0 else lo)
        vel = 0. if candidate["mode"] == "zero_velocity_brake" else (pos-actual)*12.
        delta = max(-3.5, min(vel, 3.5))
        slewed = min(past+.2, max(past-.2, delta))
        safe = min(max(0., (hi-actual)/(1/120)), max(min(0., (lo-actual)/(1/120)), slewed))
        require(obs["joint_id"] == cmd["joint_id"] == joint["joint_id"] and obs["position_rad"] == actual
                and motor["actuator_id"] == cmd["actuator_id"] and cmd["target_position_rad"] == pos
                and cmd["proposed_velocity_rad_s"] == vel and cmd["canonical_velocity_rad_s"] == safe
                and cmd["joint_guard_applied"] is (safe != slewed)
                and cmd["speed_limited"] is (delta != vel) and cmd["slew_limited"] is (slewed != delta),
                "Prepared stroke motor mismatch")
        breaches.append(not lo <= actual <= hi)
        requests.append(safe)
        guarded += int(safe != slewed)
    require(requests == record["native_targets"] and resolution["observed_joint_limit_breaches"] == breaches,
            "Changed prepared motor vector")
    return requests, guarded


def decoded(row, hit):
    # The elliptic cone stores one index for each local normal and friction constraint.
    require(row["cone"] == 1 and len(row["constraint_force"]) == 128
            and row["sampling_stage"] == "completed_step_before_next_prepare"
            and row["schema_version"] == "locolemotion_contact_reactions_v1", "Prepared cone or force stage")
    by_id = {}
    points, magnitudes = [], []
    for datum, collision in zip(row["contacts"], hit["contacts"], strict=True):
        indices = datum["efc_address"][:datum["dim"]]
        require(collision["native_index"] == datum["native_index"] and 0 in collision["geom"]
                and datum["dim"] in (1, 3, 4, 6) and len(indices) == datum["dim"],
                "Prepared constraint identity")
        if indices[0] < 0:
            require(indices[0] == -1, "Prepared negative constraint")
            local = [0.]*6
        else:
            require(len(set(indices)) == len(indices) and min(indices) >= 0 and max(indices) < 128,
                    "Prepared constraint address")
            local = [row["constraint_force"][j] for j in indices] + [0.]*(6-len(indices))
        frame = collision["frame"]
        normal = math.fsum(x*n for x, n in zip(local[:3], frame[2::3], strict=True))
        require(abs(normal-datum["force_world"][2]) <= 32*2**-23*(1.+abs(datum["force_world"][2])),
                "Changed vertical force")
        load = normal if collision["geom"][0] == 0 else -normal
        by_id.setdefault(sum(collision["geom"]), []).append(load)
        if load > 0:
            points.append(collision["position_m"])
            magnitudes.append(load)
    return sorted(g for g in by_id if math.fsum(by_id[g]) > 0), points, magnitudes


def first_impact(case, body, step, raw, reaction, loaded, points, magnitudes):
    if case.get("pitch_degrees") == 80 and case["limb"] == 0:
        from check_creature_end_pitch import box_error
        error = box_error(body, raw["before_qpos"], points)
    else:
        error = placement.point_error(points, raw["before_qpos"], body, case["limb"])
    vertical = math.fsum(magnitudes)
    moment = math.fsum((p[1]-reaction["center_of_mass"][1])*f
                       for p, f in zip(points, magnitudes, strict=True))
    arm = round(moment * math.cos(math.pi*case.get("pitch_degrees", 20)/180) * case["sign"]/vertical, 10)
    return dict(step=step, bodies=loaded, vertical_n=vertical, error_m=error, signed_arm_m=arm)


def agree_impact(h, other):
    if h is None or other is None:
        return h is other
    return (h["bodies"] == other["bodies"] and h["step"] == other["step"]
            and abs(h["error_m"] - other["error_m"]) <= 1.e-9
            and math.isclose(h["vertical_n"], other["vertical_n"], rel_tol=4.e-6, abs_tol=4.e-6)
            and math.isclose(h["signed_arm_m"], other["signed_arm_m"], rel_tol=4.e-6, abs_tol=1.e-9))


def replay_one(cell, case, body, binding, logs, observed, initial, seed=1062512, *, duration=False, landing=False):
    ticks = 264 if duration else 48
    require(len(logs["controller"]) == ticks and len(logs["trace"]) == len(logs["reactions"]) == 5*ticks,
            "Incomplete archived movement")
    shape = body["compiled"]["morphology"]["morphology_spec"]
    code = cell["code"]
    switch = None
    if landing and code is not None and code >= 1000:
        from check_creature_pitch_landing import Replay
        switch = Replay(case, code)
    candidate = policy(case, code) if switch is None else switch.control
    prior = [0.] * 8
    previous = initial
    passive, guards, changed = [], 0, None
    crossings, loads, heights = [], [], []
    first, distal = None, None
    def vertical(q):
        return 1 - (q[4]**2 + q[5]**2)*2
    for j, (native, reaction) in enumerate(zip(logs["trace"], logs["reactions"], strict=True)):
        step = j+1
        require(native["step"] == reaction["step"] == step and native["time_s"] == reaction["time_s"]
                and reaction["binding"] == case["binding"] and (native["before_qpos"], native["before_qvel"]) == previous,
                "Prepared native record continuity")
        if j%5 == 0:
            command = logs["controller"][j//5]
            observation = command["native_observation"]
            require((observation["qpos"], observation["qvel"]) == previous
                    and command["binding"] == binding and command["outer_step"] == j//5, "Prepared control join")
            if switch is not None:
                candidate = switch.changed(command, previous[0], j//5, prior, body)
            elif landing:
                require("landing" not in command["resolution"], "Landing appeared on a control")
            prior, g = independent_motor(command, previous[0], candidate, j//5, prior, body)
            guards += g
            if command["resolution"]["safe_no_actuation"]:
                passive.append(j//5)
            if changed is None and any(np.asarray(prior, dtype=np.float32)):
                changed = j//5
        require(native["ctrl"] == np.asarray(prior, dtype=np.float32).tolist(),
                "Applied target does not match independently derived velocity")
        previous = native["qpos"], native["qvel"]
        out = [i for i, (axis, q) in enumerate(zip(shape["joints"], native["qpos"][7:], strict=True))
               if q < axis["lower_limit_rad"] or q > axis["upper_limit_rad"]]
        if out:
            crossings.append(dict(step=step, slots=out, radians=[native["qpos"][7+k] for k in out]))
        heights.append(vertical(previous[0]) - vertical(initial[0]))
        loaded, points, forces = decoded(reaction, native)
        if first is None and loaded:
            first = first_impact(case, body, step, native, reaction, loaded, points, forces)
        if not loads or loads[-1][1] != loaded:
            loads.append([step, loaded])
        if distal is None and body["spec"]["geom_names"].index(EFFECTORS[case["limb"]]+"_distal_geom") in loaded:
            distal = step
    require(agree_impact(first, observed["first"]), "Initial load disagrees")
    box = case.get("pitch_degrees") == 80 and case["limb"] == 0
    wanted = "torso_geom" if box else EFFECTORS[case["limb"]]+"_upper_geom"
    target = bool(first and first["error_m"] <= 5e-5 and first["signed_arm_m"] > .00000001
                  and first["bodies"] == [body["spec"]["geom_names"].index(wanted)])
    failures = []
    if not target:
        failures.append("initial_load")
    if crossings:
        failures.append("joint")
    if passive:
        failures.append("safe_no_actuation")
    if code is not None and changed is None:
        failures.append("unchanged")
    low, tick = min((gain, t) for t, gain in enumerate(heights, start=1) if t >= (240 if duration else 120))
    check = dict(initial_up=vertical(initial[0]), gain_79=heights[78], gain_120=heights[119], final_gain=heights[-1],
                 minimum=low, minimum_step=tick, seed=seed, code=code, pose=cell["pose"], slot=cell["slot"],
                 first_distal=distal, hip_contact=target, load_changes=loads, safe_commands=passive,
                 first_command_change=changed, joint_guard_applications=guards, joint_limit_steps=len(crossings),
                 first_joint_veto=crossings[0] if crossings else None, admissible=not failures, vetoes=failures,
                 cell_id=cell["cell_id"], first=observed["first"])
    if "pitch_degrees" in case:
        check.update(pitch_degrees=case["pitch_degrees"], target_contact=target, hip_contact=target and not box,
                     torso_contact=target and box)
    if duration:
        from check_creature_pitch_duration import followup
        early = {k: seq[:48 if k == "controller" else 240] for k, seq in logs.items()}
        check["prefix"] = replay_one(cell, case, body, binding, early, observed["prefix"], initial, seed,
                                     landing=landing)
        check["duration"] = followup(heights, vertical(initial[0]), logs["trace"], logs["controller"], shape["joints"])
        if switch is not None:
            check["landing"] = switch.summary()
            if not check["landing"]["delivered"]:
                check["vetoes"].append("late_or_missing_switch")
                check["admissible"] = False
    require(strict(check, observed), "Prepared grade disagrees")
    return check


def confirm_rows(archive, c, bindings, core, observed):
    from creature_cpu_impact import reset
    poses = cases()
    verify = placement.placement
    landing = c["study"] in ("pitch_landing_v1", "landing_repeat_v2")
    duration = landing or c["study"] == "pitch_duration_v1"
    n = 264 if duration else 48
    if duration or c["study"] == "end_pitch_v1":
        from check_creature_end_pitch import check_reset as verify, placements
        from creature_end_pitch import reset
        poses = placements()
    prepared = {}
    for index in range(len(poses)):
        case = poses[index]
        body = compile_creature(core, case["declaration"]["descriptor"], [1]*8)
        args = reset(body, case)
        verify(body, case, *args)
        prepared[index] = body, tuple(np.asarray(a, dtype=np.float32).tolist() for a in args)
    require(len(c["cells"]) == len(observed) == len(bindings), "Missing prepared output")
    checked = []
    for start in range(0, len(observed), 4):
        directory = "native/batch_%03d/" % (start//4)
        streams = [{} for _ in range(4)]
        for name, count in (("trace", n*5), ("reactions", n*5), ("controller", n)):
            for group in streams:
                group[name] = []
            raw = archive.lines(directory+name+".jsonl")
            for index, line in zip(range(4*count), raw, strict=True):
                row = json.loads(line)
                require(row["cell"] == index%4, "Prepared world or sample order")
                streams[row["cell"]][name].append(row)
        for i, logs in enumerate(streams, start):
            cell = c["cells"][i]
            p = cell["pose"]
            body, initial = prepared[p]
            checked.append(replay_one(cell, poses[p], body, bindings[i], logs, observed[i], initial, c["seed"],
                                      duration=duration, landing=landing))
    return checked


def independent_rank(tables):
    require(set(tables) == set(ORDER), "No partial ranking")
    brakes = []
    lookup = []
    for group in ORDER:
        occurrences = tables[group]
        controls = [v["minimum"] for v in occurrences if v["code"] is None]
        active = {v["code"]: v for v in occurrences if v["code"] is not None}
        require(len(occurrences) == 256 and len(controls) == 13 and set(active) == set(range(243)),
                "Incomplete pose group")
        brakes.append(sorted(controls)[-1])
        lookup.append(active)
    sorted_pairs = []
    for code in range(243):
        four = [v[code] for v in lookup]
        margins = [v["minimum"] - brakes[p] for p, v in enumerate(four)]
        valid = sum(not v["vetoes"] for v in four)
        gains = [v["minimum"] for v in four]
        endpoint = min(v["final_gain"] for v in four)
        lead = valid == 4 and all(x > 1e-5 for x in gains+margins)
        score = (valid, min(gains), min(margins), endpoint, -code)
        item = dict(code=code, cells=[v["cell_id"] for v in four], admissible_cases=valid,
                    worst_minimum=min(gains), worst_margin=min(margins), worst_terminal=endpoint,
                    lead=lead, margins=margins)
        sorted_pairs.append((score, item))
    ranking = [v for _, v in sorted(sorted_pairs, reverse=True)]
    choices = [v["code"] for v in ranking if v["admissible_cases"] == 4]
    return dict(ranking=ranking, strongest_raw_brake=brakes, eligible=choices, repeat=choices[:3],
                leads=[v["code"] for v in ranking if v["lead"]], confirmed_gain=False, automatic_adoption=False,
                training_data_authority=False, physical_acceptance_authority=False, release_authority=False)


def reopen(evidence, name, sha, source, role, synthetic, core_path, status, route=None, *, repeat=False, pitch=False, duration=False, landing=False, confirmation=False, catch=False, rear=False):
    from creature_native import declaration, gates
    require(sum((repeat, pitch, duration, landing, confirmation, catch, rear)) <= 1, "Ambiguous movement family")
    if rear:
        from creature_rear_start import file
    elif catch:
        from creature_front_response import file
    elif confirmation:
        from creature_landing_repeat import file
    elif landing:
        from creature_pitch_landing import file
    elif duration:
        from creature_pitch_duration import file
    elif pitch:
        from creature_end_pitch import file
    elif repeat:
        from creature_tuck_repeat import file
    else:
        from creature_tuck_motion import file
    from run_creature_native import source_paths
    folder = evidence / name
    require(folder.resolve(strict=True) == folder and folder.parent == evidence
            and name.startswith("sdk2-"+Path(file(role)).stem.replace("_", "-")+"-"),
            "Prepared owner archive")
    data = (folder/"receipt.json").read_bytes()
    require(hashlib.sha256(data).hexdigest() == sha, "Prepared owner receipt changed")
    r = json.loads(data)
    path = HERE / file(role)
    c = declaration(path)
    require(r["source_commit"] == source and r["source_status"] == status and strict(r["contract"], c)
            and strict(c["ledger_scope"], r["ledger_scope"]) and r["ok"] and r["synthetic"] is synthetic
            and r["source_runtime_unchanged"] and r["zero_world_gate_passed"] and r["physical_started"] is not synthetic
            and r["physical_launch_requested"] is not synthetic and not r["physical_acceptance_authority"]
            and not r["training_data_authority"] and not r["release_authority"] and not r["equivalence_authority"],
            "Prepared owner stage or authority mismatch")
    require(synthetic or status == [], "Physical movement on dirty source")
    bindings = r["bindings"]
    require(c["core_sha256"] == digest(core_path) and str(core_path) in bindings["runtime"]
            and c["baseline_core_sha256"] in bindings["runtime"].values(), "Prepared runtime images")
    for relative, sha256 in bindings["source"].items():
        item = (ROOT / relative).resolve(strict=True)
        require(item.is_relative_to(ROOT) and digest(item) == sha256, "Prepared source changed")
    for item in source_paths(path, c):
        require(bindings["source"][item.relative_to(ROOT).as_posix()] == digest(item),
                "Unbound prepared input or source")
    for runtime, sha256 in bindings["runtime"].items():
        require(digest(Path(runtime)) == sha256, "Prepared runtime changed")
    archive = Archive(folder, r)
    require(len(archive.inventory) == len(r["artifacts"]), "Duplicate prepared archive path")
    pre = r["preflight"]
    crosscheck_schedule(c, pre["bindings"])
    n = len(c["cells"])
    gate = archive.document("gate-receipt.json")
    ticket = archive.document("declaration.json")
    expected = {k: t for k, _, t in gates(c)}
    require(gate["source_commit"] == ticket["source_commit"] == source and gate["ok"] is True
            and ticket["synthetic"] is synthetic and ticket["source_status"] == status
            and strict(ticket["contract"], c) and strict(ticket["bindings"], bindings)
            and gate["declaration_sha256"] == archive.inventory["declaration.json"]["sha256"]
            and r["safety_controls"] == gate["safety_controls"] == expected
            and strict(gate["preflight"], pre) and strict(archive.document("runtime-gate/stdout.log"), pre)
            and pre["ok"] and pre["world_build_count"] == pre["solver_steps"] == 0
            and pre["planned_gpu_worlds"] == n and len(pre["batches"]) == n//4,
            "Prepared safety gate or capacity mismatch")
    for k, total in expected.items():
        verify_tests(folder/(k+"-gate"), total)
    stages = [key+"-gate" for key in expected] + ["runtime-gate"]
    report = dict(archive_relative_path=name, receipt_sha256=sha, source_commit=source, role=role,
                  synthetic=synthetic, gate=archive.inventory["gate-receipt.json"],
                  declaration=archive.inventory["declaration.json"], suites=len(expected), tests=sum(expected.values()),
                  controls=expected, source_files=len(bindings["source"]), wall_s=r["wall_s"],
                  planned_worlds=n, files=len(archive.inventory), bytes=sum(v["bytes"] for v in r["artifacts"]))
    if synthetic:
        require(not (folder/"consumed.json").exists() and not (folder/"native").exists()
                and "worker" not in r and "audit" not in r, "Unexpected prepared native claim")
    else:
        stages += ["native", "reader"]
        worker, audit = r["worker"], r["audit"]
        claim = archive.document("consumed.json")
        require(claim["attempt_id"] == name and claim["source_commit"] == source
                and claim["gate_receipt_sha256"] == report["gate"]["sha256"]
                and claim["contract_sha256"] == digest(path)
                and strict(archive.document("native/worker-result.json"), worker)
                and strict(archive.document("independent-audit.json"), audit)
                and worker["ok"] and worker["constructed_gpu_worlds"] == n and worker["stepped_cpu_worlds"] == 0
                and worker["controller_rows"] == c["outer_steps"]*n and worker["native_rows"] == 5*c["outer_steps"]*n,
                "Prepared owner and replay mismatch")
        if role == "route":
            require(route is None and r["comparison_route_coverage"]["complete"] is True, "Unverified pilot")
        else:
            proof = r["comparison_route_prerequisite"]
            require(route == (proof["archive_relative_path"], proof["receipt_sha256"])
                    and proof["source_commit"] == source and proof["coverage_complete"]
                    and proof["route_worlds"] == (64 if rear else 40 if catch else 32 if pitch or duration or landing or confirmation else 16) and not proof["physical_acceptance_authority"],
                    "Prepared pilot prerequisite")
            report["route"] = proof
        report.update(claim=archive.inventory["consumed.json"], audit=archive.inventory["independent-audit.json"],
                      worker=archive.inventory["native/worker-result.json"])
    for stage in stages:
        validate_cleanup(archive.document(stage+"/cleanup.json"))
    for key in archive.inventory:
        if key not in archive.verified:
            for _ in archive.lines(key):
                pass
    require(len(archive.verified) == len(archive.inventory), "Unchecked prepared archive")
    return report, r, archive


def review(evidence, owners, source, core_path, synthetic=False, status=None, *, repeat=False, pitch=False, duration=False, landing=False, confirmation=False):
    from creature_tuck_outcomes import inspect_role
    require(sum((repeat, pitch, duration, landing, confirmation)) <= 1, "Ambiguous prepared review")
    if confirmation:
        from creature_landing_repeat import design, assess
        from check_creature_landing_repeat import independent_assessment, SEQUENCE
        sequence = list(SEQUENCE)
    elif landing:
        from creature_pitch_landing import design, assess
        from check_creature_pitch_landing import independent_assessment, SEQUENCE
        sequence = list(SEQUENCE)
    elif duration:
        from creature_pitch_duration import design, assess
        from check_creature_pitch_duration import independent_assessment
        sequence = ["route", "main"]
    elif pitch:
        from creature_end_pitch import design, assess
        from check_creature_end_pitch import independent_assessment
        sequence = ["route", "main"]
    elif repeat:
        from creature_tuck_repeat import design, assess
        from check_creature_tuck_repeat import independent_assessment
        sequence = ["route", "main"]
    else:
        from creature_tuck_motion import design
        from creature_tuck_outcomes import rank
        sequence = ["route", *ORDER]
    names = list(owners)
    require(names == sequence or (not synthetic and names == ["route"]),
            "Refuse partial prepared outcome")
    observed, reports, panels, bindings = {}, {}, {}, None
    core = bridge.LocomotionCore(core_path)
    for role, (name, sha) in owners.items():
        item, r, archive = reopen(evidence, name, sha, source, role, synthetic, core_path, status or [],
                                  tuple(owners["route"]) if role != "route" else None, repeat=repeat, pitch=pitch, duration=duration, landing=landing, confirmation=confirmation)
        if bindings is None:
            bindings = r["bindings"]
        require(bindings == r["bindings"], "Mixed prepared sources or runtimes")
        reports[role] = item
        if synthetic:
            continue
        result = inspect_role(evidence / name, r["contract"], r["audit"])
        item["coverage"] = result["coverage"]
        observed[role] = result["observations"]
        rows = confirm_rows(archive, r["contract"], r["preflight"]["bindings"], core, observed[role])
        if role == "route":
            require(strict(r["comparison_route_coverage"], result["coverage"]), "Prepared pilot coverage")
        else:
            panels[role] = rows
    decision = None
    if panels and landing:
        decision = assess({k: observed[k] for k in sequence[1:]})
        require(strict(decision, independent_assessment(panels)), "Pitch landing ranking disagrees")
    elif panels and (repeat or pitch or duration or confirmation):
        decision = assess(observed["main"])
        require(strict(decision, independent_assessment(panels["main"])), "Repeat outcome disagrees")
    elif panels:
        decision = rank({k: observed[k] for k in ORDER})
        require(strict(decision, independent_rank(panels)), "Prepared ranking differs")
    return dict(ok=True, source_commit=source, ledger_scope=design()["ledger_scope"],
                synthetic=synthetic, owners=reports, observations=observed, decision=decision,
                independent_agreement=True, world_build_count=0, solver_steps=0,
                physical_acceptance_authority=False, release_authority=False, training_data_authority=False,
                automatic_adoption=False, challenge_execution_authority=False, qualification_authority=False,
                model_trained=False, equivalence_authority=False)


def retained_review(*, repeat=False, pitch=False, duration=False, landing=False, confirmation=False):
    """The contained offline owner binds the exact input receipts and interpreter."""
    import os
    from creature_archive_location import archive_location
    programs = ["creature_tuck_motion.py", "creature_tuck_outcomes.py", "check_creature_tuck_motion.py"]
    require(sum((repeat, pitch, duration, landing, confirmation)) <= 1, "Ambiguous retained review")
    if repeat or pitch or duration or landing or confirmation:
        programs += ["creature_tuck_repeat.py", "check_creature_tuck_repeat.py"]
    if confirmation:
        from creature_landing_repeat import PLAN, PLAN_SHA
        programs += ["creature_end_pitch.py", "check_creature_end_pitch.py",
                     "creature_pitch_duration.py", "check_creature_pitch_duration.py",
                     "creature_pitch_landing.py", "check_creature_pitch_landing.py",
                     "creature_landing_repeat.py", "check_creature_landing_repeat.py"]
    elif landing:
        from creature_pitch_landing import PLAN, PLAN_SHA
        programs += ["creature_end_pitch.py", "check_creature_end_pitch.py",
                     "creature_pitch_duration.py", "check_creature_pitch_duration.py",
                     "creature_pitch_landing.py", "check_creature_pitch_landing.py"]
    elif duration:
        from creature_pitch_duration import PLAN, PLAN_SHA
        programs += ["creature_end_pitch.py", "check_creature_end_pitch.py",
                     "creature_pitch_duration.py", "check_creature_pitch_duration.py"]
    elif pitch:
        from creature_end_pitch import PLAN, PLAN_SHA
        programs += ["creature_end_pitch.py", "check_creature_end_pitch.py"]
    elif repeat:
        from creature_tuck_repeat import PLAN, PLAN_SHA
    else:
        from creature_tuck_motion import PLAN, PLAN_SHA
    evidence = archive_location(ROOT.parent / "SporeSpore_Evidence")
    folder = evidence/os.environ["LOCO_OFFLINE_ID"]
    require(folder.parent == evidence and folder.resolve(strict=True) == folder, "Prepared review storage")
    inv = json.loads((folder/"invocation.json").read_bytes())
    args = inv["additional_bindings"]
    require(digest(PLAN) == args["plan"] == PLAN_SHA and inv["ledger_scope"]["authority_mode"] == "archive_only"
            and args["programs"] == {k: digest(HERE/k) for k in programs},
            "Prepared review program drift")
    owners = args["owners"]
    require(all(inv["input_receipts"][name] == sha for name, sha in owners.values()), "Unbound owner inputs")
    result = review(evidence, owners, inv["source_commit"], Path(args["core"]), args["synthetic"], args["status"],
                    repeat=repeat, pitch=pitch, duration=duration, landing=landing, confirmation=confirmation)
    result["decision_scope"] = result["ledger_scope"]
    result["ledger_scope"] = inv["ledger_scope"]
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
