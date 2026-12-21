"""A bounded reader experiment for explicitly declared campaigns.

The native worker has exited before this module is invoked. Each isolated
child reconstructs whole batches. The original audit reduces them in
declaration order. The route also executes the original serial audit.
"""
import hashlib
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from gpu_measurement_probe import write_new
from run_contact_sequence_native_v2 import invoke, jobs, validate_cleanup

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "creature_post_worker.py"
PROTOCOL = HERE / "creature_post_worker_v1.json"
BASIS = HERE / "creature_archived_replay_cost_v1.json"
ROUTE = "creature_selector_schedule_route_v1"
MAIN = "creature_selector_schedule_main_v1"
NO_AUTHORITY = ("physical_acceptance_authority", "training_data_authority",
                "equivalence_authority", "release_authority")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings(ghost):
    return dict(width=2, assignment="alternating_complete_batches", serial_reference=ghost,
                protocol_sha256=sha(PROTOCOL), evidence_sha256=sha(BASIS))


DISTAL_PLAN = HERE / "creature_post_worker_v3.json"
DISTAL_BASIS = HERE / "creature_selector_schedule_native_result_v1.json"


def distal_settings(ghost):
    return dict(width=2, assignment="alternating_complete_batches", serial_reference=ghost,
                protocol_sha256=sha(DISTAL_PLAN), evidence_sha256=sha(DISTAL_BASIS))


def check_contract(c):
    if c.get("study")=="prepared_turn_v1":
        from creature_prepared_turn import check_schedule
        return check_schedule(c)
    if c.get("study")=="seek_window_v1":
        from creature_seek_window import check_schedule
        return check_schedule(c)
    if c.get("study")=="loaded_reach_v1":
        from creature_loaded_reach import check_schedule
        return check_schedule(c)
    if c.get("study")=="reaction_timing_v1":
        from creature_reaction_timing import check_schedule
        return check_schedule(c)
    if c.get("study")=="loaded_hold_v1":
        from creature_loaded_hold import check_schedule
        return check_schedule(c)
    if c.get("study")=="loaded_repeat_v1":
        from creature_loaded_repeat import check_schedule
        return check_schedule(c)
    if c.get("study")=="knee_phase_v1":
        from creature_knee_phase import check_schedule
        return check_schedule(c)
    if c.get("study")=="rear_arrival_v1":
        from creature_rear_arrival import check_schedule
        return check_schedule(c)
    if c.get("study")=="knee_transfer_v1":
        from creature_knee_transfer import check_schedule
        return check_schedule(c)
    if c.get("study")=="grounded_action_v1":
        from creature_grounded_action import check_schedule
        return check_schedule(c)
    if c.get("study")=="pulse_return_v1":
        from creature_pulse_return import check_schedule
        return check_schedule(c)
    if c.get("study") in ("distal_loading_v1","wider_repeat_v1"):
        plan=read(DISTAL_PLAN)
        basis=read(DISTAL_BASIS)
        ghost=c["mode"]=="route_ghost"
        selected=plan["wider_repeat"] if c["study"]=="wider_repeat_v1" else plan
        ids=[selected["route"]] if ghost else selected["main"]
        require(plan["width"]==2 and selected["study"]==c["study"] and c["campaign_id"] in ids
                and c["capture_mode"]=="full" and c["batch_partition"]=="body_shape"
                and c["maximum_reader_wall_seconds"]==(900 if ghost else 3600)
                and same_bits(c.get("post_worker"),distal_settings(ghost))
                and basis["source_commit"]==plan["parent_commit"]
                and basis["verified_all_declared_roles"] is True and basis["independent_native_replay"] is True
                and basis["all_owners"]["route"]["evidence"]["disjoint_replay"]["exact_reference"] is True
                and basis["all_owners"]["main"]["evidence"]["disjoint_replay"]["new_worlds"]==0,
                "Unverified development reader schedule")
        return True
    if c.get("study") != "selector_schedule_v1":
        require("post_worker" not in c, "Post-worker replay outside its study")
        return False
    ghost = c["mode"] == "route_ghost"
    expected = settings(ghost)
    require(c["campaign_id"] == (ROUTE if ghost else MAIN) and
            c["capture_mode"] == "full" and c["batch_partition"] != "single" and
            same_bits(c.get("post_worker"), expected) and
            c["maximum_reader_wall_seconds"] == (900 if ghost else 3600) and
            read(BASIS)["eligible_for_prospective_trial"] is True and
            read(PROTOCOL)["width"] == 2, "Wrong post-worker schedule")
    return True


def slots(count):
    require(type(count) is int and count >= 2, "Insufficient complete batches")
    return [list(range(k, count, 2)) for k in range(2)]


