"""Zero-world tests for prepared role assignment, trace replay and causal order."""

from copy import deepcopy
import itertools
from unittest import TestCase

from creature_cpu_trials import TURN
from creature_cpu_readback import TURN as READER
import creature_cpu_decisions as first
import creature_cpu_contrasts as clocks
import creature_prepared_cpu_grade as grade
import creature_prepared_cpu_readback as proof
import test_creature_cpu_trials as packet_tests


def edge(t):
    step = t*5 + 1 if t is not None else None
    seen = dict(command=step, request=step, control=step, numeric=step) if step else {}
    return dict(first=seen, motors=[step]+[None]*7, direction=[int(bool(step))]+[0]*7, delivered=bool(step))


def panel(route):
    specs = TURN.schedule(route)
    rows = {}
    for s in specs:
        k, case = s["index"], (s["body"], s["sign"], s["inward"])
        turn = case[0] == 1 and not case[2]
        missing = k in (2, 3) and turn and not route
        terminal = 0 if missing or route else 300
        t = 66 if (k == 0 and turn) or k == 1 else 72
        name = s["declaration"]["cell_id"]
        rows[name] = dict(cell_id=name, sign=s["sign"], inward=s["inward"], body=s["body"], arm=s["arm"],
                          repeat=s["repeat"], candidate_index=k, decisions=s["decisions"], steps=s["decisions"]*5,
                          release=t, reason="deadline" if t == 72 else "turn" if k == 0 else "fixed",
                          brake=0 if k == 2 else 12, nonzero=10, positive_loads=1, terminal=terminal, longest=terminal,
                          violations=0, eligible=bool(terminal), failure_codes=[] if terminal else ["terminal"],
                          window=10 if route else 360, gaps=int(missing), first_gap=361 if missing else None,
                          torsos=0, first_torso=None)
    groups = []
    for case, names in clocks.order(specs, TURN, route):
        edges = {}
        for i, j in itertools.combinations(range(len(names)), 2):
            times = [rows[names[k]]["release"] for k in (i,j)]
            edges[f"{i}:{j}"] = edge(0 if 2 in (i,j) else min(times) if times[0] != times[1] else None)
        groups.append(dict(case=case, ids=names, edges=edges))
    return specs, rows, groups


def both(route, specs, rows, groups):
    pairs, pilot, result = first.resolve(TURN, route, specs, rows, groups)
    a, b = proof.verdict(route, rows, groups, pairs)
    if (a, b) != (pilot, result):
        raise AssertionError("Disputed decision")
    return pilot if route else result


