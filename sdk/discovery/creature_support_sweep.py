"""Batched screening of exposed walking cases with a mandatory full pilot."""
import hashlib
import json
from pathlib import Path

import creature_capture as capture
import creature_gait_transfer as source
import creature_stroke_action as policy
from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, population, read
from creature_stroke_action import Batch, Cell


STUDY = "support_sweep_v3"
PLAN = "creature_support_sweep_design_v3.json"
ROUTE = "creature_support_sweep_route_v3.json"
TARGETS = ((2, 0), (4, 1), (4, 0), (2, 1))
# Each file alternates the lateral perturbation over its nine blocks.
FILES = {f"creature_support_sweep_b{b}_p{phase}_v3.json": (b, phase) for b, phase in TARGETS}
TESTS = [
    ("support-feedback", "test_creature_support_feedback", 27),
    ("preventive-stroke", "test_creature_stroke_action", 20),
    ("support-sweep", "test_creature_support_sweep", 20),
    ("support-rank", "test_creature_support_rank", 16),
]
GATES = source.GATES + TESTS
SEED = 1062259
CONTROL = {0: 0, 4: 1, 10: 2, 19: 4}
PILOT_STEPS = 120
PILOT_INDICES = (0, 67, 86, 141, 172, 215, 49, 158)
COUNT = 216
WIDTH = 4


def dependencies():
    names = [ROUTE, *FILES, PLAN, read(PLAN)["predecessor"]["path"].split("/")[-1],
             "creature_rear_cue.py", "creature_support_sweep.py", "creature_support_rank.py",
             "creature_support_feedback.py", "creature_stroke_action.py", "creature_support_delivery.py", "check_creature_support_sweep.py", *(m + ".py" for _, m, _ in TESTS)]
    basis = [HERE.parent.parent / row["path"] for row in read(PLAN)["sources"]]
    return list(dict.fromkeys([*source.dependencies(), *basis, *(HERE/f for f in names)]))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def panel(file):
    require(file in FILES or file == ROUTE, "Unrecognized sweep group")
    spec = read(source.source.SOURCE)["population_spec"]
    originals = source.proposals(spec, source.donors(read(source.PREVIOUS)))
    cells, speeds, records = [], [], []

    def append(body, start, ref, group, i):
        if ref is None:
            name, value = "candidate", policy.profile(i)
        else:
            name, value = originals[ref]
        cell_id = f"support3_b{body}_s{start}_g{group}_{len(cells):03d}"
        cells.append(dict(cell_id=cell_id, profile=value, descriptor=spec["descriptors"][body],
                          motor_effectiveness=spec["conditions"][1]["motor_effectiveness"]))
        speeds.append((-.0045, .0045)[start])
        records.append(dict(cell_id=cell_id, body=body, condition=1, start=start, group=group,
                            arm=name, index=i, profile_id=value["id"], seed=SEED))

    if file == ROUTE:
        # Two identical repeat slots on body 2. Both target geometries, signs,
        # clock controls, every correction family, presence and absence.
        for j, body in enumerate((2, 4)):
            for index in (0, 1):
                for start in (0, 1):
                    append(body, start, index, 0, None)
                for start in (0, 1):
                    append(body, start, (2, 4)[index], 0, None)
            for t in range(4):
                append(body, t % 2, None, 0, PILOT_INDICES[4*j+t])
        require(len(cells) == 24, "Incomplete sweep pilot")
    else:
        body, phase = FILES[file]
        # A fixed bijection distributes adjacent factor combinations over
        # blocks. Every variant visits every slot once over the four groups.
        for group in (range(9) if phase == 0 else reversed(range(9))):
            start = (phase + group) % 2
            shift = TARGETS.index((body, start))
            options = iter((73*(24*group + n) + 19) % COUNT for n in range(24))
            block = [(CONTROL[pos], None) if pos in CONTROL else (None, next(options)) for pos in range(28)]
            for pos in range(28):
                slot = pos // WIDTH * WIDTH + (pos + shift) % WIDTH
                ref, candidate = block[slot]
                append(body, start, ref, group, candidate)
        require(len(cells) == 252 and sorted(r["index"] for r in records if r["arm"] == "candidate")
                == list(range(COUNT)), "Incomplete sweep grid")
    require(len({v["cell_id"] for v in cells}) == len(cells), "Repeated sweep input")
    return cells, speeds, records


