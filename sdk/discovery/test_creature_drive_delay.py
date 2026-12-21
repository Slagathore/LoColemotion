"""Frozen exposed examples, safety vetoes and replay controls, without physics."""

from copy import deepcopy
import math
import unittest

import creature_drive_delay as d
import creature_drive_history as replay
import creature_drive_permit as permit
import creature_drive_readback as second
import creature_point_native as worker
import run_creature_drive_delay as owner
from creature_point_history import encode


def row(spec, peak=12.0):
    return dict(
        cell=spec["declaration"]["cell_id"],
        sign=spec["sign"],
        body=spec["body"],
        label=spec["label"],
        program=spec["program"],
        decisions=spec["decisions"],
        steps=5 * spec["decisions"],
        terminal=0,
        longest=0,
        crossings=0,
        nonconvergence=0,
        positive_j=0.1,
        peak=peak,
        finish=1.0,
        eligible=False,
    )


def contrast(index=0, sign=1):
    return dict(
        index=index,
        sign=sign,
        original=dict(windup=1, drive=461, catch=841),
        delayed=dict(windup=1, drive=521, catch=841),
        first_difference=dict(command=461, pose=461, force=461, speed=461, contacts=462, prepared=462),
        delivered=True,
        observations=[
            dict(peak_angle=12.0, retained=False, samples_above=9, assigned_impulse_nms=0.1) for _ in range(2)
        ],
    )


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot = d.schedule(True)
        cls.main = d.schedule(False)

    def test_design_identity(self):
        self.assertEqual(d.design()["ledger_scope"]["question_class"], "finite decision")
        self.assertEqual(
            [(p["body"], p["phase"]) for p in d.panel()],
            [(0, "drive"), (1, "drive"), (1, "drive"), (3, "drive")] + [(6, "drive")] * 3 + [(6, "catch")],
        )

    def test_pilot(self):
        self.assertEqual([s["decisions"] for s in self.pilot], [18] * 7 + [480] * 6)
        self.assertEqual([s["sign"] for s in self.pilot if s["repeat"]], [1, -1])
        self.assertEqual(permit.total(True), (13, 3006, 15030))

    def test_main(self):
        self.assertEqual(permit.total(False), (72, 34560, 172800))
        self.assertEqual(
            [s["index"] for s in self.main if s["timing"] == "original" and s["sign"] > 0], list(range(8))
        )
        self.assertEqual(sum(s["timing"] == "anchor" for s in self.main), 40)

    def test_predecessor_roles(self):
        for flag, specs in [(True, self.pilot), (False, self.main)]:
            self.assertEqual(encode(specs), encode(list(second.source_roles(flag))))

    def test_one_factor(self):
        for k in range(8):
            for sign in d.SIGNS:
                arms = [r for r in self.main if r["index"] == k and r["sign"] == sign]
                self.assertEqual([r["timing"] for r in arms], list(d.TIMINGS)[:: 1 - 2 * (k % 2)])
                old, new = sorted(arms, key=lambda v: v["timing"] == "delayed")
                self.assertEqual(old["program"], new["precursor"])
                self.assertNotEqual(old["program"], new["program"])
                ref = deepcopy(old["declaration"])
                ref["cell_id"] = new["declaration"]["cell_id"]
                for i, inc in enumerate([12, -12]):
                    for name in ["minimum_hold_steps", "maximum_hold_steps"]:
                        ref["profile"]["phases"][i][name] += inc
                self.assertEqual(encode(ref), encode(new["declaration"]))

    def test_near_limit(self):
        s = self.pilot[6]
        self.assertEqual((s["start"], s["sign"], s["timing"]), ("upper", -1, "delayed"))

    def test_unknown_schedule(self):
        with self.assertRaises(ValueError):
            d.schedule(1)

    def test_reject_repeat_in_main(self):
        with self.assertRaises(ValueError):
            d.example(d.original.records(), 1, 1, "delayed", 0, d.original.NOMINAL, repeat=True)

    def test_only_declared_owners(self):
        self.assertIs(worker.authority("sdk2-drive-delay-v1"), permit)
        self.assertIs(worker.authority("sdk2-drive-delay-route-v1"), permit)
        self.assertIsNot(worker.authority("sdk2-drive-delay-v1-b"), permit)

    def test_refuse_one_missing_report(self):
        with self.assertRaises(ValueError):
            d.validate_report(self.main, [row(x) for x in self.main[:-1]])

    def test_refuse_counterfeit_cell(self):
        grades = [row(x) for x in self.pilot]
        grades[-1]["cell"] = grades[0]["cell"]
        with self.assertRaises(ValueError):
            d.validate_report(self.pilot, grades)


