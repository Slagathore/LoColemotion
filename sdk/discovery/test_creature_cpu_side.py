"""Check repeatability, placement pairing and vetoes without building a world."""

from copy import deepcopy
import itertools
import math
import struct
import unittest
from unittest.mock import patch

from creature_cpu_trials import SIDE, FOLD, TURN, prepared, initial
from creature_cpu_readback import SIDE as READER
import creature_cpu_side_readback as other
import creature_cpu_decisions as first
import creature_cpu_contrasts as clocks
import creature_drive_permit as permit
import creature_drive_history as replay


def setup(route=False):
    specs = SIDE.schedule(route)
    rows = {}
    for item in specs:
        key = item["declaration"]["cell_id"]
        slot = item["placement"]
        missed = item["body"] in ((0, 2) if item["tilt"] else (1,)) and not item["inward"]
        passed = not route and (slot == 1 or not missed)
        n = 300 if passed else 0
        rows[key] = dict(cell_id=key, sign=item["sign"], inward=item["inward"], body=item["body"],
                         tilt=item["tilt"], arm=item["arm"], repeat=item["repeat"], candidate_index=3, placement=slot,
                         decisions=item["decisions"], steps=5*item["decisions"], brake=12, release=72,
                         reason="deadline", first=dict(control=61), longest=n, terminal=n, violations=0,
                         positive_loads=30, eligible=passed, failure_codes=[] if passed else ["terminal"],
                         gaps=0, first_gap=None, torsos=0, first_torso=None, window=10 if route else 360,
                         loaded=30, torso_loaded=0, deadline=[.2, .3, 0.], initial_com_z=.2)
    groups = []
    for case, ids in clocks.order(specs, SIDE, route):
        edges = {}
        for i, j in itertools.combinations(range(len(ids)), 2):
            changed = rows[ids[i]]["placement"] != rows[ids[j]]["placement"]
            edges[f"{i}:{j}"] = dict(first=dict(prepared=1, observation=1, state=1) if changed else {},
                                     motors=[None]*8, direction=[0]*8, delivered=False)
        groups.append(dict(ids=ids, case=case, edges=edges))
    return specs, rows, groups


def both(data, route=False):
    specs, rows, groups = data
    pairs, coverage, answer = first.resolve(SIDE, route, specs, rows, groups)
    if other.verdict(route, rows, groups, pairs) != (coverage, answer):
        raise AssertionError("Independent side decisions differ")
    return coverage if route else answer


