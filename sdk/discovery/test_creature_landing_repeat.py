"""Fresh start, slot coverage and strict repeat controls without solver work."""

from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

from creature_batch import bridge
import creature_pitch_landing as earlier
import creature_landing_repeat as trial
import creature_native as native
import check_creature_landing_repeat as other
import check_creature_tuck_motion as motor
from check_creature_pitch_landing import Replay
from test_creature_pitch_landing import sensed_input, change_last, panel as template
from test_creature_tuck_motion import input_for


def panel(role="main"):
    return template(role, other.slots, trial.SEED, "confirm")


def select(rows, rank=0):
    return next(r for r in rows if r["code"] == trial.SELECTED[rank])


def refs(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)
        cls.all = [native.declaration(trial.HERE/trial.file(r)) for r in trial.ROLES]
        cls.pilot, cls.main = cls.all[:2]

    def test_design(self):
        spec = trial.design()
        self.assertEqual(spec["selection_order"], list(other.PICKS))
        self.assertEqual(spec["prior_pass"], list(other.PREVIOUS))
        self.assertEqual([d["tuck_role"] for d in self.all], ["route", "main"])

    def test_screen(self):
        args = trial.design()["antecedents"][1:3]
        panel, events = [json.loads((trial.ROOT/f["path"]).read_bytes()) for f in args]
        trial.predecessor(panel, events)
        panel["decision"]["top_three"].reverse()
        with self.assertRaises(ValueError):
            trial.predecessor(panel, events)

    def test_reordered_screen(self):
        args = trial.design()["antecedents"][1:3]
        panel, events = [json.loads((trial.ROOT/f["path"]).read_bytes()) for f in args]
        panel["decision"]["ranking"].reverse()
        with self.assertRaises(ValueError):
            trial.predecessor(panel, events)

    def test_both_schedules(self):
        for c in self.all:
            role = c["tuck_role"]
            self.assertEqual(trial.assignments(role), other.slots(role))
            other.crosscheck(c, refs(c))
            self.assertEqual(len(c["cells"]), len(trial.assignments(role)))

    def test_repetitions(self):
        cells = trial.assignments("main")
        for p in range(4, 8):
            window = [k for pose, _, k in cells if pose == p]
            self.assertEqual(len(window), 32)
            for i in range(0, 32, 8):
                self.assertEqual(Counter(window[i:i+8]), Counter((*trial.BASE, None, *trial.SELECTED)))
                self.assertEqual(window[i:i+4].count(None), 1)
                self.assertEqual(window[i+4:i+8].count(None), 1)

    def test_slot_balance(self):
        for p in range(4, 8):
            for arm in (*trial.BASE[1:], *trial.SELECTED):
                slots = [s for pose, s, k in trial.assignments("main") if pose == p and k == arm]
                self.assertEqual(sorted(s%4 for s in slots), [0, 1, 2, 3])
                self.assertEqual([s//8 for s in slots], [0, 1, 2, 3])
                self.assertEqual(sum(s%8 >= 4 for s in slots), 2)

    def test_previous_incompatible(self):
        with self.assertRaises(ValueError):
            trial.checked(earlier.declaration_for("route", 4, 0, None))
        with self.assertRaises(ValueError):
            earlier.checked(self.pilot["cells"][0])

    def test_duplicate_readers(self):
        with self.assertRaises(ValueError):
            motor.retained_review(confirmation=True, landing=True)

    def test_reject_missing_row(self):
        c = deepcopy(self.main)
        c["cells"].pop()
        with self.assertRaises(ValueError):
            other.crosscheck(c, refs(self.main))

    def test_preflight(self):
        for c, n in ((self.pilot, 32), (self.all[-1], 128)):
            report = native.preflight(c, self.path)
            self.assertEqual([g["cell_indices"] for g in report["batches"]], [list(range(i, i+4)) for i in range(0, n, 4)])
            self.assertEqual((report["world_build_count"], report["solver_steps"]), (0, 0))

    def test_old_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, self.main["cells"][1], earlier.SEED)

    def test_no_mixed_programs(self):
        c = deepcopy(self.main)
        c["cells"][1]["profile"]["half_period_steps"] = 24
        with self.assertRaises(ValueError):
            other.crosscheck(c, refs(self.main))
        with self.assertRaises(ValueError):
            trial.checked(c["cells"][1])

    def test_no_short_drill(self):
        with self.assertRaises(ValueError):
            trial.Record(self.pilot["cells"][0], 0, trial).finish()

    def test_planning(self):
        for item in self.main["cells"][:32]:
            unit = trial.Cell(self.core, item, trial.SEED)
            try:
                case, code = trial.checked(item), item["code"]
                start, _ = trial.reset(unit.creature, case)
                check = Replay(case, code) if code not in other.CONTROLS else None
                last = [0.]*8
                for t in range(51):
                    q = list(start)
                    if t in (11, 20):
                        q[3:7] = [.8, .6, 0., 0.]
                    message, sensor = sensed_input(unit, q, t)
                    out = unit.plan(message)
                    self.assertEqual(unit.step_index, t)
                    self.assertEqual(unit.previous, last)
                    self.assertEqual(unit.latch, 11 if check and t > 11 else None)
                    if t in (0, 11, 12, 20):
                        self.assertTrue(motor.strict(out, unit.plan(message)))
                    proposal = unit.candidate
                    if check:
                        proposal = check.changed(dict(out, native_observation=sensor), q, t, last, unit.creature)
                        self.assertEqual(out["resolution"]["landing"]["latch"], 11 if t >= 11 else None)
                    else:
                        self.assertNotIn("landing", out["resolution"])
                    last, _ = motor.independent_motor(out, q, proposal, t, last, unit.creature)
                    unit.commit(out)
                if check:
                    self.assertTrue(all(q["command"] >= 11 for q in check.differences))
                    with self.assertRaises(ValueError):
                        check.summary()
            finally:
                unit.close()

def bad_plan(key, value):
    def reject(self):
        v = trial.declaration("main")
        v[key] = value
        with self.assertRaises(ValueError):
            trial.validate(v)
    return reject


for field, invalid in dict(outer_steps=48, seed=earlier.SEED, study=earlier.STUDY, tuck_role="route", decision={},
                           capture_mode="compact", timestep_s=.001, internal_steps_per_outer=4, maximum_worlds_per_batch=8,
                           post_worker={}, compact_capture={}, righting_spec={}, admission={}, tuck_reactions={},
                           loaded_reactions={}, mode="route_ghost", campaign_id="creature_end_pitch_main_v1").items():
    setattr(Inputs, "test_reject_"+field, bad_plan(field, invalid))


def bad_cell(key, value):
    def reject(self):
        v = dict(self.main["cells"][1])
        v[key] = value
        with self.assertRaises(ValueError):
            trial.checked(v)
    return reject


for k, v in dict(cell_id="pitch_main_0_001", role="route", pose=True, slot=False, code=999,
                 profile={}, descriptor={}, motor_effectiveness=[.75]*8).items():
    setattr(Inputs, "test_cell_"+k, bad_cell(k, v))


class Decisions(unittest.TestCase):
    def decide(self, panels):
        report = trial.assess(panels)
        self.assertTrue(motor.strict(report, other.independent_assessment(panels)))
        self.assertFalse(report["physical_acceptance_authority"] or report["qualification_authority"])
        return report

    def test_route(self):
        c = trial.coverage_metrics(panel("route"), True)
        self.assertEqual((c["worlds"], c["brakes"], c["variants"], c["delivered"]), (32, 4, 16, 16))
        self.assertEqual((c["commands"], c["steps"]), (8448, 42240))

    def test_main(self):
        c = trial.coverage_metrics(panel(), False)
        self.assertEqual((c["worlds"], c["brakes"], c["variants"], c["delivered"]), (128, 32, 48, 48))
        self.assertEqual((c["commands"], c["steps"]), (33792, 168960))

    def test_no_new_promotion(self):
        result = self.decide(panel())
        self.assertEqual(result["repeats"], list(trial.SELECTED))
        self.assertEqual(result["confirmed"], list(trial.SCREENED))

    def test_missing_arm(self):
        rows = panel()
        with self.assertRaises(ValueError):
            trial.assess(rows[:-1])
        with self.assertRaises(ValueError):
            other.independent_assessment(rows[:-1])

    def test_swapped_slots(self):
        rows = panel()
        rows[4], rows[7] = rows[7], rows[4]
        for score in (trial.assess, other.independent_assessment):
            with self.assertRaises(ValueError):
                score(rows)

    def test_early_zero(self):
        rows = panel()
        select(rows)["prefix"]["minimum"] = 0.
        self.assertEqual(self.decide(rows)["results"][0]["local"], 15)

    def test_late_exact(self):
        rows = panel()
        select(rows, 1)["minimum"] = .00001
        self.assertEqual(self.decide(rows)["results"][1]["local"], 15)

    def test_late_strict(self):
        rows = panel()
        select(rows, 2)["minimum"] = .000010001
        self.assertEqual(self.decide(rows)["results"][2]["local"], 16)

    def test_smaller_floor(self):
        rows = panel()
        change_last(select(rows), .125)
        r = self.decide(rows)
        self.assertEqual(r["results"][0]["local"], 16)
        self.assertEqual(r["results"][0]["finish"], 15)
        self.assertEqual(r["repeats"], list(trial.SELECTED[1:]))

    def test_stronger_early_endpoint(self):
        rows = panel()
        q = select(rows)
        q["prefix"]["final_gain"] = q["duration"]["at_240"] = .25
        result = self.decide(rows)
        self.assertNotIn(trial.SELECTED[0], result["repeats"])
        self.assertEqual(result["results"][0]["finish"], 15)

    def test_brake_tie(self):
        rows = panel()
        brake = next(v for v in rows if v["code"] is None)
        brake["prefix"]["minimum"] = brake["minimum"] = brake["prefix"]["final_gain"] = .125
        brake["duration"]["at_240"] = .125
        change_last(brake, .125)
        self.assertEqual(self.decide(rows)["repeats"], [])

    def test_vetoed_control_counts(self):
        rows = panel()
        strong = next(v for v in rows if v["code"] == 141)
        change_last(strong, .25)
        strong.update(admissible=False, vetoes=["safe_no_actuation"])
        self.assertEqual([r["finish"] for r in self.decide(rows)["results"]], [12]*3)

    def test_veto_after_prefix(self):
        rows = panel()
        q = select(rows)
        q.update(admissible=False, vetoes=["joint"])
        q["duration"]["closest"][0] = -.0001
        report = self.decide(rows)["results"][0]
        self.assertEqual((report["delivered"], report["admissible"], report["finish"]), (16, 15, 15))

    def test_late_or_missing(self):
        rows = panel()
        q = select(rows)
        q["landing"]["first"]["command"] = 48
        q["landing"]["delivered"] = False
        q.update(admissible=False, vetoes=["late_or_missing_switch"])
        report = self.decide(rows)["results"][0]
        self.assertEqual((report["delivered"], report["local"], report["finish"]), (15, 15, 15))


def bad_route(index, key, value):
    def reject(self):
        pilot = panel("route")
        pilot[index][key] = value
        with self.assertRaises(ValueError):
            trial.coverage_metrics(pilot, True)
    return reject


for key, value in dict(admissible=False, seed=12, slot=1, code=123, pose=5, target_contact=False,
                       pitch_degrees=20, first_command_change=99, minimum_step=120, landing={}).items():
    setattr(Decisions, "test_pilot_"+key, bad_route(0, key, value))


def bad_delivery(key, value):
    def reject(self):
        pilot = panel("route")
        pilot[4]["landing"][key] = value
        with self.assertRaises(ValueError):
            trial.coverage_metrics(pilot, True)
    return reject


for key, value in dict(opening=222, level=.16, latch=48, first=None, count=264, delivered=False).items():
    setattr(Decisions, "test_pilot_delivery_"+key, bad_delivery(key, value))


class CoverageDispatch(unittest.TestCase):
    """Exercise the owner entrypoint and preserve the refusal of the first pilot."""

    def test_same_dispatch_for_both_roles(self):
        from creature_comparison import lane
        for role in trial.ROLES:
            self.assertIs(lane(trial.declaration(role)), trial)
            self.assertIs(trial.coverage, earlier.coverage)

    def test_runner_reads_the_actual_coverage_field(self):
        from unittest.mock import patch
        from creature_comparison import verify_route
        c = native.declaration(trial.HERE / trial.ROUTE)
        audit = dict(ok=True)
        result = trial.coverage_metrics(panel("route"), True)
        with patch("creature_tuck_outcomes.inspect_role", return_value=dict(coverage=result)) as reader:
            self.assertIs(verify_route(trial.HERE, dict(contract=c, audit=audit)), result)
            reader.assert_called_once_with(trial.HERE, c, audit)

    def test_no_main_as_route(self):
        from creature_comparison import verify_route
        with self.assertRaises(ValueError):
            verify_route(trial.HERE, dict(contract=trial.declaration("main"), audit={}))

    def test_incomplete_native_audit_stops_at_dispatch(self):
        from creature_comparison import verify_route
        c = native.declaration(trial.HERE / trial.ROUTE)
        with self.assertRaises(ValueError):
            verify_route(trial.HERE, dict(contract=c, audit={"ok": False}))

    def test_retired_pilot_cannot_be_declared_again(self):
        from creature_comparison import lane
        old = json.loads((trial.HERE / "creature_landing_repeat_route_v1.json").read_bytes())
        with self.assertRaises(ValueError):
            lane(old)
        with self.assertRaises(ValueError):
            trial.validate(dict(trial.declaration("route"), campaign_id=old["campaign_id"]))

    def test_late_failure_cannot_supply_a_main_prerequisite(self):
        from creature_comparison import ready
        c = native.declaration(trial.HERE / trial.ROUTE)
        late = dict(contract=c, source_commit="commit", source_status=[], bindings={}, ok=False)
        with self.assertRaises(ValueError):
            ready(late, "commit", {}, c, {})
