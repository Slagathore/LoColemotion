"""Recover every release target and motor transition from retained inputs and solver records."""

import copy
from contextlib import ExitStack
import itertools
import json

from check_creature_point_history import D, require, encode, body_hash, load
from creature_drive_readback import source_roles as previous_roles
import creature_support_readback as previous

PLAN = D / "creature_drive_release_v1.json"
DESIGN = D / "creature_drive_release_design_v1.json"
ARMS = ("release", "retain_hip", "retain_knee", "retain_both")
SIGNS = (1, -1)
PHYSICAL = previous.PHYSICAL


def axes_for(mode, side):
    require(type(side) is int and side in SIGNS and mode in ARMS)
    first = 0 if side == 1 else 2
    joints = {"retain_hip": [0], "retain_knee": [1], "retain_both": [0,1], "release": []}
    return [first + k + limb for limb in (0,4) for k in joints[mode]]


def delay(mode, side):
    require(mode in ARMS and side in SIGNS)
    return [12,0,12,0] if side == 1 else [0,12,0,12]


def source_roles(route):
    # The previous independent importer reads the signed input profiles
    # from the control-point archive. It does not read timing outcomes.
    original = load(D / "creature_drive_delay_design_v1.json")["programs"]
    require(original == load(DESIGN)["programs"])
    data = list(previous_roles(route))
    require(len(data) == (13 if route else 72))

    def arm(index, side, name, pose="inverted", repeat=False):
        matches = [x for x in data if x["start"] == pose and x["sign"] == side and x["index"] == index
                   and (pose != "inverted" or x["timing"] == "original")]
        require(len(matches) == 1)
        v = copy.deepcopy(matches[0])
        phases = v["declaration"]["profile"]["phases"]
        if pose != "inverted":
            # The upright and limit fixtures only used the shifted profile.
            # Reverse the known +12/-12 map and verify the precursor digest.
            require(v["timing"] == "delayed")
            for n, delta in enumerate([-12, 12]):
                v["points"][n][4] += delta
                phases[n]["minimum_hold_steps"] += delta
                phases[n]["maximum_hold_steps"] += delta
        require(body_hash(v["points"]) == v["precursor"])
        if not route:
            require(original[index]["program"] == v["precursor"] and original[index]["body"] == v["body"])
        require(phases[1]["limb_delay_steps"] == [0]*4)
        phases[1]["limb_delay_steps"] = delay(name, side)
        for k in axes_for(name, side):
            phases[1]["pose"][k] = phases[0]["pose"][k]
        v.update(timing=name, repeat=repeat, program=body_hash([v["points"], delay(name, 1), axes_for(name, 1)]))
        tokens = ["release", str(v["body"]), str(index), name] + (["again"] if repeat else [])
        v["declaration"]["cell_id"] = "_".join([*tokens, "p" if side == 1 else "n", pose])
        return v

    for b in (2,) if route else PHYSICAL:
        for ref in data:
            if ref["body"] == b and ref["timing"] == "anchor":
                ident = ref["declaration"]["cell_id"]
                require(ident.startswith("delay_"))
                ref["declaration"]["cell_id"] = "release_" + ident[6:]
                yield ref
        if route:
            yield arm(0, 1, "retain_hip", "upright")
            yield arm(1, -1, "retain_knee", "upper")
            for i, name in enumerate((*ARMS, "retain_hip")):
                for side in SIGNS:
                    yield arm(0, side, name, repeat=(i == 4))
        else:
            for i, record in enumerate(original):
                if record["body"] == b:
                    for offset in range(4):
                        for side in SIGNS:
                            yield arm(i, side, ARMS[(i+offset)%4])



