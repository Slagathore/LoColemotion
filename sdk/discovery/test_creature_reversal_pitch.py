"""Zero-world checks for the reversal intervention and independent delivery grade."""

from copy import deepcopy
import io
import json
import unittest
from unittest.mock import patch

import creature_braced_evidence as signals
import creature_braced_readback as read
import creature_drive_history as history
import creature_drive_permit as permit
import creature_leverage_pitch as base
import creature_reversal_pitch as study
import creature_reversal_readback as other
from creature_control_points import initial
from test_creature_braced_pitch import example, window


def opening(name):
    speed = {"reverse_front": 1., "reverse_rear": -1.}.get(name, 0.)
    return dict(velocity=[speed]*8, initial=[0.]*15)


class Reversal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route, cls.panel = study.schedule(True), study.schedule(False)

    def setUp(self):
        self.rows, self.samples, self.cases = example(False, deepcopy(self.panel))
        for role, entry in zip(self.cases, self.samples, strict=True):
            name = role["timing"]
            entry["opening"] = opening(name)
            if name in signals.REVERSALS:
                end = name.split("_")[1]
                entry["windows"] = [dict(window(end, at), pitch=15. if end == "front" else -14.) for at in (120, 600)]

    def pilot(self):
        args = example(True, deepcopy(self.route), repeat_count=16)
        for role, entry in zip(self.route[2:], args[2], strict=True):
            entry["opening"] = opening(role["timing"])
        return args[:4]

    def grade(self):
        value = signals.decide(self.rows, self.samples, self.cases, reversal=True)
        self.assertEqual(value, read.verdict(self.rows, self.samples, self.cases, reversal=True))
        self.assertFalse(value["automatic_adoption"] or value["release_authority"] or value["recovery_established"])
        return value["arms"]

    def change(self, mode, sign=1, bodies=(0, 1, 3, 6), **update):
        for role, entry in zip(self.cases, self.samples, strict=True):
            if role["body"] in bodies and role["timing"] == mode and role["sign"] == sign:
                for w in entry["windows"]:
                    w.update(update)

    def test_assignments(self):
        for route, n, commands in ((True, 34, 15396), (False, 64, 30720)):
            roles = study.schedule(route)
            self.assertEqual(roles, other.source_roles(route))
            self.assertEqual(permit.total(route, study), (n, commands, 5*commands))
            self.assertEqual(sum(spec["decisions"] for spec in roles), commands)
            self.assertEqual(sum(spec["repeat"] for spec in roles), 16 if route else 0)
            self.assertEqual(len({s["declaration"]["cell_id"] for s in roles}), n)

    def test_rotation(self):
        for i, b in enumerate((0, 1, 3, 6)):
            block = self.panel[16*i:16*i+16]
            self.assertEqual([s["body"] for s in block], [b]*16)
            self.assertEqual([s["sign"] for s in block], [1, -1]*8)
            self.assertEqual([s["timing"] for s in block[::2]], [study.PLACEMENTS[(i+j)%8] for j in range(8)])

    def test_command_scope(self):
        profiles = {(s["sign"], s["body"], s["timing"]): s for s in base.schedule(False)}
        with patch.object(study.original.righting, "ground_clearance", return_value=-.06):
            for s in self.panel:
                name = s["timing"]
                old = profiles[s["sign"], s["body"], name.replace("reverse_", "coupled_")]
                self.assertNotEqual(s["declaration"]["cell_id"], old["declaration"]["cell_id"])
                self.assertEqual(initial({}, s), initial({}, old))
                profile = deepcopy(old["declaration"]["profile"])
                if name in signals.REVERSALS:
                    profile["phases"][0]["pose"] = [0.9 if name == "reverse_front" else -0.9]*8
                self.assertEqual(s["declaration"]["profile"], profile)

    def test_initial_reconstruction(self):
        with patch.object(study.original.righting, "ground_clearance", return_value=-.06):
            for s in self.panel:
                q = initial({}, s)
                with patch.object(other, "potential_energy") as check:
                    other.initial({}, s, q)
                    check.assert_called_once_with({}, s["sign"], q, q[7:])

    def test_guards(self):
        self.assertEqual([(s["start"], s["decisions"]) for s in self.route[:2]], [("upright", 18), ("upper", 18)])
        self.assertEqual([s["declaration"]["profile"] for s in self.route[:2]],
                         [s["declaration"]["profile"] for s in base.schedule(True)[:2]])

    def test_role_binding(self):
        for key, x in (("timing", "front"), ("start", "leverage_reverse_front"), ("sign", True), ("decisions", 18)):
            role = dict(self.panel[12], **{key: x})
            with self.assertRaises(ValueError):
                initial({}, role)
            with self.assertRaises(ValueError):
                other.initial({}, role, [0.]*15)

    def test_design_pin(self):
        with patch.object(study, "DESIGN_SHA", "0"*64), self.assertRaises(ValueError):
            study.schedule(True)

    def test_changed_labels(self):
        changed = deepcopy(self.panel)
        changed[12]["declaration"]["profile"]["phases"][0]["pose"] = [.825]*4 + [-.825]*4
        with patch.object(study, "labels", return_value=changed), self.assertRaises(ValueError):
            study.schedule(False)

    def test_plan(self):
        p = json.loads(study.PLAN.read_bytes())
        permit.validate_design(p)
        for key, bad in (("worlds", 48), ("route_worlds", 26), ("anchors", ["neutral"]), ("reader_parts", 2),
                         ("serial_pilot_required", False), ("gates", p["gates"][:-1]), ("release_authority", True)):
            with self.assertRaises(ValueError):
                permit.validate_design(dict(p, **{key: bad}))

    def test_ownership(self):
        for route, n in ((True, 34), (False, 64)):
            name = "sdk2-drive-reversal-" + ("route-" if route else "") + "v2"
            self.assertIs(permit.select(name), study)
            claim = dict(attempt_id=name, route=route, world_limit=n)
            slots = [history.assigned(i, n, claim) for i in range(4)]
            self.assertEqual(sorted(sum(slots, [])), list(range(n)))
            for bad in (dict(claim, route=not route), dict(claim, attempt_id=name.replace("reversal", "leverage"))):
                with self.assertRaises(ValueError):
                    history.assigned(0, n, bad)

    def test_pilot(self):
        self.assertTrue(study.coverage(*self.pilot())["complete"])

    def test_missing_repeat(self):
        rows, details, clocks, pairs = self.pilot()
        with self.assertRaises(ValueError):
            study.coverage(rows, details, clocks, pairs[:-1])

    def test_changed_repeat(self):
        args = self.pilot()
        args[2][-1]["opening"]["velocity"][0] += 1.e-6
        with self.assertRaises(ValueError):
            study.coverage(*args)

    def test_feedback(self):
        rows, details, clocks, pairs = self.pilot()
        for s in self.route:
            if s["timing"] == "reverse_rear":
                details[s["declaration"]["cell_id"]]["first"].clear()
        with self.assertRaises(ValueError):
            study.coverage(rows, details, clocks, pairs)

    def test_no_pilot_delivery(self):
        args = self.pilot()
        for row in args[2]:
            row["opening"]["velocity"] = [0.]*8
        with self.assertRaisesRegex(ValueError, "Unexercised reversal"):
            study.coverage(*args)

    def test_delivery(self):
        first = dict(step=1, ctrl=[1.]*8, before_qpos=[0.]*15)
        control = dict(outer_step=0, skill="active", command=dict(native_targets=[1.]*8))

        def try_read(values):
            with patch.object(study.Path, "open", side_effect=[io.BytesIO(json.dumps(v).encode()) for v in values]):
                return study.delivered(study.HERE)

        self.assertEqual(try_read((first, control)), opening("reverse_front"))
        for bad in (dict(first, step=2), dict(first, ctrl=[0.]*8)):
            with self.assertRaises(ValueError):
                try_read((bad, control))

    def test_signed_both_legs(self):
        for front in (False, True):
            test = "reverse_front" if front else "reverse_rear"
            base_name = test.replace("reverse", "coupled")
            for q, good in (([0., 1., 0., 1.], True), ([1., 1., 0., 0.], False), ([1., -1., 1., 0.], False)):
                arm, hold = opening(test), opening(base_name)
                arm["velocity"] = [0.]*4 + q if front else [-x for x in q] + [0.]*4
                result = signals.delivery(test, {test: arm, base_name: hold})
                self.assertEqual(result, read.displacement(front, arm, hold))
                self.assertIs(result["delivered"], good)

    def test_changed_initial(self):
        self.samples[12]["opening"]["initial"][7] = .01
        for fn in (signals.decide, read.verdict):
            with self.assertRaises(ValueError):
                fn(self.rows, self.samples, self.cases, reversal=True)

    def test_bad_targets(self):
        for broken in ([0.]*7, [True]*8, [float("nan")]*8):
            self.samples[8]["opening"]["velocity"] = broken
            for fn in (signals.decide, read.verdict):
                with self.assertRaises(ValueError):
                    fn(self.rows, self.samples, self.cases, reversal=True)

    def test_no_delivery(self):
        for entry in self.samples:
            entry["opening"]["velocity"] = [0.]*8
        for a in self.grade().values():
            self.assertEqual(a["pairs"], [])
            self.assertTrue(all(c["moved"] and c["load"] and not c["delivered"] for c in a["cases"]))

    def test_full_screen(self):
        arms = self.grade()
        self.assertEqual(set(arms), {"reverse_front", "reverse_rear"})
        for a in arms.values():
            self.assertTrue(a["priority"])
            self.assertEqual(a["pairs"], [0, 1, 3, 6])
            self.assertTrue(all(len(c["delta"]) == 7 for c in a["cases"]))

    def test_preparation_alone_wins(self):
        self.change("coupled_front", pitch=15.1)
        a = self.grade()["reverse_front"]
        self.assertEqual(a["pairs"], [])
        self.assertFalse(a["priority"])
        self.assertTrue(a["cases"][0]["load"])

    def test_rear_boundary(self):
        self.change("reverse_rear", -1, pitch=-13.000000005)
        a = self.grade()["reverse_rear"]
        self.assertFalse(a["priority"])
        self.assertEqual(sum(c["boundary"] for c in a["cases"]), 4)

    def test_two_bodies(self):
        self.change("both", 1, [0, 3], pitch=12.)
        self.assertTrue(self.grade()["reverse_front"]["priority"])
        self.change("both", -1, [6], pitch=14.)
        self.assertFalse(self.grade()["reverse_front"]["priority"])

    def test_competing_arm(self):
        self.change("reverse_rear", pitch=12.)
        self.assertEqual(self.grade()["reverse_front"]["pairs"], [])

    def test_absolute_turn(self):
        for name in study.PLACEMENTS:
            self.change(name, pitch=4.99 if name == "reverse_front" else -8.)
        self.assertEqual(self.grade()["reverse_front"]["pairs"], [])

    def test_wrong_first(self):
        self.change("reverse_front", first=dict(step=25, parts=["front", "torso"]))
        a = self.grade()["reverse_front"]
        self.assertFalse(a["priority"])
        self.assertTrue(all(c["moved"] for c in a["cases"]))

    def test_no_impulse(self):
        zero = dict.fromkeys(signals.GROUPS, 0.)
        self.change("both", total=0., impulse=zero, share=zero, first=None)
        self.assertFalse(self.grade()["reverse_rear"]["priority"])

    def test_joint_and_convergence_veto(self):
        for field in ("crossings", "nonconvergence"):
            self.rows[-1][field] = 1
            self.assertFalse(any(x["priority"] for x in self.grade().values()))
            self.rows[-1][field] = 0

    def test_loss_to_predecessor(self):
        self.rows[8].update(eligible=True, terminal=300, longest=300)
        a = self.grade()["reverse_front"]
        self.assertFalse(a["priority"])
        self.assertEqual(a["stand_losses"], [[0, 1]])

    def test_paired_loss(self):
        self.rows[0]["peak"] += 5.
        self.assertTrue(self.grade()["reverse_rear"]["priority"])
        self.rows[1]["peak"] += 5.
        self.assertEqual(self.grade()["reverse_rear"]["lost_peaks"], [0])
        self.assertFalse(self.grade()["reverse_rear"]["priority"])

    def test_old_count(self):
        for fn in (signals.decide, read.verdict):
            with self.assertRaises(ValueError):
                fn(self.rows[:48], self.samples[:48], self.cases[:48], reversal=True)

    def test_no_combined_identity(self):
        for fn in (signals.decide, read.verdict):
            for options in (dict(leverage=True, reversal=True), dict(leverage=True), dict(reversal=1)):
                with self.assertRaises(ValueError):
                    fn(self.rows, self.samples, self.cases, **options)

    def test_exchanged_clocks(self):
        self.samples[8], self.samples[12] = self.samples[12], self.samples[8]
        for fn in (signals.decide, read.verdict):
            with self.assertRaises(ValueError):
                fn(self.rows, self.samples, self.cases, reversal=True)


