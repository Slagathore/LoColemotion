"""Unsolved prepared histories with real motor compilation, schedule checks and refusal tests."""

from contextlib import ExitStack
from copy import deepcopy
import io
import json
import math
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import mujoco

import creature_comparison as registry
import creature_native as native
import creature_prepared_turn as turn
import creature_turn_outcomes as outcomes
from creature_batch import bridge
from test_creature_batch import fixture, observation
from test_portable_search import _fixture


class Schedule(unittest.TestCase):
    def setUp(self):
        self.doc = turn.pool.read(turn.HERE / turn.ROUTE)

    def test_population(self):
        counts = []
        for role in turn.ROLES:
            contract = native.declaration(turn.HERE / turn.file(role))
            self.assertIs(registry.lane(contract), turn)
            self.assertEqual(native.controller_types(contract), (turn.Batch, turn.Cell))
            self.assertTrue(turn.spread.contact.enabled(contract))
            self.assertEqual(native.gates(contract)[-len(turn.GATES):], turn.GATES)
            self.assertEqual(tuple(v["id"] for v in contract["righting_spec"]["profiles"]), outcomes.NAMES)
            self.assertEqual(contract["seed"], 1061531)
            self.assertEqual(contract["outer_steps"], 74 if role == "route" else 1440)
            counts.append(len(contract["cells"]))
        self.assertEqual(counts, [8, 24, 24])

    def test_directions(self):
        self.assertEqual(turn.parameters("route", 1.45), turn.parameters("prepared_outward", 1.45))
        self.assertEqual(turn.parameters("route", -1.45), turn.parameters("prepared_inward", -1.45))
        for role in turn.ROLES[1:]:
            for a in (-1.45, 1.45):
                self.assertEqual(turn.parameters(role, a), turn.placed.parameters(role, a))

    def test_exposed_pilot(self):
        self.assertEqual(turn.population(True)["descriptors"], turn.population(False)["descriptors"][1:2])

    def test_only_prepared(self):
        for role in ("unknown", "reference_inward"):
            with self.assertRaises(ValueError):
                turn.parameters(role, -1.45)
        with self.assertRaises(ValueError):
            turn.parameters("prepared_inward", 0.)

    def test_no_gate_omission(self):
        self.assertEqual(turn.GATES[:-1], turn.placed.GATES)
        self.assertTrue(all(p.is_file() for p in turn.dependencies()))
        self.assertFalse(turn.design()["challenge_execution_authority"])

    def test_drift(self):
        for field, bad in (("seed", 0), ("loaded_role", "prepared_outward"), ("capture_mode", "compact_v1"),
                           ("release_authority", True), ("outer_steps", 73), ("maximum_worlds_per_batch", 8)):
            with self.assertRaises(ValueError):
                turn.validate(dict(self.doc, **{field: bad}))

    def test_shift_rule(self):
        for k in range(4):
            spec = turn.population(True)
            spec["profiles"][k]["half_period_steps"] += 1
            with self.assertRaises(ValueError):
                turn.righting.expand(spec)

    def test_substitution(self):
        spec = turn.population(True)
        spec["profiles"].reverse()
        with self.assertRaises(ValueError):
            turn.righting.expand(spec)

    def test_ordinary_brake_required(self):
        with self.assertRaises(ValueError):
            turn.righting.expand(dict(turn.population(True), schema_version=turn.righting.SCHEMA))

    def test_no_wrong_lane(self):
        doc = native.declaration(turn.HERE / turn.ROUTE)
        with self.assertRaises(ValueError):
            turn.righting.verify_expansion(dict(doc, study="loaded_reach_v1"))

    def test_reaction_groups(self):
        doc = native.declaration(turn.HERE / turn.ROUTE)
        for slot in (0, 4):
            self.assertTrue(turn.validates_capture(native.batch_contract(doc, list(range(slot, slot + 4)))))
        for bad in ([0,1], [1,2,3,4], [4,6,5,7], [0,1,2,6]):
            with self.assertRaises(ValueError):
                turn.validates_capture(native.batch_contract(doc, bad))

    def test_route_required(self):
        self.assertTrue(registry.requires_route(turn.declaration("prepared_outward")))
        with self.assertRaises(ValueError):
            turn.coverage(None, self.doc, dict(ok=False))

    def test_wrong_pilot(self):
        with self.assertRaises(ValueError):
            turn.coverage(None, turn.declaration("prepared_inward"), {})


