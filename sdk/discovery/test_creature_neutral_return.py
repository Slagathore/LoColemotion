"""Exercise the measured warning, actual command change and paired rejection paths."""

from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import unittest

from creature_batch import bridge
from creature_command_packet import encode
from creature_command_sources import checked
import creature_neutral_return as active
import creature_neutral_return_contract as study
import check_creature_neutral_return_inputs as independent
import check_creature_neutral_return_replay as replay
import creature_stride_transfer_jobs as jobs
from creature_stride_repeat_action import Cell as Original
from test_creature_cycle_watch import packet as example, sample


def simple(arm="neutral", copy=0):
    p = example()
    p.update(schema_version=active.SCHEMA, assignment=dict(cell_id="amplitude_2_1_7_0"),
             cell_id=active.label(2,0,arm,copy), continuation=active.continuation(arm,copy))
    return p


def get_fixture(plan, role):
    from run_creature_host_caps import marker
    clock = study.load(checked(study.ROOT, plan["predecessors"]["clock"]))
    home = study.ARCHIVE.resolve(strict=True)/clock["route"]["archive_relative_path"]
    receipt = study.load(checked(home, clock["route"]["receipt"]))
    k = active.label(2,0,role,0)
    where = home/("motion-"+k)
    source = where.with_suffix(".json")
    assert study.sha(source) == receipt["packets"][k]
    p = study.load(source)
    assert p["attempt_id"] == home.name and p["cell_id"] == k
    assert p["source_commit"] == clock["source_commit"] and p["continuation"]["program"] == role
    meta = marker(where/"stdout.log", "LOCO_ROUTE_RESULT ")
    assert meta == receipt["observations"][k]["metadata"]
    return where, p, meta


