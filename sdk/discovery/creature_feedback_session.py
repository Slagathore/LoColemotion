"""Receive live host observations and issue one bound, velocity-only response."""

import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

from creature_batch import bridge, CreatureController, require
from creature_command_observation import bits, match64, quaternion, vec, rounded
from creature_command_packet import encode
from creature_host_numbers import tagged
from creature_host_targets import deliver

D = Path(__file__).resolve().parent
JOLT_INPUT = dict(
    schema_version="locolemotion_jolt_feedback_observation_v1",
    host="godot_jolt",
    position="global",
    contact="reported_floor_mean_at_callback",
    normal_load=False,
    motor="capped_velocity",
    physical_acceptance_authority=False,
    release_authority=False,
)
CAPABILITY = "sha256:" + hashlib.sha256(encode(JOLT_INPUT)).hexdigest()


def vector(vals):
    return dict(zip("xyz", map(float, vals), strict=True))


def rotation(raw):
    a = quaternion(raw)
    x, y, z, w = unit = [v / math.sqrt(math.fsum(t * t for t in a)) for v in a]
    matrix = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    return matrix, dict(zip("xyzw", unit, strict=True))


def witnessed_contact(body, foot, sample, tick):
    """Verify multiplicity separately from the original grouped observation checks."""
    raw = sample["samples"]
    require(type(raw) is list and len(raw) < 64 and type(tick) is int and tick >= 0, "Jolt sample clock")
    require(
        set(sample) == {"samples", "callback_count", "controller", "contact", "point_ids"}
        and type(body) is str and bool(body) and foot["id"] == body
        and type(foot["count"]) is int and foot["count"] == len(raw)
        and type(sample["callback_count"]) is int and sample["callback_count"] == tick,
        "Jolt callback provenance",
    )
    for p in raw:
        require(
            set(p) == {"p", "v", "n", "local", "floor"}
            and type(p["local"]) is type(p["floor"]) is int and p["local"] == p["floor"] == 0,
            "Jolt shape identity",
        )
        for k in ("p", "n", "v"):
            require(
                type(p[k]) is list and len(p[k]) == 3
                and all(type(a) in (float, int) and math.isfinite(a) for a in p[k]),
                "Malformed Jolt point",
            )
    expected = body + "_local_shape_0_floor_shape_0"
    provenance = sample["controller"]["provenance"]
    require(
        sample["point_ids"] == [expected] * len(raw)
        and sample["contact"]["engine_contact_ids"] == ([expected] if raw else [])
        and provenance["aggregation_rule_id"] == "semantic_floor_bearing"
        and provenance["adapter_id"] == "godot_jolt_gdextension" and provenance["quality"] == "qualified_bearing",
        "Jolt point or shape provenance",
    )
    sampled_contact(foot, sample, tick)


def sampled_contact(foot, samples, k):
    obs = samples["controller"]
    support = samples["contact"]
    active = foot["ground"]
    raw = samples["samples"]
    require(
        active is (len(raw) > 0)
        and len(raw) == foot["count"] < 64
        and active is obs["presence"] is support["presence"]
        and obs["bears_support"] is support["bears_support"] is active
        and obs["normal_load_n"] is None
        and support["engine_contact_ids"] == obs["provenance"]["engine_contact_ids"]
        and samples["callback_count"] >= 0
        and (not k or samples["callback_count"] > 0),
        "Jolt observation stage mismatch",
    )
    if active:
        require(all(r["local"] == r["floor"] == 0 for r in raw), "Unknown support geometry")
        average = lambda key: np.mean([vec(v[key]) for v in raw], axis=0)
        normal = average("n")
        require(
            normal[1] > 0
            and support["engine_contact_ids"]
            and np.allclose(average("p"), vec(support["point_world_m"]), rtol=3e-6, atol=3e-6)
            and np.allclose(
                average("v"), vec(support["surface_relative_velocity_world_m_s"]), rtol=3e-6, atol=3e-6
            )
            and np.allclose(
                normal / np.linalg.norm(normal), vec(support["normal_world_unit"]), rtol=3e-6, atol=3e-6
            ),
            "Jolt contact aggregate",
        )
    else:
        require(
            not support["engine_contact_ids"]
            and all(
                support[name] is None
                for name in ("point_world_m", "normal_world_unit", "surface_relative_velocity_world_m_s")
            ),
            "Inactive Jolt support",
        )


