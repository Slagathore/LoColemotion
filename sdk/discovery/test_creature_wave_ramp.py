"""Restoration clocks, packet binding, denial behavior and synthetic comparisons."""

from copy import deepcopy
import hashlib
import io
import os
import unittest

from creature_batch import bridge
from creature_command_packet import encode
from creature_command_sources import checked
import creature_neutral_return as prior
import creature_wave_ramp as active
import creature_wave_ramp_contract as study
import creature_wave_ramp_score as score
import check_creature_wave_ramp_inputs as other
import check_creature_wave_ramp_replay as replay
from creature_stride_transfer_jobs import collect, divide, ordered_digest, verify_join
from run_creature_host_caps import load


class Schedule(unittest.TestCase):
    def test_all_clocks(self):
        for t in (None, 522, 1096, 1098, 1343, 1344, 1439):
            for n in (1560, 2160):
                self.assertEqual(active.probes(n,t), replay.clocks(t,n))
                for role in active.PROGRAMS:
                    for i in range(n):
                        index = active.variant(role,i,t)
                        self.assertEqual(index, replay.request_id(role,i,t))
                        self.assertEqual(active.opposite(role,i,t), replay.request_id(role,i,t,other=True))
                        for selected in (index, active.opposite(role,i,t)):
                            cmd = active.Cell.select_command(7,selected,i)
                            self.assertEqual(cmd, other.Cell.select_command(7,selected,i))
                            if i >= 1440:
                                self.assertEqual(cmd[0], "lateral_wave")
                            if i >= 1534:
                                self.assertEqual(cmd[1],1.)

    def test_same_response_at_every_original_tick(self):
        for tick in range(1440):
            for mode in ("neutral","r7"):
                key = active.variant(mode,tick,1096)
                self.assertEqual(prior.variant(mode,tick,1096),key)
                self.assertEqual(active.Cell.select_command(7,key,tick),prior.Cell.select_command(7,key,tick))

    def test_one_comparison(self):
        for t in range(2160):
            a,b = [active.Cell.select_command(7,active.variant(k,t,1098),t) for k in ("ramp","neutral")]
            self.assertEqual(a[0],b[0])
            self.assertEqual(a[1] != b[1],1098 <= t <= 1192)
            if t >= 1098:
                x = min(1.,(t-1097)/64)
                self.assertEqual(a, ("lateral_wave",x*x*(3.-2.*x)))
            if t == 1098:
                self.assertEqual(a[1],0.00072479248046875)
                self.assertEqual(b[1],0.)
            if t == 1098 + 63:
                self.assertEqual(a[1],1.)
                self.assertLess(b[1],1.)

    def test_old_reader_rejects_overflow(self):
        with self.assertRaises(ValueError):
            prior.Cell.select_command(7, None, 1440)
        with self.assertRaises(ValueError):
            prior.variant("ramp", 100, None)

    def test_packet_schedule(self):
        for route in (False, True):
            roster = list(active.schedule(route))
            self.assertEqual(list(study.keys(route)), [active.label(*k) for k in roster])
            self.assertEqual(len(roster),6 if route else 24)
            self.assertEqual({k for k in study.keys(route).values()}, {128})
            self.assertEqual({k[0] for k in roster},{2} if route else {2,4})
            for body, sign, role, rep in roster:
                self.assertEqual(active.continuation(role,rep), other.specification(role,rep))
            self.assertEqual([k[2] for k in roster[::2]],
                             ["r7","ramp","neutral"] if route else ["r7","ramp","neutral"]*2+
                             ["neutral","ramp","r7"]*2)

    def test_partition_roles(self):
        for route in (False, True):
            names = list(study.keys(route))
            size = 1560 if route else 2160
            blocks = divide(names, route, lean=True)
            rows = [{k:dict(grade={}, signals=[None]*(size+1), trace=None, count=size) for k in b} for b in blocks]
            merged = collect(names,route,rows,lean=True,tail=True)
            self.assertEqual(names, list(merged))
            expected = ordered_digest(merged)
            cells = {k:dict(request=dict(schema_version=active.SCHEMA), report={}, packet_sha256=k) for k in names}
            saved = dict(order=names, cells=cells)
            proof = dict(partition=dict(outputs=expected), route=route, verified={k:{} for k in names},
                         controls=len(names)*size)
            record = dict(observations=proof["verified"], packets={k:k for k in names})

            def rejoin():
                return verify_join(proof, record, saved, rows, lean=True, timed=False, plant=False, tail=True, ramp=True)

            self.assertEqual(rejoin(), expected)
            cells[names[0]]["request"]["schema_version"] = prior.SCHEMA
            with self.assertRaises(AssertionError):
                rejoin()
            cells[names[0]]["request"]["schema_version"] = active.SCHEMA
            with self.assertRaises(AssertionError):
                collect(names,route,rows,lean=True)
            rows[0][names[0]]["count"] = 1200 if route else 1440
            with self.assertRaises(AssertionError):
                collect(names,route,rows,lean=True,tail=True)
            with self.assertRaises(AssertionError):
                rejoin()


