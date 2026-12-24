"""Positive and refusal paths for the earlier return and its two replay routes."""

from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check_creature_timed_return_inputs as audit
import check_creature_timed_return_replay as verify
import creature_lean_return_comparison as signal
import creature_lean_return_inputs as packets
import creature_stride_transfer_jobs as jobs
import creature_timed_return_comparison as study
import creature_timed_return_contract as contract
from creature_batch import bridge, compile_creature
from creature_command_observation import bits
from creature_command_packet import encode
from creature_feedback_replay import double
from creature_lean_return_session import ReturnSession, Session, TimedSession
from run_creature_host_caps import load
from test_creature_lean_return import history


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load(contract.PLAN)
        cls.rev = cls.plan["source_parent_commit"]
        cls.core = bridge.LocomotionCore(contract.controller_image(cls.plan))
        cls.panel = packets.build_packets(cls.plan, cls.rev, True, cls.plan["route"], cls.core, timed=True)
        cls.packet = cls.panel[-1]
        cls.model = compile_creature(cls.core, cls.packet["descriptor"], cls.packet["assignment"]["motor_effectiveness"])

    def reject(self, packet):
        with self.assertRaises(ValueError):
            packets.check_packet(packet, self.model, timed=True)
        with self.assertRaises((AssertionError, KeyError)):
            audit.binding(packet)

    def test_previous_design_and_suites(self):
        contract.validate_plan(self.plan)
        audit.design(self.plan)
        self.assertEqual(audit.TOTAL, sum(row[2] for row in contract.GATES))
        self.assertEqual(self.plan["gates"][:-1], load(contract.warning.PLAN)["gates"])

    def test_packets_reconstructed_in_order(self):
        for role in (True, False):
            name = self.plan["route" if role else "id"]
            panel = self.panel if role else packets.build_packets(self.plan, self.rev, role, name, self.core, timed=True)
            rebuilt, profiles, dll = audit.inputs(self.plan, self.rev, role, name)
            self.assertEqual(list(profiles), ["rise_mid"])
            self.assertEqual(dll.resolve(), contract.controller_image(self.plan).resolve())
            self.assertEqual(list(rebuilt), list(contract.keys(role)))
            self.assertEqual(len(panel), 8 if role else 32)
            for p, r in zip(panel, rebuilt.values(), strict=True):
                self.assertEqual(encode(p), encode(r))
                self.assertEqual(encode(packets.policy(p)), encode(audit.binding(p)))

    def test_three_stride_arms_initialize_identically(self):
        for j in (2, 3):
            for k in (j+2, j+4):
                self.assertEqual(packets.policy(self.panel[j]), packets.policy(self.panel[k]))
        for p in self.panel:
            instance = TimedSession(self.core, p)
            try:
                self.assertEqual(instance.controller.opening, 7)
                self.assertEqual(instance.controller.variant, None if p["continuation"]["program"] == "r7" else 187)
                with self.assertRaises(ValueError):
                    instance.respond({"tick": 1}, "stale")
            finally:
                instance.controller.close()

    def test_untimed_path_refuses_new_packets(self):
        with self.assertRaises(ValueError):
            ReturnSession(self.core, self.packet)
        with self.assertRaises(ValueError):
            packets.continuation("advance", 0)
        with self.assertRaises(ValueError):
            packets.check_packet(self.panel[3], self.model)

    def test_fixed_clock_exact_type(self):
        for value in (1079, 1081, 0, "1080", 1080., True, None):
            p = deepcopy(self.packet)
            p["continuation"]["fixed_tick"] = value
            self.reject(p)

    def test_only_advance_has_a_fixed_clock(self):
        for p in self.panel[:-2]:
            self.reject(dict(p, continuation=dict(p["continuation"], fixed_tick=1080)))

    def test_program_integrity(self):
        for key in self.packet["continuation"]:
            changed = deepcopy(self.packet)
            del changed["continuation"][key]
            self.reject(changed)
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], extra=False)))
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], program="return")))
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], response="observe")))

    def test_host_and_image_substitution(self):
        for k,v in (("schema_version", packets.SCHEMA), ("host", "mujoco"), ("jolt_meter", "meter"),
                    ("feedback_schema", "unsigned"), ("engine_sha256", "other"), ("seed", 1),
                    ("controller_sha256", "0"*64), ("decisions", 1200.), ("decisions", 209)):
            self.reject(dict(self.packet, **{k:v}))

    def test_roles_and_step_budget(self):
        self.assertEqual([sum(contract.keys(r).values()) for r in (True, False)], [720, 2880])
        selected = [v[2] for v in packets.schedule(False, timed=True) if v[:2] == (4,1)]
        self.assertEqual(selected, ["r7","v187","return","advance","advance","return","v187","r7"])
        self.assertEqual(self.plan["costs"]["native_steps"], 8*1200+32*1440)

    def test_definition_changes(self):
        for k, v in (("route_steps", 209), ("advance_tick",1081), ("advance_tick",1080.),
                     ("release_authority",True), ("pilot_repetitions",2), ("arms",self.plan["arms"][:-1]),
                     ("route_controls",7200), ("main_worlds",24), ("gates",self.plan["gates"][:-1])):
            p = dict(self.plan, **{k:v})
            with self.subTest(field=k), self.assertRaises(ValueError):
                contract.validate_plan(p)
            with self.assertRaises(AssertionError):
                audit.design(p)

    def test_missing_evidence_pin(self):
        for key in self.plan["reviewed"].values():
            with self.assertRaises(ValueError):
                contract.validate_plan(dict(self.plan, source_pins=[x for x in self.plan["source_pins"] if x != key]))

    def test_rapier_reader_horizons(self):
        for steps in (1200,1440):
            frames = [dict(tick=i, consumed_reply_sha256="") for i in range(steps+1)]
            p = dict(self.packet, decisions=steps)
            self.assertIsNone(verify.reconstruct(p, frames, {}))
            with self.assertRaises(AssertionError):
                verify.reconstruct(p, frames[:-1], {})
            with self.assertRaises(AssertionError):
                verify.reconstruct(p, frames, dict(solved_motors=[]))
            frames[-1]["solved_motors"] = []
            with self.assertRaises(AssertionError):
                verify.reconstruct(p, frames, {})

    def test_reader_turn_order(self):
        frames = [dict(tick=t, consumed_reply_sha256="") for t in range(1201)]
        for t in (False,1,1200):
            frames[0]["tick"] = t
            with self.assertRaises(AssertionError):
                verify.reconstruct(self.packet,frames,{})
        frames[0].update(tick=0, consumed_reply_sha256="prior")
        with self.assertRaises(AssertionError):
            verify.reconstruct(self.packet,frames,{})

    def test_readers_interleave_all_cells(self):
        for role in (True,False):
            ids = list(contract.keys(role))
            self.assertEqual(jobs.divide(ids,role,lean=True,timed=True), [ids[i::4] for i in range(4)])
            with self.assertRaises(AssertionError):
                jobs.divide(ids,role,lean=True)
            with self.assertRaises(AssertionError):
                jobs.divide(ids,role,timed=True)
            with self.assertRaises(AssertionError):
                jobs.divide(ids[:-1],role,lean=True,timed=True)

    def test_separate_partition_entry(self):
        timed = jobs.command("file", "b"*64, 1, lean=True, timed=True)
        self.assertNotEqual(timed,jobs.command("file","b"*64,1,lean=True))
        self.assertIn("creature_timed_return_jobs",timed[3])

    def test_gate_requires_every_packet(self):
        names = contract.keys()
        record = dict(route=True, schema_version=contract.ATTEMPT, safety_controls={k:n for k,_,n in contract.GATES},
                      runtime_probes={"identity-godot_jolt":contract.expected_id(False),
                                      "identity-godot_jolt_metered":contract.expected_id(True)},
                      packets=dict.fromkeys(names, "a"*64), adapter_controls=names, zero_world_gate_passed=True,
                      physical_started=False, started_cells=[], observations={}, dispositions=dict.fromkeys(names,"not_started"))
        contract.matches_gate(record)
        for key,value in (("adapter_controls",contract.warning.keys()), ("schema_version",contract.warning.ATTEMPT),
                          ("physical_started",True), ("safety_controls",{}), ("packets",{})):
            with self.assertRaises(ValueError):
                contract.matches_gate(dict(record,**{key:value}))

