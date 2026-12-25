"""Synthetic refusal and agreement tests for the passive Rapier observer."""

from copy import deepcopy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import unittest

from creature_command_packet import encode
from creature_cycle_watch import Cycle, Observer, classify, signals, weights
from creature_plant_return_session import SITES
from creature_reach_return_inputs import IMAGE, SCHEMA
import creature_cycle_watch_contract as contract
import check_creature_cycle_watch_inputs as proof
import check_creature_cycle_watch_replay as reader


IDS = ["torso"] + ["part"+str(i) for i in range(8)]


def packet(code="v187"):
    anatomy = [dict(body_id=k, mass_kg=2. if k == "torso" else 1.,
                    center_of_mass_local_m=dict(x=0., y=0., z=0.)) for k in IDS]
    body = dict(ordered_body_ids=IDS[:], total_mass_kg=10., morphology_spec=dict(bodies=anatomy))
    return dict(host="rapier_parry", schema_version=SCHEMA, continuation=dict(program=code),
                morphology=body, decisions=1200, frequency=120, validate_only=False, controller_sha256=IMAGE)


def sample(t=0, speed=0., other=0., heading=0., nose=0., present=(0, 3), digest=""):
    c, s = math.cos(heading/2), math.sin(heading/2)
    u, v = math.cos(nose/2), math.sin(nose/2)
    q = dict(x=s*v, y=s*u, z=c*v, w=c*u)
    actors = [dict(body_id=label, pose_world=dict(orientation_xyzw=q),
              twist_world=dict(linear_velocity_m_s=dict(x=speed if j == 0 else other, y=0., z=0.)))
              for j, label in enumerate(IDS)]
    points = [dict(contact_site_id=k, presence=j in present, bears_support=j in present) for j, k in enumerate(SITES)]
    return dict(tick=t, consumed_reply_sha256=digest, stability=dict(ordered_body_states=actors),
                state=dict(ordered_contact_observations=points),
                snapshot=dict(ordered_bodies=[dict(body_id="torso", orientation_xyzw=q)]))


def collect(name, trigger=900, speed=1., periods=None):
    stream = io.BytesIO()
    item = Observer(packet(name), stream)
    reply = dict(delivered=True)
    sha = hashlib.sha256(encode(reply)).hexdigest()
    for t in range(1201):
        key = sha if t else ""
        velocity = speed if t < 720 else 0.
        if periods is not None:
            velocity = .45 * math.sin(t*math.tau/periods)
        state = sample(t, velocity, velocity, nose=.25 if t >= trigger else 0.,
                       present=[0, 3] if t < trigger+4 else [0, 2, 3], digest=key)
        item.accept(state, t, reply if t else None, key)
    item.finish()
    return [json.loads(v) for v in stream.getvalue().splitlines()]


