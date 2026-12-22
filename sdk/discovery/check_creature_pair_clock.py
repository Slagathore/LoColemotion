"""Check full signed histories at each batch width and locate the first observed change."""

import hashlib
import json
import math
import os
from itertools import combinations
from pathlib import Path

import check_creature_opening_amplitude as original
import creature_pair_clock as clock

ORDER = ("a_route", "b_route", "a_1", "b_1", "b_2", "a_2")
FILES = tuple("creature_pair_clock_"+s+"_v1.json" for s in ORDER)


def expected_width(c):
    index = c["timing_position"]
    assert type(index) is int and 0 <= index < 6 and c["study"] == "pair_clock_v1"
    assert c["campaign_id"]+".json" == FILES[index]
    assert c["outer_steps"] == (289 if index < 2 else 1440)
    assert c["mode"] == ("route_ghost" if index < 2 else "development_discovery")
    width = 2 if ORDER[index][0] == "a" else 4
    assert type(c["maximum_worlds_per_batch"]) is int and c["maximum_worlds_per_batch"] == width
    assert c["maximum_trace_bytes_per_stream"] == 268435456 and c["capture_mode"] == "full"
    return width


def independent_requests(arc, place, width, length):
    """Consume exactly the two lines of each signed program before going to the next."""
    assert type(width) is type(length) is int and width in (2, 4) and length in (289, 1440)
    names = ["controller"] if width == 2 else ["controller_01", "controller_23"]
    files = [place + s + ".jsonl" for s in names]
    assert {n for n in arc.inventory if n.startswith(place+"controller")} == set(files)
    assert all(0 < arc.inventory[n]["bytes"] <= 268435456 for n in files)
    streams = [arc.lines(n) for n in files]
    for offset in range(length*width):
        tick, cell = divmod(offset, width)
        raw = next(streams[cell//2], None)
        assert type(raw) is bytes and raw.endswith(b"\n") and b"\r" not in raw
        row = json.loads(raw)
        assert type(row["cell"]) is type(row["outer_step"]) is int
        assert (row["outer_step"], row["cell"]) == (tick, cell)
        yield row
    for s in streams:
        assert next(s, None) is None


def encode(row):
    return json.dumps(row, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def check_contacts(rows, solve):
    """Check every original ownership field before comparing worlds by cell ID."""
    assert type(solve) is bool and len(rows) in (2, 4)
    indices = []
    for slot, row in enumerate(rows):
        assert type(row["cell"]) is int and row["cell"] == slot
        contacts = row["contacts"] if solve else row["native_observation"]["contacts"]
        assert type(contacts) is list
        for hit in contacts:
            assert type(hit["world"]) is int and hit["world"] == slot
            assert type(hit["native_index"]) is int and hit["native_index"] >= 0
            indices.append(hit["native_index"])
    assert sorted(indices) == list(range(len(indices)))
    if solve:
        assert all(type(row["batch_contacts"]) is int and row["batch_contacts"] == len(indices) for row in rows)
    return len(indices)


def by_identity(row, solve):
    """Apply only to checked histories. Preserve order, contact content and all signed values."""
    label = row["cell"]
    assert type(label) is str and label
    scope = row if solve else row["native_observation"]
    hits = [dict((k, label if k == "world" else v) for k, v in c.items() if k != "native_index")
            for c in scope["contacts"]]
    if solve:
        copy = dict(row, contacts=hits)
        copy.pop("batch_contacts")
        return copy
    return dict(row, native_observation=dict(scope, contacts=hits))


class Witness:
    """Keep the clock and every measured field. Replace only the checked local slot."""

    def __init__(self, ids):
        assert len(ids) == len(set(ids)) == 16
        self.ids = ids
        self.digest = [hashlib.sha256() for _ in ids]
        self.counts = [0]*16
        self.contact = [None]*16

    def record(self, indices, tick, controls, blocks):
        assert len(blocks) == 5 and len(indices) == len(controls) and len(indices) in (2, 4)
        assert all(len(v) == len(indices) for v in blocks)
        check_contacts(controls, False)
        for pack in blocks:
            check_contacts(pack, True)
        for slot, i in enumerate(indices):
            assert self.counts[i] == tick and controls[slot]["binding"]["cell_id"] == self.ids[i]
            for sub, batch in enumerate([controls, *blocks]):
                x = batch[slot]
                assert type(x["cell"]) is int and x["cell"] == slot
                assert x["step"] == 5*tick+sub if sub else x["outer_step"] == tick
                if sub and self.contact[i] is None and x["contacts"]:
                    self.contact[i] = 5*tick+sub
                self.digest[i].update(encode(dict(x, cell=self.ids[i]))+b"\n")
            self.counts[i] += 1

    def finish(self, horizon):
        assert horizon in (289, 1440) and self.counts == [horizon]*16
        return [dict(cell_id=name, sha256=d.hexdigest(), first_contact=contact)
                for name, d, contact in zip(self.ids, self.digest, self.contact, strict=True)]


def reconstruct(folder, file, commit):
    assert __debug__ and file in FILES
    r, arc, out = original.study_base(folder, file, commit)
    c = r["contract"]
    pilot = FILES.index(file) < 2
    width = expected_width(c)
    roles = original.identify(c, True)
    length = c["outer_steps"]
    assert c["seed"] == 1062259 and c["timestep_s"] == 1/600 and not any(r[k] for k in original.native.FLAGS)
    assert c["repetition"] == (0 if pilot else int(ORDER[FILES.index(file)][-1]))
    path = Path(os.environ["SPORESPORE_LOCOMOTION_LIBRARY"]).resolve(strict=True)
    assert original.h(path) == c["core_sha256"]
    core = original.base.bridge.LocomotionCore(path)
    witness = Witness([q["cell_id"] for q in roles])
    episodes, effects = original.replay_streams(arc, r, roles, core, full=True, pilot=pilot,
                                                timing=True, witness=witness)
    assert original.h(path) == c["core_sha256"] and original.h(folder/"receipt.json") == out["owner_receipt"]["sha256"]
    if pilot:
        proof = out["coverage"]
        assert original.exact(proof["delivery"], effects) and proof["matched_repeats"] == 2
        assert proof["matched_return_starts"] == 4 and proof["reference_checked"] == proof["controller_rows"] == 16*length
        assert not episodes
    else:
        assert len(episodes) == 16
        out["episodes"] = episodes
    return dict(out, file=file, width=width, witness=witness.finish(length), planner_checks=16*length,
                delivery=effects, validation_agreement=True, source_commit=commit, confirmed_gain=False,
                physical_acceptance_authority=False, release_authority=False, training_data_authority=False,
                equivalence_authority=False, automatic_adoption=False)


def difference(a, b, where=()):
    """Stable order inside a simultaneous row conveys no causal ordering."""
    if type(a) is type(b):
        if type(a) is dict and set(a) == set(b):
            for k in sorted(a):
                if encode(a[k]) != encode(b[k]):
                    return difference(a[k], b[k], where+(k,))
        if type(a) is list and len(a) == len(b):
            for i, (v, w) in enumerate(zip(a, b, strict=True)):
                if encode(v) != encode(w):
                    return difference(v, w, where+(i,))
    assert encode(a) != encode(b)
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        def brief(x):
            return dict(length=len(x), sha256=hashlib.sha256(encode(x)).hexdigest()) if isinstance(x, (dict, list)) else x
        a, b = brief(a), brief(b)
    return dict(field=list(where), a=a, b=b)


def individual(sample):
    """Second diagnostic after full verification, with order and all physical values intact."""
    local = dict(sample)
    local.pop("batch_contacts")
    local["contacts"] = [{k: v for k, v in hit.items() if k != "native_index"}
                         for hit in sample["contacts"]]
    return local


def series(arc, width, group):
    """Join exact positions by program across groups without mapping by recorded outcome."""
    assert type(group) is int and 0 <= group < 16//width
    place = f"native/batch_{group:03d}/"
    commands = independent_requests(arc, place, width, 1440)
    samples = arc.lines(place+"trace.jsonl")
    for step in range(1440):
        control = [next(commands) for _ in range(width)]
        check_contacts(control, False)
        yield control
        for sub in range(1, 6):
            row = [json.loads(next(samples)) for _ in range(width)]
            assert all(type(v["cell"]) is int and v["cell"] == j and v["step"] == 5*step+sub
                       for j, v in enumerate(row))
            check_contacts(row, True)
            yield row
    assert next(commands, None) is next(samples, None) is None


def matched(arc, width, quarter):
    """Yield four adjacent cells on the same command or solve, independent of packing."""
    blocks = [series(arc, width, j) for j in range(quarter*4//width, (quarter+1)*4//width)]
    for rows in zip(*blocks, strict=True):
        yield [v for values in rows for v in values]


def analyze(responses, elapsed, arcs):
    assert __debug__ and len(arcs) == 4
    time = clock.costs(responses, elapsed)
    assert len(time["durations"]) == len(responses) == 6
    for r, p, v in zip(responses, time["durations"], elapsed, strict=True):
        assert p == dict(owner=r["owner_wall_s"], worker=r["worker_wall_s"], inclusive=r["owner_wall_s"]+v)
    expected = []
    for j, k in ((2, 3), (5, 4)):
        a = time["durations"][j]
        b = time["durations"][k]
        assert all(type(v) in (int, float) and 0 < v < 1.e6 and math.isfinite(v) for v in [*a.values(), *b.values()])
        def enough(key, den):
            x, y = b[key].as_integer_ratio()
            u, v = a[key].as_integer_ratio()
            return den*x*v <= (den-1)*u*y
        expected.append(enough("worker", 10) and enough("owner", 20) and enough("inclusive", 20))
    assert expected == [x["timing_lead"] for x in time["pairs"]] and all(expected) is time["timing_lead"]
    runs = responses[2:]
    labels = [x["cell_id"] for x in original.identify(
        original.native.declaration(original.D/FILES[2]), True)]
    rows = {}
    for a, b in combinations(range(4), 2):
        for n, label in enumerate(labels):
            u, v = [runs[j]["episodes"][n] for j in (a, b)]
            assert u["cell_id"] == v["cell_id"] == label
            rows[a, b, n] = dict(cell_id=label, first=None, first_individual=None, first_by_identity=None,
                same_eligibility=u["eligible"] == v["eligible"],
                same_vetoes=u["failure_codes"] == v["failure_codes"], same_onset=u["first_steps"] == v["first_steps"],
                same_outcome=original.exact(u, v))
    for quarter in range(4):
        group = [matched(arc, run["width"], quarter) for arc, run in zip(arcs, runs, strict=True)]
        contacts = [[None]*4 for _ in runs]
        prior = [[[] for _ in range(4)] for _ in runs]
        count = 0
        for index, blocks in enumerate(zip(*group, strict=True)):
            tick, sub = divmod(index, 6)
            count += 1
            for slot in range(4):
                n = 4*quarter + slot
                label = labels[n]
                values = []
                current = []
                for i, block in enumerate(blocks):
                    q = block[slot]
                    assert q["cell"] == n % runs[i]["width"]
                    if sub:
                        if q["contacts"] and contacts[i][slot] is None:
                            contacts[i][slot] = tick*5+sub
                    else:
                        assert q["binding"]["cell_id"] == label and q["outer_step"] == tick
                    values.append(dict(q, cell=label))
                    current.append([c["geom"] for c in q["contacts"]] if sub else [])
                # Check every per-cell record again, with a separate ordering of batches.
                encoded = [encode(q) for q in values]
                physical = aligned = aligned_bytes = None
                for a, b in combinations(range(4), 2):
                    r = rows[a, b, n]
                    if encoded[a] == encoded[b]:
                        continue
                    at = dict(stage="solve" if sub else "command", command=tick, solve=tick*5+sub if sub else None,
                              at_contact=[current[a], current[b]], prior_contact=[prior[a][slot], prior[b][slot]])
                    if r["first"] is None:
                        r["first"] = dict(at, **difference(values[a], values[b]))
                    if r["first_individual"] is None:
                        if physical is None:
                            physical = [individual(v) for v in values] if sub else values
                        if encode(physical[a]) != encode(physical[b]):
                            r["first_individual"] = dict(at, **difference(physical[a], physical[b]))
                    if r["first_by_identity"] is None:
                        if aligned is None:
                            aligned = [by_identity(v, bool(sub)) for v in values]
                            aligned_bytes = [encode(v) for v in aligned]
                        if aligned_bytes[a] != aligned_bytes[b]:
                            r["first_by_identity"] = dict(at, **difference(aligned[a], aligned[b]))
                if sub:
                    for i, now in enumerate(current):
                        prior[i][slot] = now
        assert count == 1440*6
        for i, run in enumerate(runs):
            for j in range(4):
                w = run["witness"][quarter*4+j]
                assert w["cell_id"] == labels[quarter*4+j] and w["first_contact"] == contacts[i][j]
    contrasts = []
    for a, b in combinations(range(4), 2):
        cases = [rows[a, b, n] for n in range(16)]
        for n, r in enumerate(cases):
            x, y = [runs[k]["witness"][n] for k in (a, b)]
            assert (r["first"] is None) == (x["sha256"] == y["sha256"])
            r["first_contact"] = [x["first_contact"], y["first_contact"]]
            r["exact"] = r["first"] is None and r["same_outcome"]
        contrasts.append(dict(a=runs[a]["file"], b=runs[b]["file"], same_width=runs[a]["width"] == runs[b]["width"],
                              starts=cases, exact=sum(v["exact"] for v in cases),
                              same_individual=sum(v["first_individual"] is None for v in cases),
                              same_by_identity=sum(v["first_by_identity"] is None for v in cases),
                              eligibility_agreement=sum(v["same_eligibility"] for v in cases)))
    equivalent = all(c["exact"] == 16 for c in contrasts)
    return dict(costs=time, comparisons=contrasts, exact_history=equivalent,
                priority=equivalent and time["timing_lead"], automatic_adoption=False,
                physical_acceptance_authority=False, equivalence_authority=False, training_data_authority=False,
                release_authority=False, world_build_count=0, solver_steps=0)
