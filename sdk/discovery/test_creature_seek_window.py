"""Gate the duration extension, mixed batches and held-out authority boundaries."""

from copy import deepcopy
import math
import unittest
from unittest.mock import patch

import creature_comparison as comparison
import creature_native as native
import creature_seek_window as w


def histories():
    data = {}
    for role in w.ROLES[1:]:
        rows = data[role] = []
        for b in range(3):
            for s, (angle, _, _) in enumerate(w.starts(role)):
                pose, rate = w.parameters(role, angle)
                for arm in range(5):
                    n = 520 if arm == 4 else 360
                    event = arm == 4 and b < 2
                    point = dict(step=n, error=.05 if event else .05001)
                    approach = dict(samples=n, first_five=n if event else None,
                                    longest=5 if event else 0, tail=5 if event else 0,
                                    closest=point, at_hit=point if event else None)
                    effects = {}
                    for other in range(arm):
                        edge = 361 if arm == 4 and other == 1 else 1
                        effects[str(other)] = dict(ctrl=edge, state=edge, command=edge)
                    rows.append(dict(
                        candidate_index=arm, condition_index=0, body_index=b, start_index=s,
                        decisions=1440, steps=7200, reactions=7200, roll_rad=angle, pose=pose,
                        roll_rate_rad_s=rate, release=72 if arm in (2, 3) else None,
                        brake_steps=12 if arm == 3 else 0, seek_release=n // 5 if arm in (1, 4) else None,
                        eligible=False, terminal=299, violations=0, early=dict(complete_clean=False, crossing=None),
                        approach=approach, divergences=effects,
                    ))
    return data


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.data = histories()
        self.group = self.data["reference_inward"]
        self.long = self.group[4]
        self.events = self.long["divergences"]
        self.hit = self.long["approach"]

    def reject(self):
        with self.assertRaises(ValueError):
            w.grade(self.data)

    def test_complete(self):
        score = w.grade(self.data)
        self.assertTrue(score["priority"])
        self.assertEqual(score["counts"], [0, 0, 0, 0, 8])
        self.assertEqual(score["denominator"], 60)
        self.assertEqual(len(score["records"]), 4)

    def test_no_authority(self):
        score = w.grade(self.data)
        for name in ("training_data_authority", "physical_acceptance_authority", "release_authority",
                     "recovery_established"):
            self.assertIs(score[name], False)

    def test_missing_role(self):
        self.data.pop("reference_outward")
        self.reject()

    def test_unscheduled_role(self):
        self.data["route"] = self.group
        self.reject()

    def test_missing_start(self):
        self.group.pop()
        self.reject()

    def test_duplicate_start(self):
        self.group[8] = self.group[3]
        self.reject()

    def test_mixed_rate(self):
        self.long["roll_rate_rad_s"] *= -1
        self.reject()

    def test_wrong_pose(self):
        self.long["pose"] = [0.] * 8
        self.reject()

    def test_short_duration(self):
        self.long["steps"] -= 1
        self.reject()

    def test_invalid_reactions(self):
        self.long["reactions"] += 1
        self.reject()

    def test_illegal_delay(self):
        self.group[3]["brake_steps"] = 11
        self.reject()

    def test_false_eligibility(self):
        self.long["eligible"] = True
        self.reject()

    def test_missing_counterpart(self):
        self.events.pop("3")
        self.reject()

    def test_invented_field(self):
        self.events["1"]["unknown"] = 1
        self.reject()

    def test_impossible_clock(self):
        self.events["1"]["ctrl"] = True
        self.reject()

    def test_missing_command_change(self):
        self.events["1"].pop("command")
        self.assertFalse(w.grade(self.data)["priority"])

    def test_missing_velocity_change(self):
        self.events["2"] = {}
        self.assertFalse(w.grade(self.data)["priority"])

    def test_commands_before_boundary(self):
        self.events["1"]["command"] = 360
        self.assertFalse(w.grade(self.data)["priority"])

    def test_actuation_late(self):
        self.events["1"]["ctrl"] = 362
        self.assertFalse(w.grade(self.data)["priority"])

    def test_all_prefix_changes_veto(self):
        for field in ("motor", "state", "incoming", "foot_load", "contact"):
            edge = dict(self.events["1"])
            self.events["1"][field] = 360
            self.assertFalse(w.grade(self.data)["priority"])
            self.events["1"] = edge

    def test_earlier_spread_response(self):
        self.events["2"].update(ctrl=3, command=3, state=2)
        self.assertFalse(w.grade(self.data)["priority"])

    def test_unchanged_goal(self):
        self.long["seek_release"] = 72
        self.long["approach"] = deepcopy(self.group[1]["approach"])
        self.assertFalse(w.grade(self.data)["priority"])

    def test_original_released_early(self):
        self.group[1]["seek_release"] = 71
        q = self.group[1]["approach"]
        q.update(samples=355, closest=dict(step=355, error=.1))
        self.assertFalse(w.grade(self.data)["priority"])

    def test_bad_short_deadline(self):
        self.group[1]["seek_release"] = 104
        self.reject()

    def test_extra_solve(self):
        self.hit["samples"] += 1
        self.reject()

    def test_just_outside_tolerance(self):
        self.hit["at_hit"]["error"] = math.nextafter(.05, 1.)
        self.reject()

    def test_impossible_longest(self):
        self.hit["longest"] = 6
        self.reject()

    def test_one_short(self):
        self.hit.update(longest=4, first_five=None, at_hit=None, tail=4)
        self.assertFalse(w.grade(self.data)["priority"])

    def test_already_won(self):
        for values in self.data.values():
            for i in (0, 5):
                q = deepcopy(self.hit)
                q.update(samples=360, first_five=360)
                q["at_hit"]["step"] = 360
                values[i]["approach"] = q
        self.assertFalse(w.grade(self.data)["priority"])

    def test_lost_complete_body(self):
        for values in self.data.values():
            for i in (21, 26):
                q = deepcopy(self.hit)
                q.update(samples=360, first_five=360)
                q["at_hit"]["step"] = 360
                values[i]["approach"] = q
        self.assertEqual(w.grade(self.data)["records"][1]["body_changes"], [1, 1, -1])
        self.assertFalse(w.grade(self.data)["priority"])

    def test_terminal_loss(self):
        self.group[3].update(eligible=True, terminal=300)
        self.assertFalse(w.grade(self.data)["priority"])

    def test_crossing_in_failed_body(self):
        self.group[-1].update(violations=1)
        self.group[-1]["early"]["crossing"] = 7091
        self.assertFalse(w.grade(self.data)["priority"])

    def test_nan_best(self):
        self.hit["closest"]["error"] = math.nan
        self.reject()

    def test_awarded_before_dwell(self):
        self.hit["first_five"] = self.hit["at_hit"]["step"] = 4
        self.reject()

    def test_mixed_clock(self):
        self.hit["first_five"] = 519
        self.reject()

    def test_bad_layout(self):
        for size in (None, 0, 5, 8, 9, 12, 24, 29, 31, 30.):
            with self.assertRaises(ValueError):
                w.layout(size)

    def test_unknown_role(self):
        for role in ("prepared_inward", "prepared_outward", "main", ""):
            with self.assertRaises(ValueError):
                w.file(role)
            with self.assertRaises(ValueError):
                w.starts(role)

    def test_unprepared_route(self):
        for angle, _, inward in w.starts("route"):
            pos, rate = w.parameters("route", angle)
            self.assertEqual(rate, -.25)
            self.assertEqual(inward, angle > 0)
            self.assertEqual(pos, w.prior.parameters("reference_inward", angle)[0])
            self.assertNotEqual(pos, w.prior.goal(angle))

    def test_unlisted_angles(self):
        for a in (0., math.pi / 2, -2.1):
            with self.assertRaises(ValueError):
                w.parameters("route", a)

    def test_initial_side_and_deadline(self):
        for arm, cap in w.Cell.deadlines.items():
            for step, phase in ((0, "rock"), (12, "upright_stance"), (cap - 1, "rock"), (cap, "rock")):
                view = object.__new__(w.Cell)
                view.candidate = dict(w.prior.approach_profile(), id=arm, half_period_steps=cap)
                view.previous = [0.] * 8
                view.step_index = step
                view.approach_side = "pose_a" if step else None
                obs = dict(state=dict(base_pose_world=dict(orientation_xyzw=dict(x=.8, y=0., z=0., w=.6))))
                before = deepcopy(view.__dict__)
                res = dict(phase=phase, ordered_commands=[dict(target_position_rad=0.) for _ in range(8)])
                with patch.object(w.righting.RightingController, "plan", return_value=dict(
                        resolution=res, native_targets=[0.] * 8)):
                    row = view.plan(obs)
                self.assertEqual(view.__dict__, before)
                view.commit(row)
                self.assertEqual(view.neutral, phase == "upright_stance" or step >= cap)
                self.assertEqual(view.approach_side, "pose_a")

    def test_no_reentry(self):
        view = object.__new__(w.Cell)
        view.candidate = dict(w.prior.approach_profile(), id=w.EXTENDED, half_period_steps=104)
        view.approach_side, view.step_index, view.neutral = "pose_b", 74, True
        for side, flag in (("pose_a", True), ("pose_b", False), ("pose_b", 1)):
            with self.assertRaises(ValueError):
                view.commit(dict(resolution=dict(approach_side=side, approach_neutral=flag)))

    def test_incomplete_ghost(self):
        with self.assertRaises(ValueError):
            w.coverage(None, dict(loaded_role="route", mode="route_ghost"), dict(ok=False))


