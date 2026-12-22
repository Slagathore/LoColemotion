"""A preventive whole-body stroke at the public velocity-correction boundary."""

import itertools

from audit_gpu_batch_execution import same_bits
from creature_batch import require
import creature_gait_action as wave
import creature_support_feedback as shared


PROVIDER = "creature_preventive_stroke"
VERSION = "untrained_stroke_v1"
KIND = "bounded_limb_stroke_v1"
PATTERNS = {
    "fore": (1, 1, -1, -1),
    "side": (1, -1, 1, -1),
    "diagonal": (1, -1, -1, 1),
}
FIELDS = ("hips", "hip_sign", "knees", "knee_sign", "reverse", "boundary")
AXES = (tuple(PATTERNS), (-1, 1), tuple(PATTERNS), (-1, 1), ("hips", "knees", "both"), (24, 54))
FACTORS = tuple(itertools.product(*AXES))


def profile(index):
    require(type(index) is int and 0 <= index < len(FACTORS), "Stroke index")
    return dict(id=f"stroke_{index:03d}", factor=0, ordered_coefficients=[0.] * 8,
                index=index, stroke=dict(zip(FIELDS, FACTORS[index], strict=True)))


def verify(value):
    require(type(value) is dict and same_bits(value, profile(value.get("index"))), "Stroke profile binding")
    return value["stroke"]


def request(tick, settings):
    """Keep the host clock running. Only the requested correction changes at a boundary."""
    require(type(tick) is int and tick >= 0, "Stroke clock")
    require(type(settings) is dict and set(settings) == set(FIELDS)
            and all(type(settings[k]) is type(axis[0]) and settings[k] in axis
                    for k, axis in zip(FIELDS, AXES, strict=True)), "Stroke fields")
    reverse = settings["reverse"] if tick % 90 >= settings["boundary"] else None
    hips = PATTERNS[settings["hips"]]
    knees = PATTERNS[settings["knees"]]
    hip = settings["hip_sign"] * (-.25 if reverse in ("hips", "both") else .25)
    knee = settings["knee_sign"] * (-.25 if reverse in ("knees", "both") else .25)
    return [v for a, b in zip(hips, knees, strict=True) for v in (a * hip, b * knee)]


def request_offsets(descriptor, state, settings):
    tick, *_ = shared.public_inputs(descriptor, state)
    return request(tick, settings)


def propose(core, packet, value):
    return shared.checked_response(core, packet, value, verify(value), request_offsets, KIND, PROVIDER, VERSION,
                                   "untrained development stroke within declared command scope")


class Cell(shared.Cell):
    FIELD, KIND, PROVIDER, VERSION = "stroke", KIND, PROVIDER, VERSION
    check_profile = staticmethod(verify)
    respond = staticmethod(propose)


class Batch(wave.base.CreatureBatch):
    Controller = Cell


def window(settings, tick):
    # Cover arrival at both boundaries without counting the second reversal.
    if tick < settings["boundary"]:
        return "opening"
    if tick < 90:
        return "reversal"
    if tick < 90 + settings["boundary"]:
        return "return"
    return None


def delivered(settings, tick, commands, offered, targets):
    """Find changed native words in the requested direction, despite slew and clipping."""
    from gpu_quadruped_model import f32

    stage = window(settings, tick)
    if stage is None:
        return set()
    changed = set()
    for k, (cmd, delta, target) in enumerate(zip(commands, offered, targets, strict=True)):
        joint = "knees" if k % 2 else "hips"
        if settings["reverse"] not in ("both", joint):
            continue
        if delta * (f32(target) - f32(cmd["baseline_canonical_target_velocity_rad_s"])) > 0:
            changed.add((stage, joint))
    return changed


def coverage(settings, hits):
    joints = ("hips", "knees") if settings["reverse"] == "both" else (settings["reverse"],)
    expected = {(stage, name) for stage in ("opening", "reversal", "return") for name in joints}
    require(hits == expected, "Missing signed stroke delivery")
    return sorted([list(q) for q in hits])
