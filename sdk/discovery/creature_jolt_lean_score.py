"""Contrast each response with fresh motion from its own unchanged program."""

import hashlib

from creature_batch import require
from creature_command_packet import encode
from creature_feedback_observation import differences
from creature_jolt_lean import PROJECTS, label, schedule
from creature_jolt_measurement import compare_streams
from creature_signed_comparison import field_at, value_difference
from run_creature_host_caps import ARCHIVE

MOTOR = ("baseline", "proposal", "applied", "canonical", "delivered", "host_words", "schedule")


def numeric(a, b):
    # A changed sign of zero alone cannot identify a different motor request.
    require(len(a)==len(b)==8 and all(type(x) is int and 0<=x<2**32 and (x & 0x7f800000)!=0x7f800000
                                      for row in (a,b) for x in row), "Expected eight finite Jolt words")
    return [i for i,(x,y) in enumerate(zip(a,b)) if x!=y and ((x|y)&0x7fffffff)]


def compare(a, b, signals, left, right, target, metered, route):
    u, v = signals[a], signals[b]
    state = differences({k:l for k,l in u.items() if k!="timeline"}, {k:l for k,l in v.items() if k!="timeline"})
    n = 300 if route else 1440
    require(len(u["timeline"])==len(v["timeline"])==n+1 and len(u["host_words"])==len(v["host_words"])==n,
            "Unexpected Jolt comparison length")
    direct = dict.fromkeys(("motion", "contact", "parameter", "command", "observation", "result"))
    for t,(p,q) in enumerate(zip(u["timeline"], v["timeline"], strict=True)):
        keys = set(direct) if t<n else set(direct)-{"observation","command"}
        require(set(p)==set(q)==keys, "Missing Jolt observation")
        for key in keys:
            if direct[key] is None and p[key]!=q[key]:
                direct[key] = t
    cue = left["activation"]["cue"]
    other = right["activation"]["cue"]
    start = next(((t, delta) for t, (l,r) in enumerate(zip(u["host_words"],v["host_words"],strict=True))
                  if (delta:=numeric(l,r))), (None, []))
    boundary = cue if cue is not None else n
    early = [tag for tag,t in state.items() if t is not None and t < boundary+int(tag not in MOTOR)]
    early += ["native."+tag for tag,t in direct.items() if t is not None and t < boundary+int(tag!="command")]
    first = right["activation"]["first"]
    delivered = (target and not early and cue is not None and cue==other==first==state["schedule"]==start[0]
                 and direct["command"]==cue)
    guard = (not target and cue is None and other is None and not early and first is None
             and encode(left["stride"])==encode(right["stride"]))
    windows = {}
    for key in (("route",) if route else ("screen","full")):
        baseline = left["stride"][key]
        trial = right["stride"][key]
        t0, t1 = baseline["first_at_600hz"],trial["first_at_600hz"]
        lost = (delivered and t0 is not None and 5*cue<t0<=1500 and ["tilt",None] in baseline["ties"])
        clean = trial["screen"]["unknown"] == ([] if metered else ["nonzero_force"])
        survived = (lost and t1 is None and clean and trial["verdict"]==("eligible" if metered else "unknown"))
        walking = (not route and survived and trial["positive"])
        windows[key] = dict(original=t0, response=t1, veto_shift_at_600hz=None if None in (t0,t1) else t1-t0,
                            early_tilt_repeated=lost, no_new_veto=survived, forward=walking)
    return dict(control=a, response=b, affected=target, cue=cue, response_cue=other, first=state, native=direct,
                numerical=start[0], joints=start[1], earlier=sorted(early), identified=delivered,
                protected=guard, windows=windows)


def extra_action(plant, brace, cue):
    # A different program name cannot identify an extra knee response. Only
    # the first numerical motor change counts, before feedback can compound it.
    for t, (left, right) in enumerate(zip(plant, brace, strict=True)):
        joints = numeric(left, right)
        if joints:
            return dict(tick=t, joints=joints, separated=cue is not None and cue <= t < cue+48
                        and all(j % 2 == 1 for j in joints))
    return dict(tick=None, joints=[], separated=False)


