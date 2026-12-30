"""Stream a complete four-slot synthetic panel through both scoring paths."""

from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from creature_catch_action import Cell, SEED
from creature_catch_outcomes import Record, batch_report
from creature_catch_roster import anchor, assignments, checked, declared
from creature_point_history import quat_vector
from creature_righting import quaternion_rotation
from creature_tuck_outcomes import f32
from check_creature_catch_motion import Reader, finish_batch, gain_at_solve
from test_creature_catch_action import fixture, sample


def model(pose):
    body = fixture(pose)
    joint = body["compiled"]["morphology"]["morphology_spec"]["joints"][4 if pose==8 else 6]
    joint["anchor_parent_m"] = dict(x=-.22000000000000003,y=-.05,z=-.198 if pose==8 else .198)
    return body


def state_at(actor, t):
    if t < 21:
        return sample(actor,angle=-1.55)
    if t < 70:
        return sample(actor,angle=-1.1)
    return sample(actor,rate=-.8 if t < 1350 else -.4)


def unit(row):
    return row["qpos"],row["qvel"]


def boundary(record, q, v, after, step):
    index = record.index
    move = record.velocity
    geoms = [2+2*record.role["limb"]] if step == 1 else [3,5,7,9] if step >= 6901 else []
    t = step/600
    f = dict(schema_version="locolemotion_contact_reactions_v1",cell=index,step=step,time_s=t,
             sampling_stage="completed_step_before_next_prepare",binding=record.role["binding"],
             cone=1,constraint_force=[0.]*128,generalized_constraint_force=[0.]*14,
             center_of_mass=q[:3],contacts=[])
    s = dict(step=step,cell=index,time_s=t,backend="gpu",ctrl=move,overflow=False,warnings=[],
             qpos=after[0],qvel=after[1],before_qpos=q,before_qvel=v,contacts=[])
    for j, g in enumerate(geoms):
        pt = list(quat_vector(q[3:7],anchor(record.role))+q[:3]) if step==1 else q[:3]
        s["contacts"].append(dict(native_index=j,geom=[0,g],position_m=pt,frame=[0.,0.,1.,1.,0.,0.,0.,1.,0.]))
        f["contacts"].append(dict(native_index=j,dim=1,friction=[0.]*5,efc_address=[j],
                                  force_world=[0.,0.,10.,0.,0.,0.]))
        f["constraint_force"][j] = 10.
        f["generalized_constraint_force"][2] += 10.
        if step == 1:
            torque = np.cross(np.asarray(pt)-q[:3], [0.,0.,10.])
            f["generalized_constraint_force"][3:6] = list(quaternion_rotation([*q[4:7],q[3]]).T @ torque)
    return s,f


def setup(pose=8, test=True):
    family = SimpleNamespace(checked=checked,SEED=SEED)
    group = []
    for p,k,code in assignments("route"):
        if p != pose or (code in (1131,3001,3002)) != test:
            continue
        i = len(group)
        item = declared("route",p,k,code)
        body = model(p)
        with patch("creature_tuck_motion.compile_creature",return_value=body):
            unit_actor = Cell(None,item,SEED)
        initial = unit(state_at(unit_actor,0)[1])
        group.append((unit_actor,Record(item,i,family,body),Reader(item,i,body,initial,{})))
    return group


def commands(actor, a, b, t):
    obs, native = state_at(actor,t)
    row = actor.plan(obs)
    cmd = dict(row,outer_step=t,cell=a.index,native_observation=native)
    a.command(cmd)
    b.command(cmd)
    actor.commit(row)
    return native


