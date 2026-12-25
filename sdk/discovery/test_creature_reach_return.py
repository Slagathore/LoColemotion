"""Refuse crossed images, hidden switches, incomplete readback and premature leads."""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import check_creature_reach_return_inputs as audit
from check_creature_stride_transfer_replay import pilot_horizon
import creature_reach_return_inputs as rules
import creature_reach_return_contract as study
import creature_stride_transfer_jobs as jobs
import test_creature_plant_return as previous
from creature_batch import bridge, compile_creature
from creature_command_observation import bits
from creature_command_packet import encode
from creature_plant_return_session import DIAGONAL, THREE, PlantSession
from creature_reach_return_session import Cell, Reach, ReachSession
from run_creature_host_caps import load, sha


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load(study.PLAN)
        cls.rev = cls.plan["source_parent_commit"]
        cls.lib = study.controller_image(cls.plan)
        cls.core = bridge.LocomotionCore(cls.lib)
        cls.panel = rules.build_packets(cls.plan, cls.rev, True, cls.plan["route"], cls.core)
        cls.packet = cls.panel[-1]
        cls.model = compile_creature(cls.core, cls.packet["descriptor"], cls.packet["assignment"]["motor_effectiveness"])

    def reject(self, packet):
        with self.assertRaises((ValueError, KeyError)):
            rules.check_packet(packet, self.model)
        with self.assertRaises((AssertionError, KeyError)):
            audit.binding(packet)

    def test_design_and_gate(self):
        study.validate_plan(self.plan)
        audit.design(self.plan)
        self.assertEqual(sum(x[2] for x in study.GATES), audit.TOTAL)
        self.assertEqual(study.GATES[:-1], study.contact.GATES)

    def test_exact_roles(self):
        for route in (True, False):
            name = self.plan["route" if route else "id"]
            owner = self.panel if route else rules.build_packets(self.plan, self.rev, route, name, self.core)
            rebuilt, profiles, dll = audit.inputs(self.plan, self.rev, route, name)
            self.assertEqual(list(profiles), ["rise_mid"])
            self.assertEqual(dll.resolve(), self.lib)
            self.assertEqual(list(rebuilt), list(study.keys(route)))
            for p, q in zip(owner, rebuilt.values(), strict=True):
                self.assertEqual(encode(p), encode(q))
                self.assertEqual(encode(rules.policy(p)), encode(audit.binding(p)))

    def test_signed_prefix(self):
        for start in (2, 3):
            self.assertEqual(rules.policy(self.panel[start]), rules.policy(self.panel[start+2]))
            self.assertEqual(rules.policy(self.panel[start]), rules.policy(self.panel[start+4]))

    def test_live_session(self):
        for p in self.panel:
            s = ReachSession(self.core, p)
            try:
                self.assertEqual(s.controller.opening, 7)
                self.assertEqual(s.controller.variant, None if "_r7_" in p["cell_id"] else 187)
                with self.assertRaises(ValueError):
                    s.respond(dict(tick=1), "stale")
            finally:
                s.controller.close()

    def test_reject_old_session(self):
        with self.assertRaises(ValueError):
            PlantSession(self.core, self.packet)
        with self.assertRaises(ValueError):
            rules.continuation("plant", 0)

    def test_old_image(self):
        self.reject(dict(self.packet, controller_sha256=study.contact.IMAGE))

    def test_old_schema(self):
        self.assertEqual(pilot_horizon(self.packet, True), 1200)
        with self.assertRaises(AssertionError):
            pilot_horizon(self.packet, False)
        with self.assertRaises(AssertionError):
            pilot_horizon(dict(self.packet, schema_version="unknown"), True)
        self.reject(dict(self.packet, schema_version="locolemotion_plant_return_input_v1"))

    def test_changed_family(self):
        for family in ("lateral_wave", "discovery_stride_200_300_10", None, 128):
            self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], reach_family=family)))

    def test_interval_type_and_length(self):
        for value in (0, 11, 13, 12., True):
            self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], reach_commands=value)))

    def test_controls_cannot_reach(self):
        for packet in self.panel[:-2]:
            self.reject(dict(packet, continuation=dict(packet["continuation"], reach_commands=12)))
            self.reject(dict(packet, continuation=dict(packet["continuation"], reach_family=rules.ARM)))

    def test_warning_and_event(self):
        for key, bad in (("observe", "any"), ("angle_rad", .19), ("monitor_from", 181), ("run_length", 2)):
            self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], **{key: bad})))

    def test_reject_extra_clock(self):
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], fixed_tick=1080)))

    def test_reject_role_clock(self):
        for field, value in (("seed", 1), ("decisions", 1199), ("host", "mujoco"), ("frequency", 600)):
            self.reject(dict(self.packet, **{field: value}))

    def test_test_image_is_the_reach_build(self):
        self.assertEqual(sha(self.lib), audit.IMAGE)
        self.assertEqual(self.lib, Path(os.environ["QUADRUPED_TEST_CORE"]).resolve())
        self.assertEqual(self.lib, Path(os.environ["SPORESPORE_LOCOMOTION_LIBRARY"]).resolve())
        self.assertEqual(os.environ["LOCO_STRIDE_TEST_DESIGN"], self.plan["test_images"]["sweep"]["sha256"])

    def test_wrong_build_receipt(self):
        with self.assertRaises(ValueError):
            study.controller_image(dict(self.plan, build_receipt=load(study.contact.PLAN)["build_receipt"]))

    def test_controller_substitution(self):
        for k in ("controller_sha256", "discovery_image", "build_plan", "build_tree"):
            with self.assertRaises(ValueError):
                study.controller_image(dict(self.plan, **{k: load(study.contact.PLAN)[k]}))

    def test_changed_plan(self):
        for key, value in (("route_worlds", 7), ("main_worlds", 33), ("arms", ["reach"]), ("gates", [])):
            with self.assertRaises(ValueError):
                study.validate_plan(dict(self.plan, **{key: value}))

    def test_missing_reach_source(self):
        trimmed = [q for q in self.plan["source_pins"] if not q["path"].endswith("outer_reach_discovery.rs")]
        self.assertLess(len(trimmed), len(self.plan["source_pins"]))
        with self.assertRaises(ValueError):
            study.validate_plan(dict(self.plan, source_pins=trimmed))
        with self.assertRaises(AssertionError):
            audit.design(dict(self.plan, source_pins=trimmed))

    def test_execution_images(self):
        for name, module, _ in study.GATES[47:]:
            path, expected = study.suite_library(name, module, self.lib, self.plan)
            self.assertEqual(sha(path), expected)
            self.assertEqual(expected, rules.IMAGE if name == "stride-return-reach" else study.contact.IMAGE)

    def test_execution_crossed(self):
        for name, module in (("stride-return-reach", "test_creature_plant_return"), ("bad", "test_creature_reach_return")):
            with self.assertRaises(ValueError):
                study.suite_library(name, module, self.lib, self.plan)

    def test_separate_job(self):
        new = jobs.command("file", "b"*64, 1, lean=True, plant=True, reach=True)
        self.assertIn("creature_reach_return_jobs", new[3])
        self.assertNotEqual(new, jobs.command("file", "b"*64, 1, lean=True, plant=True))
        with self.assertRaises(AssertionError):
            jobs.command("file", "b"*64, 1, lean=True, reach=True)

    def test_entire_gate(self):
        roster = study.keys()
        record = dict(route=True, schema_version=study.ATTEMPT, safety_controls={k:n for k,_,n in study.GATES},
                      runtime_probes={"identity-godot_jolt":study.expected_id(False),
                                      "identity-godot_jolt_metered":study.expected_id(True)},
                      packets=dict.fromkeys(roster, "a"*64), adapter_controls=roster, zero_world_gate_passed=True,
                      physical_started=False, started_cells=[], observations={}, dispositions=dict.fromkeys(roster,"not_started"))
        study.matches_gate(record)
        for k, v in (("schema_version", study.contact.ATTEMPT), ("physical_started", True),
                     ("adapter_controls", study.contact.keys()), ("safety_controls", {}), ("packets", {})):
            with self.assertRaises(ValueError):
                study.matches_gate(dict(record, **{k: v}))


