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


def make_packet(slot, specs, claim, items):
    return dict(
        attempt=claim["attempt_id"],
        source=permit.identity(claim),
        slot=slot,
        indices=indices(slot, len(specs)),
        worlds=0,
        steps=0,
        data=items,
        digest=hashlib.sha256(encode(items)).hexdigest(),
    )


def verify_packet(packet, slot, specs, claim):
    items = packet["data"]
    require(equal(packet, make_packet(slot, specs, claim, items)), "Replay source or partition mismatch")
    rows = indices(slot, len(specs))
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
    require(len(packets) == 2, "Need both readers")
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
        require(len(pairs) == (2 if route else 0), "Changed repeat population")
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
    allowed = ["reader-part-0", "reader-part-1"]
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
        rows = [one(root, core, claim, specs[i]) for i in indices(slot, len(specs))]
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
