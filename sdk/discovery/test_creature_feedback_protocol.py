"""Refuse missing or altered feedback replies and over-budget host projections."""

import json
import unittest

from creature_command_observation import interior_force_words, rounded
from creature_feedback_files import audit_names
from creature_feedback_session import check_consumption
from creature_feedback_replay import read_names, feedback_forces
import creature_feedback_contract as contract


def check_examples(scan):
    n = 0
    sample = {k: b"" for k in ("ask_0000.json", "reply_0000.json", "ask_0001.json", "control.jsonl")}
    retry = dict(attempt=0, errno=13, winerror=None)
    name = "ask_0000.access.json"

    def run(files, host="mujoco", steps=1, extra=()):
        return scan([*files, *extra], files.__getitem__, steps, host)

    def reject(*args):
        try:
            run(*args)
        except (ValueError, TypeError, AssertionError, KeyError, IndexError):
            return 1
        raise AssertionError("Expected rejection")

    def note(file="ask_0000.json", failures=None):
        packet = dict(file=file, failures=[retry] if failures is None else failures)
        return json.dumps(packet, sort_keys=True, separators=(",", ":")).encode() + b"\n"

    for host in ("mujoco", "godot_jolt", "rapier_parry"):
        assert run(sample, host) == {} and run(dict(sample, **{name: note()}), host) == {"ask_0000.json": 1}
        n += 2
        rows = [dict(retry, attempt=k, winerror=32) for k in range(6)]
        assert run(dict(sample, **{name: note(failures=rows)}), host) == {"ask_0000.json": 6}
        n += 1
        for bad in ("ask_0000.json.writing", "REPLY_0000.JSON", "ask_0002.json", "reply_0001.json",
                    "ASK_0000.access.json", "reply_0001.access.json", "ask_f.json", "ask_000.json",
                    "extra.access.json", "abort.txt", "abort.TXT", "unbound.json", "EXTRA", "stale.tmp"):
            n += reject(dict(sample, **{bad: note()}), host)
        for broken in (b"", note("reply_0000.json"), note() + b" ", note(failures=[]),
                       note(failures=rows + [dict(retry, attempt=6)]), note(failures=[retry] * 2),
                       note(failures=[dict(retry, attempt=False)]), note(failures=[dict(retry, extra=2)]),
                       note(failures=[dict(retry, errno=1)]), note(failures=[dict(retry, winerror=32.0)]),
                       note(failures=[dict(retry, winerror=17)]), note().replace(b'"failures"', b'"fail"'),
                       note().replace(b'"errno":13', b'"errno":13,"errno":13')):
            n += reject(dict(sample, **{name: broken}), host)
        n += reject(sample, host, True)
        n += reject(sample, host, 1, ("samples.jsonl" if host != "mujoco" else "Godot",))
        known=("control.jsonl", "stderr.log", "leaf.json", "cleanup.json", "stdout.log", "contained.permit",
               "world-claimed.txt")
        associated=(*known, *(("samples.jsonl",) if host=="mujoco" else ()))
        assert run(dict(sample, **dict.fromkeys(associated,b"")),host)=={}
        n += 1
        n += reject(sample, host, 1, ("ask_0000.json",))
        for file in list(sample)[:3]:
            part = dict(sample)
            del part[file]
            n += reject(part, host)
        both = dict(sample, **{name: note(), "reply_0000.access.json": note("reply_0000.json")})
        if host == "mujoco":
            assert len(run(both)) == 2
            n += 1
        else:
            n += reject(both, host)
    for host, error, value in (("rapier_parry", "os_error", 32), ("godot_jolt", "open_error", "open_refused")):
        record = dict(attempt=0)
        record[error] = value
        packet = note("reply_0000.json", [record])
        key = "reply_0000.access.json"
        event = dict(sample, **{key: packet})
        assert run(event, host) == {"reply_0000.json": 1}
        n += 1
        n += reject(event, "mujoco")
        n += reject(event, "godot_jolt" if host == "rapier_parry" else "rapier_parry")
        n += reject(dict(sample, **{name: note(failures=[record])}), host)
        for val in (False, "sharing", 32.0, 99, None):
            bad = dict(record)
            bad[error] = val
            n += reject(dict(sample, **{key: note("reply_0000.json", [bad])}), host)
    return n


