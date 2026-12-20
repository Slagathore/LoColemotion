"""Synthetic positive and refusal controls for a monitored, unstepped CPU reader."""

from pathlib import Path
import io
import json
import os
import unittest
from unittest.mock import patch
import uuid

import creature_point_history as history
import creature_point_native as worker
import creature_point_permit as permit
import creature_control_points as study
from test_creature_control_points import simulated


def frame():
    # A vertical load acts one metre along +x from the root. The normal
    # produces -2 about y at the root and -1 at the center of mass.
    pose = [0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0] + [0.0] * 8
    contact = dict(
        native_index=0,
        world=0,
        geom=[0, 3],
        position_m=[1.0, 0.0, 0.0],
        distance_m=-0.01,
        frame=[0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
    )
    sample = dict(index=0, dim=3, address=0, wrench=[2.0, 0.0, 0.0, 0.0, 0.0, 0.0], friction=[0.5] * 5)
    return dict(
        contacts=[contact],
        reactions=[sample],
        constraint=[2.0, 0.0, 0.0],
        nefc=3,
        center_of_mass=[0.5, 0.0, 1.0],
        qfrc_constraint=[0.0, 0.0, 2.0, 0.0, -2.0, 0.0] + [0.0] * 8,
        ctrl=[0.0] * 8,
        qpos=pose[:],
        before_qpos=pose[:],
        before_qvel=[0.0] * 14,
        qvel=[0.0] * 14,
        joint_force_nm=[0.0] * 8,
        actuator_force_nm=[0.0] * 8,
        sensors=[0.0] * 16,
        joint_generalized=[0.0] * 14,
        stage="completed_step_before_next_prepare",
        step=1,
        time_s=1.0 / 600.0,
        warnings=[0] * 7,
    )


class Samples(unittest.TestCase):
    def setUp(self):
        self.feet = {3, 5, 7, 9}
        self.row = frame()
        self.spec = dict(force_ranges=[[-1.0, 1.0]] * 8, velocity_gains=[2.0] * 8)
        morph = dict(joints=[dict(lower_limit_rad=-1.0, upper_limit_rad=1.0)] * 8)
        self.c = dict(
            spec=self.spec,
            compiled=dict(
                morphology=dict(morphology_spec=morph), geometry=dict(initial_torso_center_y_m=1.0)
            ),
        )
        self.prior = dict(qpos=self.row["before_qpos"][:], qvel=[0.0] * 14, time_s=0.0)

    def check(self):
        return history.solve(self.row, 1, self.prior, [0.0] * 8, self.c, self.feet)

    def reject(self):
        with self.assertRaises(ValueError):
            self.check()

    def test_signed_moment(self):
        z = self.check()
        self.assertEqual(z["positive"], {3})
        self.assertEqual(z["net"].tolist(), [0.0, 0.0, 2.0])
        self.assertEqual(z["torque"][1].tolist(), [0.0, -1.0, 0.0])
        self.assertFalse(z["valid"])

    def test_reversed_pair(self):
        self.row["contacts"][0].update(geom=[3, 0], frame=[0.0, 0.0, -1.0, 1.0, 0.0, 0.0, 0.0, -1.0, 0.0])
        self.assertEqual(self.check()["positive"], {3})

    def test_torsional_component(self):
        self.row["reactions"][0].update(dim=4, wrench=[2.0, 0.0, 0.0, 0.5, 0.0, 0.0])
        self.row.update(nefc=4, constraint=[2.0, 0.0, 0.0, 0.5])
        self.row["qfrc_constraint"][5] = 0.5
        self.assertEqual(self.check()["torque"][1].tolist(), [0.0, -1.0, 0.5])

    def test_rotation_local_to_world(self):
        v = history.quat_vector([0.5, 0.5, 0.5, 0.5], [0.0, 1.0, 0.0])
        self.assertEqual(v.tolist(), [0.0, 0.0, 1.0])

    def test_geometric_without_load(self):
        self.row["reactions"][0].update(address=-1, wrench=[0.0] * 6)
        self.row.update(nefc=0, constraint=[], qfrc_constraint=[0.0] * 14)
        z = self.check()
        self.assertEqual(z["at_floor"], {3})
        self.assertEqual(z["positive"], set())

    def test_constraint_word(self):
        self.row["constraint"][0] = 2.0001
        self.reject()

    def test_missing_constraint_source(self):
        self.row["reactions"][0]["address"] = -1
        self.reject()

    def test_wrong_application_point(self):
        self.row["contacts"][0]["position_m"][0] = 0.0
        self.reject()

    def test_duplicated_constraint(self):
        self.row["contacts"].append(dict(self.row["contacts"][0], native_index=1))
        self.row["reactions"].append(dict(self.row["reactions"][0], index=1))
        self.reject()

    def test_bad_frame(self):
        self.row["contacts"][0]["frame"][1] = 0.2
        self.reject()

    def test_unreported_reaction(self):
        self.row["reactions"].clear()
        self.reject()

    def test_sampled_work(self):
        self.row["before_qvel"][6:8] = [-0.75, 0.125]
        self.row["qpos"][7:9] = [0.5, 0.5]
        self.row["joint_force_nm"][:2] = self.row["actuator_force_nm"][:2] = [1.0, -0.25]
        self.row["joint_generalized"][6:8] = [1.0, -0.25]
        self.row["sensors"][:4] = [1.0, 1.0, -0.25, -0.25]
        self.assertEqual(history.motor(self.row, [0.0] * 8, self.spec), (0.375, 0.5, -0.125, 1))

    def test_sensor_mismatch(self):
        self.row["sensors"][3] = 1.0
        self.reject()

    def test_invalid_target(self):
        self.row["ctrl"][0] = 0.00001
        self.reject()

    def test_warning(self):
        self.row["warnings"][-1] = 1
        self.reject()

    def test_nonfinite_reaction(self):
        self.row["reactions"][0]["wrench"][0] = float("nan")
        self.reject()

    def test_pose_discontinuity(self):
        self.row["before_qpos"][0] = 1.0e-14
        self.reject()

    def test_stale_sample(self):
        self.row["time_s"] = 0.0
        self.reject()

    def test_crossing_recorded(self):
        self.row["qpos"][8] = 1.01
        self.assertEqual(self.check()["out"], [1])

    def test_duplicate_word(self):
        with self.assertRaises(ValueError):
            history.unique([("id", 1), ("id", 1)])

    def test_negative_zero(self):
        self.assertFalse(history.equal([0.0], [-0.0]))
        first = {}
        history.earlier(first, "motor", 1, [0.0], [-0.0])
        history.earlier(first, "motor", 2, [1.0], [2.0])
        self.assertEqual(first, {"motor": 1})

    def test_stream_cap(self):
        buf = io.BytesIO()
        buf.seek(2**28)
        with self.assertRaises(ValueError):
            worker.append(buf, {"step": 0})
        self.assertEqual(buf.getvalue(), b"")

    def test_incomplete_line(self):
        path = Path(os.environ["EXPLORER_TEST_OUTPUT"]) / ("line-" + uuid.uuid4().hex)
        worker.exclusive(path, b"{}")
        with self.assertRaises(ValueError):
            next(history.stream(path))
        with self.assertRaises(FileExistsError):
            worker.exclusive(path, b"{}")


class PermissionAndCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = permit.load(permit.PLAN)
        cls.rows = study.schedule(study.records(), True, simulated)["reports"]

    def setUp(self):
        self.gate = dict(
            source_commit="test",
            plan_sha256=permit.sha(permit.PLAN),
            safety_controls={n: k for n, _, k in permit.GATES},
            zero_world_gate_passed=True,
            physical_started=False,
            preflight=dict(worlds=0, solver_steps=0, profiles=90, anchors=50),
            runtime_sha256=self.plan["runtime_sha256"],
            source_runtime_unchanged=True,
            model_trained=False,
            physical_acceptance_authority=False,
            training_data_authority=False,
            release_authority=False,
        )
        self.details = {
            r["cell"]: dict(
                stages={
                    a: dict(at=k, solves=n)
                    for a, k, n in (("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600))
                },
                boundaries={
                    a: dict(first_solve=t) for a, t in (("active", 1), ("brake", 1681), ("stand", 1801))
                },
                first=dict(withdrawal=0, upright=0, contact_feedback=3),
            )
            for r in self.rows
        }

    def test_design(self):
        permit.validate_design(self.plan)
        permit.gate_result(self.gate, "test", self.plan)
        self.assertEqual(permit.total(True), (19, 5886, 29430))
        self.assertEqual(permit.total(False), (136, 65280, 326400))

    def test_lost_control(self):
        self.gate["safety_controls"].pop("point-search")
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "test", self.plan)

    def test_probe_cannot_step(self):
        self.gate["preflight"]["solver_steps"] = 1
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "test", self.plan)

    def test_preflight_all_centers(self):
        self.gate["preflight"]["profiles"] = 89
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "test", self.plan)

    def test_reject_different_scope(self):
        for key, bad in dict(
            bodies=[0, 1, 2, 3],
            route_worlds=18,
            steps=481,
            release_authority=True,
            seed=1061229,
            training_data_authority=True,
        ).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                permit.validate_design(dict(self.plan, **{key: bad}))

    def test_clean_route(self):
        self.assertTrue(history.coverage(self.rows, self.details)["complete"])

    def test_missing_withdrawal(self):
        for v in self.details.values():
            del v["first"]["withdrawal"]
        with self.assertRaises(ValueError):
            history.coverage(self.rows, self.details)

    def test_no_feedback(self):
        for v in self.details.values():
            del v["first"]["contact_feedback"]
        with self.assertRaises(ValueError):
            history.coverage(self.rows, self.details)

    def test_dropped_brake(self):
        self.details[self.rows[-1]["cell"]]["stages"]["brake"]["solves"] -= 5
        with self.assertRaises(ValueError):
            history.coverage(self.rows, self.details)

    def test_late_stand(self):
        self.details[self.rows[-1]["cell"]]["boundaries"]["stand"]["first_solve"] += 1
        with self.assertRaises(ValueError):
            history.coverage(self.rows, self.details)

    def test_external_invocation(self):
        with patch.object(permit.jobs, "current_in_job", return_value=False), self.assertRaises(ValueError):
            permit.authorize(permit.ARCHIVE / "unused", "unused", True)

    def test_not_a_route_review(self):
        for name in ("", "../other", "sdk2-control-points-v1-verification-" + "0" * 32):
            with self.assertRaises(ValueError):
                permit.linked_route(self.plan, "test", name)

    def test_manual_gate_mismatch(self):
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "old", self.plan)

    def test_no_feedback_authority(self):
        self.gate["training_data_authority"] = True
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "test", self.plan)

    def test_delivered_claim_only(self):
        self.gate["physical_started"] = True
        with self.assertRaises(ValueError):
            permit.gate_result(self.gate, "test", self.plan)

    def test_reversed_readback(self):
        grade = dict(
            ok=True,
            cells=19,
            controls=5886,
            steps=29430,
            reader_worlds=0,
            reader_steps=0,
            physical_acceptance_authority=False,
            release_authority=False,
            training_data_authority=False,
            coverage=dict(complete=True),
            comparison=None,
            pairs=[dict(grade_equal=True, first={}) for _ in range(2)],
        )
        permit.check_result(grade, True)
        grade["pairs"][0]["first"] = {"ctrl": 1}
        with self.assertRaises(ValueError):
            permit.check_result(grade, True)

    def test_pin(self):
        with self.assertRaises(ValueError):
            permit.checked(
                permit.ROOT,
                dict(
                    path=permit.PLAN.relative_to(permit.ROOT).as_posix(),
                    sha256="f" * 64,
                    byte_length=permit.PLAN.stat().st_size,
                ),
            )


