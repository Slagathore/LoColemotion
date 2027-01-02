"""Zero-world checks for a paired response to the same early Jolt observation."""

from copy import deepcopy
import math
from pathlib import Path
import unittest

import check_creature_jolt_lean_inputs as independent
import check_creature_jolt_lean_replay as review
import creature_jolt_lean as live
import creature_jolt_lean_contract as gate
import creature_jolt_lean_score as marks
from creature_feedback_replay import COMMAND, STATE, identity
from creature_signed_reconstruction import ENGINE
import creature_stride_transfer_jobs as jobs

STOCK, METER = live.PROJECTS
SAMPLE = (STOCK, 2, 0, "r7", 0)
ZERO = [0]*8
PLUS = [0x3f800000]+ZERO[1:]
NATIVE = ("motion","parameter","contact","command","observation","result")


def schedule(cue=238, n=300, change="plant", program="r7"):
    spec = dict(program=program,action=change)
    frames, commands = [], []
    for k in range(n+1):
        turn = cue is not None and cue-2<=k<=cue
        q = [math.sin(.16),0.,0.,math.cos(.16)] if turn else [0.,0.,0.,1.]
        feedback = [dict(controller=dict(bears_support=i in (1,2)), contact=dict(bears_support=i in (1,2)))
                    for i in range(4)]
        frames.append(dict(tick=k,segments=[dict(id="torso",q=q)],feedback=feedback))
        if k==n:
            break
        initial, level = live.Cell.select_command(7,187 if program=="v187" else None,k)
        start = cue if cue is not None and k >= cue else None
        amplitude, signed = live.response(change,start,k)
        if amplitude is not None:
            initial,level = "lateral_wave",amplitude
        request = dict(state=dict(semantic_step=k),command=dict(gait_family_id=initial,gait_amplitude=level))
        provider = dict(expected_provider_version=live.VERSION if signed else live.PROVIDER_VERSION,
                        expected_model_id=live.MODEL if signed else "joint_population_27")
        values = [dict(actuator_id=x,canonical_velocity_delta_rad_s=live.KNEES.get(x,0.)) for x in live.MOTORS]
        packet = dict(provider_request=provider,provider_response=dict(ordered_corrections=values))
        commands.append(dict(command=dict(request=request,resolution_request=packet),reply=dict(tick=k)))
    return dict(decisions=n,continuation=spec), frames, commands


def sample_panel(route, single=False):
    """Artificial channels with known answers. No simulated trajectory is reused."""
    packets, reports, signals, rows, logs, traces = {}, {}, {}, {}, {}, {}
    count = 300 if route else 1440
    state = {k:0 for k in STATE+("position",)}
    outputs = dict.fromkeys(COMMAND+("schedule","observed_input"),"a")
    outputs["host_words"] = ZERO
    timeline = dict.fromkeys(NATIVE,"a")
    terminal = {k:"a" for k in NATIVE if k not in ("command","observation")}
    order = [(*SAMPLE,"keep"),(*SAMPLE,"plant")] if single else live.schedule(route)
    for case in order:
        engine,body,side,code,rep,change = case
        name = live.label(*case)
        measured = engine==METER
        p = dict(cell_id=name,host=STOCK,decisions=count,engine_sha256="stock",attempt_id="test",
                 continuation=dict(action=change,program=code))
        if measured:
            p.update(engine_sha256=ENGINE,jolt_meter="motor_v2")
        affected = body==2 and side==0
        target = affected and change!="keep"
        cue = 238 if affected else None
        status = "eligible" if measured else "unknown"
        switched = "lateral_wave" if target and route else live.FAMILY[code]
        phase = dict(cue=cue,first=cue if target else None,initial=code,action=change,terminal=switched)
        bad = affected and not target
        result = dict(first_at_600hz=1385 if bad else None,ties=[["tilt",None]] if bad else [],
                      verdict="miss" if bad else status,screen=dict(unknown=[] if measured else ["nonzero_force"]))
        if not route:
            result.update(positive=target)
        stride = dict(route=result) if route else dict(screen=result,full=deepcopy(result))
        words = PLUS if change != "brace" else PLUS[:1]+[0xbf800000]+ZERO[2:]
        outputs_now = dict(outputs,schedule="b",host_words=words)
        track = {key:[val]*(count+1) for key,val in state.items()}
        track.update({k:[val]*count for k,val in outputs.items()})
        for k in COMMAND[:-1]:
            track[k] = [[0.]*8]*count
        track["timeline"] = [timeline]*count+[terminal]
        reports[name] = dict(activation=phase,stride=stride,delivery_eligible=True)
        signals[name] = track
        packets[name] = p
        logs[name] = [dict(state,**outputs)]*count+[state]
        rows[name] = dict(activation=phase,stride=stride,delivery=True)
        traces[name] = {k:["a"]*(count+(k in terminal)) for k in NATIVE}
        if target:
            track["host_words"][cue] = words
            track["schedule"][cue] = "b"
            track["timeline"][cue] = dict(timeline,command="b")
            logs[name][cue] = dict(state,**outputs_now)
            traces[name]["command"][cue] = "b"
    return packets, reports, signals, rows, logs, traces