class Prepared(TestCase):
    def test_design_and_paths(self):
        self.assertEqual(TURN.design()["seed"], 1061531)
        self.assertEqual(TURN.total(True), (10, 740, 3700))
        self.assertEqual(TURN.total(False), (48, 69120, 345600))
        for role in (True, False):
            self.assertEqual(TURN.schedule(role), READER.source_roles(role))
            self.assertEqual(len(clocks.order(TURN.schedule(role), TURN, role)), 2 if role else 12)

    def test_rehearsal(self):
        result = both(True, *panel(True))
        self.assertEqual(result["releases"], [[66, 66, 72, 72], [72, 66, 72, 72]])
        self.assertTrue(result["complete"])
        self.assertEqual(result["repeat_pairs"], 2)
        self.assertFalse(result["endpoint_authority"])

    def test_repeated_hold_requires_agreement(self):
        specs, rows, groups = panel(True)
        rows[groups[0]["ids"][4]]["positive_loads"] += 1
        with self.assertRaises(ValueError):
            first.resolve(TURN, True, specs, rows, groups)

    def test_early_departures(self):
        for field in ("state", "command", "warm", "observation", "geometry", "prepared", "solver", "reaction",
                      "feet", "constraint", "force", "signed_zero"):
            specs, rows, groups = panel(True)
            pair = groups[0]["edges"]["0:3"]
            pair["first"][field] = 330
            pair["delivered"] = False
            with self.assertRaises(ValueError):
                first.resolve(TURN, True, specs, rows, groups)
            self.assertFalse(proof.admitted(pair))

    def test_simultaneous_input_change(self):
        for field in ("observation", "warm", "prepared"):
            pair = edge(66)
            pair["first"][field] = 331
            pair["delivered"] = False
            self.assertFalse(proof.admitted(pair))
            self.assertFalse(grade.original_edge(pair, 370)["delivered"])

    def test_no_delay_after_command_clock_change(self):
        pair = edge(66)
        pair["first"]["command"] = 326
        pair["delivered"] = False
        self.assertFalse(grade.original_edge(pair, 370)["delivered"])
        self.assertFalse(proof.admitted(pair))

    def test_signed_zero_not_a_target(self):
        bad = dict(first=dict(control=331, request=331, signed_zero=331), delivered=False)
        self.assertFalse(grade.original_edge(bad, 370)["delivered"])
        self.assertFalse(proof.admitted(bad))

    def test_prepared_window(self):
        for t in (0, 65, 72, None):
            specs, rows, groups = panel(True)
            groups[0]["edges"]["1:3"] = edge(t)
            with self.assertRaises(ValueError):
                first.resolve(TURN, True, specs, rows, groups)
            with self.assertRaises(ValueError):
                proof.pilot(rows, groups, first.repetitions(TURN, True, groups, rows))

    def test_response_word(self):
        for name in ("request", "control"):
            pair = edge(66)
            pair["first"][name] = 336
            with self.assertRaises(ValueError):
                grade.original_edge(pair, 370)
            self.assertFalse(proof.admitted(pair))

    def test_late_solver_difference(self):
        pair = edge(66)
        pair["first"].update(geometry=331, state=331, warm=332, observation=336)
        self.assertTrue(proof.admitted(pair))
        self.assertTrue(grade.original_edge(pair, 370)["delivered"])

    def test_changed_coverage(self):
        for patch in (dict(brake=11), dict(release=73), dict(reason="fixed"), dict(first_gap=722, gaps=1),
                      dict(torsos=1), dict(nonzero=0), dict(positive_loads=0), dict(steps=371), dict(sign=-1),
                      dict(window=360), dict(eligible=True), dict(candidate_index=1)):
            specs, rows, groups = panel(True)
            rows[groups[0]["ids"][0]].update(patch)
            with self.assertRaises(ValueError):
                first.resolve(TURN, True, specs, rows, groups)

    def test_transfer_same_timing_never_feedback_credit(self):
        value = both(False, *panel(False))
        self.assertTrue(value["event"]["supported"])
        self.assertTrue(value["fixed"]["supported"])
        self.assertFalse(value["event_over_fixed"])
        self.assertFalse(value["terminal_lead"])
        self.assertEqual(value["eligible"], [12, 12, 10, 10])
        for flag in ("training_data_authority", "physical_acceptance_authority", "release_authority"):
            self.assertIs(value[flag], False)

    def test_body_protection(self):
        for i in range(12):
            specs, rows, groups = panel(False)
            rows[groups[i]["ids"][0]].update(terminal=0, eligible=False, failure_codes=["terminal"])
            self.assertFalse(both(False, specs, rows, groups)["event"]["supported"])

    def test_no_prior_loss(self):
        specs, rows, groups = panel(False)
        rows[groups[8]["ids"][3]].update(gaps=0, first_gap=None)
        result = both(False, specs, rows, groups)
        self.assertEqual(result["event"]["premise"], [False, True])
        self.assertFalse(result["event"]["supported"])

    def test_mechanism_interval(self):
        for offset in (361, 720):
            for change in (dict(gaps=1, first_gap=offset), dict(torsos=1, first_torso=offset)):
                specs, rows, groups = panel(False)
                rows[groups[9]["ids"][0]].update(change)
                self.assertFalse(both(False, specs, rows, groups)["event"]["supported"])

    def test_joint_crossing(self):
        specs, rows, groups = panel(False)
        rows[groups[0]["ids"][1]].update(violations=1, failure_codes=["joint"], eligible=False)
        result = both(False, specs, rows, groups)
        self.assertTrue(result["fixed"]["veto"])
        self.assertFalse(result["fixed"]["supported"])

    def test_event_trigger_and_deadline(self):
        for t, reason in ((13,"turn"), (72,"turn"), (66,"deadline"), (73,"upright")):
            specs, rows, groups = panel(True)
            rows[groups[0]["ids"][0]].update(release=t, reason=reason)
            with self.assertRaises(ValueError):
                first.resolve(TURN, True, specs, rows, groups)

    def test_main_attribution_veto(self):
        specs, rows, groups = panel(False)
        e = groups[8]["edges"]["0:3"]
        e["first"]["geometry"] = 21
        e["delivered"] = False
        result = both(False, specs, rows, groups)
        self.assertTrue(result["event"]["veto"])
        self.assertFalse(result["event"]["supported"])

    def test_dual_motor_history(self):
        for slot in range(4):
            row = packet_tests.TwoReaders().both(TURN, slot)
            self.assertEqual(row["steps"], 370)
            self.assertEqual(row["window"], 10)
            self.assertEqual(row["reason"], "fixed" if slot == 1 else "deadline")

    def test_turn_contacts(self):
        for step in (360, 361, 720, 721):
            score = grade.PreparedScore(dict(index=0), {"compiled":{"geometry":{"initial_torso_center_y_m": .5}}})
            score.solve(dict(step=step), dict(positive={1}, at_floor={1}))
            m = {}
            proof.interval(m, step, {1}, {1})
            self.assertEqual(score.gaps, int(360 < step <= 720))
            self.assertEqual(score.torsos, len(m.get("contacts_torso", [])))
            self.assertEqual(score.gaps, len(m.get("missing", [])))