class Window(unittest.TestCase):
    def setUp(self):
        self.a = [d.LIMIT] * 2400
        self.s = [1] * 2400
        c = contrast()
        self.clocks = c["original"], c["delayed"]
        self.change = c["first_difference"]

    def test_includes_final_sample(self):
        self.a[519] = math.nextafter(d.LIMIT, 0.0)
        stats = d.events(self.a, self.s, 461)
        self.assertEqual((stats["first"], stats["returned"], stats["samples_above"]), (1, 520, 59))
        self.assertFalse(stats["retained"])

    def test_limit_inclusive(self):
        self.a[520] = 0.0
        self.assertTrue(d.events(self.a, self.s, 461)["retained"])

    def test_interrupted_then_restored(self):
        self.s[470] = -1
        self.assertFalse(d.events(self.a, self.s, 461)["retained"])

    def test_assigned_side(self):
        self.assertIsNone(d.events(self.a, [-1] * 2400, 461)["first"])
        self.assertFalse(d.events(self.a, [0] * 2400, 461)["retained"])

    def test_unequal_clock(self):
        with self.assertRaises(ValueError):
            d.events(self.a[:-1], self.s, 461)

    def test_inverted_direction(self):
        for side in [-1, 1]:
            t = (math.pi - 0.05) * side * 0.5
            angle, sign = d.tilt([0, 0, 0, math.cos(t), math.sin(t), 0, 0], side)
            self.assertAlmostEqual(angle, math.degrees(0.05))
            self.assertEqual(sign, 1)

    def test_nonfinite_rotation(self):
        with self.assertRaises(ValueError):
            d.tilt([0, 0, 0, math.nan, 0, 0, 0], 1)

    def test_delay_tolerance(self):
        for diff in (50, 55, 60, 65, 70):
            self.clocks[1]["drive"] = 461 + diff
            self.assertEqual(d.delivery(*self.clocks, self.change), 55 <= diff <= 65)

    def test_catch_moves(self):
        self.clocks[1]["catch"] += 15
        self.assertFalse(d.delivery(*self.clocks, self.change))

    def test_missing_phase_or_action(self):
        self.assertFalse(d.delivery(*self.clocks, {}))
        del self.clocks[0]["drive"]
        self.assertFalse(d.delivery(*self.clocks, self.change))

    def test_changed_prepared_input(self):
        self.assertFalse(d.delivery(*self.clocks, dict(self.change, prepared=461)))

    def test_earlier_contact(self):
        self.assertFalse(d.delivery(*self.clocks, dict(self.change, contacts=460)))

    def test_interpolated_action(self):
        self.assertFalse(d.delivery(*self.clocks, dict(command=462)))

    def test_deadline_tie(self):
        self.assertFalse(d.delivery(*self.clocks, dict(command=521)))
        self.clocks[1]["drive"] = 526
        self.assertTrue(d.delivery(*self.clocks, dict(command=521)))

    def test_signed_contact_moment(self):
        for geom, s in [([0, 3], 1), ([3, 0], -1)]:
            v = dict(
                center_of_mass=[0, 0, 1],
                contacts=[dict(geom=geom, position_m=[0, 2, 0], frame=[0, 0, 1, 0, 1, 0, 1, 0, 0])],
                reactions=[dict(wrench=[s * 4, s * 3, 0, 0, 0, s * 2])],
            )
            self.assertEqual(d.support(v), ([3], 13))
            self.assertEqual(d.support(v), second.reaction(v))

    def test_reject_nonfloor(self):
        with self.assertRaises(ValueError):
            d.support(dict(center_of_mass=[1, 1, 1], contacts=[dict(geom=[1, 2])], reactions=[{}]))


