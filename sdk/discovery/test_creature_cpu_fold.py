"""No-model checks for placed support and matched loss accounting."""

from copy import deepcopy
import itertools
import struct
import unittest

from creature_cpu_trials import FOLD, fold_angles
from creature_cpu_readback import FOLD as READER
from creature_cpu_fold_grade import SupportScore
import creature_cpu_fold_readback as other
import creature_cpu_decisions as first
import creature_cpu_contrasts as clocks


def setup(route=False):
    specs = FOLD.schedule(route)
    rows = {}
    for item in specs:
        key = item["declaration"]["cell_id"]
        slot = item["placement"]
        passed = not route and (slot in (1, 4) or (slot == 2 and item["inward"]))
        n = 300 if passed else 0
        rows[key] = dict(cell_id=key, sign=item["sign"], inward=item["inward"], body=item["body"],
                         arm=item["arm"], repeat=item["repeat"], candidate_index=3, placement=slot,
                         decisions=item["decisions"], steps=5*item["decisions"], brake=12, release=72,
                         reason="deadline", first=dict(control=61), longest=n, terminal=n, violations=0,
                         positive_loads=30, eligible=passed, failure_codes=[] if passed else ["terminal"],
                         gaps=0, first_gap=None, torsos=0, first_torso=None, window=10 if route else 360,
                         loaded=30, torso_loaded=0, deadline=[.2, .3, 0.], initial_com_z=.2)
    groups = []
    for case, ids in clocks.order(specs, FOLD, route):
        edges = {}
        for i, j in itertools.combinations(range(len(ids)), 2):
            changed = rows[ids[i]]["placement"] != rows[ids[j]]["placement"]
            edges[f"{i}:{j}"] = dict(first=dict(prepared=1, observation=1, state=1) if changed else {},
                                     motors=[None]*8, direction=[0]*8, delivered=False)
        groups.append(dict(ids=ids, case=case, edges=edges))
    return specs, rows, groups


def both(data, route=False):
    specs, rows, groups = data
    pairs, coverage, answer = first.resolve(FOLD, route, specs, rows, groups)
    if other.verdict(route, rows, groups, pairs) != (coverage, answer):
        raise AssertionError("Independent placement decisions differ")
    return coverage if route else answer


