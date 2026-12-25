"""Zero-world controller, assignment and binding tests for the prepared motion sweep."""

from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

import check_creature_tuck_motion as second
from creature_batch import bridge
import creature_contact_reactions as forces
import creature_comparison as comparison
import creature_native as native
import creature_tuck_motion as trial


def issue(role="route"):
    return native.declaration(trial.HERE/trial.file(role))


def bindings(c):
    return [dict(trial.checked(d)["binding"], cell_id=d["cell_id"], candidate_id=d["profile"]["id"])
            for d in c["cells"]]


def input_for(cell, q, t):
    bound = cell.binding
    joints = [dict(joint_id=key, position_rad=pos, velocity_rad_s=0.)
              for key, pos in zip(cell.creature["spec"]["ordered_joints"], q[7:], strict=True)]
    w, x, y, z = q[3:7]
    state = dict(semantic_step=t, sample_time_s=t*bridge.CONTROLLER_DT_S, ordered_joint_observations=joints,
                 base_pose_world=dict(position_m=dict(x=q[0], y=q[2], z=-q[1]),
                                      orientation_xyzw=dict(x=x, y=z, z=-y, w=w)))
    return dict(cell_id=cell.cell_id, descriptor_sha256=bound["descriptor_sha256"],
                model_xml_sha256=bound["model_xml_sha256"], state=state, stability={}, kinematics={})


class Schedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = issue()
        cls.path = Path(os.environ["QUADRUPED_TEST_CORE"])
        cls.core = bridge.LocomotionCore(cls.path)

    def test_original_gate(self):
        gates = native.gates(self.route)
        self.assertEqual((len(gates), sum(x[2] for x in gates)), (29, 518))
        self.assertEqual(len({x[0] for x in gates}), len(gates))

    def test_same_sources_for_all_roles(self):
        paths = set(trial.dependencies())
        for role in trial.ROLES:
            self.assertIn(trial.HERE / trial.file(role), paths)
        self.assertTrue(all(path.is_file() for path in paths))

    def test_ungraded_pilot(self):
        self.assertEqual(len(self.route["cells"]), 16)
        self.assertEqual([c["code"] for c in self.route["cells"]], [None, 0, 121, 242]*4)
        self.assertFalse(comparison.requires_route(self.route))

    def test_independent_assignment(self):
        for role in trial.ROLES:
            c = issue(role)
            second.crosscheck_schedule(c, bindings(c))
            self.assertEqual(comparison.requires_route(c), role != "route")

    def test_independent_policy(self):
        for i, case in enumerate(second.cases()):
            for code in [None, *range(243)]:
                self.assertEqual(trial.program(code, case["limb"]), second.policy(case, code))
            self.assertEqual(case, trial.prepared()[i])

    def test_every_code_once(self):
        for role in trial.ROLES[1:]:
            indices = trial.assignments(role)
            self.assertEqual([slot for _, slot, code in indices if code is None],
                             [0, 21, 42, 63, 84, 105, 126, 147, 168, 189, 210, 231, 255])
            self.assertEqual(sorted(v for _, _, v in indices if v is not None), list(range(243)))
            self.assertIsNotNone(indices[252][-1])

    def test_order_changes_between_poses(self):
        orders = [tuple(v for _, _, v in trial.assignments(role)) for role in trial.ROLES[1:]]
        self.assertEqual(len(set(orders)), 4)

    def test_expansion_not_repeatable(self):
        with self.assertRaises(ValueError):
            trial.expand(deepcopy(self.route))

    def test_reaction_ownership(self):
        self.assertTrue(forces.enabled(self.route))
        with self.assertRaises(ValueError):
            forces.enabled(dict(self.route, study="prepared_turn_v1"))

    def test_stripped_lane(self):
        c = deepcopy(self.route)
        del c["study"]
        with self.assertRaises(ValueError):
            comparison.lane(c)
        with self.assertRaises(ValueError):
            forces.enabled(c)

    def test_forged_file_identity(self):
        c = dict(campaign_id="other")
        with self.assertRaises(ValueError):
            comparison.validate(c, trial.HERE/trial.ROUTE)

    def test_wrong_path(self):
        with self.assertRaises(ValueError):
            comparison.validate(trial.declaration("route"), trial.HERE/trial.file("rear_near"))

    def test_role_gate(self):
        with self.assertRaises(ValueError):
            trial.assignments("reserved")

    def test_declaration_matches_file(self):
        for key in trial.ROLES:
            self.assertTrue(second.strict(trial.declaration(key), json.loads((trial.HERE/trial.file(key)).read_bytes())))

    def test_physics_disabled(self):
        pre = native.preflight(self.route, self.path)
        self.assertEqual((pre["world_build_count"], pre["solver_steps"]), (0, 0))
        self.assertEqual([v["cell_indices"] for v in pre["batches"]],
                         [list(range(4*i, 4*i+4)) for i in range(4)])

    def test_no_mixed_batches(self):
        c = issue("rear_near")
        groups = native.partition(c, bindings(c))
        self.assertEqual(len(groups), 64)
        self.assertEqual([i for group in groups for i in group["cell_indices"]], list(range(256)))
        for group in groups:
            part = native.batch_contract(c, group["cell_indices"])
            self.assertTrue(forces.enabled(part))
            self.assertEqual(len(part["cells"]), 4)

    def test_wrong_seed(self):
        with self.assertRaises(ValueError):
            trial.Cell(self.core, self.route["cells"][1], trial.SEED-1)

    def test_swapped_role(self):
        c = deepcopy(self.route)
        c["cells"][0], c["cells"][4] = c["cells"][4], c["cells"][0]
        with self.assertRaises(ValueError):
            second.crosscheck_schedule(c, bindings(c))

    def test_binding_crossed(self):
        b = bindings(self.route)
        b[0], b[4] = b[4], b[0]
        with self.assertRaises(ValueError):
            second.crosscheck_schedule(self.route, b)

    def test_prepared_models(self):
        batch = trial.Batch(self.core, self.route["cells"], seed=trial.SEED)
        try:
            models = [v.creature for v in batch.controllers]
            q, v = native.initial_arrays(models, self.route)
            self.assertEqual(q.shape, (16, 15))
            self.assertFalse(v.any())
            for i, body in enumerate(models):
                self.assertNotIn("recovery_compilation", body)
                self.assertEqual(body["binding"], second.cases()[i//4]["binding"])
                self.assertEqual(sum(abs(u) > 0 for u in q[i, 7:]), 1)
        finally:
            batch.close()

    def test_three_clocks_and_brakes(self):
        for index, d in enumerate(self.route["cells"]):
            cell = trial.Cell(self.core, d, seed=trial.SEED)
            try:
                case = trial.checked(d)
                q = trial.impact.reset(cell.creature, case)[0]
                previous = [0.]*8
                for t in range(48):
                    out = cell.step(input_for(cell, q, t))
                    previous, _ = second.independent_motor(out, q, second.policy(case, d["code"]),
                                                           t, previous, cell.creature)
                    self.assertEqual(any(previous), bool(index%4))
            finally:
                cell.close()

    def test_first_breach_guard(self):
        d = self.route["cells"][1]
        cell = trial.Cell(self.core, d, seed=trial.SEED)
        try:
            q = trial.impact.reset(cell.creature, trial.checked(d))[0]
            q[7] = -.721
            out = cell.step(input_for(cell, q, 0))
            self.assertTrue(out["resolution"]["observed_joint_limit_breaches"][0])
            self.assertGreaterEqual(out["native_targets"][0], 0.)
        finally:
            cell.close()

    def test_motor_corruption(self):
        cell = trial.Cell(self.core, self.route["cells"][1], seed=trial.SEED)
        try:
            q = trial.impact.reset(cell.creature, trial.prepared()[0])[0]
            out = cell.step(input_for(cell, q, 0))
            out["native_targets"][3] += .01
            with self.assertRaises(ValueError):
                second.independent_motor(out, q, cell.candidate, 0, [0.]*8, cell.creature)
        finally:
            cell.close()

    def test_unsupported_program(self):
        for value in (True, -1, 243, .01):
            with self.assertRaises(ValueError):
                trial.program(value, 0)
        with self.assertRaises(ValueError):
            trial.program(10, 1)


def changed_plan(key, value):
    def check(self):
        c = trial.declaration("route")
        c[key] = value
        with self.assertRaises(ValueError):
            trial.validate(c)
    return check


def changed_cell(key, value):
    def check(self):
        d = deepcopy(self.route["cells"][1])
        d[key] = value
        with self.assertRaises(ValueError):
            trial.checked(d)
    return check


for name, update in dict(seed=1062513, study="prepared_turn_v1", capture_mode="compact_v1",
                         mode="development_discovery", maximum_worlds_per_batch=8, tuck_reactions={},
                         readback=dict(mode="shared_snapshot", reference_check=False), batch_partition="single",
                         outer_steps=47, safety_controls=[], training_data_authority=True, minimum_free_storage_bytes=0,
                         post_worker={}, righting_spec={}, ledger_scope={}, timestep_s=.01).items():
    setattr(Schedule, "test_decline_"+name, changed_plan(name, update))

for name, update in dict(cell_id="stale", pose=1, slot=True, code=False, profile={},
                         motor_effectiveness=[.7]*8, descriptor={}, role="rear_side").items():
    setattr(Schedule, "test_decline_cell_"+name, changed_cell(name, update))


class Sequence(unittest.TestCase):
    def setUp(self):
        self.entry = dict(source_commit="a", source_status=[], ok=True, synthetic=False, physical_started=True,
                          source_runtime_unchanged=True, zero_world_gate_passed=True, audit=dict(ok=True),
                          bindings={"example": 1}, contract=dict(tuck_role="route", study=trial.STUDY))
        self.route = {"route": ("pilot", "f"*64, self.entry)}

    def test_order(self):
        self.assertEqual(trial.prior_roles("route", {}, "a", self.entry["bindings"]), {})
        result = trial.prior_roles("front_near", self.route, "a", self.entry["bindings"])
        self.assertEqual(result["route"]["owner"], "pilot")

    def test_consumed(self):
        with self.assertRaises(ValueError):
            trial.prior_roles("route", self.route, "a", self.entry["bindings"])

    def test_lost_panel(self):
        with self.assertRaises(ValueError):
            trial.prior_roles("front_side", self.route, "a", self.entry["bindings"])

    def test_dirty(self):
        self.entry["source_status"] = [" M changed.py"]
        with self.assertRaises(ValueError):
            trial.prior_roles("front_near", self.route, "a", self.entry["bindings"])

    def test_changed_source(self):
        with self.assertRaises(ValueError):
            trial.prior_roles("front_near", self.route, "b", self.entry["bindings"])

    def test_changed_runtime(self):
        with self.assertRaises(ValueError):
            trial.prior_roles("front_near", self.route, "a", {"example": 0})

    def test_failed_owner(self):
        self.entry["ok"] = False
        with self.assertRaises(ValueError):
            trial.prior_roles("front_near", self.route, "a", self.entry["bindings"])

    def test_different_pilot(self):
        earlier = dict(self.entry, contract=dict(tuck_role="front_near", study=trial.STUDY),
                       comparison_route_prerequisite=dict(archive_relative_path="other", receipt_sha256="f"*64))
        with self.assertRaises(ValueError):
            trial.prior_roles("front_side", dict(self.route, front_near=("group", "f"*64, earlier)),
                              "a", self.entry["bindings"])