def full_check(route, mutate=None):
    p,r,s,g,l,t = sample_panel(route)
    result = marks.evaluate(list(p.values()),r,s,route)
    result["between_builds"] = [
        dict(stock=k.replace("godot_jolt_metered_","godot_jolt_"),instrumented=k,first=dict.fromkeys(NATIVE))
        for k,v in p.items() if "jolt_meter" in v]
    if mutate:
        mutate(result)
    owner = dict(result=result,observations=r)
    assert identity(review.certify(Path("."),p,l,g,owner,route,t))==identity(result)
    return result


class Response(unittest.TestCase):
    def refused(self, function, *args):
        with self.assertRaises((ValueError,RuntimeError,AssertionError,KeyError,TypeError)):
            function(*args)

    def test_population(self):
        for role,n in [(True,24),(False,96)]:
            self.assertEqual(len(list(live.schedule(role))),n)
            self.assertEqual(list(gate.keys(role)),[live.label(*row) for row in live.schedule(role)])

    def test_pilot(self):
        cases = list(live.schedule(True))
        self.assertEqual({row[1] for row in cases},{2})
        self.assertEqual({row[4] for row in cases},{0})
        self.assertEqual({row[2] for row in cases},{0,1})

    def test_order(self):
        cases = list(live.schedule(False))
        self.assertEqual(cases[:3],[(*SAMPLE,k) for k in ("keep","plant","brace")])
        self.assertEqual(cases[24:27],[(STOCK,2,0,"v187",1,k) for k in ("brace","plant","keep")])
        self.assertTrue(all(t[0]==METER for t in cases[48:]))

    def test_bad_role(self):
        self.refused(list,live.schedule(1))

    def test_transient(self):
        for tag in ("plant","brace"):
            self.assertEqual(live.response(tag,None,217),(None,False))
            for d in range(48):
                self.assertEqual(live.response(tag,217,217+d),(0.,tag=="brace"))
            self.assertEqual(live.response(tag,217,217+112),(None,False))

    def test_rise(self):
        for j in range(1,65):
            self.assertEqual(live.response("brace",224,224+47+j),((192-2*j)*j*j/262144, False))
        self.assertEqual(live.response("keep",224,224),(None,False))

    def test_bad_response(self):
        for args in (("other",217,220),("plant",True,225),("brace",225,224),("brace",300,301),
                     ("keep",None,True),("plant",183,200),("brace",217,1440)):
            self.refused(live.response,*args)

    def test_clock(self):
        watch = live.Watch()
        self.refused(watch.accept,1,.3)
        self.refused(watch.accept,False,.3)
        self.assertIsNone(watch.accept(0,.3))
        self.refused(watch.accept,0,.3)

    def test_angle_nonfinite(self):
        for value in (-1.,float("nan"),float("inf"),math.pi+.001,True):
            self.refused(live.Watch().accept,0,value)

    def test_torso(self):
        _,f,_ = schedule()
        self.assertAlmostEqual(live.angle(f[236]),.32)
        self.assertEqual(live.angle(f[235]),0.)
        q = f[236]["segments"][0]
        q["q"] = dict(zip("xyzw",q["q"]))
        self.assertAlmostEqual(live.angle(f[236]),.32)
        q["q"]["w"] = .1
        self.refused(live.angle,f[236])

    def test_yaw(self):
        f = dict(segments=[dict(id="torso",q=[0.,1.,0.,0.])])
        self.assertEqual(live.angle(f),0.)
        f["segments"][0]["q"] = [0.,0.,1.,0.]
        self.assertAlmostEqual(live.angle(f),math.pi)

    def warning(self, indexes, answer, other=.2):
        values = [.21 if t in indexes else other for t in range(300)]
        watch = live.Watch()
        series = [watch.accept(t,x) for t,x in enumerate(values)]
        self.assertEqual(review.first_warning(values),answer)
        self.assertEqual(series,[None if answer is None or t<answer else answer for t in range(300)])

    def test_first(self):
        self.warning(range(190),184)

    def test_before(self):
        self.warning(range(184),None)

    def test_strict(self):
        self.warning([],None)
        self.warning([],184,math.nextafter(.2,1.))

    def test_gap(self):
        self.warning([183,184,186,187,188],188)

    def test_last(self):
        self.warning([297,298,299],299)
        self.warning([298,299,300],None)

    def test_one_latch(self):
        self.warning([184,185,186,244,245,246],186)

    def test_read_shape(self):
        self.refused(review.first_warning,[.2]*299)
        self.refused(review.first_warning,[.2]*299+[float("nan")])

    def test_declared_motion(self):
        for a in live.ACTIONS:
            for orig in ("r7","v187"):
                p,frames,commands = schedule(change=a,program=orig)
                v = live.activation(p,frames,commands)
                self.assertEqual(v["first"],None if a=="keep" else 238)
                self.assertEqual(v["cue"],238)

    def test_long_hold(self):
        p,frames,commands = schedule(299,1440,"brace","v187")
        self.assertEqual(live.activation(p,frames,commands)["terminal"],live.FAMILY["v187"])
        commands[-1]["command"]["request"]["command"]["gait_family_id"] = "lateral_wave"
        self.refused(live.activation,p,frames,commands)

    def test_short_capture(self):
        p,frames,c = schedule()
        self.refused(live.activation,p,frames[:-1],c)
        self.refused(live.activation,p,frames,c[:-1])

    def test_final_clock(self):
        p,frames,c = schedule()
        frames[-1]["tick"] -= 1
        self.refused(live.activation,p,frames,c)

    def test_reply_clock(self):
        p,frames,c = schedule()
        c[238]["reply"]["tick"] += 1
        self.refused(live.activation,p,frames,c)

    def test_advance(self):
        p,frames,c = schedule()
        c[237]["command"]["request"]["command"]["gait_family_id"] = live.FAMILY["v187"]
        self.refused(live.activation,p,frames,c)

    def test_wait(self):
        p,frames,c = schedule()
        c[238]["command"]["request"]["command"]["gait_amplitude"] = 1.
        self.refused(live.activation,p,frames,c)

    def test_no_response(self):
        p,frames,c = schedule(None,1440)
        w = live.activation(p,frames,c)
        self.assertIsNone(w["cue"])
        self.assertIsNone(w["first"])
        self.assertEqual(w["terminal"],live.FAMILY["r7"])

    def test_positive_words(self):
        self.assertEqual(marks.numeric(ZERO,PLUS),[0])
        self.assertEqual(marks.numeric([0x80000000]*8,PLUS),[0])

    def test_bad_words(self):
        for value in (True,-1,2**32,0xff800000,0x7fc00000):
            self.refused(marks.numeric,[value]+ZERO[1:],ZERO)
        self.refused(marks.numeric,ZERO[:7],ZERO[:7])

    def contrast(self, change=None, route=True):
        p,r,s,g,l,t = sample_panel(route,True)
        a,b = p
        if change is not None:
            change(s[b],r[b])
        return marks.compare(a,b,s,r[a],r[b],True,False,route)

    def test_numerical_first(self):
        z = self.contrast()
        self.assertEqual((z["cue"],z["numerical"],z["joints"]),(238,238,[0]))
        self.assertTrue(z["identified"])
        self.assertTrue(z["windows"]["route"]["early_tilt_repeated"])
        self.assertFalse(z["windows"]["route"]["forward"])

    def test_signed_zero(self):
        def change(x,r):
            x["host_words"][238]=[0x80000000]*8
        z = self.contrast(change)
        self.assertEqual(z["first"]["host_words"],238)
        self.assertIsNone(z["numerical"])
        self.assertFalse(z["identified"])

    def test_late_velocity(self):
        def change(x,r):
            x["host_words"][238:240] = [ZERO,PLUS]
        z = self.contrast(change)
        self.assertEqual(z["numerical"],239)
        self.assertFalse(z["identified"])

    def test_current_observation(self):
        for field in STATE+("position","observed_input"):
            def change(x,r):
                x[field][238]=1
            z = self.contrast(change)
            self.assertEqual(z["earlier"],[field])
            self.assertFalse(z["identified"])

    def test_current_outputs(self):
        for field in COMMAND[:-1]:
            def change(x,r):
                x[field][238]=[1.]*8
            self.assertTrue(self.contrast(change)["identified"])

    def test_previous_output(self):
        for field in COMMAND:
            def change(x,r):
                x[field][237] = PLUS if field=="host_words" else [1.]*8
            z = self.contrast(change)
            self.assertFalse(z["identified"])
            self.assertIn(field,z["earlier"])

    def test_callbacks(self):
        for field in NATIVE:
            def change(x,r):
                boundary = 237 if field=="command" else 238
                x["timeline"][boundary] = dict(x["timeline"][boundary],**{field:"altered"})
            z = self.contrast(change)
            self.assertIn("native."+field,z["earlier"])
            self.assertFalse(z["identified"])

    def test_response_consequence(self):
        def change(x,r):
            x["timeline"][239] = dict(x["timeline"][239],motion="later")
        self.assertTrue(self.contrast(change)["identified"])

    def test_alternate_cue(self):
        def change(x,r):
            r["activation"]["cue"]=239
        self.assertFalse(self.contrast(change)["identified"])

    def test_fault_in_extension(self):
        def change(x,r):
            r["stride"]["full"].update(verdict="miss",first_at_600hz=4380)
        z = self.contrast(change,False)
        self.assertTrue(z["windows"]["screen"]["forward"])
        self.assertFalse(z["windows"]["full"]["forward"])
        self.assertEqual(z["windows"]["full"]["veto_shift_at_600hz"],2995)

    def test_stock_effort(self):
        def change(x,r):
            r["stride"]["full"]["verdict"]="eligible"
        self.assertFalse(self.contrast(change,False)["windows"]["full"]["forward"])

    def test_panel_pilot(self):
        z = full_check(True)
        gate.confirm_pilot(z)
        self.assertIsNone(z["assessment"])
        self.assertEqual(len(z["comparisons"]),16)

    def test_panel_full(self):
        z = full_check(False)
        self.assertIsNone(z["route_ready"])
        self.assertTrue(z["assessment"]["lead"])
        self.assertFalse(z["confirmed_gain"])
        for choice in z["assessment"]["alternatives"].values():
            self.assertEqual((choice["identified"],choice["preserved"]),(8,24))
            self.assertEqual(choice["forward_without_observed_veto"],dict(screen=8,full=8))

    def test_claim_override(self):
        self.refused(full_check,True,lambda z:z.update(confirmed_gain=True))
        self.refused(full_check,True,lambda z:z["comparisons"][0].update(identified=False))

    def test_pilot_refusal(self):
        z = full_check(True)
        for key, bad in (("route",False),("all_delivered",False),("all_switched",False),("route_ready",False),
                         ("observed_before_response",True),("assessment",{}),("worlds",25),("controls",7199)):
            self.refused(gate.confirm_pilot,dict(z,**{key:bad}))

    def test_unchanged_guard(self):
        p,r,s,*_ = sample_panel(True)
        # A new native contact at the terminal state invalidates a protected pair.
        key = live.label(STOCK,2,1,"r7",0,"brace")
        s[key]["timeline"][-1] = dict(s[key]["timeline"][-1],contact="new")
        z = marks.evaluate(list(p.values()),r,s,True)
        self.assertTrue(z["all_switched"])
        self.assertFalse(z["route_ready"])

    def test_missing_cell(self):
        p,r,s,*_ = sample_panel(True)
        self.refused(marks.evaluate,list(p.values())[1:],r,s,True)
        self.refused(marks.evaluate,list(p.values())[::-1],r,s,True)

    def test_no_shared_success(self):
        p,r,s,*_ = sample_panel(False)
        key = live.label(METER,4,1,"r7",1,"plant")
        s[key]["timeline"][-1] = dict(s[key]["timeline"][-1],motion="other")
        z = marks.evaluate(list(p.values()),r,s,False)["assessment"]["alternatives"]
        self.assertEqual(z["plant"]["preserved"],23)
        self.assertFalse(z["plant"]["lead"])
        self.assertTrue(z["brace"]["lead"])

    def test_job_order(self):
        for role in (True,False):
            ids = list(gate.keys(role))
            self.assertEqual(jobs.divide(ids,role,early=True),[ids[i::4] for i in range(4)])
            self.refused(jobs.divide,ids,role)

    def test_wrong_packet(self):
        original = dict(program="v187",first_tick=181,family=live.FAMILY["v187"],repetition=0,action="plant")
        p = dict(host=STOCK,cell_id=live.label(STOCK,2,0,"v187",0,"plant"),decisions=300,
                 schema_version=live.SCHEMA,continuation=original)
        self.assertEqual(live.previous(p)["decisions"],209)
        for change in (dict(host="mujoco"),dict(schema_version=live.base.SCHEMA),dict(decisions=209),
                       dict(cell_id=p["cell_id"]+"_keep"),dict(continuation=dict(original,action="brace"))):
            self.refused(live.previous,dict(p,**change))

    def test_signed_declaration(self):
        self.assertEqual(independent.TOTAL,sum(x[2] for x in gate.GATES))
        self.assertEqual(gate.GATES[-1][0],"stride-jolt-lean")
        self.assertEqual(list(gate.keys().values()),[99]*12+[107]*12)

    def test_unrecognized_unknown(self):
        def change(x,r):
            r["stride"]["screen"]["screen"]["unknown"] = ["other"]
        z = self.contrast(change,False)["windows"]
        self.assertFalse(z["screen"]["forward"])
        self.assertTrue(z["full"]["forward"])

    def replay_clock(self, route, elapsed, early):
        children = [dict(slot=i,pid=i+1,jobs=dict(user=1,kernel=3,total=1,active=0),cpu_100ns=4)
                    for i in range(4)]
        audit = dict(width=4,phase="route" if route else "main",archive="workers-reader",
                     outputs="af"*32,serial="af"*32 if route else None,inputs="b1"*32,
                     elapsed_ns=elapsed,jobs=children)
        jobs.verify_audit(audit, route, "reader", early=early)

    def test_main_budget(self):
        self.replay_clock(False,5400*10**9,True)
        self.refused(self.replay_clock,False,5400*10**9+1,True)

    def test_no_budget_transfer(self):
        for route,early in ((False,False),(True,False),(True,True)):
            self.replay_clock(route,900*10**9,early)
            self.refused(self.replay_clock,route,900*10**9+1,early)

    def check_projection(self, past, now, wanted):
        series = [0.]*300
        series[170:173] = [past]*3
        series[182:185] = [now]*3
        detector = live.Watch()
        for k,v in enumerate(series):
            detector.accept(k,v)
        self.assertEqual(wanted,detector.cue)
        self.assertEqual(wanted,review.first_warning(series))

    def test_projection_only(self):
        self.check_projection(.06,.11,184)

    def test_falling_angle(self):
        self.check_projection(.25,.21,None)

    def test_threshold_order(self):
        self.check_projection(.05,.10,None)
        self.check_projection(.05,math.nextafter(.10,1.),184)

    def test_strict_current_angle(self):
        self.check_projection(0.,.05,None)

    def test_past_age(self):
        # A one-command shift of the history window would create a third hit.
        row = [0.] * 300
        row[170] = .12
        row[182:185] = [.11]*3
        detector = live.Watch()
        self.assertEqual([detector.accept(i,v) for i,v in enumerate(row)],[None]*300)
        self.assertIsNone(review.first_warning(row))

    def test_active_counts(self):
        for code in ("r7","v187"):
            for tag in live.ACTIONS:
                p,f,c = schedule(217,1440,tag,code)
                got = live.activation(p,f,c)
                self.assertEqual(got["terminal"],live.FAMILY[code])
                self.assertEqual((got["neutral"],got["rise"]),(0,0) if tag=="keep" else (48,64))
                self.assertEqual(got["braced"],48 if tag=="brace" else 0)
                self.assertEqual(got["support"],review.support(f,217))
                self.assertEqual(got["support"]["feet"],[0,60,60,0])

    def test_truncated_pilot(self):
        p,f,c = schedule(299,300,"brace","v187")
        got = live.activation(p,f,c)
        self.assertEqual((got["neutral"],got["braced"],got["rise"]),(1,1,0))
        self.assertEqual(got["support"]["masks"],[6])
        self.assertEqual(got["terminal"],"lateral_wave")

    def test_clock_restoration(self):
        p,f,c = schedule(217,1440,"brace","v187")
        c[328]["command"]["request"]["command"]["gait_family_id"]=live.FAMILY["v187"]
        self.refused(live.activation,p,f,c)

    def test_semantic_feet(self):
        p,f,c = schedule(217,300,"plant")
        f[217]["feedback"][3]["controller"]["bears_support"]=True
        f[218]["feedback"][0]["controller"]["bears_support"]=True
        f[277]["feedback"][3]["controller"]["bears_support"]=True
        f[278]["feedback"][3]["controller"]["bears_support"]=True
        summary = live.activation(p,f,c)["support"]
        self.assertEqual(summary["masks"],[7]+[6]*58+[14])
        self.assertNotEqual(summary,review.support(f,217))

    def test_missing_support(self):
        p,f,c = schedule(217)
        f[234]["feedback"].pop()
        self.refused(live.activation,p,f,c)
        self.refused(review.support,f,217)

    def test_wrong_knee_sign(self):
        p,f,c = schedule(217,300,"brace")
        rr = c[237]["command"]["resolution_request"]["provider_response"]["ordered_corrections"][7]
        rr["canonical_velocity_delta_rad_s"]=.25
        self.refused(live.activation,p,f,c)

    def test_crossed_provider(self):
        p,f,c = schedule(217,300,"brace")
        for j in (216,217,264,265):
            model = c[j]["command"]["resolution_request"]["provider_request"]
            good = model["expected_model_id"]
            model["expected_model_id"] = "other"
            self.refused(live.activation,p,f,c)
            model["expected_model_id"] = good

    def test_brace_binding(self):
        class Hash:
            def canonicalize_json(self,item):
                return dict(sha256=identity(item).hex())
        limits = [dict(actuator_id=k,maximum_absolute_correction_rad_s=.25,
                       maximum_slew_per_step_rad_s=.02) for k in live.MOTORS]
        packet = dict(expected_model_id="joint_population_27",expected_model_sha256="1"*64,
                      expected_provider_version=live.PROVIDER_VERSION,
                      safety_envelope=dict(ordered_actuator_limits=limits))
        old = deepcopy(packet)
        model = live.brace_packet(Hash(),packet)
        self.assertEqual(old,packet)
        self.assertNotEqual(packet["expected_model_sha256"],model["expected_model_sha256"])
        self.assertEqual(model["expected_provider_version"],live.VERSION)
        self.refused(live.brace_packet,Hash(),model)
        for field in ("maximum_absolute_correction_rad_s","maximum_slew_per_step_rad_s","actuator_id"):
            bad = deepcopy(packet)
            bad["safety_envelope"]["ordered_actuator_limits"][2][field]=.4
            self.refused(live.brace_packet,Hash(),bad)

    def test_separation(self):
        for t in (216,217,264,265):
            for joint in range(8):
                other = [ZERO]*300
                other[t] = ZERO.copy()
                other[t][joint] = 0xbf800000
                got = marks.extra_action([ZERO]*300,other,217)
                self.assertEqual(got["separated"],217<=t<=264 and joint%2==1)
                self.assertEqual(got["joints"],[joint])
        self.assertFalse(marks.extra_action([ZERO],[[0x80000000]*8],None)["separated"])

    def test_masked_brace(self):
        p,r,s,*_ = sample_panel(True)
        s[live.label(*SAMPLE,"brace")]["host_words"][238] = PLUS
        self.assertFalse(marks.evaluate(list(p.values()),r,s,True)["route_ready"])

    def test_arm_specific_loss(self):
        p,r,s,*_ = sample_panel(False)
        s[live.label(*SAMPLE,"brace")]["host_words"][238] = PLUS
        a = marks.evaluate(list(p.values()),r,s,False)["assessment"]["alternatives"]
        self.assertTrue(a["plant"]["lead"])
        self.assertFalse(a["brace"]["lead"])
        self.assertEqual(a["brace"]["identified"],7)

    def test_forged_separation(self):
        z = full_check(True)
        next(v for v in z["comparisons"] if "knee" in v)["knee"]["joints"]=[0]
        self.refused(gate.confirm_pilot,z)

    def test_without_lookahead(self):
        a = [0.]*300
        a[213:216] = [.11]*3
        self.assertEqual(review.first_warning(a),215)
        a[216:] = [math.pi]*(300-216)
        self.assertEqual(review.first_warning(a),215)

    def repeat_data(self):
        before = gate.load(Path(__file__).with_name("creature_jolt_lean_design_v2.json"))
        now = gate.load(gate.DESIGN)
        prior = dict(accounting_agreement=True, confirmed_gain=False,
                     pilot=dict(complete=True, archive_relative_path=before["route"]),
                     main=dict(complete=True, archive_relative_path=before["id"]),
                     review=dict(assessments=dict(plant=dict(lead=True))))
        return now, before, prior

    def test_same_jolt_motion(self):
        gate.require_repeat(*self.repeat_data())

    def test_refuse_earlier_owner(self):
        now, before, prior = self.repeat_data()
        for k in ("route", "id", "source_parent_commit"):
            with self.subTest(field=k):
                self.refused(gate.require_repeat, dict(now, **{k:before[k]}), before, prior)

    def test_refuse_shifted_rule(self):
        now, before, prior = self.repeat_data()
        for k in ("monitor", "rule", "coverage", "protection", "intervention", "sequence", "measurement"):
            with self.subTest(field=k):
                self.refused(gate.require_repeat, dict(now, **{k:now[k]+"!"}), before, prior)

    def test_refuse_partial_repeat(self):
        now, before, prior = self.repeat_data()
        for k,v in [("steps",520), ("repetitions",1), ("programs",["r7"]), ("changes",["keep","plant"]),
                    ("reader_schedule",dict(now["reader_schedule"],width=1)), ("extra",True)]:
            with self.subTest(field=k):
                self.refused(gate.require_repeat, dict(now, **{k:v}), before, prior)

    def test_require_original_lead(self):
        now, before, prior = self.repeat_data()
        for k in ("pilot", "main"):
            self.refused(gate.require_repeat, now, before, dict(prior, **{k:dict(prior[k],complete=False)}))
        self.refused(gate.require_repeat, now, before, dict(prior,accounting_agreement=False))
        self.refused(gate.require_repeat, now, before, dict(prior,confirmed_gain=True))
        prior["review"]["assessments"]["plant"]["lead"] = False
        self.refused(gate.require_repeat, now, before, prior)