class WindowIntegration(unittest.TestCase):
    def setUp(self):
        self.pilot = w.pool.read(w.HERE / w.ROUTE)
        self.full = native.declaration(w.HERE / w.ROUTE)

    def test_declarations(self):
        for role, size in zip(w.ROLES, (10, 30, 30), strict=True):
            doc = w.pool.read(w.HERE / w.file(role))
            w.validate(doc)
            expanded = native.declaration(w.HERE / w.file(role))
            self.assertEqual(len(expanded["cells"]), size)
            self.assertIs(comparison.lane(expanded), w)
            self.assertEqual(native.controller_types(expanded), (w.Batch, w.Cell))
            self.assertTrue(w.prior.spread.contact.enabled(expanded))

    def test_groups(self):
        for role in w.ROLES:
            expanded = native.declaration(w.HERE / w.file(role))
            cells = expanded["cells"]
            bindings = [dict(cell_id=v["cell_id"], body_shape_sha256=str(i // 10))
                        for i, v in enumerate(cells)]
            groups = native.partition(expanded, bindings)
            self.assertEqual([g["cell_indices"] for g in groups], w.layout(len(cells)))
            self.assertEqual(sorted(k for g in groups for k in g["cell_indices"]), list(range(len(cells))))
            for g in groups:
                part = native.batch_contract(expanded, g["cell_indices"])
                self.assertTrue(w.validates_capture(part))

    def test_alias(self):
        metadata = self.full["righting_metadata"]
        with self.assertRaises(ValueError):
            w.batches({"shared": list(range(30))}, metadata)
        metadata[3]["start_index"] = 1
        with self.assertRaises(ValueError):
            w.batches({"a": list(range(10))}, metadata)

    def test_bad_batches(self):
        for ids in ([0, 1, 2, 3], [0, 1, 4], [3, 9], [1, 2, 4, 0], [3, 8, 7]):
            with self.assertRaises(ValueError):
                w.validates_capture(native.batch_contract(self.full, ids))

    def test_no_wide_batch(self):
        self.pilot["maximum_worlds_per_batch"] = 5
        with self.assertRaises(ValueError):
            comparison.validate(self.pilot, w.HERE / w.ROUTE)

    def test_mandatory_pilot(self):
        self.assertFalse(comparison.requires_route(self.pilot))
        for role in w.ROLES[1:]:
            self.assertTrue(comparison.requires_route(w.declaration(role)))

    def test_schedule_drift(self):
        for key, value in (("seed", 1061411), ("outer_steps", 105), ("loaded_role", "reference_inward"),
                           ("readback", {}), ("capture_mode", "compact")):
            with self.assertRaises(ValueError):
                w.validate(dict(self.pilot, **{key: value}))

    def test_profile_drift(self):
        self.pilot["righting_spec"]["profiles"][4]["half_period_steps"] = 72
        with self.assertRaises(ValueError):
            w.validate(self.pilot)

    def test_refuse_mislabeled_owner(self):
        with self.assertRaises(ValueError):
            comparison.validate(self.pilot, w.HERE / w.file("reference_inward"))

    def test_only_duration_changes(self):
        q = self.pilot["righting_spec"]["profiles"]
        self.assertEqual(dict(q[1], id=w.EXTENDED, half_period_steps=104), q[4])
        self.assertEqual(q[:4], w.prior.declaration("route")["righting_spec"]["profiles"])
