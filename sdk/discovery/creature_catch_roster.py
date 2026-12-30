"""Prepared placements with one additional reflected exact-side case."""

from copy import deepcopy
from functools import lru_cache

from creature_batch import require
from creature_cpu_impact import placed
from creature_cpu_trials import IMPACT
from creature_end_pitch import reset as original_reset
from creature_pitch_landing import BASE
from creature_tuck_motion import prepared, program, same


POSES = (4, 5, 6, 7, 8)
ROLES = ("route", "first", "second")
CANDIDATES = (1131, 3001, 3002)
TURNS = {"route":(0,), "first":(0,1), "second":(2,3)}
REVERSE = (2, 3, 0, 1, 6, 7, 4, 5)


@lru_cache(maxsize=1)
def origins():
    cases = [dict(s, pitch_degrees=80) for s in prepared()]
    mirror, = (v for v in IMPACT.schedule(False)
               if v["declaration"]["cell_id"] == "cpu_impact_1_1_2_1")
    require(mirror["binding"] == cases[3]["binding"] and mirror["limb"] == 2
            and mirror["tilt"] == 1 and mirror["sign"] == 1 and mirror["end"] == -1
            and mirror["index"] == 1 and mirror["repeat"] is False and mirror["arm"] == "tuck",
            "Unexpected left rear placement")
    return tuple([*cases, dict(mirror, pitch_degrees=80)])


def placement(pose):
    require(type(pose) is int and pose in POSES, "Unexpected catch pose")
    return deepcopy(origins()[pose-4])


def starting_state(creature, case):
    if case["limb"] != 2:
        require(case in origins()[:4], "Crossed original pose")
        return original_reset(creature, case)
    require(same(case, origins()[-1]), "Unregistered mirrored placement")
    return placed(creature, case, 80)


def anchor(role):
    from creature_tuck_outcomes import ANCHORS
    if role["limb"] == 2:
        require(same(role, origins()[-1]), "Mirrored anchor outside the registered pose")
        x, y, z = ANCHORS[1]
        return x, -y, z
    return ANCHORS[role["body"]]


def assignments(role):
    require(role in ROLES, "Unknown catch group")
    answer = []
    # Both roll directions have identical local slot, half and turn.
    for turn in TURNS[role]:
        for p in POSES if turn % 2 == 0 else reversed(POSES):
            k = 7 if p == 8 else p
            for half in range(2):
                for local in range(4):
                    column = (local - turn - k) % 4
                    # Compare each sign against two fresh copies of 1131
                    # in the same four-world batch. The other half is
                    # the complete historical control set.
                    active = (turn + k + half) % 2 == 1
                    code = (1131, 3001, 1131, 3002)[column] if active else BASE[column]
                    answer.append((p, 8*turn + 4*half + local, code))
    return answer


def declared(role, pose, slot, code):
    case = placement(pose)
    require(code is None or type(code) is int and code in BASE+CANDIDATES, "Unknown catch treatment")
    opening = 135 if code in CANDIDATES else code
    limb = case["limb"]
    controller = program(opening, 3 if limb == 2 else limb)
    if limb == 2 and opening is not None:
        for field in ("pose_a","pose_b"):
            controller[field] = [controller[field][i] for i in REVERSE]
        controller["id"] = f"stroke_2_{opening:03d}"
    if code in CANDIDATES:
        controller["id"] = f"land_{pose}_1131" if code == 1131 else f"catch_{pose}_{code}"
    return dict(cell_id=f"catch_{role}_{pose}_{slot:03d}", role=role, pose=pose, slot=slot, code=code,
                descriptor=deepcopy(case["declaration"]["descriptor"]), motor_effectiveness=[1]*8, profile=controller)


@lru_cache(maxsize=3)
def orders(role):
    return {(p,s):declared(role,p,s,k)for p,s,k in assignments(role)}


def checked(cell):
    p, s, role = cell["pose"], cell["slot"], cell["role"]
    require(type(p) is type(s) is int and role in ROLES and (p,s) in orders(role)
            and same(cell, orders(role)[p,s]), "Different catch movement or order")
    return placement(p)
