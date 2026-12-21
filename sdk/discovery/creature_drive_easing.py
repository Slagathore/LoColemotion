"""Opening shape at catch. Keep the previous drive and both post-release intervals."""

import hashlib
import itertools
import json
from pathlib import Path

from creature_batch import require
from creature_control_points import ANCHORS, BODIES, SEED, SIGNS, STEPS, content_digest
import creature_control_points as original
import creature_drive_delay as timing
import creature_drive_release as paired
import creature_drive_stagger as previous
import creature_drive_support as support

HERE = Path(__file__).resolve().parent
DESIGN = HERE / "creature_drive_easing_design_v1.json"
PLAN = HERE / "creature_drive_easing_v1.json"
DESIGN_SHA = "01f5ca57af6b18da0f375104b3216d6b0ef17e6962df8da1c13fed9177616774"
ARMS = ("immediate", "hip_ease", "knee_ease", "dual_ease")
EDGES = tuple(itertools.combinations(ARMS, 2))
WINDOW = 60
RAMP = 12


def design():
    raw = DESIGN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DESIGN_SHA, "Drive easing design changed")
    doc = json.loads(raw)
    for entry in doc["antecedents"]:
        path = HERE.parent.parent / entry["path"]
        require(path.stat().st_size == entry["byte_length"]
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
                "Unverified easing precursor")
    require(doc["arms"] == list(ARMS) and doc["programs"] == timing.panel()
            and doc["controls"] == list(ANCHORS) and doc["signs"] == list(SIGNS)
            and doc["bodies"] == list(BODIES) and doc["route_seed"] == SEED
            and doc["hold_samples"] == WINDOW == doc["ramp_decisions"] * 5
            and doc["steps"] == STEPS and (doc["route_worlds"], doc["main_worlds"]) == (17, 104),
            "Wrong opening panel")
    return doc


def axes(arm, side):
    require(arm in ARMS, "Unknown joint combination")
    bank, _ = support.banks(side)
    bits = ARMS.index(arm)
    return frozenset(k for k in bank if bits & (1 << (k % 2)))


def transform(row):
    d = row["declaration"]
    require(d["cell_id"].startswith("stagger_"), "Expected staggered precursor")
    d["cell_id"] = "easing_" + d["cell_id"][8:]
    prior = row["timing"]
    if prior == "anchor":
        return row
    arm = ARMS[previous.ARMS.index(prior)]
    d["cell_id"] = d["cell_id"].replace("_" + prior + "_", "_" + arm + "_", 1)
    profile = d["profile"]
    catch = profile["phases"][2]
    require(catch["limb_delay_steps"] == previous.delay(prior, row["sign"])
            and "quadratic_catch_axes" not in catch, "Wrong catch precursor")
    catch["limb_delay_steps"] = [0] * 4
    active = sorted(axes(arm, row["sign"]))
    if active:
        catch["quadratic_catch_axes"] = active
    require(original.righting.profile(profile) == profile, "Wrong joint selection")
    key = content_digest([row["points"], "quadratic_catch_v1", RAMP, sorted(axes(arm, 1))])
    return dict(row, program=key, timing=arm)


def schedule(route):
    require(type(route) is bool, "Unknown opening role")
    expected = design()["input_digests"]["route" if route else "main"]
    rows = [transform(r) for r in previous.schedule(route)]
    require(content_digest(rows) == expected, "Changed easing assignments")
    return rows


validate_report = timing.validate_report


def execute(route, run):
    rows = schedule(route)
    reports = [run(row) for row in rows]
    validate_report(rows, reports)
    return dict(reports=reports, route=route, design_sha256=DESIGN_SHA)


def requested(path, spec):
    windup, drive, catch = spec["declaration"]["profile"]["phases"][:3]
    bank, _ = support.banks(spec["sign"])
    active = axes(spec["timing"], spec["sign"])
    require({k for k in range(8) if windup["pose"][k] == drive["pose"][k]} == bank
            and all(drive["pose"][k] != catch["pose"][k] for k in bank)
            and catch.get("quadratic_catch_axes") == (sorted(active) or None)
            and ("quadratic_catch_axes" in catch) == bool(active), "Changed opening axes")

    def shape(n, target, phase):
        require(phase["state_after"]["elapsed"] == n
                and phase["state_after"]["held_pose"] == drive["pose"], "Wrong catch clock")
        if n < RAMP:
            for k in active:
                start = drive["pose"][k]
                target[k] = start + (target[k] - start) * n**2 / RAMP**2
        require(content_digest(phase["normalized_targets"]) == content_digest(target), "Easing bits")

    return support.requested(path, dict(spec, timing="keep_assigned"), catch_delay=(), catch_curve=shape)


def delivered(phase, peer, first, changed, ticks, allowed, common):
    if not previous.delivered(phase, peer, first, changed, ticks, allowed, common):
        return False
    return first["command"] == phase["catch"] and sorted(allowed) == changed


def history(paths, inputs, direction):
    return paired.compare_history(paths, inputs, direction, ARMS, requested, axes, delivered, stagger=True)


def contrasts(specs, root):
    return paired.contrasts(specs, root, arms=ARMS, compare=history)


def validate_contrast(c, index, side):
    paired.validate_contrast(c, index, side, arms=ARMS, delayed_axes=axes, validate_delivery=delivered)
    previous.validate_windows(c, side)


def outcome(worker, clocks):
    result = support.reduce_panel(worker, clocks, schedule(False), design()["programs"], DESIGN_SHA, ARMS,
                                  validate_contrast, through=True, stagger=True)
    result["hip_specific"] = result.pop("front_specific")
    result["knee_specific"] = result.pop("rear_specific")
    return result


def coverage(rows, details, clocks, pairs):
    return support.pilot_coverage(rows, details, clocks, pairs, validate_contrast)
