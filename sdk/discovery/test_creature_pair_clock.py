"""Exercise A and B from the declarations through the comparison without constructing a world."""

from copy import deepcopy
import io
import json
import unittest
from unittest.mock import patch

import check_creature_pair_clock as audit
import creature_capture as capture
import creature_comparison as comparison
import creature_native as native
import creature_opening_amplitude as screen
import creature_pair_capture as split
import creature_pair_clock as trial
import test_creature_amplitude_repeat as history
import test_creature_opening_amplitude as old


def trial_data(index):
    return native.declaration(trial.HERE/trial.FILES[index])


def files():
    return {k: io.StringIO() for k in split.STREAMS}


def row(position):
    tick, slot = divmod(position, 4)
    return dict(outer_step=tick, cell=slot, signs=[-0., 0., -1., 1.])


def saved(n):
    out = files()
    writer = split.PairWriter(out, n)
    for t in range(4*n):
        writer.append(row(t))
    writer.finish()
    return {k: io.BytesIO(f.getvalue().encode()) for k, f in out.items()}


class Stream(unittest.TestCase):
    def test_writer_and_reader(self):
        for n in (1, 289, 1440):
            result = list(split.controller_rows(saved(n), n))
            self.assertEqual(audit.encode(result), audit.encode([row(p) for p in range(4*n)]))

    def test_distinct(self):
        streams = files()
        streams["controller_23"] = streams["controller_01"]
        with self.assertRaises(ValueError):
            split.PairWriter(streams, 1)
        with self.assertRaises(ValueError):
            list(split.controller_rows(streams, 1))

    def test_empty_start(self):
        streams = files()
        streams["controller_01"].write("old")
        streams["controller_01"].seek(0)
        with self.assertRaises(ValueError):
            split.PairWriter(streams, 1)

    def test_horizon(self):
        for n in (None, True, 1., 0, -1, 1441):
            with self.assertRaises(ValueError):
                split.PairWriter(files(), n)

    def test_short_writer(self):
        w = split.PairWriter(files(), 1)
        for p in range(3):
            w.append(row(p))
        with self.assertRaises(ValueError):
            w.finish()

    def test_too_long(self):
        w = split.PairWriter(files(), 1)
        for p in range(4):
            w.append(row(p))
        with self.assertRaises(ValueError):
            w.append(row(4))

    def test_swapped_lanes(self):
        d = saved(1)
        with self.assertRaises(ValueError):
            list(split.controller_rows(dict(zip(reversed(split.STREAMS), d.values())), 1))

    def test_missing_tail(self):
        for k in split.STREAMS:
            for n in (1, 2):
                d = saved(1)
                d[k] = io.BytesIO(d[k].getvalue()[:-n])
                with self.assertRaises(ValueError):
                    list(split.controller_rows(d, 1))

    def test_surplus(self):
        for k in split.STREAMS:
            d = saved(1)
            d[k] = io.BytesIO(d[k].getvalue()+b"\n")
            with self.assertRaises(ValueError):
                list(split.controller_rows(d, 1))

    def test_oversize(self):
        d = saved(1)
        with patch.object(split, "MAXIMUM_BYTES", 1):
            with self.assertRaises(ValueError):
                split.PairWriter(files(), 1).append(row(0))
            with self.assertRaises(ValueError):
                list(split.controller_rows(d, 1))

    def test_nonfinite(self):
        for v in (b"-Infinity", b"NaN", b"1e999"):
            d = saved(1)
            d["controller_23"] = io.BytesIO(d["controller_23"].getvalue().replace(b"-0.0", v))
            with self.assertRaises(ValueError):
                list(split.controller_rows(d, 1))
        with self.assertRaises(ValueError):
            split.PairWriter(files(), 1).append(dict(row(0), x=float("nan")))

    def test_wrong_position(self):
        for bad in (row(1), row(4), dict(row(0), cell=False), dict(row(0), outer_step=0.)):
            with self.assertRaises(ValueError):
                split.PairWriter(files(), 1).append(bad)

    def test_partial_output(self):
        class Partial(io.StringIO):
            def write(self, text):
                return super().write(text[:-1])
        with self.assertRaises(ValueError):
            split.PairWriter(dict(files(), controller_01=Partial()), 1).append(row(0))


