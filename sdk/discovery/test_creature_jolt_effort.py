"""No-world controls for the two Jolt builds, with synthetic complete callback histories."""

from copy import deepcopy
import hashlib
from io import BytesIO
import math
import struct
from unittest.mock import patch
from pathlib import Path
import check_creature_feedback as checker
import unittest

import creature_jolt_effort as study
import creature_jolt_measurement as primary
import creature_jolt_reconstruction as other
import creature_feedback_observation as grading
import creature_feedback_replay as replay
from creature_feedback_session import reply_bytes
from creature_command_packet import encode


def tagged(value):
    return {"_f64le": struct.pack("<d", value).hex()}


def trace():
    names = [f"joint_{i}" for i in range(8)]
    target = [0., -0., -1., 1., .5, -.5, -.75, .75]
    bits = list(map(other.word, target))
    joints = [dict(joint_id=k) for k in names]
    shape = dict(joints=joints, actuators=[dict(joint_id=k, maximum_impulse_nms=.125) for k in names])
    p = dict(cell_id="godot_jolt_metered_0_baseline", host="godot_jolt", arm="baseline", attempt_id="synthetic",
             decisions=33, targets=[target]*33, target_bits=[bits]*33, godot_caps=[other.word(.125)]*8,
             engine_sha256=primary.ENGINE, jolt_meter="motor_v2", morphology=dict(morphology_spec=shape))
    frames = [dict(tick=0, consumed_reply_sha256="")]
    controls = []
    for t in range(33):
        reply = dict(tick=t, words=bits, targets=target, engine=p["host"], cell_id=p["cell_id"],
                     attempt=p["attempt_id"], canonical=[-v for v in target])
        digest = hashlib.sha256(reply_bytes(p, reply)).hexdigest()
        controls.append(dict(reply=reply, command=dict(resolution=dict(safe_no_actuation=False),
                             request=dict(state=dict(tick=t)), stability={}, kinematics=[])))
        motors = []
        hinges = []
        for i, name in enumerate(names):
            impulse = [-.125, .0625, 0., 0., -.0625, .125, -.015625, .03125][i]
            x = dict(schema=primary.SCHEMA, motor_state="velocity", telemetry_sequence=t+1,
                     captured_during_active_step=True, snapshot_is_current_space_step=True,
                     capture_space_step_sequence=t+20, read_space_step_sequence=t+20, solver_step_s=other.single(1/120),
                     target_angular_velocity_rad_s=-target[i], min_torque_limit_nm=-15., max_torque_limit_nm=15.,
                     signed_motor_impulse_nms=impulse, positive_motor_work_j=.03125, absorbed_motor_work_j=.0625,
                     net_motor_work_j=-.03125)
            motors.append(dict(joint_id=name, ordinal=i, telemetry=x, words=[other.word(x[k]) for k in primary.FIELDS]))
            x.update({k:tagged(x[k]) for k in primary.FIELDS})
            hinges.append(dict(id=name, enabled=True, cap=p["godot_caps"][i], velocity=bits[i], rate=0.,
                               angle=0., limits=[-1., 1.]))
        group = dict(rows=motors, step=t+1, controller_tick=t, reply_sha256=digest)
        frames.append(dict(tick=t+1, consumed_reply_sha256=digest, hinges=hinges, solved_motors=group))
    for f in frames:
        f.setdefault("hinges", deepcopy(hinges))
        f.update(feedback=[], segments=[dict(id="torso", p=[0., .5, 0.], q=[0., 0., 0., 1.],
                                           v=[0.]*3, w=[0.]*3, count=0, ground=False)])
    return p, frames, controls


def synthetic_report(data):
    return dict(solved_motors=data, screen=dict(effort="solved_velocity_motor_impulse",
                disposition="route_only", failures={}),
                delivery=dict(failed={}, load=dict(observed=264, peak_fraction=max(x["peak_fraction"] for x in data["motors"]),
                              measured_impulse_available=True, channel="Solved velocity motor impulse")))


class MotorReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = trace()
        cls.expected = primary.capture(*cls.original)

    def setUp(self):
        self.p, self.frames, self.controls = deepcopy(self.original)
        self.row = self.frames[2]["solved_motors"]["rows"][0]
        self.value = self.row["telemetry"]

    def change(self, key, value):
        self.value[key] = tagged(value) if key in primary.FIELDS else value
        if key in primary.FIELDS:
            self.row["words"][primary.FIELDS.index(key)] = other.word(value)

    def reject(self):
        with self.assertRaises((KeyError, TypeError, ValueError, OverflowError)):
            primary.capture(self.p, self.frames, self.controls)
        with self.assertRaises((KeyError, TypeError, AssertionError, ValueError, OverflowError)):
            other.reconstruct(self.p, self.frames, synthetic_report(self.expected))

    def both(self):
        x = primary.capture(self.p, self.frames, self.controls)
        self.assertEqual(x, other.reconstruct(self.p, self.frames, synthetic_report(x)))
        return x

    def test_mixed_signs_and_caps(self):
        ledger = self.both()
        self.assertEqual(ledger["space_steps"], [20, 52])
        self.assertEqual(ledger["motors"][0]["minimum_nms"], -.125)
        self.assertEqual(ledger["motors"][5]["saturated"], 33)
        self.assertEqual(ledger["motors"][2]["nonzero"], 0)
        self.assertEqual(ledger["motors"][3]["reported_net_j"], -33/32)
        self.assertEqual(ledger["nonzero_steps"], list(range(1, 34)))

    def test_zero_cannot_witness(self):
        for f in self.frames[1:]:
            for row in f["solved_motors"]["rows"]:
                row["telemetry"]["signed_motor_impulse_nms"] = tagged(0.)
                row["words"][4] = 0
        self.assertEqual(self.both()["nonzero_steps"], [])

    def test_wrong_build(self):
        self.p["engine_sha256"] = "0"*64
        self.reject()

    def test_wrong_api(self):
        self.p["jolt_meter"] = "motor_v1"
        self.reject()

    def test_stock_impostor(self):
        self.p["cell_id"] = "godot_jolt_0_baseline"
        self.reject()

    def test_preloaded(self):
        self.frames[0]["solved_motors"] = {}
        self.reject()

    def test_absent_terminal(self):
        self.frames[-1].pop("solved_motors")
        self.reject()

    def test_missing_row(self):
        self.frames[1]["solved_motors"]["rows"].pop()
        self.reject()

    def test_doubled(self):
        self.frames[4] = self.frames[3]
        self.reject()

    def test_skipped(self):
        self.frames.pop(4)
        self.reject()

    def test_crossed(self):
        self.frames[2]["solved_motors"]["rows"].reverse()
        self.reject()

    def test_late(self):
        self.frames[2]["solved_motors"]["controller_tick"] = 0
        self.reject()

    def test_consumed(self):
        self.frames[2]["solved_motors"]["reply_sha256"] = "f"*64
        self.reject()

    def test_shifted(self):
        self.frames[2]["solved_motors"]["step"] = 1
        self.reject()

    def test_foreign_joint(self):
        self.row["joint_id"] = "joint_1"
        self.reject()

    def test_ordinal(self):
        self.row["ordinal"] = 1
        self.reject()

    def test_user_cap(self):
        self.p["godot_caps"][0] += 1
        self.reject()

    def test_descriptor(self):
        self.p["morphology"]["morphology_spec"]["actuators"][0]["maximum_impulse_nms"] = .12
        self.reject()

    def test_disabled(self):
        self.frames[2]["hinges"][0]["enabled"] = False
        self.reject()

    def test_controller_word(self):
        self.frames[2]["hinges"][0]["velocity"] ^= 1
        self.reject()

    def test_mode(self):
        self.value["motor_state"] = "position"
        self.reject()

    def test_old_schema(self):
        self.value["schema"] = primary.SCHEMA[:-1] + "1"
        self.reject()

    def test_stale(self):
        self.value["snapshot_is_current_space_step"] = False
        self.reject()

    def test_passive(self):
        self.value["captured_during_active_step"] = False
        self.reject()

    def test_space_clock(self):
        self.value["read_space_step_sequence"] += 1
        self.reject()

    def test_reused(self):
        self.value["capture_space_step_sequence"] = self.value["read_space_step_sequence"] = 20
        self.reject()

    def test_solver_clock(self):
        self.value["telemetry_sequence"] += 1
        self.reject()

    def test_wrong_period(self):
        self.change("solver_step_s", other.single(1/60))
        self.reject()

    def test_lost_sign(self):
        self.change("target_angular_velocity_rad_s", 0.)
        self.reject()

    def test_torque(self):
        self.change("max_torque_limit_nm", 15.5)
        self.reject()

    def test_asymmetric(self):
        self.change("min_torque_limit_nm", -14.)
        self.reject()

    def test_cap_overrun(self):
        self.change("signed_motor_impulse_nms", other.decode(other.word(.125)+1))
        self.reject()

    def test_work(self):
        self.change("net_motor_work_j", .03125)
        self.reject()

    def test_nan(self):
        self.change("signed_motor_impulse_nms", math.nan)
        self.reject()

    def test_changed_word(self):
        self.row["words"][4] ^= 1
        self.reject()

    def test_aggregate(self):
        self.value["joint_limit_impulse_nms"] = .125
        self.reject()

    def test_untyped_value(self):
        self.value["target_angular_velocity_rad_s"] = -0.
        self.reject()

    def test_hidden_low_bit_change(self):
        self.value["signed_motor_impulse_nms"] = tagged(math.nextafter(-.125, 0.))
        self.reject()

    def test_recomputed_trace_digest(self):
        self.change("signed_motor_impulse_nms", -.0625)
        report = synthetic_report(self.both())
        report["solved_motors"]["trace_sha256"] = self.expected["trace_sha256"]
        with self.assertRaises(AssertionError):
            other.reconstruct(self.p, self.frames, report)

    def test_wrong_reply(self):
        self.controls[1]["reply"]["cell_id"] = "elsewhere"
        with self.assertRaises(ValueError):
            primary.capture(self.p, self.frames, self.controls)

    def test_ordinal_cross_rejected(self):
        self.frames[1]["hinges"].reverse()
        self.reject()

    def test_clocked_differences(self):
        report = synthetic_report(self.expected)
        a = primary.timeline(self.frames, self.controls, report)

        class Packets:
            def __truediv__(part, _):
                return part

            def open(part, mode):
                return BytesIO(b"".join(encode(x)+b"\n" for x in self.controls))

        b = other.streams(Packets(), dict(samples=self.frames), report)
        self.assertEqual({field:[r[field] for r in a if field in r] for field in a[0]}, b)
        self.frames[-1]["hinges"][4]["velocity"] ^= 1
        changed = primary.timeline(self.frames, self.controls, report)
        self.assertEqual([i for i in range(34) if a[i] != changed[i]], [33])
        self.assertNotEqual(a[-1]["parameter"], changed[-1]["parameter"])


