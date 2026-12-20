"""Verify CPU traces without constructing, loading or stepping a MuJoCo world."""

import collections
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from creature_batch import bridge, require
from audit_gpu_portable_search import validate_observation
from creature_native_model import expected_native_fields
import creature_control_points as study
import creature_point_permit as permit


def encode(v):
    return json.dumps(v, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def unique(rows):
    obj = dict(rows)
    require(len(obj) == len(rows), "Duplicate observation field")
    return obj


def read(path):
    x = json.loads(path.read_bytes(), object_pairs_hook=unique)
    encode(x)
    return x


def stream(path):
    require(0 < path.stat().st_size <= 2**28, "Missing or oversized trace")
    with path.open("rb") as source:
        for line in source:
            require(line.endswith(b"\n"), "Unterminated row")
            v = json.loads(line, object_pairs_hook=unique)
            encode(v)
            yield v


def array(v, shape):
    x = np.asarray(v)
    require(
        x.dtype.kind in "fiu" and x.shape == shape and np.isfinite(x).all(),
        "Invalid sample shape or number",
    )
    return x.astype(float, copy=False)


def equal(a, b):
    return encode(a) == encode(b)


def metadata(o, c, q):
    tree = ET.fromstring(c["model_xml"])
    spec = c["spec"]
    channels = [list(x) for x in zip(spec["ordered_actuators"], spec["ordered_joints"], strict=True)]
    require(
        o["channels"] == channels
        and len(channels) == 8
        and equal(q, o["initial"])
        and o["gravity"] == [0.0, 0.0, -9.8]
        and o["cone"] == 1
        and o["integrator"] == 3
        and o["timestep"] == 1.0 / 600.0,
        "CPU template settings",
    )
    model = o["model"]
    require(
        model["binding"] == c["binding"]
        and model["ordered_bodies"] == ["world"] + [x.attrib["name"] for x in tree.findall(".//body")]
        and model["ordered_geoms"] == spec["geom_names"]
        and model["body_rootid"] == [0] + [1] * 9
        and model["force_ranges"] == spec["force_ranges"]
        and model["force_stage"] == "completed_step_before_next_prepare"
        and model["observation_stage"] == "prepared_before_control",
        "Model or observation binding",
    )
    expected = expected_native_fields(c, actuator_dynamics=True)
    actual = model["native_fields"]
    require(actual.keys() == expected.keys(), "Incomplete solver arrays")
    for name, values in expected.items():
        a = np.asarray(values)
        v = np.asarray(actual[name])
        require(
            v.shape == a.shape and np.allclose(v, a, rtol=1e-12, atol=1e-12),
            "Actuation or geometry difference at " + name,
        )
    return model


def quat_vector(q, v):
    # Rotate the free joint's local moment to world axes with a scalar-first quaternion.
    a, b, c, d = q
    m = np.asarray(
        [
            [1 - 2 * (c * c + d * d), 2 * (b * c - a * d), 2 * (b * d + a * c)],
            [2 * (b * c + a * d), 1 - 2 * (b * b + d * d), 2 * (c * d - a * b)],
            [2 * (b * d - a * c), 2 * (c * d + a * b), 1 - 2 * (b * b + c * c)],
        ]
    )
    return m @ v


def cross(a, b):
    return np.array((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))


def wrench(row, feet):
    root = array(row["before_qpos"], (15,))
    com = array(row["center_of_mass"], (3,))
    constraint = array(row["constraint"], (row["nefc"],))
    load = array(row["qfrc_constraint"], (14,))
    contacts = row["contacts"]
    require(
        type(row["nefc"]) is int
        and 0 <= row["nefc"] <= 8192
        and len(contacts) == len(row["reactions"]) <= 256,
        "Constraint extent",
    )
    force = np.zeros(3)
    moment = np.zeros(3)
    parts = np.zeros((3, 3))
    touched = set()
    used = set()
    bearing = set()
    for i, (h, r) in enumerate(zip(contacts, row["reactions"], strict=True)):
        dim, addr = r["dim"], r["address"]
        geom = h["geom"]
        require(
            h["native_index"] == r["index"] == i
            and h["world"] == 0
            and len(geom) == 2
            and geom.count(0) == 1
            and all(type(v) is int and 0 <= v <= 9 for v in geom)
            and type(addr) is int
            and type(dim) is int
            and dim in (1, 3, 4, 6)
            and (addr == -1 or 0 <= addr <= len(constraint) - dim),
            "Invalid reaction binding",
        )
        frame = array(h["frame"], (9,)).reshape(3, 3)
        require(
            np.max(np.abs(frame @ frame.T - np.eye(3))) < 1e-10
            and math.isfinite(h["distance_m"])
            and np.min(array(r["friction"], (5,))) >= 0.0,
            "Ground contact",
        )
        w = array(r["wrench"], (6,))
        if addr >= 0:
            ids = set(range(addr, addr + dim))
            require(
                not ids.intersection(used)
                and np.array_equal(w[:dim], constraint[addr : addr + dim])
                and not w[dim:].any(),
                "Elliptic constraint mismatch",
            )
            used.update(ids)
        else:
            require(not w.any(), "Unsourced wrench")
        body = max(geom)
        touched.add(body)
        orient = 1 if geom[0] == 0 else -1
        f = (orient * frame.T) @ w[:3]
        t = (orient * frame.T) @ w[3:]
        if f[2] > 0.0:
            bearing.add(body)
        point = array(h["position_m"], (3,))
        force += f
        moment += cross(point - root[:3], f) + t
        parts[0 if body == 1 else 1 if body in feet else 2] += cross(point - com, f) + t
    reference = quat_vector(root[3:7], load[3:6])
    require(
        np.allclose(force, load[:3], rtol=1.0e-9, atol=1.0e-9)
        and np.allclose(moment, reference, rtol=1.0e-9, atol=1.0e-9),
        "External reactions do not account for free root load",
    )
    return touched, bearing, parts, force


def motor(row, targets, spec):
    a = array(row["ctrl"], (8,))
    gain = array(spec["velocity_gains"], (8,))
    ranges = array(spec["force_ranges"], (8, 2))
    require(
        equal(row["ctrl"], targets) and (gain > 0).all() and (ranges[:, 0] < ranges[:, 1]).all(),
        "Changed control or range",
    )
    v = array(row["before_qvel"], (14,))[6:]
    f = array(row["actuator_force_nm"], (8,))
    y = array(row["joint_force_nm"], (8,))
    expected = np.clip(gain * a - gain * v, ranges[:, 0], ranges[:, 1])
    sensors = array(row["sensors"], (16,))
    general = array(row["joint_generalized"], (14,))
    require(
        np.allclose(f, expected, rtol=1e-12, atol=1e-12)
        and (f >= ranges[:, 0]).all()
        and (f <= ranges[:, 1]).all()
        and np.array_equal(y, f)
        and np.array_equal(sensors[::2], f)
        and np.array_equal(sensors[1::2], y)
        and not general[:6].any()
        and np.array_equal(general[6:], y),
        "Velocity, actuator, sensor or joint force mismatch",
    )
    dq = np.subtract(row["qpos"][7:], row["before_qpos"][7:])
    sampled = y * dq
    return (
        float(sampled.sum()),
        float(sampled.clip(min=0.0).sum()),
        float(sampled.clip(max=0.0).sum()),
        int(((f == ranges[:, 0]) | (f == ranges[:, 1])).sum()),
    )


def solve(row, step, prior, targets, c, feet):
    q = row["qpos"]
    v = row["qvel"]
    require(
        row["stage"] == "completed_step_before_next_prepare"
        and type(row["step"]) is int
        and row["step"] == step
        and equal(row["before_qpos"], prior["qpos"])
        and equal(row["before_qvel"], prior["qvel"])
        and row["time_s"] == prior["time_s"] + 1.0 / 600.0
        and abs(row["time_s"] - step / 600.0) < 1.0e-10
        and len(row["warnings"]) == 7
        and not any(row["warnings"]),
        "Broken solver chain or warning",
    )
    require(abs(np.linalg.norm(array(q, (15,))[3:7]) - 1.0) <= 1.0e-10, "Quaternion length")
    array(v, (14,))
    actions = motor(row, targets, c["spec"])
    touched, bearing, mom, force = wrench(row, feet)
    up = 1.0 - 2.0 * (q[4] ** 2 + q[5] ** 2)
    height = q[2] / c["compiled"]["geometry"]["initial_torso_center_y_m"]
    rate = math.sqrt(sum(x * x for x in v[3:6]))
    js = c["compiled"]["morphology"]["morphology_spec"]["joints"]
    out = [
        i
        for i, (z, j) in enumerate(zip(q[7:], js, strict=True))
        if z < j["lower_limit_rad"] or z > j["upper_limit_rad"]
    ]
    valid = (
        not out and feet <= touched and 1 not in touched and up >= 0.95 and height >= 0.75 and rate <= 0.5
    )
    return dict(
        up=up,
        height=height,
        rate=rate,
        out=out,
        valid=valid,
        actions=actions,
        torque=mom,
        net=force,
        at_floor=touched,
        positive=bearing,
    )


def validate_control(row, index, prior, policy, model):
    command = row["command"]
    obs = row["native_observation"]
    c = policy.creature
    require(
        row["outer_step"] == index
        and obs["time_s"] == prior["time_s"]
        and equal(obs["qpos"], prior["qpos"])
        and equal(obs["qvel"], prior["qvel"]),
        "Observation stale",
    )
    for name, size in (("xpos", 3), ("xmat", 9), ("xipos", 3), ("subtree_com", 3), ("cvel", 6)):
        array(obs[name], (10, size))
    for name in ("xanchor", "xaxis"):
        array(obs[name], (9, 3))
    validate_observation(dict(command, outer_step=index, native_observation=obs), model, c["compiled"])
    request = dict(
        cell_id=policy.declaration["cell_id"],
        descriptor_sha256=c["binding"]["descriptor_sha256"],
        model_xml_sha256=c["binding"]["model_xml_sha256"],
        state=command["request"]["state"],
        stability=command["stability"],
        kinematics=command["kinematics"],
    )
    old = policy.controller.previous[:]
    out = policy.step(request, obs)
    require(
        equal(row, dict(out, outer_step=index, native_observation=obs))
        and equal(command["resolution"]["previous_canonical_velocities_rad_s"], old)
        and equal(command["native_targets"], policy.controller.previous),
        "Command replay or handoff",
    )
    return command["resolution"].get("response_search", {}).get("selection_reason")


def inventory(folder, claim, spec):
    key = spec["declaration"]["cell_id"]
    require(
        folder.name == key
        and {p.name for p in folder.iterdir()}
        == {
            "role.json",
            "model.xml",
            "creature.json",
            "world-claimed.json",
            "metadata.json",
            "control.jsonl",
            "solves.jsonl",
            "summary.json",
        },
        "World inventory",
    )
    require(
        all(
            p.is_file() and not p.is_symlink() and p.resolve().parent == folder.resolve()
            for p in folder.iterdir()
        ),
        "Unexpected world path",
    )
    require(equal(read(folder / "role.json"), spec), "Wrong trajectory or sign")
    require(
        read(folder / "world-claimed.json")
        == dict(
            cell=key,
            attempt_id=claim["attempt_id"],
            role_sha256=permit.sha(folder / "role.json"),
            claim=permit.sha(folder.parent.parent / "consumed.json"),
        ),
        "World claim",
    )


def replay(folder, core, claim, spec):
    inventory(folder, claim, spec)
    control = study.Policy(core, spec)
    try:
        return examine(folder, spec, control)
    finally:
        control.close()


def examine(folder, spec, policy):
    c = policy.creature
    q = study.initial(c, spec)
    require(
        equal(c, read(folder / "creature.json"))
        and (folder / "model.xml").read_bytes() == c["model_xml"].encode()
        and permit.sha(folder / "model.xml") == c["binding"]["model_xml_sha256"],
        "Unbound creature",
    )
    model = metadata(read(folder / "metadata.json"), c, q)
    sites = c["compiled"]["morphology"]["morphology_spec"]["contact_sites"]
    feet = {model["ordered_geoms"].index(s["body_id"] + "_geom") for s in sites}
    require(len(feet) == 4, "Expected four feet")
    prior = dict(qpos=q, qvel=[0.0] * 14, time_s=0.0)
    n = spec["decisions"]
    commands = stream(folder / "control.jsonl")
    history = stream(folder / "solves.jsonl")
    steps = 0
    peak = -1.0
    dwell = longest = crossings = 0
    net = positive = negative = 0.0
    reasons = collections.Counter()
    stages = {}
    first = {}
    boundaries = {}
    for k in range(n):
        cmd = next(commands)
        why = validate_control(cmd, k, prior, policy, model)
        reasons[why or "unselected"] += 1
        obs = cmd["native_observation"]
        vec = cmd["command"]["native_targets"]
        phase = cmd["command"]["resolution"]["phase"]
        skill = cmd["skill"]
        if why == "position_restoration":
            first.setdefault("withdrawal", k)
        if why == "upright_stance":
            first.setdefault("upright", k)
        if why == "model_nonconvergence":
            first.setdefault("nonconvergence", k)
        if obs["contacts"] and "whole_body_contacts" in cmd["command"]["request"]:
            first.setdefault("contact_feedback", k)
        if skill not in stages:
            stages[skill] = dict(
                at=k,
                solves=0,
                torso=0,
                feet=0,
                loaded=0,
                full_support=0,
                cap_samples=0,
                impulse=np.zeros(3),
                torso_distal_upper_moments=np.zeros((3, 3)),
                work_j=np.zeros(3),
            )
        a = stages[skill]
        for j in range(5):
            steps += 1
            row = next(history)
            if j == 0:
                require(
                    equal(obs["contacts"], row["contacts"])
                    and equal(obs["subtree_com"][1], row["center_of_mass"]),
                    "Prepared to completed contact join",
                )
            z = solve(row, steps, prior, vec, c, feet)
            prior = row
            up = z["up"]
            dwell = dwell + 1 if z["valid"] else 0
            longest = max(dwell, longest)
            if z["out"]:
                first.setdefault("crossing", dict(step=steps, joints=z["out"], phase=phase))
                crossings += 1
            if up > peak:
                peak = up
                first["peak"] = steps
            signed, pos, neg, sat = z["actions"]
            net += signed
            positive += pos
            negative += neg
            a["solves"] += 1
            a["cap_samples"] += sat
            a["torso"] += int(1 in z["at_floor"])
            a["feet"] += int(bool(feet & z["at_floor"]))
            a["loaded"] += int(bool(feet & z["positive"]))
            a["full_support"] += int(feet <= z["positive"])
            a["impulse"] += z["net"] / 600.0
            a["torso_distal_upper_moments"] += z["torque"] / 600.0
            a["work_j"] += [signed, pos, neg]
            if z["positive"]:
                first.setdefault("force", steps)
            if feet & z["positive"]:
                first.setdefault("foot_force", steps)
            if j == 0 and k == a["at"]:
                boundaries[skill] = dict(
                    outer_step=k,
                    first_solve=steps,
                    targets=vec,
                    force=row["joint_force_nm"],
                    up=up,
                    rate=z["rate"],
                    contacts=sorted(z["at_floor"]),
                    positive=sorted(z["positive"]),
                )
    require(next(commands, None) is next(history, None) is None, "Unexpected extra input")
    for a in stages.values():
        for key in ("impulse", "torso_distal_upper_moments", "work_j"):
            a[key] = a[key].tolist()
    require(sum(a["solves"] for a in stages.values()) == n * 5 == steps, "Incomplete CPU program")
    angle = lambda x: math.degrees(math.acos(max(-1.0, min(1.0, -x))))
    metrics = dict(
        terminal_upright_dwell_steps=dwell,
        longest_upright_dwell_steps=longest,
        joint_limit_violation_steps=crossings,
        final_up_dot=up,
        final_height_ratio=z["height"],
        final_angular_speed_rad_s=z["rate"],
    )
    work = dict(
        sampled_joint_actuator_work_j=net,
        sampled_positive_joint_actuator_work_j=positive,
        sampled_negative_joint_actuator_work_j=negative,
        sampled_work_intervals=steps,
    )
    result = dict(
        body=spec["body"],
        cell=folder.name,
        program=spec["program"],
        sign=spec["sign"],
        label=spec["label"],
        decisions=n,
        steps=steps,
        nonconvergence=reasons["model_nonconvergence"],
        crossings=crossings,
        peak=angle(peak),
        finish=angle(up),
        terminal=dwell,
        longest=longest,
        positive_j=positive,
        eligible=crossings == 0 and dwell >= 300,
    )
    saved = read(folder / "summary.json")
    wall = saved.pop("wall_s")
    require(
        math.isfinite(wall) and wall > 0 and equal(saved, dict(result=result, metrics=metrics, work=work)),
        "CPU grade did not reconstruct",
    )
    return result, dict(
        sha256=permit.sha(folder / "solves.jsonl"),
        control_sha256=permit.sha(folder / "control.jsonl"),
        model=permit.sha(folder / "model.xml"),
        initial=study.content_digest(q),
        first=first,
        reasons=dict(reasons),
        stages=stages,
        boundaries=boundaries,
        wall_s=wall,
        work=work,
    )


def earlier(first, key, step, left, right):
    if key not in first and not equal(left, right):
        first[key] = step


def repeats(root, report, details):
    prior = {}
    starts = {}
    pairs = []
    for outcome in report["reports"]:
        cell = outcome["cell"]
        now = details[cell]
        role = read(root / cell / "role.json")
        name = role["body"], role["sign"], role["start"]
        initial = now["model"], now["initial"]
        require(starts.setdefault(name, initial) == initial, "Program input or initial pose changed")
        if role["label"] not in study.ARMS:
            continue
        ident = name + (role["program"],)
        if ident not in prior:
            prior[ident] = outcome
            continue
        base = prior[ident]
        reference = base["cell"]
        require(
            read(root / reference / "role.json")["declaration"]["profile"]
            == role["declaration"]["profile"],
            "Reused program label or changed mapping",
        )
        first = {}
        a = root / reference
        b = root / cell
        if details[reference]["sha256"] != now["sha256"]:
            for x, y in zip(stream(a / "solves.jsonl"), stream(b / "solves.jsonl"), strict=True):
                for k in (
                    "qpos",
                    "qvel",
                    "ctrl",
                    "actuator_force_nm",
                    "joint_force_nm",
                    "contacts",
                    "reactions",
                ):
                    earlier(first, k, x["step"], x[k], y[k])
                earlier(first, "solves", x["step"], x, y)
        for x, y in zip(stream(a / "control.jsonl"), stream(b / "control.jsonl"), strict=True):
            k = x["outer_step"]
            earlier(first, "targets", k, x["command"]["native_targets"], y["command"]["native_targets"])
            earlier(
                first,
                "control",
                k,
                (x["skill"], x["command"]["resolution"]),
                (y["skill"], y["command"]["resolution"]),
            )
            earlier(first, "native_input", k, x["native_observation"], y["native_observation"])
        grade = lambda o: {k: v for k, v in o.items() if k not in ("cell", "label")}
        pairs.append(
            dict(
                reference=reference,
                repeat=cell,
                first=first,
                grade_equal=equal(grade(base), grade(outcome)),
                changed_eligibility=base["eligible"] != outcome["eligible"],
            )
        )
    return pairs


def coverage(roles, details):
    require(len(roles) == len(details) == 19, "Pilot route scope")
    seen = collections.Counter()
    for r in roles:
        d = details[r["cell"]]
        if r["label"] == "teacher":
            for stage, start, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)):
                require(
                    d["stages"][stage]["at"] == start
                    and d["stages"][stage]["solves"] == n
                    and d["boundaries"][stage]["first_solve"] == 5 * start + 1,
                    "Missing skill boundary",
                )
            seen[str(r["sign"])] += 1
            if "contact_feedback" in d["first"]:
                seen["feedback"] += 1
        elif r["label"] == "fixed":
            if r["cell"].endswith("_upper") and "withdrawal" in d["first"]:
                seen["withdrawal"] += 1
            if r["cell"].endswith("_upright") and "upright" in d["first"]:
                seen["upright"] += 1
        elif r["label"] in study.ANCHORS:
            seen[r["label"]] += 1
    require(
        all(seen[k] == 1 for k in (*study.ANCHORS, "withdrawal", "upright"))
        and seen["1"] == seen["-1"] == 6
        and seen["feedback"] > 0,
        "Route coverage absent",
    )
    return dict(complete=True, counts=dict(seen))