class ReachEvent(unittest.TestCase):
    def fire(self, code="reach", before=DIAGONAL, changed=THREE):
        watch = Reach(code)
        for t in range(200):
            sites = before if t == 184 else changed if t == 185 else THREE
            watch.observe(t, .21, sites)
        self.assertEqual(watch.watch.alert, 184)
        return watch

    def test_exact_interval(self):
        action = self.fire()
        self.assertEqual(action.acquired, 185)
        self.assertEqual([action.variant(t) for t in range(183, 199)], [187, None] + [rules.ARM]*12 + [None, None])

    def test_unchanged_controls(self):
        for code in ("r7", "v187", "return"):
            action = self.fire(code)
            self.assertEqual(action.acquired, 185 if code == "return" else None)
            self.assertEqual(action.variant(185), 187 if code == "v187" else None)

    def test_reject_wrong_diagonal(self):
        self.assertIsNone(self.fire(before=THREE).acquired)

    def test_no_retry_after_wrong_addition(self):
        self.assertIsNone(self.fire(changed=(True, True, False, True)).acquired)

    def test_no_retry_after_dropout(self):
        self.assertIsNone(self.fire(changed=(True, False, False, False)).acquired)

    def test_recrossing_is_not_a_second_event(self):
        event = self.fire()
        for t in range(200, 210):
            event.observe(t, .21, DIAGONAL if t < 205 else THREE)
        self.assertEqual(event.acquired, 185)
        self.assertIsNone(event.variant(205))

    def test_exact_threshold(self):
        action = Reach("reach")
        for t in range(220):
            action.observe(t, .2, DIAGONAL if t < 200 else THREE)
        self.assertIsNone(action.watch.alert)
        self.assertIsNone(action.acquired)

    def test_missing_clock(self):
        action = Reach("reach")
        with self.assertRaises(ValueError):
            action.observe(1, .23, THREE)

    def test_wrong_command(self):
        for a in (128, 108, "reach", "discovery_outer_reach_v2", True):
            with self.assertRaises(ValueError):
                Cell.select_command(7, a, 185)
            with self.assertRaises(AssertionError):
                audit.Cell.select_command(7, a, 185)

    def test_early_and_late_command(self):
        for tick in (184, 1440, 185.0, True):
            with self.assertRaises(ValueError):
                Cell.select_command(7, rules.ARM, tick)
            with self.assertRaises(AssertionError):
                audit.Cell.select_command(7, rules.ARM, tick)

    def test_reciprocal_exit_probe(self):
        for code in ("reach", "return"):
            event = self.fire(code)
            for t in (185, 186, 191, 197):
                active = event.variant(t)
                self.assertEqual(event.alternate(t, active), None if active == rules.ARM else rules.ARM)
            self.assertEqual(event.alternate(198, None), 187)

    def test_controller_memory_and_withdrawal(self):
        event = Reach("reach")
        controller = SimpleNamespace(opening=7, variant=187, probes=())
        for t in range(200):
            event.observe(t, .21, DIAGONAL if t < 185 else THREE)
            event.apply(controller, t)
            self.assertEqual(controller.variant, event.variant(t))
        self.assertIsNone(controller.variant)
        self.assertEqual(controller.probes, (184, 185, 186, 191, 197))

    def test_reject_early_conflicting_output(self):
        event = Reach("reach")
        event.observe(0, .1, DIAGONAL)
        with self.assertRaises(ValueError):
            event.apply(SimpleNamespace(opening=7, variant=None, probes=()), 0)


