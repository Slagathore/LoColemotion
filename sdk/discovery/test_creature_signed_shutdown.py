"""Both readers must account for removal independently of action and response."""
import json
import unittest

from run_creature_feedback import check_shutdown
from check_creature_feedback import reconstruct_shutdown


class TestSignedShutdown(unittest.TestCase):
    result = 'LOCO_ROUTE_RESULT {}\n'
    prefix = 'LOCO_ROUTE_SHUTDOWN '
    packet = dict(cell_id="godot_jolt_metered_2_1_5_0", decisions=145)

    def line(self, **changes):
        proof = dict(cell=self.packet["cell_id"], initial=3, terminal=148, tick=145,
                     empty=149, finish=151, nodes=29, remaining=0)
        return self.prefix + json.dumps(dict(proof, **changes)) + "\n"

    def refuse(self, raw):
        with self.assertRaises(ValueError):
            check_shutdown(raw, self.packet)
        with self.assertRaises(AssertionError):
            reconstruct_shutdown(raw, self.packet)

    def test_bounded_delays(self):
        for i in range(1, 9):
            raw = self.line(empty=148+i, finish=150+i) + self.result
            check_shutdown(raw, self.packet)
            self.assertEqual(reconstruct_shutdown(raw, self.packet)["empty"], 148+i)

    def test_full_start(self):
        p = dict(cell_id="godot_jolt_4_1_7_0", decisions=1440)
        raw = self.line(cell=p["cell_id"], tick=1440, terminal=1443, empty=1444, finish=1446) + self.result
        check_shutdown(raw, p)
        self.assertEqual(reconstruct_shutdown(raw, p)["tick"], 1440)

    def test_absent(self):
        self.refuse(self.result)

    def test_repeated(self):
        self.refuse(self.line() * 2 + self.result)

    def test_late(self):
        self.refuse(self.result + self.line())

    def test_cell(self):
        self.refuse(self.line(cell="another") + self.result)

    def test_clock(self):
        for row in (dict(tick=144), dict(initial=4), dict(terminal=147), dict(initial=-1)):
            self.refuse(self.line(**row) + self.result)

    def test_wrong_delay(self):
        for wait in (0, 9):
            self.refuse(self.line(empty=148+wait, finish=150+wait) + self.result)

    def test_wrong_duration(self):
        for finish in (150, 152):
            self.refuse(self.line(finish=finish) + self.result)

    def test_incomplete_removal(self):
        for row in (dict(nodes=28), dict(remaining=1)):
            self.refuse(self.line(**row) + self.result)

    def test_types(self):
        for row in (dict(remaining=False), dict(nodes=29.0), dict(finish="151")):
            self.refuse(self.line(**row) + self.result)

    def test_field_set(self):
        self.refuse(self.line(extra=0) + self.result)
        self.refuse(self.line().replace("{", '{"tick": 145, ') + self.result)
