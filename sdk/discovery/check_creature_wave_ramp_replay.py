"""Reconstruct the two return schedules, clocks and intervention independently."""

from collections import Counter

from check_creature_cycle_watch_replay import trace
from check_creature_wave_ramp_inputs import Cell, binding
import check_creature_lean_return_replay as original
# Both the serial audit and the four workers call windows on the selected module.
from check_creature_lean_return_replay import windows as windows
from check_creature_wave_tail_replay import annotate, persistence, reconstruct_match
import check_creature_stride_transfer_replay as prior
from creature_feedback_replay import identity


def reconstruct(packet, samples, case):
    binding(packet)
    size = packet["decisions"]
    assert type(size) is int and size in (1560, 2160) and len(samples) == size + 1
    assert "solved_motors" not in case and samples[0]["consumed_reply_sha256"] == ""
    for t, frame in enumerate(samples):
        assert type(frame["tick"]) is int and frame["tick"] == t and "solved_motors" not in frame
        if t:
            value = frame["consumed_reply_sha256"]
            assert type(value) is str and len(value) == 64 and not set(value) - set("0123456789abcdef")
    return None


def clocks(alert, n):
    assert type(n) is int and n in (1560, 2160)
    items = set(prior.CHECK) | {1440, 1559, 1620, 1799, 1800, 1980, 2159}
    if alert is not None:
        assert type(alert) is int and 522 <= alert < 1440
        items.update(alert+t for t in (0, 1, 12, 31, 32, 62, 63, 64, 94, 95, 96))
    return tuple(sorted(t for t in items if t < n))


def request_id(role, tick, start, other=False):
    assert role in ("ramp", "neutral", "r7")
    if role == "r7":
        return 187 if other and tick < 1440 else None
    if start is None or start > tick:
        return None if other or tick >= 1440 else 187
    selected = ("neutral" if role == "ramp" else "ramp") if other else role
    return selected, start


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core):
    assert type(ctrl) is Cell and ctrl.opening == 7
    role, alert = p["continuation"]["program"], view["alert"]
    assert alert is None or type(alert) is int and 522 <= alert <= tick and alert < 1440
    assert ctrl.variant == request_id(role, max(0, tick-1), alert)
    ctrl.variant = request_id(role, tick, alert)
    ctrl.probes = clocks(alert, p["decisions"])
    cmd = event["command"]["request"]["command"]
    assert (cmd["gait_family_id"], cmd["gait_amplitude"]) == Cell.select_command(7, ctrl.variant, tick)
    prior.reenact(p, ctrl, event, tick, state, support, kinematics, view, core, probes=ctrl.probes, bind=binding)


def switches(views, record):
    n = len(views)-1
    assert n in (1560, 2160) and "alert" not in views[-1]
    observed = [r["alert"] for r in views[:-1]]
    first = next((i for i,v in enumerate(observed) if v is not None), None)
    assert observed == ([None]*n if first is None else [None]*first + [first]*(n-first))
    checks = [row["probe"] for row in views if "probe" in row]
    assert tuple(x["tick"] for x in checks) == clocks(first, n)
    changed = [p["tick"] for p in checks if p["changed"]]
    result = dict(alert=first, probes=checks, changed=changed, screen=any(180 < v < 520 for v in changed),
                  extension=any(v >= 520 for v in changed) if n == 2160 else None)
    assert identity(result) == identity(record["activation"])
    return result


def score_pair(rows, links, controls, match):
    _, quick, slow = match["cells"]
    valid = match["identified"]
    x, y = [persistence(rows[k], controls, links[k], valid, match["common"]) for k in (quick, slow)]
    a, b = (v["windows"]["screen"] for v in (x, y))
    shared = (valid and a["verdict"] == b["verdict"] == "gain"
              and a["active_distance_m"] == b["active_distance_m"])
    fast, wait = [rows[k]["stride"]["full"] for k in (quick, slow)]
    known = shared and fast["verdict"] == wait["verdict"] == "eligible"
    margin = wait["displacement_m"]-fast["displacement_m"] if known else None
    chosen = why = None
    if shared and x["verdict"] == "gain" and (wait["verdict"] == "miss" or known and margin < 0.):
        chosen, why = "ramp", "distance" if known else "veto"
    if shared and y["verdict"] == "gain" and (fast["verdict"] == "miss" or known and margin > 0.):
        chosen, why = "neutral", "distance" if known else "veto"
    return dict(ramp=x, neutral=y, contrast=dict(shared=shared, neutral_minus_ramp_m=margin,
                                                   preference=chosen, reason=why))


