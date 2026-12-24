"""Passive one-command Rapier warnings evaluated after a completed exchange."""

import hashlib
import math
import struct

from creature_batch import require


def outward(q, v, lo, hi):
    require(all(type(x) in (float, int) and math.isfinite(x) for x in (q,v,lo,hi)) and lo < hi,
            "Joint interval or channel")
    if lo <= q <= hi:
        if v > 120 * (hi - q):
            return 1
        if -v > 120 * (q - lo):
            return -1
    return 0


def check_observation(row, name):
    require(row["joint_id"] == name and row["validity"]["position"] is True
            and row["validity"]["velocity"] is True, "Invalid joint observation")
    return row["position_rad"], row["velocity_rad_s"]


def forecast(packet, samples, controls, delivery):
    n = packet["decisions"]
    require(packet["host"] == "rapier_parry" and packet["frequency"] == 120
            and n in (145,1440) and len(samples) == n+1 and len(controls) == n,
            "Incomplete warning history")
    joints = packet["morphology"]["morphology_spec"]["joints"]
    motors = packet["envelope"]["motors"]
    require(len(joints) == len(motors) == len({x["joint_id"] for x in joints})
            == len({x["id"] for x in motors}) == 8, "Missing channel")
    events, actual, requested, rounded = [], [], [], []
    digest = hashlib.sha256()
    for tick, entry in enumerate(controls):
        before, after = samples[tick:tick+2]
        reply = entry["reply"]
        require(before["tick"] == reply["tick"] == tick and after["tick"] == tick+1
                and reply["attempt"] == packet["attempt_id"] and reply["cell_id"] == packet["cell_id"]
                and reply["engine"] == packet["host"], "Crossed observation or response")
        current = before["state"]["ordered_joint_observations"]
        following = after["state"]["ordered_joint_observations"]
        commands = reply["canonical"]
        require(len(current) == len(following) == len(commands) == len(after["motors"])
                == len(reply["words"]) == len(reply["targets"]) == 8
                and after["previous_update"] == dict(applications=8, impulse_violations=0),
                "Missing sample or actuator update")
        digest.update(struct.pack("<8d", *commands))
        for i, joint in enumerate(joints):
            name = joint["joint_id"]
            lo, hi = joint["lower_limit_rad"], joint["upper_limit_rad"]
            q, rate = check_observation(current[i], name)
            target = commands[i]
            require(tick or lo <= q <= hi, "Start already outside joint limits")
            require(struct.pack("<d", target) == struct.pack("<d", reply["targets"][i])
                    and abs(target) <= 3.5, "Changed canonical request")
            # Both forecasts use only information available before this command was applied.
            for alarms, v in ((actual,rate), (requested,target)):
                side = outward(q, v, lo, hi)
                if side:
                    alarms.append([tick,i,side])
            motor = after["motors"][i]
            require(motor["id"] == motors[i]["id"] and motor["force_bits"] == motors[i]["rapier_force"]
                    and motor["bits"] == reply["words"][i]
                    and struct.pack("<I", motor["bits"]) == struct.pack("<f", target),
                    "Unverified response word")
            word = struct.unpack("<f",struct.pack("<I",motor["bits"]))[0]
            side = outward(q, word, lo, hi)
            if side:
                rounded.append([tick,i,side])
            solved, speed = check_observation(following[i],name)
            require(all(type(x) in (float,int) and math.isfinite(x) for x in (solved,speed)),
                    "Nonfinite terminal or next state")
            if not lo <= solved <= hi:
                events.append([tick,i,1 if solved > hi else -1])
    failed = delivery["failed"]
    require(delivery["complete"] and set(failed) <= {"boundary_angle"}
            and [[t+1,i] for t,i,_ in events] == failed.get("boundary_angle", []),
            "Boundary record or other delivery discrepancy")
    return dict(steps=n, commands=digest.hexdigest(), events=events,
                actual=actual, request=requested, delivered=rounded)


def score(history):
    n = history["steps"]
    first = history["events"][0][0] if history["events"] else n-1
    target = {(t,i,d) for t,i,d in history["events"] if t == first}
    observed = {k:set(map(tuple,history[k])) for k in ("actual","request","delivered")}
    observed["union"] = observed["actual"] | observed["request"]
    channels = {}
    for label, entries in observed.items():
        live = {x for x in entries if x[0] <= first}
        hits = live & target
        channels[label] = dict(hits=len(hits), complete=int(bool(target) and target == hits),
                false=len(live-target), never=int(not target and bool(live)), post=len(entries-live))
    return dict(at_risk=first+1, censored=n-first-1, events=len(target),
                starts=int(bool(target)), channels=channels,
                changed=sorted(map(list, observed["request"] ^ observed["delivered"])))


def total(group):
    result = {key:sum(x[key] for x in group) for key in ("at_risk","censored","events","starts")}
    result["worlds"] = len(group)
    result["never"] = len(group)-result["starts"]
    result["rounding"] = sum(len(x["changed"]) for x in group)
    result["channels"] = {
        label:{k:sum(x["channels"][label][k] for x in group)
               for k in ("hits","complete","false","never","post")}
        for label in ("actual","request","union","delivered")}
    return result


def improves(summary):
    union = summary["channels"]["union"]
    return bool(summary["starts"]) and all(
        union["complete"] > x["complete"] and union["hits"] >= x["hits"]
        and union["false"] <= x["false"] and union["never"] <= x["never"]
        for x in (summary["channels"][k] for k in ("actual","request")))


def panel(table):
    by_id = {k:score(v) for k,v in table.items()}
    overall = total(list(by_id.values()))
    by_arm = {str(i):total([x for k,x in by_id.items() if k.split("_")[-2] == str(i)]) for i in range(8)}
    groups = {}
    for k,v in sorted(table.items()):
        groups.setdefault(v["commands"],[]).append(k)
    return dict(records=table, cases=by_id, overall=overall, by_arm=by_arm, histories=groups, unique=len(groups),
                diagnostic_lead=improves(overall))
