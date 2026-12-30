"""No-world controls for the shared CPU owner, numerical joins and replay."""

from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import io
import math
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import mujoco
from creature_batch import bridge
import creature_cpu_contrasts as clocks
import creature_cpu_history as history
import creature_cpu_readback as proof
import creature_cpu_reconstruction as second
import creature_cpu_scoring as scoring
import creature_cpu_solver as solver
import creature_cpu_trials as setup
import creature_drive_permit as guard
import creature_point_native as native
from creature_point_history import encode
from test_creature_batch import fixture, observation
from test_portable_search import _fixture


class Owner(unittest.TestCase):
    def test_dispatch(self):
        for trial in setup.TRIALS:
            for route in (True, False):
                name = trial.name(route)
                self.assertIs(guard.select(name), trial)
                self.assertIs(native.authority(name), guard)

    def test_unknown(self):
        for trial in setup.TRIALS:
            with self.assertRaises(ValueError):
                guard.select(trial.name(False) + "-retry")

    def test_applicable_gates(self):
        for trial in setup.TRIALS:
            gates = guard.gates(trial)
            self.assertEqual(gates[:len(guard.gates(guard.easing))], guard.gates(guard.easing))
            self.assertIn(("panel-containment", "test_contact_sequence_containment_v2", 1), gates)
            self.assertIn(trial.controls, gates)
            self.assertIn(setup.CORE_CONTROLS, gates)
            self.assertTrue(all(count > 0 for _, _, count in gates))

    def test_published_inputs(self):
        for trial in setup.TRIALS:
            self.assertTrue(all((setup.ROOT / p).is_file() for p in setup.bound_sources(trial)))

    def test_fresh_order(self):
        for trial, reader in zip(setup.TRIALS, (proof.SEEK, proof.ARRIVAL, proof.TURN, proof.STOP, proof.FOLD, proof.SIDE, proof.IMPACT, proof.LANDING), strict=True):
            for route in (True, False):
                a = trial.schedule(route)
                self.assertEqual(encode(a), encode(reader.source_roles(route)))
                self.assertEqual(guard.total(route, trial), (len(a), sum(s["decisions"] for s in a),
                                                             sum(s["decisions"]*5 for s in a)))
                self.assertEqual(list(second.grouped(reader, route, a)), clocks.order(a, trial, route))

    def test_missing_member(self):
        for trial in setup.TRIALS:
            with self.assertRaises(ValueError):
                clocks.order(trial.schedule(True)[:-1], trial, True)

    def test_repeat_replaces_start(self):
        for trial in setup.TRIALS:
            roles = trial.schedule(False)
            roles[-1] = roles[0]
            with self.assertRaises(ValueError):
                clocks.order(roles, trial, False)

    def test_non_boolean_role(self):
        for trial in setup.TRIALS:
            with self.assertRaises(ValueError):
                trial.schedule(1)

    def test_control_limit(self):
        for trial in setup.TRIALS:
            with self.assertRaises(ValueError):
                guard.check_result(dict(ok=False), True, trial)

    def test_claim_missing(self):
        for name in setup.ATTEMPTS:
            with patch.object(guard.jobs, "current_in_job", return_value=False):
                with self.assertRaises(ValueError):
                    guard.authorize(None, name, True)

    def test_no_artificial_native_replay(self):
        with self.assertRaises(ValueError):
            setup.controller(setup.SEEK, None, dict(trial="arrival"))

    def test_readonly_scope(self):
        for trial in setup.TRIALS:
            v = trial.design()
            self.assertTrue(all(v[k] is False for k in ("challenge_execution_authority", "release_authority",
                                "training_data_authority", "automatic_adoption", "physical_acceptance_authority")))


