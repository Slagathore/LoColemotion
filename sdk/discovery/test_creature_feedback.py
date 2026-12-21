"""Cross-host feedback controls with trapped constructors and production dispatch."""

from contextlib import ExitStack
from copy import deepcopy
from io import BytesIO
from hashlib import sha256
import math
import unittest
from unittest.mock import patch

import mujoco
import creature_feedback_contract as guard
import creature_feedback_observation as grade
import creature_feedback_session as session
from creature_batch import bridge
from creature_command_observation import assess_one, bits
from creature_command_packet import encode
from creature_feedback_cpu import accept
import test_creature_batch as fixtures
from test_creature_command_route import fixture


def empty_contact(key):
    return dict(
        samples=[],
        point_ids=[],
        callback_count=0,
        contact=dict(
            contact_site_id=key,
            presence=False,
            bears_support=False,
            point_world_m=None,
            normal_world_unit=None,
            surface_relative_velocity_world_m_s=None,
            material_id="godot_jolt_fixture_material",
            adapter_id="godot_jolt_gdextension",
            engine_contact_ids=[],
        ),
        controller=dict(
            contact_site_id=key,
            presence=False,
            bears_support=False,
            normal_load_n=None,
            provenance=dict(
                adapter_id="godot_jolt_gdextension",
                aggregation_rule_id="semantic_floor_bearing",
                quality="qualified_bearing",
                engine_contact_ids=[],
            ),
        ),
    )


