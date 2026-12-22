"""Recover per-limb delays and every signed comparison from retained files.

No simulation, controller selection or producer scoring code is used.
"""

import collections
import copy
from contextlib import ExitStack
import itertools
import json
import math
from pathlib import Path

from check_creature_point_history import (
    D,
    E,
    ANCHORS,
    PHYSICAL,
    require,
    encode,
    body_hash,
    load,
    scan,
    digest,
    pin,
)

from creature_drive_readback import compare_groups, source_roles as previous_roles

PLAN = D / "creature_drive_support_v1.json"
DESIGN = D / "creature_drive_support_design_v1.json"
ARMS = ("switch", "keep_assigned", "keep_other", "keep_both")
SIGNS = (1, -1)


def delay(mode, side):
    # Index front and hind separately, reconstruct from the sign convention.
    left = (12 if mode in ("keep_assigned", "keep_both") else 0)
    right = (12 if mode in ("keep_other", "keep_both") else 0)
    require(side in SIGNS and mode in ARMS)
    return [left,right]*2 if side == 1 else [right,left]*2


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
        v.update(timing=name, repeat=repeat, program=body_hash([v["points"], delay(name, 1)]))
        tokens = ["support", str(v["body"]), str(index), name] + (["again"] if repeat else [])
        v["declaration"]["cell_id"] = "_".join([*tokens, "p" if side == 1 else "n", pose])
        return v

    for b in (2,) if route else PHYSICAL:
        for ref in data:
            if ref["body"] == b and ref["timing"] == "anchor":
                ident = ref["declaration"]["cell_id"]
                require(ident.startswith("delay_"))
                ref["declaration"]["cell_id"] = "support_" + ident[6:]
                yield ref
        if route:
            yield arm(0, 1, "keep_assigned", "upright")
            yield arm(1, -1, "keep_other", "upper")
            for i, name in enumerate((*ARMS, "keep_assigned")):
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


def site_sample(r, side):
    sign = side
    w,x,y,z = r["qpos"][3:7]
    directed = (w*x + z*y) * sign
    angle = math.degrees(math.acos(min(1.0,max(-1.0,2*(x*x+y*y)-1))))
    contributions = collections.defaultdict(list)
    hits = set()
    center = r["center_of_mass"]
    for c, force in zip(r["contacts"], r["reactions"], strict=True):
        a,b = c["geom"]
        site = a+b
        require(min(a,b)==0 and site in range(1,10))
        world = 1 if b else -1
        axes = [c["frame"][k:k+3] for k in (0,3,6)]
        u = force["wrench"]
        require(len(u) == 6 and all(map(math.isfinite, u+c["frame"])))
        def rotate(row, start=0):
            return world * math.fsum(axis[row]*v for axis,v in zip(axes,u[start:start+3],strict=True))
        up = rotate(2)
        if up > 0:
            hits.add(site)
        contact = c["position_m"]
        torque = (contact[1]-center[1])*up - (contact[2]-center[2])*rotate(1) + rotate(0,3)
        category = ("torso" if site==1 else "upper" if site in (2,4,6,8)
                    else "assigned" if (site in (3,7)) == (sign==1) else "opposite")
        contributions[category].append(torque)
    impulse = {k: -sign*math.fsum(contributions[k])/600 for k in ("torso","assigned","opposite","upper")}
    return angle, int(directed>0)-int(directed<0), hits, impulse


