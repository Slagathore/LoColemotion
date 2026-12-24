"""Finite synthetic transfer tables and exact refusals. No physical starts."""

from copy import deepcopy
import unittest
from unittest.mock import patch

import creature_stride_transfer_comparison as compare
import creature_stride_transfer_contract as plan
import creature_stride_transfer_inputs as packets
import check_creature_stride_transfer_inputs as wire
import check_creature_stride_transfer_replay as audit
from creature_batch import bridge, compile_creature
from creature_command_packet import encode
from creature_feedback_observation import screen
from creature_signed_inputs import check_packet as old_input
from creature_signed_cpu import validate
from creature_stride_transfer_measurement import _window, _words
from run_creature_host_caps import load


def endpoint(x=1., state="eligible"):
    return dict(verdict=state, full_m=x, displacement_m=x, positive=x > 0)


def records():
    table = {}
    for h,b,s,c,i in packets.schedule(False):
        distance = 2. if c == "v187" else 1. + i * .2
        state = "unknown" if h == "godot_jolt" else "eligible"
        table[packets.label(h,b,s,c,i)] = dict(activation=dict(screen=True, extension=True),
            stride={key:endpoint(distance,state) for key in ("screen","full")})
    return table


class Decisions(unittest.TestCase):
    def setUp(self):
        self.rows = records()
        self.key = "mujoco_2_1_7_0_v187_0"
        self.target = self.rows[self.key]

    def evaluate(self):
        z = compare.agreement(self.rows)
        audit.verify_agreement(z, self.rows)
        return z

    def test_all_signed(self):
        z = self.evaluate()
        self.assertTrue(z["measured_transfer_lead"])
        self.assertEqual([v["matches_warp"] for v in z["images"]], [4, 4, 0, 4])
        self.assertEqual(z["intersections"][1]["signed"]["counts"], {"unknown":4})
        self.assertEqual(z["intersections"][0]["starts"]["counts"], {"gain":8})

    def test_before_switch_divergence_keeps_scores_and_withholds_lead(self):
        z = compare.agreement(self.rows, True)
        audit.verify_agreement(z, self.rows, True)
        self.assertFalse(z["measured_transfer_lead"])
        self.assertFalse(any(v["lead"] for v in z["images"]))
        self.assertEqual(z["intersections"], self.evaluate()["intersections"])
        with self.assertRaises(AssertionError):
            audit.verify_agreement(self.evaluate(), self.rows, True)
        z["measured_transfer_lead"] = True
        with self.assertRaises(AssertionError):
            audit.verify_agreement(z, self.rows, True)

    def test_endpoint_tie(self):
        self.target["stride"]["screen"] = endpoint(1.2)
        v = self.evaluate()
        self.assertFalse(v["measured_transfer_lead"])
        missed = v["images"][0]["starts"][0]["endpoints"]["screen"]
        self.assertEqual(missed["margin_m"], 0)
        self.assertEqual(missed["reasons"], ["no_gain"])

    def test_extension_loss(self):
        self.target["stride"]["full"] = endpoint(.1)
        x = self.evaluate()
        self.assertEqual(x["intersections"][0]["signed"]["counts"], {"gain":3, "mixed":1})
        self.assertEqual(x["images"][0]["repetition_counts"], {"gain":7, "miss":1})

    def test_stationary(self):
        for k in ("full_m", "displacement_m"):
            item = self.target["stride"]["screen"]
            item.update({k: 0., "positive":False})
            z = self.evaluate()
            self.assertIn("no_progress", z["images"][0]["starts"][0]["endpoints"]["screen"]["reasons"])

    def test_weak_control_cannot_be_omitted(self):
        for state in ("unknown", "miss"):
            self.rows["mujoco_2_1_7_0_r7_0"]["stride"]["full"]["verdict"] = state
            z = self.evaluate()["images"][0]
            self.assertEqual(z["repetition_counts"], {"gain":6, "unknown":2})
            self.assertIsNone(z["starts"][0]["endpoints"]["full"]["margin_m"])

    def test_stronger_reference_on_other_copy(self):
        self.rows["mujoco_2_1_7_0_r7_1"]["stride"]["full"] = endpoint(2.5)
        z = self.evaluate()["images"][0]
        self.assertEqual([r["endpoints"]["full"]["margin_m"] for r in z["starts"][:2]], [-.5,-.5])

    def test_known_veto_with_missing_effort(self):
        self.rows["godot_jolt_4_1_7_1_v187_1"]["stride"]["screen"]["verdict"] = "miss"
        z = self.evaluate()["images"][2]
        self.assertEqual(z["case_counts"], {"unknown":3, "miss":1})
        self.assertIsNone(z["starts"][-1]["endpoints"]["screen"]["margin_m"])

    def test_no_effect(self):
        for key in ("screen", "extension"):
            self.target["activation"][key] = False
            self.assertFalse(self.evaluate()["measured_transfer_lead"])
            self.target["activation"][key] = True

    def test_unobserved_overrides_lucky_margin(self):
        self.target["stride"]["full"]["verdict"] = "unknown"
        self.assertEqual(self.evaluate()["images"][0]["case_counts"], {"unknown":1, "gain":3})

    def test_joint_miss(self):
        for h in ("mujoco", "rapier_parry", "godot_jolt_metered"):
            self.rows[self.key.replace("mujoco", h)]["stride"]["full"]["verdict"] = "miss"
        self.assertEqual(self.evaluate()["intersections"][0]["signed"]["counts"], {"miss":1,"gain":3})

    def test_bad_count(self):
        for controls in ([], [endpoint()], [endpoint()]*3):
            with self.assertRaises(ValueError):
                compare.evaluate(endpoint(2), controls, "screen", True)

    def test_unknown_label(self):
        for flags in ([], ["default"], ["miss", "ok"]):
            with self.assertRaises(ValueError):
                compare.combined(flags)

    def test_no_observation(self):
        del self.rows[self.key]
        with self.assertRaises((ValueError,KeyError)):
            compare.agreement(self.rows)

    def test_false_certificates(self):
        original = self.evaluate()
        changes = [
            ("images", 2, "lead", True),
            ("images", 1, "compared_to_warp", 8),
            ("images", 0, "starts", 0, "endpoints", "full", "margin_m", 2.),
            ("images", 3, "starts", 7, "verdict", "unknown"),
            ("images", 1, "starts", 1, "references", ["other"]),
            ("images", 0, "signed_cases", 1, "repeats", ["gain"]),
            ("intersections", 0, "images", list(packets.ALL)[1:]),
            ("intersections", 1, "signed", "counts", {"gain":4}),
            ("intersections", 0, "starts", "denominator", 7),
            ("intersections", 1, "starts", "rows", 0, "joint", "gain"),
            ("measured_transfer_lead", False),
        ]
        for keys in changes:
            with self.subTest(keys=keys):
                bad = deepcopy(original)
                location = bad
                for k in keys[:-2]:
                    location = location[k]
                location[keys[-2]] = keys[-1]
                with self.assertRaises(AssertionError):
                    audit.verify_agreement(bad, self.rows)


