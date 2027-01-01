"""Independently replay the projection, transient response and contact history."""

import hashlib
import math
import struct

from check_creature_jolt_lean_inputs import binding
from check_creature_stride_transfer_replay import windows
from creature_feedback_replay import identity
from creature_stride_repeat_action import Cell


def first_warning(angles):
    assert len(angles) == 300 and all(type(v) is float and 0 <= v <= math.pi for v in angles)
    high = {j for j in range(182, 300) if angles[j] > .05
            and angles[j] + 2 * (angles[j] - angles[j-12]) > .20}
    return next((t for t in range(184, 300) if {t, t-1, t-2} <= high), None)


def inclination(frame):
    q, = [v["q"] for v in frame["segments"] if v["id"] == "torso"]
    if isinstance(q, dict):
        q = [q[k] for k in "xyzw"]
    assert len(q) == 4 and math.isfinite(math.hypot(*q)) and abs(sum(t*t for t in q) - 1.) < 1.e-4
    return math.acos(max(-1., min(1., 1. - 2.*(q[0]*q[0] + q[2]*q[2]))))


def support(frames, start):
    if start is None:
        return None
    masks, angles = [], []
    for frame in frames[start+1:min(len(frames), start+61)]:
        # observed() separately checks these contacts against each native body.
        contacts = [f["contact"]["bears_support"] for f in frame["feedback"]]
        assert len(contacts) == 4 and all(type(x) is bool for x in contacts)
        masks.append(int("".join("1" if x else "0" for x in reversed(contacts)), 2))
        angles.append(inclination(frame))
    return dict(masks=masks, count=len(masks), feet=[sum((m >> i) & 1 for m in masks) for i in range(4)],
                cue_tilt=inclination(frames[start]), peak_tilt=max(angles), end_tilt=angles[-1])


class Replay(Cell):
    def check_observation(self, observation):
        x = super().check_observation(observation)
        if self.amplitude is not None:
            x["command"]["gait_family_id"] = "lateral_wave"
            x["command"]["gait_amplitude"] = self.amplitude
        return x

    def proposal_input(self, core, request, baseline):
        original = super().proposal_input(core, request, baseline)
        if not self.pulse:
            return original
        assert original["expected_model_id"] == "joint_population_27"
        limits = original["safety_envelope"]["ordered_actuator_limits"]
        assert len(limits) == 8
        assert all((r["maximum_absolute_correction_rad_s"], r["maximum_slew_per_step_rad_s"]) == (.25,.02)
                   for r in limits)
        self.before = original
        targets = {p + "_" + s + "_knee_motor": .25 if s == "left" else -.25
                   for p in ("front", "rear") for s in ("left", "right")}
        definition = dict(trained=False, kind="bounded_knee_brace_v1", knee_rad_s=targets,
                          base_sha256=original["expected_model_sha256"])
        return {**original, "expected_model_id":"support_brace_27",
                "expected_model_sha256":core.canonicalize_json(definition)["sha256"],
                "expected_provider_version":"untrained_knee_brace_v1"}

    def proposal_output(self, core, packet):
        proposal = super().proposal_output(core, self.before if self.pulse else packet)
        if self.pulse:
            # Preserve the hip entries and verify the semantic order independently.
            for i, name in enumerate(("front_left", "front_right", "rear_left", "rear_right")):
                entry = proposal["ordered_corrections"][2*i + 1]
                assert entry["actuator_id"] == name + "_knee_motor"
                entry["canonical_velocity_delta_rad_s"] = (-1)**i / 4.
            proposal.update(request_sha256=core.canonicalize_json(packet)["sha256"],
                            diagnostics=["untrained signed knee brace on the neutral wave"])
            for field in ("model_sha256", "model_id", "provider_version"):
                proposal["provenance"][field] = packet["expected_" + field]
        return proposal


def annotate(p, frames, views, core):
    n = p["decisions"]
    assert len(frames) == len(views) == n+1 and n in (300,1440)
    assert [f["tick"] for f in frames] == list(range(n+1))
    spec = p["continuation"]
    start = first_warning([inclination(f) for f in frames[:300]])
    initial, change = spec["program"], spec["action"]
    assert initial in ("v187","r7") and change in ("keep","plant","brace")
    for tick, dst in enumerate(views[:-1]):
        cue = start if start is not None and tick >= start else None
        dst["early_lean"] = (cue,initial,change)
    # Summarize measured outcomes separately. The policy reads no future frames.
    views[-1]["support_window"] = support(frames, start)
    return Replay(core, binding(p), seed=1062259)


