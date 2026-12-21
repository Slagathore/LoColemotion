"""Trace the signed fore and rear hold schedule independently from controller points."""

import copy
import creature_release_readback as paired
import json

from check_creature_point_history import D, require, encode, body_hash, load
from creature_drive_readback import source_roles as previous_roles
import creature_support_readback as previous

PLAN = D / "creature_drive_stagger_v1.json"
DESIGN = D / "creature_drive_stagger_design_v1.json"
ARMS = ("together", "front_late", "rear_late", "both_late")
SIGNS = (1, -1)
PHYSICAL = previous.PHYSICAL


def axes_for(mode, side):
    require(type(side) is int and side in SIGNS and mode in ARMS)
    first = 0 if side == 1 else 2
    groups = {"front_late": (first,), "rear_late": (first+4,),
              "both_late": (first, first+4), "together": ()}
    return [index+j for index in groups[mode] for j in (0,1)]


def delay(mode, side):
    mask = axes_for(mode, side)
    return [12 if 2*i in mask else 0 for i in range(4)]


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
        phases[1]["limb_delay_steps"] = delay("both_late", side)
        for k in axes_for("both_late", side):
            phases[1]["pose"][k] = phases[0]["pose"][k]
        require(phases[2]["id"] == "catch" and phases[2]["limb_delay_steps"] == [0]*4)
        require(phases[2]["minimum_hold_steps"] >= 24)
        phases[2]["limb_delay_steps"] = delay(name, side)
        digest = body_hash([v["points"], delay("both_late", 1), axes_for("both_late", 1), delay(name, 1)])
        v.update(timing=name, repeat=repeat, program=digest)
        tokens = ["stagger", str(v["body"]), str(index), name] + (["again"] if repeat else [])
        v["declaration"]["cell_id"] = "_".join([*tokens, "p" if side == 1 else "n", pose])
        return v

    for b in (2,) if route else PHYSICAL:
        for ref in data:
            if ref["body"] == b and ref["timing"] == "anchor":
                ident = ref["declaration"]["cell_id"]
                require(ident.startswith("delay_"))
                ref["declaration"]["cell_id"] = "stagger_" + ident[6:]
                yield ref
        if route:
            yield arm(0, 1, "front_late", "upright")
            yield arm(1, -1, "rear_late", "upper")
            for i, name in enumerate((*ARMS, "front_late")):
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
    require(points[1]["limb_delay_steps"] == delay("both_late", side))
    require(points[2]["limb_delay_steps"] == delay(mode, side))
    require(axes_for("both_late",side) == [k for k in range(8) if points[1]["pose"][k]==points[0]["pose"][k]])
    with (folder/"control.jsonl").open("rb") as stream:
        for tick, rec in enumerate(map(json.loads, stream)):
            require(tick == rec["outer_step"])
            label = rec["skill"]
            if label == "active":
                response = rec["command"]["resolution"]
                seq = response.get("sequence", {})
                label = seq.get("phase_id") or response["phase"]
                if label in ("windup", "drive", "catch"):
                    elapsed = tick - (markers.get(label, tick*5+1)-1)//5
                    wanted = []
                    for k, pause in enumerate(delay(mode if label == "catch" else "both_late", side)):
                        phase = 0 if label == "windup" else int(label == "catch") + int(elapsed >= pause)
                        wanted.extend(points[phase]["pose"][k*2:k*2+2])
                    require(encode(wanted) == encode(seq["normalized_targets"]))
            if label != prev:
                require(label not in markers)
                markers[label] = tick*5+1
                prev = label
    require(tick == 479 and markers["brake"] == 1681 and markers["stand"] == 1801)
    return markers


def arrival(common, phases, changes, axes, ticks, pair, side):
    if not common or not axes or "command" not in changes or len(ticks) != 8:
        return False
    a,b = pair
    at = phases[a].get("catch")
    if not at or phases[b].get("catch") != at or at - common < 120:
        return False
    for label in pair:
        clock = phases[label]
        if clock.get("windup") != 1 or clock.get("drive") != common or "withdraw" not in clock:
            return False
        if clock["withdraw"] < at + 120 or any(at < v <= at+119 for v in clock.values()):
            return False
    changed = set(axes_for(a,side)) ^ set(axes_for(b,side))
    entry = changes["command"]
    if min(changes.values()) != entry or changes.get("prepared", 2401) <= entry:
        return False
    if min((x for x in ticks if x is not None),default=None) != entry:
        return False
    return (
        set(axes) <= changed and axes == [i for i,t in enumerate(ticks) if t==entry]
        and all(ticks[k] in range(at,at+60,5) for k in changed)
    )


def contrasts(paths, side, index):
    return paired.contrasts(paths, side, index, arms=ARMS, read_clock=clocks, delivery=arrival, stagger=True)


def decide(cases, groups, refs, readings):
    return previous.paired_windows(cases, groups, refs, readings, ARMS, through=True, stagger=True)


def grade(root, route, report):
    return previous.recover(root, route, report, DESIGN, source_roles, contrasts, decide, "front_late")
