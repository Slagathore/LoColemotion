import math, struct
from xml.etree.ElementTree import fromstring
import json, hashlib
from pathlib import Path


def h(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def j(f):
    return json.loads(Path(f).read_bytes())


from creature_batch import CreatureController
from itertools import combinations
from creature_host_targets import deliver
import numpy as np

if not __debug__:
    raise RuntimeError("Assertions are mandatory in the feedback reader")


def identity(x):
    return json.dumps(x, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def decode(v):
    return struct.unpack("<f", v.to_bytes(4, "little"))[0]


def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


def double(x):
    return struct.pack("=d", x).hex()


def source_words(value):
    if type(value) is dict:
        assert "_f64le" not in value
        return {k: source_words(v) for k, v in value.items()}
    if type(value) is list:
        return [source_words(v) for v in value]
    if type(value) in (float, int):
        assert math.isfinite(value) and (type(value) is float or abs(value) < 2**53)
        return {"_f64le": struct.pack("<d", value).hex()}
    assert value is None or type(value) in (str, bool)
    return value


def words(x):
    return int.from_bytes(struct.pack("<f", x), "little")


def feedback_forces(packet):
    from fractions import Fraction

    step = Fraction(f32(1 / 120))
    pairs = []
    for item in packet["morphology"]["morphology_spec"]["actuators"]:
        maximum = item["maximum_impulse_nms"]
        assert type(maximum) is float and math.isfinite(maximum) and 1e-6 <= maximum <= 1e4
        ceiling = Fraction(maximum)
        old = words(float(ceiling / step))
        low, high = 0x00800000, old
        while low < high:
            test = (low + high + 1) // 2
            value = Fraction(decode(test)) * step
            if value <= ceiling and Fraction(f32(float(value))) <= ceiling:
                low = test
            else:
                high = test - 1
        assert old - low in (0, 1) and decode(low) > 0
        pairs.append([old, low])
    assert len(pairs) == 8
    return pairs


def survey(key, p, body, record, version, motor=None, *, signed=None):
    steps = p["decisions"]
    if signed is None:
        assert p["feedback_schema"] == "locolemotion_feedback_session_v3"
    else:
        assert p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"
        lean = p["schema_version"] in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                              "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                  "locolemotion_neutral_return_input_v1", "locolemotion_wave_tail_input_v1",
                                  "locolemotion_wave_ramp_input_v1")
        assert not lean or p["host"] == "rapier_parry"
        early = p["schema_version"] == "locolemotion_jolt_lean_input_v1"
        if early:
            from check_creature_jolt_lean_inputs import binding
            binding(p)
        stride = lean or early or p["schema_version"] == "locolemotion_stride_transfer_input_v1"
        assert ("continuation" in p) == stride
        durations = (1560, 2160) if p["schema_version"] in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1") else (
            (1200, 1440) if lean else (300, 1440) if early else (209, 1440) if stride else (145, 1440))
        assert identity(signed) == identity(p["envelope"]) and steps in durations
        assert signed["condition"] == 1 and signed["speed"] in (-.0045, .0045)
    if p["host"] == "rapier_parry":
        projection = feedback_forces(p) if signed is None else [
            [m["rapier_stock"], m["rapier_force"]] for m in signed["motors"]
        ]
        assert body["force_projection"] == projection

    def xyz(d):
        assert type(d) is dict and set(d) in (set("xyz"), set("xyzw"))
        return [d[c] for c in "xyz"]

    def mu(x):
        return [x[0], x[2], -x[1]]

    assert (
        body["cell_id"] == key
        and body["name"] == p["name"]
        and body["engine"] == p["host"]
        and body["worlds"] == 1
    )
    cpu, rap, gd = [p["host"] == k for k in ("mujoco", "rapier_parry", "godot_jolt")]
    failed = {}

    def hit(tag, ok, t, i=None):
        if not ok:
            failed.setdefault(tag, []).append([t, i])

    spec = p["morphology"]["morphology_spec"]
    joins = spec["joints"]
    motors = spec["actuators"]
    start = {"torso": [0, p["height"], 0]}
    for j in joins:
        start[j["child_body_id"]] = [
            v + a - b
            for v, a, b in zip(
                start[j["parent_body_id"]], xyz(j["anchor_parent_m"]), xyz(j["anchor_child_m"]), strict=True
            )
        ]
    assert len(start) == 9 and len(motors) == 8
    bounds = [(j["lower_limit_rad"], j["upper_limit_rad"]) for j in joins]
    assert [r["tick"] for r in body["samples"]] == list(range(steps + 1))
    assert body["native_steps"] == record["native_steps"] == steps * (5 if cpu else 1)
    stage = (
        "before_control_and_retained_through_step2"
        if cpu
        else "active_pairs_after_pipeline"
        if rap
        else "monitor_at_next_physics_callback"
    )
    assert body["contact_stage"] == record["contact_stage"] == stage
    series = []
    wt = []
    maximums = []
    loads = []
    deltas = []
    if cpu:
        assert body["dt"] == 1 / 600 and body["version"] == "3.11.0" and len(body["updates"]) == steps * 5
        hit("settings", body["gravity"] == [0.0, 0.0, -9.8] and body["integrator"] == 3, 0)
        source = p["xml"] if signed is None else signed["cpu_xml"]
        force = [float(a.get("forcerange").split()[1]) for a in fromstring(source).find("actuator")]
        gains = [10] * 8
        if signed is None:
            assert force == [m["maximum_impulse_nms"] / (5.0 / 600) for m in motors]
        else:
            assert force == [m["cpu_force"] for m in signed["motors"]]
            assert body["cpu_xml_sha256"] == hashlib.sha256(source.encode()).hexdigest()
            gains = [7.5,7.5,10.,10.]*2
            actual = body["parsed_actuators"]
            assert actual["forcerange"] == [[-z,z] for z in force]
            assert actual["gainprm"] == [[k]+9*[0] for k in gains]
            assert actual["biasprm"] == [[0,0,-k]+7*[0] for k in gains]
            assert actual["gear"] == [[1]+5*[0]]*8 and actual["trnid"] == [[i,-1] for i in range(1,9)]
            assert actual["forcelimited"] == [True]*8 and actual["ctrllimited"] == [False]*8
            assert actual["gaintype"] == actual["dyntype"] == actual["trntype"] == [0]*8
            assert actual["biastype"] == [1]*8
        hit(
            "motor_configuration",
            body["gain"] == gains
            and body["forcelimited"] == [True] * 8
            and body["ctrllimited"] == [False] * 8
            and body["ranges"] == [[-x, x] for x in force]
            and list(map(tuple, body["joint_ranges"])) == bounds,
            0,
        )
        last = None
        expected = 0.0
        for k, u in enumerate(body["updates"]):
            expected += 1 / 600
            assert (
                u["step"] == k + 1
                and not any(u["warnings"])
                and u["time_s"] == expected
                and u["ncon"] == len(u["contacts"])
            )
            if k % 5 == 0:
                sample = body["samples"][k // 5]
                for z in ("qpos", "qvel", "contacts"):
                    assert sample[z] == (u["before_" + z] if z != "contacts" else u[z])
            if last:
                for z in ("qpos", "qvel"):
                    assert u["before_" + z] == last[z]
            if k % 5 == 4:
                assert all(body["samples"][(k + 1) // 5][z] == u[z] for z in ("qpos", "qvel"))
            last = u
            hit("control", list(map(double, u["ctrl"])) == list(map(double, p["targets"][k // 5])), k + 1)
            for i, q in enumerate(u["qpos"][7:]):
                x = u["sensors"][2 * i]
                assert x == u["sensors"][2 * i + 1] == u["actuator_force_nm"][i] == u["generalized"][i + 6]
                loads.append(abs(x) / force[i])
                hit("force", abs(x) <= force[i], k + 1, i)
                hit("angle", bounds[i][0] <= q <= bounds[i][1], k + 1, i)
    if rap:
        hit(
            "settings",
            body["clock_bits"] == words(1 / 120)
            and body["iterations"] == 16
            and [f32(x) for x in body["gravity"]] == [0, f32(-9.8), 0],
            0,
        )
    if gd:
        assert body["version"] == version and body["backend"]
        hit("settings", body["gravity"] == 9.8, 0)
    for t, row in enumerate(body["samples"]):
        poses = {}
        requested = None
        landed = set()
        if cpu:
            assert (
                not any(row["warnings"])
                and row["time_s"] == (body["updates"][t * 5 - 1]["time_s"] if t else 0.0)
                and row["ncon"] == len(row["contacts"])
            )
            for j in row["contacts"]:
                if 0 in j["geom"]:
                    landed.add(body["bodies"][max(j["geom"])])
            for z in row["segments"]:
                q = z["q"]
                poses[z["id"]] = [mu(z["p"]), [q[1], q[3], -q[2], q[0]], mu(z["v"]), mu(z["w"])]
            angles = row["qpos"][7:]
            rates = row["qvel"][6:]
            if t < steps:
                requested = body["updates"][5 * t]["ctrl"]
        elif rap:
            w = row["snapshot"]
            assert row["state"]["semantic_step"] == t and len(row["motors"]) == 8
            landed = {g["body_id"] for g in w["ordered_body_ground_contacts"] if g["present"]}
            for z in w["ordered_bodies"]:
                q = z["orientation_xyzw"]
                poses[z["body_id"]] = [
                    xyz(z["position_m"]),
                    xyz(q) + [q["w"]],
                    xyz(z["linear_velocity_m_s"]),
                    xyz(z["angular_velocity_rad_s"]),
                ]
            reading = row["state"]["ordered_joint_observations"]
            assert [v["joint_id"] for v in reading] == [j["joint_id"] for j in joins]
            angles = [j["position_rad"] for j in reading]
            rates = [j["velocity_rad_s"] for j in reading]
            for i, y in enumerate(row["motors"]):
                lim = motors[i]["maximum_impulse_nms"]
                if signed is not None:
                    lim *= .75 if i in (0,1,4,5) else 1.
                    assert row["damping_words"] == [0x41200000]*8
                    assert lim == signed["motors"][i]["desired_impulse"]
                assert y["id"] == motors[i]["actuator_id"]
                f = decode(projection[i][1])
                assert f * f32(1 / 120) <= lim and f32(f * f32(1 / 120)) <= lim
                budget = f32(f * f32(1 / 120)) / 16
                hit(
                    "motor_configuration",
                    decode(y["force_bits"]) == f and f32(y["small_step_limit"]) == budget,
                    t,
                    i,
                )
                hit("control", y["bits"] == (p["target_bits"][t - 1][i] if t else 0), t, i)
                if t:
                    amount = abs(y["impulse"])
                    loads.append(amount / budget)
                    hit("motor_impulse", amount <= budget, t, i)
                    hit("authored_share", amount <= lim / 16, t, i)
            if t:
                hit(
                    "solver_application",
                    body["updates"][t - 1] == dict(applications=8, impulse_violations=0),
                    t,
                )
            if t < steps:
                requested = [decode(z["bits"]) for z in body["samples"][t + 1]["motors"]]
        else:
            assert row["frame"] == t + body["samples"][0]["frame"] and abs(row["delta"] - 1 / 120) <= 1e-10
            for z in row["segments"]:
                assert 0 <= z["count"] < 64
                if z["ground"]:
                    landed.add(z["id"])
                poses[z["id"]] = [z[k] for k in ("p", "q", "v", "w")]
            angles = [z["angle"] for z in row["hinges"]]
            rates = [z["rate"] for z in row["hinges"]]
            for i, y in enumerate(row["hinges"]):
                assert y["id"] == joins[i]["joint_id"]
                amount = decode(y["cap"])
                lo, hi = y["limits"]
                a, b = bounds[i]

                def inward(v, lower):
                    near = [decode(words(v) + n) for n in (-1, 0, 1)] if v != 0 else [0.0]
                    return min(x for x in near if x >= v) if lower else max(x for x in near if x <= v)

                ceiling = motors[i]["maximum_impulse_nms"]
                if signed is not None:
                    ceiling *= .75 if i in (0,1,4,5) else 1.
                    assert y["cap"] == signed["motors"][i]["jolt_impulse"]
                hit(
                    "motor_configuration",
                    y["enabled"]
                    and y["cap"] == p["godot_caps"][i]
                    and 0 < amount <= ceiling
                    and f32(f32(amount / (1 / 120)) * f32(1 / 120)) <= ceiling
                    and lo == inward(-b, True)
                    and hi == inward(-a, False),
                    t,
                    i,
                )
                hit("control", y["velocity"] == (p["target_bits"][t - 1][i] if t else 0), t, i)
            if t < steps:
                requested = [-decode(z["velocity"]) for z in body["samples"][t + 1]["hinges"]]
        assert set(poses) == set(start) and landed <= set(poses) and len(angles) == len(rates) == 8
        for n, (p0, q0, v0, w0) in poses.items():
            if q0[3] < 0:
                q0 = [-x for x in q0]
            assert abs(math.fsum(x * x for x in q0) - 1) < 1e-4
            if n == "torso":
                height = p0[1]
                orientation = q0
            tol = 1e-12 if cpu else 1e-6
            if t == 0:
                for tag, a, b in zip(
                    ("p", "q", "v", "w"),
                    (p0, q0, v0, w0),
                    (start[n], [0, 0, 0, 1], [0, 0, -0.001 if signed is None else -signed["speed"]], [0] * 3),
                    strict=True,
                ):
                    error = max(abs(x - y) for x, y in zip(a, b, strict=True))
                    wt.append(error)
                    hit("initial_" + tag, error <= tol, t, n)
        for i, (j, (lo, hi)) in enumerate(zip(angles, bounds, strict=True)):
            hit("boundary_angle", lo <= j <= hi, t, i)
            deltas.append(min(j - lo, hi - j))
        if t:
            maximums.append(max(abs(j - q) for j, q in zip(angles, series[0]["angle"], strict=True)))
        series.append(
            dict(
                poses=poses,
                height=height,
                orientation=orientation,
                angle=angles,
                rate=rates,
                command=requested,
                ground=sorted(landed),
            )
        )
    hit("initial_joints", max(map(abs, series[0]["angle"] + series[0]["rate"])) <= tol, 0)
    hit("no_joint_response", any(maximums), steps)
    assert {k: sorted(v) for k, v in record["failed"].items()} == {k: sorted(v) for k, v in failed.items()}
    assert record["eligible"] is (not failed) and record["initial_max_component_error"] == max(wt)
    assert record["max_boundary_joint_change_rad"] == max(maximums) and record[
        "min_boundary_joint_margin_rad"
    ] == min(deltas)
    if motor is not None:
        assert gd and p["jolt_meter"] == "motor_v2" and not loads
        assert record["load"]["observed"] == motor["observed"] == steps*8
        assert record["load"]["peak_fraction"] == max(v["peak_fraction"] for v in motor["motors"])
    else:
        assert "jolt_meter" not in p
        assert record["load"]["observed"] == len(loads) == steps * (40 if cpu else 0 if gd else 8)
        assert record["load"]["peak_fraction"] == max(loads, default=None)
    assert record["first_motion_tick"] == next((i + 1 for i, q in enumerate(maximums) if q), None)
    assert record["first_ground_tick"] == next((i for i, x in enumerate(series) if x["ground"]), None)
    return series, failed


def arr(mapping):
    assert set(mapping) == set("xyz")
    return np.array([mapping[k] for k in "xyz"], dtype=float)


def orientation(q):
    return np.array([q[x] for x in "xyzw"])


def close(a, b, t=2e-6):
    assert len(a) == len(b)
    assert all(math.isclose(x, y, rel_tol=t, abs_tol=t) for x, y in zip(a, b, strict=True)), (a, b)


def point_history(body, foot, record, step):
    assert set(record) == {"controller", "contact", "callback_count", "samples", "point_ids"}
    assert type(body) is str and body and body == foot["id"] and type(foot["count"]) is int
    assert type(record["callback_count"]) is type(step) is int and record["callback_count"] == step >= 0
    points = record["samples"]
    assert type(points) is list and 0 <= len(points) == foot["count"] < 64
    names = []
    for p in points:
        assert sorted(p) == ["floor", "local", "n", "p", "v"]
        for name in ("local", "floor"):
            assert type(p[name]) is int and not p[name]
        for vector in (p["p"], p["n"], p["v"]):
            assert type(vector) is list and len(vector) == 3
            assert all(type(t) in (int, float) and math.isfinite(t) for t in vector)
        names.append("{}_local_shape_{}_floor_shape_{}".format(body, p["local"], p["floor"]))
    identifiers = record["controller"]["provenance"]
    assert identifiers["adapter_id"] == "godot_jolt_gdextension" and identifiers["quality"] == "qualified_bearing"
    assert identifiers["aggregation_rule_id"] == "semantic_floor_bearing"
    assert record["point_ids"] == sorted(names)
    assert sorted(set(names)) == identifiers["engine_contact_ids"] == record["contact"]["engine_contact_ids"]


def observed(p, view, snap, command, step):
    host = p["host"]
    m = p["morphology"]
    spec = m["morphology_spec"]
    by_site = {s["contact_site_id"]: s for s in spec["contact_sites"]}
    names = m["ordered_contact_site_ids"]
    assert set(by_site) == set(names) and len(names) == 4
    if host == "godot_jolt":
        assert len(snap["feedback"]) == 4
        for key, row in zip(names, snap["feedback"], strict=True):
            body = by_site[key]["body_id"]
            (foot,) = [z for z in snap["segments"] if z["id"] == body]
            presence = body in view["ground"]
            c = row["controller"]
            b = row["contact"]
            point_history(body, foot, row, step)
            pts = row["samples"]
            assert c["contact_site_id"] == b["contact_site_id"] == key and c["normal_load_n"] is None
            assert c["presence"] is c["bears_support"] is b["presence"] is b["bears_support"] is presence
            assert foot["count"] == len(pts) < 64 and bool(pts) == presence
            assert row["callback_count"] >= int(step > 0) and foot["ground"] is presence
            assert (
                c["provenance"]["engine_contact_ids"] == b["engine_contact_ids"]
                and bool(b["engine_contact_ids"]) == presence
            )
            if presence:
                assert all(z["local"] == z["floor"] == 0 for z in pts)

                def mean(k):
                    return np.sum([x[k] for x in pts], axis=0) / len(pts)

                norm = mean("n")
                assert norm[1] > 0
                close(arr(b["point_world_m"]), mean("p"), 5e-6)
                close(arr(b["normal_world_unit"]), norm / math.hypot(*norm), 5e-6)
                close(arr(b["surface_relative_velocity_world_m_s"]), mean("v"), 5e-6)
            else:
                assert all(
                    b[k] is None
                    for k in ("point_world_m", "normal_world_unit", "surface_relative_velocity_world_m_s")
                )
        if command is None:
            return
        state = command["request"]["state"]
        stability = command["stability"]
        kin = command["kinematics"]
        assert identity([row["controller"] for row in snap["feedback"]]) == identity(
            state["ordered_contact_observations"]
        )
        assert identity([row["contact"] for row in snap["feedback"]]) == identity(
            stability["ordered_support_contacts"]
        )
        assert state["previous_applied_actuation"] is None and state["sample_time_s"] == step * (1 / 120)
        close(arr(state["task_frame"]["origin_world_m"]), [0, f32(p["height"]), 0])
    else:
        state, stability, kin = [snap[k] for k in ("state", "stability", "kinematics")]
        if command is not None:
            assert identity([state, stability, kin]) == identity(
                [command["request"]["state"], command["stability"], command["kinematics"]]
            )
    assert state["semantic_step"] == stability["semantic_step"] == step
    assert state["adapter_capability_sha256"] == stability["adapter_capability_sha256"]
    assert [j["joint_id"] for j in state["ordered_joint_observations"]] == m["ordered_joint_ids"]
    assert [j["position_rad"] for j in state["ordered_joint_observations"]] == view["angle"]
    assert [j["velocity_rad_s"] for j in state["ordered_joint_observations"]] == view["rate"]
    poses = view["poses"]
    seen = set()
    for item in stability["ordered_body_states"]:
        name = item["body_id"]
        assert name not in seen
        seen.add(name)
        pos, q, v, w = poses[name]
        point = item["pose_world"]
        twist = item["twist_world"]
        close(arr(point["position_m"]), pos)
        raw = orientation(point["orientation_xyzw"])
        close(raw if np.dot(q, raw) > 0 else -raw, q)
        close(arr(twist["linear_velocity_m_s"]), v)
        close(arr(twist["angular_velocity_rad_s"]), w)
        if name == "torso":
            assert state["base_pose_world"] == point and state["base_twist_world"] == twist
    assert seen == set(poses)

    def transform(body, local, vector=False):
        pos, q, _, _ = poses[body]
        axis = np.array(q) / math.hypot(*q)
        x, y, z, w = axis
        a = arr(local)
        # Quaternion vector action, independent of the producer's orientation matrix.
        uv = np.cross(axis[:3], a)
        rotated = a + 2 * (w * uv + np.cross(axis[:3], uv))
        return rotated if vector else rotated + pos

    endpoints = {}
    for key, s, a in zip(
        names, stability["ordered_support_contacts"], state["ordered_contact_observations"], strict=True
    ):
        site = by_site[key]
        body = site["body_id"]
        standing = body in view["ground"]
        assert s["contact_site_id"] == a["contact_site_id"] == key
        assert (
            s["presence"] is a["presence"] is standing
            and s["bears_support"] is a["bears_support"] is standing
        )
        if standing:
            endpoints[key] = arr(s["point_world_m"])
        else:
            assert s["point_world_m"] is None
            endpoints[key] = transform(body, site["local_center_m"])
    for row, joint, motor in zip(kin, spec["joints"], spec["actuators"], strict=True):
        (site,) = [
            w["ordered_contact_site_ids"][0]
            for w in spec["limbs"]
            if joint["joint_id"] in w["ordered_joint_ids"]
        ]
        assert row["actuator_id"] == motor["actuator_id"] and row["contact_site_id"] == site
        close(arr(row["endpoint_world_m"]), endpoints[site], 5e-6)
        parent = joint["parent_body_id"]
        anchor = transform(parent, joint["anchor_parent_m"])
        close(arr(row["joint_anchor_world_m"]), anchor)
        close(arr(row["joint_axis_world_unit"]), transform(parent, joint["axis_parent_unit"], True))
    return state, stability, kin


def read_names(names, read, steps, host):
    assert type(steps) is int and steps in range(1, 10000)
    assert host in {"godot_jolt", "rapier_parry", "mujoco"}
    assert len(names) == len(set(names)) and not any(
        s.casefold().endswith(".writing") or s.casefold() == "abort.txt" for s in names
    )
    remaining = set(names) - {
        "control.jsonl", "world-claimed.txt", "leaf.json", "stdout.log", "stderr.log", "contained.permit", "cleanup.json"
    }
    if host == "mujoco":
        remaining.discard("samples.jsonl")
    notes = {}
    for prefix, total in (("ask", steps + 1), ("reply", steps)):
        for k in range(total):
            stem = "%s_%04d" % (prefix, k)
            base = stem + ".json"
            side = stem + ".access.json"
            assert base in remaining
            remaining.remove(base)
            if side not in remaining:
                continue
            remaining.remove(side)
            raw = read(side)
            failures = json.loads(raw)["failures"]
            assert isinstance(failures, list) and len(failures) in range(1, 7)
            assert raw == identity(dict(failures=failures, file=base)) + b"\n"
            for position, entry in enumerate(failures):
                assert type(entry) is dict and identity(entry["attempt"]) == identity(position)
                if prefix == "reply" and host != "mujoco":
                    if host == "rapier_parry":
                        assert identity(entry) in [identity(dict(attempt=position, os_error=i)) for i in (5, 32, 33)]
                    else:
                        for_godot = ("open_refused", "file_in_use", "file_no_permission")
                        assert identity(entry) in [identity(dict(attempt=position, open_error=x)) for x in for_godot]
                    continue
                assert sorted(entry) == ["attempt", "errno", "winerror"]
                code = entry["winerror"]
                assert type(entry["errno"]) is int
                assert (code is None and entry["errno"] == 13) or (type(code) is int and code in [5, 32, 33])
            notes[base] = len(failures)
    assert not remaining
    return notes


def delivery_clock(record, t, request, response, speeds, last):
    assert sorted(record) == ["delivery"]
    info = record["delivery"]
    assert sorted(info) == ["after", "applied_f64le", "before", "reply_sha256", "request_sha256", "started", "tick"]
    assert type(info["tick"]) is int and info["tick"] == t
    assert (info["request_sha256"], info["reply_sha256"]) == (request, response)
    assert len(speeds) == 8 and info["applied_f64le"] == "".join(struct.pack("<d", x).hex() for x in speeds)
    clock = [info[name] for name in ("started", "before", "after")]
    assert all(type(x) is float and math.isfinite(x) and x >= 0.0 for x in clock)
    assert min(clock) >= last and clock == sorted(clock) and max(clock) < clock[0] + 30
    return clock[-1]


def messages(where, p, metadata):
    n = p["decisions"]
    read_names([f.name for f in where.iterdir()], lambda k: (where / k).read_bytes(), n, p["host"])
    samples = []
    stamps = []
    targets = []
    native = []
    updates = []
    for t in range(n + 1):
        file = where / f"ask_{t:04d}.json"
        x = j(file)
        assert (
            set(x) == {"attempt", "cell_id", "snapshot"}
            and x["cell_id"] == p["cell_id"]
            and x["attempt"] == p["attempt_id"]
        )
        sample = x["snapshot"]
        assert type(sample["tick"]) is int and sample["tick"] == t
        expected = h(where / f"reply_{t-1:04d}.json") if t else ""
        assert sample["consumed_reply_sha256"] == expected
        samples.append(sample)
        stamps.append(h(file))
        if t < n:
            encoded = j(where / f"reply_{t:04d}.json")

            def real(v):
                return (
                    struct.unpack("<d", bytes.fromhex(v["_f64le"]))[0] if p["host"] == "godot_jolt" else v
                )

            commands = list(map(real, encoded["targets"]))
            assert len(commands) == 8 and all(
                type(v) in (int, float) and math.isfinite(v) for v in commands
            )
            targets.append(commands)
            native.append(list(map(words, commands)))
    full = dict(p, targets=targets, target_bits=native)
    if p["host"] == "mujoco":
        with (where / "samples.jsonl").open("rb") as file:
            last = 0.0
            for t, s in enumerate(samples):
                assert next(file) == identity(dict(snapshot=s)) + b"\n"
                if t < n:
                    raw = next(file)
                    witness = json.loads(raw)
                    assert raw == identity(witness) + b"\n"
                    last = delivery_clock(
                        witness, t, stamps[t], samples[t+1]["consumed_reply_sha256"], targets[t], last
                    )
                    for _ in range(5):
                        row = json.loads(next(file))
                        assert list(row) == ["update"]
                        updates.append(row["update"])
            assert file.read() == b""
    elif p["host"] == "rapier_parry":
        updates = [r["previous_update"] for r in samples[1:]]
        assert samples[0]["previous_update"] is None
    return dict(metadata, samples=samples, updates=updates), full, stamps


def replay(p, where, core, profile, views, stamps, raw):
    controls = p["decisions"]
    arm = p["arm"]
    gd = p["host"] == "godot_jolt"
    with (where / "control.jsonl").open("rb") as file:
        if p["feedback_schema"] == "locolemotion_signed_feedback_session_v1":
            from creature_amplitude_repeat import Cell
            assert p["seed"] == 1062259 and identity(profile) == identity(p["assignment"]["profile"])
            if p["schema_version"] in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                              "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                  "locolemotion_neutral_return_input_v1", "locolemotion_wave_tail_input_v1",
                                  "locolemotion_wave_ramp_input_v1"):
                if p["schema_version"] == "locolemotion_wave_ramp_input_v1":
                    from check_creature_wave_ramp_inputs import binding, Cell as Continuing
                    from check_creature_wave_ramp_replay import annotate as wave_history, reenact as replay_return
                    wave_history(views, raw["samples"], controls, p)
                elif p["schema_version"] == "locolemotion_wave_tail_input_v1":
                    from check_creature_wave_tail_inputs import binding, Cell as Continuing
                    from check_creature_wave_tail_replay import annotate as wave_history, reenact as replay_return
                    wave_history(views, raw["samples"], controls, p)
                elif p["schema_version"] == "locolemotion_neutral_return_input_v1":
                    from check_creature_neutral_return_inputs import binding, Cell as Continuing
                    from check_creature_neutral_return_replay import annotate as neutral_history, reenact as replay_return
                    neutral_history(views, raw["samples"], controls, p)
                elif p["schema_version"] == "locolemotion_reach_return_input_v1":
                    from check_creature_reach_return_inputs import binding, Cell as Continuing
                    from check_creature_plant_return_replay import annotate as contact_history, reenact as replay_return
                    contact_history(views, raw["samples"], controls, p)
                elif p["schema_version"] == "locolemotion_plant_return_input_v1":
                    from check_creature_plant_return_inputs import binding, Cell as Continuing
                    from check_creature_plant_return_replay import annotate as contact_history, reenact as replay_return
                    contact_history(views, raw["samples"], controls, p)
                elif p["schema_version"] == "locolemotion_timed_return_input_v1":
                    from check_creature_timed_return_inputs import binding, Cell as Continuing
                    from check_creature_timed_return_replay import annotate, reenact as replay_return
                else:
                    from check_creature_lean_return_inputs import binding, Cell as Continuing
                    from check_creature_lean_return_replay import annotate, reenact as replay_return
                if p["schema_version"] not in ("locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                  "locolemotion_neutral_return_input_v1", "locolemotion_wave_tail_input_v1",
                                  "locolemotion_wave_ramp_input_v1"):
                    annotate(views, raw["samples"], controls)
                controller = Continuing(core, binding(p), seed=1062259)
            elif p["schema_version"] == "locolemotion_jolt_lean_input_v1":
                from check_creature_jolt_lean_replay import annotate as early_trace, reenact as early_replay
                controller = early_trace(p, raw["samples"], views, core)
            elif p["schema_version"] == "locolemotion_stride_transfer_input_v1":
                from check_creature_stride_transfer_inputs import binding, Cell as Continuing
                controller = Continuing(core, binding(p), seed=1062259)
            else:
                controller = Cell(core, p["assignment"], seed=1062259)
        else:
            controller = CreatureController(
                core, dict(cell_id=p["cell_id"], descriptor=p["descriptor"], profile=profile), seed=1061250
            )
        try:
            assert (
                controller.creature["compiled"]["morphology"] == p["morphology"]
                and controller.creature["model_xml"] == p["xml"]
            )
            signs = -1.0 if gd else 1.0
            path = "provider_absent" if arm == "baseline" else "none"
            fallback = []
            first = None
            for k, (r, s) in enumerate(zip(views, raw["samples"], strict=True)):
                if k == controls:
                    observed(p, r, s, None, k)
                    assert file.read() == b""
                    break
                line = next(file)
                event = json.loads(line)
                state, stability, kin = observed(p, r, s, event["command"], k)
                if p.get("schema_version") in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                              "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                  "locolemotion_neutral_return_input_v1", "locolemotion_wave_tail_input_v1",
                                  "locolemotion_wave_ramp_input_v1"):
                    replay_return(p, controller, event, k, state, stability, kin, r, core)
                elif p.get("schema_version") == "locolemotion_jolt_lean_input_v1":
                    early_replay(controller, event, k, state, stability, kin, r)
                elif p.get("schema_version") == "locolemotion_stride_transfer_input_v1":
                    from check_creature_stride_transfer_replay import reenact
                    reenact(p, controller, event, k, state, stability, kin, r, core)
                x = controller.step(
                    dict(
                        cell_id=controller.cell_id,
                        descriptor_sha256=p["descriptor_sha256"],
                        model_xml_sha256=controller.binding["model_xml_sha256"],
                        state=state,
                        stability=stability,
                        kinematics=kin,
                    )
                )
                act = deliver(core, x["resolution_request"], p["host"])
                assert identity(x["resolution"]) == identity(act["resolution"])
                resolved = x["resolution"]
                reason = resolved["fallback_reason"]
                assert reason in (path, "safe_no_actuation") and resolved["adaptation_applied"] is (
                    reason == "none"
                )
                assert resolved["safe_no_actuation"] is (reason == "safe_no_actuation")
                fallback.append(reason)
                ordered = resolved["ordered_commands"]
                assert [j["actuator_id"] for j in ordered] == p["morphology"]["ordered_actuator_ids"]
                series = []
                for j, entry in enumerate(ordered):
                    origin = entry["baseline_canonical_target_velocity_rad_s"]
                    cap = entry["maximum_target_speed_rad_s"]
                    delta = entry["applied_correction_rad_s"]
                    if delta and first is None:
                        first = k
                    value = min(cap, max(-cap, origin + delta)) if reason == "none" else origin
                    assert (
                        double(value)
                        == double(entry["final_canonical_target_velocity_rad_s"])
                        == double(x["native_targets"][j])
                    )
                    series.append(value)
                cmd = [u * signs for u in series]
                live = [v["maximum_target_speed_rad_s"] for v in ordered]
                mapped = act["baseline_mapping"]["ordered_commands"]
                limits = [v["maximum_host_target_speed_rad_s"] for v in mapped]
                assert act["baseline_mapping"]["semantic_step"] == k
                assert all(v["valid_through_step"] == k for v in ordered + mapped)
                assert [v["actuator_id"] for v in mapped] == p["morphology"]["ordered_actuator_ids"]
                envelope = dict(step=k, ids=p["morphology"]["ordered_actuator_ids"], resolved=live, mapped=limits)
                for speed, a, b, actuator in zip(
                    cmd, live, limits, p["morphology"]["morphology_spec"]["actuators"], strict=True
                ):
                    assert 0 < a == b <= actuator["maximum_target_speed_rad_s"] <= 3.5
                    assert abs(speed) <= b
                reply = dict(
                    limits=envelope,
                    cell_id=p["cell_id"],
                    attempt=p["attempt_id"],
                    engine=p["host"],
                    tick=k,
                    sha256=stamps[k],
                    canonical=series,
                    targets=cmd,
                    words=list(map(words, cmd)),
                )
                assert identity(act["targets"]) == identity(cmd) == identity(p["targets"][k])
                assert identity(dict(command=x, delivery=act, reply=reply)) + b"\n" == line
                assert (where / f"reply_{k:04d}.json").read_bytes() == identity(
                    source_words(reply) if gd else reply
                )
                for field, key in (
                    ("baseline", "baseline_canonical_target_velocity_rad_s"),
                    ("proposal", "proposed_correction_rad_s"),
                    ("applied", "applied_correction_rad_s"),
                ):
                    r[field] = [double(y[key]) for y in ordered]
                r["canonical"] = list(map(double, series))
                r["delivered"] = list(map(double, r["command"]))
                r["host_words"] = reply["words"]
            assert len(fallback) == controls and (arm != "baseline" or first is None)
            return fallback, first, path
        finally:
            controller.close()


def recount(packet, views, raw, codes, first, path, case, route, motor=None):
    m = packet["host"]
    cpu = m == "mujoco"
    rap = m == "rapier_parry"
    hz = 600 if cpu else 120
    n = packet["decisions"]
    if cpu:
        solved = raw["updates"]
        assert len(solved) == 5 * n and raw["bodies"][1] == "torso" and raw["geom_body"] == list(range(10))
        heights = [z["qpos"][2] for z in solved]
        attitudes = [(u["qpos"][4], u["qpos"][5]) for u in solved]
        contacts = [{raw["bodies"][max(hit["geom"])] for hit in z["contacts"]} for z in solved]
        for z in solved:
            for ix, c in enumerate(z["contacts"]):
                assert (
                    len(c["geom"]) == 2
                    and min(c["geom"]) == 0
                    and 0 < max(c["geom"]) <= 9
                    and c["world"] == 0
                    and c["native_index"] == ix
                )
        load = [i + 1 for i, row in enumerate(solved) if any(row["actuator_force_nm"])]
    else:
        heights = [z["height"] for z in views[1:]]
        attitudes = [(z["orientation"][0], z["orientation"][2]) for z in views[1:]]
        contacts = [z["ground"] for z in views[1:]]
        load = [
            t for t, r in enumerate(raw["samples"]) if t and rap and any(v["impulse"] for v in r["motors"])
        ]
    if motor is not None:
        assert m == "godot_jolt" and packet["jolt_meter"] == "motor_v2" and not load
        load = motor["nonzero_steps"]
    tilts = [math.acos(min(1.0, max(-1.0, 1.0 - 2.0 * (a * a + b * b)))) for a, b in attitudes]
    hard = [i + 1 for i, c in enumerate(contacts) if "torso" in c]
    ground = [i + 1 for i, c in enumerate(contacts) if c]
    safe = [k for k, v in enumerate(codes) if v == "safe_no_actuation"]
    metrics = dict(
        minimum_height_m=min(heights),
        maximum_tilt_rad=max(tilts),
        ground_contact_steps=len(ground),
        torso_contact_steps=len(hard),
        safe_no_actuation_steps=len(safe),
        nonzero_force_steps=len(load) if cpu or rap or motor is not None else None,
    )
    missing = []
    fail = {}
    witness = {}
    if safe:
        fail["safe_no_actuation"] = [min(safe), 120]
    if hard:
        fail["torso_contact"] = [min(hard), hz]
    for id, values, ok in (("height", heights, lambda z: z >= 0.25), ("tilt", tilts, lambda z: z <= 0.6)):
        if not all(map(ok, values)):
            fail[id] = [next(i for i, x in enumerate(values, 1) if not ok(x)), hz]
    if not ground:
        fail["no_ground_contact"] = [len(heights), hz]
    else:
        witness["ground"] = ground[0]
    if load:
        witness["effort"] = min(load)
    elif cpu or motor is not None:
        fail["no_actuator_force"] = [len(heights), hz]
    else:
        missing.append("nonzero_force")
    faults = []
    if not case["delivery"]["eligible"]:
        faults.append("delivery")
    if not ground:
        faults.append("contact")
    if not load and (cpu or rap or motor is not None):
        faults.append("effort")
    if path not in codes:
        faults.append("provider")
    if packet["arm"] != "baseline" and first is None:
        faults.append("adaptation")
    status = "miss" if fail else "unknown" if missing else "route_only" if route else "eligible"
    calculation = {}
    if not route:
        for k, t in (("full", 0), ("post_two_seconds", 240)):
            x, _, z = views[t]["poses"]["torso"][0]
            last = views[-1]["poses"]["torso"][0]
            if n == 520:
                assert packet["schema_version"] in ("locolemotion_stride_transfer_input_v1", "locolemotion_jolt_lean_input_v1") or (
                    packet["schema_version"] in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                              "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                  "locolemotion_neutral_return_input_v1", "locolemotion_wave_tail_input_v1",
                                  "locolemotion_wave_ramp_input_v1") and rap)
            elif packet.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1"):
                assert rap and n in (1440, 1800, 2160)
            else:
                assert n == 1440
            seconds = (n - t) / 120
            v = [(last[0] - x) / seconds, (z - last[2]) / seconds]
            calculation[k] = dict(velocity_m_s=v, error_m_s=math.hypot(v[0] - 0.2, v[1]))
    report = case["screen"]
    assert report["disposition"] == status and report["unknown"] == missing and report["failures"] == fail
    assert (report["observed_hz"], report["observed_samples"]) == (hz, len(heights))
    assert (
        report["metrics"] == metrics
        and report["first_witness"] == witness
        and set(report["raw_tracking"]) == set(calculation)
    )
    for name, rec in calculation.items():
        post = report["raw_tracking"][name]
        assert rec["velocity_m_s"] == post["velocity_m_s"] and math.isclose(
            post["error_m_s"], rec["error_m_s"], abs_tol=1.0e-15, rel_tol=0.0
        )
    assert (
        case["delivery_eligible"] is (not faults)
        and case["gate_failures"] == faults
        and case["first_nonzero_correction"] == first
    )
    assert (
        case["adapted_count"] == codes.count("none")
        and case["profile"] == packet["arm"]
        and case["observed"] == n + 1
    )
    assert case["eligible"] is (not faults and status == "eligible")
    return dict(
        status=status,
        delivery=not faults,
        eligible=case["eligible"],
        witness=witness,
        failure=fail,
        unknown=missing,
        correction=first,
        issues=faults,
        metrics=metrics,
    )


STATE = ("height", "orientation", "angle", "rate", "ground")
COMMAND = ("baseline", "proposal", "applied", "canonical", "delivered", "host_words")


def contrasts(packets, logs, grades, route):
    from itertools import product

    hosts = ["mujoco", "rapier_parry", "godot_jolt"]
    arms = ["baseline", "joint_population_27"]
    names = ["qsdk_r05_generated_s169", "route_shape_b"]
    find = {(p["name"], p["host"], p["arm"]): k for k, p in packets.items()}
    assert set(find) == set(product(names, hosts, arms)) and set(logs) == set(grades) == set(packets)
    hits = {
        h: [[n, a] for n, a in product(names, arms) if grades[find[n, h, a]]["eligible"]] for h in hosts
    }
    shared = [[n, a] for n, a in product(names, arms) if all([n, a] in hits[h] for h in hosts)]
    differences = []
    for n in names:
        pairs = [(find[n, h, a], find[n, g, a], "hosts") for a in arms for h, g in combinations(hosts, 2)]
        pairs.extend((find[n, h, arms[0]], find[n, h, arms[1]], "profiles") for h in hosts)
        for left, right, kind in pairs:
            assert len(logs[left]) == len(logs[right]) == packets[left]["decisions"] + 1
            mismatch = {}
            for f in STATE + COMMAND:
                series = zip(logs[left], logs[right], strict=True)
                mismatch[f] = next((k for k, (a, b) in enumerate(series) if f in a and a[f] != b[f]), None)
            valid = grades[left]["eligible"] and grades[right]["eligible"]
            effect = None
            before = None
            if kind == "profiles":
                gate = mismatch["applied"]
                when = [mismatch[f] for f in (*STATE, "baseline") if mismatch[f] is not None]
                before = bool(when) and (gate is None or min(when) <= gate)
                if valid:
                    effect = {
                        k: grades[left]["tracking"][k]["error_m_s"]
                        - grades[right]["tracking"][k]["error_m_s"]
                        for k in ("full", "post_two_seconds")
                    }
            differences.append(
                dict(
                    left=left,
                    right=right,
                    comparison=kind,
                    first=mismatch,
                    both_eligible=valid,
                    before_response=before,
                    paired_error_reduction_m_s=effect,
                )
            )
    return dict(
        worlds=len(logs),
        paired=differences,
        measured_eligible=hits,
        common=shared,
        route=route,
        all_delivered=all(x["delivery"] for x in grades.values()),
        observed_before_response=any(q["before_response"] for q in differences),
        physical_acceptance_authority=False,
        training_data_authority=False,
        release_authority=False,
    )