class Numerical(unittest.TestCase):
    def setUp(self):
        self.config = dict(rows=[1,2]+[1]*12, offsets=[0,1]+list(range(3,15)), columns=[0]+list(range(14)),
                           statistics=[20,200], iterations=100, tolerance=1e-8)
        self.addresses = solver.indices(self.config)
        self.smooth = [.5]*14
        self.forces = [0.]*14
        stat = SimpleNamespace(improvement=.1, gradient=1e-9, lineslope=.1, nactive=3,
                               nchange=1, neval=3, nupdate=0)
        import numpy as np
        d = SimpleNamespace(solver_niter=np.array([0,1]+[0]*18), solver=[None]*200+[stat],
                            M=np.array([2., 1., 4.]+[2.]*12), qacc=np.array([1.,2.]+[0.]*12),
                            qfrc_smooth=np.array(self.smooth), qfrc_constraint=np.array(self.forces),
                            qacc_warmstart=np.zeros(14), nisland=2)
        self.data = solver.snapshot(d, self.forces, self.addresses)

    def verify(self):
        return solver.verify(self.data, [0.]*14, self.addresses, self.config, self.forces)

    def test_dense_inertia(self):
        self.assertEqual(self.data["residual"], [3.5,8.5]+[-.5]*12)
        self.assertEqual(self.verify(), (8.5, 1))
        self.assertEqual(proof.residual(self.config, self.data, self.forces), 8.5)

    def test_wrong_residual(self):
        self.data["residual"][2] = math.nextafter(-.5, 0.)
        with self.assertRaises(ValueError):
            self.verify()

    def test_warm(self):
        self.data["before"][1] = 1e-30
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_island(self):
        self.data["iterations"].clear()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_iteration(self):
        self.data["counts"][1] += 1
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_index(self):
        self.config["columns"][2] = 2
        with self.assertRaises(ValueError):
            solver.indices(self.config)

    def test_truncated(self):
        self.config["statistics"][1] = 199
        with self.assertRaises(ValueError):
            solver.indices(self.config)

    def test_nonfinite(self):
        self.data["iterations"][0]["iterations"][0][1] = math.nan
        with self.assertRaises(ValueError):
            self.verify()

    def test_no_iteration(self):
        self.data["counts"][1] = 0
        self.data["iterations"].clear()
        self.assertEqual(self.verify(), (8.5, 0))

    def test_frame(self):
        axes = [0.,0.,1., 1.,0.,0., 0.,1.,0.]
        row = dict(contacts=[dict(frame=axes)], reactions=[dict(wrench=[4., 1., 2., 3., 5., 6.])])
        row["world_wrench_on_geom1"] = solver.reactions(row)
        self.assertEqual(row["world_wrench_on_geom1"], [[1., 2., 4., 5., 6., 3.]])
        history.verify_reactions(row)
        row["world_wrench_on_geom1"][0][0] = -1.
        with self.assertRaises(ValueError):
            history.verify_reactions(row)


class Stream:
    def __init__(self, sequences):
        self.items = sequences

    def __truediv__(self, key):
        return Stream(self.items[key])

    def open(self, mode):
        if mode != "rb":
            raise AssertionError(mode)
        return io.BytesIO(b"".join(encode(v) + b"\n" for v in self.items))


class Clocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        zero = [0.]*8
        cls.action = dict(command=dict(resolution=dict(ordered_commands=zero), native_targets=zero),
                          native_observation=dict(qpos=[0.]*15))
        cls.solve = dict(before_qpos=[0.]*15, before_qvel=[0.]*14, qpos=[0.]*15, qvel=[0.]*14,
                         actuator_force_nm=zero, joint_force_nm=zero, ctrl=zero, contacts=[], reactions=[],
                         world_wrench_on_geom1=[], solver=dict(before=[0.]*14),
                         constraint=[], qfrc_constraint=[0.]*14)

    def traces(self, change, value=1., override=None):
        tick, axis = change
        paths = []
        for i in range(5):
            action, hist = [], []
            for t in range(106):
                entry = deepcopy(self.action)
                if i == 4 and t == tick:
                    entry["command"]["native_targets"][axis] = value
                action.append(dict(entry, outer_step=t))
                for j in range(5):
                    step = t*5 + j + 1
                    row = dict(self.solve, step=step, time_s=step/600, ctrl=entry["command"]["native_targets"])
                    if i == 4 and override is not None:
                        row = override(row)
                    hist.append(row)
            paths.append(Stream({"control.jsonl":action,"solves.jsonl":hist}))
        clocks_a = clocks.compare(paths, 106)
        clocks_b = second.edge_report(paths, 106)
        self.assertEqual(encode(clocks_a), encode(clocks_b))
        return clocks_a["1:4"]

    def test_command_72(self):
        edge = self.traces((72, 6))
        self.assertTrue(edge["delivered"])
        self.assertEqual(edge["first"]["numeric"], 361)

    def test_observation_leads(self):
        other = lambda row: dict(row, before_qvel=[1e-25]+[0.]*13) if row["step"] == 361 else row
        self.assertFalse(self.traces((72, 6), override=other)["delivered"])

    def test_warm_leads(self):
        other = lambda row: dict(row, solver=dict(before=[1e-25]*14)) if row["step"] == 66 else row
        self.assertFalse(self.traces((72, 6), override=other)["delivered"])

    def test_changed_sign_zero(self):
        edge = self.traces((60, 7), -0.)
        self.assertFalse(edge["delivered"])
        self.assertEqual(edge["first"]["signed_zero"], 301)
        self.assertIsNone(edge["motors"][7])

    def test_one_bit(self):
        edge = self.traces((60, 6), math.nextafter(0., 1.))
        self.assertTrue(edge["delivered"])
        self.assertEqual(edge["direction"][6], 1)

    def test_no_change(self):
        edge = self.traces((60, 6), 0.)
        self.assertFalse(edge["first"])
        self.assertFalse(edge["delivered"])

    def test_clock_refusal(self):
        with self.assertRaises(ValueError):
            clocks.compare([], 1)


def reviews(trial, route=True, *, observe=None):
    """Real compiled controllers planned on synthetic inputs with all physics constructors disabled."""
    with ExitStack() as traps:
        for key in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            traps.enter_context(patch.object(mujoco, key, side_effect=AssertionError("forbidden world")))
        core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
        template = _fixture(core)["provider_request"]["state"]
        cases = trial.schedule(route)
        for spec in cases:
            cell = setup.controller(trial, core, spec)
            try:
                synth = fixture(cell.creature, template)
                q, v = setup.initial(cell.creature, spec)
                require_body(cell, spec)
                old = [0.]*8
                m = dict(safe=set(), brake=0, hip=[], knee=0, hip_caps=0, hip_slew=0, slew=0,
                         caps=0, fallback=Counter(), resolved=True)
                if trial is setup.STOP:
                    from creature_cpu_stopping_grade import StoppingScore
                    from creature_cpu_stopping_readback import stopping_motor
                    score = StoppingScore(spec)
                else:
                    score = (scoring.Walking if trial is setup.ARRIVAL else scoring.Approach)(spec)
                controls = []
                for tick in range(spec["decisions"]):
                    obs = observation(cell, synth, tick)
                    state = obs["state"]
                    state["base_pose_world"]["orientation_xyzw"] = dict(x=q[4], y=q[6], z=-q[5], w=q[3])
                    state["base_pose_world"]["position_m"]["y"] = q[2]
                    if trial is setup.STOP:
                        # Nonzero error below the cap isolates the onset from slew saturation.
                        hip = 2 if spec["sign"] > 0 else 0
                        q[7+hip], q[11+hip] = 1.34, -1.34
                    for j, joint in enumerate(state["ordered_joint_observations"]):
                        position = q[7+j] if trial is setup.STOP else 0.
                        joint.update(position_rad=position, velocity_rad_s=0.)
                    if trial is setup.ARRIVAL and tick in (60,61,86):
                        state["base_pose_world"]["position_m"]["y"] = .41+.04*cell.creature["descriptor"]["foot_radius_scale"]
                        state["base_twist_world"]["linear_velocity_m_s"]["y"] = -1.
                        for k, contact in enumerate(state["ordered_contact_observations"]):
                            contact["presence"] = contact["bears_support"] = k in (0,3)
                    cmd = cell.step(obs)
                    score.command(tick, cmd, None)
                    if observe is not None:
                        observe(cmd, spec, tick, old, m, cell.creature, q)
                    if trial is setup.STOP and spec["index"] == 5:
                        old = stopping_motor(cmd, spec, tick, old, m, cell.creature, q)
                    elif trial is setup.ARRIVAL:
                        old = proof.walk_motor(cmd, spec, tick, old, m)
                    else:
                        old = proof.seek_motor(cmd, spec, tick, old, m, cell.creature, q)
                    controls.append(cmd["native_targets"])
                yield spec, q, v, controls, m, score
            finally:
                cell.close()


