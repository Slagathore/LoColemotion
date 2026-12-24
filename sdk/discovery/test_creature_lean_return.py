"""Zero-world controls for a prospective Rapier warning and one-way return."""

from copy import deepcopy
from pathlib import Path
import math
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check_creature_lean_return_inputs as reader
import check_creature_lean_return_replay as verify
import creature_lean_return_comparison as compare
import creature_jolt_reconstruction as meter
import creature_lean_return_contract as contract
import creature_lean_return_inputs as packets
import creature_stride_transfer_jobs as jobs
from creature_batch import bridge, compile_creature
from creature_command_observation import bits, signed_terms
from creature_command_packet import encode
from creature_feedback_observation import screen
from creature_feedback_replay import double
from creature_lean_return_session import Watch, angle, apply, ReturnSession
from creature_stride_transfer_measurement import endpoints
from run_creature_host_caps import load


class Warning(unittest.TestCase):
    @staticmethod
    def run_clock(seq):
        watch = Watch()
        for t in range(182):
            assert watch.observe(t, .21) is None
        return [watch.observe(t,v) for t,v in enumerate(seq,182)]

    def test_first_clock(self):
        self.assertEqual(self.run_clock([.21]*4), [None,None,184,184])

    def test_strict(self):
        above = math.nextafter(.2, 1.)
        self.assertEqual(self.run_clock([above, above, .2, above, above, above]), [None]*5+[187])

    def test_interrupted(self):
        self.assertEqual(self.run_clock([.4, .1, .4, .4, .0, .3, .4]), [None]*7)

    def test_latch(self):
        self.assertEqual(self.run_clock([.3]*3+[.0]*9+[.3]*5), [None]*2+[184]*15)

    def test_skipped_and_repeated_ticks(self):
        for key,value in [(1,.1),(False,.1),(0,math.nan),(0,-1.),(0,3.2)]:
            with self.assertRaises(ValueError):
                Watch().observe(key,value)
        watch = Watch()
        watch.observe(0,.0)
        with self.assertRaises(ValueError):
            watch.observe(0,.0)

    def test_axis_sign_and_norm(self):
        for q in ([.5,0.,0.,math.sqrt(.75)], [0.,0.,-.5,-math.sqrt(.75)]):
            self.assertAlmostEqual(angle(q), math.pi/3)
            self.assertAlmostEqual(angle(dict(zip("xyzw",q))), math.pi/3)
        self.assertEqual(angle([0.,1.,0.,0.]),0.)
        for wrong in ([0.]*4, [0.]*3, [float("inf"),0.,0.,1.], [False,0.,0.,1.], {"x":1.}):
            with self.assertRaises(ValueError):
                angle(wrong)

    def test_return_same_tick_only(self):
        for mode in packets.PROGRAMS:
            ctrl = SimpleNamespace(opening=7, variant=None if mode=="r7" else 187, probes=(181,240),
                                   previous=object(), provider_memory=object(), composition_memory=object(), memory=object())
            state = vars(ctrl).copy()
            for tick in (183,184,185):
                apply(ctrl,mode,184 if tick>=184 else None,tick)
                expected = None if mode=="r7" or (mode=="return" and tick>=184) else 187
                self.assertEqual(ctrl.variant,expected)
                for k in ("previous","provider_memory","composition_memory","memory"):
                    self.assertIs(getattr(ctrl,k), state[k])
            self.assertEqual(ctrl.probes,(181,184,240))

    def test_duplicate_scheduled_probe(self):
        ctrl = SimpleNamespace(opening=7,variant=187,probes=(181,193,240))
        apply(ctrl,"return",193,193)
        self.assertEqual(ctrl.probes,(181,193,240))
        with self.assertRaises(ValueError):
            apply(ctrl,"return",193,193)

    def test_spurious_reset_or_future_cue(self):
        for mode,v,alarm,tick in (("return",None,None,1), ("v187",None,200,200), ("r7",187,None,20),
                                  ("other",187,None,0), ("return",187,185,184), ("v187",187,183,183)):
            with self.assertRaises(ValueError):
                apply(SimpleNamespace(opening=7,variant=v,probes=()),mode,alarm,tick)

    def test_replay_excludes_terminal_and_future(self):
        n = 1200
        for start in (180,182,278,n-3,n-2):
            frames = []
            for i in range(n+1):
                a = .11 if start <= i <= start+2 else 0.
                q = [0.,0.,math.sin(a),math.cos(a)]
                frames.append(dict(poses=dict(torso=[[],q])))
            raw = [dict(consumed_reply_sha256="a", tick=i) for i in range(n+1)]
            verify.annotate(frames, raw, n)
            self.assertNotIn("alert", frames[-1])
            self.assertEqual([s["native_sample"] for s in frames],compare.snapshots(raw))
            first = start+2 if 182 <= start < n-2 else n
            self.assertEqual([s["alert"] for s in frames[:-1]], [None]*first+[first]*(n-first))

    def test_compare_exact_samples_except_reply_ids(self):
        a = dict(consumed_reply_sha256="a", motors=[.1])
        self.assertEqual(compare.snapshots([a]), compare.snapshots([dict(a,consumed_reply_sha256="b")]))
        self.assertNotEqual(compare.snapshots([a]), compare.snapshots([dict(a,motors=[.100001])]))


