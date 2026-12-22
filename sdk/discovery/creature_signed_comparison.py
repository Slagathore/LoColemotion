"""First differences and measured agreement on the exact signed host roster."""
from itertools import combinations
import hashlib
import json

from creature_batch import require
from creature_command_packet import encode
from creature_command_sources import checked
from creature_feedback_observation import differences
from creature_jolt_measurement import compare_streams
from creature_signed_agreement import ALL, compare
from run_creature_host_caps import D, ARCHIVE, ROOT, load


OBS = ("height", "angle", "rate", "ground", "orientation")


def field_at(folder, case, channel, tick, horizon):
    if channel == "result":
        rejected = sorted(k for k, entries in case["delivery"]["failed"].items() if any(tick == t for t,_ in entries))
        missed = sorted(k for k, x in case["screen"]["failures"].items() if x[0] == tick)
        return [rejected, missed, case["screen"]["disposition"] if tick == horizon else None]
    if channel in ("observation","command"):
        with (folder / "control.jsonl").open("rb") as source:
            for _ in range(tick):
                next(source)
            line = json.loads(next(source))
        v, w = line["command"], line["reply"]
        if channel == "observation":
            return [v["request"]["state"], v["stability"], v["kinematics"]]
        return [v["resolution"], w["canonical"], w["targets"], w["words"]]
    state = load(folder / f"ask_{tick:04d}.json")["snapshot"]
    parts = state["segments"]
    if channel == "contact":
        return [[[s[j] for j in ("id","ground","count")] for s in parts], state["feedback"]]
    axes = state["hinges"]
    if channel == "motion":
        return [[[s[j] for j in ("id","p","q","v","w")] for s in parts],
                [[s[j] for j in ("id","angle","rate")] for s in axes]]
    require(channel == "parameter", "Unknown Jolt series")
    return [[a[k] for k in ("id","enabled","cap","limits","velocity")] for a in axes]


def value_difference(left, right):
    """Return the first unequal leaf in canonical order, distinguishing the two signs of zero."""
    path = []
    while type(left) is type(right) and type(left) in (dict,list):
        if isinstance(left, dict):
            if set(left) != set(right):
                return dict(path=path, field="keys", stock=sorted(left), instrumented=sorted(right))
            keys = sorted(left)
        else:
            if len(left) != len(right):
                return dict(path=path, field="length", stock=len(left), instrumented=len(right))
            keys = range(len(left))
        first = next(k for k in keys if encode(left[k]) != encode(right[k]))
        path.append(first)
        left, right = left[first], right[first]
    require(encode(left) != encode(right), "Equal difference witness")
    return dict(path=path, field="value", stock=left, instrumented=right)


def decision(packets, observed, signals, route):
    plan = load(D / "creature_signed_feedback_v2.json")
    n = plan["route_steps" if route else "steps"]
    arms = plan["arms"]
    bodies = plan["pilot_bodies" if route else "bodies"]
    names = [p["cell_id"] for p in packets]
    require(len(names) == plan["route_worlds" if route else "main_worlds"] == len(set(names))
            and set(names) == set(signals) == set(observed), "Missing measured start")
    control = {k:{t:x for t,x in v.items() if t != "timeline"} for k,v in signals.items()}
    traces = {k:v["timeline"] for k,v in signals.items() if "timeline" in v}
    require(len(traces) * 2 == len(names), "Missing Jolt telemetry")
    pairs = compare_streams(packets, traces, len(names)//4)
    directory = ARCHIVE / packets[0]["attempt_id"]
    require(directory.resolve().parent == ARCHIVE.resolve(), "Unexpected owner")
    for pair in pairs:
        for channel, event in pair["first"].items():
            if event is None:
                continue
            sides = []
            for role in ("stock", "instrumented"):
                key = pair[role]
                v = field_at(directory / ("motion-"+key), observed[key], channel, event["tick"], n)
                require(hashlib.sha256(encode(v)).hexdigest() == event[role], "Changed Jolt signal")
                sides.append(v)
            event["detail"] = value_difference(*sides)
    before = False
    links = []

    def check(left, right, task):
        nonlocal before
        a,b = control[left], control[right]
        first = differences(a, b)
        if task == "provider":
            step = first["applied"]
            before |= any(first[k] is not None and (step is None or first[k] <= step) for k in (*OBS, "baseline"))
        if task in ("copy","program"):
            before |= any(first[k] == 0 for k in OBS)
        links.append(dict(left=left, right=right, comparison=task, first=first))

    for b in bodies:
        for s in (0,1):
            def label(h,i):
                return f"{h}_{b}_1_{i}_{s}"
            for h in ALL:
                check(label(h,2), label(h,0), "provider")
                check(label(h,0), label(h,1), "copy")
                for i in arms[3:]:
                    check(label(h,0), label(h,i), "program")
            for i in arms:
                for h,g in combinations(ALL,2):
                    check(label(h,i), label(g,i), "hosts")
    comparison = None
    if not route:
        past = load(checked(ROOT,plan["prior_repeat"]))["all_owners"][1:]
        comparison = compare([observed[k]["signed"] for k in names], [r["episodes"] for r in past], plan["survivors"])
    return dict(worlds=len(names), route=route, controls=len(names)*n, comparisons=links, between_builds=pairs,
                all_delivered=all(v["delivery_eligible"] for v in observed.values()),
                observed_before_response=before, carryover=comparison, confirmed_gain=False,
                training_data_authority=False, automatic_adoption=False, equivalence_authority=False,
                physical_acceptance_authority=False, release_authority=False)
