"""Require an ordered, current hinge impulse from the optimized engine on every completed step."""

import hashlib
import math
import struct

from creature_batch import require
from creature_command_observation import bits, single, rounded
from creature_command_packet import encode

ENGINE = "caf58a3c09a918be7328072a7c73b6d7b14642c01f643c5bc52a1dfbc9c39e97"
VERSION = {"major":4,"minor":7,"patch":0,"hex":263936,"status":"stable","build":"custom_build","hash":"5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88","string":"4.7-stable (custom_build)"}
SCHEMA = "sporespore.godot_jolt_hinge_motor_telemetry.v2"
KIND = "motor_v2"
STAMP = "godot_jolt_metered_"
FIELDS = ("solver_step_s", "target_angular_velocity_rad_s", "min_torque_limit_nm", "max_torque_limit_nm",
          "signed_motor_impulse_nms", "positive_motor_work_j", "absorbed_motor_work_j", "net_motor_work_j")
TAGS = {"schema", "telemetry_sequence", "capture_space_step_sequence", "read_space_step_sequence",
        "captured_during_active_step", "snapshot_is_current_space_step", "motor_state"}
STEP = rounded(1/120)


def measured(p):
    yes = p["cell_id"].startswith(STAMP)
    if yes:
        require(p["host"] == "godot_jolt" and p["engine_sha256"] == ENGINE and p["jolt_meter"] == KIND,
                "Unregistered Jolt instrumentation")
    else:
        require("engine_sha256" not in p and "jolt_meter" not in p, "Unmarked alternative engine")
    return yes


def budget(limit):
    # Recompute the first permitted inward impulse from the descriptor, without the host word.
    for delta in range(4):
        word = bits(limit) - delta
        impulse = single(word)
        torque = rounded(impulse / (1/120))
        capacity = rounded(torque * STEP)
        if 0 < impulse <= limit and 0 < capacity <= limit:
            return word, torque, capacity
    raise ValueError("Jolt effort limit is not representable")


def read_motor(row, ordinal, joint, actuator, hinge, target, cap):
    return read_budget(row, ordinal, joint, actuator, hinge, target, cap, STEP, 1, budget)


def read_budget(row, ordinal, joint, actuator, hinge, target, cap, step, count, project):
    require((step, count) in ((STEP, 1), (rounded(1/600), 5)) and type(count) is int, "Invalid hinge clock")
    label = joint["joint_id"]
    require(set(row) == {"ordinal", "joint_id", "telemetry", "words"} and type(row["ordinal"]) is int
            and row["ordinal"] == ordinal and label == row["joint_id"] == hinge["id"] == actuator["joint_id"]
            and hinge["enabled"] is True and hinge["velocity"] == target and hinge["cap"] == cap,
            "Crossed hinge, disabled motor, changed target or configured cap")
    x = row["telemetry"]
    require(type(x) is dict and set(x) == TAGS.union(FIELDS) and x["schema"] == SCHEMA
            and x["captured_during_active_step"] is True and x["snapshot_is_current_space_step"] is True
            and x["motor_state"] == "velocity", "Missing or inactive velocity motor")
    space, read, sequence = [x[k] for k in ("capture_space_step_sequence", "read_space_step_sequence",
                                           "telemetry_sequence")]
    require(space == read and all(type(w) is int and w > 0 for w in (space, read, sequence)),
            "Invalid motor sample clock")
    words = row["words"]
    require(len(words) == 8 and all(type(w) is int and 0 <= w < 2**32 for w in words), "Motor words")
    for name, w in zip(FIELDS, words, strict=True):
        native = single(w)
        require(math.isfinite(native) and x[name] == {"_f64le": struct.pack("<d", native).hex()},
                "Changed telemetry field " + name)
    speed = target ^ 0x80000000
    maximum = actuator["maximum_impulse_nms"]
    configured, torque, bound = project(maximum)
    require(cap == configured and words[:4] == [bits(step), speed, bits(-torque), bits(torque)],
            "Wrong solver step, target sign or signed torque limit")
    impulse, drive, absorb, net = (single(k) for k in words[4:])
    require(abs(impulse) <= bound and count*bound <= maximum and drive >= 0. and absorb >= 0. and net == rounded(drive-absorb),
            "Motor impulse overrun or inconsistent work")
    return space, sequence, impulse, bound, drive, absorb, net