def synthetic(route=True, *, slots=(6, 7), hit=1148, **kw):
    # Preserve the warning fixture. Only the new active slot and its
    # reciprocal diagnostic change. Every synthetic stream remains local.
    old, rows, logs, _ = previous.fixture(route, hit=hit, **kw)
    packets, histories, signals = [], {}, {}
    command = [.375 if i in slots else .5 for i in range(8)]
    words = list(map(bits, command))
    for packet in old:
        name = packet["cell_id"]
        key = name.replace("_plant_", "_reach_")
        mode = key.split("_")[-2]
        row, streams = rows[name], logs[name]
        continuation = rules.continuation(mode, int(key[-1]))
        packets.append(dict(packet, schema_version=rules.SCHEMA, cell_id=key, continuation=continuation))
        if mode == "reach":
            for t in range(hit, packet["decisions"]):
                active = t < hit + 12
                for field in previous.signal.ISSUED:
                    streams[field][t] = command if active else [.5]*8
                streams["host_words"][t] = words if active else [bits(.5)]*8
                streams["schedule"][t] = int(active)*2
        if mode in ("reach", "return"):
            slot = "measured" if mode == "reach" else "alternative"
            row["activation"]["probes"][-1].update({slot: words[:], "changed": list(slots)})
        signals[key], histories[key] = streams, row
    return packets, histories, signals, route


