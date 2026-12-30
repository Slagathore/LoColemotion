"""Replay every command and solve once per pass, without constructing physics."""

import hashlib
import os
from pathlib import Path
import sys

from creature_batch import bridge, require
import creature_drive_permit as permit
from creature_point_history import encode, equal, read, repeats, replay


def store(path, value):
    with path.open("xb") as out:
        out.write(encode(value) + b"\n")


def indices(slot, count):
    require(
        type(slot) is int and slot in (0, 1) and type(count) is int and count in (13, 72, 17, 104),
        "Unregistered replay partition",
    )
    return list(range(slot, count, 2))


SPLIT_ROLES = {
    "sdk2-drive-compression-route-v1": (True, 27),
    "sdk2-drive-compression-v1": (False, 104),
    "sdk2-cpu-stopping-route-v1": (True, 16),
    "sdk2-cpu-stopping-v1": (False, 72),
    "sdk2-cpu-prepared-release-route-v1": (True, 10),
    "sdk2-cpu-prepared-release-v1": (False, 48),
    "sdk2-cpu-side-route-v1": (True, 16),
    "sdk2-cpu-side-v1": (False, 48),
    "sdk2-cpu-impact-route-v1": (True, 16),
    "sdk2-cpu-impact-v1": (False, 128),
    "sdk2-cpu-landing-route-v1": (True, 16),
    "sdk2-cpu-landing-v1": (False, 56),
    "sdk2-cpu-fold-route-v1": (True, 14),
    "sdk2-cpu-fold-v1": (False, 60),
    "sdk2-drive-rocking-route-v1": (True, 41),
    "sdk2-drive-rocking-v1": (False, 128),
    "sdk2-drive-axial-route-v1": (True, 59),
    "sdk2-drive-axial-v1": (False, 160),
    "sdk2-drive-braced-route-v1": (True, 18),
    "sdk2-drive-braced-v1": (False, 32),
    "sdk2-drive-leverage-route-v1": (True, 26),
    "sdk2-drive-leverage-v1": (False, 48),
    "sdk2-drive-reversal-route-v2": (True, 34),
    "sdk2-drive-reversal-v2": (False, 64),
    "sdk2-cpu-arrival-route-v2": (True, 14),
    "sdk2-cpu-arrival-v2": (False, 84),
    "sdk2-cpu-seek-duration-route-v2": (True, 12),
    "sdk2-cpu-seek-duration-v2": (False, 60),
    "sdk2-drive-gather-route-v1": (True, 17),
    "sdk2-drive-gather-v1": (False, 80),
}


def reader_count(attempt):
    # Use the wider split only for the enumerated four-reader roles.
    return 4 if attempt in (
        "sdk2-drive-gather-route-v1", "sdk2-drive-gather-v1",
        "sdk2-drive-compression-route-v1", "sdk2-drive-compression-v1",
        "sdk2-cpu-prepared-release-route-v1", "sdk2-cpu-prepared-release-v1",
        "sdk2-cpu-side-route-v1", "sdk2-cpu-side-v1",
        "sdk2-cpu-fold-route-v1", "sdk2-cpu-fold-v1",
        "sdk2-drive-rocking-route-v1", "sdk2-drive-rocking-v1",
        "sdk2-drive-axial-route-v1", "sdk2-drive-axial-v1",
        "sdk2-drive-braced-route-v1", "sdk2-drive-braced-v1",
        "sdk2-drive-leverage-route-v1", "sdk2-drive-leverage-v1",
        "sdk2-drive-reversal-route-v2", "sdk2-drive-reversal-v2",
    ) else 2


def assigned(slot, count, claim):
    """Admit new split sizes only for their exact, bounded attempt and role."""
    attempt = claim["attempt_id"]
    require(type(attempt) is str, "Missing split identity")
    if attempt not in SPLIT_ROLES:
        # Legacy widths overlap new campaigns. Reject unknown IDs even when
        # their count happens to match one of the historical two-way splits.
        old = permit.select(attempt)
        require(old in (permit.delay, permit.support, permit.release, permit.stagger, permit.easing),
                "Unknown two-way replay")
        route = "-route-" in attempt
        total = (13 if route else 72) if old is permit.delay else (17 if route else 104)
        require(claim.get("route") is route and type(claim.get("world_limit")) is int
                and count == total == claim["world_limit"], "Wrong legacy replay size")
        return indices(slot, count)
    route, total = SPLIT_ROLES[attempt]
    width = reader_count(attempt)
    require(
        type(slot) is int and 0 <= slot < width and type(count) is int
        and type(claim.get("world_limit")) is int and claim.get("route") is route
        and count == total == claim["world_limit"],
        "Wrong replay role, count or slot",
    )
    return list(range(slot, total, width))