def lose(row, violation=False):
    row.update(terminal=299, longest=max(299, row["longest"]), eligible=False, violations=int(violation),
               failure_codes=["terminal", "joint"] if violation else ["terminal"])


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot, cls.main = setup(True), setup()


    def test_coverage(self):
        self.assertEqual(SIDE.total(True), (16, 1184, 5920))
        self.assertEqual(SIDE.total(False), (48, 69120, 345600))
        for route in (False, True):
            self.assertEqual(SIDE.schedule(route), READER.source_roles(route))
            self.assertEqual(replay.reader_count(SIDE.name(route)), 4)
        self.assertTrue({FOLD.controls, TURN.controls, SIDE.controls} <= set(permit.gates(SIDE)))

    def test_starts(self):
        # Isolate the clearance input. The owner rehearsal checks actual geometry.
        with patch.object(prepared.righting, "ground_clearance", return_value=-.31) as clearance:
            for spec in self.main[0]:
                angle, pose = other.placed(spec)
                state, rate = initial({}, spec)
                clearance.assert_called_with({}, angle, pose)
                self.assertEqual(struct.pack("<8d", *pose), struct.pack("<8d", *state[7:]))
                self.assertEqual(state[:7], [0., 0., .315, math.cos(angle/2), math.sin(angle/2), 0., 0.])
                self.assertEqual(rate, [0., 0., 0., (-.25 if spec["inward"] else .25)*spec["sign"]] + [0.]*10)
                self.assertEqual(pose.count(1.44), 1)
                self.assertEqual(pose.count(.36), spec["placement"])

    def test_refuse_invented_start(self):
        for k, vals in (("sign", [True, 0, 1.]), ("inward", [0, 2, None]),
                        ("placement", [-1, 2, True]), ("tilt", [True, 2, 1.])):
            for val in vals:
                bad = dict(self.main[0][0], **{k:val})
                with self.assertRaises(ValueError):
                    initial({}, bad)
                with self.assertRaises(ValueError):
                    other.placed(bad)

    def test_pilot(self):
        r = both(self.pilot, True)
        self.assertEqual((r["complete"], r["repeat_pairs"], r["cases"]), (True, 8, 4))
        self.assertFalse(r["endpoint_authority"])

    def test_exact_eligible_map_and_extension(self):
        r = both(self.main)
        self.assertTrue(r["repeated"] and r["extended"] and r["clean"] and r["priority"])
        self.assertEqual(r["original"]["gains"], [4, 6])
        self.assertEqual(r["side"]["complete_gains"], [0, 2])
        self.assertEqual(r["side"]["gains"], [0, 2, 8, 10])
        self.assertFalse(r["recovery_established"] or r["controller_advantage"])

    def test_original_gain_missing(self):
        d = deepcopy(self.main)
        row = d[1]["cpu_side_0_1_1_0_1"]
        lose(row)
        r = both(d)
        self.assertFalse(r["priority"] or r["repeated"])
        self.assertTrue(r["extended"] and r["clean"])

    def test_changed_control(self):
        d = deepcopy(self.main)
        lose(d[1]["cpu_side_0_2_0_1_0"])
        self.assertFalse(both(d)["repeated"])

    def test_extension_loses_body(self):
        d = deepcopy(self.main)
        lose(d[1]["cpu_side_1_2_1_0_1"])
        r = both(d)
        self.assertTrue(r["repeated"] and r["clean"])
        self.assertFalse(r["extended"] or r["priority"])

    def test_veto_lost_case_even_with_gains(self):
        d = deepcopy(self.main)
        lose(d[1]["cpu_side_1_1_1_1_1"])
        r = both(d)
        self.assertEqual(r["side"]["losses"], [5])
        self.assertTrue(r["extended"])
        self.assertFalse(r["clean"] or r["priority"])

    def test_no_eligible_loss_but_crossing(self):
        d = deepcopy(self.main)
        lose(d[1]["cpu_side_1_1_1_1_0"])
        lose(d[1]["cpu_side_1_1_1_1_1"], True)
        r = both(d)
        self.assertEqual(r["side"]["losses"], [])
        self.assertEqual(r["side"]["crossings"][1], [5])
        self.assertFalse(r["clean"] or r["priority"])

    def test_disallow_wrong_case(self):
        for key,value in (("tilt", 1), ("sign", -1), ("repeat", True),
                          ("placement", 1), ("deadline", [1.]), ("loaded", 31), ("brake", 11)):
            d = deepcopy(self.main)
            d[1]["cpu_side_0_0_0_1_0"][key] = value
            with self.assertRaises(ValueError):
                both(d)

    def test_missing_group(self):
        d = deepcopy(self.main)
        d[2].pop()
        with self.assertRaises(ValueError):
            both(d)

    def test_repeated_start(self):
        d = deepcopy(self.main)
        d[2][-1] = d[2][0]
        with self.assertRaises(ValueError):
            both(d)

    def test_repeat_difference(self):
        d = deepcopy(self.pilot)
        d[2][0]["edges"]["1:3"]["first"] = dict(observation=1)
        with self.assertRaises(ValueError):
            both(d, True)

    def test_brake_difference(self):
        d = deepcopy(self.main)
        edge = d[2][0]["edges"]["0:1"]
        edge["first"]["numeric"] = 56
        edge["motors"][2], edge["direction"][2] = 56, -1
        with self.assertRaises(ValueError):
            both(d)

    def test_initial_state_identity(self):
        d = deepcopy(self.main)
        del d[2][0]["edges"]["0:1"]["first"]["prepared"]
        with self.assertRaises(ValueError):
            both(d)

    def test_replica_score(self):
        d = deepcopy(self.pilot)
        d[1]["cpu_side_0_1_0_0_2"]["loaded"] = 25
        with self.assertRaises(ValueError):
            both(d, True)

    def test_secondary_refusals(self):
        for field, value in (("tilt", 1), ("body", 2), ("placement", 1), ("brake", 10),
                             ("repeat", True), ("eligible", False), ("deadline", [math.nan]*3)):
            _, rows, groups = deepcopy(self.main)
            rows[groups[0]["ids"][0]][field] = value
            with self.assertRaises(ValueError):
                other.verdict(False, rows, groups, [])

    def test_independent_replica(self):
        specs, rows, groups = deepcopy(self.pilot)
        pairs, _, _ = first.resolve(SIDE, True, specs, rows, groups)
        with self.assertRaises(ValueError):
            other.verdict(True, rows, groups, pairs[1:])
        pairs[0]["grade_equal"] = False
        with self.assertRaises(ValueError):
            other.verdict(True, rows, groups, pairs)

    def test_independent_first_difference(self):
        for patch0 in (dict(numeric=1), dict(prepared=2), dict(state=2)):
            _, rows, groups = deepcopy(self.main)
            groups[0]["edges"]["0:1"]["first"].update(patch0)
            with self.assertRaises(ValueError):
                other.verdict(False, rows, groups, [])

    def test_crossed_replication(self):
        specs, rows, groups = deepcopy(self.pilot)
        pairs, _, _ = first.resolve(SIDE, True, specs, rows, groups)
        pairs[1] = pairs[0]
        with self.assertRaises(ValueError):
            other.verdict(True, rows, groups, pairs)
        from creature_cpu_side_grade import decision
        with self.assertRaises(ValueError):
            decision(True, rows, groups, pairs)

    def test_two_readers_refuse_wrong_arm(self):
        for k, v in (("tilt", 1), ("tilt", False), ("sign", True), ("inward", 1), ("body", 0.),
                     ("release", 72.), ("cell_id", "other")):
            specs, rows, groups = deepcopy(self.main)
            rows[groups[0]["ids"][0]][k] = v
            with self.assertRaises(ValueError):
                first.resolve(SIDE, False, specs, rows, groups)
            with self.assertRaises(ValueError):
                other.verdict(False, rows, groups, [])

    def test_two_readers_refuse_first_motor(self):
        specs, rows, groups = deepcopy(self.main)
        edge = groups[-1]["edges"]["0:1"]
        edge["first"]["numeric"] = 56
        edge["motors"][-1], edge["direction"][-1] = 56, 1
        with self.assertRaises(ValueError):
            first.resolve(SIDE, False, specs, rows, groups)
        with self.assertRaises(ValueError):
            other.verdict(False, rows, groups, [])