class Schedule(unittest.TestCase):
    def test_fixed_programs(self):
        for t in range(1440):
            for arm, code in (("r7", None), ("v187", 187)):
                self.assertEqual(active.variant(arm,t,1098), code)
                for cell in (active.Cell, independent.Cell):
                    self.assertEqual(cell.select_command(7, code, t), Original.select_command(7, code, t))
            self.assertEqual(active.variant("neutral", t, None), 187)

    def test_restart_edges(self):
        for t0 in (522, 823, 1098, 1342):
            trace = []
            for tick in range(t0-1, t0+98):
                index = active.variant("neutral", tick, t0)
                self.assertEqual(index, 187 if tick<t0 else ("neutral", t0))
                target = active.Cell.select_command(7, index, tick)
                self.assertEqual(target, independent.Cell.select_command(7, index, tick))
                if tick >= t0:
                    self.assertEqual(target[0], "lateral_wave")
                    trace.append(target[1])
            self.assertEqual(trace[:32], [0.]*32)
            self.assertTrue(all(trace[i+1]>trace[i] for i in range(31,95)))
            self.assertEqual(trace[63], .5)
            self.assertEqual(trace[95:], [1.]*3)

    def test_probes(self):
        for n in (1200,1440):
            for t in (None,522,1080,1098,n-96,n-1):
                order = active.probes(n,t)
                self.assertEqual(order, replay.clocks(t,n))
                self.assertEqual(sorted(set(order)), list(order))
                self.assertLess(max(order), n)
                if t is not None:
                    self.assertIn(t,order)

    def test_one_latch(self):
        data = io.BytesIO()
        observer = active.Observer(simple(), data)
        reply = dict(test=0)
        digest = hashlib.sha256(encode(reply)).hexdigest()
        for t in range(1201):
            speed = 1. if t < 520 or 680 <= t < 970 else 0.
            w = digest if t else ""
            q = sample(t, speed, speed, digest=w)
            observer.accept(q, t, reply if t else None, w)
            self.assertIs(q, observer.last_frame)
            self.assertEqual(observer.rule.first[0], 522 if t>=522 else None)
        observer.finish()
        self.assertEqual(len(data.getvalue().splitlines()),1201)

    def test_no_late_speed(self):
        observer = active.Observer(simple(), io.BytesIO())
        digest = hashlib.sha256(encode({})).hexdigest()
        for t in range(1201):
            v = 1. if t < 521 else 0.
            w = digest if t else ""
            observer.accept(sample(t,v,v,nose=.25 if t>=520 else 0.,digest=w), t, {} if t else None, w)
        observer.finish()
        self.assertEqual(observer.watch.alert,522)
        self.assertIsNone(observer.rule.first[0])

    def test_stale_observer(self):
        p = simple()
        for bad in (None, active.Observer(deepcopy(p), io.BytesIO())):
            with self.assertRaises(ValueError):
                active.NeutralSession(None,p,bad)

    def test_response_clock(self):
        row = dict(identified=True,alerts=[None,1103,1103],common=1103,cells=["base","control","active"])
        trace = dict(active=dict(position=[[t/100.] for t in range(1201)]))
        def measure(**replace):
            return active.response(dict(matched=[dict(row,**replace)]),trace,1200)[0]
        case = measure()
        self.assertTrue(case["covered"] and case["positive_tail"])
        self.assertAlmostEqual(case["tail_m"],.01)
        self.assertAlmostEqual(case["ramp_m"],.64)
        self.assertAlmostEqual(case["neutral_m"],.32)
        self.assertFalse(measure(common=1104)["covered"])
        self.assertFalse(measure(alerts=[520,1103,1103])["covered"])
        self.assertFalse(measure(identified=False)["positive_tail"])
        trace["active"]["position"][-1] = trace["active"]["position"][-2]
        self.assertFalse(measure()["positive_tail"])

    def test_order(self):
        for route in (True,False):
            keys = list(study.keys(route))
            self.assertEqual(len(keys),6 if route else 24)
            self.assertEqual([k.split("_")[-2] for k in keys[::2]],
                             ["r7","v187","neutral"] if route else
                             ["neutral","v187","r7"]*2+["r7","v187","neutral"]*2)
            self.assertEqual(len(set(keys)),len(keys))
            self.assertEqual(set(study.keys(route).values()),{103})
            self.assertEqual(len(jobs.divide(keys,route,lean=True)),4)

    def test_partition(self):
        cmd = jobs.command("file","sha",2,lean=True,neutral=True)
        self.assertEqual(cmd[3], "from creature_neutral_return_jobs import read_partition; read_partition()")
        for broken in (dict(), dict(lean=True,reach=True), dict(lean=True,plant=True),
                       dict(lean=True,timed=True)):
            with self.assertRaises(AssertionError):
                jobs.command("file","sha",2,neutral=True,**broken)

    def test_wrong_order(self):
        with self.assertRaises(ValueError):
            list(active.schedule(1))
        with self.assertRaises(ValueError):
            active.continuation("neutral",True)
        with self.assertRaises(ValueError):
            active.decision([example()],{}, {},True)

    def test_failed_coverage(self):
        with self.assertRaises(ValueError):
            active.decision([simple()],{}, {},True)
        with self.assertRaises(AssertionError):
            replay.certify(None,{}, {},{},dict(observations={}),True,{})