def rehearse(study, plan):
    """Exercise the real split, packet checks and reduction with zero native steps."""
    joined = []
    for route in (True, False):
        specs = list(study.schedule(route))
        attempt = plan["route" if route else "id"]
        count = plan["route_worlds" if route else "worlds"]
        require(permit.select(attempt) is study, "Unrelated panel for replay")
        require(SPLIT_ROLES.get(attempt) == (route, count) and count == len(specs), "Wrong replay rehearsal")
        claim = dict(attempt_id=attempt, route=route, world_limit=count, source="synthetic")
        expected = [
            dict(spec=s, grade=dict(cell=s["declaration"]["cell_id"], steps=s["decisions"] * 5),
                 details=[dict(synthetic=True, position=i)])
            for i, s in enumerate(specs)
        ]
        parts = []
        width = reader_count(attempt)
        require(plan["reader_parts"] == width, "Incorrect planned replay width")
        for slot in range(width):
            rows = assigned(slot, len(specs), claim)
            require(rows == list(range(slot, count, width)), "Rehearsed split changed")
            parts.append(make_packet(slot, specs, claim, [expected[i] for i in rows]))
        records = ordered(parts, specs, claim)
        require(equal(records, expected), "Different serial and split rehearsal")
        joined.append(dict(attempt=attempt, sizes=[len(p["indices"]) for p in parts],
                           cells=[x["grade"]["cell"] for x in records]))
    return joined


def make_packet(slot, specs, claim, items):
    return dict(
        attempt=claim["attempt_id"],
        source=permit.identity(claim),
        slot=slot,
        indices=assigned(slot, len(specs), claim),
        worlds=0,
        steps=0,
        data=items,
        digest=hashlib.sha256(encode(items)).hexdigest(),
    )


def verify_packet(packet, slot, specs, claim):
    items = packet["data"]
    require(equal(packet, make_packet(slot, specs, claim, items)), "Replay source or partition mismatch")
    rows = assigned(slot, len(specs), claim)
    require(len(rows) == len(items), "Partial reader")
    for position, item in zip(rows, items, strict=True):
        spec = specs[position]
        require(
            equal(item["spec"], spec)
            and item["details"]
            and item["grade"]["cell"] == spec["declaration"]["cell_id"]
            and item["grade"]["steps"] == spec["decisions"] * 5,
            "Unbound episode",
        )
    return rows


def ordered(packets, specs, claim):
    require(len(packets) == reader_count(claim["attempt_id"]), "Require every registered reader")
    records = [None] * len(specs)
    for slot, packet in enumerate(packets):
        rows = verify_packet(packet, slot, specs, claim)
        for pos, item in zip(rows, packet["data"], strict=True):
            require(records[pos] is None, "Overlapping readers")
            records[pos] = item
    require(all(records), "Unreduced episode")
    return records



def include_pairs(packet, claim, entries):
    """Bind complete treatment groups to the same replay worker as its episode packet."""
    slot = packet["slot"]
    require("contrasts" not in packet and packet["source"] == permit.identity(claim)
            and packet["attempt"] == claim["attempt_id"] and type(slot) is int and slot in range(4)
            and type(claim["route"]) is bool and permit.select(claim["attempt_id"]) is permit.cpu.SIDE
            and claim["attempt_id"] == permit.cpu.SIDE.name(claim["route"]),
            "Unregistered comparison worker")
    n = 4 if claim["route"] else 24
    indexes = list(range(slot, n, 4))
    require(type(entries) is list and len(entries) == len(indexes), "Missing signed placement comparison")
    group = dict(slot=slot, source=packet["source"], indices=indexes, data=entries)
    return dict(packet, contrasts=dict(group, digest=hashlib.sha256(encode(group)).hexdigest()))


def join_pairs(packets, specs, claim):
    import creature_cpu_contrasts as clocks

    require(len(packets) == 4, "Require four placement workers")
    expected = clocks.order(specs, permit.cpu.SIDE, claim["route"])
    combined = [None] * len(expected)
    bare = []
    for slot, packet in enumerate(packets):
        require(type(packet) is dict and type(packet.get("contrasts")) is dict
                and type(packet["contrasts"].get("data")) is list, "Missing contrast packet")
        item = {k: v for k, v in packet.items() if k != "contrasts"}
        verify_packet(item, slot, specs, claim)
        block = packet["contrasts"]
        require(equal(packet, include_pairs(item, claim, block["data"])), "Comparison digest or partition")
        for i, row in zip(block["indices"], block["data"], strict=True):
            case, cells = expected[i]
            require(combined[i] is None and type(row) is dict and set(row) == {"case", "ids", "edges"}
                    and equal(row["case"], case) and equal(row["ids"], cells), "Comparison row substitution")
            combined[i] = row
        bare.append(item)
    require(all(combined), "Missing comparison")
    return bare, combined