class Clocks(unittest.TestCase):
    def simulate(self, start):
        session = object.__new__(TimedSession)
        session.code = "advance"
        session.watch = signal.Watch()
        session.packet = {"decisions": 1200}
        session.controller = SimpleNamespace(opening=7, variant=187, probes=(1080,))
        copy = SimpleNamespace(opening=7, variant=187, probes=(1080,))
        packet = dict(continuation=dict(program="advance",fixed_tick=1080))
        with patch.object(Session, "respond"), patch.object(verify.prior, "reenact"):
            for i in range(1084):
                session.index = i
                body = dict(body_id="torso", orientation_xyzw=[1,0,0,0] if i >= start else [0,0,0,1])
                session.respond(dict(tick=i, snapshot=dict(ordered_bodies=[body])), "t")
                alarm = start+2 if i >= start+2 else None
                self.assertEqual(session.watch.alert, alarm)
                verify.reenact(packet, copy, {}, i, None, None, None, dict(alert=alarm), None)
                self.assertEqual(session.controller.variant, 187 if i < 1080 else None)
                self.assertEqual(copy.variant, session.controller.variant)
                self.assertEqual(copy.probes, session.controller.probes)
                self.assertEqual(copy.probes, (1080,))

    def test_alarm_earlier_than_clock(self):
        self.simulate(185)

    def test_fixed_trigger_without_alarm(self):
        self.simulate(1201)

    def test_same_tick_alarm(self):
        self.simulate(1078)

    def test_later_alarm_no_second_return(self):
        self.simulate(1081)

    def test_reader_refuses_wrong_initial_variant(self):
        packet = dict(continuation=dict(program="advance"))
        ctrl = SimpleNamespace(opening=7, variant=None)
        with self.assertRaises(AssertionError):
            verify.reenact(packet, ctrl, {}, 1080, None, None, None, dict(alert=None), None)


