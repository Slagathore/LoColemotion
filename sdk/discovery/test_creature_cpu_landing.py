"""World-free controls for the exact CPU landing comparison and independent reader."""

from copy import deepcopy
from itertools import combinations
import json
import math
import os
from pathlib import Path
import unittest

from creature_batch import bridge
import creature_cpu_decisions as decisions
import creature_cpu_contrasts as contrast
import creature_cpu_landing as trial
import creature_cpu_landing_grade as grade
import creature_cpu_landing_readback as reader
import creature_cpu_readback as proof
import creature_cpu_reconstruction as independent
import creature_cpu_trials as owner
import creature_drive_permit as permit
from creature_point_history import equal
from test_creature_pitch_landing import sensed_input


PANEL = owner.LANDING


class Contract(unittest.TestCase):
    def test_fixed_inputs(self):
        plan = json.loads(PANEL.PLAN.read_bytes())
        permit.validate_design(plan)
        self.assertEqual(PANEL.DESIGN_SHA, permit.sha(PANEL.DESIGN))
        self.assertEqual(plan["experiment"]["assignments"], dict(route=proof.LANDING.digests[0],
                                                                main=proof.LANDING.digests[1]))
        self.assertEqual(plan["reader_parts"], 2)
        self.assertEqual(plan["experiment"]["arms"], list(reader.PROGRAMS))
        self.assertEqual(plan["experiment"]["openings"], [135, 141, 222])
        self.assertEqual(plan["experiment"]["selected"], [1072, 1000, 1144])

    def test_dependency_scope(self):
        plan = json.loads(PANEL.PLAN.read_bytes())
        paths = {x["path"] for x in plan["source_pins"]}
        self.assertTrue(owner.bound_sources(PANEL) <= paths)
        self.assertTrue(owner.bound_sources(owner.IMPACT) <= paths)
        self.assertTrue({str(x.relative_to(permit.ROOT).as_posix()) for x in trial.repeat.dependencies()} <= paths)
        self.assertTrue({r["path"] for r in PANEL.design()["antecedents"]} <= paths)

    def test_all_gates(self):
        checks = permit.gates(PANEL)
        prior = permit.gates(owner.IMPACT)
        self.assertEqual(checks[:len(prior)], prior)
        self.assertEqual(len(checks), 78)
        self.assertEqual(sum(n for _, _, n in checks[:-1]), 1933)
        self.assertEqual({m: n for _, m, n in trial.repeat.GATES},
                         {m: n for _, m, n in checks if m in {v[1] for v in trial.repeat.GATES}})
        self.assertEqual(checks[-1], PANEL.controls)

    def test_changed_plan(self):
        plan = json.loads(PANEL.PLAN.read_bytes())
        for field in ("gates", "id", "source_parent_commit", "reader_parts", "steps", "route_worlds", "solver_hz"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                permit.validate_design(dict(plan, **{field: None}))

    def test_changed_exposure(self):
        plan = json.loads(PANEL.PLAN.read_bytes())
        for field in ("seed", "clearance_m", "pitch_degrees", "selected", "openings", "rule", "assignments"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                permit.validate_design(dict(plan, experiment=dict(plan["experiment"], **{field: 0})))

    def test_other_pilot(self):
        with self.assertRaises(ValueError):
            permit.linked_route(json.loads(PANEL.PLAN.read_bytes()), "f"*40,
                                owner.IMPACT.name(True)+"-verification-"+"0"*32)


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))

    def test_agreement(self):
        for route, count in ((True, 16), (False, 56)):
            rows = PANEL.schedule(route)
            self.assertEqual(PANEL.total(route), (count, 264*count, 1320*count))
            self.assertTrue(equal(rows, proof.LANDING.source_roles(route)))
            self.assertEqual(contrast.order(rows, PANEL, route),
                             list(independent.grouped(proof.LANDING, route, rows)))

    def test_order(self):
        rows = PANEL.schedule(False)
        self.assertEqual([x["pose"] for x in rows[::7]], [4, 5, 6, 7, 7, 6, 5, 4])
        for pose in (4, 5, 6, 7):
            arms = [r["code"] for r in rows if r["pose"] == pose]
            self.assertEqual(arms[:7], list(reader.PROGRAMS[::(-1 if pose%2 else 1)]))
            self.assertEqual(arms[:7], arms[7:][::-1])

    def test_pilot_positions(self):
        rows = PANEL.schedule(True)
        self.assertEqual([s["pose"] for s in rows], [4]*8+[7]*8)
        self.assertEqual([s["index"] for s in rows if s["repeat"]], [0, 0])

    def test_reset(self):
        for s in PANEL.schedule(False):
            cell = owner.controller(PANEL, self.core, s)
            try:
                c = cell.creature
                q, v = owner.initial(c, s)
                reader.placed(c, s, q, v)
                self.assertNotIn("recovery_compilation", c)
                self.assertEqual([j for j, x in enumerate(q[7:]) if x], [2*s["limb"]])
                self.assertEqual(q[7+2*s["limb"]], -.67 if s["body"] == 19 else .67)
                self.assertEqual(v, [0.]*14)
            finally:
                cell.close()

    def test_reset_damage(self):
        for role in PANEL.schedule(False)[::7]:
            cell = owner.controller(PANEL, self.core, role)
            try:
                q, v = owner.initial(cell.creature, role)
                for at in (0, 1, 2, 3, 5, 7, 13, 14):
                    broken = q.copy()
                    broken[at] += 1.e-6
                    with self.assertRaises((ValueError, AssertionError)):
                        reader.placed(cell.creature, role, broken, v)
                with self.assertRaises((ValueError, AssertionError)):
                    reader.placed(cell.creature, role, q, [1.]+v[1:])
            finally:
                cell.close()

    def test_signed_frame(self):
        from force_recovery_diagnostic_metrics import C, prepared_frame

        for pose in (4, 5, 6, 7):
            spec = trial.declare(False, pose, 4, 0)
            cell = owner.controller(PANEL, self.core, spec)
            try:
                body = cell.creature
                q, v = owner.initial(body, spec)
                first, second = grade.PreparedFrame(body), reader.NativeFrame(body)
                ref = prepared_frame(first.tree, q)
                position = (C.T @ ref["whole_body_com"]).tolist()
                row = dict(before_qpos=q, before_qvel=v, center_of_mass=position)
                obs = dict(qpos=q, qvel=v, subtree_com=[position, position],
                           xmat=[[0.]*9] + (C.T @ ref["rotations"] @ C).reshape(9, 9).tolist())
                for k, r in (("xpos", "positions"), ("xipos", "centers"), ("xaxis", "axes"), ("xanchor", "anchors")):
                    obs[k] = [[0.]*3] + (ref[r] @ C).tolist()
                first.verify(row, obs)
                second.check(row, obs)
                # Use a normalized rotation for geometry, but refuse an invalid native quaternion.
                for multiplier in (1. + 4e-11, 1. - 4e-11, 1. + 8e-11, 1. - 8e-11, 1. + 2e-10, 1. - 2e-10):
                    adjusted = q[:3] + [v*multiplier for v in q[3:7]] + q[7:]
                    altered = dict(row, before_qpos=adjusted)
                    observation = dict(obs, qpos=adjusted)
                    for inspect in (first.verify, second.check):
                        if abs(multiplier**2-1.) <= 1e-10:
                            inspect(altered, observation)
                        else:
                            with self.assertRaises(ValueError):
                                inspect(altered, observation)
                for key in ("xpos", "xmat", "xipos", "xaxis", "xanchor", "subtree_com"):
                    with self.subTest(pose=pose, field=key):
                        corrupt = deepcopy(obs)
                        corrupt[key][-1][0] += .001
                        with self.assertRaises(ValueError):
                            first.verify(row, corrupt)
                        with self.assertRaises(ValueError):
                            second.check(row, corrupt)
            finally:
                cell.close()

    def test_intermediate_center(self):
        spec = trial.declare(False, 7, 4, 0)
        cell = owner.controller(PANEL, self.core, spec)
        try:
            body = cell.creature
            q, v = owner.initial(body, spec)
            row = dict(before_qpos=q, before_qvel=v, center_of_mass=q[:3])
            with self.assertRaises(ValueError):
                grade.PreparedFrame(body).verify(row, None)
            with self.assertRaises(ValueError):
                reader.NativeFrame(body).check(row, None)
        finally:
            cell.close()

    def test_all_commands(self):
        for s in PANEL.schedule(True):
            cell = owner.controller(PANEL, self.core, s)
            try:
                c = cell.creature
                q0, _ = owner.initial(c, s)
                prev, m = [0.]*8, dict(role=s)
                for t in range(51):
                    q = list(q0)
                    if t == 14:
                        q[3:7] = [.8, .6, 0., 0.]
                    obs, native = sensed_input(cell, q, t)
                    out = cell.plan(obs)
                    self.assertEqual(cell.step_index, t)
                    self.assertTrue(equal(out, cell.step(obs)))
                    prev = reader.motor(out, native, s, t, prev, m, c, q)
                    self.assertEqual(cell.latch, 14 if s["index"] > 3 and t >= 14 else None)
                if s["index"] > 3:
                    self.assertTrue(m["study"]["change"].differences)
            finally:
                cell.close()

    def test_change_receipt(self):
        s = trial.declare(False, 4, 6, 0)
        actor = owner.controller(PANEL, self.core, s)
        try:
            q, _ = owner.initial(actor.creature, s)
            q[3:7] = [.8, .6, 0., 0.]
            obs, native = sensed_input(actor, q, 0)
            out = actor.plan(obs)
            for field, value in (("latch", None), ("level", .1), ("opening", 141), ("changed", [12])):
                record = deepcopy(out)
                record["resolution"]["landing"][field] = value
                with self.assertRaises(ValueError):
                    reader.motor(record, native, s, 0, [0.]*8, dict(role=s), actor.creature, q)
        finally:
            actor.close()

    def test_crossed_assignment(self):
        rows = PANEL.schedule(False)
        with self.assertRaises(ValueError):
            trial.groups(rows[::-1], False)

    def test_crossed_claim(self):
        with self.assertRaises(ValueError):
            trial.declare(True, 5, 0, 0)
        with self.assertRaises(ValueError):
            trial.declare(True, 7, 2, 1)

    def test_horizon(self):
        with self.assertRaises(ValueError):
            contrast.compare(list(range(14)), 263, landing=True)
        with self.assertRaises(ValueError):
            contrast.compare(list(range(8)), 264, landing=True, impact=True)

    def test_bad_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, trial.declare(False, 7, 1, 0)["declaration"], PANEL.seed+1)

    def test_old_position(self):
        with self.assertRaises(ValueError):
            trial.case(3)

    def test_wrong_mode(self):
        with self.assertRaises(ValueError):
            trial.groups([], 0)


