"""Adversarial checks on full-length program delivery and repeated paired decisions."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from audit_gpu_batch_execution import same_bits
import creature_native as native
import creature_comparison as comparison
import creature_opening_amplitude as screen
import creature_amplitude_repeat as trial
import creature_amplitude_reconstruction as score
import check_creature_opening_amplitude as reader
import test_creature_opening_amplitude as old


class Declarations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = (trial.ROUTE, *trial.MAINS)
        cls.main = trial.declaration(trial.MAINS[0])

    def test_round_trip(self):
        for i, file in enumerate(self.files):
            spec = trial.declaration(file)
            self.assertTrue(same_bits(spec, trial.read(file)))
            c = native.declaration(trial.HERE/file)
            self.assertEqual(c.pop("naconmax"), len(c["cells"])*c["naconmax_per_world"])
            self.assertTrue(same_bits(spec, c))
            self.assertEqual((c["repetition"], c["outer_steps"]), (i, 1440 if i else 289))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))
            self.assertIs(comparison.lane(c), trial)
            self.assertEqual(comparison.requires_route(c), bool(i))
            self.assertFalse(any(c[k] for k in native.FLAGS))

    def test_original_panel(self):
        for i, file in enumerate(self.files):
            spec = trial.read(file)
            ref = screen.read(screen.MAIN if i else screen.ROUTE)
            for key in ("cells", "seed", "initial_lateral_velocities_m_s", "controller_component", "selection",
                        "naconmax_per_world", "maximum_trace_bytes_per_stream", "runtime", "readback", "timestep_s"):
                self.assertTrue(same_bits(spec[key], ref[key]))
            roles = reader.identify(spec, i == 0)
            self.assertTrue(same_bits(roles, screen.panel(i == 0)[2]))
            for a, b in zip(roles[::2], roles[1::2], strict=True):
                self.assertEqual((a["index"], a["body"], a["condition"]), (b["index"], b["body"], b["condition"]))
                self.assertNotEqual(a["start"], b["start"])

    def test_source_and_safety(self):
        files = trial.dependencies()
        self.assertEqual(len(files), len(set(files)))
        self.assertTrue(all(p.is_file() for p in files))
        for file in (*self.files, trial.PLAN, trial.PRIOR, "test_creature_amplitude_repeat.py"):
            self.assertIn(trial.HERE/file, files)
        for file in self.files:
            self.assertEqual(native.gates(trial.read(file)), native.gates(self.main))

    def test_identity_refusals(self):
        with self.assertRaises(ValueError):
            trial.declaration(screen.MAIN)
        for file in self.files:
            spec = trial.read(file)
            spec.pop("study")
            with self.assertRaises(ValueError):
                comparison.validate(spec, trial.HERE/file)
            with self.assertRaises(ValueError):
                comparison.validate(dict(spec, campaign_id="elsewhere"), trial.HERE/file)

    def test_scope_refusals(self):
        for key, value in (("outer_steps", 288), ("repetition", True), ("repetition", 2), ("seed", 1062260),
                           ("maximum_worlds_per_batch", 4), ("safety_controls", self.main["safety_controls"][:-1]),
                           ("cells", self.main["cells"][::-1]), ("maximum_trace_bytes_per_stream", 2**29),
                           ("capture_mode", "compact_v1"), ("maximum_reader_wall_seconds", 3601)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.validate(dict(self.main, **{key: value}))

    def test_predecessor(self):
        prior = trial.read(trial.PRIOR)
        for change in (dict(source_commit="a"*40), dict(release_authority=True),
                       dict(comparison=dict(prior["comparison"], leads=[4, 6]))):
            with patch.object(trial, "read", lambda p: dict(prior, **change) if p == trial.PRIOR else screen.read(p)):
                with self.assertRaises(ValueError):
                    trial.validate(self.main)

    def test_wrong_design(self):
        with patch.object(trial, "DESIGN_SHA", "0"*64), self.assertRaises(ValueError):
            trial.validate(self.main)

    def test_all_program_ticks(self):
        for arm in range(8):
            for t in range(1440):
                x = trial.Cell.amplitude_at(arm, t)
                self.assertEqual(x, reader.amplitude(arm, t, full=True))
                if t < 288:
                    self.assertEqual(x, screen.level(arm, t))
                if t >= 136:
                    self.assertEqual(x, (.25 if arm == 4 else .625 if arm == 6 else 1.))
        self.assertIs(trial.Batch.Controller, trial.Cell)
        self.assertIs(trial.Probe.Controller, trial.Cell)

    def test_no_horizon_leak(self):
        for i, t in ((0, 1440), (4, True), (-1, 0), (0, -1), (8, 136), (True, 73)):
            with self.assertRaises(ValueError):
                trial.level(i, t)
            with self.assertRaises(AssertionError):
                reader.amplitude(i, t, full=True)
        with self.assertRaises(ValueError):
            screen.level(4, 288)
        with self.assertRaises(AssertionError):
            reader.amplitude(4, 288)


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder, cls.data, cls.audit = old.simulation_free(trial.ROUTE)

    def test_full_pilot(self):
        result = trial.coverage(self.folder, self.data, self.audit)
        self.assertEqual((result["controller_rows"], result["reference_checked"]), (4624, 4624))
        self.assertEqual(len(result["delivery"]), 16)

    def test_last_new_command(self):
        items = self.folder.items.copy()
        key = "/native/batch_004/controller.jsonl"
        records = items[key].splitlines()
        row = json.loads(records[-1])
        self.assertEqual(row["outer_step"], 288)
        row["request"]["command"]["gait_amplitude"] = 1.
        records[-1] = json.dumps(row).encode()
        items[key] = b"\n".join(records)+b"\n"
        with self.assertRaises(ValueError):
            trial.coverage(old.MemoryStream(items), self.data, self.audit)

    def test_unmatched_slot(self):
        a = deepcopy(self.audit)
        a["batches"][1]["cell_indices"].reverse()
        with self.assertRaises(ValueError):
            trial.coverage(self.folder, self.data, a)

    def test_short_pilot(self):
        with self.assertRaises(ValueError):
            trial.coverage(self.folder, self.data, dict(self.audit, controller_rows_replayed=16*288))

    def test_final_solve(self):
        items = self.folder.items.copy()
        key = "/native/batch_007/trace.jsonl"
        items[key] = items[key].rsplit(b"\n", 2)[0]+b"\n"
        with self.assertRaises(ValueError):
            trial.coverage(old.MemoryStream(items), self.data, self.audit)


def fresh_responses():
    """Small synthetic results with no native construction. Only arm four adds an impaired pair."""
    cases = []
    for i, file in enumerate((trial.ROUTE, *trial.MAINS)):
        spec = trial.declaration(file)
        roles = screen.panel(i == 0)[2]
        length = spec["outer_steps"]
        n = len(roles)
        delivery = [dict(cell_id=r["cell_id"], plans=length, opening=old.hit(0) if r["index"] >= 4 else None,
                         restore=old.hit(73) if r["index"] in (5, 7) else None) for r in roles]
        value = dict(file=file, archive_relative_path="sdk2-"+file[:-5].replace("_", "-")+"-"+str(i)*32,
                     owner_receipt=dict(path="receipt.json", sha256=str(i)*64), source_commit="a"*40,
                     controls_passed=sum(z for _, _, z in native.gates(spec)), artifacts_verified=341,
                     cleanup_reports_verified=len(native.gates(spec))+3, worlds=n, planner_checks=n*length,
                     controller_rows_replayed=n*length, full_rows=n*length, full_samples=n*length*5,
                     native_samples_verified=n*length*5, validation_agreement=True, delivery=delivery,
                     confirmed_gain=False, **dict.fromkeys(trial.NO_CLAIMS, False))
        if not i:
            value["coverage"] = dict(complete=True, worlds=16, matched_repeats=2, matched_return_starts=4,
                                     reference_checked=n*length, delivery=deepcopy(delivery))
            route = dict(archive_relative_path=value["archive_relative_path"], receipt_sha256="0"*64,
                         source_commit="a"*40, artifacts_verified=341, route_worlds=16, coverage_complete=True,
                         physical_acceptance_authority=False)
        else:
            rows = [example(r, r["condition"] == 0 or (r["index"] == 4 and r["body"] == 2)) for r in roles]
            value.update(route_prerequisite=deepcopy(route), episodes=rows, comparison=score.compare(rows))
        cases.append(value)
    return cases


def example(role, serves, *, dx=2., early=.25):
    start = old.sample(role, fail=not serves, dx=dx, early=early)
    return score.full_episode(role, start["metrics"], {} if serves else {"tilt": 7200}, start["through_136"])


def replace(panel, arm, body, power, start, serves, **values):
    for i, r in enumerate(screen.panel(False)[2]):
        if (r["index"], r["body"], r["condition"], r["start"]) == (arm, body, power, start):
            panel["episodes"][i] = example(r, serves, **values)
            panel["comparison"] = score.compare(panel["episodes"])
            return
    raise AssertionError("Missing example case")


class RepeatedPanels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = fresh_responses()

    def setUp(self):
        self.history = deepcopy(self.fixture)

    def decide(self):
        result = trial.compare_repeats(self.history)
        reader.verify_repeats(self.history, result)
        return result

    def test_all_repeats(self):
        for k in range(1, 5):
            trial.check_chain(self.history[:k])
        result = self.decide()
        self.assertEqual(result["survivors"], [4])
        self.assertEqual(result["arms"][4]["common_additions"], [[2, 1]])
        self.assertEqual(result["next_engines"], ["mujoco_cpu", "rapier", "jolt"])
        self.assertFalse(any(result[k] for k in trial.NO_CLAIMS))

    def test_no_majority(self):
        replace(self.history[2], 4, 2, 1, 1, False)
        result = self.decide()
        self.assertEqual(result["survivors"], [])
        self.assertEqual(result["next_engines"], [])
        self.assertEqual(result["arms"][4]["met_rule"], [True, False, True])
        self.assertEqual(result["arms"][4]["agreement"], 11)

    def test_distinct_additions(self):
        for s in range(2):
            replace(self.history[1], 4, 2, 1, s, False)
            replace(self.history[1], 4, 4, 1, s, True)
        result = self.decide()
        self.assertEqual((result["survivors"], result["arms"][4]["common_additions"]), ([4], []))

    def test_preserve_all_controls(self):
        for s in range(2):
            replace(self.history[3], 1, 19, 1, s, True)
        result = self.decide()
        self.assertEqual(result["survivors"], [])
        self.assertEqual(result["control_pair_disagreement"][2], [[19, 1]])
        self.assertEqual(result["arms"][4]["lost"][2], [[19, 1]])

    def test_no_control_claim(self):
        for s in range(2):
            replace(self.history[3], 3, 2, 1, s, True)
        self.assertEqual(self.decide()["survivors"], [])

    def test_every_survivor(self):
        for p in self.history[1:]:
            for i in (5, 6, 7):
                for s in (0, 1):
                    replace(p, i, 4, 1, s, True)
        self.assertEqual(self.decide()["survivors"], [4, 5, 6, 7])

    def test_early_progress_only(self):
        replace(self.history[1], 4, 2, 1, 0, True, dx=.2, early=.2)
        result = self.decide()
        self.assertEqual(result["survivors"], [])
        self.assertEqual(result["arms"][4]["missed_progress"][0], [[2, 1]])

    def test_backward_overall(self):
        replace(self.history[1], 4, 2, 1, 0, True, dx=0., early=-.1)
        self.assertEqual(self.decide()["survivors"], [])

    def test_stall_on_one_of_two_additions(self):
        for s in (0, 1):
            replace(self.history[2], 4, 4, 1, s, True, dx=.1)
        self.assertEqual(self.decide()["survivors"], [])

    def test_signed_common_tracking(self):
        replace(self.history[1], 4, 2, 0, 0, True, dx=2.4)
        result = self.decide()
        matched = result["arms"][4]["matched_tracking"][0][1]
        self.assertEqual(len(matched["starts"]), 6)
        self.assertNotIn([2, 1, 0], matched["starts"])
        self.assertLess(matched["velocity_error_m_s"]["mean"], 0.)
        self.assertLess(matched["post_velocity_error_m_s"]["mean"], 0.)

    def test_empty_common_tracking(self):
        for b in (2, 4, 19):
            for s in (0, 1):
                replace(self.history[1], 0, b, 0, s, False)
        entry = self.decide()["arms"][4]["matched_tracking"][0][0]
        self.assertEqual(entry["starts"], [])
        self.assertIsNone(entry["post_velocity_error_m_s"]["mean"])

    def test_missing_repeated_or_swapped(self):
        a, b, c, d = self.history
        for bad in ([], [a, b, c], [a, c, b, d], [a, b, c, c], [a, b, c, d, d]):
            with self.assertRaises(ValueError):
                trial.compare_repeats(bad)

    def test_mismatched_provenance(self):
        for key, value in (("validation_agreement", False), ("source_commit", "b"*40), ("planner_checks", 138239),
                           ("full_samples", 691199), ("worlds", 95), ("cleanup_reports_verified", 1),
                           ("controls_passed", 0), ("owner_receipt", self.history[1]["owner_receipt"]),
                           ("release_authority", True), ("confirmed_gain", True)):
            history = [*self.history[:2], dict(self.history[2], **{key: value}), self.history[3]]
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.check_chain(history)

    def test_disconnected_pilot(self):
        self.history[1]["route_prerequisite"]["receipt_sha256"] = "f"*64
        with self.assertRaises(ValueError):
            self.decide()

    def test_late_readback_refusal(self):
        self.history[3]["delivery"][17]["plans"] = 1439
        with self.assertRaises(ValueError):
            self.decide()

    def test_first_invalid_solve(self):
        case = next(x for x in self.history[2]["episodes"] if not x["eligible"])
        self.assertEqual(case["first_veto"], 7200)
        case["first_steps"]["tilt"] += 1
        with self.assertRaises(ValueError):
            self.decide()

    def test_misreported_comparison(self):
        self.history[2]["comparison"]["leads"].append(5)
        with self.assertRaises(ValueError):
            self.decide()

    def test_unpaired_score(self):
        self.history[1]["episodes"][0]["velocity_error_m_s"] = 0.
        with self.assertRaises(ValueError):
            self.decide()

    def test_independent_repeat_rejection(self):
        decision = self.decide()
        for key, value in (("survivors", [4, 5]), ("automatic_adoption", True), ("next_engines", [])):
            with self.assertRaises(AssertionError):
                reader.verify_repeats(self.history, dict(decision, **{key: value}))
        decision["arms"][4]["matched_tracking"][2][2]["post_velocity_error_m_s"]["mean"] = .5
        with self.assertRaises(AssertionError):
            reader.verify_repeats(self.history, decision)


class ReplayWidth(unittest.TestCase):
    """Exercise the exact accounting call that receives the two physical streams."""

    @staticmethod
    def frames(width):
        xml = dict(spec=dict(initial_qpos=[0., 0., .38, 1.]+[0.]*11, force_ranges=[[-2., 2.]]*8),
                   compiled=dict(morphology=dict(morphology_spec=dict(
                       actuators=[dict(maximum_target_speed_rad_s=1.)]*8))))
        tracks = [reader.episode(dict(id=i), xml, 0.) for i in range(width)]
        packets = []
        for i, v in enumerate(tracks):
            samples = [dict(qpos=v["q"][:], qvel=v["v"][:], time_s=(k+1)/600,
                            batch_contacts=width, overflow=0, nefc=1, warnings=[],
                            contacts=[dict(native_index=i, geom=[0, 3])],
                            actuator_force_nm=[1.]*8, joint_force_nm=[1.]*8) for k in range(5)]
            packets.append(dict(schema_version="locolemotion_creature_compact_capture_v1",
                                cell=i, outer_step=0, prepared_time_s=0., binding=dict(id=i),
                                prepared_qpos=v["q"][:], prepared_qvel=v["v"][:],
                                safe_no_actuation=False, native_targets=[0.]*8, samples=samples))
        return packets, tracks

    def assert_invalid(self, raw, live, full):
        with self.assertRaises(AssertionError):
            reader.check_samples(raw, live, 0, 1/600, full=full)

    def test_pair_and_original_width(self):
        for w in (2, 4):
            packets, tracks = self.frames(w)
            reader.check_samples(packets, tracks, 0, 1/600, full=w == 2)
            for t in tracks:
                self.assertEqual(t["t"], 5/600)
                self.assertEqual(t["metrics"]["ground_contact_steps"], 5)
                self.assertEqual(t["metrics"]["nonzero_force_steps"], 5)

    def test_no_width_inference(self):
        for n in (0, 1, 2, 3, 4, 5):
            for full in (True, False):
                if n != (2 if full else 4):
                    self.assert_invalid(*self.frames(n), full)

    def test_incorrect_protocol_type(self):
        for tag in (1, 0, 2, None, "full"):
            self.assert_invalid(*self.frames(2), tag)

    def test_missing_slot_or_record(self):
        for w in (2, 4):
            packets, tracks = self.frames(w)
            self.assert_invalid(packets, tracks[:-1], w == 2)
            self.assert_invalid(packets[:-1], tracks, w == 2)

    def test_slot_identity(self):
        for w in (2, 4):
            packets, tracks = self.frames(w)
            self.assert_invalid(packets[::-1], tracks, w == 2)
            self.assert_invalid(packets, tracks[::-1], w == 2)

    def test_strict_solve_count(self):
        for w in (2, 4):
            for length in (0, 4, 6):
                packets, tracks = self.frames(w)
                packets[-1]["samples"] = packets[-1]["samples"][:1] * length
                self.assert_invalid(packets, tracks, w == 2)

    def test_prepared_continuity(self):
        for w in (2, 4):
            for field in ("prepared_qpos", "prepared_qvel"):
                packets, tracks = self.frames(w)
                packets[-1][field][0] = .125
                self.assert_invalid(packets, tracks, w == 2)

    def test_force_at_last_solve(self):
        for w in (2, 4):
            for field in ("actuator_force_nm", "joint_force_nm"):
                packets, tracks = self.frames(w)
                packets[-1]["samples"][-1][field][7] = 3.
                self.assert_invalid(packets, tracks, w == 2)

    def test_contact_identity_and_capacity(self):
        for w in (2, 4):
            for count in (w, 64*w, 64*w+1):
                packets, tracks = self.frames(w)
                for i, packet in enumerate(packets):
                    sample = packet["samples"][4]
                    sample.update(batch_contacts=count, contacts=[
                        dict(native_index=k, geom=[0, 3]) for k in range(i, count, w)])
                if count == w:
                    packets[1]["samples"][4]["contacts"][0]["native_index"] = 0
                if count != 64*w:
                    self.assert_invalid(packets, tracks, w == 2)
                else:
                    reader.check_samples(packets, tracks, 0, 1/600, full=w == 2)

    def test_second_solve_torso_veto(self):
        for w in (2, 4):
            packets, tracks = self.frames(w)
            packets[-1]["samples"][1]["contacts"][0]["geom"] = [0, 1]
            reader.check_samples(packets, tracks, 0, 1/600, full=w == 2)
            self.assertEqual(tracks[-1]["diagnostics"], {"torso_contact": 2})
            self.assertTrue(all(not t["diagnostics"] for t in tracks[:-1]))

    def test_refuse_old_repeat_contract(self):
        spec = trial.read("creature_amplitude_repeat_route_v1.json")
        for test in (trial.validate, lambda c: native.declaration(trial.HERE/(c["campaign_id"]+".json"))):
            with self.assertRaises(ValueError):
                test(deepcopy(spec))

    def test_missing_refusal_binding(self):
        spec = trial.declaration(trial.ROUTE)
        def wrong(file):
            result = original(file)
            if file == "creature_amplitude_repeat_result_v1.json":
                result["accepted_worlds"] = 16
            return result
        original = trial.read
        with patch.object(trial, "read", side_effect=wrong):
            with self.assertRaises(ValueError):
                trial.validate(spec)


if __name__ == "__main__":
    unittest.main()
