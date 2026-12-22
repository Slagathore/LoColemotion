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
    "sdk2-cpu-fold-route-v1": (True, 14),
    "sdk2-cpu-fold-v1": (False, 60),
    "sdk2-drive-rocking-route-v1": (True, 41),
    "sdk2-drive-rocking-v1": (False, 128),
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
        "sdk2-cpu-fold-route-v1", "sdk2-cpu-fold-v1",
        "sdk2-drive-rocking-route-v1", "sdk2-drive-rocking-v1",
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


def reduce_all(folder, claim, specs, records):
    root = folder / "episodes"
    route = claim["route"]
    study = permit.select(claim["attempt_id"])
    require(
        equal(specs, study.schedule(route)) and len(records) == len(specs) == claim["world_limit"],
        "Changed replay schedule",
    )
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
        timing = creature_cpu_contrasts.reduce_history(root, specs, study, route)
        pairs, coverage, comparison = creature_cpu_decisions.resolve(study, route, specs, details, timing)
    else:
        pairs = repeats(root, report, details)
        repeats_needed = 10 if study is permit.rocking else 4 if study is permit.compression else 2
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
        store(home / role / "packet.json", packet)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]).resolve(strict=True),
        sys.argv[2],
        Path(sys.argv[3]).resolve(strict=True),
        sys.argv[4],
    )