def reject_cell(field, value):
    def reject(self):
        cell = trial.declare(True, 4, 4, 0)["declaration"]
        with self.assertRaises(ValueError):
            trial.checked(dict(cell, **{field: value}))
    return reject


for key, change in dict(slot=5, pose=7, code=1000, descriptor={}, motor_effectiveness=[1.]*8, role="test",
                        cell_id="other", profile={}, extra=0).items():
    setattr(Inputs, "test_changed_"+key, reject_cell(key, change))


def journal(core, spec, *, load=True, switch=11, crossing=None, damaged=None):
    """Use synthetic records at all 1320 boundaries. No solver or model instance."""
    cell = owner.controller(PANEL, core, spec)
    try:
        body = cell.creature
        initial, v = owner.initial(body, spec)
        score = grade.Score(spec)
        m = dict(role=spec, cross=int(crossing is not None))
        past = [0.]*8
        q = initial
        for step in range(1, 1321):
            if step % 5 == 1:
                t = (step-1)//5
                observation, state = sensed_input(cell, q, t)
                native = dict(state, qvel=v)
                cmd = cell.step(observation)
                score.command(t, cmd, native)
                past = reader.motor(cmd, native, spec, t, past, m, body, q)
            after = list(initial)
            if switch and step == 5*switch:
                after[3:7] = [.8, .6, 0., 0.]
            if step == crossing:
                after[7] = -.721
            if 500 <= step < 700:
                after[2:7] = [1., 1., 0., 0., 0.]
            sample = dict(step=step, contacts=[], reactions=[], constraint=[], world_wrench_on_geom1=[],
                          before_qpos=q, before_qvel=v, qpos=after, qvel=v, center_of_mass=[0.]*3,
                          ctrl=cmd["native_targets"], warnings=[])
            if step == 9 and load:
                # Report one load on each side of the contact convention.
                solid = 1 if spec["body"] == 19 else 8
                point = [.15, .18*spec["sign"], .001]
                for sign in (1, -1):
                    contact = dict(geom=[0, solid] if sign == 1 else [solid, 0],
                                   position_m=point, frame=[0., 0., float(sign), 1., 0., 0., 0., 1., 0.])
                    sample["contacts"].append(contact)
                    sample["reactions"].append(dict(address=len(sample["constraint"]), dim=1))
                    sample["constraint"].append(12.)
                    sample["world_wrench_on_geom1"].append([0., 0., sign*12., 0., 0., 0.])
            if step == 1320 and damaged is not None:
                sample.update(damaged)
            score.solve(sample, dict(out=[0] if step == crossing else []))
            reader.trace(sample, body, m)
            q = after
        return score.finish(), reader.finish(m)
    finally:
        cell.close()