class Comparison(unittest.TestCase):
    active = "rapier_parry_2_1_7_0_reach_0"
    reference = "rapier_parry_2_1_7_0_return_0"

    def judge(self, panel):
        decision = study.decision(*panel)
        self.assertEqual(encode(decision), encode(previous.independent(panel, decision)))
        return decision

    def test_no_pilot_credit(self):
        out = self.judge(synthetic())
        self.assertTrue(out["route_ready"])
        self.assertTrue(all(q["changed_slots"] == [6, 7] for q in out["matched"]))
        self.assertIsNone(out["assessment"])
        self.assertFalse(out["confirmed_gain"])

    def test_two_required_targets(self):
        for slots in ((7,), (6,), (1, 2), ()):
            self.assertFalse(self.judge(synthetic(slots=slots))["route_ready"])

    def test_no_crossed_probe(self):
        for name in (self.reference, self.active):
            panel = synthetic()
            panel[1][name]["activation"]["probes"][-1]["alternative"][7] = bits(.125)
            self.assertFalse(self.judge(panel)["route_ready"])

    def test_missing_acquisition(self):
        panel = synthetic()
        panel[1][self.active]["activation"]["acquired"] = None
        self.assertFalse(self.judge(panel)["route_ready"])

    def test_needs_withdrawal_input(self):
        self.assertFalse(self.judge(synthetic(hit=1188, returned=1199))["route_ready"])
        self.assertTrue(self.judge(synthetic(hit=1187, returned=1199))["route_ready"])

    def test_delivery_is_required(self):
        panel = synthetic()
        panel[1][self.active].update(delivery_eligible=False, delivery=False)
        self.assertFalse(self.judge(panel)["route_ready"])

    def test_main_success_rule(self):
        out = self.judge(synthetic(False))
        self.assertEqual(out["assessment"]["counts"], {"gain": 4})
        self.assertTrue(out["assessment"]["joint_lead"])
        self.assertEqual(out["assessment"]["continuous_pairs"], 8)
        self.assertFalse(out["confirmed_gain"] or out["physical_acceptance_authority"] or out["release_authority"])

    def test_contact_alone_is_insufficient(self):
        score = self.judge(synthetic(False, planted=1180))["assessment"]
        self.assertTrue(score["contact_lead"])
        self.assertFalse(score["joint_lead"] or score["finite_lead"])

    def test_recontact_is_not_continuous(self):
        panel = synthetic(False)
        panel[1][self.active]["activation"]["contact"].update(first_rr_absent=1150, rr_ticks=2)
        score = self.judge(panel)["assessment"]
        self.assertEqual(score["continuous_pairs"], 7)
        self.assertTrue(score["finite_lead"])
        self.assertFalse(score["joint_lead"])

    def test_clean_control_changes_attribution(self):
        score = self.judge(synthetic(False, returned=None))["assessment"]
        self.assertEqual(score["counts"], {"unknown": 4})
        self.assertFalse(score["joint_lead"])

    def test_mixed_slot_order(self):
        panel = synthetic()
        panel[0].reverse()
        with self.assertRaises(ValueError):
            study.decision(*panel)

    def test_wrong_arm(self):
        panel = synthetic()
        panel[0][-1]["schema_version"] = "locolemotion_plant_return_input_v1"
        with self.assertRaises(ValueError):
            study.decision(*panel)

    def test_independent_grade(self):
        panel = synthetic(False)
        decision = study.decision(*panel)
        decision["assessment"]["joint_lead"] = False
        with self.assertRaises(AssertionError):
            previous.independent(panel, decision)
