"""Rebuild the eight opening programs, release geometry, delivery and load comparison."""

import copy
import json

from check_creature_point_history import D, body_hash, load, require
from creature_braced_readback import check_panel, potential_energy, reconstruct
import creature_rocking_readback as former

PLAN = D / "creature_reversal_pitch_v2.json"
DESIGN = D / "creature_reversal_pitch_design_v2.json"
expected = "96e8fe70d7ea70d36079cc169c03a13b655e365abdba2917adb4739697dd0d5e"
ORDER = ("neutral", "front", "rear", "both", "coupled_front", "coupled_rear", "reverse_front", "reverse_rear")
SUBJECTS = (0, 1, 3, 6)


def source_roles(route):
    require(type(route) is bool)
    originals = {(s["body"], s["sign"]): s for s in former.source_roles(route)
                 if s["timing"] == "counter" and s["start"] == "inverted" and not s["repeat"]}
    roles = []
    for n in range(34 if route else 64):
        body = 2 if route else SUBJECTS[n // 16]
        side = 1 if n % 2 == 0 else -1
        guard = route and n < 2
        slot = (n-2) % 16 if route else n % 16
        arm = "neutral" if guard else ORDER[(slot//2 + (0 if route else n//16)) % 8]
        start = ("upright", "upper")[n] if guard else "reversal_" + arm
        repeat = route and n >= 18
        doc = copy.deepcopy(originals[body, side])
        label = arm + ("_again" if repeat else "")
        declaration = doc["declaration"]
        declaration["cell_id"] = f"rev_{body}_{label}_{'p' if side == 1 else 'n'}_{start}"
        if arm in ("reverse_front", "reverse_rear"):
            target = 900 if arm.endswith("front") else -900
            declaration["profile"]["phases"][0]["pose"] = [target/1000 for _ in range(8)]
        doc.update(timing=arm, start=start, repeat=repeat, decisions=18 if guard else 480)
        roles.append(doc)
    require(body_hash(roles) == load(DESIGN)["input_digests"]["route" if route else "main"])
    return roles


def initial(body, spec, q):
    name = spec["timing"]
    require(spec["start"] == "reversal_" + name and name in ORDER and type(spec["sign"]) is int and spec["sign"] in (-1, 1)
            and spec["declaration"]["cell_id"].startswith("rev_") and spec["decisions"] == 480)
    angles = []
    for group in ("front", "rear"):
        sign = 1 if group == "front" else -1
        if name in ORDER[4:]:
            hip, knee = (1540, 720) if name.endswith(group) else (1200, 0)
        else:
            hip, knee = (1440, 900) if name in (group, "both") else (0, 0)
        angles.extend([sign*hip/1000, sign*knee/1000]*2)
    return potential_energy(body, spec["sign"], q, angles)


def load_reading(path, role):
    reset = load(path / "metadata.json")["initial"]
    body = load(path / "creature.json")["compiled"]
    reading = reconstruct(path, body, reset, initial(body, role, reset))
    # Match the command resolution to the actuator vector on the first solve.
    with (path / "control.jsonl").open("rb") as commands, (path / "solves.jsonl").open("rb") as solves:
        tick, first = json.loads(commands.readline()), json.loads(solves.readline())
    speeds = [c["canonical_velocity_rad_s"] for c in tick["command"]["resolution"]["ordered_commands"]]
    require(tick["outer_step"] == 0 and tick["skill"] == "active" and first["step"] == 1
            and speeds == tick["command"]["native_targets"] == first["ctrl"] and first["before_qpos"] == reset)
    return dict(reading, opening=dict(initial=reset, velocity=speeds))


def grade(root, route, report):
    return check_panel(root, route, report, source_roles(route), expected, ORDER, load_reading,
                       leverage=False, reversal=True)