class Comparison(unittest.TestCase):
    """Fabricated signed motion tables test the verdicts only, never an observed walk."""

    @staticmethod
    def panel(route, fault=None):
        from unittest.mock import Mock, patch
        from creature_feedback_replay import double, words
        from creature_lean_return_comparison import ISSUED, SENSED
        n, cue = (1200 if route else 1440), 1098
        packets, outcomes, signals, logs, rows = {}, {}, {}, {}, {}
        for b,s,role,r in active.schedule(route):
            cell = active.label(b,s,role,r)
            packets[cell] = dict(cell_id=cell,attempt_id="test",host=active.HOST,decisions=n,schema_version=active.SCHEMA)
            changed = role == "neutral"
            ref = role == "r7"
            affected = b == 2 and s == 0 and r == 0
            fire = cue if not ref or (affected and fault=="reference") else None
            delivered = not (affected and changed and fault=="joint")
            bad = role=="v187" or changed and affected and fault=="tilt"
            dist = 1. if ref else 2.
            def marker(failed):
                return dict(displacement_m=dist,full_m=dist,positive=True,
                            first_at_600hz=5*1160 if failed else None,verdict="miss" if failed else "eligible",
                            screen=dict(failures={"tilt":[1160,120]} if failed else {}),
                            ties=[["tilt",None]] if failed else [])
            endpoint = marker(bad)
            intervals = dict(route=endpoint) if route else dict(screen=marker(False),full=endpoint)
            if changed and affected and fault=="tie":
                intervals["full"]["displacement_m"] = 1.
            if changed and affected and fault=="unknown":
                intervals["full"]["verdict"] = "unknown"
            initial, later = [.5]*8, [-.25]*8
            command = later if changed else initial
            a = [words(x) for x in command]
            other = [words(x) for x in (initial if changed else later)]
            if changed and affected and fault=="alternative":
                other[2] = 0
            marks = dict(alert=fire,probes=[dict(tick=cue,measured=a,alternative=other)],
                         screen=True,extension=None if route else True)
            outcomes[cell] = dict(stride=intervals,delivery_eligible=delivered,activation=marks)
            rows[cell] = dict(stride=intervals,delivery=delivered,activation=marks)
            values = {k:[0.]*(n+1) for k in SENSED}
            values["observed_input"] = ["input"]*n
            for k in ISSUED:
                values[k] = [[0.]*8]*n
            values["delivered"][cue] = command
            values["host_words"][cue] = a
            values["schedule"][181] = "ref" if ref else "stride"
            values["schedule"][cue] = role
            values["position"] = [[0.]]*(n+1)
            values["position"][-1] = [0.] if changed and fault=="tail" else [dist]
            if affected and changed and fault=="prefix":
                values["ground"][cue] = 1.
            if affected and changed and fault=="copy":
                values["height"][-1] = 7.
            signals[cell] = values
            observed = {k:[[double(z) for z in y] for y in series]
                        if k in ("delivered", "baseline", "proposal", "canonical", "applied") else series
                        for k,series in values.items()}
            logs[cell] = [{k:series[i] for k,series in observed.items() if i<len(series)} for i in range(n+1)]
        decision = active.decision(list(packets.values()),outcomes,signals,route)
        ordered = list(study.keys(route))
        assert decision == study.decision([packets[k] for k in ordered], {k:outcomes[k] for k in ordered},
                                          {k:signals[k] for k in ordered},route)
        owner = dict(observations=outcomes,result=decision)
        def journal(home,p):
            t = rows[p["cell_id"]]["activation"]["alert"]
            empty = [None]*5 + [[None]]
            found = [None]*5 + [[t]]
            return [empty]*(n+1) if t is None else [empty]*t+[found]*(n+1-t)
        folder = Mock()
        folder.glob.return_value = list(packets)
        with patch.object(replay,"trace",side_effect=journal):
            actual = replay.certify(folder,packets,logs,rows,owner,route,{})
        return actual

    def test_pilot_ungraded(self):
        result = self.panel(True)
        self.assertTrue(result["coverage"] and result["route_ready"])
        self.assertIsNone(result["assessment"])
        self.assertIsNone(result["neutral_lead"])

    def test_route_missing_switch(self):
        self.assertFalse(self.panel(True,"prefix")["route_ready"])

    def test_pass_requires_all(self):
        result = self.panel(False)
        self.assertEqual(result["assessment"]["counts"],{"gain":4})
        self.assertTrue(result["neutral_lead"])
        self.assertFalse(result["walking_authority"] or result["confirmed_gain"])

    def test_failed_comparisons(self):
        for fault in ("joint","tilt","tie","unknown","prefix","tail","alternative","reference","copy"):
            with self.subTest(fault=fault):
                result = self.panel(False,fault)
                self.assertFalse(result["neutral_lead"])
                if fault in ("copy","tail","reference","joint"):
                    self.assertTrue(result["assessment"]["finite_lead"])
                if fault in ("alternative","prefix","reference"):
                    self.assertFalse(result["coverage"])


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = study.load(study.PLAN)
        cls.prior = independent.reference(cls.plan)
        failed = study.load(study.ROOT/cls.plan["predecessors"]["failed_neutral"]["path"])
        recorded = study.ARCHIVE/failed["owner"]["archive_relative_path"]
        cls.recorded = study.load(recorded/("motion-"+next(iter(failed["recordings"]))+".json"))
        cls.core = bridge.LocomotionCore(study.controller_image(cls.plan))

    def test_full_plan(self):
        study.validate_plan(self.plan)
        independent.design(self.plan)
        self.assertEqual(study.GATES[-1][2]+1209,independent.TOTAL)
        self.assertEqual(sum(k[2] for k in study.GATES),independent.TOTAL)
        self.assertEqual(len(study.GATES),61)

    def test_controller(self):
        library = study.controller_image(self.plan)
        self.assertEqual(study.sha(library),active.IMAGE)
        self.assertEqual(study.sha(Path(os.environ["QUADRUPED_TEST_CORE"])),active.IMAGE)
        for item in study.GATES[-3:]:
            self.assertEqual(study.suite_library(*item[:2],library,self.plan),(library,active.IMAGE))
        self.assertNotEqual(study.suite_library(*study.GATES[-4][:2],library,self.plan)[1],active.IMAGE)

    def test_scope(self):
        for name in ("frequency","bodies","experiment","seed","eligibility","controller_sha256",
                     "condition","starts","gate_only_controls"):
            self.assertEqual(self.prior[name],self.plan[name])
        for name in ("automatic_adoption","challenge_execution_authority","qualification_authority",
                     "release_authority","training_data_authority","physical_acceptance_authority",
                     "model_trained","equivalence_authority","world_build_count","solver_steps"):
            self.assertFalse(self.plan[name])

    def test_source(self):
        for target in ("sdk/discovery/creature_neutral_return.py", "sdk/adapters/rapier/src/development/creature_signed_feedback.rs"):
            altered = dict(self.plan)
            altered["source_pins"] = [r for r in self.plan["source_pins"] if r["path"] != target]
            with self.assertRaises(ValueError):
                study.validate_plan(altered)
            with self.assertRaises(AssertionError):
                independent.design(altered)

    def test_probe_contract(self):
        signal = [dict(alert=None) for _ in range(1200)] + [{}]
        for t in active.probes(1200,None):
            signal[t].update(probe=dict(tick=t,changed=[]))
        record = dict(activation=dict(alert=None,screen=False,extension=None,changed=[],
                                      probes=[q["probe"] for q in signal if "probe" in q]))
        replay.switches(signal,record)
        signal[521]["alert"] = 521
        with self.assertRaises(AssertionError):
            replay.switches(signal,record)
        signal[521]["alert"] = None
        del signal[600]["probe"]
        with self.assertRaises(AssertionError):
            replay.switches(signal,record)

    def test_complete_measured_opening(self):
        # Regrade a real, silent opening in memory under the new schema.
        # Its recorded raw messages contain the same unaltered opening.
        from run_creature_feedback import case
        import creature_feedback_replay as raw_reader
        where, src, metadata = get_fixture(self.plan,"r7")
        p = dict(src,schema_version=active.SCHEMA,continuation=active.continuation("r7",0))
        self.assertEqual(active.policy(p), independent.binding(p))
        observed, signals = case(where,p,metadata,self.plan,True,stride_core=self.core)
        self.assertEqual(len(signals["native_sample"]),1201)
        self.assertIsNone(observed["activation"]["alert"])
        raw, full, stamps = raw_reader.messages(where,p,metadata)
        from creature_stride_transfer_jobs import reconstruct_delivery
        import creature_jolt_reconstruction as general
        self.assertIsNone(reconstruct_delivery(full,raw["samples"],observed,replay,general,False,False,True))
        for flags in ((False,False,False),(True,False,True),(False,True,True)):
            with self.assertRaises(AssertionError):
                reconstruct_delivery(full,raw["samples"],observed,replay,general,*flags)
        views, failed = raw_reader.survey(p["cell_id"],full,raw,observed["delivery"],
                                          self.plan["godot_version"],None,signed=p["envelope"])
        tags, first, path = raw_reader.replay(full,where,self.core,p["assignment"]["profile"],views,stamps,raw)
        grade = raw_reader.recount(full,views,raw,tags,first,path,observed,True,None)
        replay.windows(full,views,raw,failed,tags,first,path,observed,True,None,grade)
        self.assertIsNone(replay.switches(views,observed)["alert"])
        self.assertEqual(len(tags),1200)
        self.assertEqual([x["host_words"] for x in views[:-1]],signals["host_words"])

    def test_reject_wrong_grader(self):
        from run_creature_feedback import case
        where, src, metadata = get_fixture(self.plan,"r7")
        p = dict(src,schema_version=active.SCHEMA,continuation=active.continuation("r7",0))
        with self.assertRaisesRegex(ValueError,"Crossed neutral plan"):
            case(where,p,metadata,dict(self.plan,schema_version="other"),True,stride_core=self.core)

    def test_alert_on_measured_prefix(self):
        # Both variants replay the immutable requests through the first changed
        # reply. Never consume that alternative or infer a resulting state.
        from creature_feedback_session import read_request
        where, src, meta = get_fixture(self.plan,"v187")
        first = replay.trace(where.parent,src)[-1][5][0]
        self.assertEqual(first,1098)
        streams, live = [], []
        self.addCleanup(lambda: [item.close() for item in live])
        for arm in ("v187","neutral"):
            p = dict(src, cell_id=active.label(2,0,arm,0),schema_version=active.SCHEMA,
                     continuation=active.continuation(arm,0))
            self.assertEqual(active.policy(p),independent.binding(p))
            stream = active.Observer(p, io.BytesIO())
            streams.append(stream)
            live.append(active.NeutralSession(self.core,p,stream))
        prior = None
        records = []
        for i in range(first+1):
            raw = (where/f"ask_{i:04d}.json").read_bytes()
            snap = read_request(raw,src,i)
            ticket = hashlib.sha256(raw).hexdigest()
            for stream in streams:
                stream.accept(snap,i,prior,snap["consumed_reply_sha256"])
            records = [s.respond(snap,ticket) for s in live]
            continued, interrupted = records
            prior = continued["reply"]
            self.assertEqual(encode(prior),(where/f"reply_{i:04d}.json").read_bytes())
            if i < first:
                self.assertEqual(encode(continued["command"]),encode(interrupted["command"]))
                self.assertEqual(continued["reply"]["words"],interrupted["reply"]["words"])
        self.assertEqual([s.rule.first[0] for s in streams],[first,first])
        self.assertNotEqual(continued["reply"]["words"],interrupted["reply"]["words"])
        self.assertEqual(interrupted["command"]["request"]["command"]["gait_amplitude"],0.)
        self.assertEqual(interrupted["command"]["request"]["command"]["gait_family_id"],"lateral_wave")
        self.assertEqual(continued["command"]["stride_prior"],interrupted["command"]["stride_prior"])
        with self.assertRaises(ValueError):
            live[-1].respond(snap,ticket)

    def test_missing_monitor_update(self):
        where, src, meta = get_fixture(self.plan,"v187")
        p = dict(src, schema_version=active.SCHEMA,continuation=active.continuation("v187",0))
        observer = active.Observer(p, io.BytesIO())
        session = active.NeutralSession(self.core,p,observer)
        self.addCleanup(session.close)
        snap = study.load(where/"ask_0000.json")["snapshot"]
        with self.assertRaises(ValueError):
            session.respond(snap,"0"*64)
        observer.accept(snap,0,None,"")
        with self.assertRaises(ValueError):
            session.respond(deepcopy(snap),"0"*64)



    def test_retained_packet_lengths(self):
        for route, count in ((True,1200),(False,1440)):
            packets, _, _ = independent.inputs(self.plan, self.plan["source_parent_commit"], route,
                                                self.plan["route" if route else "id"])
            frames = [dict(tick=i,consumed_reply_sha256="a"*64 if i else "") for i in range(count+1)]
            import creature_jolt_reconstruction as meter
            for item in packets.values():
                self.assertEqual(item["decisions"], count)
                self.assertIsNone(jobs.reconstruct_delivery(item, frames, {}, replay, meter, False, False, True))

    def test_first_reader_interruption(self):
        refs = self.plan["predecessors"]
        data = study.load(study.ROOT/refs["failed_neutral"]["path"])
        self.assertTrue(data["invalid"])
        self.assertEqual(data["component"],refs["first_comparison"])
        self.assertEqual(data["technical"]["graded"],0)
        self.assertEqual(data["technical"]["withheld"],24)
        self.assertEqual(len(data["recordings"]),6)
        self.assertTrue(all(v["wrong_horizon"] == 145 and v["commands"] == 1200 for v in data["recordings"].values()))

    def test_unchanged_exposure(self):
        original = study.load(study.ROOT/self.plan["predecessors"]["first_decl"]["path"])
        for key in ("route", "id", "source_parent_commit", "schema_version", "binding_digest"):
            self.assertNotEqual(original[key], self.plan[key])
        for key in ("controller_sha256", "trigger", "response", "costs", "seed", "hosts", "measurement",
                    "authority", "selection", "arms", "controls", "route_rule", "combined_rule", "rule", "stop"):
            self.assertEqual(self.plan[key], original[key])

    def test_reject_historical_reader_on_first_packet(self):
        import creature_jolt_reconstruction as general
        first = study.load(study.ROOT/self.plan["predecessors"]["failed_neutral"]["path"])
        records = study.ARCHIVE/first["owner"]["archive_relative_path"]
        label = next(iter(first["recordings"]))
        packet = study.load(records/("motion-"+label+".json"))
        frames = [dict(tick=i,consumed_reply_sha256="a"*64 if i else "") for i in range(1201)]
        with self.assertRaises(AssertionError):
            general.reconstruct(packet, frames, {})
        self.assertIsNone(replay.reconstruct(packet, frames, {}))

    def test_horizon_without_duplicate_zero(self):
        packets, _, _ = independent.inputs(self.plan,self.plan["source_parent_commit"],True,self.plan["route"])
        first = next(iter(packets.values()))
        frames = [dict(tick=i,consumed_reply_sha256="a"*64 if i else "") for i in range(1201)]
        for samples in (frames[1:],frames[:-1],frames+[frames[-1]]):
            with self.assertRaises(AssertionError):
                replay.reconstruct(first,samples,{})
        with self.assertRaises(AssertionError):
            replay.reconstruct(first,frames,{"solved_motors":None})

    def test_extra_effort_channel(self):
        packets, _, _ = independent.inputs(self.plan,self.plan["source_parent_commit"],False,self.plan["id"])
        packet = next(iter(packets.values()))
        frames = [dict(tick=i,consumed_reply_sha256="b"*64 if i else "") for i in range(1441)]
        for field in ("engine_sha256","jolt_meter"):
            with self.assertRaises(AssertionError):
                replay.reconstruct(dict(packet,**{field:"unknown"}),frames,{})
        for tick in (0,1,1440):
            rows = frames[:]
            rows[tick] = dict(rows[tick],solved_motors={})
            with self.assertRaises(AssertionError):
                replay.reconstruct(packet,rows,{})


