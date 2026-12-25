"""No-world positive and refusal controls for the position-balanced repeats."""

from collections import Counter
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import unittest

from creature_batch import bridge
import creature_comparison as lane
import creature_contact_reactions as reactions
import creature_native as native
import creature_tuck_motion as prior
import creature_tuck_repeat as trial
import creature_tuck_outcomes as history
import check_creature_tuck_motion as motor
import check_creature_tuck_repeat as other
from test_creature_tuck_motion import input_for


def issue(role):
    return native.declaration(trial.HERE/trial.file(role))


def expected_bindings(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot = issue("route")
        cls.main = issue("main")
        cls.frozen = json.loads((trial.HERE/"creature_tuck_motion_result_v1.json").read_bytes())
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)

    def test_ranking(self):
        self.assertEqual(trial.selected(self.frozen), [141, 135, 222])

    def test_old_score(self):
        altered = deepcopy(self.frozen)
        altered["decision"]["ranking"][0]["worst_margin"] += .00001
        with self.assertRaises(ValueError):
            trial.selected(altered)

    def test_old_nomination(self):
        altered = deepcopy(self.frozen)
        altered["decision"]["repeat"][0] = 0
        with self.assertRaises(ValueError):
            trial.selected(altered)

    def test_counterbalance(self):
        counts = Counter((p, code, s%4) for p, s, code in trial.assignments("main"))
        self.assertEqual(counts, {(p, code, slot): 1 for p in range(4)
                                  for code in (None, 141, 135, 222) for slot in range(4)})

    def test_expected_clocks(self):
        self.assertEqual([prior.program(c, 0)["half_period_steps"] for c in trial.ORDER[1:]], [18, 18, 18])
        self.assertEqual([c["code"] for c in self.pilot["cells"]], [None, 141, 135, 222]*4)

    def test_two_schedules(self):
        for c in (self.pilot, self.main):
            order = trial.assignments(c["tuck_role"])
            self.assertEqual(order, list(other.slots(c["tuck_role"])))
            motor.crosscheck_schedule(c, expected_bindings(c))

    def test_stale_role(self):
        with self.assertRaises(ValueError):
            trial.file("front_near")
        with self.assertRaises(ValueError):
            list(other.slots("rear_near"))

    def test_bindings(self):
        sources = set(trial.dependencies())
        self.assertTrue(all(path.is_file() for path in sources))
        for c in (self.pilot, self.main):
            self.assertIn(trial.HERE/trial.file(c["tuck_role"]), sources)
            self.assertEqual(len(native.gates(c)), 30)
            self.assertEqual(sum(n for _, _, n in native.gates(c)), 518+68)
            self.assertTrue(reactions.enabled(c))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))
        self.assertTrue(lane.requires_route(self.main))
        self.assertFalse(lane.requires_route(self.pilot))

    def test_file_mapping(self):
        for key in trial.ROLES:
            path = trial.HERE/trial.file(key)
            self.assertTrue(motor.strict(trial.declaration(key), json.loads(path.read_bytes())))

    def test_wrong_file(self):
        with self.assertRaises(ValueError):
            lane.validate(trial.declaration("route"), trial.HERE/trial.file("main"))

    def test_pilot_traffic(self):
        self.assertTrue(self.pilot["readback"]["reference_check"])
        self.assertFalse(self.main["readback"]["reference_check"])
        self.assertEqual(trial.ROUTE, trial.file("route"))

    def test_old_family_rejected(self):
        with self.assertRaises(ValueError):
            reactions.enabled(dict(self.pilot, study=prior.STUDY))

    def test_removed_family_rejected(self):
        bad = dict(self.main)
        del bad["study"]
        with self.assertRaises(ValueError):
            lane.lane(bad)
        with self.assertRaises(ValueError):
            reactions.enabled(bad)

    def test_injected_population(self):
        with self.assertRaises(ValueError):
            trial.expand(deepcopy(self.main))

    def test_wrong_compiled_cell(self):
        refs = expected_bindings(self.main)
        refs[45]["cell_id"] = refs[46]["cell_id"]
        with self.assertRaises(ValueError):
            other.crosscheck(self.main, refs)

    def test_profile_mutation(self):
        d = deepcopy(self.main)
        d["cells"][6]["profile"]["pose_a"][1] = .45
        with self.assertRaises(ValueError):
            other.crosscheck(d, expected_bindings(self.main))

    def test_full_preflight(self):
        for c, count in [(self.pilot, 16), (self.main, 64)]:
            report = native.preflight(c, self.path)
            self.assertEqual((report["world_build_count"], report["solver_steps"]), (0, 0))
            self.assertEqual([item["cell_indices"] for item in report["batches"]],
                             [list(range(i, i+4)) for i in range(0, count, 4)])

    def test_profiles_match_source(self):
        for cell in self.main["cells"]:
            case = trial.checked(cell)
            profile = prior.program(cell["code"], case["limb"])
            self.assertTrue(prior.same(profile, cell["profile"]))

    def test_wrong_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, self.main["cells"][2], prior.SEED)

    def test_motor_and_observations(self):
        for cell in self.pilot["cells"]:
            unit = trial.Cell(self.core, cell, trial.SEED)
            log = history.History(cell, cell["slot"], trial)
            try:
                q, v = prior.impact.reset(unit.creature, trial.checked(cell))
                self.assertTrue(all(vel == 0. for vel in v))
                last = [0.]*8
                for step in range(48):
                    out = unit.step(input_for(unit, q, step))
                    last, _ = motor.independent_motor(out, q, unit.candidate, step, last, unit.creature)
                    self.assertEqual(last, out["native_targets"])
                self.assertEqual(log.seed, 1062543)
                self.assertEqual(log.bound, unit.binding)
            finally:
                unit.close()

    def test_same_freeze(self):
        data = dict(source_commit="a", source_status=[], ok=True, synthetic=False, physical_started=True,
                    source_runtime_unchanged=True, zero_world_gate_passed=True, audit=dict(ok=True),
                    bindings={"core": 9}, contract=dict(tuck_role="route", study=trial.STUDY))
        owners = {"route": ("fresh", "a"*64, data)}
        def receipt(role):
            return prior.prior_roles(role, owners, "a", {"core": 9}, roles=trial.ROLES, study=trial.STUDY)
        self.assertEqual(receipt("main")["route"]["owner"], "fresh")
        with self.assertRaises(ValueError):
            receipt("route")
        data["contract"]["study"] = prior.STUDY
        with self.assertRaises(ValueError):
            receipt("main")

    def test_closed_without_route(self):
        with self.assertRaises(ValueError):
            prior.prior_roles("main", {}, "a", {}, roles=trial.ROLES, study=trial.STUDY)

    def test_no_partial_read(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"main": ()}, "a", self.path, repeat=True)

    def test_pilot_cannot_be_scored(self):
        with self.assertRaises(ValueError):
            motor.review(None, {"route": ()}, "a", self.path, synthetic=True, repeat=True)