class Eligibility(unittest.TestCase):
    def evidence(self, active, valid=True, fall=False):
        p = dict(host="godot_jolt", arm="baseline", decisions=1440)
        if active is not None:
            p["jolt_meter"] = primary.KIND
        samples, states = [], []
        for t in range(1441):
            q = [0., 0., 0., 1.]
            contacts = ["front_left"]
            if t == 1373 and fall:
                contacts.append("torso")
            y = .1 if fall and t == 1350 else .5
            samples.append(dict(ground=contacts, segments=dict(torso=dict(q=q, p=[0., y, 0.]))))
            states.append(dict(height=y, orientation=q, ground=contacts, poses=dict(torso=([0., y, 0.], q))))
        controls = [dict(command=dict(resolution=dict(safe_no_actuation=False)))]*1440
        report = grading.screen(dict(engine="godot_jolt"), samples, controls, study.stock.SELECTION, False, active)
        faults = [] if valid else ["delivery"]
        if active == []:
            faults.append("effort")
        replayed = replay.recount(p, states, dict(samples=[{}]*1441), ["provider_absent"]*1440, None,
                                  "provider_absent", dict(screen=report, delivery=dict(eligible=valid),
                                  delivery_eligible=not faults, gate_failures=faults, observed=1441,
                                  first_nonzero_correction=None, adapted_count=0, profile="baseline",
                                  eligible=not faults and report["disposition"] == "eligible"),
                                  False, None if active is None else dict(nonzero_steps=active))
        return report, replayed

    def test_eligible(self):
        self.assertTrue(self.evidence([1440])[1]["eligible"])

    def test_reliable_zero(self):
        report, second = self.evidence([])
        self.assertEqual(report["failures"], {"no_actuator_force":[1440, 120]})
        self.assertEqual(second["issues"], ["effort"])

    def test_stock_unknown(self):
        _, second = self.evidence(None)
        self.assertFalse(second["eligible"])
        self.assertEqual(second["unknown"], ["nonzero_force"])

    def test_no_effort_repair_of_delivery_failure(self):
        report, second = self.evidence([2, 13], valid=False)
        self.assertEqual(report["disposition"], "eligible")
        self.assertEqual(second["issues"], ["delivery"])
        self.assertFalse(second["eligible"])

    def test_no_effort_repair_of_fall(self):
        for sensor in (None, [3, 1440]):
            report, second = self.evidence(sensor, fall=True)
            self.assertEqual(report["disposition"], "miss")
            self.assertEqual(second["failure"], dict(height=[1350, 120], torso_contact=[1373, 120]))
            self.assertFalse(second["eligible"])


