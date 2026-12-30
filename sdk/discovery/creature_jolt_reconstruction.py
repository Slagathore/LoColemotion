"""Offline second reader for complete Jolt motor telemetry. No controller, owner or live host imports."""

import hashlib
import json
import math
import struct

if not __debug__:
    raise RuntimeError("Assertions required for motor reconstruction")


ENGINE = "caf58a3c09a918be7328072a7c73b6d7b14642c01f643c5bc52a1dfbc9c39e97"
SCHEMA = "sporespore.godot_jolt_hinge_motor_telemetry.v2"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def stamp(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def single(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def word(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def decode(v):
    return struct.unpack("<f", struct.pack("<I", v))[0]


def reference(limit):
    """Find the largest allowed binary32 setting by a monotone search from zero."""
    low, high = 0, word(limit)
    while low < high:
        mid = (low+high+1)//2
        q = decode(mid)
        if q <= limit and single(single(q / (1/120)) * single(1/120)) <= limit:
            low = mid
        else:
            high = mid-1
    assert 0 < low and word(limit)-low < 4
    force = single(decode(low) / (1/120))
    return low, force, single(force * single(1/120))


def reconstruct(p, frames, report):
    n = p["decisions"]
    signed = p.get("feedback_schema") == "locolemotion_signed_feedback_session_v1"
    schema = p.get("schema_version")
    if schema == "locolemotion_lean_return_input_v1":
        from check_creature_lean_return_inputs import binding

        assert signed and p["host"] == "rapier_parry" and type(n) is int
        binding(p)
        horizon = 1200
    elif schema == "locolemotion_jolt_lean_input_v1":
        from check_creature_jolt_lean_inputs import binding
        assert signed and p["host"] == "godot_jolt" and type(n) is int
        binding(p)
        horizon = 300
    else:
        horizon = 209 if schema == "locolemotion_stride_transfer_input_v1" else 145
    assert n in ((horizon, 1440) if signed else (33, 1440)) and n+1 == len(frames)
    assert [x["tick"] for x in frames] == list(range(n+1)) and frames[0]["consumed_reply_sha256"] == ""
    assert "solved_motors" not in frames[0]
    if not p["cell_id"].startswith("godot_jolt_metered_"):
        assert "engine_sha256" not in p and "jolt_meter" not in p and "solved_motors" not in report
        assert not any("solved_motors" in f for f in frames)
        if p["host"] == "godot_jolt":
            assert report["screen"]["metrics"]["nonzero_force_steps"] is None
            assert "nonzero_force" in report["screen"]["unknown"]
            assert not report["delivery"]["load"]["measured_impulse_available"]
        return None
    assert p["engine_sha256"] == ENGINE and p["jolt_meter"] == "motor_v2" and p["host"] == "godot_jolt"
    assert len(p["targets"]) == len(p["target_bits"]) == n
    assert len(p["godot_caps"]) == 8
    shape = p["morphology"]["morphology_spec"]
    assert len(shape["actuators"]) == len(shape["joints"]) == 8
    records = []
    start = None
    for t, f in enumerate(frames[1:]):
        group = f["solved_motors"]
        rows = group["rows"]
        assert len(rows) == len(f["hinges"]) == len(p["targets"][t]) == len(p["target_bits"][t]) == 8
        assert canonical(group) == canonical(dict(controller_tick=t, step=t+1,
                                                  reply_sha256=f["consumed_reply_sha256"], rows=rows))
        assert len(group["reply_sha256"]) == 64
        records.append(group)
    used = set()
    motors = []
    for index, joint in enumerate(shape["joints"]):
        ident = joint["joint_id"]
        actuator = shape["actuators"][index]
        maximum = actuator["maximum_impulse_nms"]
        if signed:
            maximum *= 3/4 if index in (0,1,4,5) else 1
            assert maximum == p["envelope"]["motors"][index]["desired_impulse"]
        cap, torque, limit = reference(maximum)
        assert cap == p["godot_caps"][index] and ident == actuator["joint_id"]
        positive, negative, net = [], [], []
        impulse = []
        initial = None
        for t, group in enumerate(records):
            hinge = frames[t+1]["hinges"][index]
            assert ident == hinge["id"] and hinge["enabled"] is True and hinge["cap"] == cap
            target = p["targets"][t][index]
            assert word(target) == p["target_bits"][t][index] == hinge["velocity"]
            r = group["rows"][index]
            x = r["telemetry"]
            assert set(r) == {"telemetry", "words", "ordinal", "joint_id"} and r["joint_id"] == ident
            assert type(r["ordinal"]) is int and r["ordinal"] == index
            if initial is None:
                initial = x["telemetry_sequence"]
                assert type(initial) is int and initial >= 1
            if start is None:
                start = x["capture_space_step_sequence"]
                assert type(start) is int and start >= 1
            a, b, c, d = [struct.unpack("<d", bytes.fromhex(x[k]["_f64le"]))[0] for k in
                          ("signed_motor_impulse_nms", "positive_motor_work_j", "absorbed_motor_work_j",
                           "net_motor_work_j")]
            assert all(type(v) in (float, int) and math.isfinite(v) and single(v) == v for v in (a, b, c, d))
            assert 0 <= abs(a) <= limit <= maximum and min(b, c) >= 0. and single(b-c) == d
            fixed = dict(schema=SCHEMA, captured_during_active_step=True, snapshot_is_current_space_step=True,
                         motor_state="velocity", telemetry_sequence=initial+t,
                         capture_space_step_sequence=start+t, read_space_step_sequence=start+t)
            fields = dict(solver_step_s=single(1/120), target_angular_velocity_rad_s=single(-target),
                          min_torque_limit_nm=-torque, max_torque_limit_nm=torque,
                          signed_motor_impulse_nms=a, positive_motor_work_j=b, absorbed_motor_work_j=c,
                          net_motor_work_j=d)
            assert set(x) == fixed.keys() | fields.keys()
            assert canonical({k:x[k] for k in fixed}) == canonical(fixed)
            for k, v in fields.items():
                assert x[k] == {"_f64le":struct.pack("<d", v).hex()}
            assert canonical(r["words"]) == canonical(list(map(word, fields.values())))
            if a:
                used.add(t+1)
            impulse.append(single(a))
            positive.append(b)
            negative.append(c)
            net.append(d)
        motors.append(dict(ordinal=index, joint_id=ident, sequences=[initial, initial+n-1], capacity_nms=limit,
                           minimum_nms=min(impulse), maximum_nms=max(impulse),
                           nonzero=n-impulse.count(0.), saturated=impulse.count(limit)+impulse.count(-limit),
                           peak_fraction=max(abs(v)/limit for v in impulse),
                           absolute_nms=math.fsum(abs(v) for v in impulse), signed_nms=math.fsum(impulse),
                           positive_j=math.fsum(positive), absorbed_j=math.fsum(negative),
                           reported_net_j=math.fsum(net)))
    computed = dict(schema=SCHEMA, source="solved_velocity_motor_only", engine_sha256=ENGINE,
                    space_steps=[start, start+n-1], observed=8*n, motors=motors,
                    trace_sha256=stamp(list(map(stamp, records))), nonzero_steps=sorted(used))
    assert canonical(report["solved_motors"]) == canonical(computed)
    data = report["delivery"]["load"]
    assert data["measured_impulse_available"] is True and data["channel"] == "Solved velocity motor impulse"
    assert data["observed"] == 8*n and data["peak_fraction"] == max(r["peak_fraction"] for r in motors)
    assert report["screen"]["effort"] == "solved_velocity_motor_impulse"
    return computed


def streams(where, raw, report):
    """Re-read scalar control lines after the controller replay has matched their exact bytes."""
    frames = raw["samples"]
    motion, contact, command, observation, parameter, result = [], [], [], [], [], []
    for frame in frames:
        segments = frame["segments"]
        axes = frame["hinges"]
        motion.append(stamp([[[s["id"], s["p"], s["q"], s["v"], s["w"]] for s in segments],
                             [[j["id"], j["angle"], j["rate"]] for j in axes]]))
        contact.append(stamp([[[s["id"], s["ground"], s["count"]] for s in segments], frame["feedback"]]))
        parameter.append(stamp([[j["id"], j["enabled"], j["cap"], j["limits"], j["velocity"]] for j in axes]))
    with (where / "control.jsonl").open("rb") as source:
        for record in map(json.loads, source):
            c = record["command"]
            answer = record["reply"]
            observation.append(stamp([c["request"]["state"], c["stability"], c["kinematics"]]))
            command.append(stamp([c["resolution"], answer["canonical"], answer["targets"], answer["words"]]))
    assert len(command) == len(observation) == len(frames)-1
    events = [set() for _ in frames]
    missed = [[] for _ in frames]
    for reason, marks in report["delivery"]["failed"].items():
        for point, _ in marks:
            events[point].add(reason)
    for reason, (point, hz) in report["screen"]["failures"].items():
        assert hz == 120
        missed[point].append(reason)
    for t, (x, y) in enumerate(zip(events, missed, strict=True)):
        result.append(stamp([sorted(x), sorted(y), report["screen"]["disposition"] if t == len(command) else None]))
    return dict(command=command, observation=observation, motion=motion,
                parameter=parameter, contact=contact, result=result)


def dual(packets, logs, grades, route, traces):
    from creature_feedback_replay import contrasts
    assert len(packets) == len(logs) == len(grades) == 16 and set(packets) == set(logs) == set(grades)
    assert {name for name, p in packets.items() if p["host"] == "godot_jolt"} == set(traces)
    assert len(traces) == 8
    pairs = []
    splits = []
    for meter in (False, True):
        cohort = {k: p for k, p in packets.items() if k not in traces or ("jolt_meter" in p) == meter}
        assert len(cohort) == 12
        splits.append(contrasts(cohort, {k: logs[k] for k in cohort}, {k: grades[k] for k in cohort}, route))
        if meter:
            for k, p in cohort.items():
                if k not in traces:
                    continue
                a = next(z for z, s in packets.items() if z in traces and "jolt_meter" not in s
                         and s["name"] == p["name"] and s["arm"] == p["arm"])
                assert k == "godot_jolt_metered_" + a[len("godot_jolt_"):]
                assert canonical(dict(packets[a], cell_id=k, jolt_meter="motor_v2", engine_sha256=ENGINE)) == canonical(p)
                first = {}
                assert set(traces[a]) == set(traces[k]) == {
                    "observation", "contact", "motion", "command", "parameter", "result"}
                for field in traces[a]:
                    seq = zip(traces[a][field], traces[k][field], strict=True)
                    different = [(i, s, v) for i, (s, v) in enumerate(seq) if s != v]
                    first[field] = None
                    if different:
                        i, s, v = different[0]
                        first[field] = dict(tick=i, stock=s, instrumented=v)
                pairs.append(dict(stock=a, instrumented=k, first=first))
    left, right = splits
    assert len(pairs) == 4 and all(len(x["paired"]) == 18 for x in splits)
    return dict(worlds=len(packets), stock=left, instrumented=right, between_builds=pairs,
                all_delivered=all(x["all_delivered"] for x in splits),
                observed_before_response=any(x["observed_before_response"] for x in splits),
                common=right["common"], route=route, training_data_authority=False,
                physical_acceptance_authority=False, equivalence_authority=False, release_authority=False)


def design(p):
    from check_creature_feedback import D, h, j
    roots = {
        "creature_feedback_v5.json":"8ac80a86ba4c7b34857af88c6475d3138e95dcb5c194280680df03c1484ff879",
        "creature_feedback_result_v5.json":"48568f3d5f267a2d6134b2bddf6bb9d7baaf18ab1de1d3573c7269ad8656eed6",
        "creature_jolt_measurement_result_v1.json":"47ef1681caf4d7572c94aa10b91bbf4857866f51d01f03159e33565e5557b0a8",
        "creature_jolt_effort_design_v1.json":"b11567739fb4e569dbc8ab0049e8a5a09a66aca692ae6890f8bae7d1c41a0b42",
    }
    assert roots == p["prior"] == {k:h(D / k) for k in roots}
    old = j(D / "creature_feedback_v5.json")
    assert p["schema_version"] == "locolemotion_jolt_effort_v1"
    assert p["id"] == "sdk2-jolt-effort-v1" and p["route"] == "sdk2-jolt-effort-route-v1"
    assert p["experiment"] == j(D / "creature_jolt_effort_design_v1.json")
    assert p["source_parent_commit"] == p["experiment"]["source"] and p["ledger_scope"] == p["experiment"]["ledger_scope"]
    for key in ("seed", "bodies", "body_names", "profiles", "shape_order", "controller", "route_steps", "steps",
                "frequency", "worker_limit_s", "eligibility", "screen", "provider", "controller_sha256",
                "godot_version", "executables", "runtime", "force_policy", "reply_policy", "witness_policy",
                "physical_acceptance_authority", "release_authority", "training_data_authority",
                "equivalence_authority", "challenge_evaluated"):
        assert canonical(p[key]) == canonical(old[key])
    assert p["hosts"] == old["hosts"] + ["godot_jolt_metered"]
    assert p["worlds_per_role"] == 16 and (p["route_controls"], p["main_controls"]) == (528, 23040)
    assert p["route_native_steps"] == 1056 and p["main_native_steps"] == 46080 and p["storage_min_gib"] == 16
    assert p["gate_only_controls"] == dict(old["gate_only_controls"], godot_jolt_metered=63)
    assert p["gates"] == old["gates"] + [["jolt-effort", "test_creature_jolt_effort", 54]]
    assert p["instrumented_version"] == dict(old["godot_version"], build="custom_build", string="4.7-stable (custom_build)")
    assert p["godot_dependencies"] == old["godot_dependencies"] + [
        "sdk/discovery/creature_jolt_effort.gd", "sdk/discovery/creature_jolt_identity.gd"]
    pins = {r["path"] for r in p["source_pins"]}
    assert len(pins) == len(p["source_pins"]) and {u["path"] for u in old["source_pins"]} < pins
    assert all("sdk/discovery/"+n in pins for n in (*roots, "check_creature_jolt_effort.py", "creature_jolt_effort.py",
               "creature_jolt_reconstruction.py", "creature_jolt_measurement.py", "run_creature_jolt_effort.py",
               "test_creature_jolt_effort.py")) and set(p["godot_dependencies"]) <= pins
    return old


def expand(packets):
    assert len(packets) == 12
    extra = {}
    for key, packet in packets.items():
        if packet["host"] == "godot_jolt":
            assert key.startswith("godot_jolt_")
            name = "godot_jolt_metered_" + key.removeprefix("godot_jolt_")
            extra[name] = dict(packet, cell_id=name, jolt_meter="motor_v2", engine_sha256=ENGINE)
    assert len(extra) == 4
    return extra


def check_engines(folder, plan, receipt, gate, marker):
    assert gate["runtime_probes"] == receipt["runtime_probes"]
    assert set(receipt["project"]) == {"project.godot", "sdk/discovery/creature_feedback.gd",
                                       *plan["godot_dependencies"]}
    stages = ["identity-godot_jolt", "identity-godot_jolt_metered"]
    assert set(stages) == set(gate["runtime_probes"])
    for i, k in enumerate(stages):
        observed = marker(folder, k, "LOCO_MOTOR_IDENTITY ")
        digest = ENGINE if i else plan["executables"]["Godot_v4.7-stable_win64.exe"]
        expected = dict(backend="Jolt Physics", worlds=0, frequency=120, motor_api=bool(i),
                        runtime_sha256=digest, version=plan["instrumented_version" if i else "godot_version"])
        assert canonical(observed) == canonical(expected) == canonical(gate["runtime_probes"][k])
        assert not (folder / k / "world-claimed.txt").exists()
    return stages