def signature(root, contract, core):
    from creature_native import declaration
    c = declaration(contract)
    require(check_contract(c) and root.is_absolute() and root.is_dir() and
            contract.resolve() == HERE / (c["campaign_id"]+".json") and
            sha(core) == c["core_sha256"], "Reader source identity")
    claim = read(root/"consumed.json")
    original = read(root/"declaration.json")
    require(claim["attempt_id"] == root.name and claim["contract_sha256"] == sha(contract) and
            claim["gate_receipt_sha256"] == sha(root/"gate-receipt.json") and
            claim["source_commit"] == original["source_commit"] and same_bits(original["contract"], c)
            and original["synthetic"] is False and read(root/"gate-receipt.json")["ok"] is True,
            "Reader attempt mismatch")
    validate_cleanup(read(root/"native/cleanup.json"))
    worker = root/"native/worker-result.json"
    w = read(worker)
    require(w["ok"] is True and w["synthetic"] is False, "Incomplete native worker")
    binding = dict(attempt_id=root.name, source_commit=claim["source_commit"], core_sha256=sha(core),
                   contract_sha256=sha(contract), claim_sha256=sha(root/"consumed.json"),
                   worker_sha256=sha(worker), reader_sha256=sha(PROGRAM))
    return c, w["groups"], binding


def verify_report(row, group, steps):
    q = row["audit"]
    cells = group["cell_indices"]
    count = len(cells)
    require(set(row) == {"batch_id","cell_indices","audit"} and
            row["batch_id"] == group["batch_id"] and same_bits(row["cell_indices"], cells)
            and q["ok"] is True and q["synthetic"] is False and q["reader_world_build_count"] == 0
            and q["gpu_worlds"] == len(q["metrics"]) == count
            and q["controller_rows_replayed"] == count * steps
            and q["native_rows_verified"] == count * steps * 5
            and all(q[k] is False for k in NO_AUTHORITY), "Missing or misbound reader report")
    # JSON permits non-finite floats on input. Reject before reduction.
    json.dumps(row, allow_nan=False)


def arrange(pieces, groups, binding, steps):
    assignments = slots(len(groups))
    require(len(pieces) == 2, "Reader incomplete")
    ordered = [None]*len(groups)
    for piece, ids in zip(pieces, assignments, strict=True):
        require(same_bits(piece["binding"], binding) and same_bits(piece["indices"], ids)
                and len(piece["reports"]) == len(ids) and piece["contained"] is True,
                "Reader assignment or attempt differs")
        for index, r in zip(ids, piece["reports"], strict=True):
            verify_report(r, groups[index], steps)
            ordered[index] = r
    require(all(ordered), "Missing replay")
    return ordered


def child(contract, core, root, slot):
    import creature_native as native
    leaf = root/f"reader-part-{slot}"
    require(jobs.current_in_job() and (leaf/"contained.permit").is_file() and slot in (0,1),
            "Reader must be contained")
    c, groups, binding = signature(root, contract, core)
    ids = slots(len(groups))[slot]
    reports = []
    for i in ids:
        group = groups[i]
        name = group["batch_id"]
        require(name == f"batch_{i:03d}", "Unexpected batch identity")
        target = root/"native"/name
        require(same_bits(read(target/"worker-result.json"), group["result"]), "Worker changed")
        cells = group["cell_indices"]
        audit = native.audit_batch(target, native.batch_contract(c, cells), core, synthetic=False)
        row = dict(batch_id=name, cell_indices=cells, audit=audit)
        verify_report(row, group, c["outer_steps"])
        reports.append(row)
        print(json.dumps(dict(verified=name, slot=slot)), flush=True)
    require(jobs.current_in_job(), "Reader job membership")
    write_new(leaf/"reports.json", dict(binding=binding, indices=ids, contained=True, reports=reports))


def receive(root, expected, contract, core):
    """Validate two immutable reports, both job cleanups, and the transfer digest."""
    root = root.resolve(strict=True)
    c, groups, binding = signature(root, contract, core)
    pieces = []
    digests = []
    for i in range(2):
        p = root/f"reader-part-{i}"
        validate_cleanup(read(p/"cleanup.json"))
        require(read(p/"leaf.json")["command"] == args(contract,core,root,i),
                "Reader invocation differs")
        data = (p/"reports.json").read_bytes()
        digests.append(hashlib.sha256(data).hexdigest())
        pieces.append(json.loads(data))
    require(expected == "".join(digests), "Report transfer changed")
    return arrange(pieces, groups, binding, c["outer_steps"])


def args(contract, core, root, slot):
    return [sys.executable, "-B", str(PROGRAM), str(contract), str(core), str(root), str(slot)]


def remaining(end):
    value = end - time.monotonic()
    require(math.isfinite(value) and value > 0., "Aggregate reader deadline")
    return value