class Completion(unittest.TestCase):
    """A changed terminal state has no subsequent row to contradict it."""

    def setUp(self):
        # Positive Y increment on a body turned around X. Left multiplication
        # would reverse the last component of this particular product.
        half = math.sqrt(.5)
        vel = [.25, -.5, 1., 0., 1.2, 0.] + [.1]*8
        first = [0., 0., .4, half, half, 0., 0.] + [0.]*8
        c, s = half*math.cos(.001), half*math.sin(.001)
        last = [v/600.+p for v, p in zip(vel[:3], first[:3], strict=True)]
        last += [c, c, s, s] + [.1/600]*8
        self.spec = dict(force_ranges=[[-4., 4.]]*8, velocity_gains=[10.]*8)
        self.pos = [(k, k) for k in range(14)]
        self.layout = dict(rows=[1]*14, offsets=list(range(14)), columns=list(range(14)))
        # Accelerate only the hips and knees. Two actuators sit exactly at
        # their limits. The other six have a velocity derivative.
        self.row = dict(step=1320, before_qpos=first, qpos=last, before_qvel=vel[:6]+[0.]*8, qvel=vel,
                        actuator_force_nm=[-4., 4.]+[0.]*6, qfrc_constraint=[0.]*6 + [10.]*8,
                        solver=dict(mass=[1.]*14, smooth=[0.]*6 + [50.]*2 + [51.]*6))

    def accepts(self):
        grade.check_advance(self.row, self.spec, self.pos)
        reader.verify_integrated(self.row, self.spec, self.layout)

    def refuses(self):
        with self.assertRaises(ValueError):
            grade.check_advance(self.row, self.spec, self.pos)
        with self.assertRaises((ValueError, AssertionError)):
            reader.verify_integrated(self.row, self.spec, self.layout)

    def test_terminal_rotation(self):
        self.accepts()
        self.row["qpos"][6] *= -1.
        self.refuses()

    def test_terminal_position(self):
        self.accepts()
        for i in (0, 1, 2, *range(7, 15)):
            with self.subTest(slot=i):
                prior = self.row["qpos"][i]
                self.row["qpos"][i] += .0001
                self.refuses()
                self.row["qpos"][i] = prior

    def test_signed_quaternion(self):
        self.accepts()
        self.row["qpos"][3:7] = [-x for x in self.row["qpos"][3:7]]
        self.refuses()

    def test_zero_increment(self):
        self.row["before_qvel"][4] = self.row["qvel"][4] = 0.
        self.row["qpos"][3:7] = self.row["before_qpos"][3:7]
        self.accepts()
        self.row["qvel"][8] += .002
        self.row["qpos"][9] = self.row["qvel"][8]/600.
        self.refuses()

    def test_strict_saturation(self):
        self.accepts()
        for i in (0, 1):
            with self.subTest(slot=i):
                bound = self.row["actuator_force_nm"][i]
                self.row["actuator_force_nm"][i] = math.nextafter(bound, 0.)
                self.refuses()
                self.row["actuator_force_nm"][i] = bound

    def test_cross_coupling(self):
        # Lower entry at row 10, column 6 must contribute to both rows.
        self.pos.insert(10, (10, 6))
        self.layout.update(rows=[1]*10+[2, 1, 1, 1], offsets=list(range(11))+[12,13,14],
                           columns=list(range(10))+[6, 10, 11, 12, 13])
        self.row["solver"]["mass"].insert(10, .125)
        for i in (6, 10):
            self.row["solver"]["smooth"][i] += 7.5
        self.accepts()
        self.row["solver"]["smooth"][6] -= 7.5
        self.refuses()


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))

    def read(self, pose=4, idx=4, **kw):
        a, b = journal(self.core, trial.declare(False, pose, idx, 0), **kw)
        self.assertTrue(equal(a, b), [(k, v, b["landing"][k]) for k, v in a["landing"].items()
                                      if not equal(v, b["landing"][k])])
        return a["landing"]

    def test_corner(self):
        r = self.read()
        self.assertEqual(r["first"]["vertical_n"], 24.)
        self.assertEqual(r["first"]["bodies"], [1])
        self.assertEqual(r["load_changes"], [[1, []], [9, [1]], [10, []]])
        self.assertIn("initial_load", r["vetoes"])
        self.assertEqual(r["landing"]["latch"], 11)
        self.assertTrue(r["landing"]["delivered"])

    def test_hip(self):
        r = self.read(7, 5)
        self.assertEqual(r["first"]["bodies"], [8])
        self.assertEqual(r["landing"]["opening"], 141)

    def test_missing_load(self):
        r = self.read(5, 6, load=False)
        self.assertIsNone(r["first"])
        self.assertEqual(r["vetoes"], ["initial_load"])

    def test_brake(self):
        r = self.read(7, 0)
        self.assertIsNone(r["first_command_change"])
        self.assertIsNone(r["landing"])

    def test_original(self):
        self.assertIsNone(self.read(6, 3)["landing"])

    def test_late_switch(self):
        r = self.read(switch=48)
        self.assertFalse(r["landing"]["delivered"])
        self.assertIn("late_or_missing_switch", r["vetoes"])
        self.assertNotIn("late_or_missing_switch", r["prefix"]["vetoes"])

    def test_stance(self):
        r = self.read()
        self.assertEqual(r["duration"]["stance_commands"], 40)
        self.assertEqual(r["duration"]["first_stance"], 100)

    def test_last_prefix_breach(self):
        r = self.read(crossing=240)
        self.assertIn("joint", r["prefix"]["vetoes"])
        self.assertEqual(r["first_joint_veto"]["step"], 240)

    def test_after_prefix_breach(self):
        r = self.read(crossing=241)
        self.assertNotIn("joint", r["prefix"]["vetoes"])
        self.assertIn("joint", r["vetoes"])

    def test_last_breach(self):
        r = self.read(crossing=1320)
        self.assertEqual(r["duration"]["closest"][1:3], [1320, 0])
        self.assertIn("joint", r["vetoes"])

    def test_terminal_warning(self):
        with self.assertRaises(ValueError):
            self.read(damaged={"warnings": [1]})

    def test_solver_gap(self):
        with self.assertRaises(ValueError):
            self.read(damaged={"step": 1321})

    def test_reset_during_trace(self):
        with self.assertRaises(ValueError):
            self.read(damaged={"before_qpos": [0.]*15})


