"""Before physics, exercise the actual assignment and packet path at each registered size."""

from copy import deepcopy
import unittest

import creature_cpu_trials as cpu
import creature_drive_history as replay
import creature_drive_permit as gate
import creature_inverted_gather as gather
import creature_compressed_gather as compression
import creature_rocking_drive as rocking
import creature_axial_drive as axial
import creature_braced_pitch as braced
import creature_leverage_pitch as leverage
import creature_reversal_pitch as reversal

# List the expected clock and attempt identities independently of the production map.
ROLES = (
    ("sdk2-cpu-arrival-route-v2", True, 14),
    ("sdk2-cpu-arrival-v2", False, 84),
    ("sdk2-cpu-seek-duration-route-v2", True, 12),
    ("sdk2-cpu-seek-duration-v2", False, 60),
    ("sdk2-drive-gather-route-v1", True, 17),
    ("sdk2-drive-gather-v1", False, 80),
    ("sdk2-cpu-prepared-release-route-v1", True, 10),
    ("sdk2-cpu-prepared-release-v1", False, 48),
    ("sdk2-cpu-stopping-route-v1", True, 16),
    ("sdk2-cpu-stopping-v1", False, 72),
    ("sdk2-drive-compression-route-v1", True, 27),
    ("sdk2-drive-compression-v1", False, 104),
    ("sdk2-cpu-fold-route-v1", True, 14),
    ("sdk2-cpu-fold-v1", False, 60),
    ("sdk2-drive-rocking-route-v1", True, 41),
    ("sdk2-drive-rocking-v1", False, 128),
    ("sdk2-cpu-side-route-v1", True, 16),
    ("sdk2-cpu-side-v1", False, 48),
    ("sdk2-drive-axial-route-v1", True, 59),
    ("sdk2-drive-axial-v1", False, 160),
    ("sdk2-drive-braced-route-v1", True, 18),
    ("sdk2-drive-braced-v1", False, 32),
    ("sdk2-drive-leverage-route-v1", True, 26),
    ("sdk2-drive-leverage-v1", False, 48),
    ("sdk2-drive-reversal-route-v2", True, 34),
    ("sdk2-drive-reversal-v2", False, 64),
    ("sdk2-cpu-impact-route-v1", True, 16),
    ("sdk2-cpu-impact-v1", False, 128),
    ("sdk2-cpu-landing-route-v1", True, 16),
    ("sdk2-cpu-landing-v1", False, 56),
)


def width(name):
    return 4 if any(k in name for k in ("gather", "prepared", "compression", "fold", "rocking", "cpu-side", "axial", "braced",
                                        "leverage", "reversal")) else 2


def specimen(role):
    attempt, route, total = role
    specs = [dict(declaration=dict(cell_id=f"arm_{i}"), decisions=i + 1, signed=-0.) for i in range(total)]
    claim = dict(attempt_id=attempt, route=route, world_limit=total, stamp="current")
    expected = [dict(spec=s, details=[i], grade=dict(cell=f"arm_{i}", steps=5 * (i+1))) for i, s in enumerate(specs)]
    parts = [replay.make_packet(slot, specs, claim, deepcopy(expected[slot::width(attempt)]))
             for slot in range(width(attempt))]
    return specs, claim, expected, parts


