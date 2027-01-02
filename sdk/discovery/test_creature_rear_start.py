"""Prove the rear placements, schedule, refusals and standing counts with zero solver steps."""

from collections import Counter
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import check_creature_catch_motion as earlier_reader
import check_creature_catch_roster as earlier_roster
import check_creature_rear_start as independent
from check_creature_rear_start_fixture import groups, merge, PARTS, Subset
from check_creature_tuck_motion import crosscheck_schedule, first_impact
from creature_batch import bridge, compile_creature
from creature_capture import streams
import creature_catch_outcomes as earlier_outcomes
import creature_catch_roster as origin
import creature_comparison as comparison
from creature_cpu_impact import placed
import creature_front_response as earlier
import creature_native as native
import creature_pair_capture as split
import creature_rear_start as study
import creature_rear_start_score as score
from creature_tuck_outcomes import target
from run_creature_native import source_paths


REFUSED = (ValueError, RuntimeError, KeyError, AssertionError)


@lru_cache(maxsize=1)
def sources():
    return {k: json.loads((study.ROOT/p["path"]).read_bytes()) for k, p in study.design()["antecedents"].items()}


def history():
    return dict(deepcopy({k: v for k, v in sources().items() if k not in ("checkpoint", "result")}),
                checkpoint=dict(sources()["checkpoint"]), result=dict(sources()["result"]),
                pins=deepcopy(study.design()["antecedents"]))


@lru_cache(maxsize=1)
def body():
    core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
    return compile_creature(core, study.placement(7)["declaration"]["descriptor"], [1]*8)


def grid(role):
    c = dict(tuck_role=role, study=study.STUDY, batch_partition="body_shape", maximum_worlds_per_batch=4,
             naconmax_per_world=64)
    study.expand(c)
    return c


