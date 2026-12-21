"""Zero-world controls for active gathering, release and every paired decision."""

import io
import math
import unittest

import creature_drive_permit as permit
import creature_gather_evidence as producer
import creature_gather_readback as replay
import creature_inverted_gather as trial
from creature_point_history import encode


class File:
    def __init__(self, rows):
        self.rows = rows

    def open(self, mode):
        if mode != "rb":
            raise ValueError("Read only")
        return io.BytesIO(b"".join(encode(row) + b"\n" for row in self.rows))


class Recording:
    def __init__(self, key, sign):
        self.sign = sign
        self.key = key

    def __truediv__(self, name):
        if name == "solves.jsonl":
            return File([self.solve(k) for k in range(1,2401)])
        if name != "control.jsonl":
            raise ValueError("Wrong trace")
        values = []
        for k in range(480):
            stage = "direct" if self.key == "direct" else "gather" if k < 120 else "unload"
            skill = "active" if k < 336 else "brake" if k < 360 else "stand"
            values.append(dict(skill=skill, outer_step=k, command=dict(resolution=dict(sequence=dict(phase_id=stage)))))
        return File(values)

    def solve(self, k):
        indices = [0,1,4,5] if self.sign == 1 else [2,3,6,7]
        sites = [3,5,7,9] if k <= 600 else [4-self.sign,8-self.sign]
        output = [1.] * 8
        if self.key == "direct" or self.key == "transfer" and k > 600:
            output = [float(i in indices) for i in range(8)]
        if self.key == "together" and k > 600:
            output = [0.] * 8
        frame = [0.,0.,1.,1.,0.,0.,0.,1.,0.]
        contacts = [dict(frame=frame, geom=[0,j], position_m=[0.,-.25,0.]) for j in sites]
        forces = [dict(wrench=[6.,1.,0.,0.,0.,0.]) for _ in contacts]
        state = [0.,0.,0.,math.cos(1.),self.sign * math.sin(1.),0.,0.]
        return dict(step=k, ctrl=output, joint_force_nm=output, center_of_mass=[0.,0.,1.],
                    contacts=contacts, reactions=forces, qpos=state, qvel=[0.] * 14,
                    before_qpos=state, before_qvel=[0.] * 14)


def trace(b,s):
    cells = {k: Recording(k,s) for k in trial.ARMS}
    x = producer.observe(b,s,cells)
    y = replay.contrasts(cells,s,b)
    if encode(x) != encode(y):
        raise ValueError("Different histories")
    return x


def fake(b, tag):
    return [dict(body=b, sign=s, label="fixed", decisions=480, steps=2400,
                 terminal=0, longest=0, positive_j=0., finish=0., peak=10., crossings=0,
                 eligible=False, program=tag, nonconvergence=0) for s in trial.SIGNS]


class Programs(unittest.TestCase):
    def test_law(self):
        for name in trial.ARMS:
            for s in trial.SIGNS:
                self.assertEqual(encode(trial.phases(s,name)),encode(replay.targets(name,s)))

    def test_reverse(self):
        for name in trial.ARMS:
            for a,b in zip(trial.phases(1,name),trial.phases(-1,name),strict=True):
                self.assertEqual(a["pose"],[b["pose"][i^2] for i in range(8)])

    def test_unload(self):
        for s in trial.SIGNS:
            pair, spin = (trial.phases(s,k) for k in ("together","transfer"))
            self.assertEqual(pair[0],spin[0])
            self.assertEqual(pair[2:],spin[2:])
            self.assertEqual(spin[1]["pose"],trial.phases(s,"direct")[0]["pose"])
            self.assertEqual(sum(v!=0 for v in spin[1]["pose"]),4)

    def test_phase_budget(self):
        for name in trial.ARMS:
            group = trial.phases(1,name)
            self.assertEqual(sum(x["maximum_hold_steps"] for x in group[:-1]),276)
            self.assertEqual(group[-1]["pose"],[0.]*8)
            for p in group:
                self.assertEqual(p["maximum_hold_steps"] - p["minimum_hold_steps"],1)
                self.assertTrue(all(abs(x) <= .9 for x in p["pose"]))

    def test_invalid(self):
        for v in (True,1.,0,-2):
            with self.assertRaises(ValueError):
                trial.phases(v,"transfer")
        with self.assertRaises(ValueError):
            trial.phases(1,"immediate")

    def test_exact_route(self):
        rows = trial.schedule(True)
        self.assertEqual(encode(list(replay.source_roles(True))),encode(rows))
        self.assertEqual((len(rows),sum(x["decisions"] for x in rows)),(17,4926))

    def test_main(self):
        rows = trial.schedule(False)
        self.assertEqual(encode(list(replay.source_roles(False))),encode(rows))
        self.assertEqual((len(rows),sum(x["decisions"] for x in rows)),(80,38400))
        self.assertEqual(sum(x["timing"]=="immediate" for x in rows),16)
        self.assertEqual(sum(x["timing"]=="anchor" for x in rows),40)

    def test_control_count(self):
        self.assertEqual(permit.total(True,trial),(17,4926,24630))
        self.assertEqual(permit.total(False,trial),(80,38400,192000))
        self.assertEqual(permit.gates(trial), permit.gates(permit.easing) + [
            ("inverted-gather", "test_creature_inverted_gather", 41),
            ("replay-roles", "test_creature_replay_roles", 13),
        ])
        self.assertEqual(sum(row[2] for row in permit.gates(trial)), 753)

    def test_owner(self):
        for suffix in ("","-route"):
            self.assertIs(permit.select("sdk2-drive-gather"+suffix+"-v1"),trial)
        with self.assertRaises(ValueError):
            permit.select("sdk2-drive-gather-v2")

    def test_role_refusal(self):
        for bad in (None,0,1):
            with self.assertRaises(ValueError):
                trial.schedule(bad)

    def test_original_response_law(self):
        rows = trial.schedule(True)
        for v in rows:
            if v["timing"] in trial.ARMS:
                profile = v["declaration"]["profile"]
                self.assertEqual(profile["response_search"]["withdrawal"],"restore_position")
                self.assertEqual(profile["maximum_slew_rad_s_per_step"],.2)
                self.assertEqual(profile["maximum_speed_rad_s"],3.5)

    def test_crossed_identity(self):
        with self.assertRaises(ValueError):
            trial.validate_report([dict(body=0)],[dict(body=1)])