def reenact(ctrl, event, k, state, support, kin, view):
    cue, initial, rule = view["early_lean"]
    assert state["semantic_step"] == k and (cue is None or 184 <= cue <= min(k,299))
    assert ctrl.variant == (None if initial == "r7" else 187)
    expected = "lateral_wave" if k < 181 or initial == "r7" else "discovery_stride_260_420_9"
    ctrl.amplitude, ctrl.pulse = None, False
    if rule != "keep" and cue is not None and k < cue+112:
        expected = "lateral_wave"
        if k < cue+48:
            ctrl.amplitude, ctrl.pulse = 0., rule == "brace"
        else:
            # Fractions over 64 are exact, including the final unit command.
            step = k - cue - 47
            ctrl.amplitude = (192 - 2*step) * step**2 / 262144
    command = event["command"]["request"]["command"]
    assert command["gait_family_id"] == expected
    if ctrl.amplitude is not None:
        assert command["gait_amplitude"] == ctrl.amplitude
    view["schedule"] = hashlib.sha256(identity([command])).hexdigest()
    view["observed_input"] = hashlib.sha256(identity([state,support,kin])).hexdigest()


def switches(views, case):
    series = [x["early_lean"] for x in views[:-1]]
    cue, start, change = series[-1]
    n = len(series)
    assert n in (300,1440) and "early_lean" not in views[-1]
    for t, (stamp, original, rule) in enumerate(series):
        assert (original,rule) == (start,change)
        assert stamp == (None if cue is None or t < cue else cue)
    first = None if change == "keep" else cue
    total = 0 if first is None else n - first
    held = min(48,total)
    end = "lateral_wave" if start == "r7" or 0 < total <= 112 else "discovery_stride_260_420_9"
    expected = dict(cue=cue, first=first, initial=start, action=change, terminal=end,
                    neutral=held, rise=min(64,total-held), braced=held if change == "brace" else 0,
                    support=views[-1]["support_window"])
    assert identity(expected) == identity(case["activation"])
    return expected


def histories(left, right, first, second, n):
    from creature_feedback_replay import STATE, COMMAND
    perceptions = STATE + ("position",)
    issued = COMMAND + ("schedule","observed_input")
    fields = perceptions + issued
    assert len(left)==len(right)==n+1
    earliest = dict.fromkeys(fields)
    tick, different = None, []
    for t, (l,r) in enumerate(zip(left, right, strict=True)):
        assert set(l)==set(r)==(set(fields) if t<n else set(perceptions))
        for key in l:
            if l[key]!=r[key] and earliest[key] is None:
                earliest[key]=t
        if t<n:
            def value(word):
                assert type(word) is int and 0<=word<=0xffffffff
                f, = struct.unpack("<f", word.to_bytes(4,"little"))
                assert math.isfinite(f)
                return f
            a, b = l["host_words"], r["host_words"]
            assert len(a)==len(b)==8
            joint_ids = [j for j in range(8) if value(a[j])!=value(b[j])]
            if tick is None and joint_ids:
                tick, different = t, joint_ids
    assert set(first)==set(second)=={"command","observation","motion","parameter","result","contact"}
    raw = {}
    for field in first:
        a,b = first[field],second[field]
        assert len(a)==len(b)==n+(field not in ("observation","command"))
        raw[field] = next((t for t in range(len(a)) if a[t]!=b[t]),None)
    for data, stream in ((left,first),(right,second)):
        assert [point["observed_input"] for point in data[:-1]]==stream["observation"]
    return earliest, raw, tick, different