def jolt(p, t=0, support=False):
    data = fixture(p)["samples"][t]
    shape = p["morphology"]
    data["feedback"] = [empty_contact(key) for key in shape["ordered_contact_site_ids"]]
    spec = shape["morphology_spec"]
    for idx, entry in enumerate(data["feedback"]):
        entry["callback_count"] = t
        if support:
            name = spec["contact_sites"][idx]["body_id"]
            (f,) = [v for v in data["segments"] if v["id"] == name]
            f.update(ground=True, count=1)
            x, y, z = f["p"]
            sample = dict(local=0, floor=0, n=[0.0, 1.0, 0.0], v=[0.0, 0.0, 0.0], p=[x, 0.0, z])
            ids = [name + "_local_shape_0_floor_shape_0"]
            entry["samples"].append(sample)
            entry["point_ids"] = ids.copy()
            entry["contact"].update(
                presence=True,
                bears_support=True,
                point_world_m=session.vector(sample["p"]),
                normal_world_unit=session.vector(sample["n"]),
                engine_contact_ids=ids,
                surface_relative_velocity_world_m_s=session.vector(sample["v"]),
            )
            entry["controller"].update(presence=True, bears_support=True)
            entry["controller"]["provenance"]["engine_contact_ids"] = ids
    return data


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traps = ExitStack()
        cls.addClassCleanup(cls.traps.close)
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            cls.traps.enter_context(
                patch.object(mujoco, name, side_effect=AssertionError("Unexpected physics"))
            )
        cls.plan = guard.load(guard.PLAN)
        cls.image = guard.controller_image(cls.plan)
        cls.core = bridge.LocomotionCore(cls.image)
        cls.packets = guard.fresh_packets(cls.plan, "1" * 40, True, "test")
        cls.template = fixtures.fixture_methods._fixture(cls.core)["provider_request"]["state"]

    def setUp(self):
        self.p = deepcopy(self.packets[0])
        self.g = deepcopy(self.packets[8])
        self.msg = dict(snapshot=dict(tick=1), cell_id=self.p["cell_id"], attempt=self.p["attempt_id"])

    def test_precise_population(self):
        guard.validate_plan(self.plan)
        self.assertEqual(len(self.packets), 12)
        self.assertEqual([p["cell_id"] for p in self.packets], list(guard.keys()))
        self.assertEqual([p["arm"] for p in self.packets], (guard.ARMS + guard.ARMS[::-1]) * 3)
        self.assertTrue(all(p["decisions"] == 33 and p["attempt_id"] == "test" for p in self.packets))

    def test_full_horizon(self):
        full = guard.fresh_packets(self.plan, "1" * 40, False, "test2")
        self.assertEqual(full, [dict(p, decisions=1440, attempt_id="test2") for p in self.packets])

    def test_changed_scope(self):
        for k, v in (
            ("hosts", []),
            ("seed", 2),
            ("worlds_per_role", 11),
            ("bodies", [2, 0]),
            ("profiles", guard.ARMS[::-1]),
            ("eligibility", dict(guard.SELECTION, maximum_tilt_rad=0.61)),
            ("route_steps", 8),
            ("steps", 18),
            ("gate_only_controls", {}),
            ("release_authority", True),
            ("gates", []),
        ):
            with self.assertRaises(ValueError):
                guard.validate_plan(dict(self.plan, **{k: v}))

    def test_missing_gate(self):
        r = dict(
            zero_world_gate_passed=True,
            safety_controls={k: v for k, _, v in guard.GATES},
            adapter_controls=guard.keys(),
            physical_started=False,
            started_cells=[],
            observations={},
            packets={k: "0" * 64 for k in guard.keys()},
        )
        guard.matches_gate(r)
        for k, v in (
            ("physical_started", True),
            ("started_cells", ["x"]),
            ("observations", {"x": 0}),
            ("packets", {}),
            ("safety_controls", {}),
            ("adapter_controls", {}),
            ("zero_world_gate_passed", False),
        ):
            with self.assertRaises(ValueError):
                guard.matches_gate(dict(r, **{k: v}))

    def test_route_path(self):
        for text in (None, "..", "../outside", self.plan["id"], "sdk2-other-verification-" + "8" * 32):
            with self.assertRaises(ValueError):
                guard.linked_route(self.plan, "0" * 40, text)

    def test_archive_manifest(self):
        with self.assertRaises(ValueError):
            guard.controller_image(dict(self.plan, controller_sha256="1" * 64))

    def test_known_candidate(self):
        with self.assertRaises(ValueError):
            session.profile("joint_population_99")

    def test_live_abi(self):
        seen = set()
        for p in self.packets:
            c = session.Session(self.core, p)
            try:
                obj = fixtures.fixture(c.controller.creature, self.template)
                for step in (0, 1):
                    if p["host"] == "godot_jolt":
                        s = jolt(p, step, step == 1)
                    else:
                        z = fixtures.observation(c.controller, obj, step)
                        s = dict(tick=step, **{k: z[k] for k in ("state", "stability", "kinematics")})
                    token = sha256(encode(s)).hexdigest()
                    reply = c.respond(s, token)
                    ack = reply["reply"]
                    factor = -1 if p["host"] == "godot_jolt" else 1
                    self.assertEqual(ack["words"], [bits(factor * x) for x in ack["canonical"]])
                    self.assertEqual(
                        reply["command"]["resolution"]["fallback_reason"],
                        "provider_absent" if p["arm"] == "baseline" else "none",
                    )
                    self.assertEqual(ack["sha256"], token)
                    if p["host"] == "mujoco":
                        self.assertEqual(accept(p, ack, step, token), ack["targets"])
                    self.assertEqual(ack["tick"], step)
                    seen.add((p["cell_id"], step))
            finally:
                c.close()
        self.assertEqual(len(seen), 24)

    def speed_reply(self, value):
        limits = dict(step=1, ids=self.p["morphology"]["ordered_actuator_ids"], resolved=[3.5]*8, mapped=[3.5]*8)
        x = [0.0]*8
        x[5] = value
        return dict(attempt="test", cell_id=self.p["cell_id"], tick=1, engine="mujoco", targets=x, canonical=x,
                    sha256="q", words=list(map(bits, x)), limits=limits)

    def test_live_higher_than_setup(self):
        ack = self.speed_reply(3.5)
        self.p["frames"][0]["ordered_commands"][5]["maximum_host_target_speed_rad_s"] = 3.0
        self.assertEqual(accept(self.p, ack, 1, "q")[5], 3.5)

    def test_reduced_limit(self):
        ack = self.speed_reply(3.1078674191476674)
        ack["limits"]["resolved"][5] = ack["limits"]["mapped"][5] = 3.0
        with self.assertRaises(ValueError):
            accept(self.p, ack, 1, "q")

    def test_body_limit(self):
        self.p["morphology"]["morphology_spec"]["actuators"][5]["maximum_target_speed_rad_s"] = 3.0
        with self.assertRaises(ValueError):
            accept(self.p, self.speed_reply(3.2), 1, "q")

    def test_bad_envelope(self):
        for key, bad in (("step", 2), ("step", True), ("ids", []), ("resolved", []), ("mapped", [3.0]*8)):
            ack = self.speed_reply(1.0)
            ack["limits"][key] = bad
            with self.assertRaises(ValueError):
                accept(self.p, ack, 1, "q")

    def test_bad_ceiling(self):
        for bad in (-3.5, math.nan, 3.51, False, "3.5", 0.0):
            ack = self.speed_reply(0.0)
            ack["limits"]["resolved"][2] = ack["limits"]["mapped"][2] = bad
            with self.assertRaises(ValueError):
                accept(self.p, ack, 1, "q")

    def test_crossed_setup(self):
        c = session.Session(self.core, self.g)
        self.addCleanup(c.close)
        data = c.respond(jolt(self.g), "4"*64)["delivery"]
        with self.assertRaises(ValueError):
            session.speed_envelope(self.g, data, 1)
        data["baseline_mapping"]["ordered_commands"].reverse()
        with self.assertRaises(ValueError):
            session.speed_envelope(self.g, data, 0)

    def request_file(self):
        from unittest.mock import MagicMock
        from types import SimpleNamespace
        self.enterContext(patch.object(session.time, "sleep"))
        f = MagicMock()
        f.name = "ask_0513.json"
        f.with_name.return_value.exists.return_value = False
        f.stat.return_value = SimpleNamespace(st_dev=1, st_ino=3, st_mtime_ns=7, st_size=2)
        return f

    def test_transient_access(self):
        f = self.request_file()
        f.open.side_effect = [PermissionError(13, "busy"), BytesIO(b"{}")]
        self.assertEqual(session.published_bytes(f, math.inf), b"{}")
        self.assertEqual(f.open.call_count, 2)
        f.with_suffix.return_value.open.assert_called_once_with("xb")

    def test_permanent_access(self):
        f = self.request_file()
        f.open.side_effect = PermissionError(13, "busy")
        with self.assertRaises(PermissionError):
            session.published_bytes(f, math.inf)
        self.assertEqual(f.open.call_count, 7)

    def test_late_access(self):
        f = self.request_file()
        f.open.side_effect = PermissionError(13, "busy")
        with patch.object(session.time, "monotonic", return_value=0):
            with self.assertRaises(PermissionError):
                session.published_bytes(f, .0001)
        self.assertEqual(f.open.call_count, 1)

    def test_replaced_after_conflict(self):
        f = self.request_file()
        state = f.stat.return_value
        other = deepcopy(state)
        other.st_ino += 1
        f.stat.side_effect = [state, other]
        f.open.side_effect = [PermissionError(13, "busy"), BytesIO(b"{}")]
        with self.assertRaises(ValueError):
            session.published_bytes(f, math.inf)
        self.assertEqual(f.open.call_count, 1)

    def test_vanished_after_stat(self):
        f = self.request_file()
        f.open.side_effect = FileNotFoundError("missing")
        with self.assertRaises(FileNotFoundError):
            session.published_bytes(f, math.inf)
        self.assertEqual(f.open.call_count, 1)

    def test_partial_publication(self):
        f = self.request_file()
        f.open.side_effect = [BytesIO(b"{"), BytesIO(b"{}")]
        with self.assertRaises(ValueError):
            session.published_bytes(f, math.inf)
        self.assertEqual(f.open.call_count, 1)

    def test_read_refusal_after_open_is_terminal(self):
        f = self.request_file()
        f.open.return_value.read.side_effect = PermissionError(13, "late read failure")
        with self.assertRaises(PermissionError):
            session.published_bytes(f, math.inf)
        f.open.assert_called_once_with("rb")
        f.with_suffix.assert_not_called()

    def test_abort_after_denial(self):
        f = self.request_file()
        f.with_name.return_value.exists.side_effect = [False,True]
        f.open.side_effect = [PermissionError(13, "busy"), BytesIO(b"{}")]
        with self.assertRaises(ValueError):
            session.published_bytes(f, math.inf)
        f.open.assert_called_once_with("rb")
        f.with_suffix.return_value.open.assert_called_once_with("xb")

    def test_original_route_horizon(self):
        m, p = self.extended()
        with self.assertRaises(ValueError):
            assess_one(m, dict(p, decisions=18), count=33)
        with self.assertRaises(ValueError):
            grade.screen(dict(engine="mujoco"), [None]*19, [None]*18, guard.SELECTION, True)

    def test_message(self):
        self.assertEqual(session.read_request(encode(self.msg), self.p, 1), dict(tick=1))

    def test_stale_or_crossed(self):
        for k, v in (
            ("attempt", "0"),
            ("snapshot", dict(tick=0)),
            ("snapshot", dict(tick=True)),
            ("cell_id", "other"),
            ("extra", True),
        ):
            with self.assertRaises(ValueError):
                session.read_request(encode(dict(self.msg, **{k: v})), self.p, 1)

    def test_response_count(self):
        c = session.Session(self.core, self.g)
        self.addCleanup(c.close)
        c.respond(jolt(self.g), "1" * 64)
        with self.assertRaises(ValueError):
            c.respond(jolt(self.g), "2" * 64)
        with self.assertRaises(ValueError):
            c.respond(jolt(self.g, 1), "")
        self.assertEqual(c.index, 1)

    def test_crossed_joint(self):
        s = jolt(self.g)
        s["hinges"].reverse()
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def test_crossed_contacts(self):
        s = jolt(self.g)
        s["feedback"].reverse()
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def test_crossed_action_sha(self):
        x = dict(
            engine="mujoco",
            targets=[0.0] * 8,
            words=[0] * 8,
            canonical=[0.0] * 8,
            limits=dict(step=0, ids=self.p["morphology"]["ordered_actuator_ids"], resolved=[3.5]*8, mapped=[3.5]*8),
            sha256="A",
            tick=0,
            attempt="test",
            cell_id=self.p["cell_id"],
        )
        accept(self.p, x, 0, "A")
        for k, v in (
            ("engine", "godot_jolt"),
            ("targets", [-0.0] * 8),
            ("targets", [float("inf")] * 8),
            ("tick", 1),
            ("attempt", "x"),
            ("cell_id", "x"),
            ("sha256", "B"),
            ("words", [1] * 8),
        ):
            with self.assertRaises(ValueError):
                accept(self.p, dict(x, **{k: v}), 0, "A")

    def test_active(self):
        s = jolt(self.g, 1, True)
        state, stab, kin = session.feedback(self.g, s)
        self.assertTrue(all(q["presence"] for q in state["ordered_contact_observations"]))
        self.assertEqual(len(kin), 8)
        self.assertTrue(all(z["endpoint_world_m"]["y"] == 0.0 for z in kin))

    def test_unreported_support(self):
        s = jolt(self.g, 1, True)
        s["feedback"][2]["samples"].clear()
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def test_false_provenance(self):
        for name, value in (("callback_count", 0), ("samples", [])):
            s = jolt(self.g, 1, True)
            s["feedback"][1][name] = value
            with self.assertRaises(ValueError):
                session.feedback(self.g, s)

    def test_contact_aggregate(self):
        for k, v in (
            ("p", [0.0, 8.0, 0.0]),
            ("n", [0.0, -1.0, 0.0]),
            ("v", [0.0, 1.0, 0.0]),
            ("floor", 4),
            ("local", 1),
        ):
            s = jolt(self.g, 1, True)
            s["feedback"][0]["samples"][0][k] = v
            with self.assertRaises(ValueError):
                session.feedback(self.g, s)

    def test_invented_load(self):
        s = jolt(self.g, 1, True)
        s["feedback"][1]["controller"]["normal_load_n"] = 1.0
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def test_extra_pose(self):
        s = jolt(self.g)
        s["segments"].append(s["segments"][0])
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def test_empty_quaternion(self):
        s = jolt(self.g)
        s["segments"][0]["q"] = [0.0] * 4
        with self.assertRaises(ValueError):
            session.feedback(self.g, s)

    def extended(self):
        p = self.p
        m = fixture(p)
        frames = m["samples"]
        updates = m["updates"]
        fill = frames[-1]
        for i in range(10):
            row = deepcopy(fill)
            row["tick"] = 9 + i
            frames.append(row)
            for _ in range(5):
                u = deepcopy(updates[-1])
                u.update(before_qpos=fill["qpos"], qpos=fill["qpos"], step=len(updates) + 1)
                updates.append(u)
        time = 0.0
        for i, u in enumerate(updates):
            if i % 5 == 0:
                frames[i // 5]["time_s"] = time
            time += 1 / 600
            u["time_s"] = time
        frames[-1]["time_s"] = time
        m["native_steps"] = 90
        return m, dict(p, targets=p["targets"] + [p["targets"][-1]] * 10)

    def test_extended(self):
        m, p = self.extended()
        rows, r = assess_one(m, p, count=18)
        self.assertTrue(r["eligible"])
        self.assertEqual(len(rows), 19)
        self.assertEqual(r["load"]["observed"], 720)

    def test_wrong_role(self):
        m, p = self.extended()
        for count in (8, 17, 1440):
            with self.assertRaises(ValueError):
                assess_one(m, p, count=count)

    def test_shifted_cpu_time(self):
        m, p = self.extended()
        m["updates"][77]["time_s"] += 1e-15
        with self.assertRaises(ValueError):
            assess_one(m, p, count=18)

    def test_repeated_cpu_time(self):
        m, p = self.extended()
        m["samples"][14]["time_s"] = m["samples"][13]["time_s"]
        with self.assertRaises(ValueError):
            assess_one(m, p, count=18)

    def test_last_motor(self):
        m, p = self.extended()
        m["updates"][-1]["ctrl"][7] = -0.37
        self.assertEqual(assess_one(m, p, count=18)[1]["failed"]["control"], [[90, None]])

    def test_late_force(self):
        m, p = self.extended()
        row = m["updates"][-1]
        row["actuator_force_nm"][7] = row["generalized"][-1] = 1000.0
        row["sensors"][-2:] = [1000.0] * 2
        self.assertEqual(assess_one(m, p, count=18)[1]["failed"]["force"], [[90, 7]])

    def test_unpaired_force_sensor(self):
        m, p = self.extended()
        m["updates"][-1]["sensors"][-1] = 1.0
        with self.assertRaises(ValueError):
            assess_one(m, p, count=18)


class Screens(unittest.TestCase):
    def setUp(self):
        self.initial = dict(
            ground=["foot"], segments=dict(torso=dict(q=[0.0, 0.0, 0.0, 1.0], p=[0.0, 0.25, 0.0]))
        )
        self.cmd = dict(command=dict(resolution=dict(safe_no_actuation=False)))
        self.motor = dict(motors=[dict(impulse=1.0e-9)])

    def arguments(self, host="rapier_parry", route=True):
        n = 33 if route else 1440
        history = [self.initial] * (n + 1)
        m = dict(engine=host, samples=[self.motor] * (n + 1))
        return m, history, [self.cmd] * n, guard.SELECTION, route

    def test_route_not_eligible(self):
        r = grade.screen(*self.arguments())
        self.assertEqual(r["disposition"], "route_only")
        self.assertFalse(r["raw_tracking"])

    def test_measured_force(self):
        m, views, controls, limits, route = self.arguments("mujoco")
        row = dict(
            qpos=[0.0, 0.0, 0.25, 1.0, 0.0, 0.0, 0.0],
            ncon=1,
            actuator_force_nm=[0.1] + [0.0] * 7,
            contacts=[
                dict(
                    geom=[0, 2],
                    world=0,
                    native_index=0,
                    distance_m=0.0,
                    position_m=[0.0] * 3,
                    frame=[0.0] * 9,
                )
            ],
        )
        m.update(updates=[row] * 165, bodies=["world", "torso", "foot"], geom_body=[0, 1, 2])
        check = lambda: grade.screen(m, views, controls, limits, route)
        self.assertEqual(check()["metrics"]["nonzero_force_steps"], 165)
        m["updates"][88] = dict(row, qpos=[0.0, 0.0, 0.24, 1.0, 0.0, 0.0, 0.0])
        self.assertEqual(check()["failures"], dict(height=[89, 600]))
        # The separate low-height row still witnesses one nonzero force.
        row["actuator_force_nm"] = [0.0] * 8
        self.assertEqual(check()["metrics"]["nonzero_force_steps"], 1)
        self.assertEqual(check()["failures"], dict(height=[89, 600]))
        m["updates"][88]["actuator_force_nm"] = [0.0] * 8
        self.assertEqual(check()["metrics"]["nonzero_force_steps"], 0)
        self.assertEqual(check()["failures"], dict(height=[89, 600], no_actuator_force=[165, 600]))

    def test_unobserved_godot(self):
        r = grade.screen(*self.arguments("godot_jolt", False))
        self.assertEqual(r["disposition"], "unknown")
        self.assertIsNone(r["metrics"]["nonzero_force_steps"])

    def test_low_godot(self):
        self.initial["segments"]["torso"]["p"][1] = 0.249
        r = grade.screen(*self.arguments("godot_jolt", False))
        self.assertEqual(r["disposition"], "miss")
        self.assertEqual(r["failures"], dict(height=[1, 120]))
        self.assertEqual(r["unknown"], ["nonzero_force"])

    def test_zero_last_impulse(self):
        self.motor["motors"][0]["impulse"] = 0.0
        self.assertEqual(grade.screen(*self.arguments())["disposition"], "unknown")

    def test_lateral(self):
        m, v, c, q, route = self.arguments(route=False)
        v[240] = deepcopy(self.initial)
        v[240]["segments"]["torso"]["p"] = [0.4, 0.25, -0.1]
        v[-1] = deepcopy(self.initial)
        v[-1]["segments"]["torso"]["p"] = [2.4, 0.25, -0.1]
        r = grade.screen(m, v, c, q, route)
        self.assertEqual(r["disposition"], "eligible")
        self.assertAlmostEqual(r["raw_tracking"]["full"]["error_m_s"], 0.1 / 12)
        self.assertAlmostEqual(r["raw_tracking"]["post_two_seconds"]["error_m_s"], 0.0)

    def test_long_roll(self):
        self.initial["segments"]["torso"]["q"] = [math.sin(0.301), 0.0, 0.0, math.cos(0.301)]
        self.assertEqual(grade.screen(*self.arguments())["failures"], dict(tilt=[1, 120]))

    def test_torso(self):
        self.initial["ground"] = ["torso"]
        self.assertEqual(grade.screen(*self.arguments())["failures"], dict(torso_contact=[1, 120]))

    def test_safe_no_actuation(self):
        self.cmd["command"]["resolution"]["safe_no_actuation"] = True
        self.assertEqual(grade.screen(*self.arguments())["failures"], dict(safe_no_actuation=[0, 120]))

    def test_airborne(self):
        self.initial["ground"] = []
        self.assertEqual(grade.screen(*self.arguments())["failures"], dict(no_ground_contact=[33, 120]))

    def test_incomplete(self):
        m, v, c, q, route = self.arguments()
        for x, y in ((v[:-1], c), (v, c[:-1])):
            with self.assertRaises(ValueError):
                grade.screen(m, x, y, q, route)

    def test_sign_diagnostic(self):
        self.assertEqual(
            grade.differences(dict(canonical=[[0.0]]), dict(canonical=[[-0.0]])), dict(canonical=0)
        )

    def test_crossed_views(self):
        with self.assertRaises(ValueError):
            grade.differences(dict(height=[0.2]), dict(height=[0.2, 0.3]))

    def test_missing_cases(self):
        with self.assertRaises(ValueError):
            grade.summarize([], {}, {}, False)
