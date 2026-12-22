"""Unchanged pair rule, asymmetric pulses, controls and complete measured direction."""

from copy import deepcopy
import math
import unittest

import creature_rocking_drive as trial
import creature_rocking_evidence as evidence
import creature_rocking_readback as reader
import creature_compressed_gather as prior
import creature_drive_permit as gate
from creature_point_history import encode
from test_creature_compressed_gather import Shots, clock as earlier
from test_creature_inverted_gather import File, Recording, fake


class Pulse(Recording):
    def __truediv__(self, name):
        if name == "solves.jsonl":
            return super().__truediv__(name)
        if name != "control.jsonl":
            raise ValueError(name)
        rows = []
        for j in range(480):
            pulse = "unload" if self.key == "push" or j < 144 else "drive"
            phase = "gather" if j < 120 else pulse if j < 216 else "bend" if j < 276 else "neutral"
            rows.append(dict(outer_step=j, skill="active" if j < 336 else "brake" if j < 360 else "stand",
                             command=dict(resolution=dict(sequence=dict(phase_id=phase)))))
        return File(rows)

    def solve(self, k):
        if self.key == "push":
            return Shots(self.key, self.sign).solve(k)
        data = super().solve(k)
        if k >= 601:
            moves = mask(self.key if k <= 720 else "push", self.sign)
            data["ctrl"] = [2.*(i in moves) for i in range(8)]
            data["joint_force_nm"] = data["ctrl"][:]
            data["qvel"][3:5] = [-.1, .2]
        data["actuator_force_nm"] = data["ctrl"][:]
        return data


def mask(mode, sign):
    left = {0, 1, 4, 5}
    direction = left if sign == 1 else set(range(8))-left
    return dict(counter=set(range(8))-direction, push=direction,
                fore=set(range(4)), hind=set(range(4, 8)))[mode]


def clock(body, side):
    ref = earlier(body, side)
    edges = [dict(left=a, right=b, common_prefix=True, first=dict(command=601),
                  changed=sorted(mask(a, side)^mask(b, side)), delivered=True) for a, b in evidence.EDGES]
    extra = {k: dict(planned=dict(retained=False), observed=dict(retained=False)) for k in evidence.NEW}
    return dict(body=body, sign=side, delivered=True, reference=ref, edges=edges,
                windows={**ref["windows"], **extra}, onset={k: 601 for k in evidence.PULSES},
                signals={k: dict(pulse=601, complete=True) for k in evidence.PULSES})


class Program(unittest.TestCase):
    def test_producer_and_reader(self):
        for pilot in (False, True):
            x = trial.schedule(pilot)
            self.assertEqual(encode(x), encode(reader.source_roles(pilot)))
            self.assertEqual(encode(x[:27 if pilot else 104]), encode(prior.schedule(pilot)))

    def test_size(self):
        for pilot, expected in ((True, (41, 14598, 72990)), (False, (128, 61440, 307200))):
            self.assertEqual(gate.total(pilot, trial), expected)
            self.assertEqual(gate.select("sdk2-drive-rocking" +
                                         ("-route" if pilot else "") + "-v1"), trial)
            self.assertEqual(sum(r["decisions"] for r in trial.schedule(pilot)), expected[1])

    def test_guards(self):
        self.assertEqual(gate.gates(trial)[:-1], gate.gates(prior))
        for value in [0, 1, "pilot", None]:
            with self.assertRaises(ValueError):
                trial.schedule(value)
            with self.assertRaises(ValueError):
                gate.total(value, trial)

    def test_pulse_assignments(self):
        for name in trial.ARMS:
            for s in trial.SIGNS:
                stages = trial.phases(s, name)
                self.assertEqual(encode(stages), encode(reader.targets(name, s)))
                self.assertEqual([v["maximum_hold_steps"] for v in stages], [120, 24, 72, 60, 240])
                for i, role in ((1, name), (2, "push")):
                    self.assertEqual({j for j, t in enumerate(stages[i]["pose"]) if t}, mask(role, s))

    def test_wrong_sign_or_arm(self):
        for arm, sign in [("push", -1), ("fore", True), ("counter", 0), ("hind", -1.)]:
            with self.assertRaises(ValueError):
                trial.phases(sign, arm)
            with self.assertRaises(ValueError):
                reader.targets(arm, sign)

    def test_repeat_coverage(self):
        labels = ["transfer", "push", "counter", "fore", "hind"]
        self.assertEqual([(r["timing"], r["sign"]) for r in trial.schedule(True) if r["repeat"]],
                         [(k, s) for k in labels for s in (1, -1)])
        self.assertFalse(any(r["repeat"] for r in trial.schedule(False)))

    def test_unchanged_drive(self):
        for route in (False, True):
            for row in trial.schedule(route):
                if row["timing"] not in trial.ARMS:
                    continue
                x = row["declaration"]["profile"]["phases"]
                ref = prior.phases(row["sign"], "push")
                self.assertEqual([x[0], *x[3:]], [ref[0], *ref[2:]])
                self.assertEqual(encode(x[2]["pose"]), encode(ref[1]["pose"]))

    def test_aliased_stage(self):
        d = deepcopy(trial.schedule(False)[-1]["declaration"]["profile"])
        d["phases"][1]["pose"] = d["phases"][2]["pose"][:]
        with self.assertRaises(ValueError):
            trial.original.righting.profile(d)