def verify_link(a, b, logs, rows, traces, route, affected, instrumented):
    from creature_feedback_replay import COMMAND
    n = 300 if route else 1440
    first, raw, tick, joints = histories(logs[a],logs[b],traces[a],traces[b],n)
    l,r = rows[a], rows[b]
    cue = l["activation"]["cue"]
    other = r["activation"]["cue"]
    assert l["activation"]["first"] is None and r["activation"]["first"]==other
    assert l["activation"]["action"]=="keep" and b.endswith("_"+r["activation"]["action"])
    assert l["activation"]["initial"]==r["activation"]["initial"]
    prior = []
    stop = n if cue is None else cue
    for field, time in {**first, **{"native."+k:t for k,t in raw.items()}}.items():
        if time is None:
            continue
        if time<stop or (time==stop and field not in COMMAND+("schedule","native.command")):
            prior.append(field)
    changed = affected and not prior and tick is not None and {tick,cue,other,raw["command"],first["schedule"]}=={tick}
    preserved = not affected and cue is None and other is None and not prior and identity(l["stride"])==identity(r["stride"])
    marks = {}
    for phase in (["route"] if route else ["screen","full"]):
        base = l["stride"][phase]
        trial = r["stride"][phase]
        start, end = base["first_at_600hz"], trial["first_at_600hz"]
        tilted = (changed and start is not None and start in range(5*cue+1,1501)
                  and ["tilt",None] in base["ties"])
        cleared = (trial["verdict"],trial["screen"]["unknown"]) == (
            ("eligible",[]) if instrumented else ("unknown",["nonzero_force"]))
        survived = tilted and end is None and cleared
        marks[phase] = dict(original=start,response=end,early_tilt_repeated=tilted,
                            no_new_veto=survived,forward=survived and not route and trial["positive"],
                            veto_shift_at_600hz=end-start if None not in (start,end) else None)
    return dict(control=a,response=b,affected=affected,cue=cue,response_cue=other,first=first,native=raw,
                numerical=tick,joints=joints,earlier=sorted(prior),identified=changed,protected=preserved,windows=marks)


def certify(directory, packets, logs, rows, owner, route, traces):
    from creature_signed_reconstruction import validate_pairs
    dec = owner["result"]
    assert type(route) is bool and len(packets)==(24 if route else 96)
    assert set(packets)==set(logs)==set(rows)==set(owner["observations"])
    validate_pairs(directory,packets,owner["observations"],traces,dec["between_builds"])
    links = []
    for b,p in packets.items():
        if b.endswith("_keep"):
            continue
        prefix, change = b.rsplit("_",1)
        assert change in ("brace","plant") and p["continuation"]["action"]==change
        a = prefix+"_keep"
        # The paired names and treatment labels must be the only packet changes.
        keep = dict(p,cell_id=a,continuation=dict(p["continuation"],action="keep"))
        assert identity(keep)==identity(packets[a])
        affected = "_2_1_7_0_" in b
        pair = verify_link(a,b,logs,rows,traces,route,affected,"jolt_meter" in p)
        if change == "brace" and affected:
            other = prefix + "_plant"
            _, _, first, indexes = histories(logs[other],logs[b],traces[other],traces[b],p["decisions"])
            cue = pair["cue"]
            distinct = (cue is not None and first in range(cue, cue+48)
                        and bool(indexes) and set(indexes) <= {1,3,5,7})
            pair["knee"] = dict(tick=first, joints=indexes, separated=distinct)
            pair["identified"] = pair["identified"] and distinct
            for phase in pair["windows"].values():
                for field in ("early_tilt_repeated","no_new_veto","forward"):
                    phase[field] = phase[field] and distinct
        links.append(pair)
    selected = [x for x in links if x["affected"]]
    restored = [x for x in links if not x["affected"]]
    assert len(selected)==(8 if route else 16) and len(restored)==(8 if route else 48)
    delivered = all(y["delivery"] for y in rows.values())
    switched = all(y["identified"] for y in selected)
    conflict = any(y["earlier"] for y in selected)
    ready = result = None
    if route:
        ready = (delivered and switched and not conflict and all(y["windows"]["route"]["early_tilt_repeated"] for y in selected)
                 and all(y["protected"] for y in restored))
    else:
        alternatives = {}
        for mode in ("brace","plant"):
            chosen = [y for y in selected if y["response"].endswith("_"+mode)]
            guards = [y for y in restored if y["response"].endswith("_"+mode)]
            assert (len(chosen),len(guards))==(8,24)
            sensed = sum(y["identified"] for y in chosen)
            intact = sum(y["protected"] for y in guards)
            counts = {name:sum(y["windows"][name]["forward"] for y in chosen) for name in ("screen","full")}
            alternatives[mode] = dict(targets=8,identified=sensed,guards=24,preserved=intact,
                forward_without_observed_veto=counts,lead=intact==24 and sensed==8 and sum(counts.values())==16)
        result = dict(alternatives=alternatives,lead=any(x["lead"] for x in alternatives.values()))
    expected = dict(worlds=len(logs),controls=sum(len(x)-1 for x in logs.values()),route=route,comparisons=links,
                    between_builds=dec["between_builds"],all_delivered=delivered,observed_before_response=conflict,
                    all_switched=switched,route_ready=ready,assessment=result,confirmed_gain=False,
                    physical_acceptance_authority=False,training_data_authority=False,release_authority=False)
    assert identity(expected)==identity(dec)
    return expected
