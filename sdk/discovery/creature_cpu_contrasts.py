"""Compare ordered inputs and native outputs without sharing a world or a saved state."""

from contextlib import ExitStack
import itertools
import json
import math
import struct

from creature_batch import require
from creature_point_history import encode
import creature_cpu_trials as trials


def words(data):
    return struct.pack(f"<{len(data)}d", *data)


def commands(record, tick):
    require(record["outer_step"] == tick, "Different command clocks")
    cmd = record["command"]
    op = cmd["resolution"]
    return dict(observation=encode(record["native_observation"]),
                command=encode(op["ordered_commands"]), request=words(cmd["native_targets"]))


def physical(row, step):
    require(row["step"] == step and len(row["ctrl"]) == 8, "Different solve clocks")
    state = row["solver"]
    ids = {max(t["geom"]) for t in row["contacts"]}
    return dict(prepared=words(row["before_qpos"] + row["before_qvel"]), warm=words(state["before"]),
                control=words(row["ctrl"]), state=words(row["qpos"] + row["qvel"]),
                force=words(row["actuator_force_nm"] + row["joint_force_nm"]),
                feet=tuple(sorted(ids & {3, 5, 7, 9})), geometry=encode(row["contacts"]),
                reaction=encode([row["reactions"], row["world_wrench_on_geom1"]]),
                solver=encode(state), constraint=words(row["constraint"] + row["qfrc_constraint"]))


def remember(events, a, b, step):
    require(a.keys() == b.keys(), "Incomplete timing projection")
    for name, val in a.items():
        if name not in events and val != b[name]:
            events[name] = step


def delivered(first, end):
    t = first.get("numeric")
    return bool(t and t == first.get("control") == first.get("request")
                and 0 < t <= end and t % 5 == 1 and min(first.values()) == t
                and all(first.get(key, end + 1) > t for key in ("prepared", "warm", "observation")))


def compare(paths, n, *, prepared=False, stopping=False, fold=False, side=False, impact=False, landing=False):
    """Read each trace once per matched group, including duplicate and untreated roles."""
    shape = ((len(paths), n) in ((5, 74), (4, 1440)) if prepared
             else len(paths) in (5, 6, 7) and n in (106, 108, 288, 1440))
    require(type(stopping) is bool and not (prepared and stopping), "Mixed approach panels")
    require(type(fold) is bool and not (fold and (prepared or stopping)), "Mixed placement panel")
    require(type(side) is bool and not (side and (prepared or stopping or fold)), "Mixed tilt comparison")
    require(type(impact) is bool and not (impact and (prepared or stopping or fold or side)),
            "Mixed impact comparison")
    require(type(landing) is bool and not (landing and (prepared or stopping or fold or side or impact)),
            "Mixed landing transfer")
    if landing:
        shape = len(paths) in (8, 14) and n == 264
    if impact:
        shape = (len(paths), n) in ((4, 24), (2, 48))
    if side:
        shape = (len(paths), n) in ((4, 74), (2, 1440))
    if fold:
        shape = (len(paths), n) in ((7, 74), (5, 1440))
    if stopping:
        shape = (len(paths), n) in ((8, 106), (6, 1440))
    require(type(prepared) is bool and shape and len(set(paths)) == len(paths),
            "Comparison population or horizon")
    edges = {(a, b): dict(first={}, motors=[None]*8, direction=[0]*8) for a, b in itertools.combinations(range(len(paths)), 2)}
    with ExitStack() as stack:
        controls = [map(json.loads, stack.enter_context((p / "control.jsonl").open("rb"))) for p in paths]
        streams = [map(json.loads, stack.enter_context((p / "solves.jsonl").open("rb"))) for p in paths]
        for t in range(n):
            requests = [commands(next(f), t) for f in controls]
            for (a, b), edge in edges.items():
                remember(edge["first"], requests[a], requests[b], t * 5 + 1)
            for i in range(t * 5 + 1, t * 5 + 6):
                packet = [next(f) for f in streams]
                require(all(r["time_s"] == packet[0]["time_s"] for r in packet), "Different solver times")
                frames = [physical(r, i) for r in packet]
                require(all(cmd["request"] == state["control"]
                            for cmd, state in zip(requests, frames, strict=True)), "Numeric input not delivered")
                for (a, b), edge in edges.items():
                    left, right = frames[a], frames[b]
                    first = edge["first"]
                    remember(first, left, right, i)
                    if left["control"] != right["control"]:
                        for k, (x, y) in enumerate(zip(packet[a]["ctrl"], packet[b]["ctrl"], strict=True)):
                            if x != y:
                                first.setdefault("numeric", i)
                                if edge["motors"][k] is None:
                                    edge["motors"][k] = i
                                    edge["direction"][k] = 1 if y > x else -1
                            elif x == 0. and math.copysign(1., x) != math.copysign(1., y):
                                first.setdefault("signed_zero", i)
                            if k != 6 and left["control"][k*8:k*8+8] != right["control"][k*8:k*8+8]:
                                first.setdefault("other6", i)
                            if k != 7 and left["control"][k*8:k*8+8] != right["control"][k*8:k*8+8]:
                                first.setdefault("other7", i)
        require(all(next(f, None) is None for f in controls + streams), "Trailing matching rows")
    return {f"{a}:{b}": dict(e, delivered=delivered(e["first"], 5 * n)) for (a, b), e in edges.items()}


