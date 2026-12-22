"""Check endward timing, signed delivery, role coverage and the paired rule."""

from copy import deepcopy
import math
import unittest

import creature_axial_drive as trial
import creature_axial_evidence as evidence
import creature_axial_readback as reader
import creature_rocking_drive as prior
import creature_drive_permit as gate
from creature_point_history import encode
from test_creature_inverted_gather import File, Recording, fake
from test_creature_compressed_gather import Shots
from test_creature_rocking_drive import Pulse, clock as previous


def examples():
    # These are synthetic signs for the in-memory stream only.
    return {f"{b}.{s}.{arm}": dict(solve=721, direction=[
                0 if arm.endswith("_lag") and j % 2 else (1 if arm.startswith("front") else -1)
                for j in range(8)])
            for b in (0, 1, 2, 3, 6) for s in (-1, 1) for arm in trial.ARMS}


class AxialTrace(Pulse):
    def __init__(self, name, side, expected):
        super().__init__(name, side)
        self.base = Pulse("counter", side)
        self.predicted = expected[f"2.{side}.{name}"]

    def __truediv__(self, name):
        if name == "solves.jsonl":
            return super().__truediv__(name)
        if name != "control.jsonl":
            raise ValueError(name)
        move = ["lead"]*24 + ["drive"]*108 if self.key.endswith("_lag") else ["lead"]*132
        stages = ["gather"]*120 + ["unload"]*24 + move + ["neutral"]*204
        return File([dict(outer_step=k, skill="active" if k < 336 else "brake" if k < 360 else "stand",
                          command=dict(resolution=dict(sequence=dict(phase_id=v)))) for k, v in enumerate(stages)])

    def solve(self, k):
        row = self.base.solve(k)
        if k >= self.predicted["solve"]:
            for i, motion in enumerate(self.predicted["direction"]):
                row["ctrl"][i] += motion*.1
        return row


def clock(body, side, expected):
    edges = []
    for arm in trial.ARMS:
        proof = expected[f"{body}.{side}.{arm}"]
        mask = proof["direction"]
        edges.append(dict(left="counter", right=arm, common_prefix=True, first=dict(command=proof["solve"]),
                          changed=[i for i, x in enumerate(mask) if x], delivered=True, direction=mask[:]))
    for a, b in evidence.DELAY:
        shift = 1 if a == "rear" else -1
        edges.append(dict(left=a, right=b, common_prefix=True, first=dict(command=721),
                          changed=[1, 3, 5, 7], delivered=True, direction=[0, shift]*4))
    base = previous(body, side)
    windows = {k: dict(planned=dict(retained=False), observed=dict(retained=False)) for k in trial.ARMS}
    return dict(body=body, sign=side, delivered=True, reference=base, edges=edges,
                windows={**base["windows"], **windows}, onset={k: 721 for k in evidence.PULSES},
                signals={k: dict(switch=721, complete=True) for k in evidence.PULSES})


class Program(unittest.TestCase):
    def test_assignment(self):
        for route, offset, numbers in [(True, 41, (59, 22314, 111570)), (False, 128, (160, 76800, 384000))]:
            path = trial.schedule(route)
            self.assertEqual(encode(path[:offset]), encode(prior.schedule(route)))
            self.assertEqual(encode(path), encode(reader.source_roles(route)))
            self.assertEqual(gate.total(route, trial), numbers)
            self.assertEqual(sum(r["decisions"] for r in path), numbers[1])
            self.assertEqual(len({r["declaration"]["cell_id"] for r in path}), numbers[0])
            self.assertIs(gate.select("sdk2-drive-axial" + ("-route" if route else "") + "-v1"), trial)
            self.assertEqual(gate.gates(trial)[:-1], gate.gates(prior))

    def test_guard_roles(self):
        for route in (0, 1, "main", None):
            with self.assertRaises(ValueError):
                trial.schedule(route)
            with self.assertRaises(ValueError):
                gate.total(route, trial)

    def test_direction_and_delay(self):
        for s in (-1, 1):
            for i, name in enumerate(trial.ARMS):
                p = trial.phases(s, name)
                self.assertEqual(encode(p), encode(reader.targets(name, s)))
                self.assertEqual(p[:2], prior.phases(s, "counter")[:2])
                holds = [120, 24, 24, 108, 240] if i % 2 else [120, 24, 132, 240]
                self.assertEqual([r["maximum_hold_steps"] for r in p], holds)
                self.assertEqual(p[-2]["pose"], [.9 if i < 2 else -.9]*8)
                self.assertEqual(p[2]["pose"][::2], p[-2]["pose"][::2])
                self.assertEqual(p[2]["pose"][1::2], p[1 if i % 2 else -2]["pose"][1::2])
                self.assertEqual(p[-1]["pose"], [0.]*8)

    def test_invalid_pulse(self):
        for s, arm in [(0, "front"), (True, "rear"), (1., "rear_lag"), (1, "push"), (-1, "counter")]:
            with self.assertRaises(ValueError):
                trial.phases(s, arm)
            with self.assertRaises(ValueError):
                reader.targets(arm, s)

    def test_all_repeats(self):
        roles = trial.schedule(True)
        self.assertEqual(sum(s["repeat"] for s in roles), 18)
        extra = roles[41:]
        self.assertEqual({(s["timing"], s["sign"]) for s in extra if s["repeat"]},
                         {(k, t) for k in trial.ARMS for t in (-1, 1)})
        self.assertEqual([s["start"] for s in extra if s["decisions"] == 18], ["upright", "upper"])

    def test_no_shared_phase(self):
        p = trial.phases(1, "front_lag")
        p[2]["pose"][0] = 0.
        self.assertEqual(p[3]["pose"][0], .9)
        self.assertEqual(trial.phases(1, "front")[2]["pose"][0], .9)