def collect(packets, logs, rows, owner, route):
    n = 1560 if route else 2160
    assert set(packets) == set(rows) == set(logs) == set(owner["observations"])
    assert len(rows) == (6 if route else 24) and all(len(v) == n+1 for v in logs.values())
    links, matches, signed = [], [], []

    def seen(left, right, kind):
        first = original.first_seen(logs[left], logs[right])
        links.append(dict(left=left, right=right, comparison=kind, first=first))
        return first

    for b,s in ([(2,0), (2,1)] if route else [(2,0), (2,1), (4,0), (4,1)]):
        prefix = f"rapier_parry_{b}_1_7_{s}_"
        controls = [prefix+"r7_0"] if route else [prefix+"r7_0", prefix+"r7_1"]
        results = []
        for j, ref in enumerate(controls):
            triple = [ref, prefix+"ramp_"+str(j), prefix+"neutral_"+str(j)]
            changes = [seen(ref, triple[1], "program"), seen(triple[1], triple[2], "response")]
            if j:
                for name in triple:
                    seen(name[:-1]+"0", name, "copies")
            item = reconstruct_match(triple, rows, logs, changes, route)
            if not route:
                item["assessment"] = score_pair(rows, logs, [rows[k] for k in controls], item)
                results.append(item["assessment"])
            matches.append(item)
        if not route:
            case = dict(body=b, sign=s, references=controls)
            for name in ("ramp","neutral"):
                pair = [p[name]["verdict"] for p in results]
                grade = "miss" if "miss" in pair else "gain" if pair == ["gain","gain"] else "unknown"
                case[name] = dict(repetitions=pair, verdict=grade)
            a,both = (p["contrast"]["preference"] for p in results)
            case["preference"] = a if a == both else None
            signed.append(case)
    ok = all(v["delivery"] for v in rows.values())
    covered = all(v["identified"] for v in matches)
    repeats = [item["first"] for item in links if item["comparison"] == "copies"]
    assert len(repeats) == (0 if route else 12)
    same = all(set(values.values()) == {None} for values in repeats)
    assessment = None
    if not route:
        tally = {role:dict(Counter(item[role]["verdict"] for item in signed)) for role in ("ramp","neutral")}
        persists = {name: ok and same and covered and counts.get("gain") == 4 for name, counts in tally.items()}
        pick = {item["preference"] for item in signed}
        unique = next(iter(pick)) if len(pick) == 1 else None
        assessment = dict(cases=signed, counts=tally, persists=persists,
                          uniform_preference=unique if persists.get(unique) else None)
    decision = dict(worlds=len(rows), controls=n*len(rows), route=route, comparisons=links, matched=matches,
                    all_delivered=ok, observed_before_response=any(v["earlier_difference"] for v in matches),
                    all_switched=all(v["stride_delivered"] for v in matches), assessment=assessment,
                    coverage=covered, copies_agree=None if route else same, route_ready=route and ok and covered,
                    confirmed_gain=False, training_data_authority=False, automatic_adoption=False, walking_authority=False,
                    equivalence_authority=False, physical_acceptance_authority=False, release_authority=False)
    assert identity(decision) == identity(owner["result"])
    return decision


def certify(directory, packets, logs, rows, owner, route, traces):
    assert not traces and len(list(directory.glob("cycle-*.jsonl"))) == len(packets)
    for key, packet in packets.items():
        assert packet["schema_version"] == "locolemotion_wave_ramp_input_v1"
        latch = rows[key]["activation"]["alert"]
        history = trace(directory, packet)
        assert len(history) == packet["decisions"]+1 and history[-1][5][0] == latch
        assert all(x[5][0] == (latch if latch is not None and i >= latch else None) for i,x in enumerate(history))
    return collect(packets, logs, rows, owner, route)