def invalid_envelope(index, key, value):
    def test(self):
        p = dict(self.recorded)
        rows = [dict(tick=i,consumed_reply_sha256="b"*64 if i else "") for i in range(1201)]
        if index is None:
            p[key] = value
        else:
            rows[index][key] = value
        with self.assertRaises((ValueError,AssertionError)):
            replay.reconstruct(p,rows,{})
    return test


for num,(at,key,val) in enumerate([
    (None,"host","godot_jolt"), (None,"schema_version","locolemotion_lean_return_input_v1"),
    (None,"controller_sha256","0"*64), (None,"feedback_schema","other"), (None,"seed",True),
    (None,"decisions",1200.), (None,"decisions",145), (None,"decisions",1440),
    (None,"cell_id","rapier_parry_4_1_7_0_r7_0"), (None,"cell_id","rapier_parry_2_1_7_0_r7_1"),
    (0,"tick",False), (1,"tick",True), (1176,"tick",1175), (1200,"tick",1199),
    (0,"consumed_reply_sha256","a"*64), (1,"consumed_reply_sha256",""),
    (1200,"consumed_reply_sha256","f"*63), (1,"consumed_reply_sha256","g"*64)
]):
    setattr(Plan, "test_envelope_%02d" % num, invalid_envelope(at,key,val))