class Synthetic(unittest.TestCase):
    """Fabricated inputs for both readers. No physical evidence or artificial pass is retained."""

    @staticmethod
    def panel(route, fault=""):
        from creature_feedback_replay import double, words
        from creature_lean_return_comparison import SENSED, ISSUED
        size, fire = (1560 if route else 2160), 1098
        inputs, observations, records, signals, logs = {}, {}, {}, {}, {}
        for b,s,role,j in active.schedule(route):
            key = active.label(b,s,role,j)
            inputs[key] = dict(cell_id=key,host=active.HOST,attempt_id="sample",
                               decisions=size,schema_version=active.SCHEMA)
            chosen, control = role == "neutral", role == "r7"
            first = b==2 and s==0 and j==0
            when = None if (control and fault!="reference") or (first and chosen and fault=="absent") else fire
            distance = 1. if control else 2.
            final = {"neutral":3., "ramp":2.5, "r7":1.}[role]
            if fault == "faster" and chosen:
                final = 2.25
            if fault == "equal" and chosen:
                final = 2.5
            if first and chosen and fault=="tie":
                final = 1.
            def window(dx, ok="eligible"):
                return dict(verdict=ok,displacement_m=dx,positive=dx>0,full_m=dx,
                            first_at_600hz=5*1500 if ok=="miss" else None)
            grade = "eligible"
            if first and chosen and fault in ("miss","unknown"):
                grade = fault
            if fault in ("ramp_veto", "late_knees") and role == "ramp":
                grade = "miss"
            intervals = dict(route=window(final,grade)) if route else dict(
                screen=window(distance), previous=window(1. if first and chosen and fault=="previous" else distance),
                one_cycle=window(1. if first and chosen and fault=="one" else distance), full=window(final,grade))
            target = [-.25]*8 if chosen else [.5]*8
            measured = [words(x) for x in target]
            other_words = [words(.5 if chosen else -.25)]*8
            if first and chosen and fault=="cross":
                other_words[3] = 0
            if not control and fault in ("same","zero_sign"):
                target = [.5 if fault == "same" else (-0. if chosen else 0.)]*8
                measured = [words(x)for x in target]
                other_words = [words(x if fault=="same" else -x)for x in target]
            probe = dict(tick=fire, measured=measured, alternative=other_words)
            act = dict(alert=when,probes=[probe],screen=True,extension=None if route else True)
            valid = not (first and chosen and fault=="delivery")
            if fault=="late_knees" and role=="ramp" and (b,s)!=(2,0):
                valid = False
            observations[key] = dict(stride=intervals,delivery_eligible=valid,activation=act)
            records[key] = dict(stride=intervals,delivery=valid,activation=act)
            values = {k:[0.]*(size+1) for k in SENSED}
            values["observed_input"] = ["bound"]*size
            for k in ISSUED:
                values[k] = [[0.]*8]*size
            values["delivered"][fire] = target
            values["host_words"][fire] = measured
            values["schedule"][181] = "control" if control else "fast"
            values["schedule"][fire] = role
            values["position"] = [[0.]]*(size+1)
            values["position"][1440] = [distance]
            if not route:
                values["position"][1800] = [distance+.1]
                values["position"][2160] = [final]
            if first and chosen:
                if fault=="prefix":
                    values["ground"][fire] = 1.
                if fault=="copy":
                    values["angle"][-1] = 1.
                if fault=="restart":
                    values["position"][fire+96] = [distance]
                if fault=="back":
                    values["position"][1800] = [distance]
                if fault=="stop":
                    values["position"][1800] = [final]
            signals[key] = values
            encoded = {k:[[double(x) for x in v] for v in series]
                       if k in ("delivered","canonical","applied","baseline","proposal") else series
                       for k,series in values.items()}
            logs[key] = [{k:v[t] for k,v in encoded.items() if t<len(v)} for t in range(size+1)]
        decision = score.decision(list(inputs.values()), observations, signals, route)
        return replay.collect(inputs, logs, records, dict(observations=observations,result=decision), route)

    def test_complete_pilot(self):
        ready = self.panel(True)
        study.confirm_pilot(ready)
        self.assertIsNone(ready["assessment"])
        for field, val in (("controls",7200), ("worlds",5), ("route",False), ("all_switched",False),
                           ("coverage",False), ("copies_agree",True)):
            with self.assertRaises(ValueError):
                study.confirm_pilot(dict(ready, **{field:val}))

    def test_both_gain(self):
        detail = self.panel(False)["assessment"]
        self.assertEqual(detail["persists"], dict(neutral=True, ramp=True))
        self.assertEqual(detail["uniform_preference"],"neutral")

    def test_equal_progress(self):
        self.assertIsNone(self.panel(False,"equal")["assessment"]["uniform_preference"])

    def test_reverse_preference(self):
        self.assertEqual(self.panel(False,"faster")["assessment"]["uniform_preference"],"ramp")

    def test_veto_has_no_distance(self):
        out = self.panel(False,"ramp_veto")
        self.assertEqual(out["assessment"]["uniform_preference"],"neutral")
        for item in out["matched"]:
            diff = item["assessment"]["contrast"]
            self.assertEqual(diff["reason"],"veto")
            self.assertIsNone(diff["neutral_minus_ramp_m"])


    def test_blocked_panel_despite_eight_gains(self):
        # The earlier panel had six delivery vetoes after each affected walk
        # had tipped. They still block both panel-level claims.
        data = self.panel(False, "late_knees")
        self.assertTrue(data["coverage"] and data["copies_agree"])
        self.assertFalse(data["all_delivered"])
        self.assertEqual(data["assessment"]["counts"], {"ramp":{"miss":4}, "neutral":{"gain":4}})
        self.assertEqual(data["assessment"]["persists"], {"ramp":False, "neutral":False})
        self.assertIsNone(data["assessment"]["uniform_preference"])
        for unit in data["assessment"]["cases"]:
            self.assertEqual(unit["preference"], "neutral")

    def test_unchanged_motor_due_to_slew(self):
        for mode in ("same", "zero_sign"):
            for route in (True, False):
                record = self.panel(route, mode)
                self.assertFalse(record["coverage"])
                self.assertTrue(all(not sample["identified"] for sample in record["matched"]))
                if route:
                    self.assertFalse(record["route_ready"])
                else:
                    self.assertFalse(any(record["assessment"]["persists"].values()))