class Timing(unittest.TestCase):
    def test_sign_pair(self):
        for x in (-.8, .8):
            self.assertAlmostEqual(turn.projection(dict(x=x, y=0., z=0., w=.6)), -.28)

    def test_unit(self):
        self.assertEqual(turn.projection(dict(x=0., y=0., z=0., w=1.)), 1.)

    def test_invalid(self):
        for y in (math.nan, math.inf, .8, True, None):
            with self.assertRaises(ValueError):
                turn.projection(dict(x=0., y=y, z=0., w=1.))

    def event(self, t=14, history=(.2, .3), current=.3, prior=False, mode=turn.EVENT):
        return turn.handoff(mode, t, history, current, prior)

    def test_brake_and_two_samples(self):
        for t in range(2, 14):
            self.assertIsNone(self.event(t=t))

    def test_plateau(self):
        self.assertEqual(self.event(), "turn")

    def test_maximum(self):
        self.assertEqual(self.event(71, (-.1, .1), .09), "turn")

    def test_receding(self):
        self.assertIsNone(self.event(history=(.3, .28), current=.2))

    def test_rising(self):
        self.assertIsNone(self.event(current=.30000000000000004))

    def test_flat(self):
        self.assertIsNone(self.event(history=(.3, .3)))

    def test_fallback(self):
        self.assertEqual(self.event(72), "deadline")

    def test_spent(self):
        self.assertEqual(self.event(72, prior=True), "latched")

    def test_fixed(self):
        self.assertIsNone(self.event(65, mode=turn.FIXED))
        self.assertEqual(self.event(66, mode=turn.FIXED), "fixed")

    def test_wrong_history(self):
        for k, v in ((0, (.1,)), (1, ()), (12, (.1, .2, .3)), (14, (.2, math.nan)), (True, ())):
            with self.assertRaises(ValueError):
                self.event(t=k, history=v)

    def test_reject_unavailable(self):
        with self.assertRaises(ValueError):
            self.event(mode=turn.prior.POLICY)


class Buffer:
    """Small read-only files in memory. No native data or evidence tree writes."""

    def __init__(self, items, prefix=""):
        self.items, self.prefix = items, prefix

    def __truediv__(self, part):
        return Buffer(self.items, self.prefix + "/" + part)

    def read_bytes(self):
        return self.items[self.prefix]

    def open(self, mode):
        if mode != "rb":
            raise AssertionError(mode)
        return io.BytesIO(self.read_bytes())


def packed(row):
    return json.dumps(row, allow_nan=False, separators=(",", ":")).encode() + b"\n"