class RegisteredStarts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load(plan.PLAN)
        cls.core = bridge.LocomotionCore(plan.controller_image(cls.contract))
        cls.panel = packets.build_packets(cls.contract, cls.contract["source_parent_commit"], True,
                                          cls.contract["route"], cls.core)
        cls.first = cls.panel[0]
        cls.model = compile_creature(cls.core, cls.first["descriptor"], cls.first["assignment"]["motor_effectiveness"])

    def test_frozen(self):
        plan.validate_plan(self.contract)
        wire.design(self.contract)

    def test_all_routes(self):
        self.assertEqual([p["cell_id"] for p in self.panel], list(plan.keys()))
        for p in self.panel:
            packets.check_packet(p, self.model)
            self.assertEqual(encode(packets.policy(p)), encode(wire.binding(p)))

    def test_independent_map(self):
        for pilot in (True, False):
            cols = packets.build_packets(self.contract, self.contract["source_parent_commit"], pilot,
                                         self.contract["route" if pilot else "id"], self.core)
            expected, _, lib = wire.inputs(self.contract, self.contract["source_parent_commit"], pilot,
                                           self.contract["route" if pilot else "id"])
            self.assertEqual(plan.controller_image(self.contract).resolve(), lib.resolve())
            self.assertEqual([q["cell_id"] for q in cols], list(expected))
            for item in cols:
                self.assertEqual(encode(item), encode(expected[item["cell_id"]]), item["cell_id"])
                recovered = wire.binding(item)
                self.assertEqual(encode(packets.policy(item)), encode(recovered))
                # Check the non-alternating order against the original signed slots as well.
                if "_4_1_7_" in item["cell_id"] and item["cell_id"].endswith("_v187_1"):
                    side = int(item["cell_id"].split("_")[-3])
                    self.assertEqual(recovered["cell_id"], f"repeat_4_{side}_1_v187_{16+side}")

    def test_scopes(self):
        for role in ("0", 1, None):
            with self.assertRaises(ValueError):
                plan.keys(role)
        self.assertEqual(list(map(sum, [plan.keys().values(), plan.keys(False).values()])), [1284,5136])

    def test_order(self):
        self.assertEqual((len(plan.keys()),len(plan.keys(False))), (16,64))
        for engine in packets.ALL:
            assigned = [(b,s,c,g) for h,b,s,c,g in packets.schedule(False) if h == engine]
            self.assertEqual(len(set(assigned)), 16)
            for b in (2,4):
                for side in (0,1):
                    self.assertEqual([c for body,s,c,_ in assigned if b == body and s == side],
                                     ["r7","v187","v187","r7"])

    def test_tags(self):
        for i in (0,1):
            self.assertEqual(packets.continuation("r7", i)["family"], "lateral_wave")
            self.assertEqual(packets.continuation("v187", i)["family"], "discovery_stride_260_420_9")
        for v in ("v002","v109","r0","",None):
            with self.assertRaises(ValueError):
                packets.continuation(v,0)
        for group in (2,True,.0,-1):
            with self.assertRaises(ValueError):
                packets.continuation("r7",group)

    def test_prior_cannot_accept(self):
        with self.assertRaises(ValueError):
            old_input(self.first, self.model)

    def test_transfer_design_refuses_substitution(self):
        for k, value in (("route_steps",145), ("steps",520), ("arms",["r7","v002"]),
                         ("gate_only_controls",{}), ("costs",{}), ("seed",1061250),
                         ("source_pins",[]), ("bodies",[2]), ("qualification_authority",True)):
            with self.assertRaises(ValueError):
                plan.validate_plan(dict(self.contract,**{k:value}))
            with self.assertRaises(AssertionError):
                wire.design(dict(self.contract,**{k:value}))

    def test_binding_digest(self):
        for layer, change in (("controller_sha256","a"*64),("build_source","b"*40),("build_tree","9"*40)):
            with self.assertRaises(ValueError):
                plan.controller_image(dict(self.contract,**{layer:change}))

    def test_malformed_roles(self):
        for k,v in (("first_tick",180),("program","v109"),("family","discovery_stride_260_420_9"),
                    ("repetition",1),("unexpected",None)):
            row = dict(self.first, continuation=dict(self.first["continuation"], **{k:v}))
            with self.assertRaises(ValueError):
                packets.check_packet(row, self.model)
            with self.assertRaises(AssertionError):
                wire.binding(row)

    def test_cpu_image(self):
        mapped = validate(self.first, self.model)
        self.assertNotIn("binding", mapped)
        self.assertNotEqual(mapped["model_xml"], self.model["model_xml"])
        self.assertEqual(mapped["model_xml"], self.first["envelope"]["cpu_xml"])

    def test_control_caps(self):
        bad = deepcopy(self.first)
        bad["envelope"]["motors"][0]["cpu_force"] *= 2
        with self.assertRaises(ValueError):
            validate(bad, self.model)

    def test_crossed_entry(self):
        for name, value in (("decisions",145), ("seed",1000), ("lateral_velocity_m_s",.0045), ("arm","baseline"),
                            ("host","godot_jolt"), ("controller_sha256","x"), ("input_only_controls",0),
                            ("schema_version","locolemotion_signed_feedback_input_v1"),("continuation",None)):
            with self.assertRaises(ValueError):
                validate(dict(self.first,**{name:value}), self.model)

    def test_gate_substitution(self):
        for role in (False, True):
            status = dict(route=role, schema_version=plan.ATTEMPT, safety_controls={k:n for k,_,n in plan.GATES},
                          runtime_probes={"identity-godot_jolt":plan.expected_id(False),
                                          "identity-godot_jolt_metered":plan.expected_id(True)},
                          zero_world_gate_passed=True, physical_started=False, started_cells=[], observations={},
                          packets=dict.fromkeys(plan.keys(role),"c"*64), adapter_controls=plan.keys(role),
                          dispositions=dict.fromkeys(plan.keys(role),"not_started"))
            plan.matches_gate(status)
            for key, value in (("route",not role), ("packets",{}), ("adapter_controls",{}), ("safety_controls",{}),
                               ("observations",{"x":1}), ("physical_started",True), ("runtime_probes",{}),
                               ("schema_version","other"), ("zero_world_gate_passed",False)):
                with self.assertRaises(ValueError):
                    plan.matches_gate(dict(status,**{key:value}))

    def test_linked_pilot(self):
        proof = dict(source=self.contract["route"])
        result = dict(all_switched=True, carryover=None, controls=3344, worlds=16)
        with patch.object(plan.stock, "linked_route", return_value=proof):
            with patch.object(plan,"load",return_value=dict(result=result)):
                self.assertEqual(plan.linked_route(self.contract,"parent","reader"),proof)
            for k,v in (("all_switched",False), ("carryover",{}), ("controls",2320), ("worlds",1)):
                with patch.object(plan,"load",return_value=dict(result=dict(result,**{k:v}))):
                    with self.assertRaises(ValueError):
                        plan.linked_route(self.contract,"parent","reader")