def change(key, value, cell):
    def refuse(self):
        if cell:
            working = deepcopy(self.main["cells"][5])
            working[key] = value
            with self.assertRaises(ValueError):
                trial.checked(working)
        else:
            working = trial.declaration("route")
            working[key] = value
            with self.assertRaises(ValueError):
                trial.validate(working)
    return refuse


for field, invalid in dict(seed=prior.SEED, study=prior.STUDY, mode="development_discovery", decision={},
                            capture_mode="compact_v1", batch_partition="single", outer_steps=49,
                            maximum_worlds_per_batch=3, readback={}, safety_controls=[], post_worker={},
                            tuck_reactions={}, minimum_free_storage_bytes=1, challenge_execution_authority=True).items():
    setattr(Inputs, "test_reject_"+field, change(field, invalid, False))
for field, invalid in dict(cell_id="old", role="route", pose=True, slot=False, code=141,
                            profile={}, descriptor={}, motor_effectiveness=[1]*7+[0]).items():
    setattr(Inputs, "test_reject_cell_"+field, change(field, invalid, True))


def samples():
    rows = []
    for pose, slot, code in other.slots("main"):
        expected = code is None and pose in (0, 2)
        first = dict(step=155, slots=[0 if pose == 0 else 6]) if expected else None
        rows.append(dict(pose=pose, slot=slot, cell_id="repeat_main_%d_%03d" % (pose, slot), seed=1062543,
                         code=code, gain_79=.09, gain_120=.08, final_gain=.1,
                         minimum=(.02 if code is None else .07)-.001*slot,
                         admissible=not expected, vetoes=["joint"] if expected else [], first_joint_veto=first))
    return rows