class Monitor:
    """Check the last consumed reply before allowing another handshake, including terminal capture."""

    def __init__(self, p):
        self.p = p
        self.active = measured(p)
        self.previous = 0
        self.solves = []
        self.digests = []
        self.space = None
        self.started = False

    def accept(self, frame, tick, reply, digest):
        require(frame["tick"] == tick and tick <= self.p["decisions"]
                and frame["consumed_reply_sha256"] == digest, "Wrong callback or reply")
        if tick == 0:
            require(not self.started and "solved_motors" not in frame and not digest and reply is None,
                    "Preloaded effort at reset")
            self.started = True
            return
        require(self.started and tick == self.previous+1, "Dropped or duplicate motor observation")
        self.previous = tick
        if not self.active:
            require("solved_motors" not in frame, "Borrowed a motor witness")
            return
        from creature_feedback_session import reply_bytes
        group = frame["solved_motors"]
        require(set(group) == {"controller_tick", "step", "reply_sha256", "rows"}
                and type(group["controller_tick"]) is type(group["step"]) is int
                and group["step"] == tick and group["controller_tick"] == reply["tick"] == tick-1
                and reply["attempt"] == self.p["attempt_id"] and reply["cell_id"] == self.p["cell_id"]
                and reply["engine"] == self.p["host"]
                and group["reply_sha256"] == digest == hashlib.sha256(reply_bytes(self.p, reply)).hexdigest()
                and list(map(bits, reply["targets"])) == reply["words"] and len(group["rows"]) == 8,
                "Consumed motor reply or step binding")
        spec = self.p["morphology"]["morphology_spec"]
        rows = []
        for i, values in enumerate(zip(group["rows"], spec["joints"], spec["actuators"], frame["hinges"],
                                       reply["words"], self.p["godot_caps"], strict=True)):
            try:
                if self.p.get("feedback_schema") == "locolemotion_signed_feedback_session_v1":
                    from creature_command_observation import effective
                    actuator = dict(values[2], maximum_impulse_nms=effective(self.p, values[2], i))
                    item = read_motor(values[0], i, values[1], actuator, *values[3:])
                else:
                    item = read_motor(values[0], i, *values[1:])
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"Motor reading step {tick}, hinge {i}, {exc}") from exc
            if self.space is None:
                self.space = item[0]
            require(item[0] == self.space + tick-1 and (tick == 1 or self.solves[-1][i][1]+1 == item[1]),
                    f"Discontinuous motor clocks at step {tick}, hinge {i}")
            rows.append(item)
        self.solves.append(rows)
        self.digests.append(hashlib.sha256(encode(group)).hexdigest())

    def finish(self):
        require(self.started and self.previous == self.p["decisions"], "Missing terminal motor interval")
        if not self.active:
            return None
        n = self.previous
        horizon = 300 if self.p.get("schema_version") == "locolemotion_jolt_lean_input_v1" else 209 if self.p.get("schema_version") == "locolemotion_stride_transfer_input_v1" else 145
        allowed = ((horizon,1440) if self.p.get("feedback_schema") == "locolemotion_signed_feedback_session_v1"
                   else (33,1440))
        require(n == len(self.solves) == len(self.digests) and n in allowed, "Incomplete motor history")
        seen = []
        motors = []
        for i, trace in enumerate(zip(*self.solves, strict=True)):
            signed = [r[2] for r in trace]
            bound = trace[0][3]
            motors.append(dict(ordinal=i, joint_id=self.p["morphology"]["morphology_spec"]["joints"][i]["joint_id"],
                               sequences=[trace[0][1], trace[-1][1]], capacity_nms=bound,
                               minimum_nms=min(signed), maximum_nms=max(signed),
                               nonzero=sum(bool(x) for x in signed), saturated=sum(abs(x) == bound for x in signed),
                               peak_fraction=max(map(abs, signed))/bound,
                               absolute_nms=math.fsum(map(abs, signed)), signed_nms=math.fsum(signed),
                               positive_j=math.fsum(r[4] for r in trace), absorbed_j=math.fsum(r[5] for r in trace),
                               reported_net_j=math.fsum(r[6] for r in trace)))
        for t, values in enumerate(self.solves, 1):
            if any(row[2] for row in values):
                seen.append(t)
        return dict(schema=SCHEMA, source="solved_velocity_motor_only", engine_sha256=ENGINE,
                    space_steps=[self.space, self.space+n-1], observed=n*8, motors=motors,
                    trace_sha256=hashlib.sha256(encode(self.digests)).hexdigest(), nonzero_steps=seen)