class ReaderHorizons(unittest.TestCase):
    """Exercise the shared frame check before either serial or worker replay."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = load(contract.PLAN)
        cls.revision = cls.cfg["source_parent_commit"]
        cls.route = reader.inputs(cls.cfg, cls.revision, True, cls.cfg["route"])[0]
        cls.main = reader.inputs(cls.cfg, cls.revision, False, cls.cfg["id"])[0]
        cls.packet = next(iter(cls.route.values()))

    @staticmethod
    def frames(n):
        return [dict(tick=i, consumed_reply_sha256=("f"*64 if i else "")) for i in range(n+1)]

    def refuse(self, packet, frames=None, **report):
        if frames is None:
            frames = self.frames(int(packet["decisions"]))
        with self.assertRaises(AssertionError):
            meter.reconstruct(packet, frames, report)

    def test_both_lengths_reach_rapier(self):
        for n, count, panel in ((1200, 6, self.route), (1440, 24, self.main)):
            frames = self.frames(n)
            self.assertEqual(len(panel), count)
            for cell, p in panel.items():
                with self.subTest(cell=cell, decisions=n):
                    self.assertEqual(p["decisions"], n)
                    self.assertIsNone(meter.reconstruct(p, frames, {}))

    def test_other_lengths_unchanged(self):
        for signed, kind, route in ((False, "unsigned", 33), (True, "signed", 145),
                                     (True, "locolemotion_stride_transfer_input_v1", 209)):
            p = dict(host="rapier_parry", schema_version=kind, cell_id="rapier_parry")
            if signed:
                p.update(feedback_schema="locolemotion_signed_feedback_session_v1")
            for n in (route, 1440):
                self.assertIsNone(meter.reconstruct(dict(p, decisions=n), self.frames(n), {}))
            self.refuse(dict(p, decisions=1200))
            self.refuse(dict(p, decisions=route-1))

    def test_pilot_length_requires_lean_identity(self):
        for key, value in (("host", "godot_jolt"), ("host", "mujoco"), ("schema_version", ""),
                           ("feedback_schema", "unsigned"), ("seed", 0), ("arm", "rise"),
                           ("frequency", 600), ("controller_sha256", "0"*64),
                           ("cell_id", self.packet["cell_id"]+"_0")):
            with self.subTest(field=key, value=value):
                self.refuse(dict(self.packet, **{key:value}))

    def test_main_only_starts_cannot_use_short_streams(self):
        for k, p in self.main.items():
            if k not in self.route:
                with self.subTest(cell=k):
                    self.refuse(dict(p, decisions=1200))
        for n in (33, 145, 209, 1199, 1200.0, 1201, 1439, 1441):
            self.refuse(dict(self.packet, decisions=n))

    def test_no_program_swap(self):
        for p in self.route.values():
            for k, v in (("monitor_from", 181), ("run_length", 2), ("response", "none"),
                         ("angle_rad", 0.19), ("program", "changed"), ("repetition", 1)):
                self.refuse(dict(p, continuation=dict(p["continuation"], **{k:v})))

    def test_exact_tick_sequence(self):
        frames = self.frames(1200)
        self.refuse(self.packet, frames[:-1])
        self.refuse(self.packet, frames + [frames[-1]])
        for tick, change in ((0, {"consumed_reply_sha256":"x"}), (704, {"tick":705}), (1200, {"tick":1199})):
            invalid = frames.copy()
            invalid[tick] = dict(frames[tick], **change)
            self.refuse(self.packet, invalid)

    def test_no_jolt_telemetry_substitution(self):
        for field in ("jolt_meter", "engine_sha256"):
            self.refuse(dict(self.packet, **{field:None}))
        self.refuse(self.packet, solved_motors=[])
        for i in (0, 537, 1200):
            frames = self.frames(1200)
            frames[i]["solved_motors"] = None
            self.refuse(self.packet, frames)

    def test_rehearsal_never_authorizes(self):
        for field, value in (("worker_count", 3), ("serial_required", False),
                              ("old_pilot_authority", True), ("old_main_permission", True),
                              ("transfer_of_grade", True)):
            change = dict(self.cfg, reader_repair=dict(self.cfg["reader_repair"], **{field:value}))
            with self.assertRaises(ValueError):
                contract.original_design(change)
            with self.assertRaises(AssertionError):
                reader.correction(Path("."), change)

    def test_no_substitutions_for_sealed_controls(self):
        for field, value in (("route_worlds", 5), ("arms", ["r7","return"]),
                              ("trigger", dict(self.cfg["trigger"], minimum_lead=11)),
                              ("eligibility", {})):
            change = dict(self.cfg, **{field:value})
            with self.assertRaises(ValueError):
                contract.original_design(change)
            with self.assertRaises(AssertionError):
                reader.correction(Path("."), change)


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load(contract.PLAN)
        cls.core = bridge.LocomotionCore(contract.controller_image(cls.cfg))
        cls.rev = cls.cfg["source_parent_commit"]
        cls.pilot = packets.build_packets(cls.cfg,cls.rev,True,cls.cfg["route"],cls.core)
        cls.example = cls.pilot[-1]
        cls.model = compile_creature(cls.core,cls.example["descriptor"],cls.example["assignment"]["motor_effectiveness"])

    def test_prospective(self):
        contract.validate_plan(self.cfg)
        reader.design(self.cfg)
        self.assertEqual(reader.TOTAL,sum(g[-1] for g in contract.GATES))

    def test_independent_bytes(self):
        for role in (True,False):
            name = self.cfg["route" if role else "id"]
            panel = self.pilot if role else packets.build_packets(self.cfg,self.rev,role,name,self.core)
            other, profiles, image = reader.inputs(self.cfg,self.rev,role,name)
            self.assertEqual(list(profiles),["rise_mid"])
            self.assertEqual(image.resolve(),contract.controller_image(self.cfg).resolve())
            self.assertEqual([v["cell_id"] for v in panel],list(other))
            for expected, p in zip(other.values(),panel,strict=True):
                self.assertEqual(encode(expected),encode(p))
                self.assertEqual(encode(reader.binding(p)),encode(packets.policy(p)))

    def test_session_and_control_pairing(self):
        for p in self.pilot:
            session = ReturnSession(self.core,p)
            try:
                self.assertEqual(session.controller.opening,7)
                self.assertEqual(session.controller.variant,None if p["continuation"]["program"]=="r7" else 187)
                self.assertEqual(session.index,0)
                with self.assertRaises(ValueError):
                    session.respond({"tick":1},"a"*64)
            finally:
                session.controller.close()
        for i in (2,3):
            self.assertEqual(packets.policy(self.pilot[i]),packets.policy(self.pilot[i+2]))

    def test_order_and_validation_budget(self):
        self.assertEqual([sum(contract.keys(b).values()) for b in (True,False)], [498,1992])
        self.assertEqual([v[2] for v in packets.schedule(False) if v[0] == 4 and v[1] == 0],
                         ["r7","v187","return","return","v187","r7"])
        for role in ("pilot",0,None):
            with self.assertRaises(ValueError):
                contract.keys(role)

    def test_input_substitutions(self):
        for k,v in (("schema_version","locolemotion_stride_transfer_input_v1"),("host","mujoco"),
                    ("seed",True),("cell_id","other"),("decisions",209),("controller_sha256","wrong"),
                    ("jolt_meter",False),("engine_sha256","extra"),("arm","hold_mid")):
            p = dict(self.example,**{k:v})
            with self.subTest(field=k), self.assertRaises(ValueError):
                packets.check_packet(p,self.model)
            with self.assertRaises(AssertionError):
                reader.binding(p)

    def test_rule_substitutions(self):
        for k,v in (("first_tick",182),("monitor_from",181),("angle_rad",.21),("run_length",3.),
                    ("response","observe"),("program","r7"),("family","lateral_wave"),
                    ("repetition",True),("extra",True)):
            rule = dict(self.example["continuation"],**{k:v})
            p = dict(self.example,continuation=rule)
            with self.subTest(field=k), self.assertRaises(ValueError):
                packets.check_packet(p,self.model)
            with self.assertRaises((AssertionError,KeyError)):
                reader.binding(p)

    def test_signed_projection(self):
        self.assertEqual(signed_terms(self.example),self.example["envelope"]["motors"])
        for k,v in (("decisions",209),("host","mujoco"),("schema_version","locolemotion_stride_transfer_input_v1")):
            with self.assertRaises(ValueError):
                signed_terms(dict(self.example,**{k:v}))
        p = deepcopy(self.example)
        p["envelope"]["motors"][0]["rapier_force"] += 1
        with self.assertRaises(ValueError):
            packets.check_packet(p,self.model)

    def test_frozen_definition(self):
        for k,v in (("route_steps",209), ("hosts",["godot_jolt"]), ("seed",23), ("release_authority",True),
                    ("trigger",{}),("main_worlds",12),("gates",self.cfg["gates"][:-1])):
            p = dict(self.cfg,**{k:v})
            with self.subTest(field=k), self.assertRaises(ValueError):
                contract.validate_plan(p)
            with self.assertRaises(AssertionError):
                reader.design(p)

    def test_engine_specific_step_count(self):
        schedules = (("route_steps",True),("steps",False))
        steps = sum(self.cfg[field] for field,role in schedules for _ in packets.schedule(role))
        self.assertEqual(self.cfg["hosts"],["rapier_parry"])
        self.assertEqual(steps,self.cfg["costs"]["native_steps"])
        self.assertEqual(steps,self.cfg["costs"]["transactions"])
        crossed = dict(self.cfg,costs=dict(self.cfg["costs"],native_steps=2*steps))
        with self.assertRaises(ValueError):
            contract.reconcile(crossed,load(contract.prior.PLAN))
        with self.assertRaises(AssertionError):
            reader.design(crossed)

    def test_missing_input(self):
        p = dict(self.cfg,source_pins=[v for v in self.cfg["source_pins"] if not v["path"].endswith("lean_return_jobs.py")])
        with self.assertRaises(ValueError):
            contract.validate_plan(p)
        with self.assertRaises(AssertionError):
            reader.design(p)

    def test_gate_closes_on_omissions(self):
        good = dict(route=True,schema_version=contract.ATTEMPT, safety_controls={k:n for k,_,n in contract.GATES},
                    runtime_probes={"identity-godot_jolt":contract.expected_id(False),
                                    "identity-godot_jolt_metered":contract.expected_id(True)},
                    zero_world_gate_passed=True,physical_started=False,started_cells=[],observations={},
                    packets=dict.fromkeys(contract.keys(),"c"*64),adapter_controls=contract.keys(),
                    dispositions=dict.fromkeys(contract.keys(),"not_started"))
        contract.matches_gate(good)
        for k,v in (("route",False), ("packets",{}),("runtime_probes",{}),("safety_controls",{}),
                    ("adapter_controls",{}),("started_cells",["a"]),("schema_version","other")):
            with self.assertRaises(ValueError):
                contract.matches_gate(dict(good,**{k:v}))

    def test_pilot_required(self):
        proof = dict(source=self.cfg["route"])
        good = dict(all_switched=True,route_ready=True,assessment=None,controls=7200,worlds=6,
                    matched=[dict(identified=True,common=1144,changed_slots=[1]) for _ in range(2)])
        with patch.object(contract.stock,"linked_route",return_value=proof):
            with patch.object(contract,"load",return_value=dict(result=good)):
                self.assertEqual(contract.linked_route(self.cfg,"parent","reader"),proof)
            for k,v in (("route_ready",False),("controls",3344),("all_switched",False),
                        ("matched",good["matched"][:1]),("assessment",{}),("worlds",16)):
                with patch.object(contract,"load",return_value=dict(result=dict(good,**{k:v}))):
                    with self.assertRaises(ValueError):
                        contract.linked_route(self.cfg,"parent","reader")


def history(code, n, alarm, veto):
    limit = 1. if code=="r7" else 1.4
    def window(full):
        lost = full and veto is not None
        return dict(verdict="miss" if lost else "eligible", displacement_m=limit, full_m=limit+.1,
                    positive=True, ties=[["tilt",None]] if lost else [], first_at_600hz=5*veto if lost else None,
                    screen=dict(failures=dict(tilt=[veto,120]) if lost else {}))
    fired = code != "r7" and alarm is not None
    stride = dict(route=window(True)) if n==1200 else dict(screen=window(False),full=window(True))
    old = [bits(.25)]*8
    new = [bits(.5)]*8
    measured, other = (old, new) if code=="v187" else (new,old)
    probe = [dict(tick=alarm, measured=measured, alternative=other,changed=list(range(8)))] if fired else []
    active = dict(alert=alarm if fired else None,probes=probe,screen=True,extension=True if n==1440 else None)
    return dict(delivery_eligible=True,delivery=True,stride=stride,activation=active)


def fixture(pilot=True, alarm=1144, veto=1165):
    n = 1200 if pilot else 1440
    requests, cases, signals = [], {}, {}
    for b,s,c,r in packets.schedule(pilot):
        tag = packets.label(b,s,c,r)
        requests.append(dict(cell_id=tag,attempt_id="test",host="rapier_parry",decisions=n))
        cases[tag] = history(c,n,alarm,veto if c=="v187" else None)
        signal = {k:[0]*(n+1) for k in compare.SENSED}
        of = n if alarm is None else alarm
        family = [0 if c=="r7" or t<181 or (c=="return" and t>=of) else 1 for t in range(n)]
        target = [[.5]*8,[.25]*8]
        signal.update({k:[target[v] for v in family] for k in compare.ISSUED})
        signal["schedule"] = family
        signal["host_words"] = [[bits(.25 if v else .5)]*8 for v in family]
        signal["observed_input"].pop()
        signals[tag] = signal
    return requests,cases,signals,pilot


def certify(panel,decision):
    inputs, cases, signals, route = panel
    logs = {}
    for key,streams in signals.items():
        length = len(streams["height"])
        full = [{k:v[t] for k,v in streams.items() if t<len(v)} for t in range(length)]
        for entry in full[:-1]:
            for k in ("baseline","proposal","applied","delivered","canonical"):
                entry[k] = [double(z) for z in entry[k]]
        logs[key] = full
    return verify.certify(None,dict.fromkeys(p["cell_id"] for p in inputs),logs,cases,
                          dict(result=decision,observations=cases),route,{})


class PairedDecision(unittest.TestCase):
    def judge(self,panel):
        outcome = compare.decision(*panel)
        self.assertEqual(encode(certify(panel,outcome)),encode(outcome))
        return outcome

    def test_pilot_exercises_both_signs_and_retains_late_veto(self):
        result = self.judge(fixture())
        self.assertTrue(result["route_ready"])
        self.assertIsNone(result["assessment"])
        self.assertEqual([pair["first_veto_at_600hz"] for pair in result["matched"]],[[5825,None]]*2)

    def test_early_veto_or_short_lead(self):
        for alarm,veto in [(1144,1144),(1144,1110),(1188,1199)]:
            self.assertFalse(self.judge(fixture(alarm=alarm,veto=veto))["route_ready"])
        self.assertTrue(self.judge(fixture(alarm=1187,veto=None))["route_ready"])

    def test_quiet_is_not_an_intervention(self):
        self.assertFalse(self.judge(fixture(alarm=None))["route_ready"])

    def test_first_difference_in_a_native_channel(self):
        sample = fixture()
        sample[2][packets.label(2,0,"return",0)]["native_sample"][1144] = 1
        result = self.judge(sample)
        self.assertTrue(result["observed_before_response"])
        self.assertFalse(result["route_ready"])

    def test_opening_divergence(self):
        sample = fixture()
        sample[2][packets.label(2,0,"r7",0)]["observed_input"][181] = "changed"
        self.assertFalse(self.judge(sample)["route_ready"])

    def test_response_delay(self):
        sample = fixture()
        sample[2][packets.label(2,0,"return",0)]["schedule"][1144] = 1
        self.assertFalse(self.judge(sample)["route_ready"])

    def test_motor_readback_and_same_state_required(self):
        sample = fixture()
        key = packets.label(2,0,"return",0)
        sample[2][key]["delivered"][1144] = [.25]*8
        self.assertFalse(self.judge(sample)["route_ready"])
        sample = fixture()
        sample[1][key]["activation"]["probes"][0]["alternative"][0] += 1
        self.assertFalse(self.judge(sample)["route_ready"])

    def test_signed_zero(self):
        sample = fixture()
        for code,sign in (("v187",-0.),("return",0.)):
            key = packets.label(2,0,code,0)
            row = sample[2][key]
            row["delivered"][1144] = [sign]*8
            row["host_words"][1144] = [bits(sign)]*8
            sample[1][key]["activation"]["probes"][0].update(measured=[bits(sign)]*8, alternative=[bits(-sign)]*8)
        self.assertFalse(self.judge(sample)["route_ready"])

    def test_all_fresh(self):
        result = self.judge(fixture(False))
        self.assertEqual(result["assessment"]["counts"], {"gain":4})
        self.assertTrue(result["assessment"]["finite_lead"])
        self.assertEqual(len(result["matched"]),8)
        self.assertEqual(result["controls"],34560)
        self.assertFalse(any(result[k] for k in ("automatic_adoption","confirmed_gain","training_data_authority",
                                                  "release_authority","equivalence_authority","physical_acceptance_authority")))

    def test_other_reference_stronger_or_tied(self):
        sample = fixture(False)
        sample[1][packets.label(2,0,"r7",1)]["stride"]["full"]["displacement_m"] = 1.4
        outcome = self.judge(sample)
        self.assertEqual(outcome["assessment"]["cases"][0]["repetitions"], ["miss","miss"])
        self.assertFalse(outcome["assessment"]["finite_lead"])

    def test_unknown_reference(self):
        sample = fixture(False)
        sample[1][packets.label(4,1,"r7",0)]["stride"]["full"]["verdict"] = "miss"
        self.assertEqual(self.judge(sample)["assessment"]["counts"],{"gain":3,"unknown":1})

    def test_ineligible_candidate_with_absent_reference(self):
        sample = fixture(False)
        sample[1][packets.label(4,1,"r7",0)]["stride"]["full"]["verdict"] = "miss"
        sample[1][packets.label(4,1,"return",1)]["stride"]["full"]["verdict"] = "miss"
        self.assertEqual(self.judge(sample)["assessment"]["counts"],{"gain":3,"miss":1})

    def test_late_alert_requires_twelve_ticks(self):
        self.assertFalse(self.judge(fixture(False,1154))["assessment"]["finite_lead"])
        self.assertTrue(self.judge(fixture(False,1153))["assessment"]["finite_lead"])

    def test_no_attribution_without_original_loss(self):
        result = self.judge(fixture(False, veto=None))
        self.assertEqual(result["assessment"]["counts"],{"unknown":4})

    def test_tied_original_veto(self):
        sample = fixture(False)
        sample[1][packets.label(2,0,"v187",1)]["stride"]["full"]["ties"].append(["height",None])
        self.assertEqual(self.judge(sample)["assessment"]["counts"],{"gain":3,"unknown":1})

    def test_unmatched_early_gain(self):
        sample = fixture(False)
        sample[1][packets.label(2,0,"return",1)]["stride"]["screen"]["displacement_m"] += .01
        self.assertEqual(self.judge(sample)["assessment"]["counts"],{"gain":3,"unknown":1})

    def test_identification_requires_520(self):
        self.assertEqual(self.judge(fixture(False,519))["assessment"]["counts"],{"unknown":4})
        self.assertTrue(self.judge(fixture(False,520))["assessment"]["finite_lead"])

    def test_missing_start_or_reordering(self):
        sample = fixture()
        sample[0].reverse()
        with self.assertRaises(ValueError):
            compare.decision(*sample)
        sample = fixture()
        sample[1].popitem()
        with self.assertRaises(ValueError):
            compare.decision(*sample)

    def test_forged_delivery_claim(self):
        sample = fixture()
        outcome = compare.decision(*sample)
        outcome["matched"][0]["changed_slots"] = []
        with self.assertRaises(AssertionError):
            certify(sample,outcome)


class ClockAndReconstruction(unittest.TestCase):
    def test_technical_window(self):
        from test_creature_stride_transfer import ObservationClocks
        limit, frames, actions, data, delivery = ObservationClocks.signal(1200)
        frames[1165]["segments"]["torso"]["q"] = [.5,0.,0.,math.sqrt(.75)]
        grade = screen(data,frames,actions,limit["eligibility"],True,signed=True,stride=True,lean=True)
        report = dict(eligible=False,screen=grade,delivery=delivery)
        request = dict(host="rapier_parry", decisions=1200, arm="rise_mid", schema_version=packets.SCHEMA)
        report["stride"] = endpoints(request,data,frames,actions,limit,report,True,None,lean=True)
        self.assertEqual(grade["failures"], {"tilt":[1165,120]})
        self.assertEqual(grade["raw_tracking"],{})
        self.assertNotIn("displacement_m",report["stride"]["route"])
        verified = dict(failure=grade["failures"],unknown=[],eligible=False)
        poses = [dict(poses=dict(torso=(v["segments"]["torso"]["p"],)),angle=v["angle"]) for v in frames]
        verify.windows(request,poses,data,{},["none"]*1200,0,"none",report,True,None,verified)
        with self.assertRaises(ValueError):
            screen(data,frames,actions,limit["eligibility"],True,signed=True,stride=True)

    def test_interleaved_pilot(self):
        ids = list(contract.keys())
        groups = jobs.divide(ids,True,lean=True)
        self.assertEqual(list(map(len,groups)),[2,2,1,1])
        record = dict(grade={},signals=[0]*1201,count=1200,trace=None)
        rows = [dict.fromkeys(lane,record) for lane in groups]
        self.assertEqual(list(jobs.collect(ids,True,rows,lean=True)),ids)
        with self.assertRaises(AssertionError):
            jobs.collect(ids,True,rows)
        rows[1].popitem()
        with self.assertRaises(AssertionError):
            jobs.collect(ids,True,rows,lean=True)

    def test_wrong_panel_or_duplicates(self):
        ids = list(contract.keys(False))
        self.assertEqual([len(x) for x in jobs.divide(ids,False,lean=True)],[6]*4)
        for keys in (ids[:-1],list(contract.keys()),ids[:-1]+[ids[0]]):
            with self.assertRaises(AssertionError):
                jobs.divide(keys,False,lean=True)

    def test_worker_entry_and_digest(self):
        self.assertNotEqual(jobs.command("a","b",0),jobs.command("a","b",0,lean=True))
        with self.assertRaises(AssertionError):
            jobs.require_repetition({"a":1},{"a":2})

    def test_additional_activation_required(self):
        frames = [dict(alert=None if t<1150 else 1150) for t in range(1200)]+[{}]
        ticks = sorted({t for t in verify.prior.CHECK if t<1200} | {1150})
        for t in ticks:
            frames[t]["probe"] = dict(tick=t,changed=[0] if t==1150 else [])
        record = dict(activation=dict(probes=[frames[t]["probe"] for t in ticks],changed=[1150],
                                      screen=False,alert=1150,extension=None))
        self.assertEqual(verify.switches(frames,record),record["activation"])
        frames[1150]["probe"]["tick"] = 1151
        with self.assertRaises(AssertionError):
            verify.switches(frames,record)


if __name__ == "__main__":
    unittest.main()