def population_pin(file):
    items = panel(file)
    raw = json.dumps(items, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf8")
    return dict(cells=len(items[0]), sha256=hashlib.sha256(raw).hexdigest())


def declaration(file):
    from creature_native import gates
    plan = read(PLAN)
    pilot = file == ROUTE
    c = read(source.ROUTE)
    for k in ("cells", "initial_lateral_velocities_m_s", "gait_transfer"):
        del c[k]
    mode = "route_ghost" if pilot else "development_discovery"
    c["ledger_scope"]["authority_mode"] = "development_route_ghost" if pilot else mode
    c["production_entrypoints"].extend("sdk/discovery/" + k for k in (
        "creature_capture.py", "creature_rear_cue.py", "creature_support_feedback.py",
        "creature_stroke_action.py", "creature_support_sweep.py", "creature_support_delivery.py", "creature_support_rank.py"))
    c.update(
        study=STUDY, mode=mode, campaign_id=file[:-5], purpose=plan["question"],
        seed=SEED, predecessor=plan["predecessor"], support_inputs=population_pin(file),
        design_sha256=digest(HERE/PLAN), readback=dict(mode="shared_snapshot", reference_check=pilot),
        maximum_worlds_per_batch=WIDTH, outer_steps=PILOT_STEPS if pilot else 288,
        maximum_reader_wall_seconds=1200 if pilot else 3600,
        maximum_worker_wall_seconds=1200 if pilot else 3600, minimum_free_storage_bytes=48 * 2**30,
        compact_capture=capture.POLICY, capture_mode="full" if pilot else "compact_v1",
        decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
        coverage=plan["pilot" if pilot else "discovery"],
        covered_code_path_risks=plan["risks"], not_covered=plan["excluded"],
    )
    if not pilot:
        c["capture_reference"] = dict(path="sdk/discovery/" + ROUTE, sha256=digest(HERE/ROUTE))
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    require(file == ROUTE or file in FILES, "Unexpected sweep file")
    require(same_bits(c, declaration(file)) and same_bits(c["selection"], population.DEFAULT_SELECTION)
            and len(policy.FACTORS) == len(set(policy.FACTORS)) == COUNT,
            "Sweep schedule, inputs, controls or gates changed")
    spec = read(PLAN)
    require(spec["grid"]["fields"] == list(policy.FIELDS)
            and spec["grid"]["axes"] == [list(row) for row in policy.AXES]
            and spec["grid"]["patterns"] == {k: list(v) for k, v in policy.PATTERNS.items()}
            and spec["grid"]["cycle"] == 90 and spec["grid"]["requested_rad_s"] == .25
            and spec["grid"]["seed"] == SEED and spec["grid"]["route_profiles"] == list(PILOT_INDICES)
            and spec["files"] == [ROUTE, *FILES], "Stroke grid or route drift")
    for basis in spec["sources"]:
        path = HERE.parent.parent / basis["path"]
        require(path.stat().st_size == basis["byte_length"] and digest(path) == basis["sha256"],
                "Changed stroke basis")


def expand(c):
    validate(c)
    cells, starts, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=starts)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"]) * c["naconmax_per_world"]
    return c


def check_projection(c, full, declared):
    file = c["campaign_id"] + ".json"
    require(file in FILES and declared == HERE/ROUTE and same_bits(c, expanded(file))
            and same_bits(full["contract"], expanded(ROUTE)), "Sweep projection contracts")
    from creature_comparison import ready
    from creature_native import gates
    ready(full, full["source_commit"], full["bindings"], expanded(ROUTE), {n: v for n, _, v in gates(c)})
    require(full["comparison_route_coverage"]["complete"] is True, "Missing sweep pilot coverage")


def same_pilot(owner):
    route, full = owner["comparison_route_prerequisite"], owner["capture_prerequisite"]
    path = Path(full["receipt_path"]).resolve(strict=True)
    require(path.name == "receipt.json" and path.parent.name == route["archive_relative_path"]
            and digest(path) == full["receipt_sha256"] == route["receipt_sha256"]
            and route["coverage_complete"] is True and full["within_run_projection_verified"] is True,
            "Sweep requires a single full pilot")


