"""Positive paths and refusal controls for the 14-second continuation."""

from copy import deepcopy
import math
import unittest

from audit_gpu_batch_execution import same_bits
from check_creature_stride_sweep import request
import check_creature_stride_duration as audit
import creature_capture
import creature_duration_score as score
import creature_native
import creature_stride_breadth as prior
import creature_stride_delivery as delivery
import creature_stride_duration as plan

FILE = next(iter(plan.FILES))


def fixture(file=FILE):
    roles = plan.panel(file)[2]
    ids = plan.design()["body_identity"]
    bindings = [dict(cell_id=r["cell_id"], candidate_id=r["profile_id"], **ids[str(r["body"])]) for r in roles]
    proofs, metrics = [], {520:[],1440:[],1680:[]}
    for row in roles:
        active = row["index"] == 187
        p = dict(cell_id=row["cell_id"], checked=list(plan.PROBES), changed=[181,520,1440] if active else [],
                 start=[.2,0.], warning=None, events={}, first_crossing=None, peak_excess=0., crossed_samples=0)
        for clock,k,_ in score.CLOCKS:
            pos = (.18 if active else .1)*clock/120
            p[k] = [pos,0.]
            metrics[clock].append(dict(minimum_height_m=.4, maximum_tilt_rad=.45, torso_contact_steps=0,
                safe_no_actuation_steps=0, ground_contact_steps=clock*5, nonzero_force_steps=clock*5,
                forward_displacement_m=pos, lateral_displacement_m=0.))
        proofs.append(p)
    return bindings, proofs, metrics


def frame(tick, tilt=False):
    a = .15 if tilt else 0.
    q = [0.,0.,.42,math.cos(a),math.sin(a),0.,0.]+[0.]*8
    return dict(outer_step=tick, safe_no_actuation=False, prepared_qpos=q,
                samples=[dict(qpos=q.copy(),contacts=[]) for _ in range(5)])