def synthetic(route):
    specs = PANEL.schedule(route)
    banks = []
    rows = {}
    for p, members in contrast.order(specs, PANEL, route):
        edges = {}
        for i, j in combinations(range(len(members)), 2):
            t = 56 if i % 7 != j % 7 else None
            first = dict(numeric=t, request=t, control=t, observation=t+5, state=t) if t else {}
            edges[f"{i}:{j}"] = dict(first=first, motors=[t]+[None]*7,
                                     direction=[int(bool(t))]+[0]*7, delivered=bool(t))
        banks.append(dict(case=p, ids=members, edges=edges))
    for i, spec in enumerate(specs):
        cell = spec["declaration"]
        key = cell["cell_id"]
        code, j = spec["code"], spec["index"]
        variant = j >= 4
        first = dict(command=11, old=[0.]*8, actual=[.1]+[0.]*7, indices=[0])
        change = dict(opening=[135, 141, 222][j-4], level=.04, latch=10, first=first,
                      count=252, delivered=True) if variant else None
        progress = (.1 if variant else .02) if j else -.05
        solids = [1] if spec["pose"] in (4, 5) else [8]
        impact = dict(step=19, bodies=solids, error_m=.00005, signed_arm_m=.001)
        data = dict(pose=spec["pose"], code=code, initial_up=0., first_command_change=0 if j else None,
                    first=impact, load_changes=[[1, []], [19, solids]],
                    target_contact=True, joint_limit_steps=0, admissible=True, vetoes=[],
                    prefix=dict(minimum=progress, minimum_step=120, final_gain=progress, admissible=True, vetoes=[]),
                    minimum=progress, minimum_step=240, final_gain=.55 if variant else .3,
                    duration=dict(at_240=progress, peak=.8, peak_step=255, final_floor=.45 if variant else .25,
                                  closest=[.01, 240, 1, 0.]), landing=change)
        rows[key] = dict(spec_sha256=str(i), cell_id=key, steps=1320, decisions=264, body=spec["body"], arm=spec["arm"],
                         profile_id=cell["profile"]["id"], repeat=spec["repeat"], eligible=True,
                         nonzero=int(bool(j)), first={"control":1} if j else {},
                         failure_codes=[], violations=0, landing=data)
    return specs, rows, banks