class Grade(unittest.TestCase):
    def result(self, rows):
        left, right = trial.assess(rows), other.independent_assessment(rows)
        self.assertTrue(motor.strict(left, right))
        return left

    def refused(self, rows):
        for judge in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                judge(rows)

    def test_all_success(self):
        result = self.result(samples())
        self.assertTrue(result["joint_pattern"])
        self.assertFalse(result["search_lead"] or result["automatic_adoption"])
        self.assertEqual(result["sustained_codes"], [141, 135, 222])
        self.assertEqual(len(result["ranges"]), 16)
        self.assertEqual([len(r["cells"]) for r in result["strokes"]], [16]*3)

    def test_strongest_raw_reference_including_veto(self):
        rows = samples()
        rows[7]["minimum"] = .08
        result = self.result(rows)
        self.assertEqual(result["strongest_raw_brake"][0], .08)
        self.assertFalse(any(x["repeated_margin"] for x in result["strokes"]))

    def test_less_loss_still_fails(self):
        rows = samples()
        for row in rows:
            row["minimum"] -= .4
        result = self.result(rows)
        self.assertTrue(all(x["repeated_margin"] for x in result["strokes"]))
        self.assertEqual(result["sustained_codes"], [])

    def test_one_miss(self):
        rows = samples()
        rows[62]["minimum"] = -.2
        result = self.result(rows)
        self.assertEqual(result["sustained_codes"], [135, 222])

    def test_equality_is_not_gain(self):
        rows = samples()
        for row in rows:
            if row["code"] is None:
                row["minimum"] = -.1
        rows[1]["minimum"] = .00001
        result = self.result(rows)
        self.assertTrue(result["strokes"][0]["repeated_margin"])
        self.assertEqual(result["sustained_codes"], [135, 222])

    def test_strict_margin(self):
        rows = samples()
        for row in rows:
            if row["code"] is None:
                row["minimum"] = .00001
        rows[1]["minimum"] = .00002
        result = self.result(rows)
        self.assertFalse(result["strokes"][0]["repeated_margin"])
        rows[1]["minimum"] = math.nextafter(.00002, 1.)
        self.assertTrue(self.result(rows)["strokes"][0]["sustained"])

    def test_single_active_crossing(self):
        rows = samples()
        rows[2].update(admissible=False, vetoes=["joint"], first_joint_veto=dict(step=14, slots=[3]))
        result = self.result(rows)
        self.assertFalse(result["joint_pattern"])
        self.assertEqual(result["sustained_codes"], [141, 222])
        self.assertEqual(result["strokes"][1]["admissible"], 15)

    def test_joint_pattern_separate(self):
        rows = samples()
        rows[0].update(admissible=True, vetoes=[], first_joint_veto=None)
        result = self.result(rows)
        self.assertFalse(result["joint_pattern"])
        self.assertEqual(result["sustained_codes"], [141, 135, 222])

    def test_multiple_initial_joints(self):
        rows = samples()
        rows[0]["first_joint_veto"]["slots"] = [0, 6]
        self.assertFalse(self.result(rows)["joint_pattern"])

    def test_wrong_hip(self):
        rows = samples()
        rows[32]["first_joint_veto"]["slots"] = [0]
        self.assertFalse(self.result(rows)["joint_pattern"])

    def test_side_crossing(self):
        rows = samples()
        rows[16].update(admissible=False, vetoes=["joint"], first_joint_veto=dict(step=99, slots=[0]))
        self.assertFalse(self.result(rows)["joint_pattern"])

    def test_other_veto(self):
        rows = samples()
        rows[3].update(admissible=False, vetoes=["initial_load"])
        result = self.result(rows)
        self.assertTrue(result["joint_pattern"])
        self.assertEqual(result["sustained_codes"], [141, 135])

    def test_nonfinite(self):
        rows = samples()
        rows[31]["gain_79"] = float("nan")
        self.refused(rows)

    def test_inconsistent_veto(self):
        rows = samples()
        rows[0]["admissible"] = True
        self.refused(rows)

    def test_crossing_hidden(self):
        rows = samples()
        rows[1]["first_joint_veto"] = dict(step=22, slots=[6])
        self.refused(rows)

    def test_inconsistent_floor(self):
        rows = samples()
        rows[1]["final_gain"] = -.7
        self.refused(rows)

    def test_short(self):
        self.refused(samples()[:-1])

    def test_duplicate(self):
        rows = samples()
        rows[9] = rows[1]
        self.refused(rows)

    def test_wrong_clock_seed(self):
        rows = samples()
        rows[0]["seed"] = prior.SEED
        self.refused(rows)

    def test_swapped_groups(self):
        rows = samples()
        self.refused(rows[16:]+rows[:16])

    def test_wrong_representation(self):
        rows = samples()
        rows[0]["pose"] = False
        self.refused(rows)

    def test_cover_every_brake(self):
        rows = samples()
        for row in rows:
            row.update(hip_contact=True, first_command_change=0 if row["code"] is not None else None)
        self.assertEqual(history.coverage(rows, False, repeat=True)["changed_active"], 48)
        rows[0]["first_command_change"] = 0
        with self.assertRaises(ValueError):
            history.coverage(rows, False, repeat=True)