class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = examples()
        cls.values = []
        for s in (-1, 1):
            paths = {k: Recording(k, s) for k in evidence.original.ARMS}
            paths.update({k: Shots(k, s) for k in evidence.stream.NEW})
            paths.update({k: Pulse(k, s) for k in evidence.old.PULSES})
            paths.update({k: AxialTrace(k, s, cls.expected) for k in trial.ARMS})
            current = evidence.observe(2, s, paths, cls.expected)
            if encode(current) != encode(reader.reconstruct(paths, s, 2, cls.expected)):
                raise AssertionError("Different endward stroke reconstructions")
            cls.values.append(current)

    def test_valid(self):
        evidence.check(self.values, True, self.expected)
        for row in self.values:
            self.assertTrue(row["delivered"])
            self.assertEqual(len(row["edges"]), 6)
            for arm in trial.ARMS:
                info = row["signals"][arm]
                second = 841 if arm.endswith("_lag") else None
                self.assertEqual([info[k] for k in ("pulse", "switch", "follow", "neutral")], [601, 721, second, 1381])
                self.assertEqual(info["after_drive"]["angular_y"], .2)
                self.assertEqual(info["first"], [1]*5)

    def test_pulse_clock(self):
        for edge in self.values[0]["edges"]:
            t = edge["first"]["command"]
            for key, time in [("command", t-5), ("prepared", t), ("contacts", t), ("signed_zero", t), ("load", t-1)]:
                wrong = dict(edge, first={**edge["first"], key: time})
                self.assertFalse(evidence.delivery(wrong, self.values[0]["onset"], 2, -1, self.expected))

    def test_causal_direction(self):
        for item in self.values[1]["edges"]:
            for edit in (dict(direction=[-x for x in item["direction"]]), dict(changed=[]), dict(common_prefix=False)):
                self.assertFalse(evidence.delivery(dict(item, **edit), self.values[1]["onset"], 2, 1, self.expected))

    def test_invalid_effect(self):
        for key, value in [("solve", 720), ("solve", 841), ("solve", True), ("direction", [0]*8),
                           ("direction", [1]*7), ("direction", [True]*8)]:
            p = deepcopy(self.expected)
            p["2.1.front"][key] = value
            with self.assertRaises(ValueError):
                evidence.check(self.values, True, p)

    def test_missing_pulse(self):
        commands = [dict(phase_id="unload")]*336
        trace = [(0., 0, 0., 0.)]*2400
        self.assertFalse(evidence.signal(commands, trace, "front")["complete"])
        with self.assertRaises(ValueError):
            evidence.signal(commands, trace[1:], "front")
        with self.assertRaises(ValueError):
            evidence.signal(commands, [(math.inf, 0, 0., 0.)]*2400, "rear")

    def test_broken_inheritance(self):
        for name in ("counter", "push", "front"):
            value = deepcopy(self.values)
            del value[0]["windows"][name]
            with self.assertRaises(ValueError):
                evidence.check(value, True, self.expected)

    def test_reversed_edges(self):
        value = deepcopy(self.values)
        value[0]["edges"].reverse()
        with self.assertRaises(ValueError):
            evidence.check(value, True, self.expected)


    def test_unmoved_delay(self):
        row = self.values[0]
        for e in row["edges"][-2:]:
            x = dict(e, direction=[1, 0]*4, changed=[0, 2, 4, 6])
            self.assertFalse(evidence.delivery(x, row["onset"], 2, -1, self.expected))

    def test_delayed_too_late(self):
        row = self.values[1]
        for e in row["edges"][-2:]:
            for t in (0, 720, 724, 841, 1001):
                x = dict(e, first={"command": t})
                self.assertFalse(evidence.delivery(x, row["onset"], 2, 1, self.expected))

    def test_command_class(self):
        keys = [f"{b}.{s}.{k}" for b in (0, 1, 2, 3, 6) for s in (-1, 1) for k in trial.ARMS]
        actual = trial.design()["command_effects"]
        self.assertEqual(set(actual), set(keys))
        for x in actual.values():
            self.assertIn(x["solve"], range(721, 841, 5))
            self.assertTrue(any(x["direction"]))
            self.assertEqual(len(x["direction"]), 8)


class Pairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schedule = trial.schedule(False)
        cls.effects = examples()

    def setUp(self):
        self.clocks = [clock(b, s, self.effects) for b in trial.BODIES for s in (-1, 1)]
        self.groups, self.refs, self.reports = {}, {}, []
        for spec in self.schedule:
            b, name, i = spec["body"], spec["timing"], spec["index"]
            row = fake(b, spec["program"])[int(spec["sign"] < 0)]
            row.update(cell=spec["declaration"]["cell_id"], label=spec["label"])
            self.reports.append(row)
            if name == "anchor":
                self.refs.setdefault((b, spec["label"]), []).append(row)
            else:
                self.groups.setdefault((i if name == "immediate" else b, name), []).append(row)

    def result(self):
        work = dict(route=False, design_sha256=trial.DESIGN_SHA, reports=self.reports)
        grade = evidence.reduce(work, self.clocks, self.schedule, trial.DESIGN_SHA, self.effects)
        read = reader.decide(trial.design()["programs"], self.groups, self.refs, self.clocks)
        self.assertEqual(encode(grade), encode(read))
        return read

    def lift(self, bodies=(0, 1), name="front"):
        for b in bodies:
            for row in self.groups[b, name]:
                row.update(peak=15.)

    def test_best_peak(self):
        self.lift()
        grade = self.result()
        self.assertTrue(grade["priority"]["front"]["peak"])
        self.assertFalse(grade["earlier"]["peak_leads"] or grade["physical_acceptance_authority"])

    def test_previous_result(self):
        self.lift(name="counter")
        self.lift()
        grade = self.result()
        self.assertTrue(grade["earlier"]["priority"]["counter"]["peak"])
        self.assertFalse(grade["priority"]["counter"]["peak"] or grade["priority"]["front"]["peak"])

    def test_negative(self):
        grade = self.result()
        self.assertFalse(grade["requires_confirmation"] or grade["terminal_pairs"])
        self.assertEqual(len(grade["outcomes"]), 52)

    def test_many_references_one_body(self):
        self.lift((6,))
        grade = self.result()
        self.assertEqual(grade["requires_confirmation"], [[6, "front"]])
        self.assertFalse(grade["priority"]["front"]["peak"])

    def test_short_one_sign(self):
        self.lift()
        self.groups[1, "front"][0]["peak"] = math.nextafter(15., 0.)
        self.assertFalse(self.result()["priority"]["front"]["peak"])

    def test_delivery_veto(self):
        self.lift()
        shadow = self.clocks[-1]
        shadow["edges"][2].update(delivered=False, common_prefix=False)
        shadow["delivered"] = False
        grade = self.result()
        self.assertFalse(grade["priority"]["front"]["peak"])
        self.assertEqual(grade["peak_leads"], [[0, "front"], [1, "front"]])

    def test_joint_veto(self):
        self.lift()
        self.groups[3, "rear_lag"][0]["crossings"] = 1
        self.assertFalse(self.result()["priority"]["front"]["peak"])

    def test_anchor_fault(self):
        self.lift()
        self.refs[6, trial.ANCHORS[0]][1]["nonconvergence"] = 1
        self.assertFalse(self.result()["priority"]["front"]["peak"])

    def test_stand_loss(self):
        self.lift()
        self.groups[3, "front_lag"][0].update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["front"]["peak"])

    def test_two_new_stands(self):
        for b in (0, 3):
            for row in self.groups[b, "rear_lag"]:
                row.update(eligible=True, terminal=300, longest=300)
        self.assertTrue(self.result()["priority"]["rear_lag"]["terminal"])
        for row in self.groups[3, "front"]:
            row.update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["rear_lag"]["terminal"])

    def test_missing_cell(self):
        self.reports.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_mixed_sign(self):
        self.groups[0, "front"][1]["sign"] = 1
        with self.assertRaises(ValueError):
            self.result()

    def test_nonfinite(self):
        self.groups[3, "front"][1]["peak"] = math.nan
        with self.assertRaises(ValueError):
            self.result()