def order(rows, trial, route):
    """A row's position in the native file does not define its physical contrast."""
    require(len(rows) == trial.total(route)[0], "Missing comparison arm")
    if trial is trials.LANDING:
        from creature_cpu_landing import groups as transfer_groups
        return transfer_groups(rows, route)
    groups = {}
    for record in rows:
        if trial is trials.IMPACT:
            from creature_cpu_impact import verify
            verify(record)
            require(route or not record["repeat"], "Repeated impact assigned to main")
            case = (record["body"], record["tilt"], record["limb"])
            k = record["index"] + 2*int(record["repeat"])
        elif trial is trials.SIDE:
            tilt, slot = record["tilt"], record["placement"]
            require(type(tilt) is type(slot) is int and slot in (0, 1) and tilt in (0, 1)
                    and type(record["repeat"]) is bool and (route or not record["repeat"])
                    and record["index"] == 3, "Changed side placement")
            case = (record["body"], record["sign"], record["inward"], tilt)
            k = slot + (2 if record["repeat"] else 0)
        elif trial is trials.FOLD:
            case = (record["body"], record["sign"], record["inward"])
            k = record["placement"]
            require(type(k) is int and 0 <= k < 5 and record["index"] == 3
                    and type(record["repeat"]) is bool, "Invalid placement role")
            if record["repeat"]:
                require(route and k in (1, 4), "Unknown placement repeat")
                k = 5 if k == 1 else 6
        elif trial is trials.TURN:
            case = (record["body"], record["sign"], record["inward"])
            k = 4 if record["repeat"] else record["index"]
        elif trial is trials.STOP:
            case = (record["body"], record["sign"], record["inward"])
            require(not record["repeat"] or (route and record["index"] in (4, 5)), "Invalid stopping replica")
            k = record["index"] + (2 if record["repeat"] else 0)
        elif trial is trials.SEEK:
            case = (record["body"], record["sign"], record["inward"])
            k = 5 if record["repeat"] else record["index"]
        else:
            case = (record["body"], record["condition"], record["start"])
            k = record["index"]
        bank = groups.setdefault(case, {})
        require(k not in bank, "Duplicate comparison role")
        bank[k] = record["declaration"]["cell_id"]
    size = {trials.IMPACT: 4 if route else 2, trials.SIDE: 4 if route else 2, trials.FOLD: 7 if route else 5,
             trials.STOP: 8 if route else 6, trials.SEEK: 6 if route else 5, trials.TURN: 5 if route else 4, trials.ARRIVAL: 7}[trial]
    require(all(set(row) == set(range(size)) for row in groups.values()), "Missing start or motor arm")
    return [(list(case), [items[i] for i in range(size)]) for case, items in groups.items()]


def reduce_history(root, specs, trial, route):
    n = trial.steps[not route]
    return [dict(case=case, ids=keys, edges=compare([root / key for key in keys], n, prepared=trial is trials.TURN,
                       stopping=trial is trials.STOP, fold=trial is trials.FOLD, side=trial is trials.SIDE,
                       impact=trial is trials.IMPACT, landing=trial is trials.LANDING))
            for case, keys in order(specs, trial, route)]


def clock(group, control, changed, axis):
    require(axis in (6, 7) and control != changed, "Wrong paired axis")
    a, b = sorted((control, changed))
    edge = group["edges"][f"{a}:{b}"]
    e = edge["first"]
    out = {k: e.get(k) for k in ("control", "prepared", "state", "force", "feet")}
    out.update(target=edge["motors"][axis], other=e.get("other" + str(axis)), motor=axis,
               direction=edge["direction"][axis] * (1 if changed == b else -1))
    return out