def launch(command, folder, c, core, contract, env):
    require(check_contract(c) and folder.is_absolute(), "Unexpected reader request")
    folder = folder.resolve(strict=True)
    started = time.monotonic()
    end = started+c["maximum_reader_wall_seconds"]
    target = folder/"native"
    base = [*command, "--audit", "--folder", str(target), "--output"]
    dual = c["mode"] == "route_ghost"
    if dual:
        invoke([*base, str(folder/"serial-audit.json")], folder/"reader-reference", remaining(end), env)
    parallel = time.monotonic()

    def issue(slot):
        part = folder/f"reader-part-{slot}"
        invoke(args(contract,core,folder,slot), part, remaining(end), env)
        return sha(part/"reports.json")

    # Exiting the pool also waits for a running peer if either job failed.
    with ThreadPoolExecutor(max_workers=2) as pool:
        both = [pool.submit(issue,k) for k in range(2)]
        hashes = [q.result() for q in both]
    reduce = time.monotonic()
    invoke([*base,str(folder/"independent-audit.json"),"--reader-packets","".join(hashes)],
           folder/"reader", remaining(end), env)
    complete = time.monotonic()
    verify_files(folder, c, core, contract, read(folder/"independent-audit.json"))
    remaining(end)
    return dict(width=2, hashes=hashes, exact_reference=dual, parallel_s=complete-parallel,
                reduction_s=complete-reduce, serial_s=parallel-started if dual else None,
                total_s=time.monotonic()-started, new_worlds=0)


def verify_files(root, c, core, contract, audit):
    require(check_contract(c), "Wrong replay lane")
    expected = "".join(sha(root/f"reader-part-{k}/reports.json") for k in (0,1))
    require(same_bits(receive(root,expected,contract,core),audit["batches"]), "Reduced batch altered")
    if c["mode"] == "route_ghost":
        validate_cleanup(read(root/"reader-reference/cleanup.json"))
        require(same_bits(read(root/"serial-audit.json"),audit), "Serial audit differs")
    else:
        require(not (root/"serial-audit.json").exists(), "Undeclared serial audit")


def validate_route(folder, receipt):
    """Reopen both reference and merged route results on admission."""
    import os
    r = receipt["post_worker"]
    c = receipt["contract"]
    root = Path(folder).resolve(strict=True)
    route = ROUTE
    if c.get("study")=="prepared_turn_v1":
        from creature_prepared_turn import ROUTE as turn_route
        route=Path(turn_route).stem
    if c.get("study")=="seek_window_v1":
        from creature_seek_window import ROUTE as window_route
        route=Path(window_route).stem
    if c.get("study")=="loaded_reach_v1":
        from creature_loaded_reach import ROUTE as reach_route
        route=Path(reach_route).stem
    if c.get("study")=="reaction_timing_v1":
        from creature_reaction_timing import ROUTE as moment_route
        route=Path(moment_route).stem
    if c.get("study")=="loaded_hold_v1":
        from creature_loaded_hold import ROUTE as hold_route
        route=Path(hold_route).stem
    if c.get("study")=="loaded_repeat_v1":
        from creature_loaded_repeat import ROUTE as loaded_route
        route=Path(loaded_route).stem
    if c.get("study")=="pulse_return_v1":
        from creature_pulse_return import ROUTE as pulse
        route=Path(pulse).stem
    if c.get("study")=="knee_phase_v1":
        from creature_knee_phase import ROUTE as knee
        route=Path(knee).stem
    if c.get("study")=="rear_arrival_v1":
        from creature_rear_arrival import ROUTE as arrival
        route=Path(arrival).stem
    if c.get("study")=="knee_transfer_v1":
        from creature_knee_transfer import ROUTE as transfer
        route=Path(transfer).stem
    if c.get("study")=="grounded_action_v1":
        from creature_grounded_action import ROUTE as grounded
        route=Path(grounded).stem
    if c.get("study")=="distal_loading_v1":
        route=read(DISTAL_PLAN)["route"]
    elif c.get("study")=="wider_repeat_v1":
        route=read(DISTAL_PLAN)["wider_repeat"]["route"]
    require(c["mode"] == "route_ghost" and c["campaign_id"] == route and r["width"] == 2 and
            r["exact_reference"] is True and r["new_worlds"] == 0 and
            0. < r["serial_s"] < r["total_s"] <= c["maximum_reader_wall_seconds"] and
            0. < r["reduction_s"] < r["parallel_s"] < r["total_s"] and
            [sha(root/f"reader-part-{k}/reports.json") for k in (0,1)] == r["hashes"],
            "Missing or invalid dual-read receipt")
    verify_files(root,c,Path(os.environ["QUADRUPED_TEST_CORE"]).resolve(strict=True),
                 HERE/(route+".json"),receipt["audit"])


if __name__ == "__main__":
    child(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