class TransferGateImages(unittest.TestCase):
    def test_named_roles_and_refusals(self):
        import sys
        cfg = load(plan.PLAN)
        libs = ["baseline","previous","discovery"]
        roles = libs[:1]*3 + libs[1:2]*44 + libs[2:]*8
        for (label, mod, _), image in zip(plan.GATES, roles, strict=True):
            def verify(args, env):
                return plan.check_suite_binding(cfg, label, args, env, libs)
            args = [sys.executable, "-B", "-m", "unittest", "-v", mod]
            env = dict(PORTABLE_BATCH_BASELINE_CORE=libs[0], QUADRUPED_TEST_CORE=image,
                       SPORESPORE_LOCOMOTION_LIBRARY=image)
            if image == "discovery":
                env["LOCO_STRIDE_TEST_DESIGN"] = cfg["test_images"]["sweep"]["sha256"]
            if mod == "test_creature_stride_images":
                env["LOCO_STRIDE_FIXTURE_CORE"] = libs[1]
            self.assertEqual(verify(args,env), image)
            for key in set(env) | {"LOCO_STRIDE_TEST_DESIGN","LOCO_STRIDE_FIXTURE_CORE"}:
                with self.subTest(label=label, key=key), self.assertRaises(ValueError):
                    verify(args, dict(env, **{key:"wrong"}))
            with self.assertRaises(ValueError):
                verify(args[:-1]+["wrong"], env)