def require_body(cell, spec):
    if cell.creature["descriptor"] != spec["declaration"]["descriptor"]:
        raise AssertionError("Unexpected body")
    if cell.creature["spec"]["effectiveness_factors"] != spec["declaration"]["motor_effectiveness"]:
        raise AssertionError("Unexpected motor budget")


def effect(t=None, axis=6, sign=1, **others):
    stamps = {} if t is None else dict(command=t, observation=t+5, request=t, numeric=t, control=t, state=t)
    stamps.update(others)
    events, direction = [None]*8, [0]*8
    if t is not None:
        events[axis], direction[axis] = t, sign
    return dict(motors=events, direction=direction, first=stamps, delivered=clocks.delivered(stamps, 7200))


class SyntheticBytes:
    """Tiny in-memory tree for testing both packet readers without touching an attempt."""

    def __init__(self, path, files):
        self.path = path
        self.files = files
        self.name = path.name

    def __truediv__(self, child):
        return SyntheticBytes(self.path / child, self.files)

    @property
    def parent(self):
        return SyntheticBytes(self.path.parent, self.files)

    def resolve(self, strict=False):
        return self

    def read_bytes(self):
        return self.files[self.path]

    def open(self, mode):
        assert mode == "rb"
        return io.BytesIO(self.read_bytes())

    def stat(self):
        return SimpleNamespace(st_size=len(self.read_bytes()))

    def write(self, key, value):
        self.files[self.path / key] = value


