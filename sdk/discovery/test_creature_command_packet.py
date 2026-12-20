"""Packet controls use in-memory fixtures and never construct a world."""
from copy import deepcopy
import math
import unittest

from creature_command_packet import (COMMON, PROFILES, bits, encode, godot_cap,
                                     single, verify_frames, word)


class Frames(unittest.TestCase):
    def setUp(self):
        self.order = list("abcdefgh")
        self.targets = [[0., -0., -3., 3.5, -3.5, .01, .02, .03] for _ in range(8)]
        self.frames = self.mapping("godot_jolt")

    def mapping(self, host):
        frame = {**COMMON, **PROFILES[host]}
        rows = []
        for tick, desired in enumerate(self.targets):
            commands = [dict(actuator_id=k, canonical_target_velocity_rad_s=v,
                maximum_host_target_speed_rad_s=3.5, requested_target_position_rad=.01,
                clamped_target_position_rad=0., position_target_role="provenance_and_bounds_only",
                native_target_position_rad=None, host_target_velocity_rad_s=
                v*frame["canonical_to_host_velocity_sign"], host_clamped=False,
                valid_through_step=tick) for k,v in zip(self.order, desired, strict=True)]
            rows.append(dict(frame, semantic_step=tick, ordered_commands=commands))
        return rows

    def test_all_profiles(self):
        for key in PROFILES:
            rows = verify_frames(key, self.mapping(key), self.targets, self.order)
            self.assertEqual(rows[3][:2], [2147483648,0] if key == "godot_jolt" else [0,2147483648])
        self.assertNotEqual(encode(-0.), encode(0.))
        self.assertNotEqual(word(-0.), word(0.))

    def test_header(self):
        for k, v in (("semantic_step",4), ("world_build_count",False),
                     ("canonical_to_host_velocity_sign",1), ("host_profile_id","wrong"),
                     ("independent_native_position_feedback_applied",True),
                     ("native_position_stiffness",1.),
                     ("physics_state_modified",True), ("physical_acceptance_authority",True),
                     ("safe_no_actuation_preserved",False), ("unknown",1)):
            with self.subTest(key=k), self.assertRaises(ValueError):
                frames = deepcopy(self.frames)
                frames[2][k] = v
                verify_frames("godot_jolt", frames, self.targets, self.order)

    def test_malformed_velocity(self):
        for k, v in (("actuator_id","b"), ("host_target_velocity_rad_s",0.),
                     ("maximum_host_target_speed_rad_s",math.nan),
                     ("canonical_target_velocity_rad_s",True), ("requested_target_position_rad",math.inf),
                     ("canonical_target_velocity_rad_s",-0.), ("valid_through_step",1),
                     ("valid_through_step",2.0), ("maximum_host_target_speed_rad_s",3.50001),
                     ("host_clamped",True), ("native_target_position_rad",0.),
                     ("position_target_role","active")):
            with self.subTest(field=k), self.assertRaises(ValueError):
                frames = deepcopy(self.frames)
                frames[2]["ordered_commands"][0][k] = v
                verify_frames("godot_jolt", frames, self.targets, self.order)

    def test_forbidden_clipping(self):
        self.frames[0]["ordered_commands"][3]["maximum_host_target_speed_rad_s"] = 2.99
        with self.assertRaises(ValueError):
            verify_frames("godot_jolt", self.frames, self.targets, self.order)

    def test_incomplete(self):
        for f, t, ids in ((self.frames[1:], self.targets, self.order),
                          (self.frames, self.targets[:-1], self.order),
                          (self.frames, self.targets, sorted(self.order, reverse=True)),
                          (self.frames, self.targets, ["a"]*8)):
            with self.assertRaises(ValueError):
                verify_frames("godot_jolt", f, t, ids)
        self.frames[3]["ordered_commands"].pop()
        with self.assertRaises(ValueError):
            verify_frames("godot_jolt", self.frames, self.targets, self.order)

    def test_impulse_projection(self):
        import struct
        for v in (.0483333333333, .03125, .050000001, .06, .0725):
            projected = godot_cap(v)
            self.assertTrue(bits(v)-3 <= projected <= bits(v))
            cap = struct.unpack("<f", projected.to_bytes(4, "little"))[0]
            self.assertLessEqual(cap, v)
            self.assertLessEqual(single(single(cap*120) * single(1./120)), v)
        for v in (0., -1., False, math.inf, math.nan):
            with self.assertRaises(ValueError):
                godot_cap(v)
