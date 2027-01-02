"""Rebuild the rear schedule, resets, movement and standing counts without the study's tables."""

from functools import lru_cache
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from check_creature_catch_action import ControlReader
from check_creature_catch_motion import finish_batch, packed, Reader as Response_reader, up
from check_creature_catch_roster import originals, stroke
from check_creature_catch_standing import StandingReader
from check_creature_end_pitch import separation
from check_creature_front_response import pilot_review, programs as earlier_programs
from check_creature_tuck_motion import digest, reopen, strict
from creature_archive_location import archive_location
from creature_batch import bridge, compile_creature, require
from creature_cpu_impact_readback import check_placement


ANGLES = ((7, 80), (8, 80), (9, 77), (10, 77), (11, 83), (12, 83), (13, 70), (14, 70))
# Written out per turn so that a swapped pair or a missing twin cannot pass.
RESPONSES = {0: ((0, 3001), (1, 1131), (2, 3002), (3, 1131)),
             1: ((12, 1131), (13, 3001), (14, 1131), (15, 3002)),
             2: ((16, 3002), (17, 1131), (18, 3001), (19, 1131)),
             3: ((28, 1131), (29, 3002), (30, 1131), (31, 3001))}
OLDER = {0: ((4, 141), (5, 135), (6, 222), (7, None)),
         3: ((24, 135), (25, 222), (26, None), (27, 141))}
SEQUENCE = {"route": ((0, OLDER), (0, RESPONSES)),
            "first": ((0, OLDER), (0, RESPONSES), (1, RESPONSES)),
            "second": ((2, RESPONSES), (3, RESPONSES), (3, OLDER))}
COPIES = (1, 3, 12, 14, 17, 19, 28, 30)


@lru_cache(maxsize=1)
def placements():
    known = originals()
    table = {p: dict(known[8 if p in (8, 10, 12, 14) else 7], pitch_degrees=angle) for p, angle in ANGLES}
    require(all(strict(table[p], known[p]) for p in (7, 8)), "Changed original rear start")
    return table


def expected(role):
    require(role in SEQUENCE, "Unknown declared rear group")
    rows = []
    poses = [p for p, _ in ANGLES]
    for turn in sorted({t for t, _ in SEQUENCE[role]}):
        for p in poses if turn in (0, 2) else poses[::-1]:
            for t, table in SEQUENCE[role]:
                if t == turn:
                    rows.extend((p, slot, code) for slot, code in table[t])
    return rows


def movement(p, code):
    actor = stroke(8 if p in (8, 10, 12, 14) else 7, code)
    if code in (1131, 3001, 3002):
        actor["id"] = "%s_%d_%d" % ("land" if code == 1131 else "catch", p, code)
    return actor


def crosscheck(c, bindings):
    role = c["tuck_role"]
    rows = expected(role)
    require(len(rows) == dict(route=64, first=96, second=96)[role] == len({r[:2] for r in rows}),
            "Missing or duplicated rear slot")
    for i, ((p, slot, code), cell, bound) in enumerate(zip(rows, c["cells"], bindings, strict=True)):
        case, actor = placements()[p], movement(p, code)
        key = "rear_%s_%d_%03d" % (role, p, slot)
        item = dict(role=role, pose=p, slot=slot, code=code, cell_id=key, motor_effectiveness=[1]*8,
                    descriptor=case["declaration"]["descriptor"], profile=actor)
        require(slot % 4 == i % 4 and strict(cell, item)
                and strict(bound, dict(case["binding"], cell_id=key, candidate_id=actor["id"])),
                "Different rear order, body or opening")


def reset_evidence(body, case, q, v):
    """Canonical rigid tree at the declared angle, its lowest solid, gaps and stored words."""
    require(any(strict(case, known) for known in placements().values()), "Undeclared rear start")
    lowest = 1+2*case["limb"]
    tree, levels = check_placement(body, case, q, v, case["pitch_degrees"]/20, lowest)
    margin = min(level for i, level in enumerate(levels) if i != lowest) - levels[lowest]
    require(margin > .005, "Another solid is close to the first contact")
    stored = np.asarray(q, dtype=np.float32)
    require(float(np.max(np.abs(stored.astype(np.float64)-np.asarray(q)))) < 1.e-7
            and abs(float(stored[2])+float(levels[lowest])-.005) < 1.e-7
            and abs(float(np.linalg.norm(stored[3:7].astype(np.float64)))-1.) < 1.e-6, "Coarse stored placement")
    return dict(geometry=lowest+1, clearance=float(levels[lowest]+q[2]), margin=float(margin),
                gap=separation(tree, q[7:]))