def replay_roster(route):
    """Use the real split, join and audit with in-memory synthetic episode grades."""
    from unittest.mock import patch
    import creature_drive_history as split
    import check_creature_drive_delay as audit

    specs, rows, banks = synthetic(route)
    attempt = PANEL.name(route)
    claim = dict(route=route, attempt_id=attempt, world_limit=len(specs))
    by_ids = {tuple(item["ids"]): item["edges"] for item in banks}
    worker = dict(reports=[], design_sha256=PANEL.DESIGN_SHA, route=route)
    records = []
    lookup = {}
    for s in specs:
        key = s["declaration"]["cell_id"]
        entry = dict(cell=key, decisions=264, steps=1320, input_sha256=owner.identity(s),
                     controls_sha256="d"*64, solves_sha256="b"*64)
        rows[key].update(maximum_residual=0., iteration_limit_samples=0)
        lookup[key] = entry
        worker["reports"].append(entry)
        records.append(dict(spec=s, grade=entry, details=rows[key]))

    class Virtual:
        def __init__(self, key, parent=None):
            self.name, self.parent = key, parent

        def __truediv__(self, name):
            return Virtual(name, self)

        def iterdir(self):
            return [self / key for key in [*rows, "worker.json"]]

        def is_symlink(self):
            return False

        def resolve(self, strict):
            assert strict
            return self

        def exists(self):
            return self.name != "reader-serial" or route

    home = Virtual(attempt)
    parts = [split.assigned(i, len(specs), claim) for i in range(2)]
    assert parts == [list(range(i, len(specs), 2)) for i in range(2)]
    pieces = [split.make_packet(i, specs, claim, [records[k] for k in ids]) for i, ids in enumerate(parts)]
    ordered = split.ordered(pieces, specs, claim)
    assert equal(ordered, records)
    def edges(paths, horizon, **kw):
        assert horizon == 264 and (not kw or (kw.pop("landing") is True and not any(kw.values())))
        return by_ids[tuple(v.name for v in paths)]

    def inspect(path, spec, expected):
        item = lookup[path.name]
        assert owner.identity(spec) == item["input_sha256"] and equal(rows[path.name], expected)
        return item, expected

    with patch.object(split, "read", return_value=worker), patch.object(contrast, "compare", edges):
        report = split.reduce_all(home, claim, specs, ordered)
    with patch.object(independent, "load", return_value=worker), patch.object(independent, "inspect", inspect), \
            patch.object(independent, "edge_report", edges):
        seen = independent.rebuild(home / "episodes", proof.LANDING, route, report)
    assert (seen["worlds"], seen["controls"], seen["steps"]) == PANEL.total(route)
    assert equal(seen["pairs"], report["pairs"]) and len(seen["pairs"]) == (2 if route else 28)
    timings = {"reader-part-0":.2, "reader-part-1":.3}
    if route:
        timings["reader-serial"] = .5
    receipt = dict(wall_by_stage_s={"reader":1.}, reader_sha256="c"*64,
                   replay=dict(parallel_s=.4, parts=parts, wall_s=timings, serial_agreement=True if route else None))

    def packet(path):
        assert path.name == "packet.json"
        return pieces[int(path.parent.name.rsplit("-", 1)[-1])]

    with patch.object(audit, "load", packet), patch.object(audit, "digest", return_value="c"*64):
        assert audit.packets(home, receipt, claim, report, proof.LANDING) == receipt["replay"]
        for field, bad in [("slot", 1), ("digest", "f"*64), ("attempt", PANEL.name(not route)),
                           ("source", "0"*64), ("indices", parts[1]), ("data", pieces[0]["data"][:-1])]:
            with patch.dict(pieces[0], {field:bad}):
                for read in [lambda: audit.packets(home, receipt, claim, report, proof.LANDING),
                             lambda: split.ordered(pieces, specs, claim)]:
                    try:
                        read()
                    except (ValueError, RuntimeError, AssertionError):
                        continue
                    raise AssertionError("Accepted a damaged landing partition")
        changes = {"parts":parts[::-1], "serial_agreement":None if route else True,
                   "wall_s":dict(timings, unexpected=1.)}
        for name, bad in changes.items():
            broken = dict(receipt, replay=dict(receipt["replay"], **{name:bad}))
            try:
                audit.packets(home, broken, claim, report, proof.LANDING)
            except (ValueError, RuntimeError, AssertionError):
                continue
            raise AssertionError("Accepted a mismatched schedule")
    return report