def series(core, template, c, group):
    first = 4 * group
    batch = turn.Batch(core, c["cells"][first:first + 4], seed=c["seed"])
    try:
        fixtures = [fixture(cell.creature, template) for cell in batch.controllers]
        prefix = f"/native/batch_{group:03d}/"
        streams = {prefix + f"cell_{k}/creature.json": packed(cell.creature) for k, cell in enumerate(batch.controllers)}
        commands, traces, loads = [], [], []
        s = 1 if not group else -1
        pos = [0.] * 8
        hip = 2 if s > 0 else 0
        pos[hip], pos[hip + 4] = outcomes.f32(1.44), outcomes.f32(-1.44)
        for t in range(74):
            angle = s * (1.45 - .005 * min(t, 65 if s > 0 else 75))
            co, si = math.cos(angle/2), math.sin(angle/2)
            q = [0., 0., .2, outcomes.f32(co), outcomes.f32(si), 0., 0.] + pos
            vel = [0.] * 3 + [.25] + [0.] * 10
            obs = []
            for cell, f in zip(batch.controllers, fixtures, strict=True):
                o = observation(cell, f, t)
                for j, point in zip(o["state"]["ordered_joint_observations"], pos, strict=True):
                    j["position_rad"] = point
                o["state"]["base_pose_world"].update(orientation_xyzw=dict(x=si, y=0., z=0., w=co),
                                                     position_m=dict(x=0., y=.2, z=0.))
                obs.append(o)
            rows = batch.step(obs)
            for k, cmd in enumerate(rows):
                commands.append(packed(dict(cmd, cell=k, outer_step=t,
                                            native_observation=dict(qpos=q, qvel=vel, time_s=t/120))))
            for step in range(t * 5 + 1, t * 5 + 6):
                for k, cmd in enumerate(rows):
                    clock = dict(step=step, cell=k, time_s=step/600)
                    cp = dict(world=k, native_index=2*k, geom=[0,3], distance_m=0., position_m=[0.]*3, frame=[0.]*9)
                    traces.append(packed(dict(clock, backend="gpu", before_qpos=q, before_qvel=vel, qpos=q,
                                              qvel=vel, ctrl=list(map(outcomes.f32, cmd["native_targets"])),
                                              actuator_force_nm=[0.]*8, joint_force_nm=[0.]*8, contacts=[cp])))
                    loads.append(packed(dict(clock, sampling_stage="completed_step_before_next_prepare",
                                             generalized_constraint_force=[0.]*14,
                                             contacts=[dict(native_index=2*k, force_world=[0., 0., 1.])])))
        for name, items in zip(("controller", "trace", "reactions"), (commands, traces, loads), strict=True):
            streams[prefix + name + ".jsonl"] = b"".join(items)
        return streams
    finally:
        batch.close()


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ExitStack() as traps:
            for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
                traps.enter_context(patch.object(mujoco, name, side_effect=AssertionError("Unexpected physics")))
            cls.core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
            cls.template = _fixture(cls.core)["provider_request"]["state"]
            cls.c = native.declaration(turn.HERE / turn.ROUTE)
            cls.data = series(cls.core, cls.template, cls.c, 0) | series(cls.core, cls.template, cls.c, 1)
            cls.audit = dict(ok=True, synthetic=False, gpu_worlds=8, controller_rows_replayed=592,
                             native_rows_verified=2960, reader_world_build_count=0,
                             readback=dict(reference_observations_checked=592),
                             contact_reactions=dict(samples_verified=2960, controller_input=False),
                             batches=[dict(batch_id=f"batch_{i:03d}", cell_indices=list(range(4*i, 4*i+4)))
                                      for i in range(2)],
                             metrics=[dict(terminal_upright_dwell_steps=0, longest_upright_dwell_steps=0,
                                           joint_limit_violation_steps=0) for _ in range(8)],
                             assessment=dict(episodes=[dict(cell_id=z["cell_id"], eligible=False, failure_codes=[])
                                                       for z in cls.c["cells"]]))
            cls.samples = outcomes.panel(Buffer(cls.data), cls.c, cls.audit)

    def changed(self, path, line, patch_fields):
        files = self.data.copy()
        name = "/native/batch_000/" + path + ".jsonl"
        rows = files[name].splitlines(keepends=True)
        v = json.loads(rows[line])
        patch_fields(v)
        rows[line] = packed(v)
        files[name] = b"".join(rows)
        with self.assertRaises(ValueError):
            outcomes.panel(Buffer(files), self.c, self.audit)

    def test_pilot_complete(self):
        proof = turn.coverage(Buffer(self.data), self.c, self.audit)
        self.assertEqual(proof["releases"], [[66, 66, 72, 72], [72, 66, 72, 72]])
        self.assertEqual(proof["differences"][0]["0:3"]["first"]["ctrl"], 331)
        self.assertFalse(proof["terminal_evidence"])

    def test_no_cross_cell_history(self):
        self.assertEqual(self.samples[1]["edges"]["0:3"], dict(first={}, delivered=True))
        self.assertEqual(self.samples[0]["edges"]["0:1"], dict(first={}, delivered=True))

    def test_changed_clock(self):
        self.changed("controller", 12, lambda row: row.update(outer_step=4))

    def test_changed_observation(self):
        self.changed("controller", 4*64, lambda row: row["resolution"]["turn"].update(dot=.12))

    def test_changed_reason(self):
        self.changed("controller", 4*66, lambda row: row["resolution"]["turn"].update(reason="fixed"))

    def test_changed_history(self):
        self.changed("controller", 4*66, lambda row: row["resolution"]["turn"].update(prior=[]))

    def test_changed_arm(self):
        self.changed("controller", 1, lambda row: row["binding"].update(candidate_id=turn.EVENT))

    def test_swapped_arm(self):
        self.changed("controller", 1, lambda row: row.update(cell=0))

    def test_changed_brake(self):
        self.changed("controller", 0, lambda row: row["resolution"].update(brief_brake=False))

    def test_missing_command(self):
        self.changed("controller", 4*66, lambda row: row["native_targets"].pop())

    def test_wrong_solver_input(self):
        self.changed("trace", 0, lambda row: row.update(ctrl=[1.] * 8))

    def test_changed_reaction(self):
        self.changed("reactions", 0, lambda row: row["contacts"][0].update(native_index=4))

    def test_uncovered(self):
        with self.assertRaises(ValueError):
            turn.rehearsal(self.samples[:1])

    def test_reused_sign(self):
        with self.assertRaises(ValueError):
            turn.rehearsal(self.samples[:1] * 2)

    def test_clamped(self):
        panel = deepcopy(self.samples)
        del panel[0]["edges"]["0:3"]["first"]["ctrl"]
        with self.assertRaises(ValueError):
            turn.rehearsal(panel)

    def test_wrong_rate(self):
        self.changed("controller", 1, lambda row: row["native_observation"].update(qvel=[0.] * 14))

    def test_missing_replay(self):
        with self.assertRaises(ValueError):
            turn.coverage(Buffer(self.data), self.c, dict(self.audit, controller_rows_replayed=591))

    def test_controller_memory(self):
        batch = turn.Batch(self.core, self.c["cells"][:2], seed=1061531)
        self.addCleanup(batch.close)
        a, b = batch.controllers
        o = observation(a, fixture(a.creature, self.template), 0)
        o["state"]["base_pose_world"]["orientation_xyzw"] = dict(x=0., y=0., z=0., w=1.)
        o["state"]["base_pose_world"]["position_m"]["y"] = 1.
        before = deepcopy(o)
        row = a.plan(o)
        self.assertEqual(a.recent, ())
        self.assertEqual(row["resolution"]["turn"]["reason"], "upright")
        self.assertEqual(o, before)
        a.commit(row)
        self.assertEqual(a.recent, (1.,))
        self.assertEqual(b.recent, ())
        with self.assertRaises(ValueError):
            a.commit(row)
        self.assertEqual(a.step_index, 1)

    def test_censored(self):
        self.assertTrue(all(item["window"] == 10 for p in self.samples for item in p["cells"]))
        with self.assertRaises(ValueError):
            outcomes.grade(dict.fromkeys(turn.ROLES[1:], self.samples * 3))