def clocks(folder, mode, side):
    markers = {}
    prev = None
    profile = load(folder/"role.json")["declaration"]["profile"]
    points = profile["phases"]
    require(points[1]["limb_delay_steps"] == delay(mode, side))
    require(axes_for(mode,side) == [k for k in range(8) if points[1]["pose"][k]==points[0]["pose"][k]])
    with (folder/"control.jsonl").open("rb") as stream:
        for tick, rec in enumerate(map(json.loads, stream)):
            require(tick == rec["outer_step"])
            label = rec["skill"]
            if label == "active":
                response = rec["command"]["resolution"]
                seq = response.get("sequence", {})
                label = seq.get("phase_id") or response["phase"]
                if label in ("windup", "drive"):
                    elapsed = tick - (markers.get(label, tick*5+1)-1)//5
                    wanted = []
                    for k, pause in enumerate(delay(mode, side)):
                        phase = int(label == "drive" and elapsed >= pause)
                        wanted.extend(points[phase]["pose"][k*2:k*2+2])
                    require(encode(wanted) == encode(seq["normalized_targets"]))
            if label != prev:
                require(label not in markers)
                markers[label] = tick*5+1
                prev = label
    require(tick == 479 and markers["brake"] == 1681 and markers["stand"] == 1801)
    return markers


def arrival(common, phases, changes, axes, ticks, pair, side):
    if not common or not axes or "command" not in changes:
        return False
    command = changes["command"]
    if command not in range(common+60, common+120, 5) or min(changes.values()) != command:
        return False
    if changes.get("prepared", 2401) <= command:
        return False
    a,b = pair
    expected = set(axes_for(a, side)).symmetric_difference(axes_for(b, side))
    if len(ticks)!=8 or not set(axes)<=expected or min((t for t in ticks if t is not None),default=None)!=command:
        return False
    if axes != [i for i,t in enumerate(ticks) if t==command]:
        return False
    if any(ticks[i] not in range(command,common+120,5) for i in expected):
        return False
    for name in pair:
        stages = phases[name]
        release = stages.get("catch")
        if not release or stages.get("windup") != 1 or stages.get("drive") != common or release < common+120:
            return False
        if min((t for t in stages.values() if t>release), default=0)<release+60:
            return False
    return True


def contrasts(paths, side, index, *, arms=ARMS, read_clock=clocks, delivery=arrival, stagger=False):
    require(set(paths)==set(arms))
    stages = {k:read_clock(paths[k],k,side) for k in paths}
    onset = stages[arms[0]].get("drive")
    frames = {k:[] for k in paths}
    rows = {(a,b):dict(left=a,right=b,changed=[],first={},axes=[None]*8) for a,b in itertools.combinations(arms,2)}
    fields = dict(prepared=("before_qpos","before_qvel"), command=("ctrl",), speed=("qvel",),
                  pose=("qpos",),force=("actuator_force_nm",),load=("reactions",),contacts=("contacts",))
    with ExitStack() as stack:
        handles = [stack.enter_context((paths[k]/"solves.jsonl").open("rb")) for k in paths]
        for step, lines in enumerate(zip(*handles,strict=True),1):
            records = dict(zip(paths,map(json.loads,lines),strict=True))
            for key,r in records.items():
                require(r["step"]==step and r["time_s"] == records[arms[0]]["time_s"])
                frames[key].append(previous.site_sample(r,side))
            for (a,b),edge in rows.items():
                motors = zip(records[a]["ctrl"], records[b]["ctrl"], strict=True)
                for k, (x, y) in enumerate(motors):
                    if edge["axes"][k] is None and x != y:
                        edge["axes"][k] = step
                times = edge["first"]
                if len(times)==len(fields):
                    continue
                for label,group in fields.items():
                    if label not in times and any(records[a][x]!=records[b][x] for x in group):
                        times[label] = step
                        if label=="command":
                            require(len(records[a]["ctrl"])==len(records[b]["ctrl"])==8)
                            edge["changed"] = [k for k in range(8) if records[a]["ctrl"][k]!=records[b]["ctrl"][k]]
    for pair,item in rows.items():
        item["delivered"] = delivery(onset,stages,item["first"],item["changed"],item["axes"],pair,side)
    return dict(index=index,sign=side,edges=list(rows.values()),delivered=all(v["delivered"] for v in rows.values()),
                observations={k:previous.estimates(v,stages[k],onset,side,stagger=stagger) for k,v in frames.items()})


def decide(cases, groups, refs, readings):
    return previous.paired_windows(cases, groups, refs, readings, ARMS, through=True)


def grade(root, route, report):
    return previous.recover(root, route, report, DESIGN, source_roles, contrasts, decide, "retain_hip")
