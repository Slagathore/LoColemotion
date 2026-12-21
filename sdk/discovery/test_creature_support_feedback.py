"""Threats to the proposed provider boundary, using public scalar and batch calls."""
import copy
import math
import unittest

import creature_support_feedback as f
import test_creature_batch as fixtures
import test_creature_gait_action as gait


class Support(unittest.TestCase):
    setUpClass = classmethod(gait.GaitChecks.setUpClass.__func__)
    setUp = gait.GaitChecks.setUp
    get = gait.GaitChecks.get
    observe = gait.GaitChecks.observe

    def cell(self, index):
        return dict(self.cells[1], cell_id=f"support_test_{index}", profile=f.profile(index))

    def packet(self, index=201):
        b = self.get(f.Batch, [self.cell(index)])
        return b.step(self.observe(b, 0))[0]["resolution_request"]["provider_request"]

    def state(self, angle=0., speed=0.):
        state = self.packet()["state"]
        state["base_pose_world"]["orientation_xyzw"] = dict(x=math.sin(angle/2), y=0., z=0., w=math.cos(angle/2))
        state["base_twist_world"]["angular_velocity_rad_s"] = dict(x=speed, y=0., z=0.)
        for i, hinge in enumerate(state["ordered_joint_observations"]):
            hinge["position_rad"] = .4 if i % 2 else .1
        for row in state["ordered_contact_observations"]:
            row["presence"] = row["bears_support"] = True
        return state

    def offsets(self, state, joints="both", clock=1, lead=0, contact="all", scale=12, polarity=1):
        i = f.FACTORS.index((joints, clock, lead, contact, scale, polarity))
        return f.request_offsets(self.cells[0]["descriptor"], state, f.verify(f.profile(i)))

    def test_factorial(self):
        self.assertEqual(len(set(f.FACTORS)), 216)
        self.assertEqual(len({f.profile(i)["id"] for i in range(216)}), 216)
        for i, values in enumerate(f.FACTORS):
            s = f.verify(f.profile(i))
            self.assertEqual(tuple(s[k] for k in f.FIELDS), values)

    def test_index_domain(self):
        for i in (-1, 216, 0., True, None):
            with self.assertRaises(ValueError):
                f.profile(i)

    def test_refuse_aliases(self):
        for change in (dict(id="swap"), dict(index=1), dict(factor=.25), dict(extra=False),
                       dict(ordered_coefficients=[.1]*8), dict(support={})):
            with self.assertRaises(ValueError):
                f.verify(dict(f.profile(0), **change))

    def test_no_bias_on_level_clock(self):
        self.assertEqual(self.offsets(self.state()), [0.]*8)

    def test_left_right_sign_and_magnitude(self):
        s = self.state(.12)
        a = self.offsets(s)
        self.assertTrue(all(v > 0. for v in a[:2] + a[4:6]))
        self.assertTrue(all(v < 0. for v in a[2:4] + a[6:]))
        self.assertEqual(a, [-v for v in self.offsets(s, polarity=-1)])
        self.assertGreater(a[0], self.offsets(s, scale=36)[0])

    def test_angular_rate_lead(self):
        s = self.state(speed=1.)
        self.assertEqual(self.offsets(s), [0.]*8)
        self.assertGreater(self.offsets(s, lead=90)[0], self.offsets(s, lead=40)[0])
        self.assertLess(self.offsets(s, lead=90)[2], 0.)

    def test_joint_masks(self):
        s = self.state(.1)
        self.assertEqual(self.offsets(s, joints="hip")[1::2], [0.]*4)
        self.assertEqual(self.offsets(s, joints="knee")[::2], [0.]*4)

    def test_presence_changes_stance_only(self):
        s = self.state(.1)
        a = self.offsets(s)
        row = s["ordered_contact_observations"][1]
        row["presence"] = row["bears_support"] = False
        self.assertEqual(self.offsets(s), a)
        a[2:4] = [0., 0.]
        self.assertEqual(self.offsets(s, contact="stance"), a)

    def test_all_offsets_bounded(self):
        s = self.state(.7, -20.)
        for tick in (0, 60, 78, 147, 287):
            s["semantic_step"] = tick
            for fields in f.FACTORS:
                out = self.offsets(s, *fields)
                self.assertEqual(len(out), 8)
                self.assertTrue(all(abs(v) <= .25 for v in out))

    def test_invalid_quaternion(self):
        s = self.state()
        for bad in (0., True, 1.001, math.inf):
            s["base_pose_world"]["orientation_xyzw"]["w"] = bad
            with self.assertRaises(ValueError):
                self.offsets(s)

    def test_invalid_rotation_and_rate(self):
        s = self.state()
        for bad in (math.nan, False, math.inf):
            s["base_twist_world"]["angular_velocity_rad_s"]["z"] = bad
            with self.assertRaises(ValueError):
                self.offsets(s)

    def test_invalid_joint(self):
        s = self.state()
        for k in ("joint_id", "position_rad", "anchor_error_m", "velocity_rad_s"):
            q = copy.deepcopy(s)
            q["ordered_joint_observations"][0][k] = None
            with self.assertRaises(ValueError):
                self.offsets(q)

    def test_unusable_observation(self):
        s = self.state()
        s["ordered_joint_observations"][0]["validity"]["position"] = False
        with self.assertRaises(ValueError):
            self.offsets(s)

    def test_swapped_or_absent_sites(self):
        for change in (dict(contact_site_id="other"), dict(presence=None), dict(bears_support=False)):
            s = self.state()
            s["ordered_contact_observations"][0].update(change)
            with self.assertRaises(ValueError):
                self.offsets(s)

    def test_controls_unchanged(self):
        first = self.get(f.wave.GaitBatch, self.cells)
        second = self.get(f.Batch, self.cells + [self.cell(3)])
        for tick in range(4):
            states = self.observe(second, tick)
            fixtures.assert_bits(self, first.step(states[:3]), second.step(states)[:3])

    def test_model_binding(self):
        packet = self.packet()
        for k in ("provider_id", "expected_training_corpus_id", "expected_training_corpus_sha256",
                  "expected_model_id", "expected_model_sha256", "expected_provider_version"):
            with self.assertRaises(ValueError):
                f.propose(self.core, dict(packet, **{k:"changed"}), f.profile(201))

    def test_command_binding(self):
        packet = self.packet()
        for k in ("valid_through_step", "gait_family_id", "desired_heading_rad", "gait_amplitude",
                  "phase_progression_mode", "desired_planar_velocity_task_m_s", "speed_class"):
            with self.assertRaises(ValueError):
                f.propose(self.core, dict(packet, command=dict(packet["command"], **{k:"changed"})), f.profile(201))

    def test_envelope_binding(self):
        for k in ("maximum_absolute_correction_rad_s", "maximum_slew_per_step_rad_s", "actuator_id"):
            packet = self.packet()
            packet["safety_envelope"]["ordered_actuator_limits"][0][k] = 9.
            with self.assertRaises(ValueError):
                f.propose(self.core, packet, f.profile(201))

    def test_scalar_batch(self):
        cells = [self.cell(i) for i in (0, 71, 117, 172)]
        b = self.get(f.Batch, cells)
        solo = [self.get(f.Cell, c) for c in cells]
        previous = [[0.]*8 for _ in cells]
        for t in range(15):
            state = self.observe(b, t)
            actual = b.step(state)
            fixtures.assert_bits(self, actual, [x.step(s) for x, s in zip(solo, state, strict=True)])
            for i, result in enumerate(actual):
                proposed = result["resolution_request"]["provider_response"]
                self.assertEqual(proposed["provenance"]["provider_id"], f.PROVIDER)
                self.assertFalse(proposed["provenance"]["weights_mutated"])
                cmds = result["resolution"]["ordered_commands"]
                for j, item in enumerate(cmds):
                    v = item["applied_correction_rad_s"]
                    self.assertLessEqual(abs(v), .25)
                    self.assertLessEqual(abs(v - previous[i][j]), .02000000000001)
                    previous[i][j] = v

    def test_rigid_rotations_and_numerical_levers(self):
        # Rotate the complete links, then differentiate their endpoint heights.
        # This avoids sharing a projection matrix or Jacobian with the provider.
        state = self.state()
        desc = self.cells[0]["descriptor"]
        components = (.045, -.183, .13, .96)
        x, y, z, w = [a/math.hypot(*components) for a in components]
        state["base_pose_world"]["orientation_xyzw"] = dict(x=x, y=y, z=z, w=w)
        state["base_twist_world"]["angular_velocity_rad_s"] = dict(x=.51, y=-.32, z=-.27)
        for j, hinge in enumerate(state["ordered_joint_observations"]):
            hinge["position_rad"] = .22*math.cos(1.1 + j)

        def multiply(a, b):
            r, i, j, k = a
            s, u, v, t = b
            return (r*s-i*u-j*v-k*t, r*u+i*s+j*t-k*v,
                    r*v-i*t+j*s+k*u, r*t+i*v-j*u+k*s)

        def rotate(point):
            v = multiply(multiply((w, x, y, z), (0., *point)), (w, -x, -y, -z))
            return v[1:]

        def altitude(hip, knee):
            a = .35*desc["upper_length_fraction"]
            b = .35*(1. - desc["upper_length_fraction"])
            return rotate((a*math.sin(hip) + b*math.sin(hip+knee),
                           -a*math.cos(hip) - b*math.cos(hip+knee), 0.))[1]

        out = self.offsets(state, lead=90, scale=36)
        for i, (p, q) in enumerate(((.20,-.18), (.20,.18), (-.20,-.18), (-.20,.18))):
            u, v, t = rotate((p*desc["hip_span_scale"], 0., q*desc["hip_span_scale"]))
            response = math.tanh((v - .09*(.27*u + .51*t))/.036)
            hip, knee = (j["position_rad"] for j in state["ordered_joint_observations"][2*i:2*i+2])
            delta = 1.e-5
            for j, (a, b) in enumerate(((delta, 0.), (0., delta))):
                lever = (altitude(hip+a, knee+b) - altitude(hip-a, knee-b))/(2*delta)
                expected = .25*response*math.tanh(lever/.02)
                self.assertAlmostEqual(out[2*i+j], expected, delta=2.e-9)

    def test_command_numbers_are_not_flags(self):
        packet = self.packet()
        cmd = packet["command"]
        for change in (dict(valid_through_step=False), dict(valid_from_step=False),
                       dict(gait_amplitude=True), dict(desired_heading_rad=False),
                       dict(desired_planar_velocity_task_m_s=dict(x=.20, y=False, z=0.))):
            with self.assertRaises(ValueError):
                f.propose(self.core, dict(packet, command=dict(cmd, **change)), f.profile(201))

    def delivery_case(self, cell=None, ticks=1):
        import creature_support_delivery as delivery
        cell = self.cell(207) if cell is None else cell
        b = self.get(f.Batch, [cell])
        previous = [0.] * 8
        for tick in range(ticks):
            control, = b.step(self.observe(b, tick))
            state = control["request"]["state"]
            qpos = [0., 0., 0., 1., 0., 0., 0.] + [
                row["position_rad"] for row in state["ordered_joint_observations"]]
            control.update(outer_step=tick, native_observation=dict(qpos=qpos))
            item = delivery.project(control)
            row = dict(outer_step=tick, prepared_qpos=qpos, delivery=item,
                       native_targets=[delivery.f32(v) for v in control["native_targets"]],
                       safe_no_actuation=control["resolution"]["safe_no_actuation"])
            motors = [dict(maximum_target_speed_rad_s=v) for v in item["limit"]]
            old = previous
            previous = delivery.replay(row, cell, motors, old)
        return delivery, control, row, cell, motors, old

    def test_projection_from_every_provider(self):
        for c in [*self.cells, self.cell(0), self.cell(215)]:
            delivery, control, row, cell, motors, old = self.delivery_case(c, 8)
            self.assertEqual(delivery.replay(row, cell, motors, old), row["delivery"]["applied"])
            self.assertEqual(row["delivery"]["source"] is None, c["profile"]["factor"] is None)

    def test_delivery_rejects_wrong_provider(self):
        delivery, _, row, cell, motors, old = self.delivery_case()
        for key, value in (("source", None), ("source", ["wrong","support_207"]),
                           ("proposed", None), ("proposed", [99.]*8),
                           ("reason", "provider_absent"), ("other", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                delivery.replay(dict(row, delivery=dict(row["delivery"], **{key:value})), cell, motors, old)
        with self.assertRaises(ValueError):
            delivery.replay(row, self.cell(208), motors, old)

    def test_delivery_rejects_malformed_input(self):
        d, _, row, cell, motors, old = self.delivery_case()
        for key, value in (("contacts", [0]*4), ("rate", [0., math.nan]), ("orientation", [0.]*4),
                           ("limit", [-1.]*8), ("baseline", [math.nan]*8),
                           ("applied", [False]*8), ("rate", [1.]), ("limit", [999.]*8)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                d.replay(dict(row, delivery=dict(row["delivery"], **{key:value})), cell, motors, old)

    def test_delivery_requires_actual_targets_and_history(self):
        d, _, row, cell, motors, old = self.delivery_case(ticks=21)
        for damaged in [dict(row, native_targets=[99.]*8),
                        dict(row, safe_no_actuation=not row["safe_no_actuation"]),
                        dict(row, delivery=dict(row["delivery"], applied=[.29]*8))]:
            with self.assertRaises(ValueError):
                d.replay(damaged, cell, motors, old)
        self.assertEqual(row["delivery"]["reason"], "none")
        with self.assertRaises(ValueError):
            d.replay(row, cell, motors, [.25 if a<=0. else -.25 for a in row["delivery"]["applied"]])

    def test_delivery_rejects_crossed_readback(self):
        d, ctrl, row, cell, motors, old = self.delivery_case()
        with self.assertRaises(ValueError):
            d.project(dict(ctrl, outer_step=1))
        with self.assertRaises(ValueError):
            d.project(dict(ctrl, native_observation=dict(qpos=[3.]*15)))
        with self.assertRaises(ValueError):
            d.project(dict(ctrl, resolution=dict(ctrl["resolution"],
                      ordered_commands=list(reversed(ctrl["resolution"]["ordered_commands"])))))

    def test_delivery_fallback_resets_history(self):
        for c in [self.cell(87), self.cells[0]]:
            d, ctrl, row, cell, motors, old = self.delivery_case(c)
            reason = "provider_absent" if c["profile"]["factor"] is None else "safe_no_actuation"
            changed = dict(row, safe_no_actuation=True,
                           delivery=dict(row["delivery"], reason=reason, applied=[0.]*8),
                           native_targets=[d.f32(v) for v in row["delivery"]["baseline"]])
            self.assertEqual(d.replay(changed, cell, motors, [.2]*8), [0.]*8)
            changed["delivery"]["applied"][1] = -.0
            with self.assertRaises(ValueError):
                d.replay(changed, cell, motors, [.2]*8)
