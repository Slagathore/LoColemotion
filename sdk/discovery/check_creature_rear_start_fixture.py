"""Replay both original rear starts of the last comparison through the extended readers."""

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path

from check_creature_catch_roster import crosscheck as earlier_order
from check_creature_rear_start import confirm_rows
from check_creature_tuck_motion import strict
from creature_archive_location import archive_location
from creature_batch import bridge, require
from creature_catch_outcomes import open_batch
import creature_front_response as earlier
import creature_native as native
import creature_rear_start as study
from creature_trajectory_diagnosis import Archive


PARTS = (*(("route", (i, 2)) for i in range(2)), *((role, (i, 4)) for role in ("first", "second") for i in range(4)))


class Subset:
    """Present chosen batches of one retained archive under consecutive names."""

    def __init__(self, archive, groups):
        require(groups and len(set(groups)) == len(groups), "Repeated or missing archive group")
        self.archive = archive
        self.names = {f"native/batch_{i:03d}": f"native/batch_{g:03d}" for i, g in enumerate(groups)}
        self.inventory = {new+name[len(old):]: item for new, old in self.names.items()
                          for name, item in archive.inventory.items() if name.startswith(old+"/")}

    def original(self, name):
        head, tail = name[:16], name[16:]
        require(head in self.names and tail.startswith("/"), "Outside the chosen archive groups")
        return self.names[head]+tail

    def document(self, name):
        return self.archive.document(self.original(name))

    def lines(self, name):
        return self.archive.lines(self.original(name))


def retained(evidence, name, sha):
    folder = evidence/name
    path = folder/"receipt.json"
    require(folder.parent == evidence and path.resolve(strict=True) == path, "Invalid earlier owner")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sha, "Changed earlier owner")
    return folder, json.loads(raw)


def groups(contract):
    cells = contract["cells"]
    chosen = []
    for i in range(0, len(cells), 4):
        poses = {cell["pose"] for cell in cells[i:i+4]}
        require(len(poses) == 1, "Mixed earlier group")
        if poses <= set(study.ORIGINALS):
            chosen.append(i//4)
    return chosen


def check(core_path, roles=study.ROLES, part=(0, 1)):
    """Old inputs keep their own receipts, source commit and contract. No result is graded again."""
    pins = study.design()["antecedents"]
    published = json.loads((study.ROOT/pins["result"]["path"]).read_bytes())
    evidence = archive_location(study.ROOT.parent/"SporeSpore_Evidence")
    core = bridge.LocomotionCore(core_path)
    summary, total = {}, 0
    for role in roles:
        item = published["owners"][role]
        name, sha = item["archive_relative_path"], item["receipt"]["sha256"]
        require(published["receipt_digests"][name] == sha, "Unpublished earlier owner")
        folder, owner = retained(evidence, name, sha)
        contract = owner["contract"]
        require(owner["ok"] and owner["physical_started"] and not owner["synthetic"] and not owner["source_status"]
                and owner["source_commit"] == published["source_commit"] and contract["study"] == "front_response_v4"
                and strict(contract, native.declaration(study.HERE/earlier.file(role)))
                and hashlib.sha256(Path(core_path).read_bytes()).hexdigest() == contract["core_sha256"],
                "Different earlier capture")
        bindings = owner["preflight"]["bindings"]
        earlier_order(contract, bindings)
        rows = published["observations"][role]
        archive = Archive(folder, owner)
        chosen = groups(contract)
        require(len(chosen) == (4 if role == "route" else 8), "Missing original rear groups")
        chosen = [g for n, g in enumerate(chosen) if n % part[1] == part[0]]
        cells = [c for g in chosen for c in contract["cells"][4*g:4*g+4]]
        refs = [b for g in chosen for b in bindings[4*g:4*g+4]]
        expected = [r for g in chosen for r in rows[4*g:4*g+4]]
        measured = []
        for g in chosen:
            path = folder/"native"/f"batch_{g:03d}"
            group = contract["cells"][4*g:4*g+4]
            measured.extend(open_batch(path, group, earlier, study.Record))
            if role == "route":
                # The unchanged default must also still give the published pilot record.
                require(strict(open_batch(path, group, earlier), measured[-4:]), "Changed default record")
        require(strict(measured, expected), "Extended record differs from the published record")

        def order(c, b):
            require(strict(c["cells"], cells) and strict(b, refs), "Changed earlier subset")
        rebuilt = confirm_rows(Subset(archive, chosen), dict(contract, cells=cells), refs, core, expected, order)
        require(strict(rebuilt, expected), "Extended independent read differs from the published record")
        retained(evidence, name, sha)
        total += len(rebuilt)
        summary[role] = dict(owner=name, sha256=sha, groups=chosen, starts=len(rebuilt))
    return dict(schema_version="locolemotion_rear_start_fixture_v1", ledger_scope=study.design()["ledger_scope"],
                earlier_source=published["source_commit"], owners=summary, starts=total,
                commands=1440*total, solves=7200*total, identical=True, regraded=False,
                route_authority=False, comparison_authority=False, world_build_count=0, solver_steps=0,
                physical_acceptance_authority=False, training_data_authority=False, release_authority=False)


def merge(reports):
    """Join the parallel parts. Every original rear group must appear exactly once."""
    owners = {}
    for report in reports:
        require(report["identical"] is True and report["world_build_count"] == report["solver_steps"] == 0,
                "Changed earlier record")
        for role, item in report["owners"].items():
            whole = owners.setdefault(role, dict(item, groups=[], starts=0))
            require((whole["owner"], whole["sha256"]) == (item["owner"], item["sha256"]), "Crossed earlier owner")
            whole["groups"] = sorted([*whole["groups"], *item["groups"]])
            whole["starts"] += item["starts"]
    require(list(owners) == list(study.ROLES), "Missing earlier role")
    for role, item in owners.items():
        count = 4 if role == "route" else 8
        require(len(item["groups"]) == len(set(item["groups"])) == count and item["starts"] == 4*count,
                "Missing or repeated earlier group")
    return dict(reports[0], owners=owners, starts=80, commands=115200, solves=576000)


def check_all(core_path):
    with ProcessPoolExecutor(len(PARTS)) as pool:
        jobs = [pool.submit(check, core_path, (role,), part) for role, part in PARTS]
        return merge([job.result() for job in jobs])