def evaluate(packets, observed, signals, route):
    order = list(schedule(route))
    names = [label(*q) for q in order]
    n = 300 if route else 1440
    require(type(route) is bool and len(names)==len(set(names))==(24 if route else 96)
            and names==[p["cell_id"] for p in packets] and set(names)==set(observed)==set(signals)
            and all(p["decisions"]==n and p["attempt_id"]==packets[0]["attempt_id"] for p in packets),
            "Incomplete Jolt history")
    links = []
    for image,body,side,program,copy,action in order:
        if action=="keep":
            continue
        a,b = [label(image,body,side,program,copy,x) for x in ("keep",action)]
        pair = compare(a,b,signals,observed[a],observed[b],body==2 and side==0,image==PROJECTS[1],route)
        if action == "brace" and pair["affected"]:
            other = label(image,body,side,program,copy,"plant")
            pair["knee"] = extra_action(signals[other]["host_words"], signals[b]["host_words"], pair["cue"])
            if not pair["knee"]["separated"]:
                pair["identified"] = False
                for window in pair["windows"].values():
                    window.update(early_tilt_repeated=False, no_new_veto=False, forward=False)
        links.append(pair)
    target = [v for v in links if v["affected"]]
    protection = [v for v in links if not v["affected"]]
    require(len(target)==(8 if route else 16) and len(protection)==(8 if route else 48), "Missing Jolt pairs")
    all_delivered = all(v["delivery_eligible"] for v in observed.values())
    early = any(v["earlier"] for v in target)
    changed = all(v["identified"] for v in target)
    ready = result = None
    if route:
        ready = (all_delivered and changed and not early
                 and all(v["windows"]["route"]["early_tilt_repeated"] for v in target)
                 and all(v["protected"] for v in protection))
    else:
        alternatives = {}
        for role in ("plant","brace"):
            acted = [v for v in target if v["response"].endswith("_"+role)]
            other = [v for v in protection if v["response"].endswith("_"+role)]
            require(len(acted)==8 and len(other)==24, "Incomplete response")
            preserved = all(v["protected"] for v in other)
            # Stock acts only as a veto. Its impulse remains unknown.
            endpoints = {phase:sum(x["windows"][phase]["forward"] for x in acted)
                         for phase in ("screen","full")}
            alternatives[role] = dict(targets=8, identified=sum(x["identified"] for x in acted),
                                      guards=24, preserved=sum(x["protected"] for x in other),
                                      forward_without_observed_veto=endpoints,
                                      lead=preserved and min(endpoints.values())==8)
        result = dict(alternatives=alternatives, lead=any(v["lead"] for v in alternatives.values()))
    return dict(worlds=len(packets), controls=len(packets)*n, route=route, comparisons=links,
                all_delivered=all_delivered, observed_before_response=early, all_switched=changed,
                route_ready=ready, assessment=result, confirmed_gain=False,
                physical_acceptance_authority=False, training_data_authority=False, release_authority=False)


def decision(packets, observed, signals, route):
    result = evaluate(packets, observed, signals, route)
    traces = {k:v["timeline"] for k,v in signals.items()}
    pairs = compare_streams(packets, traces, len(packets)//2)
    directory = ARCHIVE / packets[0]["attempt_id"]
    require(directory.resolve().parent == ARCHIVE.resolve(), "Unexpected owner")
    n = packets[0]["decisions"]
    for pair in pairs:
        for channel, event in pair["first"].items():
            if event is None:
                continue
            sides = []
            for role in ("stock","instrumented"):
                key = pair[role]
                v = field_at(directory / ("motion-"+key), observed[key], channel, event["tick"], n)
                require(hashlib.sha256(encode(v)).hexdigest()==event[role], "Changed Jolt signal")
                sides.append(v)
            event["detail"] = value_difference(*sides)
    return dict(result, between_builds=pairs)
