"""Compare an opposite-side counterstroke and two end strokes before the same lateral drive."""

import collections
import copy
import hashlib
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_compressed_gather as prior
import creature_rocking_evidence as evidence

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_rocking_drive_design_v1.json"
DESIGN_SHA = "c0b55ae36311355d250d78db55190618aa5ef2448237e4194724f091646fe666"
PLAN = HERE / "creature_rocking_drive_v1.json"
FRACTION = .825
ARMS = ("counter", "fore", "hind")
validate_report = prior.validate_report


def design():
    require(hashlib.sha256(DESIGN.read_bytes()).hexdigest() == DESIGN_SHA, "Rocking drive design changed")
    spec = json.loads(DESIGN.read_bytes())
    for entry in spec["antecedents"]:
        path = HERE.parent.parent / entry["path"]
        require(path.stat().st_size == entry["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], "Rocking drive basis")
    require(spec["programs"] == prior.design()["programs"] and spec["fraction"] == FRACTION
            and spec["arms"] == list(ARMS) and spec["bodies"] == list(BODIES) and spec["seed"] == SEED
            and spec["signs"] == list(SIGNS) and spec["anchors"] == list(ANCHORS) and spec["pilot_body"] == 2
            and spec["route_worlds"] == 41 and spec["main_worlds"] == 128
            and spec["clock"] == [120, 144, 216, 276, 336, 360, 480], "Rocking drive roles")
    return spec


def phases(sign, arm):
    require(arm in ARMS and type(sign) is int and sign in SIGNS, "Rocking program")
    stages = prior.phases(sign, "push")
    drive = dict(stages[1], id="drive", minimum_hold_steps=71, maximum_hold_steps=72)
    # Change the loaded pair for one pulse while preserving hinge polarity.
    mask = {"counter": [0., 0., .9, .9] if sign == 1 else [.9, .9, 0., 0.],
            "fore": [.9]*4, "hind": [0.]*4}[arm]
    rear = [0.]*4 if arm == "fore" else [.9]*4 if arm == "hind" else mask
    pulse = dict(stages[1], pose=mask + [-v for v in rear], minimum_hold_steps=23, maximum_hold_steps=24)
    return [stages[0], pulse, drive, *stages[2:]]


def labels(route):
    require(type(route) is bool, "Unregistered rocking role")
    controls = prior.schedule(route)
    # Keep all original assignments in their original order under the new owner.
    yield from controls
    for i, body in enumerate((2,) if route else BODIES):
        seeds = {q["sign"]: q for q in controls if q["body"] == body and q["timing"] == "push"
                 and q["start"] == "inverted" and not q["repeat"]}
        require(set(seeds) == set(SIGNS), "Missing matched base")

        def fresh(name, side, start="inverted", repeat=False):
            row = copy.deepcopy(seeds[side])
            d = row["declaration"]
            suffix = "_again" if repeat else ""
            tag = "p" if side == 1 else "n"
            d["cell_id"] = f"rocking_{body}_{name}{suffix}_{tag}_{start}"
            d["profile"]["phases"] = phases(side, name)
            require(original.righting.profile(d["profile"]) == d["profile"], "Illegal compressed profile")
            return dict(row, timing=name, start=start, decisions=STEPS if start == "inverted" else 18,
                        repeat=repeat, program=content_digest(phases(1, name)))

        if route:
            yield fresh("fore", 1, "upright")
            yield fresh("fore", -1, "upper")
        cut = i % len(ARMS)
        for arm in ARMS[cut:] + ARMS[:cut]:
            for s in SIGNS:
                yield fresh(arm, s)
        if route:
            for a in ARMS:
                for s in SIGNS:
                    yield fresh(a, s, repeat=True)


def schedule(route):
    rows = list(labels(route))
    size, commands = (41, 14598) if route else (128, 61440)
    require(len(rows) == len({v["declaration"]["cell_id"] for v in rows}) == size
            and sum(v["decisions"] for v in rows) == commands
            and content_digest(rows) == design()["input_digests"]["route" if route else "main"],
            "Rocking drive assignment drift")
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
        if arm in evidence.ORDER and not spec["repeat"] and spec["start"] == "inverted":
            block = bank[spec["body"], spec["sign"]]
            require(arm not in block, "Duplicate signed arm")
            block[arm] = root / spec["declaration"]["cell_id"]
    return [evidence.observe(b, s, locations) for (b, s), locations in sorted(bank.items())]


def coverage(rows, details, clocks, pairs):
    return evidence.coverage(rows, details, clocks, pairs, schedule(True))


def outcome(worker, clocks):
    return evidence.reduce(worker, clocks, schedule(False), DESIGN_SHA)