def analyze(root, claim, core):
    details = {}

    def reader(spec):
        folder = root / spec["declaration"]["cell_id"]
        result, evidence = replay(folder, core, claim, spec)
        require(folder.name not in details, "Repeated world identity")
        details[folder.name] = evidence
        return result

    report = study.schedule(study.records(), claim["route"], reader)
    require(equal(report, read(root / "worker.json")), "Schedule, selection or summary mismatch")
    allowed = set(details) | {"worker.json"}
    require(
        len(details) == claim["world_limit"]
        and {p.name for p in root.iterdir()} == allowed
        and all(not p.is_symlink() and p.resolve().parent == root for p in root.iterdir()),
        "Unexpected retained program",
    )
    pairs = repeats(root, report, details)
    if not claim["route"]:
        # Per body and sign: three common first-round samples and at least
        # two revisits between cycles. Altering a draw must fail readback.
        require(len(pairs) >= 40, "Missing repeated controls")
    else:
        require(len(pairs) >= 2, "Missing repeated route center")
    same = all(not point["first"] and point["grade_equal"] for point in pairs)
    roles = report["reports"]
    decision = None if claim["route"] else study.outcome(report, same)
    limits = coverage(roles, details) if claim["route"] else None
    if limits:
        require(same, "Pilot center repeat changed")
    return dict(
        ok=True,
        reader_worlds=0,
        reader_steps=0,
        cells=len(roles),
        controls=sum(x["decisions"] for x in roles),
        steps=sum(x["steps"] for x in roles),
        decisions=report,
        details=details,
        pairs=pairs,
        coverage=limits,
        comparison=decision,
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve(strict=True)
    identity = sys.argv[2]
    claim = permit.authorize(folder, identity, False)
    image = Path(sys.argv[3]).resolve(strict=True)
    require(permit.sha(image) == claim["core_sha256"], "Point replay binary mismatch")
    report = analyze(folder / "episodes", claim, bridge.LocomotionCore(image))
    dest = folder / "reader" / "result.json"
    with dest.open("xb") as out:
        out.write(encode(report) + b"\n")