class Delivery(unittest.TestCase):
    def setUp(self):
        self.target = dict(first=dict(command=601,prepared=602,contacts=604,force=601),changed=[0,1,4,5],
                           request=601,previous_move=[[2,3,6,7],[2,3,6,7]],identical=True,sign=1,early=False)

    def test_physical_delivery(self):
        self.assertTrue(producer.edge(**self.target))

    def test_early(self):
        self.assertTrue(producer.edge(dict(command=1),[0,1,4,5],1,[],True,-1,True))

    def test_wrong_bank(self):
        for altered in ([],[2,3,6,7],[0,1],[0,1,4,5,7]):
            self.assertFalse(producer.edge(**dict(self.target,changed=altered)))

    def test_prefix(self):
        self.assertFalse(producer.edge(**dict(self.target,identical=False)))
        for field in ("prepared","contacts","force","speed","load"):
            bad = dict(self.target["first"],**{field:600})
            self.assertFalse(producer.edge(**dict(self.target,first=bad)))

    def test_first_motion(self):
        for field in ("prepared","contacts"):
            bad = dict(self.target["first"],**{field:601})
            self.assertFalse(producer.edge(**dict(self.target,first=bad)))

    def test_missing(self):
        for altered in (None,602,False,0,1681):
            self.assertFalse(producer.edge(**dict(self.target,request=altered)))
        self.assertFalse(producer.edge(**dict(self.target,first={})))

    def test_no_opposite_motion(self):
        for altered in ([],[[2,3,6,7]],[[2,3,6,7],[2,3]]):
            self.assertFalse(producer.edge(**dict(self.target,previous_move=altered)))

    def test_window(self):
        rows = [([3,5,7,9],True,0.)] * 721
        self.assertTrue(producer.window(rows,601,1)["retained"])
        for t in (600,601,659,660,661,720):
            altered = rows[:]
            altered[t-1] = ([5,9],True,0.)
            self.assertFalse(producer.window(altered,601,1)["retained"])
        self.assertIsNone(producer.window(rows,None,1))

    def test_torso(self):
        rows = [([1,3,5,7,9],True,0.)] * 721
        self.assertFalse(producer.window(rows,601,-1)["clear_four"])

    def test_rotation(self):
        rows = [([3,5,7,9],True,0.)] * 721
        rows[680] = ([3,5,7,9],False,0.)
        outcome = producer.window(rows,601,1)
        self.assertFalse(outcome["retained"])
        self.assertEqual(outcome["intervals"][1]["first_progress_loss"],681)

    def test_signed_trials(self):
        for s in (1,-1):
            x = trace(2,s)
            self.assertTrue(x["delivered"])
            self.assertTrue(x["windows"]["transfer"]["observed"]["retained"])

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            producer.observe(2,1,{})

    def test_counts(self):
        with self.assertRaises(ValueError):
            producer.check_clocks([],True)