class Replication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = study.load(study.PLAN)
        cls.refs = cls.plan["predecessors"]
        cls.prior = {k: study.load(checked(study.ROOT, v)) for k,v in cls.refs.items()}
        cls.fresh = list(study.keys(False))
        cls.old = list(cls.prior["lead"]["main"]["outcomes"])

    def test_signed_match(self):
        self.assertEqual(set(self.fresh), set(self.old))
        self.assertEqual(self.fresh[:2], ["rapier_parry_4_1_7_1_neutral_1", "rapier_parry_4_1_7_0_neutral_1"])
        self.assertEqual(self.fresh[-2:], ["rapier_parry_2_1_7_1_neutral_0", "rapier_parry_2_1_7_0_neutral_0"])
        self.assertTrue(all(a != b for a,b in zip(self.fresh,self.old,strict=True)))

    def test_separate_builders(self):
        for route in (True,False):
            name = self.plan["route" if route else "id"]
            revision = self.plan["source_parent_commit"]
            inputs = study.fresh_packets(self.plan,revision,route,name)
            packets,_,_ = independent.inputs(self.plan,revision,route,name)
            self.assertEqual(list(study.keys(route)), list(packets))
            self.assertEqual([v["cell_id"] for v in inputs], list(packets))
            for supplied,expected in zip(inputs,packets.values(),strict=True):
                self.assertEqual(study.encode(supplied),study.encode(expected))

    def test_actual_score_order(self):
        from unittest.mock import patch
        with patch.object(study, "original_decision", return_value="ordered") as compare:
            for route in (True,False):
                keys = list(study.keys(route))
                inputs = [dict(cell_id=k) for k in keys]
                measurements = dict.fromkeys(keys)
                self.assertEqual(study.decision(inputs,measurements,measurements,route),"ordered")
                expected = list(study.keys()) if route else self.old
                self.assertEqual([v["cell_id"] for v in compare.call_args.args[0]], expected)
                self.assertEqual([v["cell_id"] for v in inputs],keys)

    def test_fresh_proof_required(self):
        old = self.prior["lead"]["route"]["reader"]["archive_relative_path"]
        with self.assertRaises(ValueError):
            study.linked_route(self.plan,self.plan["source_parent_commit"],old)

    def test_earlier_score(self):
        study.verify_lead(self.prior,self.refs)
        self.assertEqual(self.prior["lead"]["main"]["decision"]["assessment"]["counts"],{"gain":4})