def fixture(limits):
    actuators = [dict(maximum_impulse_nms=n) for n in limits]
    return dict(morphology=dict(morphology_spec=dict(actuators=actuators)))


class Protocol(unittest.TestCase):
    def test_live_inventory(self):
        self.assertEqual(check_examples(audit_names), 132)

    def test_replay_inventory(self):
        self.assertEqual(check_examples(read_names), 132)

    def test_both_receipts(self):
        for step, expected in ((0, ""), (1, "b" * 64), (1440, "0" * 64)):
            check_consumption(dict(tick=step, consumed_reply_sha256=expected), expected)

    def test_absent_receipt(self):
        for tick in (0, 1, 33, 1440):
            with self.assertRaises(ValueError):
                check_consumption(dict(tick=tick), "")

    def test_duplicate_origin(self):
        with self.assertRaises(ValueError):
            check_consumption(dict(tick=1, consumed_reply_sha256=""), "")

    def test_receipt_from_another_step(self):
        with self.assertRaises(ValueError):
            check_consumption(dict(tick=1, consumed_reply_sha256="a" * 64), "b" * 64)

    def test_stale_initial(self):
        with self.assertRaises(ValueError):
            check_consumption(dict(tick=0, consumed_reply_sha256="b" * 64), "b" * 64)

    def test_malformed_receipt(self):
        for invalid in ("x" * 64, "a" * 63, "b" * 65, True, None):
            with self.assertRaises(ValueError):
                check_consumption(dict(tick=1440, consumed_reply_sha256=invalid), invalid)

    def test_stale_policy(self):
        plan = contract.load(contract.PLAN)
        for key in ("force_policy", "reply_policy", "schema_version", "id", "route"):
            with self.assertRaises(ValueError):
                contract.validate_plan(dict(plan, **{key: "prior"}))

    def test_fixture_hash(self):
        plan = contract.load(contract.PLAN)
        plan["transport_plan"]["fixture"]["ask_0692.json"] = "f" * 64
        with self.assertRaises(ValueError):
            contract.validate_plan(plan)

    def test_wrong_motor_count(self):
        for count in (7, 9):
            trial = fixture([0.05] * count)
            with self.assertRaises(ValueError):
                interior_force_words(trial, rounded(1 / 120))
            with self.assertRaises(AssertionError):
                feedback_forces(trial)

    def test_unknown_budget(self):
        for bad in (0.0, -0.1, 1e-35, 1e22, float("nan"), float("inf"), False, 1, "0.5"):
            trial = fixture([0.2] * 7 + [bad])
            with self.assertRaises(ValueError):
                interior_force_words(trial, rounded(1 / 120))
            with self.assertRaises(AssertionError):
                feedback_forces(trial)

    def test_keep_exact(self):
        dt = rounded(1 / 120)
        condition = fixture([dt] * 8)
        self.assertEqual(feedback_forces(condition), [[1065353216, 1065353216]] * 8)
        self.assertEqual(interior_force_words(condition, dt), [1065353216] * 8)

    def test_boundary_113(self):
        p = fixture([0.0035233592683204373 * 16] * 8)
        self.assertEqual(feedback_forces(p), [[1087928742, 1087928741]] * 8)
        self.assertEqual(interior_force_words(p, rounded(1 / 120)), [1087928741] * 8)

    def test_live_projection(self):
        plan = contract.load(contract.PLAN)
        verified = contract.load(contract.checked(contract.ROOT, plan["force_result"]))["assessment"]
        values = verified["envelopes"]
        cohort = contract.fresh_packets(plan, "0" * 40, True, "test")
        for p in cohort:
            self.assertEqual(p["feedback_schema"], "locolemotion_feedback_session_v3")
            wanted = [[x["old"]["word"], x["candidate"]["word"]] for x in values[p["name"]]]
            self.assertEqual(feedback_forces(p), wanted)
            self.assertEqual(interior_force_words(p, rounded(1 / 120)), [y for _, y in wanted])

    def test_retained_reply(self):
        folder = contract.ARCHIVE / "sdk2-feedback-walk-v2" / "motion-godot_jolt_0_baseline"
        expected = contract.load(contract.PLAN)["transport_plan"]["fixture"]
        for file in ("ask_0692.json", "reply_0692.json"):
            self.assertEqual(contract.sha(folder / file), expected[file])