class ObservationClocks(unittest.TestCase):
    @staticmethod
    def signal(n=1440):
        limit = load(plan.PLAN)
        torso = lambda t: dict(p=[t/600, .3, 0.], q=[0.,0.,0.,1.])
        frames = [dict(segments=dict(torso=torso(i)), ground=["foot"], angle=[float(i>0)]*8)
                  for i in range(n+1)]
        control = dict(command=dict(resolution=dict(safe_no_actuation=False, fallback_reason="none",
                       ordered_commands=[dict(applied_correction_rad_s=.01)]*8)))
        data = dict(engine="rapier_parry", samples=[dict(motors=[dict(impulse=.01)]) for _ in frames])
        delivery = dict(first_motion_tick=1, failed={})
        return limit, frames, [control]*n, data, delivery

    @staticmethod
    def read(values):
        from creature_stride_transfer_measurement import endpoints
        limit, frames, actions, samples, delivery = values
        grade = screen(samples, frames, actions, limit["eligibility"], False, signed=True, stride=True)
        p = dict(host="rapier_parry", decisions=1440, arm="rise_mid", schema_version=packets.SCHEMA)
        report = dict(eligible=not delivery["failed"] and grade["disposition"] == "eligible", delivery=delivery,
                      screen=grade)
        report["stride"] = endpoints(p, samples, frames, actions, limit, report, False, None)
        alternative = [dict(poses=dict(torso=(t["segments"]["torso"]["p"],)), angle=t["angle"],
                            ground=t["ground"], height=t["segments"]["torso"]["p"][1],
                            orientation=t["segments"]["torso"]["q"]) for t in frames]
        verified = dict(eligible=report["eligible"], failure=grade["failures"], unknown=grade["unknown"])
        audit.windows(p, alternative, samples, delivery["failed"], ["none"]*1440, 0, "none",
                      report, False, None, verified)
        return report["stride"]

    def test_trajectory(self):
        z = self.read(self.signal())
        self.assertEqual(z["screen"]["verdict"], "eligible")
        self.assertEqual(z["full"]["verdict"], "eligible")
        self.assertAlmostEqual(z["full"]["speed_m_s"], .2)
        self.assertAlmostEqual(z["screen"]["displacement_m"], 280/600)
        self.assertAlmostEqual(z["full"]["displacement_m"], 2.)

    def test_after_short_window(self):
        series = self.signal()
        series[1][521]["ground"] = ["torso"]
        z = self.read(series)
        self.assertIsNone(z["screen"]["first_at_600hz"])
        self.assertEqual(z["full"]["first_at_600hz"], 2605)
        self.assertEqual(z["full"]["ties"], [["torso_contact",None]])

    def test_joint_ties(self):
        series = self.signal()
        series[1][520]["ground"] = ["torso"]
        series[1][520]["segments"]["torso"]["p"][1] = .249
        series[4]["failed"] = {"boundary_angle":[[520,4],[520,2]], "control":[[521,7]]}
        z = self.read(series)
        self.assertEqual(z["screen"]["first_at_600hz"], 2600)
        expected = [["delivery.boundary_angle",2], ["delivery.boundary_angle",4], ["height",None],
                    ["torso_contact",None]]
        self.assertEqual(z["full"]["ties"], expected)
        self.assertEqual(z["screen"]["ties"], expected)
        self.assertNotIn("control", z["screen"]["delivery_failures"])

    def test_deferred_force(self):
        series = self.signal()
        for row in series[3]["samples"][:521]:
            row["motors"][0]["impulse"] = 0.
        z = self.read(series)
        self.assertEqual(z["screen"]["verdict"], "unknown")
        self.assertEqual(z["full"]["verdict"], "eligible")

    def test_force_present_at_520(self):
        series = self.signal()
        for row in series[3]["samples"][:520]:
            row["motors"][0]["impulse"] = 0.
        z = self.read(series)
        self.assertEqual(z["screen"]["screen"]["first_witness"]["effort"],520)

    def test_first_motion_outside_prefix(self):
        series = self.signal()
        series[4]["first_motion_tick"] = 521
        for x in series[1][:521]:
            x["angle"] = [0.]*8
        z = self.read(series)
        self.assertEqual(z["screen"]["ties"], [["delivery.no_joint_response", None]])
        self.assertEqual(z["full"]["verdict"], "eligible")

    def test_solve_clocks(self):
        delivery = dict(first_motion_tick=2, failed={"angle":[[2600,3],[2601,7]],"boundary_angle":[[520,0]],
                                                   "control":[[2602,None]],"force":[[2606,4]]})
        _, frames, commands, _, _ = self.signal(520)
        measured = dict(failures={"tilt":[2600,600]}, unknown=[],
                        raw_tracking={"post_two_seconds":dict(velocity_m_s=[.2,0.],error_m_s=.0),
                                      "full":dict(error_m_s=.0)})
        z = _window(dict(host="mujoco"),frames,commands,delivery,measured,520)
        self.assertEqual(z["first_at_600hz"],2600)
        self.assertEqual(z["ties"], [["delivery.angle",3],["delivery.boundary_angle",0],["tilt",None]])

    def test_input_horizons(self):
        for n in (145,209,520):
            limit, poses, requests, raw, _ = self.signal(n)
            for route, stride, prefix in ((True,True,False),(True,False,False),(False,True,True)):
                call = lambda: screen(raw, poses, requests, limit["eligibility"], route,
                                      signed=True, stride=stride, prefix=prefix)
                if (n == 209 and route and stride) or (n == 145 and not stride) or (n == 520 and prefix):
                    self.assertEqual(call()["observed_samples"],n)
                else:
                    with self.assertRaises(ValueError):
                        call()

    def test_unknown_channel(self):
        limit, poses, requests, raw, _ = self.signal(209)
        grade = screen(dict(raw,engine="godot_jolt"),poses,requests,limit["eligibility"],True,
                       signed=True,stride=True)
        self.assertEqual(grade["unknown"],["nonzero_force"])
        self.assertIsNone(grade["metrics"]["nonzero_force_steps"])

    def test_floating_words(self):
        values = [.1,-.1,.3,-.3,.0,-.0,.01,-.01]
        a = _words("mujoco",values)
        b = _words("godot_jolt",values)
        self.assertEqual(b,_words("rapier_parry",values))
        self.assertEqual(a[5],1 << 63)
        self.assertEqual(b[5],1 << 31)
        for broken in ([.1]*7,[float("inf")]*8,[float("nan")]*8):
            with self.assertRaises(ValueError):
                _words("mujoco",broken)