class Decision(unittest.TestCase):
    def setUp(self):
        self.specs = d.schedule(False)
        self.worker = d.execute(False, row)
        self.values = [contrast(i, side) for i in range(8) for side in (-1, 1)]

    def retain(self, indices=(0, 1), arm=1):
        for t in self.values:
            if t["index"] in indices:
                t["observations"][arm].update(retained=True, samples_above=60)

    def change(self, index, arm, sign=1, **fields):
        for spec, grade in zip(self.specs, self.worker["reports"], strict=True):
            if spec["index"] == index and spec["timing"] == arm and spec["sign"] == sign:
                grade.update(fields)
                if "peak" in fields:
                    self.values[2 * index + int(sign == 1)]["observations"][d.TIMINGS.index(arm)][
                        "peak_angle"
                    ] = fields["peak"]
                return
        raise AssertionError("Missing arm")

    def grade(self):
        value = d.outcome(self.worker, self.values)
        refs, groups = {}, {}
        for spec, grade in zip(self.specs, self.worker["reports"], strict=True):
            if spec["timing"] == "anchor":
                refs.setdefault((spec["body"], spec["label"]), []).append(grade)
            else:
                groups.setdefault((spec["index"], spec["timing"]), []).append(grade)
        self.assertEqual(encode(value), encode(second.decide(d.panel(), groups, refs, self.values)))
        return value

    def test_priority_only(self):
        self.retain()
        result = self.grade()
        self.assertTrue(result["timing_priority"])
        self.assertEqual(result["gains"], [0, 1])
        self.assertFalse(
            result["release_authority"]
            or result["training_data_authority"]
            or result["physical_acceptance_authority"]
        )
        self.assertEqual(result["requires_confirmation"], dict(original=[], delayed=[]))

    def test_no_gain_counts_unchanged(self):
        self.retain()
        self.retain(arm=0)
        self.assertEqual(self.grade()["gains"], [])

    def test_distinct_bodies(self):
        self.retain((1, 2))
        self.assertFalse(self.grade()["timing_priority"])

    def test_specificity_cannot_create_priority(self):
        self.retain((0, 7))
        self.assertEqual(self.grade()["gains"], [0])

    def test_loss_veto(self):
        self.retain()
        self.retain((2,), 0)
        v = self.grade()
        self.assertEqual(v["losses"], [2])
        self.assertFalse(v["timing_priority"])

    def test_nondelivery_veto(self):
        self.retain()
        self.values[5]["delayed"]["drive"] += 15
        self.values[5]["delivered"] = False
        self.assertFalse(self.grade()["timing_priority"])

    def test_nondelivery_cannot_be_relabelled(self):
        self.values[5]["delayed"]["drive"] += 15
        with self.assertRaises(ValueError):
            self.grade()

    def test_one_unsafe_control(self):
        self.retain()
        self.worker["reports"][2]["crossings"] = 1
        self.assertFalse(self.grade()["preserved"])

    def test_specificity_nonconvergence(self):
        self.retain()
        self.change(7, "original", nonconvergence=1)
        self.assertFalse(self.grade()["timing_priority"])

    def test_fresh_eligibility_loss(self):
        self.retain()
        self.change(0, "original", terminal=300, longest=300, eligible=True)
        self.assertFalse(self.grade()["preserved"])

    def test_prior_peak_lead(self):
        self.retain()
        for side in (-1, 1):
            self.change(5, "original", side, peak=17.0)
        v = self.grade()
        self.assertEqual(v["requires_confirmation"]["original"], [5])
        self.assertFalse(v["timing_priority"])

    def test_one_sign_lead_fails(self):
        self.change(2, "delayed", 1, peak=17.0)
        self.assertFalse(self.grade()["requires_confirmation"]["delayed"])

    def test_both_terminal_starts_need_confirmation(self):
        for side in (-1, 1):
            self.change(0, "delayed", side, terminal=300, longest=320, eligible=True)
        self.assertEqual(self.grade()["requires_confirmation"]["delayed"], [0])

    def test_refuse_counterfeit_badge(self):
        self.change(2, "delayed", eligible=True)
        with self.assertRaises(ValueError):
            self.grade()

    def test_duplicated_contrast(self):
        self.values[-1] = self.values[0]
        with self.assertRaises(ValueError):
            self.grade()


class Readers(unittest.TestCase):
    def setUp(self):
        self.claim = dict(attempt_id="sdk2-drive-delay-route-v1", source_commit="old", world_limit=13, route=True)
        self.specs = d.schedule(True)
        self.items = [dict(spec=x, grade=row(x), details=dict(index=n)) for n, x in enumerate(self.specs)]
        self.packets = [replay.make_packet(k, self.specs, self.claim, self.items[k::2]) for k in range(2)]

    def reject(self):
        with self.assertRaises(ValueError):
            replay.ordered(self.packets, self.specs, self.claim)

    def test_original_order(self):
        self.assertEqual(replay.ordered(self.packets, self.specs, self.claim), self.items)

    def test_slot_swap(self):
        self.packets.reverse()
        self.reject()

    def test_missing_packet(self):
        self.packets.pop()
        self.reject()

    def test_wrong_claim(self):
        self.claim["source_commit"] = "new"
        self.reject()

    def test_missing_replay(self):
        self.packets[0] = replay.make_packet(0, self.specs, self.claim, self.items[2::2])
        self.reject()

    def test_replaced_episode(self):
        items = self.items[::2]
        items[0] = items[-1]
        self.packets[0] = replay.make_packet(0, self.specs, self.claim, items)
        self.reject()

    def test_counterfeit_hash(self):
        self.packets[0]["digest"] = "0" * 64
        self.reject()

    def test_nonzero_world(self):
        self.packets[1]["worlds"] = 1
        self.reject()

    def test_nested_unsafe(self):
        self.packets[1]["steps"] = 5
        self.reject()

    def test_wrong_role(self):
        with self.assertRaises(ValueError):
            replay.indices(True, 13)

    def test_expired_deadline(self):
        with self.assertRaises(ValueError):
            owner.remaining(0)


if __name__ == "__main__":
    unittest.main()
