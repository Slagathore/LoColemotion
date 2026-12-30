import math
import unittest

from creature_catch_standing import DISTAL, NAMES, RANGES, Standing
from check_creature_catch_standing import standing_evidence


def robot():
    anatomy = dict(joints=[dict(lower_limit_rad=lo, upper_limit_rad=hi) for lo, hi in RANGES],
                   contact_sites=[dict(body_id=NAMES[j][:-5]) for j in DISTAL])
    return dict(spec=dict(geom_names=list(NAMES)), compiled=dict(morphology=dict(morphology_spec=anatomy),
                geometry=dict(initial_torso_center_y_m=.436)))


def boundary(*, spin=.5, ratio=.75, roll=0., crossing=None, geoms=DISTAL, loaded=DISTAL):
    q = [0., 0., ratio*.436, math.cos(roll/2), math.sin(roll/2), 0., 0.] + [0.]*8
    if crossing is not None:
        k, angle = crossing
        q[7+k] = angle
    frame = [0., 0., 1., 1., 0., 0., 0., 1., 0.]
    trace = dict(qpos=q, qvel=[0., 0., 0., 0., spin, 0.]+[0.]*8, contacts=[])
    force = dict(schema_version="locolemotion_contact_reactions_v1", sampling_stage="completed_step_before_next_prepare",
                 cone=1, constraint_force=[0.]*128, contacts=[])
    for j, g in enumerate(geoms):
        sign = 1 if j%2 else -1
        trace["contacts"].append(dict(native_index=j, geom=[0,g] if sign==1 else [g,0],
                                      position_m=[0.,0.,0.], frame=frame if sign>0 else [-x for x in frame[:6]]+frame[6:]))
        weight = 10. if g in loaded else 0.
        force["contacts"].append(dict(native_index=j, dim=1, efc_address=[j],
                                      force_world=[0.,0.,sign*weight,0.,0.,0.]))
        force["constraint_force"][j] = weight
    return trace, force, sorted(set(geoms).intersection(loaded))


class StandingComparison(unittest.TestCase):
    def both(self, start=1, changed=None, ordinary=None):
        model = robot()
        on = ordinary or boundary()
        off = boundary(geoms=())
        evidence = dict(trace=[], reactions=[])
        measurement = Standing(model)
        for t in range(1,7201):
            s, f, load = (changed or {}).get(t,on if t>=start else off)
            record = dict(s, step=t)
            measurement.accept(record, load)
            evidence["trace"].append(record)
            evidence["reactions"].append(dict(f, step=t))
        actual = measurement.finish()
        self.assertEqual(standing_evidence(evidence,model),actual)
        return actual

    def test_terminal_inclusive(self):
        result = self.both(6901)
        self.assertTrue(result["stood"])
        self.assertEqual(result["windows"]["7200"]["supported"]["first_300_end"],7200)
        self.assertEqual(result["windows"]["7200"]["supported"]["terminal"],300)

    def test_one_tick_short(self):
        result = self.both(6902)
        self.assertFalse(result["stood"])
        self.assertEqual(result["first_terminal_failure"],[6901,["four_contacts"]])

    def test_earlier_veto(self):
        result = self.both(6901,{1:boundary(crossing=(5,-.15001))})
        self.assertFalse(result["stood"])
        self.assertTrue(result["last_300_supported"])
        self.assertEqual(result["windows"]["7200"]["joint_first"],1)

    def test_loaded_spin(self):
        seq = {j:boundary(spin=.500001) for j in range(1205,1211)}
        seq.update({j:boundary(spin=.500001, geoms=(3,5)) for j in range(1211,1214)})
        result = self.both(7201,seq)
        w = result["windows"]["1320"]
        self.assertEqual(w["loaded"]["longest"],6)
        self.assertEqual(w["angular_speed_only_while_loaded"]["first_longest_start"],1205)
        self.assertEqual(w["supported"]["longest"],0)
        self.assertFalse(result["stood"])

    def test_contact_without_load(self):
        result = self.both(6901,ordinary=boundary(loaded=(3,5)))
        self.assertTrue(result["stood"])
        self.assertEqual(result["windows"]["7200"]["supported_loaded"]["longest"],0)

    def test_terminal_all_reasons(self):
        seq = {6901:boundary(roll=.4),6902:boundary(ratio=.749),6903:boundary(spin=-.501),
               6904:boundary(crossing=(7,1.11)),6905:boundary(geoms=(3,7,9)),6906:boundary(geoms=(1,3,5,7,9))}
        result = self.both(6901,seq)
        self.assertEqual(list(result["terminal_missing"].values()),[1]*6)
        self.assertEqual(result["windows"]["7200"]["supported"]["terminal"],294)

    def test_last_drop(self):
        r = self.both(1,{7200:boundary(geoms=())})
        self.assertFalse(r["stood"])
        self.assertEqual(r["windows"]["7200"]["supported"]["longest"],7199)
        self.assertEqual(r["windows"]["7200"]["first_loss"],[7200,["four_contacts"]])
        self.assertIsNone(r["windows"]["1320"]["first_loss"])

    def test_limits_inclusive(self):
        seq = {6910+2*j+k:boundary(crossing=(j,v)) for j,pair in enumerate(RANGES)
               for k,v in enumerate(pair)}
        self.assertTrue(self.both(6901,seq)["stood"])

    def test_multiple_streaks(self):
        seq = {301:boundary(spin=.501),602:boundary(spin=.51)}
        result = self.both(1,seq,ordinary=boundary(spin=0.,ratio=.85))
        self.assertTrue(result["stood"])
        self.assertEqual(result["windows"]["7200"]["supported"]["first_300_end"],300)
        self.assertEqual(result["windows"]["7200"]["supported"]["first_longest_start"],603)
        self.assertEqual(result["windows"]["7200"]["first_loss"],[301,["angular_speed"]])
        self.assertEqual(result["terminal_missing"]["angular_speed"],0)

    def test_incomplete(self):
        s = Standing(robot())
        t, _, borne = boundary()
        s.accept(dict(t,step=1),borne)
        for bad in (lambda:s.accept(dict(t,step=3),borne),lambda:s.accept(dict(t,step=2),[1]),
                    lambda:s.accept(dict(t,step=True),borne),lambda:s.finish(),
                    lambda:standing_evidence(dict(trace=[],reactions=[]),robot())):
            with self.assertRaises((RuntimeError,ValueError)):
                bad()

    def test_geometry(self):
        for key in ("sites","ids"):
            model = robot()
            if key == "sites":
                model["compiled"]["morphology"]["morphology_spec"]["contact_sites"][2]["body_id"]="torso"
            else:
                model["spec"]["geom_names"][6] = "bad"
            with self.assertRaises((RuntimeError,ValueError)):
                Standing(model)