def fixture(route=True, cue=1144, original=1165, returned=1179, earlier=None):
    n = 1200 if route else 1440
    inputs, cases, signals = [], {}, {}
    for body, sign, code, rep in packets.schedule(route, timed=True):
        tag = packets.label(body, sign, code, rep)
        inputs.append(dict(cell_id=tag, attempt_id="test", host="rapier_parry", decisions=n,
                           schema_version=packets.TIMED, continuation=packets.continuation(code,rep,timed=True)))
        end = dict(v187=original,returning=returned,advance=earlier,r7=None)
        row = history(code, n, cue, end["returning" if code == "return" else code])
        cases[tag] = row
        switch = 0 if code == "r7" else cue if code == "return" else 1080 if code == "advance" else None
        family = [int(t >= 181 and (switch is None or t < switch)) for t in range(n)]
        issued = ([.5]*8, [.25]*8)
        targets = [issued[v] for v in family]
        words = [[bits(x) for x in q] for q in issued]
        reads = [words[v] for v in family]
        waves = {k:[0]*(n + int(k != "observed_input")) for k in signal.SENSED}
        waves.update({k:targets[:] for k in signal.ISSUED})
        waves.update(schedule=family,host_words=reads)
        signals[tag] = waves
        clocks = {1080} if code == "advance" or cue is None else {1080, cue}
        row["activation"]["probes"] = [
            dict(tick=t, measured=reads[t][:], alternative=words[1-family[t]][:], changed=list(range(8)))
            for t in sorted(clocks)]
    return inputs, cases, signals, route


def independent(panel, decision):
    packets_, observations, signals, route = panel
    logs = {}
    # Native replay carries binary64 words where the owner has numeric targets.
    common = {v: [double(v)]*8 for v in (.5, .25)}
    for key, stream in signals.items():
        rows = []
        for i in range(len(stream["height"])):
            item = {k:v[i] for k,v in stream.items() if i < len(v)}
            if "schedule" in item:
                for name in ("baseline", "proposal", "canonical", "applied", "delivered"):
                    numbers = item[name]
                    item[name] = common[numbers[0]] if numbers[0] in common and numbers == [numbers[0]]*8 else [
                        double(x) for x in numbers]
            rows.append(item)
        logs[key] = rows
    return verify.certify(None, dict.fromkeys(p["cell_id"] for p in packets_), logs, observations,
                          dict(result=decision, observations=observations), route, {})