def godot(packet, s):
    t = s["tick"]
    m = packet["morphology"]
    spec = m["morphology_spec"]
    incoming = {b["id"]: b for b in s["segments"]}
    require(len(s["segments"]) == len(incoming) == 9, "Incomplete Jolt body population")
    poses = {}
    frames = {}
    for name in m["ordered_body_ids"]:
        b = incoming[name]
        R, orient = rotation(b["q"])
        frames[name] = np.asarray(vec(b["p"])), R
        poses[name] = dict(
            body_id=name,
            pose_world=dict(position_m=vector(b["p"]), orientation_xyzw=orient),
            twist_world=dict(
                linear_velocity_m_s=vector(vec(b["v"])), angular_velocity_rad_s=vector(vec(b["w"]))
            ),
        )

    def point(name, r):
        p, R = frames[name]
        return p + R @ np.array(vec(r))

    sites = {row["contact_site_id"]: row for row in spec["contact_sites"]}
    observations = []
    contacts = []
    location = {}
    for key, q in zip(m["ordered_contact_site_ids"], s["feedback"], strict=True):
        a = sites[key]
        b = a["body_id"]
        witnessed_contact(b, incoming[b], q, t)
        contact = q["contact"]
        require(contact["contact_site_id"] == q["controller"]["contact_site_id"] == key, "Jolt foot order")
        observations.append(q["controller"])
        contacts.append(contact)
        location[key] = contact["point_world_m"] or vector(point(b, a["local_center_m"]))
    joints = []
    kinematics = []
    for data, j, a in zip(s["hinges"], spec["joints"], spec["actuators"], strict=True):
        require(j["joint_id"] == a["joint_id"] == data["id"], "Jolt hinge order")
        parent = j["parent_body_id"]
        anchor = point(parent, j["anchor_parent_m"])
        actual = point(j["child_body_id"], j["anchor_child_m"])
        axis = frames[parent][1] @ vec(j["axis_parent_unit"])
        (key,) = [
            l["ordered_contact_site_ids"][0]
            for l in spec["limbs"]
            if j["joint_id"] in l["ordered_joint_ids"]
        ]
        kinematics.append(
            dict(
                actuator_id=a["actuator_id"],
                contact_site_id=key,
                joint_anchor_world_m=vector(anchor),
                joint_axis_world_unit=vector(axis / np.linalg.norm(axis)),
                endpoint_world_m=location[key],
            )
        )
        joints.append(
            dict(
                joint_id=data["id"],
                position_rad=data["angle"],
                velocity_rad_s=data["rate"],
                anchor_error_m=float(np.linalg.norm(actual - anchor)),
                validity=dict(position=True, velocity=True, anchor_error=True),
            )
        )
    forward = vector([1.0, 0.0, 0.0])
    common = dict(
        semantic_step=t, gravity_world_m_s2=vector([0.0, -9.8, 0.0]), adapter_capability_sha256=CAPABILITY
    )
    torso = poses["torso"]
    state = dict(
        **common,
        schema_version="sporespore_state_frame_v1",
        sample_time_s=t * bridge.CONTROLLER_DT_S,
        base_pose_world=torso["pose_world"],
        base_twist_world=torso["twist_world"],
        ordered_joint_observations=joints,
        ordered_contact_observations=observations,
        previous_applied_actuation=None,
        task_frame=dict(
            origin_world_m=vector([0.0, rounded(packet["height"]), 0.0]),
            forward_axis_world_unit=forward,
            lateral_axis_world_unit=vector([0.0, 0.0, 1.0]),
            up_axis_world_unit=vector([0.0, 1.0, 0.0]),
            reference_yaw_rad=0.0,
        ),
    )
    support = dict(
        **common,
        schema_version="sporespore_stability_state_v2",
        ordered_body_states=list(poses.values()),
        ordered_support_contacts=contacts,
        support_plane_forward_world_unit=forward,
    )
    return state, support, kinematics