def refs(c):
    return [dict(study.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"]) for d in c["cells"]]


def capture():
    return dict(grid("route"), seed=study.SEED, timestep_s=1/600, internal_steps_per_outer=5, mode="route_ghost",
                campaign_id=Path(study.ROUTE).stem, outer_steps=1440, capture_mode="full", tuck_reactions=study.POLICY,
                readback=dict(mode="shared_snapshot", reference_check=True), maximum_trace_bytes_per_stream=2**28,
                maximum_worker_wall_seconds=10800, maximum_reader_wall_seconds=10800,
                minimum_free_storage_bytes=64*2**30)


def panel(role, stood=True):
    """Relabel published records with the same side, slot and program. Only the labels are new."""
    known = {(r["pose"], r["slot"]): r for r in sources()["result"]["observations"][role]}
    rows = []
    for pose, slot, code in study.assignments(role):
        row = deepcopy(known[7 if pose % 2 else 8, slot])
        for sample in (row["prefix"], row["followup"], row):
            sample.update(pose=pose, cell_id=f"rear_{role}_{pose}_{slot:03d}", pitch_degrees=study.PITCHES[pose])
        if code == 1131 and not stood:
            lose(row)
        rows.append(row)
    return rows


def lose(row):
    row["standing"]["windows"]["7200"]["supported"]["terminal"] = 12
    row["standing"]["stood"] = row["valid_stand"] = False


def veto(row, name):
    row["vetoes"].append(name)
    row["admissible"] = row["valid_stand"] = False


def late(row, latch=70, first=70):
    row["landing"].update(latch=latch, first=first, count=0 if first is None else 9, delivered=False)
    veto(row, "late_or_missing_switch")


MISSED = {"after_command_47": dict(), "never_reached_latch": dict(latch=None, first=None),
          "no_motor_change": dict(latch=30, first=None)}


def astray(row, touched=True):
    row["target_contact"] = False
    if not touched:
        row["first"] = None


class Motor:
    """Plan commands from one fixed state with the real controller. Nothing is simulated."""

    def __init__(self, pose, code, tilt=None):
        slot = next(s for (p, s), d in study.orders("route").items() if (p, d["code"]) == (pose, code))
        self.cell = study.declared("route", pose, slot, code)
        q, v = study.starting_state(body(), study.placement(pose))
        self.q, self.v = (np.asarray(a, np.float32).astype(float).tolist() for a in (q, v))
        if tilt is not None:
            self.q[3:7] = np.asarray([math.cos(tilt/2), math.sin(tilt/2), 0., 0.], np.float32).astype(float).tolist()
        self.actor = study.Cell(bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"])), self.cell, study.SEED)
        self.t = 0

    def command(self):
        w, x, y, z = np.asarray(self.q[3:7])/np.linalg.norm(self.q[3:7])
        torso = [1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y), 2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x),
                 2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]
        frames = [[1., 0, 0, 0, 1., 0, 0, 0, 1.], [float(k) for k in torso]]
        spec = body()["compiled"]["morphology"]["morphology_spec"]
        state = dict(semantic_step=self.t, sample_time_s=self.t*(1/120),
                     base_pose_world=dict(orientation_xyzw=bridge._quaternion_xyzw(bridge._canonical_rotation(frames[1])),
                                          position_m=dict(x=self.q[0], y=self.q[2], z=-self.q[1])),
                     base_twist_world=dict(angular_velocity_rad_s=dict(x=0., y=0., z=0.)),
                     ordered_contact_observations=[dict(contact_site_id=c["contact_site_id"], presence=False,
                                                        bears_support=False) for c in spec["contact_sites"]],
                     ordered_joint_observations=[dict(joint_id=k, position_rad=x, velocity_rad_s=0.) for k, x in
                                                 zip(body()["spec"]["ordered_joints"], self.q[7:], strict=True)])
        names = ("cell_id", "model_xml_sha256", "descriptor_sha256")
        row = self.actor.plan(dict(state=state, stability=None, kinematics=None,
                                   **{k: self.actor.binding[k] for k in names}))
        sent = deepcopy(dict(row, outer_step=self.t, cell=0,
                             native_observation=dict(qpos=self.q, qvel=self.v, xmat=frames)))
        self.actor.commit(row)
        self.t += 1
        return sent


def both(panels):
    a, b = score.assess(panels), independent.independent_assessment(panels)
    if not independent.strict(a, b):
        raise AssertionError("Standing counts disagree")
    return a


class Roster(TestCase):
    def test_denominators(self):
        names = []
        for role, n in study.SIZES.items():
            c = grid(role)
            self.assertEqual(len(c["cells"]), n)
            self.assertEqual(study.assignments(role), independent.expected(role))
            independent.crosscheck(c, refs(c))
            names.extend(r["cell_id"] for r in c["cells"])
        self.assertEqual(len(set(names)), 256)

    def test_unchanged_slots(self):
        rows = study.assignments("first")+study.assignments("second")
        for pose in study.POSES:
            self.assertEqual([s for p, s, k in sorted(rows, key=lambda r: r[1]) if p == pose and k == 1131],
                             [1, 3, 12, 14, 17, 19, 28, 30])

    def test_original_slots_match_last_comparison(self):
        for role in study.ROLES:
            before = {(p, s): k for p, s, k in origin.assignments(role)}
            for p, s, k in study.assignments(role):
                self.assertEqual(before[7 if p % 2 else 8, s], k)
                if p in study.ORIGINALS:
                    self.assertEqual(before[p, s], k)

    def test_half_is_independent_of_execution_order(self):
        for role, turn, first, second in (("route", 0, (4, 8), (0, 4)), ("second", 3, (28, 32), (24, 28))):
            rows = [r for r in study.assignments(role) if r[0] == 9 and r[1]//8 == turn]
            self.assertEqual([s for _, s, _ in rows], [*range(*first), *range(*second)])
        for turn in (1, 2):
            rows = [r for r in study.assignments("first" if turn == 1 else "second") if r[0] == 9 and r[1]//8 == turn]
            self.assertEqual(len(rows), 4)
            self.assertEqual({r[1]//4 % 2 for r in rows}, {turn % 2})

    def test_balance(self):
        rows = study.assignments("first")+study.assignments("second")
        for pose in study.POSES:
            codes = Counter(k for p, _, k in rows if p == pose)
            self.assertEqual(codes, {1131: 8, 3001: 4, 3002: 4, None: 2, 141: 2, 135: 2, 222: 2})
            for code in (1131, 3001, 3002):
                columns = Counter(s % 4 for p, s, k in rows if (p, k) == (pose, code))
                self.assertEqual(set(columns.values()), {2 if code == 1131 else 1})
                self.assertEqual(len(columns), 4)
        for left, right in ((8, 7), (10, 9), (12, 11), (14, 13)):
            self.assertEqual([r[1:] for r in rows if r[0] == left], [r[1:] for r in rows if r[0] == right])

    def test_reversed_turns(self):
        for role, turn, forward in (("first", 0, True), ("first", 1, False), ("second", 2, True), ("second", 3, False)):
            order = list(dict.fromkeys(p for p, s, _ in study.assignments(role) if s//8 == turn))
            self.assertEqual(order, list(study.POSES if forward else reversed(study.POSES)))

    def test_swapped_pair(self):
        for role in study.ROLES:
            c = grid(role)
            for i in range(0, 32, 4):
                bad = dict(c, cells=list(c["cells"]))
                bad["cells"][i:i+2] = bad["cells"][i:i+2][::-1]
                with self.assertRaises(ValueError):
                    independent.crosscheck(bad, refs(bad))

    def test_missing_twin(self):
        c = grid("first")
        twin = next(i for i, r in enumerate(c["cells"]) if r["code"] == 1131)
        for cells in (c["cells"][:twin]+c["cells"][twin+1:], [*c["cells"], c["cells"][twin]]):
            with self.assertRaises(ValueError):
                independent.crosscheck(dict(c, cells=cells), refs(dict(c, cells=cells)))

    def test_duplicate_slot_with_the_same_total(self):
        c = grid("first")
        twins = [i for i, r in enumerate(c["cells"]) if r["code"] == 1131 and r["pose"] == 9][:2]
        cells = list(c["cells"])
        cells[twins[1]] = cells[twins[0]]
        self.assertEqual(sum(r["code"] == 1131 for r in cells), 32)
        with self.assertRaises(ValueError):
            independent.crosscheck(dict(c, cells=cells), refs(dict(c, cells=cells)))

    def test_repeated_source_slot(self):
        rows = study.assignments("route")
        with patch.object(study, "assignments", return_value=[*rows[:-1], rows[0]]):
            with self.assertRaises(ValueError):
                study.orders.__wrapped__("route")

    def test_alias(self):
        for role in study.ROLES:
            c = grid(role)
            for r in c["cells"]:
                for bad in (dict(r, slot=r["slot"] ^ 1), dict(r, pose=r["pose"]+(1 if r["pose"] % 2 else -1)),
                            dict(r, pose=(r["pose"]-5) % 8+7), dict(r, code=True)):
                    with self.assertRaises(ValueError):
                        study.checked(bad)
            with self.assertRaises(ValueError):
                study.expand(c)

    def test_movements(self):
        for role in study.ROLES:
            for p, s, k in study.assignments(role):
                profile = study.declared(role, p, s, k)["profile"]
                self.assertEqual(profile, independent.movement(p, k))
                known = dict(origin.declared(role, 7 if p % 2 else 8, s, k)["profile"], id=profile["id"])
                self.assertEqual(profile, known)
        self.assertEqual(independent.movement(12, 1131)["id"], "land_12_1131")
        self.assertEqual(independent.movement(13, 3002)["id"], "catch_13_3002")


class Placement(TestCase):
    def test_registered_cases(self):
        self.assertEqual({p: c["pitch_degrees"] for p, c in study.cases().items()}, dict(independent.ANGLES))
        for p, case in study.cases().items():
            self.assertEqual(case, independent.placements()[p])
            self.assertEqual((case["limb"], case["sign"]), (3, -1) if p % 2 else (2, 1))
            self.assertEqual(study.registered(case), p)
            for change in (dict(pitch_degrees=75), dict(limb=5-case["limb"]), dict(sign=-case["sign"]), dict(tilt=0),
                           dict(end=1), dict(index=0)):
                with self.assertRaises(ValueError):
                    study.registered(dict(case, **change))

    def test_same_words_at_the_original_angle(self):
        for p in study.ORIGINALS:
            case = study.placement(p)
            self.assertEqual(study.lowest_point(body(), case, 80), placed(body(), case, 80))
            self.assertEqual(study.lowest_point(body(), case, 20), placed(body(), case, 20))
            self.assertEqual(study.starting_state(body(), case), origin.starting_state(body(), origin.placement(p)))

    def test_old_and_new_paths_stay_apart(self):
        for p in study.POSES[2:]:
            case = study.placement(p)
            with self.assertRaises(ValueError):
                origin.placement(p)
            with self.assertRaises(ValueError):
                origin.starting_state(body(), case)
            with self.assertRaises(ValueError):
                placed(body(), case, case["pitch_degrees"])
        for angle in (20, 75, 79, 81, 90, 77.):
            with self.assertRaises(ValueError):
                study.starting_state(body(), dict(study.placement(9), pitch_degrees=angle))

    def test_reset_model_binding(self):
        case = study.placement(9)
        for changed in (dict(body(), binding={}), dict(body(), recovery_compilation={}),
                        dict(body(), model_xml=body()["model_xml"]+" ")):
            with self.assertRaises(ValueError):
                study.lowest_point(changed, case, 77)

    def test_independent_resets(self):
        for p, case in study.cases().items():
            q, v = study.starting_state(body(), case)
            proof = independent.reset_evidence(body(), case, q, v)
            self.assertEqual(proof["geometry"], 8 if p % 2 else 6)
            self.assertAlmostEqual(proof["clearance"], .005, 12)
            self.assertGreater(proof["margin"], .02)
            self.assertGreater(proof["gap"], .08)

    def test_changed_resets(self):
        for p, case in study.cases().items():
            q, v = study.starting_state(body(), case)
            other = study.starting_state(body(), study.cases()[p+1 if p % 2 else p-1])[0]
            nearby = study.starting_state(body(), study.cases()[7 if p > 8 else 9])[0]
            tuck = q.copy()
            tuck[7+2*case["limb"]] = .6
            for bad in ([*q[:2], q[2]+1e-6, *q[3:]], [q[0], .01, *q[2:]], other, nearby, tuck):
                with self.assertRaises(REFUSED):
                    independent.reset_evidence(body(), case, bad, v)
            with self.assertRaises(REFUSED):
                independent.reset_evidence(body(), case, q, [1e-3, *v[1:]])
            with self.assertRaises(REFUSED):
                independent.reset_evidence(body(), dict(case, pitch_degrees=75), q, v)

    def test_reflection(self):
        for right, left in ((7, 8), (9, 10), (11, 12), (13, 14)):
            a, b = (study.starting_state(body(), study.placement(p))[0] for p in (right, left))
            self.assertEqual(a[:3], b[:3])
            for i, sign in zip((3, 4, 5, 6), (1, -1, 1, -1), strict=True):
                self.assertAlmostEqual(a[i], sign*b[i], 15)
            self.assertEqual((a[13], b[11]), (.67, .67))
            x, y = study.anchor(study.placement(right)), study.anchor(study.placement(left))
            self.assertEqual(x, (y[0], -y[1], y[2]))
        with self.assertRaises(ValueError):
            study.anchor(dict(study.placement(9), pitch_degrees=78))

    def test_arrays(self):
        c = grid("route")
        q, v = study.initial_arrays([body()]*64, c)
        self.assertEqual((q.shape, v.shape, str(q.dtype)), ((64, 15), (64, 14), "float32"))
        self.assertEqual(len({x.tobytes() for x in q}), 8)
        self.assertFalse(v.any())


class Capture(TestCase):
    def test_width(self):
        for role, n in study.SIZES.items():
            c = grid(role)
            parts = native.partition(c, refs(c))
            self.assertEqual([p["cell_indices"] for p in parts], [list(range(i, i+4)) for i in range(0, n, 4)])
            for part in parts:
                cells = native.batch_contract(c, part["cell_indices"])["cells"]
                self.assertEqual(len({(r["pose"], r["slot"]//4) for r in cells}), 1)

    def test_contamination(self):
        c = grid("second")
        for key in ("body_shape_sha256", "candidate_id", "cell_id"):
            bad = deepcopy(refs(c))
            bad[4][key] = "bad"
            with self.assertRaises(ValueError):
                native.partition(c, bad)

    def test_recording(self):
        c = capture()
        self.assertTrue(split.enabled(c))
        self.assertEqual(streams(c, True), [*split.STREAMS, "trace", "timing", "readback", "reactions"])
        with self.assertRaises(ValueError):
            streams(c, False)
        with self.assertRaises(ValueError):
            split.enabled(native.batch_contract(c, [0, 1, 2]))

    def test_capture_limits(self):
        c = capture()
        for key, value in (("seed", 1062571), ("maximum_worlds_per_batch", 2), ("tuck_reactions", {}), ("outer_steps", 264),
                           ("post_worker", {}), ("readback", {}), ("capture_mode", "compact_v1"),
                           ("maximum_trace_bytes_per_stream", 2**29), ("minimum_free_storage_bytes", 0),
                           ("maximum_worker_wall_seconds", 3600), ("maximum_reader_wall_seconds", 10800.),
                           ("campaign_id", "creature_front_response_route_v4"), ("admission", {})):
            with self.assertRaises(ValueError):
                split.enabled(dict(c, **{key: value}))

    def test_controller_seed(self):
        with self.assertRaises(ValueError):
            study.Cell(None, grid("second")["cells"][0], 1062571)

    def test_earlier_study_keeps_its_own_tables(self):
        self.assertIs(earlier_outcomes.Record.contact_anchor, origin.anchor)
        self.assertIs(study.Record.contact_anchor, study.anchor)
        self.assertEqual(earlier.Batch.Controller.check_cell, origin.checked)
        self.assertEqual(study.Batch.Controller.check_cell, study.checked)
        c = grid("first")
        with self.assertRaises(ValueError):
            earlier_roster.crosscheck(c, refs(c))
        old = dict(tuck_role="first", study=earlier.STUDY)
        earlier.expand(old)
        with self.assertRaises(ValueError):
            independent.crosscheck(old, [dict(origin.checked(d)["binding"], cell_id=d["cell_id"],
                                              candidate_id=d["profile"]["id"]) for d in old["cells"]])
        self.assertTrue(issubclass(independent.Reader, earlier_reader.Reader))

    def test_grades_use_the_new_pitch(self):
        c = grid("first")
        for p, case in study.cases().items():
            i = next(i for i, r in enumerate(c["cells"]) if (r["pose"], r["code"]) == (p, 1131))
            q, v = study.starting_state(body(), case)
            record = study.Record(c["cells"][i], i % 4, study, body())
            record.initial, record.gains = .25, [n/1000 for n in range(240)]
            a = record.measured(120)
            claimed = dict(first=None)
            reader = independent.Reader(c["cells"][i], i % 4, body(), (q, v), claimed)
            reader.initial, reader.angles = .25, [n/1000 for n in range(240)]
            b = reader.score(120, claimed)
            self.assertEqual((a["pitch_degrees"], a["vetoes"]), (study.PITCHES[p], ["initial_load", "unchanged"]))
            self.assertTrue(independent.strict(a, b))

    def test_wrong_reset_is_fatal_on_every_placement(self):
        for pose in study.POSES:
            motor = Motor(pose, 1131)
            sent = motor.command()

            def measured(cmd):
                study.Record(motor.cell, 0, study, body()).command(cmd)

            def rebuilt(cmd):
                independent.Reader(motor.cell, 0, body(), (motor.q, motor.v), {}).command(cmd)
            for read in (measured, rebuilt):
                read(deepcopy(sent))
            other = Motor(9 if pose != 9 else 7, 1131)
            shared = (lambda c: c.update(outer_step=1), lambda c: c["binding"].update(cell_id=other.cell["cell_id"]),
                      lambda c: c["native_targets"].__setitem__(3, c["native_targets"][3]+.01))
            reset = (lambda c: c["native_observation"].update(qpos=other.q),
                     lambda c: c["native_observation"].update(qvel=[*motor.v[:-1], 1.e-6]),
                     lambda c: c["request"]["state"].update(sample_time_s=.1))
            # The live stream validator owns the reset for the measured record. The reader checks it alone.
            for read, changes in ((measured, shared), (rebuilt, (*shared, *reset))):
                for change in changes:
                    bad = deepcopy(sent)
                    change(bad)
                    with self.assertRaises(REFUSED):
                        read(bad)

    def test_undelivered_switch_is_fatal_on_every_placement(self):
        for pose in study.POSES:
            for code in (1131, 3001):
                motor = Motor(pose, code, tilt=.7)
                reader = independent.ControlReader(motor.cell, independent.placements, independent.movement)
                while reader.first_switch is None:
                    self.assertLess(motor.t, 40)
                    before, sent = deepcopy(reader), motor.command()
                    reader.accept(deepcopy(sent), body())
                self.assertEqual(reader.latch, 0)
                opening = sent["resolution"]["landing"]["original"]

                def dropped(c):
                    c["native_targets"] = list(opening)
                    for entry, x in zip(c["resolution"]["ordered_commands"], opening, strict=True):
                        entry["canonical_velocity_rad_s"] = x
                for change in (dropped, lambda c: c["resolution"]["landing"].update(changed=[]),
                               lambda c: c["resolution"]["landing"].update(latch=None),
                               lambda c: c["resolution"]["landing"].update(latch=1),
                               lambda c: c["resolution"].update(observed_up_dot=.1),
                               lambda c: c.update(outer_step=c["outer_step"]+1)):
                    bad = deepcopy(sent)
                    change(bad)
                    with self.assertRaises(REFUSED):
                        deepcopy(before).accept(bad, body())

    def test_impact_arm_follows_the_pitch(self):
        for p, case in study.cases().items():
            q, _ = study.starting_state(body(), case)
            reaction = dict(center_of_mass=[0., .01, .2])
            points = [([.02, .03, 0.], 7.), ([.01, -.04, 0.], 2.)]
            a = target(case, 20, q, reaction, [8], points)
            b = first_impact(case, body(), 20, dict(before_qpos=q), reaction, [8], [x for x, _ in points],
                             [f for _, f in points])
            moment = (.02*7.-.05*2.)/9.
            expected = (-1 if p % 2 else 1)*math.cos(math.radians(study.PITCHES[p]))*moment
            self.assertAlmostEqual(a["signed_arm_m"], expected, 9)
            self.assertAlmostEqual(b["signed_arm_m"], expected, 9)

    def test_archive_subset(self):
        class Shelf:
            inventory = {f"native/batch_{i:03d}/trace.jsonl": i for i in range(6)}

            def document(self, name):
                return name
            lines = document
        part = Subset(Shelf(), [4, 2])
        self.assertEqual(part.inventory, {"native/batch_000/trace.jsonl": 4, "native/batch_001/trace.jsonl": 2})
        self.assertEqual(part.document("native/batch_001/cell_0/creature.json"), "native/batch_002/cell_0/creature.json")
        self.assertEqual(part.lines("native/batch_000/trace.jsonl"), "native/batch_004/trace.jsonl")
        for name in ("native/batch_002/trace.jsonl", "receipt.json", "native/batch_0001"):
            with self.assertRaises(ValueError):
                part.document(name)
        for chosen in ([], [1, 1]):
            with self.assertRaises(ValueError):
                Subset(Shelf(), chosen)
        old = dict(tuck_role="first")
        old["cells"] = [dict(pose=p) for p, _, _ in origin.assignments("first")]
        self.assertEqual(groups(old), [6, 7, 8, 9, 10, 11, 12, 13])


    def test_archive_parts(self):
        chosen = dict(route=[6, 7, 8, 9], first=[*range(6, 14)], second=[*range(6, 14)])
        reports = []
        for role, (i, n) in PARTS:
            part = chosen[role][i::n]
            reports.append(dict(identical=True, world_build_count=0, solver_steps=0,
                                owners={role: dict(owner=role, sha256="a", groups=part, starts=4*len(part))}))
        whole = merge(reports)
        self.assertEqual({k: v["groups"] for k, v in whole["owners"].items()}, chosen)
        self.assertEqual((whole["starts"], whole["commands"], whole["solves"]), (80, 1440*80, 7200*80))
        changed = deepcopy(reports)
        changed[3]["owners"]["first"]["sha256"] = "b"
        for bad in (reports[:-1], [*reports[:-1], reports[-2]], [dict(reports[0], identical=False), *reports[1:]], changed):
            with self.assertRaises(ValueError):
                merge(bad)


class Standing(TestCase):
    def panels(self, **kw):
        return {k: panel(k, **kw) for k in study.ROLES[1:]}

    def unchanged(self, panels, pose):
        return [r for rows in panels.values() for r in rows if (r["pose"], r["code"]) == (pose, 1131)]

    def test_every_start_stands(self):
        d = both(self.panels())
        self.assertEqual([(d[k]["starts"], d[k]["stood"], d[k]["held"]) for k in ("originals", "near", "wide")],
                         [(16, 16, True), (48, 48, True), (16, 16, True)])
        self.assertEqual(d["misses"], [])
        self.assertEqual([v["by_turn"] for v in d["by_pose"]], [[2, 2, 2, 2]]*8)

    def test_no_start_stands(self):
        d = both(self.panels(stood=False))
        self.assertEqual([(d[k]["stood"], d[k]["held"]) for k in ("originals", "near", "wide")], [(0, False)]*3)
        self.assertEqual(len(d["misses"]), 64)

    def test_wide_miss_keeps_near(self):
        for pose in (13, 14):
            p = self.panels()
            lose(self.unchanged(p, pose)[5])
            d = both(p)
            self.assertEqual((d["near"]["held"], d["wide"]["held"], d["wide"]["stood"]), (True, False, 15))
            self.assertEqual([m["pose"] for m in d["misses"]], [pose])

    def test_near_miss_keeps_wide(self):
        for pose in (9, 10, 11, 12):
            p = self.panels()
            lose(self.unchanged(p, pose)[0])
            d = both(p)
            self.assertEqual((d["originals"]["held"], d["near"]["held"], d["near"]["stood"]), (True, False, 47))
            self.assertEqual((d["wide"]["held"], d["wide"]["stood"]), (True, 16))

    def test_original_miss_defeats_near(self):
        for pose in (7, 8):
            p = self.panels()
            lose(self.unchanged(p, pose)[7])
            d = both(p)
            self.assertEqual((d["originals"]["held"], d["near"]["held"], d["wide"]["held"]), (False, False, True))

    def test_physical_misses_stay_in_the_count(self):
        p = self.panels()
        rows = self.unchanged(p, 11)
        late(rows[0])
        veto(rows[1], "initial_load")
        d = both(p)
        self.assertEqual([m["vetoes"] for m in d["misses"]], [["late_or_missing_switch"], ["initial_load"]])
        self.assertEqual([m["switch"] for m in d["misses"]], [dict(latch=70, first=70), dict(latch=43, first=43)])
        self.assertTrue(all(m["ending_held"] for m in d["misses"]))
        self.assertEqual((d["near"]["stood"], d["worlds"]), (46, 192))
        self.assertEqual(d["vetoes"].get("late_or_missing_switch"), 1)

    def test_invalid_records_never_count_as_misses(self):
        changes = (lambda r: r.update(valid_stand=False), lambda r: r["standing"].update(stood=False),
                   lambda r: r["landing"].update(delivered=False), lambda r: r.update(seed=1),
                   lambda r: r.update(pitch_degrees=80), lambda r: r.pop("landing"), lambda r: r.update(joint_limit_steps=4),
                   lambda r: r["prefix"].update(slot=0), lambda r: r.update(admissible=False))
        for change in changes:
            p = self.panels()
            change(self.unchanged(p, 9)[0])
            with self.assertRaises(REFUSED):
                score.assess(p)

    def test_impossible_clocks(self):
        def variant(field, value):
            return lambda r: r["response"].update({field: value})
        changes = [(1131, lambda r: r["landing"].update(first=-1)), (1131, lambda r: r["landing"].update(first=1440)),
                   (1131, lambda r: r["landing"].update(first=True)), (1131, lambda r: r["landing"].update(latch=None)),
                   (1131, lambda r: r["landing"].update(latch=44)), (1131, lambda r: r["landing"].update(count=0)),
                   (1131, lambda r: r["landing"].update(count=1440)), (1131, lambda r: r["landing"].update(latch=-1)),
                   (1131, lambda r: r["prefix"].update(first_command_change=-1)),
                   (1131, lambda r: r["prefix"].update(first_command_change=48)),
                   (None, lambda r: r["prefix"].update(first_command_change=0)),
                   (3001, lambda r: r["pairs"][1].update(effect_command=1)), (3002, variant("trigger", 1439)),
                   (3002, variant("trigger", -1)), (3001, variant("stop", 0)), (3001, variant("first", 2))]
        for code, change in changes:
            p = self.panels()
            row = next(r for r in p["first"] if r["code"] == code and r["pose"] == 9
                       and (code not in (3001, 3002) or r["response"]["count"]))
            change(row)
            for count in (score.coverage_metrics, independent.independently_count):
                with self.assertRaises(REFUSED):
                    count(p["first"], "first")

    def test_duplicates_and_gaps_in_the_count(self):
        full = self.panels()
        rows = full["first"]
        twins = [i for i, r in enumerate(rows) if (r["pose"], r["code"]) == (9, 1131)][:2]
        repeated = list(rows)
        repeated[twins[1]] = rows[twins[0]]
        for first in (repeated, rows[:-1], rows[::-1], [*rows, rows[0]]):
            p = dict(full, first=first)
            for count in (score.assess, independent.independent_assessment):
                with self.assertRaises(REFUSED):
                    count(p)
        for p in ({"first": full["first"]}, dict(second=full["second"], first=full["first"])):
            for count in (score.assess, independent.independent_assessment):
                with self.assertRaises(REFUSED):
                    count(p)

    def test_comparators_cannot_answer(self):
        p = self.panels(stood=False)
        d = both(p)
        self.assertGreater(d["valid_stands"], 0)
        self.assertFalse(d["near"]["held"])
        self.assertEqual(Counter(r["starts"] for r in d["comparators"]), {2: 32, 4: 16})
        self.assertFalse(any("gain" in k or "win" in k for k in d))


class Pilot(TestCase):
    def count(self, rows):
        a = score.coverage_metrics(rows, "route")
        if not independent.strict(a, independent.independently_count(rows, "route")):
            raise AssertionError("Pilot counts disagree")
        return a

    def test_ready(self):
        proof = self.count(panel("route"))
        study.ready(proof)
        for key in ("complete", "route", "ready", "role", "worlds", "commands", "steps", "brakes", "brakes_on_target",
                    "active", "changed_active", "variants", "delivered", "late_switches", "off_target_brakes",
                    "original_brakes_on_target", "original_switches", "original_delivered", "original_sides_exercised",
                    "placements"):
            with self.assertRaises(ValueError):
                study.ready(dict(proof, **{key: None}))
        for lie in (dict(late_switches=["rear_route_13_001"]), dict(off_target_brakes=["rear_route_9_007"]),
                    dict(delivered=31), dict(brakes_on_target=7),
                    dict(late_switches=["rear_route_8_001"], delivered=31),
                    dict(off_target_brakes=["rear_route_7_007"], brakes_on_target=7)):
            with self.assertRaises(ValueError):
                study.ready(dict(proof, **lie))

    def test_original_sides_judge_the_run(self):
        for pose in (7, 8):
            for code in (1131, 3001, 3002):
                for reason, clock in MISSED.items():
                    rows = panel("route")
                    late(next(r for r in rows if (r["pose"], r["code"]) == (pose, code)), **clock)
                    proof = self.count(rows)
                    self.assertEqual((proof["complete"], proof["ready"], len(proof["late_switches"])), (True, False, 1))
                    self.assertEqual([x["reason"] for x in proof["placements"][pose-7]["switches"] if x["reason"]], [reason])
                    with self.assertRaises(ValueError):
                        study.ready(proof)
            for touched, reason in ((True, "outside_target_bounds"), (False, "never_touched")):
                rows = panel("route")
                astray(next(r for r in rows if r["code"] is None and r["pose"] == pose), touched)
                proof = self.count(rows)
                self.assertEqual((proof["ready"], proof["original_brakes_on_target"]), (False, 1))
                self.assertEqual(proof["placements"][pose-7]["brakes"][0]["reason"], reason)
                with self.assertRaises(ValueError):
                    study.ready(proof)

    def test_new_placements_are_reported_and_never_refuse(self):
        for pose in range(9, 15):
            for (reason, clock), touched in zip(MISSED.items(), (True, False, True), strict=True):
                rows = panel("route")
                slow = [r for r in rows if r["pose"] == pose and r["code"] in (1131, 3001, 3002)]
                for r in slow:
                    late(r, **clock)
                brake = next(r for r in rows if r["code"] is None and r["pose"] == pose)
                astray(brake, touched)
                proof = self.count(rows)
                self.assertEqual((proof["ready"], proof["delivered"], proof["brakes_on_target"]), (True, 28, 7))
                self.assertEqual(proof["late_switches"], [r["cell_id"] for r in slow])
                self.assertEqual(proof["off_target_brakes"], [brake["cell_id"]])
                self.assertEqual((proof["original_switches"], proof["original_delivered"]), (8, 8))
                sheet = {x["pose"]: x for x in proof["placements"]}
                self.assertEqual([x["reason"] for x in sheet[pose]["switches"]], [reason]*4)
                self.assertEqual(sheet[pose]["brakes"][0]["on_target"], False)
                self.assertTrue(all(x["reason"] is None for p in sheet if p != pose
                                    for k in ("brakes", "switches") for x in sheet[p][k]))
                study.ready(proof)

    def test_new_placements_never_stand_in_for_an_original(self):
        rows = panel("route")
        late(next(r for r in rows if (r["pose"], r["code"]) == (7, 1131)))
        proof = self.count(rows)
        self.assertEqual((proof["delivered"], proof["original_delivered"], proof["ready"]), (31, 7, False))
        rows = panel("route")
        for r in rows:
            if r["pose"] in (7, 8) and r["code"] in (3001, 3002):
                r["response"].update(trigger=None, stop=None, first=None, count=0)
                for d in r["pairs"]:
                    d.update(effect_command=None, identified=False)
                r["both_identified"] = False
                veto(r, "missing_response")
        proof = self.count(rows)
        self.assertEqual((proof["original_sides_exercised"], proof["ready"]), ([], False))
        with self.assertRaises(ValueError):
            study.ready(proof)

    def test_corrupt_delivery_is_fatal_on_every_placement(self):
        for pose in study.POSES:
            for change in (lambda r: r["landing"].update(delivered=False), lambda r: r["landing"].update(latch=None),
                           lambda r: r["landing"].update(first=None), lambda r: r["landing"].update(count=0),
                           lambda r: r["landing"].update(first=60), lambda r: r.pop("landing"),
                           lambda r: r["vetoes"].append("late_or_missing_switch"),
                           lambda r: r["prefix"].update(first_command_change=48), lambda r: r.update(seed=7),
                           lambda r: r.update(pitch_degrees=71)):
                rows = panel("route")
                change(next(r for r in rows if (r["pose"], r["code"]) == (pose, 1131)))
                with self.assertRaises(REFUSED):
                    score.coverage_metrics(rows, "route")

    def test_every_placement_must_move(self):
        for pose in (7, 12, 14):
            rows = panel("route")
            r = next(r for r in rows if (r["pose"], r["code"]) == (pose, 141))
            r["prefix"]["first_command_change"] = None
            proof = self.count(rows)
            self.assertEqual((proof["ready"], proof["changed_active"]), (False, 55))
            with self.assertRaises(ValueError):
                study.ready(proof)

    def test_recorded_switch_margin(self):
        rows = [r for part in history()["result"]["observations"].values() for r in part
                if r["pose"] in (7, 8) and "landing" in r]
        self.assertEqual((len(rows), {r["landing"]["first"] for r in rows}), (40, {43}))

    def test_brakes_stay_quiet(self):
        rows = panel("route")
        brake = next(r for r in rows if r["code"] is None and r["pose"] == 9)
        brake["first_command_change"] = 3
        with self.assertRaises(ValueError):
            self.count(rows)

    def test_standing_does_not_decide_the_pilot(self):
        self.assertTrue(self.count(panel("route", stood=False))["ready"])

    def test_scored_groups_have_no_pilot_flag(self):
        for role in study.ROLES[1:]:
            rows = panel(role)
            late(next(r for r in rows if (r["pose"], r["code"]) == (12, 1131)))
            d = score.coverage_metrics(rows, role)
            self.assertEqual(d, independent.independently_count(rows, role))
            self.assertEqual((d["ready"], d["route"], d["brakes"], d["active"], d["variants"], d["delivered"]),
                             (None, False, 8, 88, 64, 63))

    def test_admission_reads_the_pilot(self):
        good = self.count(panel("route"))
        rows = panel("route")
        late(next(r for r in rows if (r["pose"], r["code"]) == (8, 1131)))
        outcome = panel("route")
        late(next(r for r in outcome if (r["pose"], r["code"]) == (13, 1131)))
        with TemporaryDirectory() as root:
            root = Path(root)
            (root/"pilot").mkdir()
            for proof, accepted in ((good, True), (self.count(outcome), True), (self.count(rows), False)):
                data = json.dumps(dict(comparison_route_coverage=proof)).encode()
                (root/"pilot"/"receipt.json").write_bytes(data)
                past = dict(route=dict(owner="pilot", sha256=hashlib.sha256(data).hexdigest()))
                with patch.object(study, "previous_owners", return_value=past):
                    self.assertIs(study.admit(root, None, dict(tuck_role="route"), None), past)
                    for role in study.ROLES[1:]:
                        if accepted:
                            self.assertIs(study.admit(root, None, dict(tuck_role=role), None), past)
                        else:
                            with self.assertRaises(ValueError):
                                study.admit(root, None, dict(tuck_role=role), None)
                with patch.object(study, "previous_owners", return_value=dict(route=dict(past["route"], sha256="0"))):
                    with self.assertRaises(ValueError):
                        study.admit(root, None, dict(tuck_role="first"), None)

    def test_complete_owners(self):
        for roles in ((), ("first",), ("route", "first"), ("route", "second"), ("route", "second", "first")):
            with self.assertRaises(ValueError):
                independent.review(None, dict.fromkeys(roles), "a", None)
        with self.assertRaises(ValueError):
            independent.review(None, dict(route=None), "a", None, True)


class BoundInputs(TestCase):
    def test_precedent(self):
        study.precedent(history())
        for edit in (lambda h: h["result"].update(independent_agreement=False),
                     lambda h: h["result"].update(receipt_digests={}), lambda h: h["pins"]["result"].update(sha256="0"),
                     lambda h: h["closure"].update(closed_comparisons={}), lambda h: h["checkpoint"].update(solver_steps=1),
                     lambda h: h["first"].update(decision={}), lambda h: h["route"].update(study=study.STUDY)):
            h = history()
            edit(h)
            with self.assertRaises(REFUSED):
                study.precedent(h)
        h = history()
        h["result"]["decision"] = deepcopy(h["result"]["decision"])
        h["result"]["decision"]["original_standing"].update(rear_stands=15, repeated=False)
        with self.assertRaises(ValueError):
            study.precedent(h)
        # A consistent record of fifteen stands is not the published premise either.
        h = history()
        h["result"]["decision"] = decision = deepcopy(h["result"]["decision"])
        next(t for t in decision["turns"] if t["pose"] == 7)["unchanged"].pop()
        decision["original_standing"] = earlier.unchanged_standing(decision["turns"])
        self.assertEqual(decision["original_standing"]["rear_stands"], 15)
        with self.assertRaises(ValueError):
            study.precedent(h)

    def test_superseded_plan(self):
        d = study.design()
        study.superseded(d)
        for key in ("near", "rule", "wide_rule", "slots", "budget", "reset_check", "stop"):
            with self.assertRaises(ValueError):
                study.superseded(dict(d, **{key: None}))
        for guard in ("superseded", "claims", "inherited", "precedent"):
            with patch.object(study, guard, side_effect=ValueError), self.assertRaises(ValueError):
                study.design()
        past = d["supersedes"]
        first = json.loads((study.HERE/"creature_rear_start_design_v1.json").read_bytes())
        for bad in (dict(d, route_rule=first["route_rule"]), dict(d, supersedes=dict(past, physical_observations=1)),
                    dict(d, supersedes=dict(past, receipts={})),
                    dict(d, supersedes=dict(past, files=dict(past["files"], first=past["files"]["second"])))):
            with self.assertRaises(ValueError):
                study.superseded(bad)
        for role in study.ROLES:
            old = json.loads((study.HERE/f"creature_rear_start_{role}_v1.json").read_bytes())
            with self.assertRaises(REFUSED):
                comparison.validate(old, study.HERE/study.file(role))
            with self.assertRaises(REFUSED):
                native.declaration(study.HERE/f"creature_rear_start_{role}_v1.json")

    def test_inherited_rules(self):
        d, old = study.design(), sources()["design"]
        study.inherited(d, old)
        for key in ("seed", "sequence", "controls", "test_batch", "trigger", "action", "delivery", "prefix", "standing",
                    "vetoes", "evaluator", "contact_measurement"):
            with self.assertRaises(ValueError):
                study.inherited(dict(d, **{key: None}), old)
        for key in d["budget"]:
            if key != "reference":
                with self.assertRaises(ValueError):
                    study.inherited(dict(d, budget=dict(d["budget"], **{key: 1})), old)

    def test_claims(self):
        d = study.design()
        for key, value in (("near", dict(d["near"], required=47)), ("near", dict(d["near"], poses=[7, 8, 9, 10])),
                           ("wide", dict(d["wide"], affects_near=True)), ("wide", dict(d["wide"], always_reported=False)),
                           ("pilot", dict(d["pilot"], new_placement_outcome_refuses=True)),
                           ("pilot", dict(d["pilot"], original_sides=[])),
                           ("placements", d["placements"][:-1]), ("placements", d["placements"][::-1])):
            with self.assertRaises(ValueError):
                study.claims(dict(d, **{key: value}))

    def test_path_set(self):
        sets = set()
        for role in study.ROLES:
            path = study.HERE/study.file(role)
            c = native.declaration(path)
            inputs = source_paths(path, c)
            self.assertTrue(all(p.is_file() for p in inputs))
            self.assertLessEqual({study.HERE/name for name in independent.programs()}, set(inputs))
            sets.add(frozenset(inputs))
            self.assertEqual(tuple(native.controller_types(c)), (study.Batch, study.Cell))
            self.assertEqual(c["safety_controls"], [dict(name=n, module=m, count=k) for n, m, k in native.gates(c)])
            self.assertIs(comparison.lane(c), study)
            crosscheck_schedule(c, refs(c))
        self.assertEqual(len(sets), 1)

    def test_preflight(self):
        core = Path(os.environ["QUADRUPED_TEST_CORE"])
        for role, n in study.SIZES.items():
            r = native.preflight(native.declaration(study.HERE/study.file(role)), core)
            self.assertEqual((r["world_build_count"], r["solver_steps"], r["planned_gpu_worlds"]), (0, 0, n))
            self.assertEqual([b["cell_indices"] for b in r["batches"]], [list(range(i, i+4)) for i in range(0, n, 4)])

    def test_wrong_header(self):
        d = study.declaration("first")
        for key in ("seed", "decision", "ledger_scope", "production_entrypoints", "coverage",
                    "maximum_reader_wall_seconds"):
            with self.assertRaises(ValueError):
                study.validate(dict(d, **{key: False}))
        for bad in ({k: v for k, v in d.items() if k != "study"}, dict(d, campaign_id="creature_front_response_first_v4"),
                    dict(d, study="front_response_v4")):
            with self.assertRaises(REFUSED):
                comparison.validate(bad, study.HERE/study.file("first"))
        with self.assertRaises(REFUSED):
            study.validate(sources()["first"])

    def test_fresh_identities(self):
        for role in study.ROLES:
            self.assertEqual(study.file(role), f"creature_rear_start_{role}_v2.json")
            self.assertEqual(study.declaration(role)["decision"]["budget"]["independent_s"], 14400)
        self.assertFalse(Path("sdk2-front-response-review-route-v4-verification-x").match(study.REVIEW_GLOB))
        self.assertTrue(Path("sdk2-rear-start-review-route-v2-verification-x").match(study.REVIEW_GLOB))
        self.assertFalse(Path("sdk2-rear-start-review-route-v1-verification-x").match(study.REVIEW_GLOB))
        self.assertNotEqual(study.REVIEW, earlier.REVIEW)