class SecondRead(unittest.TestCase):
    """Independent sampling, veto, reranking and margin checks."""

    def setUp(self):
        import check_creature_point_history as other

        self.other = other
        self.groups = [self.pair(i, 10.0 * (i + 1)) for i in range(3)]

    def pair(self, key, peak):
        return [
            dict(
                program=key,
                sign=s,
                eligible=False,
                terminal=0,
                peak=peak,
                finish=0.0,
                positive_j=100.0,
                crossings=0,
                nonconvergence=0,
            )
            for s in (1, -1)
        ]

    def test_sampling(self):
        x = self.other
        for b in (*x.PHYSICAL, 2):
            candidates = x.sample(b, 0, x.NOMINAL)
            self.assertEqual(candidates, json.loads(x.encode(study.neighborhood(b, 0, study.NOMINAL))))
            for c in candidates:
                a = x.sample(b, 1, c)
                self.assertEqual(a, json.loads(x.encode(study.neighborhood(b, 1, c))))

    def test_secondary_ranking(self):
        self.assertEqual(self.other.select(self.groups), 2)
        self.groups[2][0]["peak"] = 0
        self.assertEqual(self.other.select(self.groups), 1)
        self.groups[0][1].update(eligible=True, terminal=300)
        self.assertEqual(self.other.select(self.groups), 0)

    def test_same_program_rejection(self):
        more = [self.pair(i, i + 1) for i in (2, 3, 4)]
        more[0][0]["crossings"] = 1
        self.assertEqual(self.other.select(self.groups + more), 1)

    def test_secondary_unavailable(self):
        for g in self.groups:
            g[1]["nonconvergence"] = 1
        self.assertIsNone(self.other.select(self.groups))

    def test_missing_sign(self):
        for value in (self.groups[:2], [self.groups[0][:1], *self.groups[1:]]):
            with self.assertRaises(ValueError):
                self.other.select(value)

    def test_stable_cost_tie(self):
        rows = [self.pair(i, 6.0) for i in range(3)]
        self.assertEqual(self.other.select(rows), 0)
        rows[1][1]["positive_j"] -= 1.0
        self.assertEqual(self.other.select(rows), 1)

    def test_secondary_margin(self):
        r = self.other
        left = self.pair("L", 15.0)
        right = self.pair("R", 10.0)
        ref = [self.pair(a, 10.0) for a in r.ANCHORS]
        self.assertTrue(r.forecast(left, right, ref)["advantage"])
        ref[-1][1]["peak"] += 1.0e-8
        self.assertFalse(r.forecast(left, right, ref)["advantage"])
        self.assertFalse(r.forecast(None, right, ref)["selected"])
        self.assertFalse(r.forecast(left, None, ref)["advantage"])

    def test_secondary_loss(self):
        a, b, c = self.groups
        a[0]["eligible"] = True
        decision = self.other.forecast(c, b, [a])
        self.assertTrue(decision["regression"])
        self.assertFalse(decision["advantage"])
        b[0]["peak"] = b[1]["peak"] = 35.0
        self.assertFalse(self.other.forecast(c, b, [a])["beats_other"])

    def test_program_digest(self):
        x = self.other
        nominal = x.NOMINAL
        self.assertNotEqual(x.body_hash(nominal), x.body_hash(nominal[::-1]))
        self.assertEqual(x.body_hash(nominal), study.content_digest(study.NOMINAL))


if __name__ == "__main__":
    unittest.main()