class PartitionReadback(unittest.TestCase):
    def setUp(self):
        import creature_stride_transfer_jobs as jobs

        self.jobs = jobs
        self.keys = [f"case_{i}" for i in range(16)]
        self.groups = jobs.divide(self.keys, True)
        self.rows = [
            {k: dict(count=209, grade={"case": k}, trace=None, signals=[None] * 210) for k in group}
            for group in self.groups
        ]
        self.serial = {name: self.rows[i % 4][name] for i, name in enumerate(self.keys)}
        self.owner = dict(ok=True, source_runtime_unchanged=True, physical_started=True, started_cells=self.keys,
                          observations=self.serial, errors={}, packets=self.serial,
                          dispositions={k: "observed" for k in self.keys})
        self.name = "pilot-verification-" + "a"*32
        self.token = jobs.ordered_digest(self.serial)
        accounting = dict(active=0, user=5, kernel=2, total=2)
        self.audit = dict(width=4, phase="route", inputs="0"*64, outputs=self.token,
                          serial=self.token, archive="workers-" + self.name, elapsed_ns=1,
                          jobs=[dict(slot=i, pid=i+1, cpu_100ns=7, jobs=accounting) for i in range(4)])

    def test_exact_pilot_and_main_order(self):
        self.jobs.ready(self.owner, self.keys)
        self.assertEqual(self.groups[1], ["case_1", "case_5", "case_9", "case_13"])
        view = self.jobs.collect(self.keys, True, self.rows)
        self.assertEqual(self.jobs.require_repetition(view, self.serial), self.token)
        ids = [f"m_{i}" for i in range(64)]
        main = [{k: dict(count=1440, grade={}, trace=[], signals=[None]*1441) for k in ids[i::4]}
                for i in range(4)]
        self.assertEqual(list(self.jobs.collect(ids, False, main)), ids)
        self.jobs.verify_audit(self.audit, True, self.name)
        self.jobs.verify_audit(dict(self.audit, phase="main", serial=None), False, self.name)

    def test_refuse_wrong_size_role_or_alias(self):
        for bad in [self.keys[1:], ["a"]*16, self.keys[:-1]+[".."], self.keys[:-1]+["folder/child"]]:
            with self.assertRaises(AssertionError):
                self.jobs.divide(bad, True)
        for mode in (False, 1):
            with self.assertRaises(AssertionError):
                self.jobs.divide(self.keys, mode)

    def test_refuse_incomplete_native_source(self):
        for field, value in [("ok",False), ("physical_started",False), ("source_runtime_unchanged",False),
                             ("observations",{}), ("dispositions",{}), ("errors",{"one":"error"}),
                             ("packets",{}), ("started_cells",self.keys[::-1])]:
            with self.assertRaises(AssertionError):
                self.jobs.ready(dict(self.owner, **{field:value}), self.keys)

    def test_refuse_swapped_or_missing_parts(self):
        for bad in [self.rows[:3], self.rows[::-1], self.rows[:3]+[self.rows[0]], self.rows[:3]+[{}]]:
            with self.assertRaises(AssertionError):
                self.jobs.collect(self.keys, True, bad)

    def test_refuse_wrong_stream_length(self):
        for field, value in (("count",210), ("grade",[]), ("count",209.), ("signals",[])):
            rows = deepcopy(self.rows)
            rows[0]["case_0"][field] = value
            with self.assertRaises(AssertionError):
                self.jobs.collect(self.keys, True, rows)

    def test_preserve_float_words_and_order(self):
        original = deepcopy(self.serial)
        original["case_1"]["signals"][6] = -0.
        changed = deepcopy(original)
        changed["case_1"]["signals"][6] = 0.
        self.assertNotEqual(self.jobs.ordered_digest(original), self.jobs.ordered_digest(changed))
        for bad in (changed, dict(reversed(original.items())), self.serial):
            with self.assertRaises(AssertionError):
                self.jobs.require_repetition(original, bad)

    def test_refuse_a_lost_accounting_report(self):
        for field, value in (("active",1), ("total",0), ("user",-1), ("kernel",True)):
            broken = deepcopy(self.audit)
            broken["jobs"][2]["jobs"][field] = value
            with self.assertRaises(AssertionError):
                self.jobs.verify_audit(broken, True, self.name)
        for field, value in (("slot",3), ("cpu_100ns",2), ("pid",0)):
            broken = deepcopy(self.audit)
            broken["jobs"][0][field] = value
            with self.assertRaises(AssertionError):
                self.jobs.verify_audit(broken, True, self.name)

    def test_bind_distinct_reader_and_join(self):
        self.jobs.check_reader_name(self.name, "pilot")
        for bad in (self.name[:-1], self.name+"a", "../"+self.name, self.name.replace("pilot","main")):
            with self.assertRaises(AssertionError):
                self.jobs.check_reader_name(bad, "pilot")
        for key, value in (("phase","main"), ("width",3), ("archive","changed"), ("elapsed_ns",0),
                           ("elapsed_ns",901*10**9), ("jobs",[]), ("serial",None), ("outputs","0"*64)):
            with self.assertRaises(AssertionError):
                self.jobs.verify_audit(dict(self.audit, **{key:value}), True, self.name)