def positive():
    groups = {}
    for role in outcomes.GROUPS:
        toward = role == outcomes.GROUPS[0]
        groups[role] = []
        for i in range(6):
            affected = i // 2 == 1 and not toward
            cells = []
            for k in range(4):
                z = outcomes.initial(i//2, k, -1.45 if i % 2 else 1.45, toward)
                lost = (k == 3 and affected) or k == 2
                early = k == 1 or (k == 0 and affected)
                z.update(decisions=1440, samples=7200, window=360, terminal=0 if lost else 300,
                         longest=300, eligible=not lost, gaps=int(lost), first_gap=573 if lost else None,
                         brake=0 if k == 2 else 12, release=66 if early else 72,
                         reason=("turn" if k == 0 else "fixed") if early else "deadline")
                cells.append(z)
            edges = {}
            for a, b in outcomes.PAIRS:
                tick = 1 if 2 in (a, b) else 331 if cells[a]["release"] != cells[b]["release"] else None
                edges[f"{a}:{b}"] = dict(first=dict(ctrl=tick, target=tick) if tick else {}, delivered=True)
            groups[role].append(dict(cells=cells, edges=edges))
    return groups


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.data = positive()
        self.packet = self.data["prepared_outward"][2]
        self.cell = self.packet["cells"][0]

    def grade(self):
        return outcomes.grade(self.data)

    def test_positive_mechanism_insufficient_bodies(self):
        result = self.grade()
        self.assertTrue(result["event"]["supported"] and result["fixed"]["supported"])
        self.assertTrue(result["records"]["0:2"]["terminal_lead"])
        self.assertEqual(result["records"]["0:3"]["body_changes"], [0, 1, 0])
        self.assertFalse(result["terminal_lead"] or result["event_over_fixed"])

    def test_first_gap(self):
        self.cell.update(first_gap=361, gaps=1)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_last_torso(self):
        self.cell.update(first_torso=720, torsos=1)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_recovery_not_sustained(self):
        self.cell.update(eligible=False, terminal=299)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_lost_success(self):
        self.data["prepared_inward"][4]["cells"][0].update(eligible=False, terminal=0)
        result = self.grade()
        self.assertEqual(result["records"]["0:3"]["losses"], [8])
        self.assertFalse(result["event"]["supported"])

    def test_missing_premise(self):
        self.packet["cells"][3].update(gaps=0, first_gap=None)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_pre_delivery_drift(self):
        self.packet["edges"]["0:3"] = dict(first=dict(ctrl=331, target=331, state=22), delivered=False)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_same_tick_prepared(self):
        self.assertFalse(outcomes.delivery(dict(target=331, ctrl=331, incoming=331), 7200))

    def test_same_tick_response(self):
        self.assertTrue(outcomes.delivery(dict(target=331, ctrl=331, state=331), 7200))

    def test_unchanged_target(self):
        self.assertFalse(outcomes.delivery(dict(state=178), 7200))

    def test_signed_zero(self):
        e = {f"{a}:{b}": dict(first={}) for a, b in outcomes.PAIRS}
        outcomes.firsts(e, [dict(ctrl=[v] * 8) for v in (-0., 0., 1., 2.)], 331)
        self.assertEqual(e["0:1"]["first"], {"ctrl_signed_zero": 331})
        self.assertFalse(outcomes.delivery(e["0:1"]["first"], 7200))

    def test_late_response(self):
        self.packet["edges"]["0:3"]["first"].update(ctrl=361, target=361)
        self.assertFalse(self.grade()["event"]["supported"])

    def test_crossing_veto(self):
        self.cell.update(violations=1, eligible=False)
        self.assertFalse(self.grade()["records"]["0:2"]["terminal_lead"])

    def test_timing_is_separate(self):
        self.packet["cells"][1].update(first_gap=400, gaps=7)
        result = self.grade()
        self.assertTrue(result["event"]["supported"])
        self.assertFalse(result["fixed"]["supported"] or result["event_over_fixed"])

    def test_forged_result(self):
        self.cell.update(violations=1)
        with self.assertRaises(ValueError):
            self.grade()

    def test_action_relabelled(self):
        self.packet["edges"]["0:3"]["first"].update(ctrl=332)
        with self.assertRaises(ValueError):
            self.grade()

    def test_condition_order(self):
        self.data["prepared_outward"].reverse()
        with self.assertRaises(ValueError):
            self.grade()

    def test_missing_pair(self):
        del self.packet["edges"]["0:1"]
        with self.assertRaises(ValueError):
            self.grade()
