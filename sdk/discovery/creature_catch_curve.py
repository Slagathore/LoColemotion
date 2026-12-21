"""Joint-specific opening after the unmodified sequence has chosen a phase."""

import copy

from creature_batch import require
import creature_righting_sequence as sequence

AXES = "quadratic_catch_axes"


def enabled(candidate):
    phases = candidate.get("phases")
    return (type(phases) is list and len(phases) > 2 and type(phases[2]) is dict
            and AXES in phases[2])


def profile(value):
    # The actuator probe pins the original sequence implementation. Let it
    # validate every field except the one owned by this successor.
    plain = copy.deepcopy(value)
    mask = plain["phases"][2].pop(AXES)
    checked = sequence.profile(plain)
    checked["phases"][2][AXES] = mask
    _check_catch(checked["axis_body"], checked["phases"])
    return checked


def _check_catch(axis, phases):
    """Admit easing only on both assigned limbs from the tested drive."""
    require([p["id"] for p in phases] == ["windup", "drive", "catch", "withdraw", "neutral"]
            and list(axis) in ([-1., 0., 0.], [1., 0., 0.]), "Catch phase or direction")
    windup, drive, catch = phases[:3]
    side = 0 if axis[0] == -1. else 2
    hips, knees = [side, side + 4], [side + 1, side + 5]
    assigned = sorted(hips + knees)
    mask = catch["quadratic_catch_axes"]
    require(type(mask) is list and all(type(i) is int for i in mask)
            and mask in (hips, knees, assigned), "Catch axes")
    require(catch["minimum_hold_steps"] >= 24
            and all(p["limb_delay_steps"] == [0]*4 for p in (windup, catch, *phases[3:]))
            and drive["limb_delay_steps"] == [12 if i in hips else 0 for i in range(0, 8, 2)]
            and [i for i in range(8) if windup["pose"][i] == drive["pose"][i]] == assigned
            and all(drive["pose"][i] != catch["pose"][i] for i in assigned), "Catch drive or clock")


def behavior_key(candidate):
    return sequence.behavior_key(candidate) + ("quadratic_catch_v1", 12, tuple(candidate["phases"][2][AXES]))


def apply(candidate, decision):
    # The original controller advances the clock after resolving the phase.
    # Its first catch command has elapsed == 1. The endpoint, advance tests,
    # upright reset and all unassigned targets belong to the original law.
    after = decision["state_after"]
    if after["phase"] != 2:
        return
    j = after["elapsed"]
    require(decision["phase_id"] == "catch" and type(j) is int and j >= 1, "Catch command clock")
    if j < 12:
        target = decision["normalized_targets"]
        for i in candidate["phases"][2][AXES]:
            start = after["held_pose"][i]
            target[i] = start + (target[i] - start) * (j * j) / 144