def synthetic_trace(core, spec, trial):
    from creature_point_history import expected_native_fields
    from test_creature_batch import fixture_methods
    methods = fixture_methods.PortableSearchControls
    cell = setup.controller(trial, core, spec)
    try:
        c = cell.creature
        meta = c["spec"]
        f = fixture(c, _fixture(core)["provider_request"]["state"])
        q, v = setup.initial(c, spec)
        key = cell.cell_id
        root = SyntheticBytes(Path("synthetic") / "worlds" / key, {})
        root.parent.parent.write("consumed.json", b"test fixture")
        root.write("role.json", encode(spec))
        root.write("creature.json", encode(c))
        root.write("model.xml", c["model_xml"].encode())
        root.write("world-claimed.json", encode(dict(
            cell=key, attempt_id="synthetic", role_sha256=proof.digest(root / "role.json"),
            claim=proof.digest(root.parent.parent / "consumed.json"))))
        model = dict(binding=c["binding"], ordered_bodies=f.names, ordered_geoms=meta["geom_names"],
                     body_rootid=[0]+[1]*9, force_ranges=meta["force_ranges"],
                     native_fields=expected_native_fields(c, actuator_dynamics=True),
                     force_stage="completed_step_before_next_prepare", observation_stage="prepared_before_control")
        diagnostics = dict(rows=[1]*14, columns=list(range(14)), offsets=list(range(14)),
                           statistics=[20, 200], iterations=100, tolerance=1e-8)
        root.write("metadata.json", encode(dict(model=model, diagnostics=diagnostics, initial=q, velocity=v,
                   channels=list(zip(meta["ordered_actuators"], meta["ordered_joints"], strict=True)),
                   gravity=[0., 0., -9.8], timestep=1/600, cone=1, integrator=3)))
        control, solves = [], []
        native = methods.native.__func__(f, "cpu", 0)
        native.pop("contact_compatibility_copy")
        native.update(qpos=q, qvel=v, time_s=0.)
        s, a = math.sin(spec.get("sign", 0)*1.45), math.cos(spec.get("sign", 0)*1.45)
        native["xpos"][1] = q[:3]
        native["xmat"][1] = [1., 0., 0., 0., a, -s, 0., s, a]
        z = [0.]*14
        health = dict(before=z, after=z, mass=[1.]*14, acceleration=z, smooth=z, residual=z,
                      counts=[0]*20, islands=0, iterations=[])
        # A constant synthetic observation isolates replay plumbing from the physics solver.
        for tick in range(spec["decisions"]):
            state, body, kinematics = methods.observations.__func__(f, native, tick)
            # The generic fixture starts at neutral. Use the prepared coordinates
            # on both sides of the same synthetic observation.
            for i, joint in enumerate(state["ordered_joint_observations"]):
                joint["position_rad"] = native["qpos"][7 + i]
                joint["velocity_rad_s"] = native["qvel"][6 + i]
            quat = bridge._quaternion_xyzw(bridge._canonical_rotation(native["xmat"][1]))
            state["base_pose_world"]["orientation_xyzw"] = quat
            body["ordered_body_states"][0]["pose_world"]["orientation_xyzw"] = quat
            cmd = cell.step(dict(cell_id=key, descriptor_sha256=cell.binding["descriptor_sha256"],
                                 model_xml_sha256=cell.binding["model_xml_sha256"],
                                 state=state, stability=body, kinematics=kinematics))
            control.append(encode(dict(command=cmd, outer_step=tick, native_observation=native)))
            motor = cmd["native_targets"]
            f8 = [max(lo, min(hi, gain*speed)) for gain, speed, (lo, hi) in
                  zip(meta["velocity_gains"], motor, meta["force_ranges"], strict=True)]
            for sub in range(5):
                native["time_s"] += 1/600
                row = dict(step=len(solves)+1, stage="completed_step_before_next_prepare", time_s=native["time_s"],
                           before_qpos=q, before_qvel=v, qpos=q, qvel=v, warnings=[0]*7,
                           ctrl=motor, joint_force_nm=f8, actuator_force_nm=f8, joint_generalized=[0.]*6+f8,
                           sensors=[x for u in f8 for x in (u, u)], solver=health, qfrc_constraint=z,
                           nefc=0, constraint=[], contacts=native["contacts"], center_of_mass=[0.]*3,
                           reactions=[dict(index=i, dim=3, friction=[1.]*5, address=-1,
                                           wrench=[0.]*6) for i in range(4)],
                           world_wrench_on_geom1=[[0.]*6]*4)
                solves.append(encode(row))
        root.write("control.jsonl", b"\n".join(control)+b"\n")
        root.write("solves.jsonl", b"\n".join(solves)+b"\n")
        summary = dict(cell=key, decisions=len(control), steps=len(solves), input_sha256=proof.body_hash(spec),
                       controls_sha256=proof.digest(root / "control.jsonl"), solves_sha256=proof.digest(root / "solves.jsonl"))
        root.write("summary.json", encode(dict(result=summary, wall_s=1.)))
        return root
    finally:
        cell.close()


class TwoReaders(unittest.TestCase):
    def both(self, trial, slot):
        with ExitStack() as blockers:
            for name in ("MjModel", "MjData", "mj_forward", "mj_step", "mj_step1", "mj_step2"):
                blockers.enter_context(patch.object(mujoco, name, side_effect=AssertionError("physics forbidden")))
            core = bridge.LocomotionCore(Path(os.environ["QUADRUPED_TEST_CORE"]))
            spec = next(s for s in trial.schedule(True) if s["index"] == slot)
            root = synthetic_trace(core, spec, trial)
            cell = setup.controller(trial, core, spec)
            try:
                with patch.object(history, "sha", lambda p: hashlib.sha256(p.read_bytes()).hexdigest()):
                    summary, row = history.examine(root, trial, spec, cell)
            finally:
                cell.close()
            self.assertEqual((summary, row), second.inspect(root, spec, row))
            return row

    def test_duration_chain(self):
        row = self.both(setup.SEEK, 4)
        self.assertEqual((row["steps"], row["approach"]["samples"]), (530, 520))

    def test_arrival_chain(self):
        self.assertEqual(self.both(setup.ARRIVAL, 5)["steps"], 540)
