"""Rebuild the two halves and the mirrored opening from the original controls."""

import itertools
from functools import lru_cache

from creature_batch import require
from creature_cpu_impact_readback import check_placement, roles
from check_creature_end_pitch import check_reset, separation
from check_creature_tuck_motion import cases, policy, strict


@lru_cache(maxsize=1)
def originals():
    left, = [item for item in roles(False)
             if (item["body"],item["tilt"],item["limb"],item["arm"],item["repeat"]) == (1,1,2,"tuck",False)]
    fixed = {p:dict(row,pitch_degrees=80)for p,row in enumerate([*cases(),left],4)}
    require(fixed[8]["binding"] == fixed[7]["binding"] and fixed[8]["sign"] == -fixed[7]["sign"] == 1,
            "Unmatched reflected body")
    return fixed


def reset_evidence(body, case, q, v):
    if case["limb"] != 2:
        return check_reset(body, case, q, v)
    require(strict(case, originals()[8]), "Wrong mirror origin")
    tree, levels = check_placement(body, case, q, v, 4, 5)
    require(all(d > levels[5]+1.e-8 for j,d in enumerate(levels) if j != 5), "Mirror is ambiguous")
    return dict(geometry=6, clearance=float(levels[5]+q[2]), gap=separation(tree,q[7:]))


def expected(role):
    turns = {"route":[0], "first":[0,1], "second":[2,3]}
    require(role in turns, "Unknown declared group")
    rows = []
    controls = [None, 141, 135, 222]
    test = [1131, 3001, 1131, 3002]
    for t in turns[role]:
        for p in ([4,5,6,7,8] if t in (0,2) else [8,7,6,5,4]):
            offset = (t+min(p,7)) % 4
            halves = [controls,test] if offset in (0,2) else [test,controls]
            group = []
            for arm in halves:
                group.extend(arm[-offset:]+arm[:-offset])
            for k, code in enumerate(group):
                rows.append((p,8*t+k,code))
    return rows


def stroke(p, code):
    case = originals()[p]
    candidate = code in (1131,3001,3002)
    first = 135 if candidate else code
    if p != 8 or first is None:
        actor = policy(case,first).copy()
    else:
        same, other, diagonal, bend, cycle = list(itertools.product((-1,0,1),(-1,0,1),(-1,0,1),range(3),(18,24,120)))[first]
        a, b = [], []
        for leg, factor in enumerate((same,diagonal,1,other)):
            value = ((-.9 if leg < 2 else .9)*factor if factor else 0.)
            a.extend([value,.9 if leg != 2 and (bend == 2 or (bend == 1 and leg % 2)) else 0.])
            b.extend([.55 if leg == 2 else (-value if value else 0.),0.])
        actor = dict(id=f"stroke_2_{first:03d}",mode="rock",pose_a=a,pose_b=b,half_period_steps=cycle,
                     position_gain_s_inv=12.,maximum_speed_rad_s=3.5,maximum_slew_rad_s_per_step=.2)
    if candidate:
        actor["id"] = ("land" if code == 1131 else "catch")+f"_{p}_{code}"
    return actor


def crosscheck(c, bindings):
    which = c["tuck_role"]
    rows = expected(which)
    require(len(rows) == (40 if which == "route" else 80), "Missing catch batch")
    for i, ((p,k,code),decl,bound) in enumerate(zip(rows,c["cells"],bindings,strict=True)):
        case = originals()[p]
        actor = stroke(p,code)
        key = f"catch_{which}_{p}_{k:03d}"
        item = dict(role=which, pose=p, slot=k, code=code, cell_id=key,
                    descriptor=case["declaration"]["descriptor"], motor_effectiveness=[1]*8, profile=actor)
        require(strict(decl,item) and strict(bound,dict(case["binding"],cell_id=key,candidate_id=actor["id"]))
                and k%4 == i%4, "Different catch order, body or opening")