def wrong_outcome(key):
    def test(self):
        run = self.panel(False,key)
        self.assertFalse(run["assessment"]["persists"]["neutral"])
        self.assertNotEqual(run["assessment"]["uniform_preference"],"neutral")
    return test


for fault in ("absent", "reference", "prefix", "copy", "cross", "delivery", "tie", "previous",
              "one", "miss", "unknown", "restart", "back", "stop"):
    setattr(Synthetic, "test_denied_"+fault, wrong_outcome(fault))


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load(study.PLAN)
        cls.inputs = {k:load(checked(study.ROOT,v)) for k,v in cls.plan["predecessors"].items()}
        cls.packets = {}
        for route in (True,False):
            name = cls.plan["route" if route else "id"]
            rev = cls.plan["source_parent_commit"]
            cls.packets[route] = study.fresh_packets(cls.plan,rev,route,name)

    def test_exact_plan(self):
        study.validate_plan(self.plan)
        other.design(self.plan)
        self.assertEqual(len(study.GATES),63)
        self.assertEqual(sum(v[2] for v in study.GATES), other.TOTAL)
        image = study.controller_image(self.plan)
        self.assertEqual(study.sha(image),active.IMAGE)
        self.assertEqual(study.sha(study.Path(os.environ["QUADRUPED_TEST_CORE"])),active.IMAGE)
        self.assertEqual(study.suite_library(*study.REGISTRATION[:2],image,self.plan),(image,active.IMAGE))

    def test_declaration_packets(self):
        for route, packets in self.packets.items():
            name = self.plan["route" if route else "id"]
            expected,_,_ = other.inputs(self.plan,self.plan["source_parent_commit"],route,name)
            self.assertEqual(list(expected),list(study.keys(route)))
            for p in packets:
                self.assertEqual(encode(p),encode(expected[p["cell_id"]]))
                self.assertEqual(prior.policy(active.predecessor(p)),other.binding(p))

    def test_original_receipt_refused(self):
        pilot = self.inputs["replication"]["route"]["reader"]["archive_relative_path"]
        with self.assertRaises((AssertionError,ValueError)):
            study.linked_route(self.plan,self.plan["source_parent_commit"],pilot)

    def test_crossed_cue(self):
        p = self.packets[True][2]
        core = bridge.LocomotionCore(study.controller_image(self.plan))
        observer = active.Observer(p,io.BytesIO())
        with self.assertRaises(ValueError):
            active.RampSession(core,dict(p),observer)
        session = active.RampSession(core,p,observer)
        self.addCleanup(session.close)
        with self.assertRaises(ValueError):
            session.respond(dict(tick=0),"0"*64)

    def test_real_cue(self):
        # Reissue the two actions on one earlier measured state. No unobserved response is simulated.
        from creature_feedback_session import read_request
        run = self.inputs["replication"]["main"]
        path = study.ARCHIVE.resolve()/run["archive_relative_path"]
        record = load(checked(path,run["receipt"]))
        cell = active.label(2,0,"neutral",0)
        folder = path/("motion-"+cell)
        source = folder.with_suffix(".json")
        self.assertEqual(study.sha(source),record["packets"][cell])
        p = load(source)
        t = record["observations"][cell]["activation"]["alert"]
        self.assertIn(t,(1096,1098))
        core = bridge.LocomotionCore(study.controller_image(self.plan))
        observers, live = [], []
        for arm in ("ramp","neutral"):
            q = dict(p, schema_version=active.SCHEMA,cell_id=active.label(2,0,arm,0),
                     continuation=active.continuation(arm,0),decisions=2160)
            obs = active.Observer(q,io.BytesIO())
            observers.append(obs)
            current = active.RampSession(core,q,obs)
            live.append(current)
            self.addCleanup(current.close)
        last = None
        for i in range(t+1):
            raw = (folder/f"ask_{i:04d}.json").read_bytes()
            frame = read_request(raw,p,i)
            for observer in observers:
                observer.accept(frame,i,last,frame["consumed_reply_sha256"])
            pair = [session.respond(frame,hashlib.sha256(raw).hexdigest()) for session in live]
            last = pair[1]["reply"]
            self.assertEqual(encode(last),(folder/f"reply_{i:04d}.json").read_bytes())
            if i<t:
                self.assertEqual(encode(pair[0]["command"]),encode(pair[1]["command"]))
        self.assertEqual([s.rule.first[0] for s in observers],[t,t])
        self.assertEqual(pair[0]["command"]["stride_prior"],pair[1]["command"]["stride_prior"])
        self.assertTrue(any(a != b and (a|b)&0x7fffffff for a,b in zip(
            pair[0]["reply"]["words"],pair[1]["reply"]["words"],strict=True)))

    def test_reconstruct_terminal(self):
        for route in (True,False):
            packet = self.packets[route][0]
            states = [dict(tick=t,consumed_reply_sha256="a"*64 if t else "") for t in range(packet["decisions"]+1)]
            self.assertIsNone(replay.reconstruct(packet,states,{}))
            with self.assertRaises(AssertionError):
                replay.reconstruct(packet,states[:-1],{})
            with self.assertRaises(AssertionError):
                replay.reconstruct(packet,states,dict(solved_motors={}))
            for bad in ("g"*64, "0"*63, "1"*65, "a"*63+" ", "C"*64, None, b"0"*64):
                with self.subTest(decisions=packet["decisions"], malformed=bad):
                    states[-1]["consumed_reply_sha256"] = bad
                    with self.assertRaises(AssertionError):
                        replay.reconstruct(packet,states,{})