def capture(p, frames, controls):
    require(len(frames) == len(controls)+1 == p["decisions"]+1, "Motor timeline")
    watch = Monitor(p)
    for t, frame in enumerate(frames):
        reply = controls[t-1]["reply"] if t else None
        watch.accept(frame, t, reply, frame["consumed_reply_sha256"])
    return watch.finish()


def timeline(frames, controls, case):
    """Compare content, excluding per-child envelope IDs, timestamps and the extra motor channel."""
    def stamp(group):
        return hashlib.sha256(encode(group)).hexdigest()

    history = []
    n = len(controls)
    for t, frame in enumerate(frames):
        pose = [[z[k] for k in ("id", "p", "q", "v", "w")] for z in frame["segments"]]
        flags = [[z["id"], z["ground"], z["count"]] for z in frame["segments"]]
        joints = [[u[k] for k in ("id", "angle", "rate")] for u in frame["hinges"]]
        options = [[u[k] for k in ("id", "enabled", "cap", "limits", "velocity")] for u in frame["hinges"]]
        fails = sorted(k for k, moments in case["delivery"]["failed"].items() if any(i == t for i, _ in moments))
        misses = sorted(k for k, (i, _) in case["screen"]["failures"].items() if i == t)
        outcome = case["screen"]["disposition"] if t == n else None
        entry = dict(contact=stamp([flags, frame["feedback"]]), motion=stamp([pose, joints]),
                     parameter=stamp(options), result=stamp([fails, misses, outcome]))
        if t < n:
            ctrl = controls[t]
            cmd, reply = ctrl["command"], ctrl["reply"]
            entry["observation"] = stamp([cmd["request"]["state"], cmd["stability"], cmd["kinematics"]])
            entry["command"] = stamp([cmd["resolution"], reply["canonical"], reply["targets"], reply["words"]])
        history.append(entry)
    return history


def compare_streams(packets, records, expected_pairs=4):
    pairs = []
    for p in packets:
        if not measured(p):
            continue
        other = p["cell_id"].replace(STAMP, "godot_jolt_", 1)
        stock = next(v for v in packets if v["cell_id"] == other)
        require(encode(dict(stock, cell_id=p["cell_id"], jolt_meter=KIND, engine_sha256=ENGINE)) == encode(p),
                "Stock and instrumented start requests differ")
        a, b = records[other], records[p["cell_id"]]
        require(len(a) == len(b) == p["decisions"]+1, "Missing paired callback")
        first = dict.fromkeys(("observation", "contact", "motion", "command", "parameter", "result"))
        for t, (x, y) in enumerate(zip(a, b, strict=True)):
            expected = set(first) if t < p["decisions"] else set(first) - {"observation", "command"}
            require(set(x) == set(y) == expected, "Missing paired field")
            for k in x:
                if x[k] != y[k] and first[k] is None:
                    first[k] = dict(tick=t, stock=x[k], instrumented=y[k])
        pairs.append(dict(stock=other, instrumented=p["cell_id"], first=first))
    require(len(pairs) == expected_pairs, "Missing Jolt pair")
    return pairs


def decision(packets, observed, signals, route):
    from creature_feedback_observation import summarize
    require(len(observed) == len(packets) == 16 and set(signals) == set(observed), "Missing host")
    traces = {k: r["timeline"] for k, r in signals.items() if "timeline" in r}
    require(len(traces) == 8, "Two full Jolt panels")
    pairs = compare_streams(packets, traces)

    def panel(metered):
        group = [p for p in packets if p["host"] != "godot_jolt" or measured(p) == metered]
        cases = {p["cell_id"]: observed[p["cell_id"]] for p in group}
        raw = {k: {tag: v for tag, v in signals[k].items() if tag != "timeline"} for k in cases}
        return summarize(group, cases, raw, route)

    stock = panel(False)
    optimized = panel(True)
    return dict(worlds=16, stock=stock, instrumented=optimized, between_builds=pairs,
                all_delivered=stock["all_delivered"] and optimized["all_delivered"],
                observed_before_response=stock["observed_before_response"] or optimized["observed_before_response"],
                common=optimized["common"], route=route, training_data_authority=False,
                physical_acceptance_authority=False, equivalence_authority=False, release_authority=False)
