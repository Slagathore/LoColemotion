"""Verify the live journal from native requests without invoking its observer."""

from collections import Counter
import hashlib
import json
import math

from creature_feedback_replay import identity
from check_creature_plant_return_replay import certify as verify_motion, reconstruct, switches, windows


def project(snapshot, mass):
    states = {s["body_id"]: s for s in snapshot["stability"]["ordered_body_states"]}
    assert len(states) == 9 and set(states) == set(mass)
    q = states["torso"]["pose_world"]["orientation_xyzw"]
    norm = math.sqrt(math.fsum(v*v for v in q.values()))
    assert set(q) == set("xyzw") and abs(norm-1) <= .0001
    x, y, z, w = [q[i]/norm for i in "xyzw"]
    azimuth = [2*(w*y+x*z), 2*(w*w+z*z)-1]
    assert math.hypot(*azimuth) > .6
    yaw = math.atan2(*azimuth)
    projections = []
    for name, part in states.items():
        v = part["twist_world"]["linear_velocity_m_s"]
        assert set(v) == set("xyz") and all(type(t) in (float, int) and math.isfinite(t) for t in v.values())
        projections.append(mass[name]*(math.cos(yaw)*v["x"]-math.sin(yaw)*v["z"]))
    speed = sum(projections)/sum(mass.values())
    forward = (2*(x*x+w*w)-1, 2*(x*y+z*w), 2*(x*z-y*w))
    return [speed, math.atan2(forward[1], math.hypot(forward[0], forward[2]))]


def crossings(delta, t):
    values = delta[t-2:t+1]
    if len(values) != 3 or None in values:
        return [False]*3
    speed = all(x > .2 for x, _ in values)
    pitch = all(y > .1 for _, y in values)
    return [speed, pitch, speed and pitch]


def close_pair(found, actual):
    if actual is None:
        assert found is None
        return
    assert type(found) is list and len(found) == len(actual) == 2
    assert all(type(v) is float and abs(v-u) <= 1e-7 for v, u in zip(found, actual, strict=True))


def foot_set(snap):
    names = [a+"_"+b+"_foot" for a in ("front", "rear") for b in ("left", "right")]
    obs = snap["state"]["ordered_contact_observations"]
    assert [c["contact_site_id"] for c in obs] == names
    assert all(type(c["presence"]) is bool and c["presence"] is c["bears_support"] for c in obs)
    return [i for i, c in enumerate(obs) if c["bears_support"]]


def trace(root, packet):
    file = root/("cycle-"+packet["cell_id"]+".jsonl")
    assert file.resolve(strict=True).parent == root.resolve(strict=True)
    return replay(root, packet, file)


