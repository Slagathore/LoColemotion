"""Reconstruct the measured trigger, issued targets, restart and complete motion comparison."""

import math

from check_creature_cycle_watch_replay import trace, project
from check_creature_neutral_return_inputs import Cell, binding
import check_creature_lean_return_replay as original
from check_creature_lean_return_replay import windows
import check_creature_stride_transfer_replay as prior
from creature_feedback_replay import identity


def reconstruct(packet, samples, case):
    """Bind the complete Rapier role before accepting its absence of Jolt measurements."""
    binding(packet)
    n = packet["decisions"]
    assert type(n) is int and n in (1200, 1440) and len(samples) == n+1
    assert "solved_motors" not in case and samples[0]["consumed_reply_sha256"] == ""
    for t, frame in enumerate(samples):
        assert type(frame["tick"]) is int and frame["tick"] == t and "solved_motors" not in frame
        if t:
            value = frame["consumed_reply_sha256"]
            assert type(value) is str and len(value) == 64 and bytes.fromhex(value).hex() == value
    return None


def annotate(views, samples, n, packet):
    original.annotate(views, samples, n)
    solids = packet["morphology"]["morphology_spec"]["bodies"]
    masses = {body["body_id"]: body["mass_kg"] for body in solids}
    opening = packet["continuation"]["program"] == "r7"
    lag = 360 if opening else 260
    forward = []
    alert = None
    for t in range(n):
        row = views[t]
        if opening or row["alert"] in (None, t):
            assert t == len(forward)
            forward.append(project(samples[t], masses)[0])
            if alert is None and t >= 522 and min(forward[j-lag]-forward[j] for j in range(t-2,t+1)) > .2:
                alert = t
        row["alert"] = alert


def clocks(alert, n):
    times = [t for t in prior.CHECK if t < n]
    if alert is not None:
        times.extend(t for t in (alert, alert+1, alert+12, alert+31, alert+32, alert+63,
                                  alert+94, alert+95, alert+96) if t < n)
    return tuple(sorted(set(times)))


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core):
    assert type(ctrl) is Cell and ctrl.opening == 7
    role, latch = p["continuation"]["program"], view["alert"]
    assert latch is None or type(latch) is int and 522 <= latch <= tick
    prev = None if role == "r7" else 187
    desired = ("neutral", latch) if latch is not None and role == "neutral" else prev
    assert ctrl.variant == (prev if tick == latch else desired)
    ctrl.variant = desired
    ctrl.probes = clocks(latch, p["decisions"])
    request = event["command"]["request"]["command"]
    family, amplitude = Cell.select_command(7, desired, tick)
    assert family == request["gait_family_id"] and amplitude == request["gait_amplitude"]
    prior.reenact(p, ctrl, event, tick, state, support, kinematics, view, core, probes=ctrl.probes, bind=binding)


def switches(views, record):
    n = len(views)-1
    assert n in (1200, 1440) and "alert" not in views[-1]
    first = next((i for i, row in enumerate(views[:-1]) if row["alert"] is not None), None)
    assert all(row["alert"] == (None if first is None or i < first else first) for i, row in enumerate(views[:-1]))
    checks = [row["probe"] for row in views if "probe" in row]
    assert tuple(x["tick"] for x in checks) == clocks(first, n)
    changed = [p["tick"] for p in checks if p["changed"]]
    result = dict(alert=first, probes=checks, changed=changed, screen=any(180 < v < 520 for v in changed),
                  extension=any(v >= 520 for v in changed) if n == 1440 else None)
    assert identity(result) == identity(record["activation"])
    return result


def certify(directory, packets, logs, rows, owner, route, traces):
    result = original.certify(directory, packets, logs, rows, owner, route, traces, neutral=True)
    n = (1200 if route else 1440)
    assert len(list(directory.glob("cycle-*.jsonl"))) == len(packets)
    assert all(p["schema_version"] == "locolemotion_neutral_return_input_v1" for p in packets.values())
    for key, packet in packets.items():
        latch = rows[key]["activation"]["alert"]
        history = trace(directory, packet)
        assert len(history) == n+1 and history[-1][5][0] == latch
        assert all(x[5][0] == (latch if latch is not None and i >= latch else None) for i,x in enumerate(history))
    repeats = [item["first"] for item in result["comparisons"] if item["comparison"] == "copies"]
    assert len(repeats) == (0 if route else 12)
    identical = all(set(values.values()) == {None} for values in repeats)
    runs = []
    for sample in result["matched"]:
        ref, prior_key, key = sample["cells"]
        start = rows[key]["activation"]["alert"]
        ok = sample["identified"] and rows[ref]["activation"]["alert"] is None and start is not None and n-start > 96
        if ok:
            assert start == sample["common"] == rows[prior_key]["activation"]["alert"]
            x = [logs[key][t]["position"][0] for t in [start,start+32,start+96,n]]
            assert all(math.isfinite(point) for point in x)
            a,b,c = [r-l for l,r in zip(x[:-1],x[1:],strict=True)]
        else:
            a = b = c = None
        runs.append(dict(cell=key, covered=ok, neutral_m=a, ramp_m=b, tail_m=c, positive_tail=ok and c>0.))
    covered = sum(q["covered"] for q in runs) == (2 if route else 8)
    if not covered:
        result["route_ready"] = False
    passed = (not route and identical and covered and result["all_delivered"] and
              all(k["verdict"] == "gain" for k in result["assessment"]["cases"]) and
              all(k["positive_tail"] for k in runs))
    result.update(resumption=runs, coverage=covered, copies_agree=None if route else identical,
                  neutral_lead=None if route else passed, walking_authority=False)
    assert identity(owner["result"]) == identity(result)
    return result
