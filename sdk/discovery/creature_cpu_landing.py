"""One CPU transfer of the three confirmed placements on ordinary walking bodies."""

from creature_batch import require
from creature_end_pitch import reset as place
from creature_point_permit import identity
import creature_landing_repeat as repeat
import creature_pitch_landing as grid
from creature_tuck_motion import prepared, same


ARMS = grid.BASE + repeat.SELECTED
SEED = 1062571
TICKS = 264
POSES = (4, 5, 6, 7)


def case(pose):
    require(type(pose) is int and pose in POSES, "Unregistered landing pose")
    return dict(prepared()[pose - 4], pitch_degrees=80)


def order(route):
    """Reverse the arm order on adjacent poses and again on the second copy."""
    require(type(route) is bool, "Unknown transfer role")
    for copy in range(1 if route else 2):
        for p in ((4, 7) if route else POSES[::-1] if copy else POSES):
            reverse = bool(p % 2) ^ bool(copy)
            for k in (range(6, -1, -1) if reverse else range(7)):
                yield p, k, copy
            if route:
                yield p, 0, 1


def declare(route, p, index, copy):
    require(type(route) is bool and type(index) is type(copy) is int and copy in (0, 1)
            and 0 <= index < len(ARMS) and (not route or (p in (4, 7) and not (copy and index))),
            "Invalid member of a prepared transfer")
    setup = case(p)
    role = "route" if route else "main"
    slot = copy * 7 + index
    cell = grid.declaration_for(role, p, slot, ARMS[index])
    cell["cell_id"] = f"cpu_landing_{role}_{p}_{slot:02d}"
    return dict(trial="landing", pose=p, index=index, repeat=bool(copy), body=setup["body"],
                tilt=setup["tilt"], limb=setup["limb"], sign=setup["sign"], code=ARMS[index],
                arm="brake" if not index else str(ARMS[index]), decisions=TICKS,
                binding=setup["binding"], declaration=cell)


def checked(cell):
    require(type(cell) is dict and cell["role"] in ("route", "main") and type(cell["slot"]) is int,
            "Changed placement role")
    copy, index = divmod(cell["slot"], 7)
    expected = declare(cell["role"] == "route", cell["pose"], index, copy)
    require(same(cell, expected["declaration"]), "Changed transfer input")
    return case(cell["pose"])


class Cell(grid.Cell):
    expected_seed = SEED
    check_cell = staticmethod(checked)


def initial(creature, spec):
    role = checked(spec["declaration"])
    expected = declare(spec["declaration"]["role"] == "route", spec["pose"], spec["index"], int(spec["repeat"]))
    require(identity(spec) == identity(expected), "Mismatched CPU landing assignment")
    return place(creature, role)


def roles(trial, route):
    d = trial.design()
    require(tuple(d["arms"]) == ARMS == (None, 141, 135, 222, 1072, 1000, 1144)
            and tuple(d["selected"]) == repeat.SELECTED
            and d["openings"] == [grid.program(k, 0)[0] for k in repeat.SELECTED]
            and (d["tuck_rad"], d["pitch_degrees"], d["clearance_m"]) == (.67, 80, .005)
            and d["body_order"] == [19, 1] and trial.seed == SEED == repeat.SEED
            and tuple(trial.steps) == (TICKS, TICKS), "Unregistered controller or pose")
    return [declare(route, *key) for key in order(route)]


def groups(rows, route):
    require([identity(s) for s in rows] == [identity(declare(route, *v)) for v in order(route)],
            "Omitted or crossed placement")
    return [([p], [s["declaration"]["cell_id"] for s in sorted(rows, key=lambda x: x["declaration"]["slot"])
                   if s["pose"] == p]) for p in ((4, 7) if route else POSES)]


def controls(inherited, trial):
    gates = list(inherited)
    modules = {m: n for _, m, n in gates}
    for name, module, n in [*repeat.GATES, trial.controls]:
        if module in modules:
            require(modules[module] == n, "Different inherited landing control count")
        else:
            gates.append((name, module, n))
            modules[module] = n
    require(len(gates) == len({name for name, _, _ in gates}) == len(modules),
            "Duplicate CPU or landing check")
    return gates