def reject_clock(value):
    def test(self):
        for cell, error in ((active.Cell, ValueError),(other.Cell,AssertionError)):
            with self.assertRaises(error):
                cell.select_command(*value)
    return test


def reject_assignment(key, value):
    def test(self):
        p = deepcopy(self.packets[True][2])
        if key in p:
            p[key] = value
        else:
            p["continuation"][key] = value
        with self.assertRaises(ValueError):
            active.predecessor(p)
        with self.assertRaises(AssertionError):
            other.binding(p)
    return test


def reject_plan(key, value):
    def test(self):
        changed = dict(self.plan, **{key:value})
        with self.assertRaises(ValueError):
            study.validate_plan(changed)
        with self.assertRaises((AssertionError, KeyError, ValueError)):
            other.design(changed)
    return test


for i, args in enumerate(((7,187,1440), (7,187,2159), (7,None,2160), (7,None,-1), (7,None,True),
                          (2,None,1800), (7,("neutral",1440),1500), (7,("neutral",521),1600),
                          (7,("later",1096),1752), (7,("neutral",522.),1450), (7,("neutral",600),522),
                          (True,None,1600), (7,False,1441), (7,"neutral",1440), (7,187,2160),
                          (7,("ramp",521),600), (7,("ramp",1320.),1440), (7,("ramp",1098),1097),
                          (7,("direct",1096),1100), (7,("ramp",1440),1530), (7,("ramp",1220),2160))):
    setattr(Schedule,"test_bad_clock_"+str(i),reject_clock(args))