def broken_sequence(field, action):
    def test(self):
        keys = self.fresh[:]
        order = [self.fresh, self.fresh, self.fresh]
        if action == "earlier":
            keys = self.old
        if action == "swap":
            keys[0], keys[1] = keys[1], keys[0]
        if action == "truncated":
            keys.pop()
        if action == "duplicate":
            keys[1] = keys[0]
        order[field] = keys
        with self.assertRaises(ValueError):
            study.decision([dict(cell_id=k) for k in order[0]],
                           dict.fromkeys(order[1]),dict.fromkeys(order[2]),False)
    return test


for field in (0,1,2):
    for action in ("earlier","swap","truncated","duplicate"):
        setattr(Replication, f"test_reject_order_{field}_{action}", broken_sequence(field,action))


def broken_original(path, value):
    def test(self):
        old = dict(self.prior)
        label, *items = path.split(".")
        q = old[label] = deepcopy(old[label])
        for item in items[:-1]:
            q = q[int(item) if item.isdigit() else item]
        q[items[-1]] = value
        with self.assertRaises(ValueError):
            study.verify_lead(old, self.refs)
    return test


for index, (field, value) in enumerate((
        ("lead.main.graded",23), ("lead.main.technical_invalid",1), ("lead.main.withheld",1),
        ("lead.main.complete",False), ("lead.main.success",False), ("lead.main.delivery_review",False),
        ("lead.main.prior.verification","stale"), ("lead.main.prior.owner_sha256","0"*64),
        ("lead.controller_sha256","old"), ("lead.seed",0), ("lead.neutral_lead",False),
        ("lead.main.decision.copies_agree",False), ("lead.main.decision.assessment.counts",{"gain":3}),
        ("lead.main.decision.matched.7.identified",False), ("lead.main.decision.resumption.0.tail_m",0.),
        ("events.decision.frames",34583), ("events.independent_agreement",False),
        ("evidence.previous_component",{}))):
    setattr(Replication, f"test_reject_previous_{index}", broken_original(field,value))


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = study.load(study.PLAN)
        ref = cls.plan["predecessors"]["failed_handoff"]
        cls.closed = study.load(checked(study.ROOT, ref))
        cls.pilot = cls.closed["route"]["decision"]

    def test_default_roster(self):
        self.assertEqual(list(study.keys().items()), list(study.keys(True).items()))
        self.assertEqual(list(study.keys()), list(self.closed["route"]["observed_cells"]))
        self.assertEqual((len(study.keys()), len(study.keys(False))), (6, 24))

    def test_role_type(self):
        for value in (0, 1, None, "route"):
            with self.assertRaises(ValueError):
                study.keys(value)

    def test_complete_neutral_route(self):
        study.confirm_pilot(self.pilot)
        self.assertTrue(self.closed["verified_pilot"])
        self.assertTrue(self.closed["handoff_invalid"])
        self.assertEqual(self.closed["technical"]["withheld"], 24)

    def test_previous_verification_refused(self):
        name = self.closed["route"]["reader"]["archive_relative_path"]
        with self.assertRaises(ValueError):
            study.linked_route(self.plan, self.plan["source_parent_commit"], name)

    def test_missing_verification_refused(self):
        with self.assertRaises(ValueError):
            study.linked_route(self.plan, self.plan["source_parent_commit"], None)

    def test_reordered_signs(self):
        record = deepcopy(self.pilot)
        record["matched"].reverse()
        with self.assertRaises(ValueError):
            study.confirm_pilot(record)