class Sensing(unittest.TestCase):
    def setUp(self):
        self.mass = weights(packet()["morphology"])

    def test_mass_center(self):
        self.assertAlmostEqual(signals(sample(speed=2., other=1.), self.mass)[0], 1.2)

    def test_heading(self):
        for i in range(-15, 16):
            q = sample(speed=3., other=3., heading=i*.2, nose=.19)
            primary = signals(q, self.mass)
            review = reader.project(q, self.mass)
            for a, b, c in zip(primary, review, [3.*math.cos(i*.2), .19], strict=True):
                self.assertAlmostEqual(a, b, places=12)
                self.assertAlmostEqual(a, c, places=12)

    def test_lateral_velocity(self):
        data = sample(speed=3., other=3., heading=math.pi/2)
        for body in data["stability"]["ordered_body_states"]:
            body["twist_world"]["linear_velocity_m_s"]["z"] = .9
        self.assertAlmostEqual(signals(data, self.mass)[0], -.9)
        self.assertAlmostEqual(reader.project(data, self.mass)[0], -.9)

    def test_degenerate_axis(self):
        data = sample()
        data["stability"]["ordered_body_states"][0]["pose_world"]["orientation_xyzw"] = dict(
            x=math.sqrt(.5), y=0., z=0., w=math.sqrt(.5))
        with self.assertRaises(ValueError):
            signals(data, self.mass)
        with self.assertRaises(AssertionError):
            reader.project(data, self.mass)

    def test_bad_velocity(self):
        for value in (True, math.nan, math.inf):
            with self.assertRaises(ValueError):
                signals(sample(speed=value), self.mass)
            with self.assertRaises(AssertionError):
                reader.project(sample(speed=value), self.mass)

    def test_bad_names(self):
        state = sample()
        state["stability"]["ordered_body_states"][-1]["body_id"] = "torso"
        with self.assertRaises(ValueError):
            signals(state, self.mass)
        with self.assertRaises(AssertionError):
            reader.project(state, self.mass)

    def test_mass_change(self):
        for field, wrong in (("mass_kg", -.1), ("center_of_mass_local_m", dict(x=.1, y=0., z=0.)),
                             ("mass_kg", 1.), ("body_id", "bad")):
            binding = packet()["morphology"]
            binding["morphology_spec"]["bodies"][0][field] = wrong
            with self.assertRaises(ValueError):
                weights(binding)

    def test_order(self):
        data = sample()
        data["stability"]["ordered_body_states"].reverse()
        with self.assertRaises(ValueError):
            signals(data, self.mass)

    def test_terminal(self):
        log = collect("v187", trigger=1200)
        self.assertEqual(len(log), 1201)
        self.assertEqual(log[-1][3:5], [None, None])
        self.assertEqual(log[-1][5:], log[-2][5:])
        self.assertIsNotNone(log[-2][4])

    def test_tilt_is_end(self):
        rows = collect("reach", trigger=900)
        self.assertEqual(rows[-1][6], 902)
        self.assertTrue(all(r[3] and r[4] for r in rows[520:903]))
        self.assertTrue(all(r[3:5] == [None, None] for r in rows[903:]))
        self.assertEqual(reader.acquisition(rows, 902), 904)

    def test_opening_keeps_recording(self):
        rows = collect("r7", trigger=900)
        self.assertIsNotNone(rows[1199][4])
        self.assertEqual(rows[-1][6], 902)

    def test_own_period(self):
        for code, period in (("r7", 360), ("v187", 260), ("reach", 260), ("return", 260)):
            seq = collect(code, trigger=1199, periods=period)
            self.assertEqual(seq[-1][5], [None]*3)
            self.assertTrue(all(abs(r[4][0]) < 1.e-12 for r in seq[520:-1]))

    def test_wrong_period_crosses(self):
        row = collect("v187", trigger=1199, periods=360)
        self.assertIsNotNone(row[-1][5][0])

    def test_latency(self):
        seq = collect("v187")
        self.assertEqual(seq[721][5], [None]*3)
        self.assertEqual(seq[722][5], [722, None, None])
        self.assertEqual(seq[902][5], [722, 902, 902])

    def test_untrusted_digest(self):
        item = Observer(packet(), io.BytesIO())
        item.accept(sample(), 0, None, "")
        with self.assertRaises(ValueError):
            item.accept(sample(1, digest="1"*64), 1, {}, "1"*64)

    def test_crossed_frame(self):
        with self.assertRaises(ValueError):
            Observer(packet(), io.BytesIO()).accept(sample(2), 0, None, "")

    def test_invalid_sites(self):
        data = sample()
        data["state"]["ordered_contact_observations"][0]["bears_support"] = False
        with self.assertRaises(ValueError):
            Observer(packet(), io.BytesIO()).accept(data, 0, None, "")
        with self.assertRaises(AssertionError):
            reader.foot_set(data)

    def test_partial_session(self):
        item = Observer(packet(), io.BytesIO())
        item.accept(sample(), 0, None, "")
        with self.assertRaises(ValueError):
            item.finish()

    def test_existing_journal(self):
        out = io.BytesIO()
        out.write(b"old")
        with self.assertRaises(ValueError):
            Observer(packet(), out)