def replay(root, packet, file):
    n, cell = packet["decisions"], packet["cell_id"]
    assert root.name == packet["attempt_id"]
    folder = root/("motion-"+cell)
    solids = packet["morphology"]["morphology_spec"]["bodies"]
    mass = {b["body_id"]: b["mass_kg"] for b in solids}
    assert len(mass) == len(solids) == 9 and all(x > 0 and math.isfinite(x) for x in mass.values())
    assert all(list(b["center_of_mass_local_m"].values()) == [0.]*3 for b in solids)
    normal = packet["continuation"]["program"] == "r7"
    period = 360 if normal else 260
    tilt, samples, differences, first = [], [], [], [None]*3
    trigger = None
    checked = []
    with file.open("rb") as journal:
        for t, line in zip(range(n+1), journal, strict=True):
            native = json.loads((folder/("ask_%04d.json" % t)).read_bytes())
            assert native["attempt"] == root.name and native["cell_id"] == cell
            snap = native["snapshot"]
            previous = hashlib.sha256((folder/("reply_%04d.json" % (t-1))).read_bytes()).hexdigest() if t else ""
            assert t == snap["tick"] and snap["consumed_reply_sha256"] == previous
            row = json.loads(line)
            assert len(row) == 7 and identity(row[:3]) == identity([t, previous, foot_set(snap)])
            reading = delta = None
            if t < (1440 if packet.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1") else n):
                torso, = [q["orientation_xyzw"] for q in snap["snapshot"]["ordered_bodies"] if q["body_id"] == "torso"]
                tilt.append(t >= 182 and 1.-2.*(torso["x"]**2+torso["z"]**2) < math.cos(.2))
                if trigger is None and t >= 184 and all(tilt[-3:]):
                    trigger = t
                if normal or trigger is None or t <= trigger:
                    reading = project(snap, mass)
                    assert t == len(samples)
                    samples.append(reading)
                    if t >= 520:
                        past = samples[t-period]
                        delta = [past[0]-reading[0], reading[1]-past[1]]
            differences.append(delta)
            for j, passed in enumerate(crossings(differences, t)):
                if passed and first[j] is None:
                    first[j] = t
            close_pair(row[3], reading)
            close_pair(row[4], delta)
            assert identity(row[5:]) == identity([first, trigger])
            checked.append(row)
    return checked


def outcome(when, deadline, known):
    if not known:
        return "unidentified"
    if when is None:
        return "absent"
    if when < deadline-260:
        return "early"
    return "usable" if when <= deadline-24 else "late"


def acquisition(records, trigger):
    if trigger is None or records[trigger][2] != [0, 3]:
        return None
    for k in range(trigger+1, len(records)-1):
        if records[k][2] != [0, 3]:
            return k if records[k][2] == [0, 2, 3] else None
    return None


def reconstruct_events(traces, motion, route):
    n = 1200 if route else 1440
    assert len(traces) == (8 if route else 32)
    assert all(len(seq) == n+1 for seq in traces.values())
    pairs, used = [], []
    controls = {tuple(x["cells"][1:]): x for x in motion["warning"]["matched"]}
    for item in motion["matched"]:
        original, returned, active = item["cells"]
        old = controls[original, returned]
        ref = old["cells"][0]
        names = [ref, original, returned, active]
        used.extend(names)
        negative, primary, second, third = (traces[k] for k in names)
        common = item["common"]
        assert [acquisition(series, series[-1][6]) for series in (second, third)] == item["acquisitions"]
        deadline = item["acquired"]
        same = (common is not None and old["common"] == common and 522 <= common < n
                and all(u[2:] == v[2:] == w[2:] for u, v, w in zip(
                    primary[:common+1], second[:common+1], third[:common+1], strict=True)))
        known = bool(same and old["identified"] and item["identified"] and deadline is not None
                     and item["acquisitions"] == [deadline, deadline] and deadline in range(common+1, n))
        if not route:
            score = old["assessment"]
            known = bool(known and score["attributable"] and item["warning_tilt_first"]
                         and score["original"]["screen"]["reference_verdicts"] == ["eligible", "eligible"]
                         and score["original"]["full"]["reference_verdicts"] == ["eligible", "eligible"])
        alert, control = primary[-1][5], negative[-1][5]
        speed = None if alert[0] is None else primary[alert[0]]
        pairs.append(dict(cells=names, common=common, acquired=deadline, shared_prefix=same, identified=known,
                          first=alert, reference=control, feet=speed[2] if speed else None,
                          speed_loss=speed[4][0] if speed else None,
                          lead_commands=None if route else [None if w is None or deadline is None else deadline-w
                                                            for w in alert],
                          labels=None if route else [outcome(x, deadline, known) for x in alert],
                          quiet=None if route else [t is None for t in control]))
    assert sorted(used) == sorted(traces)
    timing = {}
    ok = (all(p["identified"] for p in pairs) and motion["all_delivered"]
          and not motion["observed_before_response"] and motion["all_switched"])
    if not route:
        for i, tag in enumerate(["speed", "angle", "simultaneous"]):
            passed = [pair["labels"][i] for pair in pairs]
            alerts = [pair["reference"][i] for pair in pairs]
            quiet = alerts.count(None)
            timing[tag] = dict(positive=dict(Counter(passed)), quiet=quiet, nuisance=len(pairs)-quiet,
                               timing_lead=ok and passed == ["usable"]*8 and alerts == [None]*8)
    epochs = [row for records in traces.values() for row in records if row[4] is not None]
    complete = (route and ok and motion["route_ready"] and any(row[5][0] is None for row in epochs)
                and any(p["first"][0] is not None for p in pairs))
    return dict(coverage=complete, rows=sum(map(len, traces.values())), comparisons=len(epochs),
                scores=timing, pairs=pairs, speed_lead=None if route else timing["speed"]["timing_lead"],
                policy_changed=False, walking_authority=False)


def certify(directory, packets, logs, rows, owner, route, traces):
    original = {k: v for k, v in owner["result"].items() if k != "cycle"}
    motion = verify_motion(directory, packets, logs, rows, dict(owner, result=original), route, traces)
    assert {p.name for p in directory.glob("cycle-*.jsonl")} == {"cycle-"+k+".jsonl" for k in packets}
    streams = {name: trace(directory, p) for name, p in packets.items()}
    decision = dict(motion, cycle=reconstruct_events(streams, motion, route))
    assert identity(decision) == identity(owner["result"])
    return decision