def reject_pilot(field, value):
    def reject(self):
        record = deepcopy(self.pilot)
        row = record
        *steps, name = field.split(".")
        for part in steps:
            row = row[int(part) if part.isdigit() else part]
        row[name] = value
        with self.assertRaises(ValueError):
            study.confirm_pilot(record)
    return reject


for key, item in (
        ("route", False),
        ("worlds", 5),
        ("controls", 7199),
        ("all_switched", False),
        ("coverage", False),
        ("route_ready", False),
        ("neutral_lead", False),
        ("assessment", {}),
        ("all_delivered", False),
        ("observed_before_response", True),
        ("matched", []),
        ("resumption", []),
        ("matched.0.cells", []),
        ("matched.0.common", 1104),
        ("matched.1.alerts", [None, 1097, 1098]),
        ("matched.0.changed_slots", []),
        ("matched.1.identified", False),
        ("matched.1.earlier_difference", True),
        ("matched.0.stride_delivered", False),
        ("resumption.1.covered", False),
        ("resumption.0.cell", "wrong"),
):
    setattr(Handoff, "test_refuse_"+key.replace(".", "_"), reject_pilot(key, item))


def incorrect_plan(key, value):
    def test(self):
        plan = dict(self.plan)
        plan[key] = value
        with self.assertRaises(ValueError):
            study.validate_plan(plan)
        with self.assertRaises(AssertionError):
            independent.design(plan)
    return test


