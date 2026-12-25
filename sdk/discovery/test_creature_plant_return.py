"""Signed contact returns from the original opening through both independent readers."""

from copy import deepcopy
import unittest
from unittest.mock import patch

import check_creature_plant_return_inputs as audit
import check_creature_plant_return_replay as verify
import creature_lean_return_comparison as signal
import creature_plant_return_inputs as packets
import creature_stride_transfer_jobs as jobs
import creature_plant_return_comparison as study
import creature_plant_return_contract as contract
from creature_batch import bridge, compile_creature
from creature_command_observation import bits
from creature_command_packet import encode
from creature_feedback_replay import double
from creature_lean_return_session import ReturnSession, TimedSession
from creature_plant_return_session import PlantSession, Cell, Landing, DIAGONAL, THREE, feet
from run_creature_host_caps import load
from test_creature_lean_return import history


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load(contract.PLAN)
        cls.rev = cls.plan["source_parent_commit"]
        cls.core = bridge.LocomotionCore(contract.controller_image(cls.plan))
        cls.panel = packets.build_packets(cls.plan, cls.rev, True, cls.plan["route"], cls.core)
        cls.packet = cls.panel[-1]
        cls.model = compile_creature(cls.core, cls.packet["descriptor"], cls.packet["assignment"]["motor_effectiveness"])

    def reject(self, packet):
        with self.assertRaises((ValueError, KeyError)):
            packets.check_packet(packet, self.model)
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
            panel = self.panel if role else packets.build_packets(self.plan, self.rev, role, name, self.core)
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
            instance = PlantSession(self.core, p)
            try:
                self.assertEqual(instance.controller.opening, 7)
                self.assertEqual(instance.controller.variant, None if p["continuation"]["program"] == "r7" else 187)
                with self.assertRaises(ValueError):
                    instance.respond({"tick": 1}, "stale")
            finally:
                instance.controller.close()

    def test_no_crossed_entry(self):
        for prior in (ReturnSession, TimedSession):
            with self.assertRaises(ValueError):
                prior(self.core, self.packet)
        with self.assertRaises(ValueError):
            packets.continuation("advance", 0)

    def test_wrong_event_or_program(self):
        for feature, value in (("observe","any"),("observe",False),("plant_family",None),
                               ("plant_family",128),("plant_family","discovery_stride_260_420_9")):
            self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], **{feature:value})))

    def test_controls_cannot_act(self):
        for p in self.panel[:-2]:
            self.reject(dict(p, continuation=dict(p["continuation"], plant_family=packets.ARM)))
        for p in self.panel:
            self.reject(dict(p, continuation=dict(p["continuation"], fixed_tick=1080)))

    def test_mixed_reader_rejected(self):
        with self.assertRaises(AssertionError):
            jobs.command("file", "b"*64, 1, lean=True, timed=True, plant=True)
        self.assertNotEqual(jobs.command("file","b"*64,1,lean=True,plant=True),
                            jobs.command("file","b"*64,1,lean=True,timed=True))

    def test_program_integrity(self):
        for key in self.packet["continuation"]:
            changed = deepcopy(self.packet)
            del changed["continuation"][key]
            self.reject(changed)
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], extra=False)))
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], program="return")))
        self.reject(dict(self.packet, continuation=dict(self.packet["continuation"], response="observe")))

    def test_host_and_image_substitution(self):
        for k,v in (("schema_version", "locolemotion_timed_return_input_v1"), ("host", "mujoco"), ("jolt_meter", "meter"),
                    ("feedback_schema", "unsigned"), ("engine_sha256", "other"), ("seed", 1),
                    ("controller_sha256", "0"*64), ("decisions", 1200.), ("decisions", 209)):
            self.reject(dict(self.packet, **{k:v}))

    def test_roles_and_step_budget(self):
        self.assertEqual([sum(contract.keys(r).values()) for r in (True, False)], [768, 3072])
        selected = [v[2] for v in packets.schedule(False) if v[:2] == (4,1)]
        self.assertEqual(selected, ["r7","v187","return","plant","plant","return","v187","r7"])
        self.assertEqual(self.plan["costs"]["native_steps"], 8*1200+32*1440)

    def test_definition_changes(self):
        for k, v in (("route_steps", 209), ("landing",{}), ("gate_only_controls",{"rapier_parry":90}),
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
            self.assertEqual(jobs.divide(ids,role,lean=True,plant=True), [ids[i::4] for i in range(4)])
            with self.assertRaises(AssertionError):
                jobs.divide(ids,role,lean=True)
            with self.assertRaises(AssertionError):
                jobs.divide(ids,role,plant=True)
            with self.assertRaises(AssertionError):
                jobs.divide(ids[:-1],role,lean=True,plant=True)

    def test_separate_partition_entry(self):
        plant = jobs.command("file", "b"*64, 1, lean=True, plant=True)
        self.assertNotEqual(plant,jobs.command("file","b"*64,1,lean=True))
        self.assertIn("creature_plant_return_jobs",plant[3])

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


class Landings(unittest.TestCase):
    def series(self, code="plant", start=DIAGONAL, after=(DIAGONAL, THREE, DIAGONAL)):
        v = Landing(code)
        sequence = [THREE]*184 + [start, *after]
        for t, flags in enumerate(sequence):
            v.observe(t, .21, flags)
        self.assertEqual(v.watch.alert, 184)
        return v

    def test_no_early_plant_or_reversion(self):
        step = self.series()
        self.assertEqual(step.acquired, 186)
        self.assertEqual([step.variant(t) for t in (183,184,185,186,187,1439)], [187,None,None,128,128,128])

    def test_ordinary_return_watches_without_acting(self):
        step = self.series("return")
        self.assertEqual(step.acquired, 186)
        self.assertIsNone(step.variant(186))
        for code, expected in (("r7",None),("v187",187)):
            track = self.series(code)
            self.assertIsNone(track.acquired)
            self.assertEqual(track.variant(186), expected)

    def test_no_rearming(self):
        for mask in range(16):
            start = tuple(bool(mask & (1 << i)) for i in range(4))
            if start != DIAGONAL:
                self.assertIsNone(self.series(start=start).acquired)
            if start not in (THREE, DIAGONAL):
                self.assertIsNone(self.series(after=(start, DIAGONAL, THREE)).acquired)

    def test_no_threshold_equality(self):
        step = Landing("plant")
        for i in range(260):
            step.observe(i, .20, DIAGONAL if i % 2 else THREE)
        self.assertIsNone(step.watch.alert)
        self.assertIsNone(step.acquired)
        self.assertEqual(step.variant(259), 187)

    def test_contact_and_clock_integrity(self):
        with self.assertRaises(ValueError):
            Landing("plant").observe(0, .1, (1,0,0,1))
        with self.assertRaises(ValueError):
            self.series().observe(187, .1, THREE)
        with self.assertRaises(ValueError):
            feet(dict(state=dict(ordered_contact_observations=[])))

    def test_variant_boundary(self):
        for i in (185,1080,1439):
            self.assertEqual(Cell.select_command(7,128,i)[0], packets.ARM)
        for x in [(7,128,184),(7,128,1440),(5,128,185),(7,180,1200),(7,True,266)]:
            with self.assertRaises(ValueError):
                Cell.select_command(*x)

    def test_first_dropout_distinct_from_recontact(self):
        flags = [THREE]*4 + [DIAGONAL]*3 + [(True,False,True,False)] + [THREE]*7
        marks = [dict(feet=sum(1<<i for i,b in enumerate(x) if b)) for x in flags]
        x = study.contact_window(flags, 0)
        self.assertEqual(x, verify.contact(marks, 0))
        self.assertEqual([x["support_ticks"], x["rr_ticks"], x["rr_at_12"]], [4,7,True])

    def test_censored_and_terminal(self):
        for tail in [[], [THREE]*12, [(True,False,True,False)]]:
            flags = [THREE]+tail
            masks = [dict(feet=sum(1<<i for i,b in enumerate(x) if b)) for x in flags]
            x = study.contact_window(flags, 0)
            self.assertEqual(x, verify.contact(masks, 0))
            self.assertEqual(x["rr_ticks"], 1 if len(tail)==1 else None)
        self.assertIsNone(study.contact_window([], None))

    def test_native_reader_excludes_final_boundary(self):
        n = 1200
        for hit in (189,1199,1200):
            source = [dict(consumed_reply_sha256="", tick=i) for i in range(n+1)]
            diagonal = ["front_left_distal", "rear_right_distal"]
            views = [dict(poses={"torso":(None,[.2,0.,0.,.9797958971132712])},
                          ground=diagonal + (["rear_left_distal"] if i>=hit else [])) for i in range(n+1)]
            verify.annotate(views, source, n, dict(continuation=dict(program="plant")))
            self.assertEqual(views[-2]["acquired"], hit if hit<n else None)
            self.assertNotIn("acquired", views[-1])


def fixture(route=True, cue=1144, hit=1148, original=1165, returned=1179, planted=None):
    n = 1200 if route else 1440
    inputs, cases, signals = [], {}, {}
    for body, sign, code, rep in packets.schedule(route):
        tag = packets.label(body, sign, code, rep)
        inputs.append(dict(cell_id=tag, attempt_id="test", host="rapier_parry", decisions=n,
                           schema_version=packets.SCHEMA, continuation=packets.continuation(code,rep)))
        end = {"v187":original, "return":returned, "plant":planted, "r7":None}
        row = history(code, n, cue, end[code])
        cases[tag] = row
        change = code in ("plant", "return")
        family = [int(code!="r7" and t>=181 and (not change or t<cue)) for t in range(n)]
        if code == "plant":
            family[hit:] = [2]*(n-hit)
        issued = ([.5]*8, [.25]*8, [.375]*8)
        targets = [issued[v] for v in family]
        words = [[bits(x) for x in q] for q in issued]
        reads = [words[v] for v in family]
        waves = {k:[0]*(n + int(k != "observed_input")) for k in signal.SENSED}
        waves.update({k:targets[:] for k in signal.ISSUED})
        waves.update(schedule=family,host_words=reads)
        signals[tag] = waves
        if change:
            row["activation"]["probes"].append(dict(tick=hit, measured=reads[hit][:],
                alternative=words[2-family[hit]][:], changed=list(range(8))))
            drop = hit+(13 if code == "plant" else 6)
            sites = [DIAGONAL]*hit + [THREE]*(drop-hit) + [(True,False,True,False)]*(n+1-drop)
            row["activation"].update(acquired=hit, contact=study.contact_window(sites, hit))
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
    PLANT = "rapier_parry_2_1_7_0_plant_0"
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
        self.assertTrue(all(x["changed_slots"] == list(range(8)) for x in result["matched"]))

    def test_requires_same_acquisition_and_followup(self):
        for t in (None, 1188):
            panel = fixture()
            panel[1][self.PLANT]["activation"]["acquired"] = t
            self.assertFalse(self.judge(panel)["route_ready"])
        self.assertFalse(self.judge(fixture(hit=1188, returned=1199))["route_ready"])
        self.assertTrue(self.judge(fixture(hit=1187, returned=1199))["route_ready"])

    def test_return_and_plant_require_reciprocal_probes(self):
        for key in (self.LATE, self.PLANT):
            panel = fixture()
            panel[1][key]["activation"]["probes"][-1]["alternative"][0] = bits(.125)
            self.assertFalse(self.judge(panel)["route_ready"])

    def test_signed_zeros_do_not_count(self):
        panel = fixture()
        for key,x,y in ((self.LATE,0.,-0.), (self.PLANT,-0.,0.)):
            panel[2][key]["delivered"][1148] = [x]*8
            panel[2][key]["host_words"][1148] = [bits(x)]*8
            panel[1][key]["activation"]["probes"][-1].update(measured=[bits(x)]*8,alternative=[bits(y)]*8)
        self.assertFalse(self.judge(panel)["route_ready"])

    def test_all_observed_prefix_fields(self):
        for k in signal.SENSED + signal.ISSUED:
            clock = 1148 if k in signal.SENSED else 1147
            changes = dict.fromkeys(signal.SENSED + signal.ISSUED)
            changes[k] = clock
            self.assertTrue(signal.before(changes,1148), k)
            changes[k] += 1
            self.assertFalse(signal.before(changes,1148), k)

    def test_native_pose_difference_at_return(self):
        panel = fixture()
        panel[2][self.PLANT]["native_sample"][1148] = 99
        self.assertTrue(self.judge(panel)["observed_before_response"])

    def test_early_veto(self):
        self.assertFalse(self.judge(fixture(planted=1148))["route_ready"])
        self.assertTrue(study.decision(*fixture(planted=1149))["route_ready"])

    def test_delivery_veto(self):
        panel = fixture()
        panel[1][self.PLANT].update(delivery=False, delivery_eligible=False)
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

    def test_support_alone_cannot_pass_walking(self):
        result = self.judge(fixture(False, planted=1180))["assessment"]
        self.assertTrue(result["contact_lead"])
        self.assertFalse(result["finite_lead"])

    def test_one_recontact_blocks_continuous_lead(self):
        panel = fixture(False)
        panel[1][self.PLANT]["activation"]["contact"].update(rr_ticks=2, first_rr_absent=1150)
        out = self.judge(panel)["assessment"]
        self.assertEqual(out["continuous_pairs"], 7)
        self.assertFalse(out["contact_lead"])
        self.assertTrue(out["finite_lead"])

    def test_one_delayed_tilt_is_a_miss(self):
        panel = fixture(False)
        name = self.PLANT[:-1]+"1"
        panel[1][name]["stride"]["full"] = history("plant",1440,1144,1400)["stride"]["full"]
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"miss":1})

    def test_no_claim_if_warning_is_clean(self):
        self.assertEqual(self.judge(fixture(False,returned=None))["assessment"]["counts"], {"unknown":4})

    def test_no_claim_if_original_is_clean(self):
        self.assertEqual(study.decision(*fixture(False,original=None))["assessment"]["counts"], {"unknown":4})

    def test_no_gain_on_control_tie(self):
        panel = fixture(False)
        panel[1][self.PLANT]["stride"]["full"]["displacement_m"] = 1.
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"miss":1})

    def test_no_credit_for_changed_early_distance(self):
        panel = fixture(False)
        panel[1][self.PLANT]["stride"]["screen"]["displacement_m"] += .01
        self.assertEqual(self.judge(panel)["assessment"]["counts"], {"gain":3,"unknown":1})

    def test_replay_rejects_changed_owner_grade(self):
        panel = fixture()
        result = study.decision(*panel)
        result["matched"][0]["acquired"] = 1149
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