def estimates(values, moments, common, side, *, stagger=False):
    require(len(values)==2400)
    drive, catch = (moments.get(n) for n in ("drive","catch"))
    footprint = {3,7} if side == 1 else {5,9}
    other = {3,5,7,9} - footprint
    rotated = {t for t,(a,v,_,_) in enumerate(values,1) if v>0 and a>=5+math.degrees(.05)}
    def describe(start, last):
        if not start or not last or start < 2 or last < start or last>2400:
            return None
        times = set(range(start,last+1))
        all_sites = values[start-2][2]
        ready = footprint <= all_sites
        foot = {t for t in times if values[t-1][2]&footprint}
        both = {t for t in foot if values[t-1][2]>=footprint}
        assisted = {t for t in times if values[t-1][2]&other}
        against = {t for t in times if math.fsum(values[t-1][3].values()) < 0}
        return dict(
            initial=sorted(all_sites), both=ready, start=start, last=last, solves=len(times),
            rotation=times<=rotated, assigned=ready and times==foot, joint=ready and times==foot and times<=rotated,
            supporting=len(foot), rotated=len(times&rotated), both_loaded=len(both),
            first_foot_loss=min(times-both,default=None) if ready else None,
            both_absent=min(times-foot,default=None), first_transfer=min(assisted,default=None),
            first_rotational_loss=min(times-rotated,default=None), first_opposition=min(against,default=None),
            torso=sum(1 in values[t-1][2] for t in times),
            impulse_nms={k:math.fsum(item[3][k] for item in values[start-1:last]) for k in values[0][3]},
        )
    peak_at = max(range(2400),key=lambda t:values[t][0])
    first = min(rotated,default=None)
    returned = min(set(range((first or 2400)+1,2401))-rotated,default=None)
    actual = describe(drive, drive+59 if drive else None)
    extension = {}
    if stagger:
        withdrawal = moments.get("withdraw")
        extension["post_delay"] = describe(catch+60, catch+119) if catch else None
        extension["extended"] = describe(drive, catch+119 if catch else None)
        extension["through_phase"] = describe(drive, withdrawal-1 if withdrawal else None)
    return dict(
        **extension,
        phases=moments, actual=actual, common=describe(common, common+59 if common else None),
        drive=describe(drive,catch-1 if catch else None),
        released=describe(drive+60,drive+119) if drive else None,
        through_release=describe(drive,drive+119) if drive else None,
        through_catch=describe(drive,catch+59 if catch else None),
        catch=describe(catch,catch+59 if catch else None),
        peak=dict(first=first,returned=returned,peak_at=peak_at+1,peak_angle=values[peak_at][0],
                  peak_sign=values[peak_at][1],final_sign=values[-1][1],
                  retained=bool(actual and actual["rotation"]),samples_above=actual["rotated"] if actual else 0,
                  at_end=values[drive+58][0] if actual else None),
    )