for i, (name,value) in enumerate((("decisions",1440), ("decisions",1200), ("decisions",1560.),
                                  ("decisions",2161), ("monitor_end",1441), ("monitor_end",1440.),
                                  ("monitor_from",522), ("neutral_steps",32), ("end_family","other"),
                                  ("response","observe"), ("program","v187"), ("family","lateral_wave"),
                                  ("lag",360), ("repetition",1), ("first_tick",180), ("run_length",True),
                                  ("controller_sha256","bad"), ("schema_version",prior.SCHEMA),
                                  ("host","mujoco"), ("cell_id","other"), ("ramp_steps",0), ("ramp_steps",63), ("ramp_steps",64.),
                                  ("response","immediate_wave"), ("program","direct"),
                                  ("schema_version","locolemotion_wave_tail_input_v1"),
                                  ("stop_tilt_rad",.19), ("speed_loss_m_s",.21))):
    setattr(Contract,"test_wrong_packet_"+str(i),reject_assignment(name,value))

for field,val in (("route_steps",1200),("steps",1440),("route_worlds",4),("main_worlds",16),
                  ("split","previous"),("trigger",{}),("gates",[]),("response",{}),("controller_sha256","x"),
                  ("arms",[]),("reader_schedule",{}),("binding_digest",""),("source_pins",[]),
                  ("gate_only_controls",{}),("route","other"),("id","other"),("stop","go"),
                  ("training_data_authority",True),("automatic_adoption",True),("release_authority",True)):
    setattr(Contract,"test_wrong_plan_"+field,reject_plan(field,val))


