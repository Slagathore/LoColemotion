"""Screen all 108 opening 7 strides at two predeclared saved Rapier inputs."""

import math

from creature_batch import bridge
from creature_lean_return_inputs import policy
from creature_stride_repeat_action import Cell
import creature_stride_action as grid
from creature_bearing_inputs import (GRID, LIMIT, CLOCKS, SCOPE, DENIED, IMAGE, bearing, checked,
                                     inputs, read_panel, replay, velocity)
from creature_frozen_input import canonical, require, sha


class Probe(Cell):
    # The three-arm repetition schedule still owns its own allowlist. This
    # archive-only question uses the full opening 7 grid at the saved tick.
    select_command = staticmethod(grid.program)


def response(core, entry, index):
    actor = Probe(core, policy(entry["packet"]), seed=1062259)
    try:
        require(actor.opening == 7 and actor.variant == 187, "Wrong matched reference")
        actor.variant = index
        actor.probes = (entry["tick"],)
        trial, path = replay(actor, entry["ref"]["command"]["stride_prior"], entry, core)
        family = grid.program(7, index, entry["tick"])[0]
        return checked(entry, index, family, trial, path)
    finally:
        actor.close()


def coefficient(q, center, axis, pos, anchor):
    x, y, z, w = q
    hx, hz = 2*(x*y-z*w), 2*(y*z+x*w)
    dx, dz = pos[0]-center[0], pos[2]-center[2]
    vertical = axis[2]*(pos[0]-anchor[0])-axis[0]*(pos[2]-anchor[2])
    return [-vertical*(hx*dx+hz*dz), -vertical*(hx*dz-hz*dx)]


def evaluate(action, reference, terms):
    differences = [velocity(a)-velocity(b) for a,b in zip(action["words"], reference, strict=True)]
    changed = [k for k,x in enumerate(differences) if x != 0.]
    right, transverse = [math.fsum(v*t[j] for t,v in zip(terms,differences,strict=True)) for j in (0,1)]
    return dict(changed=changed, right=right, transverse=transverse)


def criteria(row, switched, active):
    right = row["right"]
    improvement = right-max(0., switched["right"])
    reduction = abs(switched["transverse"])-abs(row["transverse"])
    ready = bool(active) and bool(row["changed"])
    return dict(stronger=ready and improvement > LIMIT and reduction >= -LIMIT,
                quieter=ready and right > LIMIT and reduction > LIMIT,
                improvement=improvement, reduction=reduction)


def screen(core, entry):
    original = entry["ref"]["command"]
    active, terms = bearing(original["request"]["state"], original["kinematics"], coefficient)
    old = entry["old"]
    require(active == old["bearing"] and len(terms) == 8 and max(
        abs(a[0]-b) for a,b in zip(terms,old["coefficients"],strict=True)) <= 1e-12,
        "Original righting direction changed")
    ref = entry["ref"]["reply"]["words"]
    control = response(core, entry, None)
    baseline = evaluate(control, ref, terms)
    require(abs(baseline["right"]-old["switch"]) <= 1e-12 and control["words"] == old["changed"],
            "Lost measured return")
    profiles = []
    for index in GRID:
        trial = response(core, entry, index)
        grade = evaluate(trial, ref, terms)
        profiles.append(dict(**trial, **grade, **criteria(grade, baseline, active)))
    return dict(tick=entry["tick"], input_sha256=entry["stamp"], bearing=active, terms=terms, reference=ref,
                switched=dict(**control,**baseline), grid=profiles)


def rank(panel):
    require(len(panel) == 8, "Need every repetition")
    require(all([v["index"] for v in item["grid"]] == list(GRID) for item in panel), "Grid mismatch")
    results = []
    for index, rows in zip(GRID, zip(*(p["grid"] for p in panel), strict=True), strict=True):
        result = dict(index=index, changed=sum(bool(r["changed"]) for r in rows),
                      stronger=sum(r["stronger"] for r in rows), quieter=sum(r["quieter"] for r in rows))
        result.update({k: round(min(r[k] for r in rows),12) for k in ("right","improvement","reduction")})
        results.append(result)
    primary, secondary = ([r["index"] for r in sorted(results, key=lambda a: (-a[k],-a[m],a["index"]))
                           if r[label] == 8] for k,m,label in (("improvement","reduction","stronger"),
                                                              ("reduction","right","quieter")))
    return dict(stronger=primary, quieter=secondary, outcomes=results)


def primary(archive):
    source, pairs, previous, image = read_panel(archive)
    core = bridge.LocomotionCore(image)
    cells = {}
    for name, match in sorted(pairs.items()):
        values = inputs(source, name, match, previous[name])
        cells[name] = {label:screen(core, values[label]) for label in CLOCKS}
    grades = {clock: rank([v[clock] for v in cells.values()]) for clock in CLOCKS}
    leads = list(dict.fromkeys(i for k in ("stronger", "quieter") for i in grades["warning"][k][:1]))
    require(sha(image.read_bytes()) == IMAGE and 187 not in leads, "Invalid selection")
    return dict(ok=True, ledger_scope=SCOPE, evaluated=1744, measured=cells, measured_sha256=sha(canonical(cells)),
                decision=dict(assessments=grades, nominated=leads, physical_effect=False),
                world_build_count=0, solver_steps=0, **{k: False for k in DENIED})
