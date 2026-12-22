"""Scalar API, batch, clock, delivery and refusal checks. No simulator."""

from copy import deepcopy
import itertools
import unittest

import check_creature_support_sweep as reader
import creature_stroke_action as action
import creature_support_delivery as delivery
import creature_support_sweep as sweep
import test_creature_batch as fixtures
import test_creature_gait_action as gait


class Stroke(unittest.TestCase):
    setUpClass = classmethod(gait.GaitChecks.setUpClass.__func__)
    setUp = gait.GaitChecks.setUp
    get = gait.GaitChecks.get
    observe = gait.GaitChecks.observe

    def cell(self, index):
        return dict(self.cells[1], cell_id=f"stroke_test_{index}", profile=action.profile(index))

    def first(self, index=207):
        cell = self.cell(index)
        batch = self.get(action.Batch, [cell])
        control, = batch.step(self.observe(batch, 0))
        return cell, control

    def packet(self):
        return self.first()[1]["resolution_request"]["provider_request"]

    def test_distinct(self):
        histories = set()
        for i in range(216):
            p = action.verify(action.profile(i))
            histories.add(tuple(tuple(action.request(t, p)) for t in (0, 24, 54)))
        self.assertEqual(len(histories), 216)

    def test_pilot_exchange_coverage(self):
        cells, _, _ = sweep.panel(sweep.ROUTE)
        pairs = {(c["profile"]["stroke"]["reverse"], c["profile"]["stroke"]["boundary"])
                 for c in cells if "stroke" in c["profile"]}
        self.assertEqual(pairs, set(itertools.product(("hips", "knees", "both"), (24, 54))))
        self.assertEqual(sweep.PILOT_STEPS, 120)

    def test_word_order_and_cap(self):
        p = action.verify(action.profile(0))
        self.assertEqual(action.request(0, p), [-.25]*4 + [.25]*4)
        for i in range(216):
            for t in (0, 35, 72):
                a = action.request(t, action.verify(action.profile(i)))
                self.assertEqual(sorted(a[::2]), [-.25, -.25, .25, .25])
                self.assertEqual(sorted(a[1::2]), [-.25, -.25, .25, .25])

    def test_boundaries(self):
        for i in range(216):
            spec = action.verify(action.profile(i))
            initial = action.request(0, spec)
            for q in (0, 90, 180, 270):
                t = spec["boundary"] + q
                self.assertEqual(action.request(t-1, spec), initial)
                changed = [x != y for x, y in zip(initial, action.request(t, spec), strict=True)]
                self.assertEqual(changed, [spec["reverse"] != "knees", spec["reverse"] != "hips"]*4)
                self.assertEqual(action.request(t, spec), action.request(q+89, spec))
                self.assertEqual(action.request(q+90, spec), initial)

    def test_independent_request(self):
        for i in range(216):
            cell = self.cell(i)
            for t in (0, 23, 24, 53, 54, 89, 90, 114, 179, 234, 287):
                who, proposal, counterfactual = reader.retain_request(cell, t, [0.]*15, {"baseline": [.2]*8})
                self.assertEqual(who, [action.PROVIDER, cell["profile"]["id"]])
                self.assertEqual(proposal, action.request(t, cell["profile"]["stroke"]))
                self.assertEqual(counterfactual, [0.]*8)

    def test_index_type_and_range(self):
        for i in (-1, 216, 1., True, None, "0"):
            with self.assertRaises(ValueError):
                action.profile(i)

    def test_clock(self):
        for t in (-1, 1., True, None, "0"):
            with self.assertRaises(ValueError):
                action.request(t, action.profile(0)["stroke"])

    def test_profile(self):
        p = action.profile(0)
        for change in (dict(id="swap"), dict(factor=1), dict(extra=0), dict(stroke={}),
                       dict(index=10), dict(ordered_coefficients=[1.]*8), dict(support={})):
            with self.assertRaises(ValueError):
                action.verify(dict(p, **change))

    def test_field_aliases(self):
        spec = action.profile(215)["stroke"]
        for k, v in zip(action.FIELDS, ("legs", True, "all", 1., "knee", "54"), strict=True):
            with self.assertRaises(ValueError):
                action.request(0, dict(spec, **{k: v}))
            with self.assertRaises(ValueError):
                action.verify(dict(action.profile(215), stroke=dict(spec, **{k: v})))

    def test_unusable_observations(self):
        state = self.packet()["state"]
        p = action.profile(207)["stroke"]
        for field, member, value in (("ordered_contact_observations", "presence", 1),
                                     ("ordered_joint_observations", "velocity_rad_s", float("nan")),
                                     ("ordered_joint_observations", "joint_id", "changed")):
            s = deepcopy(state)
            s[field][0][member] = value
            with self.assertRaises(ValueError):
                action.request_offsets(self.cells[1]["descriptor"], s, p)
        state["base_pose_world"]["orientation_xyzw"]["w"] = 9.
        with self.assertRaises(ValueError):
            action.request_offsets(self.cells[1]["descriptor"], state, p)

    def test_model(self):
        packet = self.packet()
        for k in ("provider_id", "expected_training_corpus_id", "expected_training_corpus_sha256",
                  "expected_model_id", "expected_model_sha256", "expected_provider_version"):
            with self.assertRaises(ValueError):
                action.propose(self.core, dict(packet, **{k: "changed"}), action.profile(207))
        with self.assertRaises(ValueError):
            action.propose(self.core, packet, action.profile(0))

    def test_command(self):
        packet = self.packet()
        for k in ("valid_through_step", "phase_progression_mode", "speed_class", "desired_heading_rad",
                  "desired_planar_velocity_task_m_s", "gait_amplitude", "gait_family_id"):
            changed = dict(packet, command=dict(packet["command"], **{k: "different"}))
            with self.assertRaises(ValueError):
                action.propose(self.core, changed, action.profile(207))

    def test_envelope(self):
        for k in ("maximum_absolute_correction_rad_s", "maximum_slew_per_step_rad_s", "actuator_id"):
            packet = self.packet()
            packet["safety_envelope"]["ordered_actuator_limits"][0][k] = 9.
            with self.assertRaises(ValueError):
                action.propose(self.core, packet, action.profile(207))

    def test_previous_policy_rejected(self):
        with self.assertRaises(ValueError):
            action.verify(action.shared.profile(0))
        with self.assertRaises(ValueError):
            action.shared.verify(action.profile(0))

    def test_unchanged_references(self):
        a = self.get(action.wave.GaitBatch, self.cells)
        b = self.get(action.Batch, self.cells + [self.cell(0)])
        for t in range(5):
            inputs = self.observe(b, t)
            fixtures.assert_bits(self, a.step(inputs[:3]), b.step(inputs)[:3])

    def test_scalar_batch_and_slew(self):
        cells = [self.cell(i) for i in (0, 67, 141, 172)]
        batch = self.get(action.Batch, cells)
        singles = [self.get(action.Cell, c) for c in cells]
        previous = [[0.]*8 for _ in cells]
        for t in range(120):
            values = self.observe(batch, t)
            actual = batch.step(values)
            fixtures.assert_bits(self, actual, [a.step(s) for a, s in zip(singles, values, strict=True)])
            for i, row in enumerate(actual):
                answer = row["resolution_request"]["provider_response"]
                self.assertEqual(answer["provenance"]["provider_id"], action.PROVIDER)
                self.assertFalse(answer["provenance"]["weights_mutated"])
                offered = [v["canonical_velocity_delta_rad_s"] for v in answer["ordered_corrections"]]
                self.assertEqual(offered, action.request(t, cells[i]["profile"]["stroke"]))
                for j, slot in enumerate(row["resolution"]["ordered_commands"]):
                    x = slot["applied_correction_rad_s"]
                    self.assertLessEqual(abs(x), .25)
                    self.assertLessEqual(abs(x-previous[i][j]), .02000000000001)
                    previous[i][j] = x

    def test_no_support_feedback_leak(self):
        cell, cd = self.first()
        state = cd["request"]["state"]
        settings = cell["profile"]["stroke"]
        expected = action.request_offsets(cell["descriptor"], state, settings)
        state["base_twist_world"]["angular_velocity_rad_s"]["x"] = -4.
        for v in state["ordered_contact_observations"]:
            v["bears_support"] = v["presence"] = not v["presence"]
        self.assertEqual(action.request_offsets(cell["descriptor"], state, settings), expected)

    def test_witness_coverage(self):
        for ix in sweep.PILOT_INDICES:
            profile = action.profile(ix)
            p = profile["stroke"]
            commands = [dict(baseline_canonical_target_velocity_rad_s=.125)]*8
            history = set()
            for tick in range(120):
                offer = action.request(tick, p)
                targets = [v+.125 for v in offer]
                expected = action.delivered(p, tick, commands, offer, targets)
                v = dict(proposed=offer, baseline=[.125]*8)
                self.assertEqual(reader.witness(profile, tick, v, targets), expected)
                history.update(expected)
            self.assertTrue(action.coverage(p, history))
            for mark in history:
                with self.assertRaises(ValueError):
                    action.coverage(p, history-{mark})

    def test_blocked_or_wrong_direction(self):
        p = action.profile(215)["stroke"]
        commands = [dict(baseline_canonical_target_velocity_rad_s=1.)]*8
        request = action.request(0, p)
        for targets in ([1.]*8, [1.+1.e-10]*8, [1.-v for v in request]):
            self.assertFalse(action.delivered(p, 0, commands, request, targets))

    def test_delivery(self):
        cell, row = self.first()
        state = row["request"]["state"]
        q = [0., 0., 0., 1., 0., 0., 0.] + [j["position_rad"] for j in state["ordered_joint_observations"]]
        row.update(outer_step=0, native_observation=dict(qpos=q))
        item = delivery.project(row)
        batch = dict(outer_step=0, prepared_qpos=q, delivery=item,
                     native_targets=[delivery.f32(v) for v in row["native_targets"]],
                     safe_no_actuation=row["resolution"]["safe_no_actuation"])
        motors = [dict(maximum_target_speed_rad_s=v) for v in item["limit"]]
        self.assertEqual(delivery.replay(batch, cell, motors, [0.]*8), item["applied"])
        for key, value in (("source", None), ("source", ["other", item["source"][1]]),
                           ("proposed", [0.]*8), ("applied", [0.]*8), ("reason", "provider_absent")):
            with self.assertRaises(ValueError):
                delivery.replay(dict(batch, delivery=dict(item, **{key: value})), cell, motors, [0.]*8)
        with self.assertRaises(ValueError):
            delivery.replay(dict(batch, outer_step=54), cell, motors, [0.]*8)