def drive(group):
    for t in range(1440):
        for actor, a, b in group:
            native = commands(actor,a,b,t)
            q,v = unit(native)
            after = unit(state_at(actor,t+1)[1])
            for j in range(1,6):
                n = 5*t+j
                # Give each intermediate solve near the reported gain its own
                # orientation. A flat pose would hide the 79 vs 82 error.
                target = after if j==5 else (q,v)
                if 76 <= n <= 84 and j!=5:
                    target = unit(sample(actor,angle=-1.55+(n-75)*.002)[1])
                s,f = boundary(a,q,v,target,n)
                q,v = target
                a.solve(s,f)
                if n==240:
                    b.grade["prefix"] = a.prefix
                if n==1320:
                    b.grade["followup"] = a.duration
                b.solve(s,f)
    observed = batch_report([a for _,a,_ in group])
    for (_,_,b), row in zip(group,observed,strict=True):
        b.grade = row
    return observed


class Stream(TestCase):
    def test_complete(self):
        group = setup()
        rows = drive(group)
        readers = [b for _,_,b in group]
        self.assertEqual(finish_batch(readers),rows)
        for r in rows:
            self.assertTrue(r["target_contact"] and r["standing"]["stood"])
            self.assertTrue(r["landing"]["delivered"] and r["valid_stand"])
            self.assertEqual(r["standing"]["windows"]["7200"]["supported"]["terminal"],300)
            self.assertEqual(r["standing"]["windows"]["1320"]["supported"]["terminal"],0)
            if r["code"]!=1131:
                self.assertTrue(r["both_identified"])
                # Command 70 starts from +3.5 rad/s on both front hips.
                # At 0.2 per tick the baseline first drops below +1.2
                # on 81 and reaches zero on 87. Earlier ticks are masked.
                self.assertEqual(r["response"]["trigger"],70)
                first = 81 if r["code"] == 3001 else 87
                self.assertEqual(r["response"]["first"],first)
                self.assertEqual(r["response"]["stop"],1350)
        for (actor,a,b), entry in zip(group,rows,strict=True):
            start = a.initial
            # Independently measure the labelled pose, without indexing either
            # gain list. The quaternion formula uses the stored components.
            self.assertEqual(len(set(a.gains[76:83])),7)
            expected = 1.-2.*sample(actor,angle=-1.542)[1]["qpos"][5]**2-start
            for view in (entry,entry["prefix"],entry["followup"]):
                self.assertEqual(view["gain_79"],expected)
                view["gain_79"] = gain_at_solve(b.angles,82)
                with self.assertRaisesRegex(ValueError,"Rebuilt response differs"):
                    finish_batch(readers)
                view["gain_79"] = expected
        row = next(x for x in rows if x["code"] == 3002)
        for path in (("standing","stood"),("prefix","minimum_step"),("followup","final_gain"),
                     ("response","first"),("landing","latch"),("reversal","identified")):
            original = row[path[0]][path[1]]
            row[path[0]][path[1]] = None
            with self.assertRaises((ValueError,RuntimeError)):
                finish_batch(readers)
            row[path[0]][path[1]] = original

    def test_short(self):
        sample_numbers = list(range(1,121))
        for n in (1,78,79,80,82,119,120):
            self.assertEqual(gain_at_solve(sample_numbers,n),n)
        for n in (0,-1,121,True,79.):
            with self.assertRaises(ValueError):
                gain_at_solve(sample_numbers,n)

        group = setup()
        for actor,record,review in group:
            commands(actor,record,review,0)
            with self.assertRaises((ValueError,RuntimeError)):
                review.conclude()
            with self.assertRaises((ValueError,RuntimeError)):
                record.finish()

    def test_mismatched_solves(self):
        for key,val in [("cell",2),("step",3),("backend","cpu"),("warnings",["warning"]),
                        ("ctrl",[3.]*8),("overflow",True)]:
            actor,a,b = setup()[0]
            q,v = unit(commands(actor,a,b,0))
            s,f = boundary(a,q,v,(q,v),1)
            s[key] = val
            with self.assertRaises((ValueError,RuntimeError)):
                b.solve(s,f)
            with self.assertRaises((ValueError,RuntimeError)):
                a.solve(s,f)