def incorrect_command(opening, index, tick):
    def test(self):
        with self.assertRaises(ValueError):
            active.Cell.select_command(opening,index,tick)
        with self.assertRaises(AssertionError):
            independent.Cell.select_command(opening,index,tick)
    return test


def wrong_clock(key, value):
    def test(self):
        p = simple()
        p["continuation"][key] = value
        with self.assertRaises(ValueError):
            active.Observer(p,io.BytesIO())
    return test


for k,v in dict(trigger={}, response={}, seed=1, id="previous", route="previous", source_parent_commit="old",
                costs={}, arms=["r7"], reader_schedule={}, gate_only_controls={}, gates=[], main_worlds=25, replication={}, order="old",
                route_worlds=5, training_data_authority=True, qualification_authority=True, starts=[.0045],
                route_steps=1199, steps=1500, independent_reader="old", frequency=60, model_trained=True,
                binding_digest="5"*64, controller_sha256="e"*64, combined_rule="omit", test_images={},
                measured_hosts=[], budget="more", release_authority=True, bodies=[2]).items():
    setattr(Plan,"test_plan_"+k,incorrect_plan(k,v))

for i,(op,tag,t) in enumerate([
        (6,None,12),(True,187,300),(7,False,3),(7,187.,400),(7,128,810),(7,"neutral",810),
        (7,187,-1),(7,None,1440),(7,187,True),(7,("neutral",521),1200),(7,("neutral",True),656),
        (7,("neutral",1098),1097),(7,("neutral",1098.),1098),(7,("reach",1098),1100)]):
    setattr(Schedule,f"test_bad_command_{i}",incorrect_command(op,tag,t))

for k,v in dict(program="reach",first_tick=180,repetition=True, family="lateral_wave",extra=False,
                speed_loss_m_s=.19, monitor_from=519,run_length=4, stop_tilt_rad=.19,
                neutral_steps=31, ramp_steps=63, response="observe", lag=360).items():
    setattr(Schedule,"test_bad_clock_"+k,wrong_clock(k,v))


if __name__ == "__main__":
    unittest.main()