def arrival(common, phases, changes, axes, pair, side):
    if not common or not axes or "command" not in changes:
        return False
    command = changes["command"]
    if command not in range(common, common+60, 5) or min(changes.values()) != command:
        return False
    if changes.get("prepared", 2401) <= command:
        return False
    a,b = pair
    if any(delay(a,side)[k//2] == delay(b,side)[k//2] for k in axes):
        return False
    for name in pair:
        stages = phases[name]
        release = stages.get("catch")
        if not release or stages.get("windup") != 1 or stages.get("drive") != common or release < common+120:
            return False
        if any(release < t < release+60 for t in stages.values()):
            return False
    return True


def contrasts(paths, side, index):
    require(set(paths)==set(ARMS))
    stages = {k:clocks(paths[k],k,side) for k in paths}
    onset = stages["switch"].get("drive")
    frames = {k:[] for k in paths}
    rows = {(a,b):dict(left=a,right=b,changed=[],first={}) for a,b in itertools.combinations(ARMS,2)}
    fields = dict(prepared=("before_qpos","before_qvel"), command=("ctrl",), speed=("qvel",),
                  pose=("qpos",),force=("actuator_force_nm",),load=("reactions",),contacts=("contacts",))
    with ExitStack() as stack:
        handles = [stack.enter_context((paths[k]/"solves.jsonl").open("rb")) for k in paths]
        for step, lines in enumerate(zip(*handles,strict=True),1):
            records = dict(zip(paths,map(json.loads,lines),strict=True))
            for key,r in records.items():
                require(r["step"]==step and r["time_s"] == records["switch"]["time_s"])
                frames[key].append(site_sample(r,side))
            for (a,b),edge in rows.items():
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
        item["delivered"] = arrival(onset,stages,item["first"],item["changed"],pair,side)
    return dict(index=index,sign=side,edges=list(rows.values()),delivered=all(v["delivered"] for v in rows.values()),
                observations={k:estimates(v,stages[k],onset,side) for k,v in frames.items()})



def decide(cases, groups, refs, readings):
    return paired_windows(cases, groups, refs, readings, ARMS, through=False)


def paired_windows(cases, groups, refs, readings, arms, *, through, stagger=False):
    """Recompute both signs and each ordered contrast from the recorded time windows."""
    require(len(cases)==8 and len(readings)==16 and len(groups)==32)
    signed = {(r["index"],r["sign"]):r for r in readings}
    require(len(signed)==16)
    records, periods = [], []
    measured = ("actual", "released", "through_release", "drive", "through_catch")
    if stagger:
        require(through)
        measured += ("catch", "post_delay", "extended", "through_phase")
    achieved = {}
    for i in range(8):
        for a in arms:
            views = [signed[i,s]["observations"][a] for s in SIGNS]
            for k, entry in enumerate(views):
                require(abs(entry["peak"]["peak_angle"]-groups[i,a][k]["peak"])<=1e-9)
            for window in measured + ("common",):
                part = [r[window] for r in views]
                test = dict(index=i,arm=a,period=window,complete=all(part))
                for label,attr in (("rotation","rotation"),("support","assigned"),("joint","joint")):
                    test[label] = test["complete"] and part[0][attr] and part[1][attr]
                achieved[i,a,window] = test
                if window!="common":
                    periods.append(test)

    gains = collections.Counter()
    confirm = collections.defaultdict(set)
    terminal = collections.defaultdict(set)
    safe = {}
    for name in arms:
        for peer in arms:
            if name == peer:
                continue
            items = []
            for i, program in enumerate(cases):
                body = program["body"]
                anchors = [refs[body,k] for k in ANCHORS]
                x,y = groups[i,name],groups[i,peer]
                require(all(len(z)==2 and [r["sign"] for r in z]==[1,-1] for z in [*anchors,x,y]))
                grade = compare_groups(x,y,anchors)
                if grade["rotation_lead"]:
                    gains[name,i] += 1
                    confirm[name].add(i)
                if grade["terminal_pair"]:
                    terminal[name].add(i)
                    confirm[name].add(i)
                selected = [e for s in SIGNS for e in signed[i,s]["edges"] if {e["left"],e["right"]}=={name,peer}]
                require(len(selected)==2)
                row = dict(index=i,body=body,phase=program["phase"],grade=grade,
                           peer_clean=all(not (v["crossings"] or v["nonconvergence"]) for v in y),
                           delivered=all(e["delivered"] for e in selected))
                for attr in ("rotation","support","joint"):
                    periods_to_check = ("common", "actual", "released", "through_release") if through else ("common", "actual")
                    if stagger:
                        periods_to_check += ("drive", "through_catch", "catch", "extended")
                    a,b = [int(all(achieved[i,m,period][attr] for period in periods_to_check)) for m in (name,peer)]
                    row[attr] = a-b
                items.append(row)
            primary = [r for r in items if r["phase"]=="drive"]
            require(len(primary)==7)
            preserved = all(z["grade"]["clean"] and z["grade"]["reference_clean"] and z["peer_clean"]
                            and not (z["grade"]["eligibility_loss"] or z["grade"]["prior_lead_loss"])
                            for z in items)
            valid = all(z["delivered"] for z in primary)
            def more(*attrs):
                return sorted(set(z["body"] for z in primary if z["delivered"] and all(z[k]>0 for k in attrs)))
            def fewer(attr):
                return [z["index"] for z in primary if z[attr]<0]
            rotation = valid and preserved and not fewer("rotation") and len(more("rotation"))>=2
            joint = more("rotation","joint")
            safe[name,peer] = rotation and len(joint)>=2 and not (fewer("support") or fewer("joint"))
            if through and set(joint) != set(more("rotation")):
                safe[name,peer] = False
            records.append(dict(
                arm=name,against=peer,cases=items,preserved=preserved,delivered=valid,gains=more("rotation"),
                losses=fewer("rotation"),gained_support=more("support"),lost_support=fewer("support"),
                gained_joint=more("joint"),lost_joint=fewer("joint"),new_rotation_with_support=joint,
                rotation_priority=rotation,support_priority=safe[name,peer],
            ))
    control, own, other, both = arms
    signature = {
        "front_specific" if stagger else "hip_specific" if through else "assigned_specific": safe[own,control] and safe[both,other],
        "rear_specific" if stagger else "knee_specific" if through else "opposite_specific": safe[other,control] and safe[both,own],
    }
    return dict(
        comparisons=records,windows=periods,requires_confirmation={a:sorted(confirm[a]) for a in arms},
        peak_leads={a:[i for i in range(8) if gains[a,i]==3] for a in arms},
        terminal_pairs={a:sorted(terminal[a]) for a in arms},
        **signature,
        training_data_authority=False,physical_acceptance_authority=False,release_authority=False,
    )


def grade(root, route, report):
    return recover(root, route, report, DESIGN, source_roles, contrasts, decide, "keep_assigned")


def recover(root, route, report, design, roles, clock_reader, evaluate, repeat_arm, *, per_body=False):
    # The compressed campaign keeps the original pair and adds one new repeat per sign.
    sequence = ("transfer", "push", "counter", "fore", "hind")
    ends = ("front", "front_lag", "rear", "rear_lag")
    axial = per_body and repeat_arm == sequence + ends
    rocking = axial or (per_body and repeat_arm == sequence)
    compressed = rocking or (per_body and repeat_arm == ("transfer", "push"))
    repeat_modes = repeat_arm if compressed else (repeat_arm,)
    families = set()
    rows = []
    first = {}
    repeat = []
    evidence = collections.Counter()
    groups = collections.defaultdict(list)
    refs = collections.defaultdict(list)
    locations = collections.defaultdict(dict)
    poses = {}
    for expected in roles(route):
        cell = expected["declaration"]["cell_id"]
        path = root / cell
        spec = load(path / "role.json")
        require(path.resolve(strict=True) == path and encode(spec) == encode(expected))
        require(
            load(path / "world-claimed.json")
            == dict(
                cell=cell,
                role_sha256=digest(path / "role.json"),
                claim=digest(root.parent / "consumed.json"),
                attempt_id=root.parent.name,
            )
        )
        data = report["details"][cell]
        grade, events, signature = scan(path, data, spec)
        rows.append(grade)
        body, side, n, mode = spec["body"], spec["sign"], spec["index"], spec["timing"]
        if per_body and mode not in ("anchor", "immediate"):
            require(n is None)
            n = body
        probe = body, side, spec["start"]
        require(poses.setdefault(probe, signature[:2]) == signature[:2])
        if mode == "anchor":
            refs[body, spec["label"]].append(grade)
            evidence[spec["label"]] += 1
        elif spec["start"] == "upper":
            require("position_restoration" in events)
            evidence["withdrawal"] += 1
        elif spec["start"] == "upright":
            require("upright_stance" in events)
            evidence["upright"] += 1
        else:
            evidence[str(side)] += 1
            evidence["feedback"] += int("feedback" in events)
            if "feedback" in events:
                families.add(3 if mode in ends else 2 if mode in ("counter", "fore", "hind")
                             else int(mode in ("lift", "return", "push")))
            key = n, side, mode
            require(spec["repeat"] is (key in first))
            if key in first:
                a, earlier = first[key]
                require(earlier == signature and route and mode in repeat_modes)
                with (root / a / "control.jsonl").open("rb") as f, (path / "control.jsonl").open("rb") as g:
                    for left, right in zip(map(json.loads, f), map(json.loads, g), strict=True):
                        for field in ("native_observation", "skill"):
                            require(encode(left[field]) == encode(right[field]))
                        for name in ("resolution", "native_targets"):
                            require(encode(left["command"][name]) == encode(right["command"][name]))
                repeat.append(
                    dict(reference=a, repeat=cell, grade_equal=True, first={}, changed_eligibility=False)
                )
            else:
                first[key] = cell, signature
                groups[n, mode].append(grade)
                if not per_body or mode != "immediate":
                    locations[n, side][mode] = path
            for skill, start, solves in [("active", 0, 1680), ("brake", 336, 120), ("stand", 360, 600)]:
                require(
                    data["boundaries"][skill]["first_solve"] == start * 5 + 1
                    and data["stages"][skill]["at"] == start
                    and data["stages"][skill]["solves"] == solves
                )
    worker = dict(reports=rows, route=route, design_sha256=digest(design))
    require(
        encode(worker) == encode(report["decisions"]) == encode(load(root / "worker.json"))
        and sorted(v["cell"] for v in rows) == sorted(report["details"])
        and report["pairs"] == repeat
        and len(repeat) == 2 * len(repeat_modes) * route
    )
    clocks = [clock_reader(x, sign, i) for (i, sign), x in sorted(locations.items())]
    require(encode(clocks) == encode(report["timing"]))
    if route:
        require(
            len(clocks) == 2
            and all(t["delivered"] for t in clocks)
            and evidence["feedback"] and (not compressed or families == ({0, 1, 2, 3} if axial else {0, 1, 2} if rocking else {0, 1}))
            and evidence["1"] == evidence["-1"] == (23 if axial else 15 if rocking else 9 if compressed else 5)
            and all(evidence[k] == 1 for k in ANCHORS)
            and evidence["withdrawal"] == evidence["upright"] == (4 if axial else 3 if rocking else 2 if compressed else 1)
        )
        coverage = dict(complete=True, counts=dict(evidence))
        outcome = None
    else:
        coverage = None
        outcome = evaluate(load(design)["programs"], groups, refs, clocks)
    require(report["coverage"] == coverage and encode(report["comparison"]) == encode(outcome))
    return dict(
        worlds=len(rows),
        controls=sum(t["decisions"] for t in rows),
        steps=sum(t["steps"] for t in rows),
        coverage=coverage,
        comparison=outcome,
        timing=clocks,
        repeat_pairs=len(repeat),
        crossings=sum(row["crossings"] > 0 for row in rows),
        eligible=sum(row["eligible"] for row in rows),
        nonconvergence=sum(row["nonconvergence"] for row in rows),
    )