class Reader(Response_reader):
    """The pinned reader knows one pitch. Bind the wider table here and leave that file unchanged."""

    def __init__(self, cell, i, body, initial, claimed):
        self.slot = i
        self.motor = ControlReader(cell, placements, movement)
        self.history = StandingReader(body)
        self.body, self.cell, self.grade = body, cell, claimed
        self.joints = body["compiled"]["morphology"]["morphology_spec"]["joints"]
        self.case = placements()[cell["pose"]]
        self.timeline = SimpleNamespace(start=packed(*initial), commands=[], states=[])
        self.prior = initial
        self.initial = up(initial[0])
        self.loading, self.angles, self.breaches = [], [], []
        self.calls, self.samples = [], []
        self.first = self.distal = self.prefix = self.followup = self.drive = None

    def score(self, start, claimed):
        row = super().score(start, claimed)
        require(row["pitch_degrees"] == 80, "Changed earlier reader")
        row["pitch_degrees"] = self.case["pitch_degrees"]
        return row


def confirm_rows(archive, c, bindings, core, observed, order=crosscheck):
    """Recompile every placement, then rebuild each retained group from its raw streams."""
    from creature_pair_capture import STREAMS, controller_rows
    from creature_rear_start import starting_state
    order(c, bindings)
    require(len(observed) == len(bindings) == len(c["cells"]), "Missing rear score")
    models = {}
    for p, case in placements().items():
        body = compile_creature(core, case["declaration"]["descriptor"], [1]*8)
        q, v = starting_state(body, case)
        reset_evidence(body, case, q, v)
        models[p] = body, tuple(np.asarray(a, dtype=np.float32).tolist() for a in (q, v))
    rows = []
    for begin in range(0, len(bindings), 4):
        folder = "native/batch_%03d/" % (begin//4)
        workers = []
        for i, cell in enumerate(c["cells"][begin:begin+4]):
            model, state = models[cell["pose"]]
            require(strict(archive.document(folder+"cell_%d/creature.json" % i), model), "Wrong rear compilation")
            workers.append(Reader(cell, i, model, state, observed[begin+i]))
        meta = archive.document(folder+"worker-result.json")
        require(set(meta["stream_sha256"]) == {*STREAMS, "trace", "reactions", "timing", "readback"},
                "Unexpected rear streams")
        for k, sha in meta["stream_sha256"].items():
            ref = archive.inventory[folder+k+".jsonl"]
            require(ref["sha256"] == sha and 0 < ref["bytes"] <= 268435456, "Crossed rear capture")
        commands = controller_rows({k: archive.lines(folder+k+".jsonl") for k in STREAMS}, 1440)
        solves = zip(archive.lines(folder+"trace.jsonl"), archive.lines(folder+"reactions.jsonl"), strict=True)
        for j, (raw, force) in enumerate(solves):
            if j % 20 == 0:
                for worker in workers:
                    worker.command(next(commands))
            workers[j % 4].solve(json.loads(raw), json.loads(force))
        require(next(commands, None) is None, "Trailing rear command")
        rows.extend(finish_batch(workers))
    return rows


def independently_count(rows, role):
    table = expected(role)
    require(len(rows) == len(table) and len({(r["pose"], r["slot"]) for r in rows}) == len(table),
            "Wrong rear coverage count")
    quiet = touched = moved = timely = armed = 0
    late, astray, heard = [], [], set()
    base = dict(hit=0, tried=0, switched=0)
    sheet = {p: dict(pose=p, brakes=[], switches=[]) for p, _ in ANGLES}
    for row, (p, slot, code) in zip(rows, table, strict=True):
        require(strict([row["pose"], row["slot"], row["code"], row["cell_id"]],
                       [p, slot, code, "rear_%s_%d_%03d" % (role, p, slot)]), "Different rear roster")
        early = row["prefix"]["first_command_change"]
        require(early is None or type(early) is int and early in range(48), "Impossible first movement")
        if code is None:
            require(row["first_command_change"] is None and early is None, "Brake moved")
            quiet += 1
            landed, why = row["first"], None
            if row["target_contact"]:
                require(landed is not None, "Contact without a first hit")
                touched += 1
                base["hit"] += p <= 8
            else:
                astray.append(row["cell_id"])
                why = "outside_target_bounds" if landed else "never_touched"
            sheet[p]["brakes"].append(dict(slot=slot, on_target=why is None, first=landed, reason=why))
        else:
            armed += 1
            moved += int(early is not None)
        if code in (1131, 3001, 3002):
            first = row["landing"]["first"]
            cue, n = row["landing"]["latch"], row["landing"]["count"]
            require(first is None or type(first) is int and first in range(1440), "Impossible landing switch")
            require(type(n) is int and (cue is None or type(cue) is int and cue in range(1440))
                    and (n == 0 and first is None if cue is None or first is None
                         else cue <= first and 1 <= n <= 1440-cue), "Inconsistent landing clock")
            base["tried"] += p <= 8
            why = None
            if first is None or first > 47:
                late.append(row["cell_id"])
                why = ("never_reached_latch" if cue is None else "no_motor_change") if first is None else "after_command_47"
            else:
                timely += 1
                base["switched"] += p <= 8
            sheet[p]["switches"].append(dict(slot=slot, code=code, latch=cue, first=first, reason=why))
        if code in (3001, 3002):
            a = row["response"]
            last = 1440 if a["stop"] is None else a["stop"]
            require([d["effect_command"] for d in row["pairs"]] == [a["first"]]*2
                    and (a["first"] is None or 0 <= a["trigger"] <= a["first"] < last <= 1440),
                    "Impossible hip response")
        if code in (3001, 3002) and p < 9 and row["response"]["first"] is not None:
            heard.add(code)
    pilot = role == "route"
    good = ((quiet, armed, moved, timely+len(late)) == (8, 56, 56, 32) and heard == {3001, 3002}
            and base == dict(hit=2, tried=8, switched=8))
    return dict(role=role, complete=True, route=pilot, ready=good if pilot else None, worlds=len(rows),
                commands=1440*len(rows), steps=7200*len(rows), brakes=quiet, brakes_on_target=touched,
                active=armed, changed_active=moved, variants=timely+len(late), delivered=timely,
                off_target_brakes=astray, late_switches=late, original_brakes_on_target=base["hit"],
                original_switches=base["tried"], original_delivered=base["switched"],
                original_sides_exercised=sorted(heard), placements=list(sheet.values()),
                physical_acceptance_authority=False, release_authority=False)


def independent_assessment(panels):
    require(list(panels) == ["first", "second"], "Both scored rear groups required")
    rows = []
    for role, records in panels.items():
        independently_count(records, role)
        rows.extend(records)
    table = {}
    raw = valid = 0
    refused = {}
    for r in rows:
        require((r["pose"], r["slot"]) not in table, "Repeated rear slot")
        end = r["standing"]["windows"]["7200"]
        held = end["supported"]["terminal"] >= 300 and end["joint_first"] is None
        require(held is r["standing"]["stood"] and (held and not r["vetoes"]) is r["valid_stand"],
                "Misclassified rear ending")
        raw += int(held)
        valid += int(held and not r["vetoes"])
        for issue in r["vetoes"]:
            refused[issue] = refused.get(issue, 0)+1
        table[r["pose"], r["slot"]] = r, held and not r["vetoes"]
    levels, others, misses = [], [], []
    for p, angle in ANGLES:
        wins = []
        for slot in COPIES:
            require((p, slot) in table and table[p, slot][0]["code"] == 1131, "Missing 1131 copy")
            r, ok = table[p, slot]
            wins.append(ok)
            if not ok:
                misses.append(dict(cell_id=r["cell_id"], pose=p, slot=slot, vetoes=r["vetoes"],
                                   ending_held=r["standing"]["stood"], first_joint_veto=r["first_joint_veto"],
                                   switch=dict(latch=r["landing"]["latch"], first=r["landing"]["first"]),
                                   first_terminal_failure=r["standing"]["first_terminal_failure"]))
        levels.append(dict(pose=p, pitch_degrees=-angle, side="left" if p in (8, 10, 12, 14) else "right",
                           starts=len(wins), stood=sum(wins), by_turn=[wins[i]+wins[i+1] for i in (0, 2, 4, 6)]))
        for code in (None, 141, 135, 222, 3001, 3002):
            results = [ok for (q, _), (r, ok) in table.items() if q == p and r["code"] == code]
            others.append(dict(pose=p, code=code, starts=len(results), stood=sum(results)))

    def block(poses):
        part = [v for v in levels if v["pose"] in poses]
        n, k = sum(v["starts"] for v in part), sum(v["stood"] for v in part)
        return dict(poses=poses, starts=n, stood=k, held=n == k)
    return dict(worlds=len(table), commands=1440*len(table), steps=7200*len(table), by_pose=levels,
                originals=block([7, 8]), near=block([7, 8, 9, 10, 11, 12]), wide=block([13, 14]),
                misses=misses, comparators=others, valid_stands=valid, unconditional_endings=raw, vetoes=refused,
                automatic_adoption=False, physical_acceptance_authority=False)


def review(evidence, owners, source, core_path, synthetic=False, status=None):
    from creature_catch_outcomes import inspect_role
    import creature_rear_start as trial
    from creature_rear_start_score import assess
    roles = tuple(owners)
    require(roles == trial.ROLES or (roles == ("route",) and not synthetic), "Incomplete rear owner sequence")
    plans, notes, rebuilt, prior = {}, {}, {}, {}
    bindings = pilot = None
    core = bridge.LocomotionCore(core_path)
    for role, (folder, sha) in owners.items():
        record, receipt, archive = reopen(evidence, folder, sha, source, role, synthetic, core_path, status or [],
                                          None if role == "route" else tuple(owners["route"]), rear=True)
        bindings = receipt["bindings"] if bindings is None else bindings
        require(strict(bindings, receipt["bindings"]), "Changed source or runtime across rear roles")
        plans[role] = record
        if synthetic:
            continue
        predecessors = receipt["tuck_predecessors"]
        if role != "route":
            ref = predecessors["independent_pilot"]
            if pilot is None:
                pilot_review(evidence, ref, source, owners["route"], notes["route"], plans["route"]["coverage"], trial)
                pilot = ref
            require(strict(pilot, ref), "Different pilot reviews")
            prior["independent_pilot"] = ref
        require(strict(predecessors, prior), "Changed order of exposed rear starts")
        prior[role] = dict(owner=folder, sha256=sha)
        c = receipt["contract"]
        result = inspect_role(evidence/folder, c, receipt["audit"], family=trial, record=trial.Record)
        notes[role] = result["observations"]
        rows = confirm_rows(archive, c, receipt["preflight"]["bindings"], core, notes[role])
        count = independently_count(rows, role)
        require(strict(result["coverage"], count), "Inconsistent rear coverage")
        record["coverage"] = count
        if role == "route":
            require(strict(receipt["comparison_route_coverage"], count), "Changed pilot delivery")
        else:
            rebuilt[role] = rows
    decision = None
    if rebuilt:
        decision = assess({k: notes[k] for k in trial.ROLES[1:]})
        require(strict(decision, independent_assessment(rebuilt)), "Independent standing counts differ")
    return dict(ok=True, source_commit=source, ledger_scope=trial.design()["ledger_scope"],
                synthetic=synthetic, owners=plans, observations=notes, decision=decision,
                independent_agreement=True, world_build_count=0, solver_steps=0,
                physical_acceptance_authority=False, release_authority=False, training_data_authority=False,
                automatic_adoption=False, challenge_execution_authority=False, qualification_authority=False,
                model_trained=False, equivalence_authority=False)


def programs():
    import creature_rear_start as trial
    units = {name+".py": digest(trial.HERE/(name+".py")) for name in sorted(trial.PROGRAMS)}
    return {**earlier_programs(), **units}


def retained_review():
    import creature_rear_start as trial
    evidence = archive_location(trial.ROOT.parent/"SporeSpore_Evidence")
    folder = evidence/os.environ["LOCO_OFFLINE_ID"]
    require(folder.parent == evidence and folder.resolve(strict=True) == folder, "Rear review storage")
    invocation = json.loads((folder/"invocation.json").read_bytes())
    args = invocation["additional_bindings"]
    owners = args["owners"]
    require(invocation["limit_seconds"] == trial.design()["budget"]["independent_s"] == 14400
            and digest(trial.PLAN) == args["plan"] == trial.PLAN_SHA and invocation["program"] == trial.REVIEW
            and invocation["ledger_scope"]["authority_mode"] == "archive_only"
            and args["programs"] == programs() and invocation["input_receipts"] == dict(owners.values())
            and len(invocation["input_receipts"]) == len(owners), "Unbound rear replay")
    result = review(evidence, owners, invocation["source_commit"], Path(args["core"]), args["synthetic"], args["status"])
    result["decision_scope"] = result["ledger_scope"]
    result["ledger_scope"] = invocation["ledger_scope"]
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