class Decisions(unittest.TestCase):
    def setUp(self):
        self.cases = [dict(body=b) for b in (0,1,1,3,6,6,6,6)]
        self.peers = {b:{k:fake(b,k) for k in trial.ARMS} for b in trial.BODIES}
        self.controls = {b:{k:fake(b,k) for k in trial.ANCHORS} for b in trial.BODIES}
        for i,d in enumerate(self.cases):
            b = d["body"]
            self.peers[b][f"immediate_{i}"] = fake(b,f"immediate_{i}")
        self.clocks = [dict(body=b, sign=s, delivered=True, onset=dict(direct=None,together=601,transfer=601),
                            edges=[dict(left=a,right=k,delivered=True) for a,k in producer.EDGES],
                            windows={k:dict(planned=dict(retained=False),observed=dict(retained=False)) for k in trial.ARMS})
                       for b in trial.BODIES for s in (-1,1)]

    def result(self):
        groups = {}
        refs = {}
        for b in trial.BODIES:
            for name,pair in self.peers[b].items():
                if name.startswith("immediate_"):
                    groups[int(name.split("_")[1]),"immediate"] = pair
                else:
                    groups[b,name] = pair
            refs.update({(b,k):q for k,q in self.controls[b].items()})
        a = producer.score(self.peers,self.controls,self.clocks)
        b = replay.decide(self.cases,groups,refs,self.clocks)
        self.assertEqual(encode(a),encode(b))
        return a

    def peak(self, bodies=(0,1)):
        for b in bodies:
            for row in self.peers[b]["transfer"]:
                row.update(peak=15.)

    def test_no_gain(self):
        self.assertFalse(self.result()["requires_confirmation"])

    def test_exact_gain(self):
        self.peak()
        result = self.result()
        self.assertTrue(result["priority"]["transfer"]["peak"])
        self.assertEqual(result["peak_leads"],[[0,"transfer"],[1,"transfer"]])
        self.assertFalse(result["physical_acceptance_authority"])

    def test_not_a_vote_per_predecessor(self):
        self.peak([6])
        result = self.result()
        self.assertFalse(result["priority"]["transfer"]["peak"])
        self.assertEqual(result["requires_confirmation"],[[6,"transfer"]])

    def test_fixed_cutoff(self):
        self.peak()
        self.peers[0]["transfer"][1]["peak"] = math.nextafter(15.,0.)
        self.assertFalse(self.result()["priority"]["transfer"]["peak"])

    def test_veto_crossing(self):
        self.peak()
        self.peers[6]["immediate_6"][1]["crossings"] = 1
        result = self.result()
        self.assertFalse(result["clean"])
        self.assertFalse(result["priority"]["transfer"]["peak"])
        self.assertEqual(len(result["requires_confirmation"]),2)

    def test_lost_prediction(self):
        self.peak()
        self.controls[3][trial.ANCHORS[2]][0]["nonconvergence"] = 1
        self.assertFalse(self.result()["priority"]["transfer"]["peak"])

    def test_unmeasured(self):
        self.peak()
        self.clocks[-1]["delivered"] = False
        self.clocks[-1]["edges"][-1]["delivered"] = False
        self.assertFalse(self.result()["priority"]["transfer"]["peak"])

    def test_ties_visible(self):
        self.peak()
        self.peers[1]["together"][0]["peak"] = 15.
        result = self.result()
        self.assertIn([1,"transfer"],result["requires_confirmation"])
        self.assertFalse(result["priority"]["transfer"]["peak"])

    def test_previous_lead(self):
        self.peak()
        for v in self.peers[3]["immediate_3"]:
            v["peak"] = 15.
        self.assertFalse(self.result()["priority"]["transfer"]["peak"])

    def test_loss_on_one_sign(self):
        self.peak()
        self.controls[6][trial.ANCHORS[3]][1].update(terminal=300,longest=300,eligible=True)
        self.assertFalse(self.result()["priority"]["transfer"]["peak"])

    def test_standing(self):
        for b in (1,3):
            for r in self.peers[b]["together"]:
                r.update(terminal=300,longest=300,eligible=True)
        self.assertTrue(self.result()["priority"]["together"]["terminal"])
        for r in self.peers[1]["direct"]:
            r.update(terminal=300,longest=300,eligible=True)
        self.assertFalse(self.result()["priority"]["together"]["terminal"])

    def test_duplicated_sign(self):
        self.peers[1]["together"][1]["sign"] = 1
        with self.assertRaises(ValueError):
            producer.score(self.peers,self.controls,self.clocks)

    def test_crossed_attempt(self):
        self.peers[1]["together"][1]["program"] = "another"
        with self.assertRaises(ValueError):
            producer.score(self.peers,self.controls,self.clocks)

    def test_missing_anchor(self):
        self.controls[3].pop(trial.ANCHORS[-1])
        with self.assertRaises(ValueError):
            producer.score(self.peers,self.controls,self.clocks)

    def test_missing_comparator(self):
        self.peers[6].pop("immediate_4")
        with self.assertRaises(ValueError):
            producer.score(self.peers,self.controls,self.clocks)

    def test_mixed_clocks(self):
        self.clocks[2]["body"] = 6
        with self.assertRaises(ValueError):
            producer.score(self.peers,self.controls,self.clocks)