class WindowReplay(unittest.TestCase):
    """Use complete measured inputs where a dictionary with empty grades used to suffice."""

    @classmethod
    def setUpClass(cls):
        import check_creature_wave_ramp_fixture as fixture

        cls.fixture = fixture
        cls.plan = load(study.PLAN)
        cls.original, cls.owner, cls.binding, cls.payload, cls.previous, cls.prior = fixture.records(cls.plan)

    def test_pilot_window_and_changed_grade(self):
        cell = self.payload["order"][2]
        self.assertIn("_ramp_", cell)
        core = bridge.LocomotionCore(study.controller_image(self.plan))
        row = self.fixture.serial_case(self.original, self.owner, self.plan, cell, core, probe=True)
        self.assertEqual(row["count"], 1560)
        self.assertEqual(set(row["grade"]["stride"]), {"route"})

    def test_full_windows_with_veto(self):
        cell = "rapier_parry_2_1_7_1_direct_0"
        core = bridge.LocomotionCore(study.controller_image(self.plan))
        row = self.fixture.serial_case(self.previous, self.prior, self.plan, cell, core,
                                       fixture_main=True, probe=True)
        marks = row["grade"]["stride"]
        self.assertEqual({k: v["decisions"] for k, v in marks.items()},
                         dict(screen=520, previous=1440, one_cycle=1800, full=2160))
        self.assertEqual(marks["full"]["verdict"], "miss")
        self.assertTrue(marks["full"]["delivery_failures"])

    def test_reader_uses_existing_window_rule(self):
        from check_creature_lean_return_replay import windows
        self.assertIs(replay.windows, windows)

    def test_serial_grade_change_refused(self):
        from creature_stride_transfer_jobs import require_repetition
        first = self.payload["order"][0]
        scores = self.owner["observations"][first]["stride"]
        rows = {first: {"grade": {"stride": scores}}}
        other_rows = deepcopy(rows)
        self.assertEqual(require_repetition(rows, other_rows), ordered_digest(rows))
        other_rows[first]["grade"]["stride"]["route"]["decisions"] -= 1
        with self.assertRaises(AssertionError):
            require_repetition(rows, other_rows)

    def test_interrupted_reader_rejected(self):
        with self.assertRaises((AssertionError, ValueError)):
            study.linked_route(self.plan, self.plan["source_parent_commit"], self.payload["reader"])

    def test_new_route_required(self):
        with self.assertRaises(ValueError):
            study.validate_plan(dict(self.plan, route=self.original.name))
        with self.assertRaises(AssertionError):
            other.design(dict(self.plan, route=self.original.name))

    def test_cannot_replace_old_declaration(self):
        old = load(checked(study.ROOT, self.plan["predecessors"]["original_plan"]))
        self.assertNotEqual(old["route"], self.plan["route"])
        with self.assertRaises(ValueError):
            study.validate_plan(old)
        with self.assertRaises(AssertionError):
            other.design(old)

    def test_linked_failure_must_be_immutable(self):
        refs = self.plan["predecessors"]
        info = {k: load(checked(study.ROOT, path)) for k, path in refs.items()}
        info["refusal"]["pilot_independently_verified"] = True
        with self.assertRaises(ValueError):
            study.preserve(info, refs)