class Boundaries(unittest.TestCase):
    def test_refuse_wrong_lag(self):
        for k in (True, 260., 0, 180, 359, 361):
            with self.assertRaises(ValueError):
                Cycle(k)

    def test_missed_tick(self):
        for k in (True, 0., 1, -1):
            with self.assertRaises(ValueError):
                Cycle(260).accept(k, [0., 0.])

    def test_bad_delta(self):
        for v in (None, True, math.nan, math.inf):
            with self.assertRaises(ValueError):
                Cycle(260).accept(0, [v, .1])

    def series(self, changes):
        rule = Cycle(260)
        for i in range(520):
            self.assertIsNone(rule.accept(i, (0., 0.)))
        delta = [None]*520
        first = [None]*3
        for i, (speed, angle) in enumerate(changes, 520):
            step = rule.accept(i, (-speed, angle))
            delta.append(step)
            self.assertEqual(step, [speed, angle])
            for j, hit in enumerate(reader.crossings(delta, i)):
                if hit and first[j] is None:
                    first[j] = i
            self.assertEqual(first, rule.first)
        return first

    def test_strict_threshold(self):
        self.assertEqual(self.series([(.2, .1)]*12), [None]*3)

    def test_one_increment(self):
        self.assertEqual(self.series([(math.nextafter(.2, 1.), math.nextafter(.1, 1.))]*3), [522]*3)

    def test_broken_streak(self):
        self.assertEqual(self.series([(.3, .2)]*2+[(0., .2)]+[(.4, .15)]*3), [525, 522, 525])

    def test_latched(self):
        self.assertEqual(self.series([(.4, .3)]*3+[(.1, .05)]*5+[(.5, .2)]*5), [522]*3)

    def test_separate_rules(self):
        self.assertEqual(self.series([(.3, .05)]*3+[(.15, .2)]*3), [522, 525, None])

    def test_negative_clock(self):
        for fn in (classify, reader.outcome):
            self.assertEqual(fn(None, 1149, True), "absent")
            self.assertEqual(fn(1100, 1149, False), "unidentified")
            self.assertEqual(fn(1000, None, False), "unidentified")

    def test_lead_boundaries(self):
        for gap, expected in ((261, "early"), (260, "usable"), (24, "usable"), (23, "late"), (-3, "late")):
            self.assertEqual(classify(1149-gap, 1149, True), expected)
            self.assertEqual(reader.outcome(1149-gap, 1149, True), expected)

    def test_acquisition(self):
        data = [[t, None, v] for t, v in enumerate(([0, 3], [0, 3], [0, 2, 3], [1]))]
        self.assertEqual(reader.acquisition(data, 0), 2)
        self.assertIsNone(reader.acquisition(data[:3], 0))
        data[1][2] = [0, 2]
        self.assertIsNone(reader.acquisition(data, 0))
        self.assertIsNone(reader.acquisition(data, 1))


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(contract.PLAN.read_bytes())
        cls.original = proof.reference(cls.plan)

    def test_reach_pairing(self):
        from creature_feedback_observation import reach_plan
        for code in ("r7", "v187", "return", "reach"):
            self.assertTrue(reach_plan(self.plan, packet(code)))
            self.assertTrue(reach_plan(self.original, packet(code)))

    def test_unused_return(self):
        from creature_feedback_observation import reach_plan
        self.assertFalse(reach_plan(dict(schema_version="locolemotion_plant_return_design_v1"),
                                    dict(schema_version="locolemotion_plant_return_input_v1")))

    def test_previous_refusal(self):
        from creature_feedback_observation import reach_plan
        old = json.loads((contract.D/"creature_cycle_watch_v1.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "Crossed reach plan"):
            reach_plan(old, packet("r7"))

    def test_old_interruption(self):
        interrupted = json.loads((contract.ROOT/self.plan["interruption"]["path"]).read_bytes())
        self.assertEqual(interrupted["diagnosis"]["error"], "ValueError: Crossed reach plan")
        self.assertEqual(interrupted["technical"]["graded"], 0)
        self.assertEqual(interrupted["technical"]["main_withheld"], 32)

    def test_preserved_rules(self):
        old = json.loads((contract.D/"creature_cycle_watch_design_v1.json").read_bytes())
        for key in old.keys() - {"schema_version", "source_parent_commit", "antecedents"}:
            self.assertEqual(self.plan[key], old[key])

    def test_preserved_history(self):
        old = json.loads((contract.D/"creature_cycle_watch_v1.json").read_bytes())
        self.assertEqual(self.plan["antecedents"][1:], old["antecedents"][1:])
        self.assertNotEqual(self.plan["route"], old["route"])
        self.assertNotEqual(self.plan["id"], old["id"])

    def test_retained_captured_walk(self):
        """Exercise the complete post-child path that the observer-only tests missed."""
        from run_creature_feedback import case
        from run_creature_host_caps import marker
        from creature_batch import bridge
        from creature_command_sources import checked
        stop = contract.load(checked(contract.ROOT, self.plan["interruption"]))
        home = contract.ARCHIVE.resolve(strict=True)/stop["pilot"]["archive_relative_path"]
        owner = contract.load(checked(home, stop["pilot"]["receipt"]))
        cell, = owner["started_cells"]
        folder = home/("motion-"+cell)
        raw = folder.with_suffix(".json")
        self.assertEqual(contract.sha(raw), owner["packets"][cell])
        self.assertEqual(checked(home, stop["diagnosis"]["control"]), folder/"control.jsonl")
        p = contract.load(raw)
        message = marker(folder/"stdout.log", "LOCO_ROUTE_RESULT ")
        image = bridge.LocomotionCore(contract.controller_image(self.plan))
        row, fields = case(folder, p, message, self.plan, True, stride_core=image)
        self.assertEqual(row["observed"], 1201)
        self.assertEqual(len(fields["native_sample"]), 1201)
        self.assertEqual(len(fields["host_words"]), 1200)
        self.assertIn("activation", row)

    def test_serial_replay_interfaces(self):
        import check_creature_plant_return_replay as earlier
        self.assertIs(reader.reconstruct, earlier.reconstruct)
        self.assertIs(reader.switches, earlier.switches)
        self.assertIs(reader.windows, earlier.windows)
        self.assertIsNot(reader.reconstruct_events, reader.reconstruct)

    def test_sources(self):
        contract.validate_plan(self.plan)
        proof.design(self.plan)

    def test_exact_controller(self):
        self.assertEqual(contract.sha(contract.controller_image(self.plan)), IMAGE)
        self.assertEqual(contract.sha(Path(os.environ["QUADRUPED_TEST_CORE"])), IMAGE)

    def test_historical_registration(self):
        self.assertEqual(self.plan["gates"][:-1], self.original["gates"])
        self.assertEqual(self.plan["gates"][-1], proof.TEST)
        self.assertEqual(proof.TOTAL, sum(t[2] for t in contract.GATES))

    def test_missing_source(self):
        altered = deepcopy(self.plan)
        altered["source_pins"] = [i for i in altered["source_pins"] if "cycle_watch.py" not in i["path"]]
        with self.assertRaises(ValueError):
            contract.validate_plan(altered)

    def test_stale_binding(self):
        stale = dict(self.plan, binding_digest=self.original["binding_digest"])
        with self.assertRaises(ValueError):
            contract.validate_plan(stale)
        with self.assertRaises(AssertionError):
            proof.design(stale)

    def test_unrelated_source_change(self):
        altered = deepcopy(self.plan)
        item = next(x for x in altered["source_pins"] if x["path"] == "sdk/discovery/creature_command_packet.py")
        item["sha256"] = "2"*64
        with self.assertRaises(ValueError):
            contract.validate_plan(altered)
        with self.assertRaises(AssertionError):
            proof.design(altered)

    def test_incompatible_attempt(self):
        from check_creature_feedback import inspect_feedback
        with self.assertRaises(AssertionError):
            inspect_feedback("unused", effort=True, signed=True, stride=True, lean=True, cycle=True)

    def test_suite_current(self):
        path = contract.controller_image(self.plan)
        self.assertEqual(contract.suite_library(*contract.REGISTRATION[:2], path, self.plan), (path, IMAGE))
        self.assertEqual(contract.suite_library(*contract.GATES[-2][:2], path, self.plan), (path, IMAGE))

    def test_historical_image(self):
        path = contract.controller_image(self.plan)
        old, digest = contract.suite_library(*contract.GATES[-3][:2], path, self.plan)
        self.assertNotEqual(path, old)
        self.assertNotEqual(digest, IMAGE)
        self.assertEqual(digest, contract.sha(old))

    def test_unregistered_image(self):
        path = contract.controller_image(self.plan)
        with self.assertRaises(ValueError):
            contract.suite_library("stride-cycle-watch", "test_creature_reach_return", path, self.plan)

    def test_roster(self):
        for route in (True, False):
            group = contract.keys(route)
            self.assertEqual(len(group), 8 if route else 32)
            self.assertEqual(set(group.values()), {103})
            self.assertEqual(len([k for k in group if "_v187_" in k]), 2 if route else 8)

    def test_protected_motion(self):
        for key in ("trigger", "support_rule", "eligibility", "rule", "combined_rule", "landing", "controller_sha256",
                    "arms", "starts", "costs", "seed", "bodies", "frequency", "steps", "reader_schedule"):
            self.assertEqual(self.original[key], self.plan[key])

    def test_observer_only(self):
        self.assertEqual(self.plan["watch"], dict(start=520, first_possible=522, consecutive=3,
                         speed_loss_m_s=.2, nose_rise_rad=.1, stride_period=260, opening_period=360,
                         minimum_lead=24, maximum_lead=260))

    def test_no_authority(self):
        for key in ("automatic_adoption", "physical_acceptance_authority", "model_trained", "training_data_authority",
                    "challenge_execution_authority", "release_authority", "qualification_authority",
                    "equivalence_authority", "world_build_count", "solver_steps"):
            self.assertFalse(self.plan[key])


def wrong_binding(side, field, value):
    def refuse(self):
        from creature_feedback_observation import reach_plan
        launch, sample = dict(self.plan), packet()
        (sample if side == "input" else launch)[field] = value
        with self.assertRaises(ValueError):
            reach_plan(launch, sample)
    return refuse


for side, variants in (("plan", dict(schema_version="unknown", id="sdk2-cycle-watch-v1",
                                     route="sdk2-cycle-watch-route-v1", controller_sha256="1"*64)),
                       ("input", dict(schema_version="locolemotion_plant_return_input_v1",
                                      host="godot_jolt", validate_only=True, controller_sha256="2"*64,
                                      validate_only_null=None))):
    for key, value in variants.items():
        name = "validate_only" if key == "validate_only_null" else key
        setattr(Plan, "test_binding_"+side+"_"+key, wrong_binding(side, name, value))


def invalid_role(parameter, value):
    def reject(self):
        p = packet()
        p[parameter] = value
        with self.assertRaises(ValueError):
            Observer(p, io.BytesIO())
    return reject


def invalid_plan(parameter, value):
    def reject(self):
        p = dict(self.plan)
        p[parameter] = value
        with self.assertRaises(ValueError):
            contract.validate_plan(p)
        with self.assertRaises(AssertionError):
            proof.design(p)
    return reject


for k, v in dict(host="godot_jolt", decisions=1441, frequency=250, controller_sha256="0"*64, schema_version="old",
                 validate_only=True, continuation={"program": "other"}).items():
    setattr(Sensing, "test_reject_"+k, invalid_role(k, v))

for k, v in dict(watch={}, gate_only_controls={}, qualification_authority=True, seed=0, id="old", route="old",
                 arms=["v187"], reader_schedule={}, route_worlds=7, steps=1200, controller_sha256="0"*64,
                 gates=[], independent_reader="previous", binding_digest="1"*64, decision_watch="none").items():
    setattr(Plan, "test_reject_"+k, invalid_plan(k, v))


if __name__ == "__main__":
    unittest.main()