class ReversalHistory(unittest.TestCase):
    """Exercise the history entry point that the original pilot missed."""

    @classmethod
    def setUpClass(cls):
        cls.starts = study.schedule(True)[2:] + study.schedule(False)

    def reset(self, spec, pose):
        # Only stop at the first stream read. A missing reset dispatch must fail here.
        import check_creature_point_history as history_reader
        from pathlib import Path

        names = [f"part_{k}_geom" for k in range(10)]
        feet = [dict(body_id=f"part_{k}") for k in (3, 5, 7, 9)]
        skeleton = dict(contact_sites=feet, joints=[dict(upper_limit_rad=1.5) for _ in range(8)])
        creature = dict(compiled=dict(morphology=dict(morphology_spec=skeleton)), spec=dict(geom_names=names))
        details = dict(initial=history_reader.body_hash(pose), model="m", sha256="s", control_sha256="c")
        with patch.object(history_reader, "load", side_effect=[creature, dict(initial=pose)]), \
                patch.object(history_reader, "digest", side_effect=["m", "s", "c"]), \
                patch.object(Path, "open", side_effect=EOFError):
            history_reader.scan(Path("fixture"), details, spec)

    def pose(self, spec):
        with patch.object(study.original.righting, "ground_clearance", return_value=-.06):
            return initial({}, spec)

    def test_dispatch_every_preparation(self):
        self.assertEqual(len(self.starts), 96)
        for spec in self.starts:
            pose = self.pose(spec)
            with patch.object(other, "potential_energy") as check, self.assertRaises(EOFError):
                self.reset(spec, pose)
            check.assert_called_once()
            self.assertEqual(check.call_args.args[1:], (spec["sign"], pose, pose[7:]))

    def test_refuse_wrong_angle_before_reading_history(self):
        def validate(body, sign, q, prescribed):
            if q[7:] != prescribed:
                raise ValueError("Incorrect opening")

        for spec in self.starts:
            for joint in range(8):
                pose = self.pose(spec)
                pose[joint+7] += .0001
                with patch.object(other, "potential_energy", side_effect=validate), \
                        self.assertRaisesRegex(ValueError, "Incorrect opening"):
                    self.reset(spec, pose)

    def test_refuse_bad_label_even_at_zero_angles(self):
        spec = self.starts[0]
        pose = self.pose(spec)
        self.assertEqual(pose[7:], [0.]*8)
        for patch_fields in (dict(timing="both"), dict(start="reversal_other"), dict(sign=True),
                             dict(decisions=18), dict(declaration=dict(cell_id="not_a_reversal"))):
            with self.assertRaises(ValueError):
                self.reset(dict(spec, **patch_fields), pose)

    def test_guards_keep_their_own_predicates(self):
        for spec in study.schedule(True)[:2]:
            import math
            angle = 0. if spec["start"] == "upright" else spec["sign"]*(math.pi-.05)
            joint = 0. if spec["start"] == "upright" else 1.5*.98
            q = [0., 0., .35, math.cos(angle/2), math.sin(angle/2), 0., 0., joint] + [0.]*7
            with patch.object(other, "initial", side_effect=AssertionError), self.assertRaises(EOFError):
                self.reset(spec, q)
            q[9] = .001
            with self.assertRaises(ValueError):
                self.reset(spec, q)

    def test_reject_predecessor_ids(self):
        for role in ("sdk2-drive-reversal-route-v1", "sdk2-drive-reversal-v1"):
            with self.assertRaises(ValueError):
                permit.select(role)
            self.assertNotIn(role, history.SPLIT_ROLES)

    def test_refuse_mixed_declarations(self):
        plan = json.loads(study.PLAN.read_bytes())
        for fault in (dict(id="sdk2-drive-reversal-v1"), dict(route="sdk2-drive-reversal-route-v1"),
                      dict(schema_version="locolemotion_reversal_pitch_v1")):
            with self.assertRaises(ValueError):
                permit.validate_design(dict(plan, **fault))
