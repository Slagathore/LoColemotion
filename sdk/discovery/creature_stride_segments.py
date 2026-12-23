"""Whole-batch scheduling for a fresh application of the frozen stride protocol."""
import hashlib
import json

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read
from creature_stride_action import Batch, Cell
from creature_support_sweep import same_pilot
import creature_stride_sweep as base


PLAN = "creature_stride_segments_design_v2.json"
PLAN_SHA = "ff7226b125a251f30f61bb32ba488ff132e1983df20d4cc3720858b790fe8382"
ROUTE = "creature_stride_sweep_route_v2.json"
PARTS = 3
TESTS = [("stride-segments", "test_creature_stride_segments", 16)]
GATES = [*base.GATES, *TESTS]
FILES = {f"creature_stride_sweep_b{b}_p{p}_s{k}_v2.json": (file, k)
         for file, (b, p) in base.FILES.items() for k in range(PARTS)}


def design():
    require(base.digest(HERE / PLAN) == PLAN_SHA, "Segment design binding")
    return read(PLAN)


def bounds(file):
    """Offsets are parent panel slots, never renumbered on a new worker."""
    if file == ROUTE:
        return base.ROUTE, 0, 32
    require(file in FILES, "Unknown stride partition")
    parent, k = FILES[file]
    count, tail = divmod(63, PARTS)
    start = 4 * (count * k + min(k, tail))
    stop = start + 4 * (count + (k < tail))
    require(start % 4 == stop % 4 == 0 and 0 <= start < stop <= 252, "Cut through a batch")
    return parent, start, stop


def panel(file):
    parent, start, stop = bounds(file)
    return tuple(items[start:stop] for items in base.panel(parent))


def population_pin(file):
    items = panel(file)
    blob = json.dumps(items, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return dict(cells=len(items[0]), sha256=hashlib.sha256(blob).hexdigest())


def dependencies():
    names = [PLAN, ROUTE, *FILES, "creature_stride_segments.py", "test_creature_stride_segments.py"]
    inputs = [HERE.parent.parent / x["path"] for x in design()["sources"]]
    return list(dict.fromkeys([*base.dependencies(), *inputs, *(HERE / f for f in names)]))


def declaration(file):
    from creature_native import gates
    parent, first, stop = bounds(file)
    plan = design()
    c = base.declaration(parent)
    # The first design binds the compiled action, image roles, split and ranker.
    # The second design fixes the new identities and exact cuts between batches.
    c.update(campaign_id=file[:-5], stride_inputs=population_pin(file),
             stride_segment=dict(plan=PLAN, sha256=PLAN_SHA, parent_panel=parent,
                                 first_slot=first, past_slot=stop, segments=1 if file == ROUTE else PARTS),
             purpose=plan["question"], predecessor=plan["predecessor"],
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             coverage=plan["pilot" if file == ROUTE else "discovery"],
             covered_code_path_risks=plan["risks"], not_covered=plan["excluded"])
    c["production_entrypoints"].append("sdk/discovery/creature_stride_segments.py")
    if file != ROUTE:
        c["capture_reference"] = dict(path="sdk/discovery/" + ROUTE, sha256=base.digest(HERE / ROUTE))
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    c["gate_images"] = base.gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    parent, start, stop = bounds(file)
    # Validate every inherited invariant, including the original design sources.
    base.validate(base.declaration(parent))
    plan = design()
    prior = base.design()
    require(same_bits(c, declaration(file)) and plan["files"] == [ROUTE, *FILES]
            and plan["segments_per_panel"] == PARTS and plan["protocol"]["sha256"] == base.DESIGN_SHA
            and c["stride_inputs"]["cells"] == stop - start, "Segment plan or population changed")
    require(all(same_bits(plan[k], prior[k]) for k in (
                "seed", "pilot_indices", "axes", "controls", "probes", "rule", "joint_rule",
                "tie", "measurement", "body_identity", "core_sha256", "ordinary_core_sha256",
                "prior_core_sha256", "confirmation", "unit", "grid", "pilot")),
            "Stride scoring or hardware contract changed")
    for item in plan["sources"]:
        path = HERE.parent.parent / item["path"]
        require(path.stat().st_size == item["byte_length"] and base.digest(path) == item["sha256"],
                "Segment predecessor changed")


def expand(c):
    validate(c)
    cells, speeds, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=speeds)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"]) * c["naconmax_per_world"]
    return c


def check_projection(c, full, declared):
    from creature_comparison import ready
    from creature_native import gates
    file = c["campaign_id"] + ".json"
    require(file in FILES and declared == HERE / ROUTE and same_bits(c, expanded(file))
            and same_bits(full["contract"], expanded(ROUTE)), "Segment projection contract")
    ready(full, full["source_commit"], full["bindings"], expanded(ROUTE), {n: v for n, _, v in gates(c)})
    require(full["comparison_route_coverage"]["complete"] is True, "Segment pilot coverage")


def coverage(folder, c, audit):
    require(same_bits(c, expanded(ROUTE)), "Segment pilot contract")
    return base.coverage(folder, c, audit)


def join(items):
    """Join signed groups only after all new owners have agreed with their readers."""
    require(len(items) == len(FILES), "Incomplete stride partitions")
    joined = {file: [] for file in base.FILES}
    for item, file in zip(items, FILES, strict=True):
        parent, start, stop = bounds(file)
        rows = item["episodes"]
        require(item["file"] == file and len(joined[parent]) == start and len(rows) == stop - start,
                "Misordered stride partition")
        joined[parent].extend(rows)
    require(all(len(rows) == 252 for rows in joined.values()), "Incomplete stride groups")
    return joined