def reduce_all(folder, claim, specs, records, *, split_timing=None):
    root = folder / "episodes"
    route = claim["route"]
    study = permit.select(claim["attempt_id"])
    require(
        equal(specs, study.schedule(route)) and len(records) == len(specs) == claim["world_limit"],
        "Changed replay schedule",
    )
    require(split_timing is None or study is permit.cpu.SIDE, "Unregistered comparison path")
    details = {}
    rows = []
    for s, item in zip(specs, records, strict=True):
        cell = s["declaration"]["cell_id"]
        require(cell not in details and equal(s, item["spec"]), "Duplicate or substituted episode")
        rows.append(item["grade"])
        details[cell] = item["details"]
    study.validate_report(specs, rows)
    report = dict(reports=rows, design_sha256=study.DESIGN_SHA, route=route)
    require(equal(report, read(root / "worker.json")), "Worker and numerical replay disagree")
    require(
        {p.name for p in root.iterdir()} == set(details) | {"worker.json"}
        and all(not p.is_symlink() and p.resolve(strict=True).parent == root for p in root.iterdir()),
        "Unexpected episode inventory",
    )
    if study in permit.cpu.TRIALS:
        import creature_cpu_contrasts
        import creature_cpu_decisions
        timing = (creature_cpu_contrasts.reduce_history(root, specs, study, route)
                  if split_timing is None else split_timing)
        pairs, coverage, comparison = creature_cpu_decisions.resolve(study, route, specs, details, timing)
    else:
        pairs = repeats(root, report, details)
        repeats_needed = (16 if study is permit.reversal else 12 if study is permit.leverage else 8 if study is permit.braced
                          else 18 if study is permit.axial else 10 if study is permit.rocking
                          else 4 if study is permit.compression else 2)
        require(len(pairs) == (repeats_needed if route else 0), "Changed repeat population")
        timing = study.contrasts(specs, root)
        coverage = study.coverage(rows, details, timing, pairs) if route else None
        comparison = None if route else study.outcome(report, timing)
    result = dict(
        ok=True,
        reader_worlds=0,
        reader_steps=0,
        cells=len(rows),
        controls=sum(x["decisions"] for x in rows),
        steps=sum(x["steps"] for x in rows),
        decisions=report,
        details=details,
        pairs=pairs,
        timing=timing,
        coverage=coverage,
        comparison=comparison,
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )
    permit.check_result(result, route, study)
    return result


def one(root, core, claim, spec):
    path = root / spec["declaration"]["cell_id"]
    require(
        path.resolve(strict=True) == path
        and path.is_dir()
        and sum(p.stat().st_size for p in path.iterdir()) <= 268435456,
        "Episode path or size",
    )
    reader = replay
    if claim["attempt_id"] in permit.cpu.ATTEMPTS:
        from creature_cpu_history import replay as reader
    grade, details = reader(path, core, claim, spec)
    return dict(spec=spec, grade=grade, details=details)


def run(home, attempt, image, role):
    claim = permit.authorize(home, attempt, False)
    allowed = [f"reader-part-{slot}" for slot in range(reader_count(attempt))]
    if claim["route"]:
        allowed.append("reader-serial")
    require(
        role in allowed
        and role == os.environ["LOCO_DRIVE_READER"]
        and (home / role / "contained.permit").is_file()
        and permit.sha(image) == claim["core_sha256"],
        "Unexpected replay identity",
    )
    specs = permit.select(attempt).schedule(claim["route"])
    core = bridge.LocomotionCore(image)
    root = home / "episodes"
    if role == "reader-serial":
        rows = [one(root, core, claim, s) for s in specs]
        store(home / role / "result.json", reduce_all(home, claim, specs, rows))
    else:
        slot = int(role[-1])
        rows = [one(root, core, claim, specs[i]) for i in assigned(slot, len(specs), claim)]
        packet = make_packet(slot, specs, claim, rows)
        verify_packet(packet, slot, specs, claim)
        if permit.select(attempt) is permit.cpu.SIDE:
            # Preserve cyclic episode ownership. Each comparison also needs all
            # members of its own signed start, even if they were graded elsewhere.
            import creature_cpu_contrasts as clocks
            matches = clocks.order(specs, permit.cpu.SIDE, claim["route"])[slot::4]
            for _, ids in matches:
                for key in ids:
                    require((root / key).resolve(strict=True) == root / key
                            and (root / key).parent == root, "Foreign comparison path")
            n = permit.cpu.SIDE.steps[not claim["route"]]
            entries = [dict(case=case, ids=ids,
                            edges=clocks.compare([root / key for key in ids], n, side=True))
                       for case, ids in matches]
            packet = include_pairs(packet, claim, entries)
        store(home / role / "packet.json", packet)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]).resolve(strict=True),
        sys.argv[2],
        Path(sys.argv[3]).resolve(strict=True),
        sys.argv[4],
    )