class ReplayRoles(unittest.TestCase):
    def test_frozen_map(self):
        self.assertEqual({k: (r, n) for k, r, n in ROLES}, replay.SPLIT_ROLES)
        for k, r, _ in ROLES:
            expected = {"arrival": cpu.ARRIVAL, "seek": cpu.SEEK, "gather": gather, "prepared": cpu.TURN,
                        "stopping": cpu.STOP, "compression": compression, "fold": cpu.FOLD, "rocking": rocking,
                        "side": cpu.SIDE, "axial": axial, "braced": braced, "leverage": leverage,
                        "reversal": reversal, "impact": cpu.IMPACT, "landing": cpu.LANDING}
            self.assertIs(gate.select(k), expected[k.split("-")[2]])
            self.assertEqual(r, "-route-" in k)

    def test_full_plan_order(self):
        owners = (cpu.ARRIVAL, cpu.SEEK, gather, cpu.TURN, cpu.STOP, compression, cpu.FOLD, rocking, cpu.SIDE, axial, braced,
                  leverage, reversal, cpu.IMPACT, cpu.LANDING)
        for study, start in zip(owners, range(0, len(ROLES), 2), strict=True):
            pair = ROLES[start:start+2]
            plan = dict(route=pair[0][0], id=pair[1][0], route_worlds=pair[0][2], worlds=pair[1][2],
                        reader_parts=width(pair[0][0]))
            outcomes = replay.rehearse(study, plan)
            with self.assertRaises(ValueError):
                replay.rehearse(study, dict(plan, id=plan["route"]))
            with self.assertRaises(ValueError):
                replay.rehearse(study, dict(plan, reader_parts=6-plan["reader_parts"]))
            for (name, route, n), result in zip(pair, outcomes, strict=True):
                cells = [s["declaration"]["cell_id"] for s in study.schedule(route)]
                self.assertEqual(len(set(cells)), n)
                sizes = [len(cells[k::width(name)]) for k in range(width(name))]
                self.assertEqual(result, dict(attempt=name, cells=cells, sizes=sizes))

    def test_legacy_sizes_only(self):
        for n in (13, 72, 17, 104):
            for slot in (0, 1):
                self.assertEqual(replay.indices(slot, n), list(range(slot, n, 2)))
        for n in (10, 12, 14, 16, 18, 27, 32, 34, 48, 60, 64, 80, 84, True, 17.):
            with self.assertRaises(ValueError):
                replay.indices(0, n)

    def test_failed_predecessor_does_not_reopen(self):
        for name, route, n in ROLES:
            old = name[:-1] + ("1" if name.endswith("v2") else "0")
            with self.assertRaises(ValueError):
                gate.select(old)
            with self.assertRaises(ValueError):
                replay.assigned(1, n, dict(attempt_id=old, route=route, world_limit=n))

    def test_serial_order(self):
        for role in ROLES:
            specs, claim, expected, parts = specimen(role)
            self.assertEqual(replay.ordered(parts, specs, claim), expected)
            for s, part in enumerate(parts):
                self.assertEqual(part["indices"], list(range(s, len(specs), width(role[0]))))
                self.assertEqual(part["worlds"], 0)
                self.assertEqual(part["steps"], 0)

    def test_wrong_parity(self):
        for role in ROLES:
            specs, claim, _, _ = specimen(role)
            for slot in (-1, width(role[0]), None, 1., False, True):
                with self.assertRaises(ValueError):
                    replay.assigned(slot, len(specs), claim)

    def test_wrong_count(self):
        for role in ROLES:
            specs, claim, _, _ = specimen(role)
            n = len(specs)
            invalid = [v for v in (13, 72, 17, 104, *(r[2] for r in ROLES)) if v != n]
            for wrong in (n-1, n+1, *invalid, True, float(n), 0):
                with self.assertRaises(ValueError):
                    replay.assigned(0, wrong, claim)
                with self.assertRaises(ValueError):
                    replay.assigned(0, n, dict(claim, world_limit=wrong))

    def test_wrong_role(self):
        for role in ROLES:
            specs, claim, _, _ = specimen(role)
            for wrong in (not role[1], int(role[1]), None):
                with self.assertRaises(ValueError):
                    replay.assigned(0, len(specs), dict(claim, route=wrong))

    def test_mixed_sources(self):
        for role in ROLES:
            specs, claim, _, parts = specimen(role)
            for other, _, _ in ROLES:
                if other != role[0]:
                    with self.assertRaises(ValueError):
                        replay.ordered(parts, specs, dict(claim, attempt_id=other))
            with self.assertRaises(ValueError):
                replay.ordered(parts, specs, dict(claim, stamp="old"))

    def test_slot_sets(self):
        for role in ROLES:
            specs, claim, _, parts = specimen(role)
            for invalid in (parts * 2, parts[:1], [], parts[::-1], [parts[0]] * len(parts)):
                with self.assertRaises(ValueError):
                    replay.ordered(invalid, specs, claim)

    def test_rebuilt_invalid_subsets(self):
        for role in ROLES:
            specs, claim, _, parts = specimen(role)
            for s, p in enumerate(parts):
                d = p["data"]
                for bad in (d[::-1], d[1:], d+d[:1], d[:1]*len(d), parts[(s+1) % len(parts)]["data"]):
                    new = replay.make_packet(s, specs, claim, bad)
                    with self.assertRaises(ValueError):
                        replay.verify_packet(new, s, specs, claim)

    def test_rehashed_malformed_rows(self):
        for role in ROLES:
            specs, claim, _, parts = specimen(role)
            for s, p in enumerate(parts):
                d = p["data"]
                for change in (dict(details=[]), dict(grade=dict(cell="alien", steps=d[0]["grade"]["steps"])),
                               dict(spec=dict(d[0]["spec"], signed=0.)),
                               dict(grade=dict(d[0]["grade"], steps=0))):
                    forged = replay.make_packet(s, specs, claim, [dict(d[0], **change), *d[1:]])
                    with self.assertRaises(ValueError):
                        replay.verify_packet(forged, s, specs, claim)

    def test_envelope_and_body(self):
        for role in ROLES:
            specs, claim, _, parts = specimen(role)
            for s, p in enumerate(parts):
                for change in (dict(extra=1), dict(steps=1), dict(worlds=1), dict(source="0"*64),
                               dict(attempt="alien"), dict(indices=p["indices"][::-1]), dict(slot=not s),
                               dict(digest="0"*64), dict(data=p["data"][::-1])):
                    with self.assertRaises(ValueError):
                        replay.verify_packet(dict(p, **change), s, specs, claim)