def packets(route=False):
    specs, _, groups = setup(route)
    n = len(specs)
    claim = dict(attempt_id=SIDE.name(route), world_limit=n, route=route, source="synthetic")
    entries = [dict(spec=s, details={"checked": True},
                    grade=dict(cell=s["declaration"]["cell_id"], steps=5*s["decisions"])) for s in specs]
    bundle = []
    for slot in range(4):
        basic = replay.make_packet(slot, specs, claim, entries[slot::4])
        bundle.append(replay.include_pairs(basic, claim, deepcopy(groups[slot::4])))
    return bundle, specs, claim, groups, entries


class PairWorkers(unittest.TestCase):
    def test_two_populations(self):
        for route in (True, False):
            parts, specs, claim, groups, entries = packets(route)
            bare, timing = replay.join_pairs(parts, specs, claim)
            self.assertEqual(replay.ordered(bare, specs, claim), entries)
            self.assertEqual(timing, groups)
            self.assertEqual([len(p["contrasts"]["data"]) for p in parts], [1 if route else 6]*4)

    def test_refuse_missing(self):
        parts, specs, claim = packets()[:3]
        for bad in (parts[:-1], parts + parts[:1], parts[::-1], parts[:3] + parts[:1]):
            with self.assertRaises(ValueError):
                replay.join_pairs(bad, specs, claim)
        del parts[-1]["contrasts"]
        with self.assertRaises(ValueError):
            replay.join_pairs(parts, specs, claim)

    def test_invalid_inner(self):
        for k, v in (("source", "a"*64), ("digest", "0"*64), ("slot", False),
                     ("indices", [0, 4]), ("extra", 0), ("data", [])):
            parts, specs, claim = packets()[:3]
            parts[0]["contrasts"][k] = v
            with self.assertRaises(ValueError):
                replay.join_pairs(parts, specs, claim)

    def test_wrong_resealed(self):
        for field, value in (("case", [0, -1, False, 1]), ("ids", ["foreign"]), ("extra", True)):
            parts, specs, claim = packets()[:3]
            item = parts[0].pop("contrasts")["data"]
            item[0][field] = value
            parts[0] = replay.include_pairs(parts[0], claim, item)
            with self.assertRaises(ValueError):
                replay.join_pairs(parts, specs, claim)

    def test_reject_resealed_order(self):
        parts, specs, claim = packets()[:3]
        item = parts[2].pop("contrasts")["data"]
        parts[2] = replay.include_pairs(parts[2], claim, item[::-1])
        with self.assertRaises(ValueError):
            replay.join_pairs(parts, specs, claim)

    def test_bad_handoff(self):
        parts, specs, claim = packets(True)[:3]
        for change in (dict(attempt_id=FOLD.name(True)), dict(route=False), dict(world_limit=True)):
            with self.assertRaises(ValueError):
                replay.join_pairs(parts, specs, dict(claim, **change))

    def test_missing_edge(self):
        parts, specs, claim = packets()[:3]
        item = parts[2].pop("contrasts")["data"]
        item[-1]["edges"] = {}
        parts[2] = replay.include_pairs(parts[2], claim, item)
        _, timing = replay.join_pairs(parts, specs, claim)
        with self.assertRaises(ValueError):
            first.resolve(SIDE, False, specs, setup()[1], timing)