class Comparisons(unittest.TestCase):
    EARLY = "rapier_parry_2_1_7_0_advance_0"
    LATE = "rapier_parry_2_1_7_0_return_0"
    ACTIVE = "rapier_parry_2_1_7_0_v187_0"

    def judge(self, panel):
        result = study.decision(*panel)
        self.assertEqual(encode(result), encode(independent(panel, result)))
        return result

    def test_pilot_is_delivery_only(self):
        result = self.judge(fixture())
        self.assertTrue(result["route_ready"])
        self.assertEqual([result["worlds"],result["controls"]], [8,9600])
        self.assertIsNone(result["assessment"])
        self.assertTrue(result["warning"]["route_ready"])
        self.assertTrue(all(x["changed_slots"] == x["against_warning"] == list(range(8)) for x in result["matched"]))

    def test_requires_later_alert(self):
        for cue in (None,1079,1080,1188):
            self.assertFalse(study.decision(*fixture(cue=cue))["route_ready"])
        self.assertTrue(study.decision(*fixture(cue=1081))["route_ready"])

    def test_earlier_intervention_needs_its_own_numeric_change(self):
        for key in (self.ACTIVE,self.LATE,self.EARLY):
            panel = fixture()
            panel[1][key]["activation"]["probes"][0]["alternative"][0] = bits(.125)
            self.assertFalse(study.decision(*panel)["route_ready"])

    def test_signed_zeros_do_not_count(self):
        panel = fixture()
        for key,x,y in ((self.ACTIVE,0.,-0.), (self.LATE,0.,-0.), (self.EARLY,-0.,0.)):
            panel[2][key]["delivered"][1080] = [x]*8
            panel[2][key]["host_words"][1080] = [bits(x)]*8
            panel[1][key]["activation"]["probes"][0].update(measured=[bits(x)]*8,alternative=[bits(y)]*8)
        self.assertFalse(self.judge(panel)["route_ready"])

    def test_all_observed_prefix_fields(self):
        for k in signal.SENSED + signal.ISSUED:
            clock = 1080 if k in signal.SENSED else 1079
            changes = dict.fromkeys(signal.SENSED + signal.ISSUED)
            changes[k] = clock
            self.assertTrue(signal.before(changes,1080), k)
            changes[k] += 1
            self.assertFalse(signal.before(changes,1080), k)

    def test_native_pose_difference_at_return(self):
        panel = fixture()
        panel[2][self.EARLY]["native_sample"][1080] = 99
        self.assertTrue(self.judge(panel)["observed_before_response"])

    def test_early_veto(self):
        self.assertFalse(self.judge(fixture(earlier=1080))["route_ready"])
        self.assertTrue(study.decision(*fixture(earlier=1081))["route_ready"])

    def test_delivery_veto(self):
        panel = fixture()
        panel[1][self.EARLY].update(delivery=False, delivery_eligible=False)
        self.assertFalse(self.judge(panel)["route_ready"])

    def test_omit_or_reorder(self):
        panel = fixture()
        for inputs in (panel[0][:-1],panel[0][::-1],panel[0]+panel[0][:1]):
            with self.assertRaises(ValueError):
                study.decision(inputs,*panel[1:])

    def test_gain_requires_all_repetitions(self):
        result = self.judge(fixture(False))
        self.assertEqual(result["assessment"]["counts"], {"gain":4})
        self.assertEqual(result["warning"]["assessment"]["counts"], {"miss":4})
        self.assertEqual(len(result["comparisons"]),20)
        self.assertEqual(result["controls"],46080)
        self.assertFalse(result["confirmed_gain"] or result["release_authority"] or result["automatic_adoption"])

    def test_one_delayed_tilt_is_a_miss(self):
        panel = fixture(False)
        name = self.EARLY[:-1]+"1"
        panel[1][name]["stride"]["full"] = history("advance",1440,1144,1400)["stride"]["full"]
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"miss":1})

    def test_no_claim_if_warning_is_clean(self):
        self.assertEqual(self.judge(fixture(False,returned=None))["assessment"]["counts"], {"unknown":4})

    def test_no_claim_if_original_is_clean(self):
        self.assertEqual(study.decision(*fixture(False,original=None))["assessment"]["counts"], {"unknown":4})

    def test_no_gain_on_control_tie(self):
        panel = fixture(False)
        panel[1][self.EARLY]["stride"]["full"]["displacement_m"] = 1.
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"miss":1})

    def test_no_credit_for_changed_early_distance(self):
        panel = fixture(False)
        panel[1][self.EARLY]["stride"]["screen"]["displacement_m"] += .01
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"unknown":1})

    def test_replay_rejects_changed_owner_grade(self):
        panel = fixture()
        result = study.decision(*panel)
        result["matched"][0]["advance"] = 1081
        with self.assertRaises(AssertionError):
            independent(panel,result)

    def test_prior_and_incomplete_pilots_cannot_bind(self):
        good = study.decision(*fixture())
        proof = dict(source="pilot")
        with patch.object(contract.stock, "linked_route", return_value=proof):
            with patch.object(contract, "load", return_value=dict(result=good)):
                self.assertEqual(contract.linked_route({}, "rev", "proof"),proof)
            for field,value in (("worlds",6),("controls",7200),("assessment",{}),("route_ready",False),
                                ("warning",dict(good["warning"],route_ready=False)),("matched",good["matched"][:1])):
                with patch.object(contract, "load", return_value=dict(result=dict(good,**{field:value}))):
                    with self.assertRaises(ValueError):
                        contract.linked_route({}, "rev", "proof")