def profile(arm):
    base = json.loads((D / "creature_breadth_v1.json").read_bytes())["population_spec"]
    (candidate,) = [a for a in base["profiles"] if a["id"] == arm]
    require(
        arm in ("baseline", "joint_population_27") and (candidate["factor"] is None) == (arm == "baseline"),
        "Unknown feedback candidate",
    )
    return candidate


def feedback(packet, snapshot):
    host = packet["host"]
    if host == "godot_jolt":
        channels = godot(packet, snapshot)
    else:
        require(host in ("mujoco", "rapier_parry"), "Unrecognized feedback host")
        channels = tuple(snapshot[k] for k in ("state", "stability", "kinematics"))
    state, support, kin = channels
    shape = packet["morphology"]
    contacts = state["ordered_contact_observations"]
    bases = support["ordered_support_contacts"]
    require(
        state["semantic_step"] == support["semantic_step"] == snapshot["tick"]
        and [v["joint_id"] for v in state["ordered_joint_observations"]] == shape["ordered_joint_ids"]
        and [v["contact_site_id"] for v in contacts]
        == shape["ordered_contact_site_ids"]
        == [v["contact_site_id"] for v in bases]
        and [v["actuator_id"] for v in kin] == shape["ordered_actuator_ids"]
        and all(
            v["presence"] == q["presence"] and v["bears_support"] == q["bears_support"]
            for v, q in zip(contacts, bases, strict=True)
        ),
        "Input feedback binding",
    )
    return state, support, kin


def speed_envelope(packet, delivery, tick):
    """The setup observations have their own limits. Rebind at each live step."""
    ordered = packet["morphology"]["ordered_actuator_ids"]
    resolved = delivery["resolution"]["ordered_commands"]
    mapping = delivery["baseline_mapping"]
    mapped = mapping["ordered_commands"]
    require(
        len(ordered) == 8
        and ordered == [v["actuator_id"] for v in resolved] == [v["actuator_id"] for v in mapped]
        and mapping["semantic_step"] == tick
        and all(v["valid_through_step"] == tick for v in [*resolved, *mapped]),
        "Stale or crossed speed envelope",
    )
    return dict(
        step=tick,
        ids=ordered,
        resolved=[v["maximum_target_speed_rad_s"] for v in resolved],
        mapped=[v["maximum_host_target_speed_rad_s"] for v in mapped],
    )


def check_speeds(packet, ack, step):
    bounds = ack.get("limits")
    require(
        type(bounds) is dict
        and set(bounds) == {"step", "ids", "resolved", "mapped"}
        and type(bounds["step"]) is int and bounds["step"] == step
        and bounds["ids"] == packet["morphology"]["ordered_actuator_ids"]
        and type(bounds["resolved"]) is list and type(bounds["mapped"]) is list
        and len(bounds["resolved"]) == len(bounds["mapped"]) == len(ack["targets"]) == 8,
        "Invalid active limits",
    )
    motors = packet["morphology"]["morphology_spec"]["actuators"]
    for value, live, mapped, motor in zip(
        ack["targets"], bounds["resolved"], bounds["mapped"], motors, strict=True
    ):
        require(
            type(live) in (float, int) and type(mapped) in (float, int)
            and 0.0 < live == mapped <= motor["maximum_target_speed_rad_s"] <= 3.5
            and abs(value) <= live,
            "Active command outside speed envelope",
        )


def published_bytes(path, deadline):
    """Read an atomically published request. Never retry bad content or extend a deadline."""
    def identity():
        state = path.stat()
        return state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns

    key = identity()
    rejected = []
    try:
        for attempt in range(7):
            require(time.monotonic() < deadline and not path.with_name("abort.txt").exists(), "Aborted or late exchange")
            try:
                opened = path.open("rb")
            except PermissionError as exc:
                # Windows denies a read when another handle disallows sharing.
                code = getattr(exc, "winerror", None)
                if code not in (5, 32, 33) and not (code is None and exc.errno == 13):
                    raise
                rejected.append(dict(attempt=attempt, errno=exc.errno, winerror=code))
                delay = 0.001 * (2**attempt)
                if attempt == 6 or time.monotonic() + delay >= deadline:
                    raise
                time.sleep(delay)
                require(identity() == key, "Exchange file replaced after access failure")
                continue
            # Only a refusal to open can be retried. Once open, even a
            # permission error during the read is a failed exchange.
            with opened:
                raw = opened.read()
            require(
                key == identity() and 0 < len(raw) == key[2] and time.monotonic() < deadline
                and not path.with_name("abort.txt").exists(),
                "Unstable or late exchange",
            )
            return raw
    finally:
        if rejected:
            with path.with_suffix(".access.json").open("xb") as log:
                log.write(encode(dict(file=path.name, failures=rejected)) + b"\n")
    raise ValueError("No exchange bytes")