def coverage(folder, c, audit):
    cells, speeds, names = panel(ROUTE)
    n = len(names)
    total = n * PILOT_STEPS
    require(same_bits(c, expanded(ROUTE)) and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"] == n and audit["controller_rows_replayed"] == total
            and audit["native_rows_verified"] == 5*total and audit["reader_world_build_count"] == 0
            and audit["readback"]["reference_observations_checked"] == total
            and audit["capture"] == capture.report(total, True)
            and len(audit["metrics"]) == n and [b["cell_indices"] for b in audit["batches"]]
            == [list(range(i, i+WIDTH)) for i in range(0, n, WIDTH)], "Incomplete full sweep pilot")
    from creature_support_rank import validate_bindings
    first = [None] * n
    active, limited, absent = set(), set(), set()
    counts, previous, initial = [0]*n, [[0.]*8 for _ in cells], {}
    masks, step_count = set(), 0
    changes = [set() for _ in cells]
    providers = {"fixed27": policy.wave.base.PROVIDER_ID, "repeat": policy.wave.base.PROVIDER_ID,
                 "scheduler": policy.wave.PROVIDER, "candidate": policy.PROVIDER}
    for batch in audit["batches"]:
        path = folder/"native"/batch["batch_id"]
        with (path/"controller.jsonl").open("rb") as stream:
            for j, line in enumerate(stream):
                row = json.loads(line)
                require(row["cell"] == j % WIDTH and row["outer_step"] == j // WIDTH,
                        "Unexpected pilot row order")
                i = batch["cell_indices"][row["cell"]]
                arm = names[i]["arm"]
                require(row["outer_step"] == counts[i] < PILOT_STEPS
                        and row["binding"]["cell_id"] == cells[i]["cell_id"]
                        and row["binding"]["candidate_id"] == names[i]["profile_id"], "Pilot binding or clock")
                if counts[i] == 0:
                    first[i] = row["binding"]
                    require(abs(row["native_observation"]["qvel"][1] - speeds[i]) < 1e-8,
                            "Unmatched pilot start")
                counts[i] += 1
                reply = row["resolution_request"]["provider_response"]
                resolved = row["resolution"]
                if arm == "baseline":
                    require(reply is None, "Unexpected pilot provider")
                    if resolved["fallback_reason"] == "provider_absent":
                        absent.add(i)
                else:
                    require(reply["provenance"]["provider_id"] == providers[arm]
                            and reply["provenance"]["model_id"] == names[i]["profile_id"],
                            "Pilot response identity")
                if arm == "candidate":
                    state = row["request"]["state"]
                    expected = policy.request_offsets(cells[i]["descriptor"], state, cells[i]["profile"]["stroke"])
                    offered = [v["canonical_velocity_delta_rad_s"] for v in reply["ordered_corrections"]]
                    require(same_bits(offered, expected), "Pilot support action mismatch")
                    changes[i].update(policy.delivered(cells[i]["profile"]["stroke"], row["outer_step"],
                                                        resolved["ordered_commands"], offered, row["native_targets"]))
                    masks.add(tuple(k["presence"] for k in state["ordered_contact_observations"]))
                applied = [v["applied_correction_rad_s"] for v in resolved["ordered_commands"]]
                require(len(applied) == 8 and all(abs(v) <= .25 for v in applied), "Pilot magnitude")
                if resolved["fallback_reason"] == "none":
                    for cur, old in zip(applied, previous[i], strict=True):
                        require(abs(cur-old) <= .02000000000001, "Pilot slew")
                        if abs(cur-old) >= .01999999999999:
                            limited.add(i)
                    if any(applied):
                        active.add(i)
                else:
                    require(not any(applied), "Nonzero pilot fallback")
                previous[i] = applied
        with (path/"trace.jsonl").open("rb") as stream:
            for line in stream:
                sample = json.loads(line)
                i = batch["cell_indices"][sample["cell"]]
                if sample["step"] == 1:
                    require(i not in initial, "Repeated first solve")
                    initial[i] = sample
                step_count += 1
    validate_bindings(first, names)
    baseline = {i for i, r in enumerate(names) if r["arm"] == "baseline"}
    candidates = {i for i, r in enumerate(names) if r["arm"] == "candidate"}
    for i in (0, 1, 12, 13):
        require(initial[i]["cell"] == initial[i+4]["cell"], "Pilot repeat slot mismatch")
        source.same_inputs(initial[i], initial[i+4])
    require(counts == [PILOT_STEPS]*n and set(initial) == set(range(n)) and step_count == 5*total
            and absent == baseline and active == set(range(n))-baseline and candidates & limited
            and any(any(m) for m in masks) and any(not all(m) for m in masks), "Pilot coverage")
    delivery = {str(i): policy.coverage(cells[i]["profile"]["stroke"], changes[i]) for i in sorted(candidates)}
    require(len(delivery) == 8, "Incomplete signed stroke pilot")
    return dict(complete=True, stroke_delivery=delivery, worlds=n, controller_rows=total, matched_repeats=4, identities_checked=n,
                active=sorted(active), limited=sorted(limited), absent=sorted(absent), contact_masks=len(masks),
                compact_checked=total, reference_checked=total, physical_acceptance_authority=False,
                training_data_authority=False, selection_benefit_established=False)