def lose(row, violation=False):
    row.update(terminal=299, longest=max(299, row["longest"]), eligible=False, violations=int(violation),
               failure_codes=["terminal", "joint"] if violation else ["terminal"])


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot, cls.main = setup(True), setup()

    def test_roles(self):
        self.assertEqual(FOLD.total(True), (14, 1036, 5180))
        self.assertEqual(FOLD.total(False), (60, 86400, 432000))
        for route in (False, True):
            self.assertEqual(FOLD.schedule(route), READER.source_roles(route))

    def test_poses(self):
        for side in (-1, 1):
            for index in range(5):
                angles = fold_angles(side, index)
                second = other.columns(dict(sign=side, placement=index))
                self.assertEqual(struct.pack("<8d", *angles), struct.pack("<8d", *second))
                self.assertEqual(angles[:4], [-x for x in angles[4:]])
        self.assertEqual(fold_angles(-1, 4), [1.26, .36, 0., 0., -1.26, -.36, 0., 0.])
        self.assertEqual(fold_angles(1, 1), [0., 0., 1.44, 0., 0., 0., -1.44, 0.])

    def test_bad_pose(self):
        for k in (True, .2, -1, 5, "0"):
            with self.assertRaises(ValueError):
                fold_angles(1, k)
            with self.assertRaises(ValueError):
                other.columns(dict(sign=1, placement=k))

    def test_reversed_axis(self):
        for s in (0, True, 1., 2, -3):
            with self.assertRaises(ValueError):
                fold_angles(s, 2)

    def test_full_route(self):
        value = both(self.pilot, True)
        self.assertEqual(value["repeat_pairs"], 4)
        self.assertFalse(value["endpoint_authority"])

    def test_placement_lead(self):
        v = both(self.main)
        self.assertTrue(v["priority"] and v["all_twelve"])
        self.assertFalse(v["controller_advantage"] or v["recovery_established"] or v["release_authority"])
        self.assertEqual(v["complete_gains"], [0, 1, 2])
        self.assertEqual(len(v["pairs"]), 10)

    def test_single_lost_reference(self):
        a = deepcopy(self.main)
        lose(a[1][a[2][0]["ids"][4]])
        v = both(a)
        self.assertFalse(v["priority"] or v["all_twelve"])
        self.assertEqual(len(v["lost"]), 1)

    def test_crossing_even_without_loss(self):
        a = deepcopy(self.main)
        for i in (1, 2, 4):
            lose(a[1][a[2][0]["ids"][i]], i == 4)
        v = both(a)
        self.assertEqual(v["lost"], [])
        self.assertEqual(len(v["complete_gains"]), 2)
        self.assertFalse(v["priority"])

    def test_minimum_of_ten(self):
        a = deepcopy(self.main)
        for j in [0, 1, 6]:
            for i in (1, 2, 4):
                lose(a[1][a[2][j]["ids"][i]])
        v = both(a)
        self.assertEqual(len(v["complete_gains"]), 2)
        self.assertEqual(v["lost"], [])
        self.assertFalse(v["priority"])

    def test_minimum_two_bodies(self):
        a = deepcopy(self.main)
        for g in a[2]:
            if g["case"][0] > 0:
                a[1][g["ids"][2]].update(eligible=True, failure_codes=[], longest=300, terminal=300)
        self.assertFalse(both(a)["priority"])

    def test_exact_boundary(self):
        a = deepcopy(self.main)
        for j in (0, 1):
            for i in (1, 2, 4):
                lose(a[1][a[2][j]["ids"][i]])
        v = both(a)
        self.assertTrue(v["priority"])
        self.assertEqual(len(v["eligible"][4]), 10)
        self.assertFalse(v["all_twelve"])

    def test_refuse_false_terminal(self):
        for key in ("terminal", "longest"):
            a = deepcopy(self.main)
            a[1][a[2][0]["ids"][4]][key] = 299
            with self.assertRaises(ValueError):
                first.resolve(FOLD, False, a[0], a[1], a[2])
            with self.assertRaises(ValueError):
                other.verdict(False, a[1], a[2], [])

    def test_refuse_bad_measurement(self):
        for field, bad in (("loaded", 31), ("torso_loaded", -1), ("brake", 11),
                           ("placement", 0), ("repeat", True), ("first", dict(control=56))):
            a = deepcopy(self.main)
            a[1][a[2][0]["ids"][4]][field] = bad
            with self.assertRaises(ValueError):
                both(a)

    def test_refuse_missing_arm(self):
        a = deepcopy(self.main)
        del a[1][a[2][1]["ids"][2]]
        with self.assertRaises(ValueError):
            both(a)

    def test_refuse_duplicate(self):
        a = deepcopy(self.main)
        a[0][3]["placement"] = 4
        with self.assertRaises(ValueError):
            both(a)

    def test_refuse_main_repeat(self):
        a = deepcopy(self.main)
        a[0][-1]["repeat"] = True
        with self.assertRaises(ValueError):
            both(a)

    def test_refuse_wrong_start(self):
        for channel in ("prepared", "observation", "state"):
            a = deepcopy(self.main)
            a[2][0]["edges"]["0:4"]["first"][channel] = 2
            with self.assertRaises(ValueError):
                both(a)

    def test_refuse_early_action(self):
        a = deepcopy(self.main)
        e = a[2][0]["edges"]["1:4"]
        e["motors"][2], e["direction"][2] = 56, 1
        e["first"].update(numeric=56, request=56, control=56)
        with self.assertRaises(ValueError):
            both(a)

    def test_refuse_stale_replica(self):
        for name in ("1:5", "4:6"):
            a = deepcopy(self.pilot)
            a[2][0]["edges"][name]["first"]["warm"] = 3
            with self.assertRaises(ValueError):
                both(a, True)

    def test_refuse_repeat_grade(self):
        a = deepcopy(self.pilot)
        a[1][a[2][1]["ids"][6]]["loaded"] = 29
        with self.assertRaises(ValueError):
            both(a, True)

    def test_support_features(self):
        spec = self.main[0][4]
        c = dict(compiled=dict(geometry=dict(initial_torso_center_y_m=.5)))
        score = SupportScore(spec, c)
        memory = {"role": spec}
        for n in range(1, 721):
            loaded = {1, 9} if n % 2 else set()
            x = dict(step=n, center_of_mass=[0., 0., n*.001],
                     qpos=[0.]*4 + [.5, .25] + [0.]*9, qvel=[.25]*14)
            score.solve(x, dict(at_floor={9}, positive=loaded))
            other.note(memory, x, loaded)
        score.release = 72
        y = score.finish()
        self.assertEqual(y["loaded"], 15)
        self.assertEqual(y["torso_loaded"], 15)
        self.assertEqual(y["deadline"], [.36, .375, .25])
        self.assertEqual(y["initial_com_z"], .001)
        for key, value in other.fold_features(memory).items():
            self.assertEqual(y[key], value)

    def test_refuse_short_observation(self):
        with self.assertRaises(ValueError):
            other.fold_features(dict(late=[]))
        score = SupportScore(self.main[0][4], dict(compiled=dict(geometry=dict(initial_torso_center_y_m=.4))))
        with self.assertRaises(ValueError):
            score.finish()

    def test_forbid_silent_veto(self):
        for k, v in (("failure_codes", ["terminal"]), ("violations", True),
                     ("candidate_index", 2), ("terminal", True), ("deadline", [0., float("nan"), 0.])):
            data = deepcopy(self.main)
            row = data[1][data[2][0]["ids"][1]]
            lose(row, True)
            row[k] = v
            with self.assertRaises(ValueError):
                both(data)
            with self.assertRaises(ValueError):
                other.verdict(False, data[1], data[2], [])

    def test_case_matches_direction(self):
        for key in ("body", "sign", "inward"):
            data = deepcopy(self.main)
            row = data[1][data[2][0]["ids"][1]]
            row[key] = {"sign": -row["sign"], "body": 2, "inward": not row["inward"]}[key]
            with self.assertRaises(ValueError):
                both(data)
            with self.assertRaises(ValueError):
                other.verdict(False, data[1], data[2], [])

    def test_asymmetric_occupancy(self):
        for key in ("loaded", "torso_loaded"):
            left = deepcopy(self.main)
            row = left[1][left[2][-1]["ids"][4]]
            row[key] = True
            with self.assertRaises(ValueError):
                both(left)
            with self.assertRaises(ValueError):
                other.verdict(False, left[1], left[2], [])

    def test_release_after_brake(self):
        a = deepcopy(self.pilot)
        rows = a[1]
        ids = a[2][0]["ids"]
        for idx in [1, 5]:
            rows[ids[idx]].update(reason="upright", release=34)
        self.assertTrue(both(a, True)["complete"])
        rows[ids[5]]["reason"] = "deadline"
        with self.assertRaises(ValueError):
            both(a, True)

    def test_measured_placement_not_delivery(self):
        data = deepcopy(self.main)
        e = data[2][0]["edges"]["0:4"]
        e["first"].update(request=61, control=61, numeric=61)
        e["motors"][6] = 61
        e["direction"][6] = -1
        self.assertFalse(both(data)["controller_advantage"])
        e["delivered"] = True
        with self.assertRaises(ValueError):
            both(data)
        with self.assertRaises(ValueError):
            other.verdict(False, data[1], data[2], [])

    def test_no_angular_measurement_loss(self):
        for field, value in (("deadline", [0., .1]), ("initial_com_z", float("inf")),
                             ("deadline", [0., .7, "1"])):
            data = deepcopy(self.main)
            data[1][data[2][0]["ids"][4]][field] = value
            with self.assertRaises(ValueError):
                both(data)
            with self.assertRaises(ValueError):
                other.verdict(False, data[1], data[2], [])
