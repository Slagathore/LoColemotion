"""Test an active supporting stroke after a shallower symmetric gather."""

import collections
import copy
import hashlib
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_inverted_gather as prior
import creature_compressed_evidence as evidence

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_compressed_gather_design_v1.json"
DESIGN_SHA = "a6b3cc3de3b350db82291d6d80c28574338cfcb8b1e5b62d8013ad483e867377"
PLAN = HERE / "creature_compressed_gather_v1.json"
FRACTION = .825
ARMS = ("lift", "return", "push")
validate_report = prior.validate_report


def design():
    require(hashlib.sha256(DESIGN.read_bytes()).hexdigest() == DESIGN_SHA, "Compressed gather design changed")
    spec = json.loads(DESIGN.read_bytes())
    for entry in spec["antecedents"]:
        path = HERE.parent.parent / entry["path"]
        require(path.stat().st_size == entry["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], "Compressed gather basis")
    require(spec["programs"] == prior.design()["programs"] and spec["fraction"] == FRACTION
            and spec["arms"] == list(ARMS) and spec["bodies"] == list(BODIES) and spec["seed"] == SEED
            and spec["signs"] == list(SIGNS) and spec["anchors"] == list(ANCHORS) and spec["pilot_body"] == 2
            and spec["route_worlds"] == 27 and spec["main_worlds"] == 104
            and spec["clock"] == [120, 216, 276, 336, 360, 480], "Compressed gather roles")
    return spec


def phases(sign, arm):
    require(arm in ARMS, "Unknown supporting stroke")
    stages = prior.phases(sign, "transfer")
    stages[0]["pose"] = prior.pose(sign, FRACTION, FRACTION)
    # The same phase clock and public guards apply to all three paths.
    carried = FRACTION if arm == "return" else .9
    other = .9 if arm == "lift" else 0.
    stages[1]["pose"] = prior.pose(sign, carried, other)
    return stages


def labels(route):
    require(type(route) is bool, "Unregistered compression role")
    controls = prior.schedule(route)
    # Keep all original assignments in their original order under the new owner.
    yield from controls
    for i, body in enumerate((2,) if route else BODIES):
        seeds = {q["sign"]: q for q in controls if q["body"] == body and q["timing"] == "transfer"
                 and q["start"] == "inverted" and not q["repeat"]}
        require(set(seeds) == set(SIGNS), "Missing matched base")

        def fresh(name, side, start="inverted", repeat=False):
            row = copy.deepcopy(seeds[side])
            d = row["declaration"]
            suffix = "_again" if repeat else ""
            tag = "p" if side == 1 else "n"
            d["cell_id"] = f"compressed_{body}_{name}{suffix}_{tag}_{start}"
            d["profile"]["phases"] = phases(side, name)
            require(original.righting.profile(d["profile"]) == d["profile"], "Illegal compressed profile")
            return dict(row, timing=name, start=start, decisions=STEPS if start == "inverted" else 18,
                        repeat=repeat, program=content_digest(phases(1, name)))

        if route:
            yield fresh("push", 1, "upright")
            yield fresh("push", -1, "upper")
        cut = i % len(ARMS)
        for arm in ARMS[cut:] + ARMS[:cut]:
            for s in SIGNS:
                yield fresh(arm, s)
        if route:
            for s in SIGNS:
                yield fresh("push", s, repeat=True)


def schedule(route):
    rows = list(labels(route))
    size, commands = (27, 8802) if route else (104, 49920)
    require(len(rows) == len({v["declaration"]["cell_id"] for v in rows}) == size
            and sum(v["decisions"] for v in rows) == commands
            and content_digest(rows) == design()["input_digests"]["route" if route else "main"],
            "Compressed gather assignment drift")
    return rows


def execute(route, run):
    specs = schedule(route)
    rows = [run(spec) for spec in specs]
    validate_report(specs, rows)
    return dict(reports=rows, route=route, design_sha256=DESIGN_SHA)


def contrasts(specs, root):
    bank = collections.defaultdict(dict)
    for spec in specs:
        arm = spec["timing"]
        if arm in prior.ARMS + ARMS and not spec["repeat"] and spec["start"] == "inverted":
            block = bank[spec["body"], spec["sign"]]
            require(arm not in block, "Duplicate signed arm")
            block[arm] = root / spec["declaration"]["cell_id"]
    return [evidence.observe(b, s, locations) for (b, s), locations in sorted(bank.items())]


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True))


def outcome(worker, clocks):
    return evidence.reduce(worker, clocks, schedule(False), DESIGN_SHA)