class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.values = []
        for s in (-1, 1):
            paths = {k: Recording(k, s) for k in evidence.original.ARMS}
            paths.update({k: Shots(k, s) for k in prior.ARMS})
            paths.update({k: Pulse(k, s) for k in evidence.PULSES})
            z = evidence.observe(2, s, paths)
            alt = reader.contrasts(paths, s, 2)
            if encode(z) != encode(alt):
                raise AssertionError("Independent rocking records differ")
            cls.values.append(z)

    def test_positive_clocks(self):
        evidence.check(self.values, True)
        for row in self.values:
            self.assertTrue(row["delivered"])
            self.assertEqual(len(row["edges"]), 6)
            for arm in trial.ARMS:
                record = row["signals"][arm]
                self.assertEqual((record["pulse"], record["drive"], record["bend"]), (601, 721, 1081))
                self.assertEqual(record["after_drive"]["angular_y"], .2)
                self.assertEqual(record["first"], [1, 1, 1, 1, 1])

    def test_first_onset(self):
        for edge in self.values[0]["edges"]:
            for key, t in (("prepared", 601), ("speed", 600), ("contacts", 601),
                           ("command", 600), ("signed_zero", 601)):
                bad = dict(edge, first={**edge["first"], key: t})
                self.assertFalse(evidence.delivery(bad, self.values[0]["onset"], -1))

    def test_wrong_motors(self):
        for edge in self.values[1]["edges"]:
            z = dict(edge, changed=edge["changed"][:-1])
            self.assertFalse(evidence.delivery(z, self.values[1]["onset"], 1))

    def test_controls_changed(self):
        z = deepcopy(self.values)
        z[1]["edges"][2]["common_prefix"] = False
        with self.assertRaises(ValueError):
            evidence.check(z, True)

    def test_missing_reference(self):
        z = deepcopy(self.values)
        z[0]["windows"].pop("lift")
        with self.assertRaises(ValueError):
            evidence.check(z, True)

    def test_short_response(self):
        with self.assertRaises(ValueError):
            evidence.response([dict(phase_id="unload")]*336, [(0., 0, 0., 0.)]*2399, "fore")

    def test_missing_directional_drive(self):
        y = [dict(phase_id=v) for v in ["gather"]*120+["unload"]*96+["bend"]*120]
        self.assertFalse(evidence.response(y, [(0., 0, 0., 0.)]*2400, "counter")["complete"])

    def test_nonfinite_direction(self):
        with self.assertRaises(ValueError):
            evidence.response([dict(phase_id="bend")]*336, [(math.nan, 0, 0., 0.)]*2400, "fore")


class Pairing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schedule = trial.schedule(False)

    def setUp(self):
        self.clocks = [clock(b, s) for b in trial.BODIES for s in (-1, 1)]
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
        grade = evidence.reduce(work, self.clocks, self.schedule, trial.DESIGN_SHA)
        read = reader.decide(trial.design()["programs"], self.groups, self.refs, self.clocks)
        self.assertEqual(encode(grade), encode(read))
        return read

    def lift(self, bodies=(0, 1), name="counter"):
        for b in bodies:
            for row in self.groups[b, name]:
                row.update(peak=15.)

    def test_best_peak(self):
        self.lift()
        grade = self.result()
        self.assertTrue(grade["priority"]["counter"]["peak"])
        self.assertFalse(grade["earlier"]["peak_leads"] or grade["physical_acceptance_authority"])

    def test_previous_result(self):
        self.lift(name="push")
        self.lift()
        grade = self.result()
        self.assertTrue(grade["earlier"]["priority"]["push"]["peak"])
        self.assertFalse(grade["priority"]["push"]["peak"] or grade["priority"]["counter"]["peak"])

    def test_negative(self):
        grade = self.result()
        self.assertFalse(grade["requires_confirmation"] or grade["terminal_pairs"])
        self.assertEqual(len(grade["outcomes"]), 36)

    def test_many_references_one_body(self):
        self.lift((6,))
        grade = self.result()
        self.assertEqual(grade["requires_confirmation"], [[6, "counter"]])
        self.assertFalse(grade["priority"]["counter"]["peak"])

    def test_short_one_sign(self):
        self.lift()
        self.groups[1, "counter"][0]["peak"] = math.nextafter(15., 0.)
        self.assertFalse(self.result()["priority"]["counter"]["peak"])

    def test_delivery_veto(self):
        self.lift()
        shadow = self.clocks[-1]
        shadow["edges"][2].update(delivered=False, common_prefix=False)
        shadow["delivered"] = False
        grade = self.result()
        self.assertFalse(grade["priority"]["counter"]["peak"])
        self.assertEqual(grade["peak_leads"], [[0, "counter"], [1, "counter"]])

    def test_joint_veto(self):
        self.lift()
        self.groups[3, "hind"][0]["crossings"] = 1
        self.assertFalse(self.result()["priority"]["counter"]["peak"])

    def test_anchor_fault(self):
        self.lift()
        self.refs[6, trial.ANCHORS[0]][1]["nonconvergence"] = 1
        self.assertFalse(self.result()["priority"]["counter"]["peak"])

    def test_stand_loss(self):
        self.lift()
        self.groups[3, "fore"][0].update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["counter"]["peak"])

    def test_two_new_stands(self):
        for b in (0, 3):
            for row in self.groups[b, "hind"]:
                row.update(eligible=True, terminal=300, longest=300)
        self.assertTrue(self.result()["priority"]["hind"]["terminal"])
        for row in self.groups[3, "counter"]:
            row.update(eligible=True, terminal=300, longest=300)
        self.assertFalse(self.result()["priority"]["hind"]["terminal"])

    def test_missing_cell(self):
        self.reports.pop()
        with self.assertRaises(ValueError):
            self.result()

    def test_mixed_sign(self):
        self.groups[0, "counter"][1]["sign"] = 1
        with self.assertRaises(ValueError):
            self.result()

    def test_nonfinite(self):
        self.groups[3, "counter"][1]["peak"] = math.nan
        with self.assertRaises(ValueError):
            self.result()