def reply_bytes(packet, ack):
    return encode(tagged(ack) if packet["host"] == "godot_jolt" else ack)


def read_request(raw, packet, tick):
    q = json.loads(raw)
    require(
        set(q) == {"snapshot", "attempt", "cell_id"}
        and q["attempt"] == packet["attempt_id"]
        and q["cell_id"] == packet["cell_id"]
        and type(q["snapshot"]["tick"]) is int
        and q["snapshot"]["tick"] == tick,
        "Unexpected feedback input",
    )
    encode(q)
    return q["snapshot"]


class Session:
    def __init__(self, core, packet):
        self.core = core
        self.packet = packet
        self.index = 0
        desc = dict(
            cell_id=packet["cell_id"], descriptor=packet["descriptor"], profile=profile(packet["arm"])
        )
        self.controller = CreatureController(core, desc, seed=packet["seed"])
        c = self.controller.creature
        require(
            c["compiled"]["morphology"] == packet["morphology"]
            and c["model_xml"] == packet["xml"]
            and c["binding"]["descriptor_sha256"] == packet["descriptor_sha256"],
            "Recompiled input changed",
        )

    def respond(self, s, ticket):
        p = self.packet
        n = self.index
        require(
            type(n) is int
            and type(s["tick"]) is int
            and n == s["tick"]
            and n < p["decisions"]
            and type(ticket) is str
            and len(ticket) == 64
            and set(ticket) <= set("0123456789abcdef"),
            "Policy clock",
        )
        state, support, kin = feedback(p, s)
        obs = dict(
            cell_id=self.controller.cell_id,
            descriptor_sha256=p["descriptor_sha256"],
            model_xml_sha256=self.controller.binding["model_xml_sha256"],
            state=state,
            stability=support,
            kinematics=kin,
        )
        out = self.controller.step(obs)
        delivery = deliver(self.core, out["resolution_request"], p["host"])
        canonical = [
            x["final_canonical_target_velocity_rad_s"] for x in delivery["resolution"]["ordered_commands"]
        ]
        targets = delivery["targets"]
        signed = -1.0 if p["host"] == "godot_jolt" else 1.0
        require(
            encode(out["resolution"]) == encode(delivery["resolution"])
            and match64(out["native_targets"], canonical)
            and match64([v * signed for v in canonical], targets)
            and delivery["baseline_mapping"]["semantic_step"] == n,
            "Host command disagrees with resolution",
        )
        ack = dict(
            limits=speed_envelope(p, delivery, n),
            tick=n,
            cell_id=p["cell_id"],
            attempt=p["attempt_id"],
            engine=p["host"],
            targets=targets,
            canonical=canonical,
            sha256=ticket,
            words=[bits(u) for u in targets],
        )
        check_speeds(p, ack, n)
        self.index += 1
        return dict(command=out, delivery=delivery, reply=ack)

    def close(self):
        self.controller.close()


def check_consumption(snapshot, expected):
    """Bind the host's read to the actual reply, including the last applied command."""
    seen = snapshot.get("consumed_reply_sha256")
    require(
        type(seen) is str and seen == expected
        and (seen == "" if snapshot["tick"] == 0 else len(seen) == 64 and set(seen) <= set("0123456789abcdef")),
        "Host reply digest mismatch",
    )