class Duration(unittest.TestCase):
    def test_role_ledger(self):
        ids = set()
        for name in (plan.ROUTE,*plan.FILES):
            c = creature_native.declaration(plan.HERE/name)
            self.assertTrue(same_bits(plan.expanded(name),c))
            rows = audit.grid(name,c)
            self.assertEqual(rows,plan.panel(name)[2])
            self.assertEqual(creature_native.controller_types(c),(plan.Batch,plan.Cell))
            self.assertTrue(creature_capture.options(c)["full"])
            self.assertEqual(sum(x[-1] for x in creature_native.gates(c)),527)
            ids.update(v["cell_id"] for v in rows)
        self.assertEqual(ids,set(plan.ROSTER))
        self.assertEqual(len(ids),80)

    def test_unknown_role(self):
        for name in ("duration_0_1_0_0_v187_00","duration_1_0_1_3_v187_06",42):
            with self.assertRaises(ValueError):
                plan.parse(name)

    def test_unknown_file(self):
        with self.assertRaises(ValueError):
            plan.panel(prior.ROUTE)

    def test_horizon(self):
        c = plan.declaration(FILE)
        for steps in (1440, 1679, 1681, True):
            with self.assertRaises(ValueError):
                plan.validate(dict(c,outer_steps=steps))

    def test_capture(self):
        with self.assertRaises(ValueError):
            plan.validate(dict(plan.declaration(FILE),capture_mode="compact_v1"))

    def test_pilot_identity(self):
        c = plan.declaration(plan.ROUTE)
        with self.assertRaises(ValueError):
            creature_capture.options(dict(c,campaign_id="creature_stride_duration_route_v2"))

    def test_review_identity(self):
        c = plan.expanded(FILE)
        c["cells"][1]["motor_effectiveness"] = [1.]*8
        with self.assertRaises(AssertionError):
            audit.grid(FILE,c)

    def test_mixed_bindings(self):
        b,p,m = fixture()
        b.reverse()
        with self.assertRaises(ValueError):
            score.measure(FILE,b,p,m)

    def test_no_pilot_grade(self):
        with self.assertRaises(ValueError):
            score.measure(plan.ROUTE,*fixture(plan.ROUTE))

    def test_command_clock(self):
        for i in (0,2):
            role = audit.assignment(FILE,i)
            self.assertIs(delivery.schedule(role["cell_id"]),plan)
            for t in range(1680):
                cmd = request(role,t,repeat=True,duration=True)
                self.assertEqual(plan.command(7,role["index"],t),(cmd["gait_family_id"],cmd["gait_amplitude"]))
                if t < 1440:
                    self.assertEqual(plan.command(7,role["index"],t),prior.command(7,role["index"],t))

    def test_no_wrapping(self):
        for x in ((7,187,-1),(7,187,1680),(7,None,True),(5,None,22),(7,109,1440)):
            with self.assertRaises(ValueError):
                plan.command(*x)
        with self.assertRaises(ValueError):
            prior.command(7,187,1440)
        with self.assertRaises(AssertionError):
            request(audit.assignment(FILE,2),1440,repeat=True)

    def test_recorded_grid(self):
        c = plan.declaration(FILE)
        c["stride_inputs"]["cells"] -= 1
        with self.assertRaises(ValueError):
            plan.validate(c)

    def test_rehearsal(self):
        for name in (plan.ROUTE,FILE):
            score.rehearse(name,fixture(name)[0])

    def test_first_alarm(self):
        monitor = plan.Monitor()
        for t in range(1680):
            monitor.observe(frame(t, t < 186))
        self.assertEqual(monitor.finish(),dict(reference_end=[0.,0.],events={},warning=184))

    def test_late_alarm(self):
        monitor = plan.Monitor()
        for t in range(1680):
            monitor.observe(frame(t,t in (1419,1420,1438,1439,1440,1500,1501,1502)))
        self.assertEqual(monitor.finish()["warning"],1440)

    def test_refuse_rotation(self):
        for v in (float("nan"),float("inf"),.95,False):
            x = frame(0)
            x["prepared_qpos"][3] = v
            with self.assertRaises(ValueError):
                plan.Monitor().observe(x)

    def test_refuse_clock(self):
        for t in (1,True,-1):
            with self.assertRaises(ValueError):
                plan.Monitor().observe(frame(t))

    def test_refuse_partial_probe(self):
        with self.assertRaises(ValueError):
            plan.Monitor().finish()

    def test_earliest_event(self):
        m = plan.Monitor()
        x = frame(0)
        x["safe_no_actuation"] = True
        x["samples"][2]["contacts"] = [dict(geom=[1,0])]
        x["samples"][3]["qpos"][2] = .24
        x["samples"][4]["qpos"][4] = .4
        m.observe(x)
        m.observe(dict(x,outer_step=1))
        self.assertEqual(m.events,dict(safe_no_actuation=1,torso_contact=3,height=4,tilt=5))

    def test_boundary_and_ties(self):
        p = dict(warning=1421,events={"height":7165},first_crossing=7165)
        self.assertEqual(score.timing(p,1440,False),dict(warning=1421,first=7165,lead=60,
                         outcome="timely",causes=["height","joint"]))
        self.assertEqual(score.timing(dict(p,first_crossing=7164),1440,False)["outcome"],"late")
        self.assertEqual(score.timing(dict(p,warning=None),1440,False)["outcome"],"absent")

    def test_extension_only(self):
        p = dict(warning=1440,events={},first_crossing=None)
        self.assertEqual(score.timing(p,1440,True)["outcome"],"quiet")
        self.assertEqual(score.timing(p,1680,True)["outcome"],"extra")
        self.assertEqual(score.timing(p,1680,False)["outcome"],"unresolved")

    def test_proof_edits(self):
        role = audit.assignment(FILE,0)
        p = fixture()[1][0]
        for key,value in (("warning",183),("warning",1680),("cell_id","x"),("changed",[181]),
                          ("events",{"bad":4}),("events",{"height":0}),("end",[1.,math.inf]),
                          ("first_crossing",5),("checked",p["checked"][:-1]),("crossed_samples",-1)):
            with self.assertRaises(ValueError):
                score.validate(dict(p,**{key:value}),role)

    def test_reference_prefix(self):
        b,p,m = fixture()
        p[0]["reference_end"][0] += .1
        with self.assertRaises(ValueError):
            score.measure(FILE,b,p,m)

    def test_veto_mismatch(self):
        b,p,m = fixture()
        m[1680][2]["maximum_tilt_rad"] = .601
        with self.assertRaises(ValueError):
            score.measure(FILE,b,p,m)

    def test_survival(self):
        groups = {f:score.measure(f,*fixture(f)) for f in plan.FILES}
        answer = score.summarize(groups)
        self.assertTrue(answer["all_prior"] and answer["warning"]["separated"])
        self.assertFalse(answer["warning"]["both_exposed"] or answer["warning"]["all_followed"])
        for k,rows in groups.items():
            self.assertEqual(score.assess(k,rows),audit.evaluate(k,rows))

    def test_after_prefix_loss(self):
        b,p,m = fixture()
        p[2].update(warning=1421,first_crossing=7300,crossed_samples=2,peak_excess=.002)
        rows = score.measure(FILE,b,p,m)
        self.assertEqual(rows[2]["windows"]["1440"]["timing"]["outcome"],"extra")
        self.assertEqual(rows[2]["windows"]["1680"]["timing"]["outcome"],"timely")
        self.assertFalse(score.assess(FILE,rows)["retained"])
        self.assertEqual(score.assess(FILE,rows),audit.evaluate(FILE,rows))

    def test_worse_control(self):
        b,p,m = fixture()
        p[0].update(events={"height":7500})
        m[1680][0]["minimum_height_m"] = .249
        rows = score.measure(FILE,b,p,m)
        self.assertFalse(score.assess(FILE,rows)["retained"])
        self.assertIsNone(audit.evaluate(FILE,rows)["windows"]["1680"][0]["best"])

    def test_tie(self):
        b,p,m = fixture()
        for k,v,_ in score.CLOCKS:
            p[0][v] = p[2][v].copy()
            m[k][0] = deepcopy(m[k][2])
        rows = score.measure(FILE,b,p,m)
        self.assertFalse(audit.evaluate(FILE,rows)["retained"])
        self.assertEqual(score.assess(FILE,rows),audit.evaluate(FILE,rows))

    def test_delivery_required(self):
        b,p,m = fixture()
        p[2]["changed"].pop()
        rows = score.measure(FILE,b,p,m)
        self.assertFalse(score.assess(FILE,rows)["retained"])
        self.assertEqual(score.assess(FILE,rows),audit.evaluate(FILE,rows))

    def test_detect_forged_summary(self):
        groups = {f:score.measure(f,*fixture(f)) for f in plan.FILES}
        groups[FILE][0]["windows"]["1680"]["timing"]["outcome"] = "absent"
        with self.assertRaises(ValueError):
            score.summarize(groups)
        with self.assertRaises(AssertionError):
            audit.evaluate(FILE,groups[FILE])

    def test_warning_denominator(self):
        groups = {}
        for f,b0 in plan.FILES.items():
            b,p,m = fixture(f)
            if b0 in (0,1):
                p[3].update(warning=1410,events={"tilt":7250})
                m[1680][3]["maximum_tilt_rad"] = .7
            groups[f] = score.measure(f,b,p,m)
        report = score.summarize(groups)["warning"]
        self.assertTrue(report["both_exposed"] and report["all_followed"] and report["separated"])
        groups[FILE][-1]["proof"]["warning"] = 1440
        with self.assertRaises(ValueError):
            score.summarize(groups)

    def test_incomplete_panel(self):
        with self.assertRaises(ValueError):
            score.summarize({})
        with self.assertRaises(ValueError):
            score.warning_panel([])
        with self.assertRaises(ValueError):
            score.assess(FILE,[])