class Schedule(unittest.TestCase):
    def test_registered(self):
        ref = screen.panel(True)[:2]
        for i, file in enumerate(trial.FILES):
            c = trial_data(i)
            self.assertIs(comparison.lane(c), trial)
            self.assertEqual((c["cells"], c["initial_lateral_velocities_m_s"]), ref)
            self.assertEqual(c["maximum_worlds_per_batch"], (2, 4, 2, 4, 4, 2)[i])
            self.assertEqual(audit.expected_width(c), c["maximum_worlds_per_batch"])
            self.assertEqual(trial.declaration(file), trial.read(file))
            self.assertEqual(native.controller_types(c), (trial.Batch, trial.Cell))
            self.assertEqual(c["naconmax"], 1024)
            self.assertEqual(native.gates(c), native.gates(trial_data(0)))

    def test_layout(self):
        for i in range(6):
            c = trial_data(i)
            w = trial.ORDER[i]
            paths = list(split.STREAMS) if w == 4 else ["controller"]
            self.assertEqual(capture.streams(c, True), paths+["trace", "timing", "readback"])
            groups = native.partition(c, [dict(cell_id=v["cell_id"], body_shape_sha256="body") for v in c["cells"]])
            self.assertEqual(len(groups), 16//w)
            for group in groups:
                d = native.batch_contract(c, group["cell_indices"])
                self.assertIs(split.enabled(d), w == 4)
                self.assertEqual(d["naconmax"], 64*w)
                self.assertEqual(len(d["cells"]), w)

    def test_scope(self):
        c = trial_data(1)
        for field, value in (("capture_mode", "compact_v1"), ("maximum_trace_bytes_per_stream", 2**29),
                             ("maximum_worlds_per_batch", 4.), ("maximum_worlds_per_batch", 1)):
            with self.assertRaises(ValueError):
                split.enabled(dict(c, **{field: value}))
        with self.assertRaises(ValueError):
            split.enabled(dict(c, batch_partition="single"))
        with self.assertRaises(ValueError):
            capture.streams(c, False)

    def test_source_bindings(self):
        names = [x.name for x in trial.dependencies()]
        for v in (*trial.FILES, trial.PLAN, "creature_pair_capture.py", "check_creature_pair_clock.py",
                  "creature_pair_clock.py", "test_creature_pair_clock.py", "creature_paired_controller_result_v1.json"):
            self.assertIn(v, names)

    def test_prior_unchanged(self):
        for v in (screen.ROUTE, trial.repeat.ROUTE, trial.repeat.MAINS[0]):
            c = native.declaration(trial.HERE/v)
            self.assertFalse(split.enabled(c))
            self.assertEqual(capture.streams(c, True), ["controller", "trace", "timing", "readback"])

    def test_relabel(self):
        c = trial_data(2)
        for study in ("missing", "amplitude_repeat_v2", "opening_amplitude_v1"):
            with self.assertRaises(ValueError):
                comparison.validate(dict(c, study=study), trial.HERE/trial.FILES[2])

    def test_mutated_inputs(self):
        for name, val in (("timing_position", False), ("seed", 1062258), ("outer_steps", 1439),
                          ("maximum_trace_bytes_per_stream", 2**29), ("maximum_worlds_per_batch", 4),
                          ("cells", []), ("repetition", 2), ("safety_controls", []),
                          ("release_authority", True), ("capture_mode", "compact_v1")):
            with self.assertRaises(ValueError):
                trial.validate(dict(trial.declaration(trial.FILES[2]), **{name: val}))

    def test_pilots(self):
        for i in range(2):
            with self.assertRaises(ValueError):
                trial.route_file(trial_data(i))
        for i in range(2, 6):
            self.assertEqual(trial.route_file(trial_data(i)), trial.FILES[int(i in (3, 4))])
        with self.assertRaises(ValueError):
            trial.route_file(dict(trial_data(4), maximum_worlds_per_batch=2))

    def test_independent_width(self):
        c = trial_data(4)
        for k, v in (("timing_position", 5), ("timing_position", True), ("campaign_id", trial.FILES[2][:-5]),
                     ("outer_steps", 289), ("maximum_worlds_per_batch", 2), ("mode", "route_ghost")):
            with self.assertRaises(AssertionError):
                audit.expected_width(dict(c, **{k: v}))


class InMemory:
    def __init__(self, items):
        self.data = {k.lstrip("/"): v for k, v in items.items()}
        self.inventory = {k: dict(bytes=len(v)) for k, v in self.data.items()}

    def lines(self, k):
        yield from io.BytesIO(self.data[k])


def pilot(i):
    folder, c, result = old.simulation_free(trial.FILES[i])
    if i == 1:
        for batch in range(4):
            path = f"/native/batch_{batch:03d}/"
            rows = io.BytesIO(folder.items.pop(path+"controller.jsonl"))
            streams = files()
            writer = split.PairWriter(streams, 289)
            for raw in rows:
                writer.append(json.loads(raw))
            writer.finish()
            for n, stream in streams.items():
                folder.items[path+n+".jsonl"] = stream.getvalue().encode()
    return folder, c, result


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = [pilot(i) for i in (0, 1)]

    def test_native_coverage(self):
        for entry in self.samples:
            proof = trial.coverage(*entry)
            self.assertTrue(proof["complete"])
            self.assertEqual(proof["controller_rows"], 4624)
            self.assertEqual(proof["reference_checked"], 4624)

    def test_independent_streams(self):
        for folder, c, result in self.samples:
            arc = InMemory(folder.items)
            w = c["maximum_worlds_per_batch"]
            for batch in result["batches"]:
                row = list(audit.independent_requests(arc, "native/"+batch["batch_id"]+"/", w, 289))
                self.assertEqual(len(row), w*289)
                self.assertEqual([v["cell"] for v in row], list(range(w))*289)

    def test_crossed_controller(self):
        arc = InMemory(self.samples[1][0].items)
        name = "native/batch_000/"
        with self.assertRaises(AssertionError):
            list(audit.independent_requests(arc, name, 2, 289))
        arm = InMemory(self.samples[0][0].items)
        with self.assertRaises(AssertionError):
            list(audit.independent_requests(arm, name, 4, 289))

    def test_mutated_rows(self):
        folder, c, result = self.samples[1]
        path = "/native/batch_000/controller_23.jsonl"
        for raw in (folder.items[path][:-1], b"", folder.items[path]+b"\n", folder.items[path].replace(b'"cell":2', b'"cell":0')):
            files = dict(folder.items, **{path: raw})
            with self.assertRaises((ValueError, AssertionError)):
                trial.coverage(old.MemoryStream(files), c, result)
            with self.assertRaises(AssertionError):
                list(audit.independent_requests(InMemory(files), "native/batch_000/", 4, 289))

    def test_wrong_horizon(self):
        folder, c, result = self.samples[0]
        with self.assertRaises(ValueError):
            trial.coverage(folder, c, dict(result, controller_rows_replayed=16*288))

    def test_witness(self):
        folder, c, result = self.samples[1]
        arc = InMemory(folder.items)
        ids = [v["cell_id"] for v in c["cells"]]
        witness = audit.Witness(ids)
        for b in result["batches"]:
            place = "native/"+b["batch_id"]+"/"
            data = audit.independent_requests(arc, place, 4, 289)
            traces = [dict(json.loads(s), contacts=[], batch_contacts=0) for s in arc.lines(place+"trace.jsonl")]
            for step in range(289):
                slots = [dict(next(data), native_observation=dict(contacts=[])) for _ in range(4)]
                witness.record(b["cell_indices"], step, slots, [traces[u:u+4] for u in range(step*20, step*20+20, 4)])
        self.assertEqual(len(witness.finish(289)), 16)
        with self.assertRaises(AssertionError):
            witness.finish(1440)


def receipts():
    base = history.fresh_responses()
    prefix = []
    for i, file in enumerate(trial.FILES):
        pilot = i < 2
        n = 16*(289 if pilot else 1440)
        z = deepcopy(base[0])
        plan = trial.declaration(file)
        w = trial.ORDER[i]
        name = "sdk2-"+file[:-5].replace("_", "-")+"-"+str(i)*32
        z.update(archive_relative_path=name, file=file, width=w, controls_passed=sum(c for _, _, c in native.gates(plan)),
                 cleanup_reports_verified=len(native.gates(plan))+3, full_rows=n, planner_checks=n,
                 controller_rows_replayed=n, native_samples_verified=5*n, full_samples=5*n,
                 owner_receipt=dict(path="receipt.json", sha256=str(i)*64),
                 owner_wall_s=200. if w == 2 else 180., worker_wall_s=100. if w == 2 else 80.)
        if not pilot:
            z.pop("coverage")
            pilot_index = int(w == 4)
            z["route_prerequisite"] = dict(base[1]["route_prerequisite"],
                archive_relative_path=prefix[pilot_index]["archive_relative_path"],
                receipt_sha256=str(pilot_index)*64)
            for event in z["delivery"]:
                event["plans"] = 1440
            z["episodes"] = [history.example(role, role["index"] != 2) for role in screen.panel(True)[2]]
        prefix.append(z)
    return prefix


def repack_for_test(rows, solve):
    """Build one synthetic four-slot frame from two checked pairs, leaving originals untouched."""
    assert len(rows) == 4
    first = audit.check_contacts(rows[:2], solve)
    total = first + audit.check_contacts(rows[2:], solve)
    out = deepcopy(rows)
    for slot, row in enumerate(out):
        row["cell"] = slot
        if solve:
            row["batch_contacts"] = total
        for hit in (row["contacts"] if solve else row["native_observation"]["contacts"]):
            hit["world"] = slot
            if slot >= 2:
                hit["native_index"] += first
    assert audit.check_contacts(out, solve) == total
    return out


def pairs_for_test(solve):
    rows = []
    for i in range(4):
        hits = [dict(world=i % 2, native_index=i % 2, geom=[0, i+1], impulse=-0.)]
        r = dict(cell=i % 2)
        if solve:
            r.update(batch_contacts=2, contacts=hits)
        else:
            r.update(native_observation=dict(contacts=hits))
        rows.append(r)
    return rows


class Trial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = receipts()

    def setUp(self):
        self.all = deepcopy(self.inputs)
        self.elapsed = [20.]*6

    def test_both_orders(self):
        for i in range(1, 7):
            trial.check_chain(self.all[:i])
        t = trial.costs(self.all, self.elapsed)
        self.assertTrue(t["timing_lead"])
        self.assertEqual([v["a"] for v in t["pairs"]], [trial.FILES[2], trial.FILES[5]])
        self.assertFalse(t["automatic_adoption"])

    def test_exact_floor(self):
        for i in (3, 4):
            self.all[i].update(worker_wall_s=90., owner_wall_s=190.)
            self.elapsed[i] = 19.
        self.assertTrue(trial.costs(self.all, self.elapsed)["timing_lead"])

    def test_wrong_owner(self):
        self.all[3]["owner_wall_s"] = 190.000000001
        self.elapsed[3] = 1.
        self.assertFalse(trial.costs(self.all, self.elapsed)["timing_lead"])

    def test_no_worker_gain(self):
        self.all[4]["worker_wall_s"] = 90.000000001
        self.assertFalse(trial.costs(self.all, self.elapsed)["timing_lead"])

    def test_extra_reader_cost(self):
        self.elapsed[4] = 30.
        self.assertFalse(trial.costs(self.all, self.elapsed)["timing_lead"])

    def test_prior_required(self):
        for i in range(6):
            with self.assertRaises(ValueError):
                trial.costs(self.all[:i], self.elapsed[:i])

    def test_borrowed_route(self):
        self.all[4]["route_prerequisite"] = self.all[2]["route_prerequisite"]
        with self.assertRaises(ValueError):
            trial.check_chain(self.all)

    def test_crossed_role(self):
        self.all[3], self.all[4] = self.all[4], self.all[3]
        with self.assertRaises(ValueError):
            trial.check_chain(self.all)

    def test_stale_sources(self):
        for k, v in (("owner_receipt", self.all[2]["owner_receipt"]), ("source_commit", "b"*40),
                     ("release_authority", True), ("controls_passed", 380), ("confirmed_gain", True),
                     ("cleanup_reports_verified", 12), ("worlds", 96), ("width", 2)):
            with self.assertRaises(ValueError):
                trial.check_chain([*self.all[:3], dict(self.all[3], **{k: v})])

    def test_changed_eligibility(self):
        z = self.all[-1]["episodes"][0]
        z["eligible"] = not z["eligible"]
        with self.assertRaises(ValueError):
            trial.check_chain(self.all)

    def test_bad_clock(self):
        for v in (None, False, 0., -1., float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                trial.costs(self.all, [*self.elapsed[:-1], v])

    def test_solve_lost(self):
        self.all[0]["full_samples"] -= 1
        with self.assertRaises(ValueError):
            trial.check_chain(self.all)

    def test_first_field(self):
        d = audit.difference({"a": [1., -0.]}, {"a": [1., 0.]})
        self.assertEqual(d["field"], ["a", 1])
        self.assertNotEqual(audit.encode(d["a"]), audit.encode(d["b"]))

    def test_missing_element(self):
        d = audit.difference({"a": [1.]}, {"a": [1., 2.]})
        self.assertEqual(d["field"], ["a"])
        self.assertEqual([d[x]["length"] for x in ("a", "b")], [1, 2])

    def test_joint_first_discrepancy(self):
        names = [s["cell_id"] for s in screen.panel(True)[2]]
        for i, r in enumerate(self.all[2:]):
            r["witness"] = [dict(cell_id=name, sha256=("e" if i == 2 and j == 7 else "f" if r["width"] == 4 else "a")*64,
                                 first_contact=11) for j, name in enumerate(names)]

        def frames(arm, w, q):
            for t in range(1440):
                yield [dict(cell=k%w, binding=dict(cell_id=names[4*q+k]), outer_step=t,
                            native_observation=dict(contacts=[])) for k in range(4)]
                for sub in range(1, 6):
                    step = 5*t+sub
                    contacts = [dict(geom=[0, 2])] if step == 11 else []
                    yield [dict(cell=k%w, step=step, contacts=contacts, batch_contacts=len(contacts)*w,
                                angle=1. if arm == 2 and q == 1 and k == 3 and step == 12 else 0.) for k in range(4)]

        with patch.object(audit, "matched", side_effect=frames):
            result = audit.analyze(self.all, self.elapsed, list(range(4)))
        self.assertTrue(result["costs"]["timing_lead"])
        self.assertFalse(result["exact_history"])
        self.assertFalse(result["priority"])
        comparisons = result["comparisons"]
        self.assertEqual(len(comparisons), 6)
        self.assertEqual(sorted(v["exact"] for v in comparisons), [0, 0, 0, 0, 15, 16])
        self.assertEqual(sorted(v["same_individual"] for v in comparisons), [15, 15, 15, 16, 16, 16])
        self.assertEqual(sorted(v["same_by_identity"] for v in comparisons), [15, 15, 15, 16, 16, 16])
        literal = comparisons[1]["starts"][7]["first"]
        self.assertEqual((literal["field"], literal["solve"]), (["batch_contacts"], 11))
        first = comparisons[1]["starts"][7]["first_individual"]
        self.assertEqual((first["stage"], first["solve"], first["field"]), ("solve", 12, ["angle"]))
        self.assertEqual(first["prior_contact"], [[[0, 2]], [[0, 2]]])

    def test_local_contact_order(self):
        x = dict(batch_contacts=2, contacts=[dict(native_index=0, geom=[0, 1]), dict(native_index=1, geom=[2, 0])])
        y = deepcopy(x)
        y["contacts"][0]["native_index"] = 4
        y["batch_contacts"] = 5
        self.assertNotEqual(audit.encode(x), audit.encode(y))
        self.assertEqual(audit.individual(x), audit.individual(y))
        y["contacts"].reverse()
        self.assertNotEqual(audit.individual(x), audit.individual(y))

    def test_join_controls(self):
        source = pairs_for_test(False)
        before = audit.encode(source)
        out = repack_for_test(source, False)
        self.assertEqual(audit.encode(source), before)
        self.assertEqual([r["cell"] for r in out], list(range(4)))
        for i, r in enumerate(out):
            hit, = r["native_observation"]["contacts"]
            self.assertEqual((hit["world"], hit["native_index"]), (i, i))
            self.assertEqual(audit.encode(audit.by_identity(dict(source[i], cell=str(i)), False)),
                             audit.encode(audit.by_identity(dict(r, cell=str(i)), False)))

    def test_join_solves(self):
        source = pairs_for_test(True)
        before = audit.encode(source)
        out = repack_for_test(source, True)
        self.assertEqual(audit.encode(source), before)
        for i, r in enumerate(out):
            hit, = r["contacts"]
            self.assertEqual((r["batch_contacts"], hit["world"], hit["native_index"]), (4, i, i))
            self.assertEqual(audit.encode(audit.by_identity(dict(source[i], cell=str(i)), True)),
                             audit.encode(audit.by_identity(dict(r, cell=str(i)), True)))

    def test_contact_slot_refusal(self):
        for solve in (False, True):
            for key, value in (("world", True), ("world", 0), ("native_index", 0),
                               ("native_index", False), ("native_index", 2)):
                rows = pairs_for_test(solve)
                scope = rows[1] if solve else rows[1]["native_observation"]
                scope["contacts"][0][key] = value
                with self.assertRaises(AssertionError):
                    repack_for_test(rows, solve)
        rows = pairs_for_test(True)
        rows[3]["batch_contacts"] += 1
        with self.assertRaises(AssertionError):
            repack_for_test(rows, True)

    def test_physical_fields(self):
        row = dict(pairs_for_test(True)[0], cell="one")
        row["contacts"].append(dict(world=0, native_index=1, geom=[1, 3], impulse=0.))
        before = audit.encode(audit.by_identity(row, True))
        for key, value in (("geom", [0, 3]), ("impulse", 0.)):
            changed = deepcopy(row)
            changed["contacts"][0][key] = value
            self.assertNotEqual(before, audit.encode(audit.by_identity(changed, True)))
        self.assertNotEqual(before, audit.encode(audit.by_identity(dict(row, cell="two"), True)))
        row["contacts"].reverse()
        self.assertNotEqual(before, audit.encode(audit.by_identity(row, True)))
