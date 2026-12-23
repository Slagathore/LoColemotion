"""Check six independently reconstructed reset poses and both signed leverage comparisons."""

import copy

from check_creature_point_history import D, body_hash, load, require
from creature_braced_readback import check_panel, potential_energy, reconstruct
import creature_rocking_readback as former

PLAN = D / "creature_leverage_pitch_v1.json"
DESIGN = D / "creature_leverage_pitch_design_v1.json"
expected = "95aa9f8f714d7988e0bbd392144a075ef827166d43b63a7042ec67a8c4d51c8f"
ORDER = ("neutral", "front", "rear", "both", "coupled_front", "coupled_rear")
SUBJECTS = (0, 1, 3, 6)


def source_roles(route):
    require(type(route) is bool)
    originals = {(s["body"], s["sign"]): s for s in former.source_roles(route)
                 if s["timing"] == "counter" and s["start"] == "inverted" and not s["repeat"]}
    roles = []
    for n in range(26 if route else 48):
        body = 2 if route else SUBJECTS[n // 12]
        side = 1 if n % 2 == 0 else -1
        guard = route and n < 2
        slot = (n-2) % 12 if route else n % 12
        arm = "neutral" if guard else ORDER[(slot//2 + (0 if route else n//12)) % 6]
        start = ("upright", "upper")[n] if guard else "leverage_" + arm
        repeat = route and n >= 14
        doc = copy.deepcopy(originals[body, side])
        label = arm + ("_again" if repeat else "")
        name = f"lever_{body}_{label}_{'p' if side == 1 else 'n'}_{start}"
        doc["declaration"]["cell_id"] = name
        doc.update(timing=arm, start=start, repeat=repeat, decisions=18 if guard else 480)
        roles.append(doc)
    require(body_hash(roles) == load(DESIGN)["input_digests"]["route" if route else "main"])
    return roles


def initial(body, spec, q):
    """Check the original five millimetres using all box and capsule supports."""
    name = spec["timing"]
    require(spec["start"] == "leverage_" + name and name in ORDER and type(spec["sign"]) is int and spec["sign"] in (-1, 1)
            and spec["declaration"]["cell_id"].startswith("lever_") and spec["decisions"] == 480)
    # Read in limb order, independently of the reset implementation.
    angles = []
    for group in ("front", "rear"):
        sign = 1 if group == "front" else -1
        if name.startswith("coupled_"):
            hip, knee = (1540, 720) if name.endswith(group) else (1200, 0)
        else:
            hip, knee = (1440, 900) if name in (group, "both") else (0, 0)
        angles.extend([sign*hip/1000, sign*knee/1000]*2)
    return potential_energy(body, spec["sign"], q, angles)


def load_reading(path, role):
    reset = load(path / "metadata.json")["initial"]
    body = load(path / "creature.json")["compiled"]
    return reconstruct(path, body, reset, initial(body, role, reset))


def grade(root, route, report):
    return check_panel(root, route, report, source_roles(route), expected, ORDER, load_reading, leverage=True)
