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


def schedule(cue=238, n=300, change="swap", program="r7"):
    spec = dict(program=program,action=change)
    frames, commands = [], []
    for k in range(n+1):
        turn = cue is not None and cue-2<=k<=cue
        q = [math.sin(.16),0.,0.,math.cos(.16)] if turn else [0.,0.,0.,1.]
        frames.append(dict(tick=k,segments=[dict(id="torso",q=q)]))
        if k==n:
            break
        mode = program
        if cue is not None and k>=cue:
            mode = program if change=="keep" else ("v109" if change=="v109" else ("r7" if program=="v187" else "v187"))
        start = "lateral_wave" if k<181 else live.FAMILY[mode]
        request = dict(state=dict(semantic_step=k),command=dict(gait_family_id=start))
        commands.append(dict(command=dict(request=request),reply=dict(tick=k)))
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
    order = [(*SAMPLE,"keep"),(*SAMPLE,"swap")] if single else live.schedule(route)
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
        switched = ("v109" if change=="v109" else ("r7" if code=="v187" else "v187")) if target else code
        phase = dict(cue=cue,first=cue if target else None,initial=code,action=change,terminal=switched)
        bad = affected and not target
        result = dict(first_at_600hz=1385 if bad else None,ties=[["tilt",None]] if bad else [],
                      verdict="miss" if bad else status,screen=dict(unknown=[] if measured else ["nonzero_force"]))
        if not route:
            result.update(positive=target)
        stride = dict(route=result) if route else dict(screen=result,full=deepcopy(result))
        outputs_now = dict(outputs,schedule="b",host_words=PLUS)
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
            track["host_words"][cue] = PLUS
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
        self.assertEqual(cases[:3],[(*SAMPLE,k) for k in ("keep","swap","v109")])
        self.assertEqual(cases[24:27],[(STOCK,2,0,"v187",1,k) for k in ("v109","swap","keep")])
        self.assertTrue(all(t[0]==METER for t in cases[48:]))

    def test_bad_role(self):
        self.refused(list,live.schedule(1))

    def test_swap(self):
        for start,end in [("r7","v187"),("v187","r7")]:
            self.assertEqual(live.variant(start,"swap",True),end)
            self.assertEqual(live.variant(start,"swap",False),start)

    def test_fast(self):
        for start in ("v187","r7"):
            self.assertEqual(live.variant(start,"v109",True),"v109")
            self.assertEqual(live.variant(start,"v109",False),start)
            self.assertEqual(live.variant(start,"keep",True),start)

    def test_bad_family(self):
        self.refused(live.variant,"v109","swap",True)
        self.refused(live.variant,"r7","other",True)
        self.refused(live.variant,"r7","swap",1)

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
        p,frames,commands = schedule(299,1440,"v109")
        self.assertEqual(live.activation(p,frames,commands)["terminal"],"v109")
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
        c[238]["command"]["request"]["command"]["gait_family_id"] = live.FAMILY["r7"]
        self.refused(live.activation,p,frames,c)

    def test_no_response(self):
        p,frames,c = schedule(None,1440)
        w = live.activation(p,frames,c)
        self.assertIsNone(w["cue"])
        self.assertIsNone(w["first"])
        self.assertEqual(w["terminal"],"r7")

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
        key = live.label(STOCK,2,1,"r7",0,"v109")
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
        key = live.label(METER,4,1,"r7",1,"swap")
        s[key]["timeline"][-1] = dict(s[key]["timeline"][-1],motion="other")
        z = marks.evaluate(list(p.values()),r,s,False)["assessment"]["alternatives"]
        self.assertEqual(z["swap"]["preserved"],23)
        self.assertFalse(z["swap"]["lead"])
        self.assertTrue(z["v109"]["lead"])

    def test_job_order(self):
        for role in (True,False):
            ids = list(gate.keys(role))
            self.assertEqual(jobs.divide(ids,role,early=True),[ids[i::4] for i in range(4)])
            self.refused(jobs.divide,ids,role)

    def test_wrong_packet(self):
        original = dict(program="v187",first_tick=181,family=live.FAMILY["v187"],repetition=0,action="swap")
        p = dict(host=STOCK,cell_id=live.label(STOCK,2,0,"v187",0,"swap"),decisions=300,
                 schema_version=live.SCHEMA,continuation=original)
        self.assertEqual(live.previous(p)["decisions"],209)
        for change in (dict(host="mujoco"),dict(schema_version=live.base.SCHEMA),dict(decisions=209),
                       dict(cell_id=p["cell_id"]+"_keep"),dict(continuation=dict(original,action="v109"))):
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
        self.replay_clock(False,2400*10**9,True)
        self.refused(self.replay_clock,False,2400*10**9+1,True)

    def test_no_budget_transfer(self):
        for route,early in ((False,False),(True,False),(True,True)):
            self.replay_clock(route,900*10**9,early)
            self.refused(self.replay_clock,route,900*10**9+1,early)