class TimingReference(unittest.TestCase):
    """The winner is a historical comparator. Only a fresh pilot admits this main."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load(study.PLAN)
        cls.refs = cls.plan["predecessors"]
        cls.rows = {k:load(checked(study.ROOT,p)) for k,p in cls.refs.items()}

    def test_linked_timing_result(self):
        study.preserve_lead(self.rows, self.refs)
        other.confirm_reference(self.plan, self.rows)

    def reject_change(self, key, path, bad):
        change = deepcopy(self.rows[key])
        target = change
        for field in path[:-1]:
            target = target[field]
        self.assertNotEqual(target[path[-1]], bad)
        target[path[-1]] = bad
        inputs = dict(self.rows, **{key:change})
        with self.assertRaises(ValueError):
            study.preserve_lead(inputs, self.refs)
        with self.assertRaises(AssertionError):
            other.confirm_reference(self.plan, inputs)

    def test_selected_arm_must_match(self):
        self.reject_change("lead_result", ["uniform_preference"], "neutral")

    def test_history_must_be_independent(self):
        self.reject_change("lead_history", ["independent_agreement"], False)

    def test_all_starts_required(self):
        self.reject_change("lead_result", ["main", "graded"], 23)

    def test_historical_pilot_pair(self):
        self.reject_change("lead_result", ["main", "prior", "owner_sha256"], "0"*64)

    def test_old_reader_must_be_bound(self):
        self.reject_change("lead_result", ["main", "reader", "receipt", "sha256"], "1"*64)

    def test_unchanged_warning_required(self):
        self.reject_change("lead_history", ["decision", "history_ok"], False)

    def test_previous_pilot_cannot_authorize(self):
        original = self.rows["lead_result"]["route"]["reader"]["archive_relative_path"]
        self.assertFalse(original.startswith(self.plan["route"]+"-verification-"))
        with self.assertRaises((AssertionError, ValueError)):
            study.linked_route(self.plan, self.plan["source_parent_commit"], original)


class ReconstructionHistory(unittest.TestCase):
    """An earlier review certifies the old bytes, while a fresh run uses the live file."""

    @classmethod
    def setUpClass(cls):
        from pathlib import Path
        from creature_lean_return_contract import verify_reader_history
        from check_creature_lean_return_inputs import check_reader_versions

        cls.checks = [(verify_reader_history, ValueError), (check_reader_versions, AssertionError)]
        folder = Path(__file__).resolve().parent
        receipt = load(folder / "creature_lean_reader_check_result_v1.json")
        cls.recorded = receipt["summary"]["controls"]["script"]
        cls.source = (folder / "creature_jolt_reconstruction.py").read_bytes()

    def test_earlier_reconstruction_digest(self):
        import hashlib

        for verify, error in self.checks:
            with self.subTest(check=verify.__name__):
                verify(self.source, self.recorded)
                for digest in (hashlib.sha256(self.source).hexdigest(), "0" * 64):
                    with self.assertRaises(error):
                        verify(self.source, digest)

    def test_only_registered_reader_extension(self):
        lines = self.source.splitlines(keepends=True)
        variants = (self.source + b"\n", b"".join(lines[:60] + lines[65:]),
                    self.source.replace(b"horizon = 300", b"horizon = 301"),
                    self.source.replace(b"horizon = 1200", b"horizon = 1199"))
        for verify, error in self.checks:
            for i, bad in enumerate(variants):
                with self.subTest(check=verify.__name__, mutation=i):
                    self.assertNotEqual(bad, self.source)
                    with self.assertRaises(error):
                        verify(bad, self.recorded)


class WarningInventory(unittest.TestCase):
    """The new landing files must stay outside the earlier six-file inventory."""

    @classmethod
    def setUpClass(cls):
        import creature_rapier_warning_contract as warning

        cls.warning = warning
        cls.original = load(warning.PLAN)
        cls.paths = [row for row in cls.original["source_pins"]
                     if "creature_rapier_" in row["path"] and row["path"].endswith(".py")]

    def test_published_inventory(self):
        self.assertEqual(len(self.paths), 6)
        self.warning.validate_plan(self.original)

    def test_changed_comparison(self):
        from unittest.mock import patch

        real = self.warning.sha

        def altered(path):
            return "0" * 64 if path == self.warning.COMPONENT else real(path)

        with patch.object(self.warning, "sha", altered):
            with self.assertRaisesRegex(ValueError, "Changed warning comparison"):
                self.warning.validate_plan(self.original)

    def test_changed_source_bytes(self):
        altered = deepcopy(self.original)
        row = next(row for row in altered["source_pins"] if row in self.paths)
        row["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Changed warning plan"):
            self.warning.validate_plan(altered)

    def test_substituted_source(self):
        altered = deepcopy(self.original)
        row = next(row for row in altered["source_pins"] if row in self.paths)
        row["path"] = "sdk/discovery/creature_rapier_landing.py"
        with self.assertRaisesRegex(ValueError, "Changed warning plan"):
            self.warning.validate_plan(altered)