def conversation(folder, packet, core, child, limit, monitor=None):
    # Never advance from a partial message. The producer owns one file name at
    # each tick. Publish by exclusive create and a same-directory Windows rename.
    if packet.get("schema_version") == "locolemotion_jolt_landing_input_v3":
        from creature_jolt_landing import Session as MeteredLanding
        from creature_jolt_landing_monitor import Monitor
        require(type(monitor) is Monitor and monitor.p is packet, "Missing metered landing feedback")
        policy = MeteredLanding(core, packet)
    elif packet.get("schema_version") == "locolemotion_rapier_landing_input_v2":
        from creature_rapier_landing import Session as Landing
        require(monitor is None, "Unexpected prepared supervisor")
        policy = Landing(core, packet)
    elif packet.get("schema_version") == "locolemotion_wave_ramp_input_v1":
        from creature_wave_ramp import RampSession
        policy = RampSession(core, packet, monitor)
    elif packet.get("schema_version") == "locolemotion_wave_tail_input_v1":
        from creature_wave_tail import TailSession
        policy = TailSession(core, packet, monitor)
    elif packet.get("schema_version") == "locolemotion_neutral_return_input_v1":
        from creature_neutral_return import NeutralSession
        policy = NeutralSession(core, packet, monitor)
    elif packet.get("schema_version") == "locolemotion_reach_return_input_v1":
        from creature_reach_return_session import ReachSession
        policy = ReachSession(core, packet)
    elif packet.get("schema_version") == "locolemotion_plant_return_input_v1":
        from creature_plant_return_session import PlantSession
        policy = PlantSession(core, packet)
    elif packet.get("schema_version") == "locolemotion_timed_return_input_v1":
        from creature_lean_return_session import TimedSession
        policy = TimedSession(core, packet)
    elif packet.get("schema_version") == "locolemotion_lean_return_input_v1":
        from creature_lean_return_session import ReturnSession
        policy = ReturnSession(core, packet)
    elif packet.get("schema_version") == "locolemotion_jolt_lean_input_v1":
        from creature_jolt_lean import LeanSession
        policy = LeanSession(core, packet)
    elif packet.get("schema_version") == "locolemotion_stride_transfer_input_v1":
        from creature_stride_transfer_inputs import StrideSession
        policy = StrideSession(core, packet)
    elif packet.get("feedback_schema") == "locolemotion_signed_feedback_session_v1":
        from creature_signed_inputs import SignedSession
        policy = SignedSession(core, packet)
    else:
        policy = Session(core, packet)
    timer = time.monotonic
    elapsed = 0.0
    observed = []
    receipt = ""
    try:
        with (folder / "control.jsonl").open("xb") as out:
            for tick in range(packet["decisions"] + 1):
                path = folder / f"ask_{tick:04d}.json"
                deadline = min(limit, timer() + (75.0 if not tick else 32.0))
                while not path.is_file():
                    if child.done():
                        child.result()
                        require(path.is_file(), "Child exited before observation")
                        break
                    require(timer() < deadline, "Missing observation")
                    time.sleep(0.0005)
                raw = published_bytes(path, deadline)
                frame = read_request(raw, packet, tick)
                check_consumption(frame, receipt)
                if monitor is not None:
                    monitor.accept(frame, tick, transaction["reply"] if tick else None, receipt)
                # The prepared route retains its raw asks on disk and grades
                # them independently at exit. The launcher needs the count.
                prepared = packet.get("schema_version") in ("locolemotion_rapier_landing_input_v2",
                                                           "locolemotion_jolt_landing_input_v3")
                observed.append(tick if prepared else frame)
                if tick == packet["decisions"]:
                    break
                begin = timer()
                transaction = policy.respond(frame, hashlib.sha256(raw).hexdigest())
                elapsed += timer() - begin
                out.write(encode(transaction) + b"\n")
                out.flush()
                require(out.tell() <= 2**29, "Feedback ledger exceeds declaration")
                pending = folder / f"reply_{tick:04d}.json.writing"
                encoded = reply_bytes(packet, transaction["reply"])
                receipt = hashlib.sha256(encoded).hexdigest()
                with pending.open("xb") as f:
                    f.write(encoded)
                require(timer() < deadline, "Unpublished response expired")
                pending.rename(folder / f"reply_{tick:04d}.json")
        require(policy.index == packet["decisions"], "Incomplete feedback session")
        if monitor is not None:
            monitor.finish()
        return observed, elapsed
    finally:
        policy.close()