class Roles(unittest.TestCase):
    def test_paired_ids(self):
        self.assertEqual(len(study.keys()), 16)
        self.assertEqual(list(study.keys())[:12], list(study.stock.keys()))
        self.assertEqual(sum(study.keys().values()), 728)

    def test_custom_banner(self):
        sample = "Godot Engine v4.7.stable.custom_build.5b4e0cb0f (2026-06-17 18:46:02 UTC) - https://godotengine.org\nLOCO_MOTOR_IDENTITY {}\n"
        with patch.object(Path, "read_text", return_value=sample), patch.object(Path, "read_bytes", return_value=b""):
            self.assertEqual(checker.marker(Path("."), "identity-godot_jolt_metered", "LOCO_MOTOR_IDENTITY "), {})

    def test_changed_timestamp(self):
        sample = "Godot Engine v4.7.stable.custom_build.5b4e0cb0f (2026-06-17 18:46:03 UTC) - https://godotengine.org\nLOCO_MOTOR_IDENTITY {}\n"
        with patch.object(Path, "read_text", return_value=sample), patch.object(Path, "read_bytes", return_value=b""):
            with self.assertRaises(AssertionError):
                checker.marker(Path("."), "identity-godot_jolt_metered", "LOCO_MOTOR_IDENTITY ")

    def test_wrong_role(self):
        p, _, _ = trace()
        p["host"] = "mujoco"
        with self.assertRaises(ValueError):
            study.host(p)

    def test_distinct_console(self):
        p, _, _ = trace()
        tools = {"Godot_v4.7-stable_win64_console.exe":"stock", "recovery_console":"metered"}
        self.assertEqual(study.runtime(p, tools), ("metered", study.PROBE))
        self.assertEqual(study.runtime(dict(cell_id="godot_jolt_2_baseline"), tools), ("stock", study.stock.PROBE))

    def test_predecessor(self):
        template = study.template()
        self.assertEqual(template["profiles"], ["baseline", "joint_population_27"])
        self.assertEqual(template["eligibility"], study.stock.SELECTION)
        self.assertEqual(template["worker_limit_s"], 900)
        self.assertFalse(any(template[k] for k in ("physical_acceptance_authority", "release_authority",
                                                 "training_data_authority", "equivalence_authority")))

    def test_crossed_api(self):
        record = dict(schema_version=study.ATTEMPT,
                      runtime_probes={"identity-godot_jolt": study.expected_id(False),
                                      "identity-godot_jolt_metered": study.expected_id(True)},
                      safety_controls={k:n for k, _, n in study.GATES}, adapter_controls=study.keys(),
                      zero_world_gate_passed=True, packets=dict.fromkeys(study.keys(), "e"*64),
                      physical_started=False, started_cells=[], observations={})
        study.matches_gate(record)
        record["runtime_probes"]["identity-godot_jolt"]["motor_api"] = True
        with self.assertRaises(ValueError):
            study.matches_gate(record)