def check(route, parts):
    specs, rows, banks = parts
    pairs, coverage, verdict = decisions.resolve(PANEL, route, specs, rows, banks)
    comparisons = [(0, 7)] if route else [(j,j+7) for j in range(7)]
    proof_pairs = independent.replicate(banks, comparisons, rows)
    assert equal(pairs, proof_pairs)
    assert equal((coverage, verdict), reader.verdict(route, rows, banks, proof_pairs))
    return coverage if route else verdict


class Decisions(unittest.TestCase):
    def setUp(self):
        self.parts = synthetic(False)
        self.pilot = synthetic(True)
        self.main = self.parts[2][0]
        self.names = self.main["ids"]
        self.candidate = self.parts[1][self.names[4]]["landing"]
        self.edge = self.main["edges"]["2:4"]
        self.route = self.pilot[1][self.pilot[2][0]["ids"][4]]["landing"]

    def authorization(self, parts, expected):
        cases, rows, groups = parts
        pairs, cov, verdict = decisions.resolve(PANEL, True, cases, rows, groups)
        self.assertIs(cov["complete"], True)
        self.assertIs(cov["ready"], expected)
        self.assertIsNone(verdict)
        self.assertTrue(equal(cov, check(True, parts)))
        result = dict(details=rows, timing=groups, pairs=pairs, coverage=cov, comparison=verdict)
        if expected:
            grade.require_ready(result)
        else:
            with self.assertRaises(ValueError):
                grade.require_ready(result)
        return result

    def test_complete_coverage(self):
        result = self.authorization(self.pilot, True)
        summary = result["coverage"]
        self.assertTrue(equal(replay_roster(True)["coverage"], summary))
        self.assertEqual(len(summary["cases_observed"]), 16)
        self.assertEqual((summary["switched"], summary["changed_active"], summary["brakes_on_target"]), (6, 12, 4))
        for field, value in (("ready", 1), ("complete", 1), ("switched", 6.0), ("cases_observed", [])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                grade.require_ready(dict(result, coverage=dict(summary, **{field:value})))
        with self.assertRaises(ValueError):
            grade.require_ready(dict(result, comparison={}))
        for k in ("details", "timing", "pairs"):
            with self.subTest(field=k), self.assertRaises(ValueError):
                grade.require_ready(dict(result, **{k: {}}))

        from unittest.mock import patch
        import check_creature_drive_delay as audit

        key = PANEL.name(True)
        plan, head = dict(route=key, id=PANEL.name(False)), "e"*40
        prior = dict(source=key, verification=key+"-verification-"+"f"*32,
                     owner_sha256="a"*64, verification_sha256="c"*64)
        link = dict(route_receipt=prior)
        permit.landing_claim(dict(link, route=False), link, plan)
        permit.landing_claim(dict(route=True, route_receipt=None), dict(route_receipt=None), plan)
        with self.assertRaises(ValueError):
            permit.landing_claim(dict(link, route=True), link, plan)
        for field, value in (("verification", prior["verification"]+"z"), ("source", plan["id"]),
                             ("owner_sha256", "bad"), ("verification_sha256", "0"*64)):
            corrupt = dict(route_receipt=dict(prior, **{field:value}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                permit.landing_claim(dict(link, route=False), corrupt, plan)
            if field != "verification_sha256":
                with self.assertRaises(ValueError):
                    permit.landing_claim(dict(corrupt, route=False), corrupt, plan)

        sealed = dict(result, archive_relative_path=key, source_commit=head, route=True, live=True,
                      complete=True, route_binding=None, worlds=16, controls=4224, steps=21120)
        permit.landing_review(sealed, result, key, head)
        with patch.object(audit, "landing_proof", return_value=sealed), \
                patch.object(audit, "verify", return_value=deepcopy(sealed)) as reopen:
            audit.landing_authorization(prior, plan, head)
            reopen.assert_called_once_with(key, proof.LANDING)
        for change in (dict(coverage=dict(summary, ready=False)), dict(coverage=dict(summary, ready=1)),
                       dict(complete=1), dict(worlds=56), dict(route_binding=prior),
                       dict(live=False), dict(live=1), dict(route=False), dict(source_commit="0"*40),
                       dict(steps=21119), dict(controls=4223), dict(archive_relative_path=plan["id"])):
            altered = dict(sealed, **change)
            with self.assertRaises(ValueError):
                permit.landing_review(altered, result, key, head)
            with patch.object(audit, "landing_proof", return_value=altered), \
                    patch.object(audit, "verify", return_value=altered), self.assertRaises(ValueError):
                audit.landing_authorization(prior, plan, head)
        for change in (dict(timing=[]), dict(pairs=[]), dict(coverage=dict(summary, ready=False))):
            with self.assertRaises(ValueError):
                permit.landing_review(dict(sealed, **change), result, key, head)
            with patch.object(audit, "landing_proof", return_value=sealed), \
                    patch.object(audit, "verify", return_value=dict(sealed, **change)), self.assertRaises(ValueError):
                audit.landing_authorization(prior, plan, head)

    def test_pilot_guard(self):
        one = self.pilot[1][self.pilot[2][0]["ids"][0]]
        one["landing"]["target_contact"] = False
        with self.assertRaises(ValueError):
            check(True, self.pilot)
        for name in self.pilot[2][0]["ids"][::7]:
            r = self.pilot[1][name]
            r.update(eligible=False, failure_codes=["initial_load"])
            r["landing"]["first"]["error_m"] = .0000500001
            r["landing"].update(target_contact=False, vetoes=["initial_load"], admissible=False)
            r["landing"]["prefix"].update(vetoes=["initial_load"], admissible=False)
        missing = self.authorization(self.pilot, False)["coverage"]
        self.assertEqual(missing["brakes_on_target"], 2)
        self.assertEqual(missing["identical_pairs"], 2)
        for name in self.pilot[2][0]["ids"][::7]:
            self.pilot[1][name]["landing"]["first"]["error_m"] = .00005
        with self.assertRaises(ValueError):
            check(True, self.pilot)

    def test_no_pilot_score(self):
        self.assertNotIn("cases", check(True, self.pilot))
        for slot, count, at in ((2, 0, None), (5, 1, 241), (7, 1, 1)):
            panel = synthetic(True)
            row = panel[1][panel[2][0]["ids"][slot]]
            row.update(nonzero=count, first={"control": at} if count else {})
            with self.subTest(slot=slot):
                self.authorization(panel, False)
        for count, at in ((0, 1), (1, None), (True, 1), (1, 5), (2, 1316)):
            panel = synthetic(True)
            row = panel[1][panel[2][0]["ids"][2]]
            row.update(nonzero=count, first={"control": at} if at else {})
            with self.subTest(at=at), self.assertRaises(ValueError):
                check(True, panel)

    def test_no_pilot_gain_needed(self):
        self.route["duration"]["final_floor"] = .1
        self.authorization(self.pilot, True)
        self.route["first_command_change"] = 48
        self.authorization(self.pilot, False)

    def test_repeat_difference(self):
        self.pilot[2][0]["edges"]["0:7"]["first"] = dict(geometry=500)
        observed = self.authorization(self.pilot, False)
        self.assertEqual(observed["coverage"]["identical_pairs"], 1)
        observed["coverage"].update(ready=True, identical_pairs=2)
        with self.assertRaises(ValueError):
            grade.require_ready(observed)

    def test_late_pair(self):
        edge = self.pilot[2][0]["edges"]["2:4"]
        for terms, ready in (({}, False), (dict(numeric=56), False), (dict(request=56), False),
                             (dict(numeric=56, request=51, control=51), False),
                             (dict(numeric=56, request=51, control=51, signed_zero=51), True),
                             (dict(numeric=56, request=56, control=51, signed_zero=51), False),
                             (dict(numeric=56, request=56, control=56, state=55), False),
                             (dict(numeric=56, request=56, control=56, observation=56), False)):
            at = terms.get("numeric")
            edge.update(first=terms, motors=[at]+[None]*7, direction=[int(bool(at))]+[0]*7,
                        delivered=contrast.delivered(terms, 1320))
            with self.subTest(terms=terms):
                self.authorization(self.pilot, ready)
        edge.update(first=dict(numeric=241, request=241, control=241), motors=[241]+[None]*7, delivered=True)
        self.route["landing"]["first"]["command"] = 48
        self.route["landing"].update(count=1, delivered=False)
        self.route.update(admissible=False, vetoes=["late_or_missing_switch"])
        row = self.pilot[1][self.pilot[2][0]["ids"][4]]
        row.update(eligible=False, failure_codes=["late_or_missing_switch"])
        late = self.authorization(self.pilot, False)["coverage"]
        self.assertEqual((late["delivered"], late["switched"]), (5, 5))

    def test_positive(self):
        v = check(False, self.parts)
        self.assertTrue(equal(replay_roster(False)["comparison"], v))
        self.assertEqual(v["repeated_programs"], [1072, 1000, 1144])
        self.assertEqual((v["finishes"], v["both_finish"], v["attributed"]), (24, 12, 12))

    def test_metadata_early(self):
        self.edge["first"]["command"] = 51
        self.edge["delivered"] = False
        self.assertEqual(check(False, self.parts)["attributed"], 12)

    def test_earlier_observation(self):
        self.edge["first"]["observation"] = 56
        self.edge["delivered"] = False
        v = check(False, self.parts)
        self.assertEqual(v["both_finish"], 12)
        self.assertEqual(v["attributed"], 11)
        self.assertEqual(v["repeated_programs"], [1000, 1144])

    def test_earlier_state(self):
        self.edge["first"]["state"] = 55
        self.edge["delivered"] = False
        self.assertEqual(check(False, self.parts)["attributed"], 11)

    def test_late_change(self):
        self.candidate["landing"]["first"]["command"] = 12
        self.parts[1][self.names[11]]["landing"]["landing"]["first"]["command"] = 12
        self.assertEqual(check(False, self.parts)["attributed"], 11)

    def test_different_repeats(self):
        self.main["edges"]["4:11"]["first"] = dict(geometry=500)
        v = check(False, self.parts)
        self.assertFalse(v["copies_agree"])
        self.assertEqual(v["attributed"], 9)
        self.assertEqual(v["both_finish"], 12)

    def test_worst_control(self):
        for idx in (3, 10):
            r = self.parts[1][self.names[idx]]
            r.update(eligible=False, failure_codes=["joint"], violations=1)
            hit = r["landing"]
            hit.update(admissible=False, vetoes=["joint"], joint_limit_steps=1, final_gain=.75)
            hit["duration"].update(final_floor=.45, closest=[-.001, 990, 0, .721])
        v = check(False, self.parts)
        self.assertEqual((v["both_finish"], v["attributed"]), (9, 9))
        self.assertEqual(v["controls"][0]["admissible"], 6)
        self.assertEqual(v["repeated_programs"], [])

    def test_tiny_margin(self):
        for j in (4, 11):
            self.parts[1][self.names[j]]["landing"]["duration"]["final_floor"] = .2500099
        self.assertEqual(check(False, self.parts)["finishes"], 22)

    def test_no_late_progress(self):
        for j in (4, 11):
            r = self.parts[1][self.names[j]]["landing"]
            r["duration"]["at_240"] = r["prefix"]["final_gain"] = .45
        self.assertEqual(check(False, self.parts)["attributed"], 11)

    def test_wrong_target(self):
        self.candidate["landing"]["first"]["indices"] = [5]
        with self.assertRaises(ValueError):
            check(False, self.parts)

    def test_duplicated_arm(self):
        self.names[3] = self.names[2]
        with self.assertRaises(ValueError):
            check(False, self.parts)

    def test_missing_history(self):
        self.main["edges"].pop("1:2")
        with self.assertRaises(ValueError):
            check(False, self.parts)


def change_lane(field, value):
    def reject(self):
        self.candidate[field] = value
        with self.assertRaises(ValueError):
            check(False, self.parts)
    return reject


for field, value in dict(pose=7, code=141, admissible=False, vetoes=["joint"], joint_limit_steps=1,
                         minimum_step=1321, minimum=.5, final_gain=.44, landing=None, initial_up=math.inf).items():
    setattr(Decisions, "test_invalid_"+field, change_lane(field, value))
