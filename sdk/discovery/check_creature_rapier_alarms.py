"""Recount passive Rapier alarms from validated host samples and replayed replies."""

from collections import defaultdict
import hashlib
import math
from struct import pack, unpack

import json
from pathlib import Path

from creature_feedback_replay import COMMAND, STATE, identity
import creature_signed_reconstruction as transfer


def design(plan):
    d = Path("sdk/discovery")
    target = d/"creature_rapier_warning_design_v1.json"
    assert transfer.digest(target) == "9786ad7e89ef6c4540b08d43f5cb879a45fc36854ee817251be2f83576c5493c"
    frozen = json.loads(target.read_bytes())
    assert identity({k:plan[k] for k in frozen}) == identity(frozen)
    base = transfer.read(Path("."),frozen["signed_transfer"])
    transfer.design(base)
    outcome = transfer.read(Path("."),frozen["delivery_review"])
    review = outcome["summary"]
    assert review["agreement"] and outcome["world_build_count"] == outcome["solver_steps"] == 0
    assert len(outcome["retained"]) == 4 and not outcome["confirmed_gain"]
    assert review["result"]["native_seed"] == plan["seed"] == 1062259
    assert plan["schema_version"] == "locolemotion_rapier_warning_design_v1"
    assert plan["hosts"] == ["rapier_parry"] and plan["measured_hosts"] == plan["hosts"]
    assert plan["ledger_scope"]["engine_scope"] == "rapier" and plan["arms"] == list(range(8))
    assert plan["id"] == "sdk2-rapier-warning-v1" and plan["route"] == "sdk2-rapier-warning-route-v1"
    for k in ("seed","bodies","pilot_bodies","starts","arms","steps","route_steps","condition",
              "frequency","provider","controller_sha256","godot_version","instrumented_version",
              "executables","runtime","reply_policy","witness_policy","eligibility","worker_limit_s",
              "storage_min_gib","reconstruction_limit_s","survivors","opening","opening_result",
              "experiment","godot_dependencies"):
        assert plan[k] == base[k]
    assert plan["gate_only_controls"] == {"rapier_parry":65}
    assert plan["gates"] == base["gates"]+[["rapier-alarms","test_creature_rapier_warning",26]]
    assert len(plan["gates"]) == 47 and sum(x[2] for x in plan["gates"]) == 755
    for tag, worlds, steps in (("route",16,145),("main",32,1440)):
        assert plan[tag+"_worlds"] == worlds and plan[tag+"_controls"] == worlds*steps
    assert plan["independent_reader"] == "sdk/discovery/check_creature_rapier_warning.py"
    required = {f["path"] for f in base["source_pins"]}
    required.update((target.as_posix(),plan["signed_transfer"]["path"],plan["delivery_review"]["path"]))
    required.update(f.as_posix() for f in d.glob("*creature_rapier_*.py"))
    checked = transfer.read(Path("."), frozen["rehearsal"])
    component = transfer.read(Path("."), frozen["component"])
    required.update([frozen["rehearsal"]["path"], frozen["component"]["path"]])
    assert checked["source_commit"] == plan["source_parent_commit"]
    assert checked["component"]["path"] == frozen["component"]["path"]
    assert checked["component"]["sha256"] == frozen["component"]["sha256"]
    assert component["source_parent_commit"] != checked["source_commit"]
    evidence = checked["summary"]["result"]
    assert checked["summary"]["agreement"] and evidence["archive_agreement"]
    assert evidence["pilot"] == 16 and evidence["main"] == 32 and evidence["steps"] == 48400
    assert not evidence["behavioral_benefit"] and not evidence["rerun"]
    files = {ref["path"] for ref in plan["source_pins"]}
    assert len(files) == len(plan["source_pins"]) and required <= files
    return base


def inputs(base,rev,route,name):
    packets, profiles, image = transfer.inputs(base,rev,route,name)
    chosen = {key:p for key,p in packets.items() if key.startswith("rapier_parry_")}
    assert len(chosen) == 16*(2-int(route)) and len(packets) == len(chosen)*4
    assert all(p["host"] == "rapier_parry" and p["attempt_id"] == name for p in chosen.values())
    return chosen, profiles, image


def interval(lo, hi, position, delta):
    assert all(type(v) in (int, float) and math.isfinite(v) for v in (lo,hi,position,delta))
    assert lo < hi
    if position > hi or position < lo:
        return 0
    return int(delta > (hi-position)*120) - int(delta < (lo-position)*120)


def recover(p, raw, receipt):
    # messages(), replay() and survey() have independently checked stamps, native
    # reply bytes, controller output, impulse bounds and the original host limits.
    assert p["host"] == "rapier_parry" and p["frequency"] == 120
    samples = raw["samples"]
    n = len(samples)-1
    assert n == p["decisions"] == len(p["targets"]) == len(p["target_bits"]) and n in (145,1440)
    assert all(type(v["tick"]) is int and v["tick"] == t for t,v in enumerate(samples))
    limits = p["morphology"]["morphology_spec"]["joints"]
    identifiers = [j["joint_id"] for j in limits]
    motors = p["envelope"]["motors"]
    assert len(set(identifiers)) == len(limits) == len(motors) == len({m["id"] for m in motors}) == 8
    assert all(len(v["state"]["ordered_joint_observations"]) == 8 for v in samples)
    assert all(len(v["motors"]) == 8 for v in samples[1:])
    assert all(len(x) == 8 for x in [*p["targets"],*p["target_bits"]])
    fingerprint = hashlib.sha256()
    for frame in p["targets"]:
        for target in frame:
            fingerprint.update(pack("<d",target))
    observed = []
    warnings = dict(actual=[], request=[], delivered=[])
    for column, joint in enumerate(limits):
        lo,hi = joint["lower_limit_rad"],joint["upper_limit_rad"]
        for index, sample in enumerate(samples):
            state = sample["state"]["ordered_joint_observations"][column]
            assert state["joint_id"] == identifiers[column]
            assert state["validity"]["position"] is state["validity"]["velocity"] is True
            value = state["position_rad"]
            rate = state["velocity_rad_s"]
            assert all(type(x) in (int,float) and math.isfinite(x) for x in (value,rate))
            if value > hi or value < lo:
                assert index > 0
                observed.append((index-1,column,-1 if value < lo else 1))
            if index == n:
                continue
            requested = p["targets"][index][column]
            response = samples[index+1]["motors"][column]
            assert response["id"] == motors[column]["id"]
            assert response["bits"] == p["target_bits"][index][column] == unpack("<I",pack("<f",requested))[0]
            assert response["force_bits"] == motors[column]["rapier_force"] and abs(requested) <= 3.5
            rounded = unpack("<f",response["bits"].to_bytes(4,"little"))[0]
            for name, channel in (("request",requested), ("actual",rate), ("delivered",rounded)):
                side = interval(lo,hi,value,channel)
                if side:
                    warnings[name].append((index,column,side))
    events = sorted(observed)
    faults = receipt["delivery"]["failed"]
    assert receipt["delivery"]["complete"] is True and not (set(faults)-{"boundary_angle"})
    assert sorted(faults.get("boundary_angle",[])) == [[k+1,i] for k,i,d in events]
    assert bool(events) == ("delivery" in receipt["gate_failures"])
    assert all(issue == "delivery" for issue in receipt["gate_failures"])
    result = dict(commands=fingerprint.hexdigest(), steps=n, events=list(map(list,events)))
    for key, alerts in warnings.items():
        result[key] = list(map(list,sorted(alerts)))
    return result


def count_one(case):
    n = case["steps"]
    first = min((e[0] for e in case["events"]),default=n)
    seen = {(i,d) for t,i,d in case["events"] if t == first}
    count = min(first+1,n)
    methods = {}
    all_times = {}
    for name in ("actual","request","union","delivered"):
        if name == "union":
            entries = sorted(set(all_times["actual"] + all_times["request"]))
        else:
            entries = [tuple(row) for row in case[name]]
        all_times[name] = entries
        correct = false = late = 0
        for t,i,d in entries:
            if t >= count:
                late += 1
            elif t == first and (i,d) in seen:
                correct += 1
            else:
                false += 1
        methods[name] = dict(hits=correct, complete=int(correct == len(seen) > 0),
                false=false, never=int(first == n and false > 0), post=late)
    combined = all_times["request"] + all_times["delivered"]
    common = set(all_times["request"]).intersection(all_times["delivered"])
    changes = sorted(list(e) for e in combined if e not in common)
    return dict(at_risk=count, censored=n-count, events=len(seen), starts=int(first<n),
                channels=methods, changed=changes)


def pool(items):
    result = dict(at_risk=0, censored=0, events=0, starts=0, worlds=0, never=0, rounding=0)
    totals = {k:dict(hits=0, complete=0, false=0, never=0, post=0)
              for k in ("request","actual","delivered","union")}
    for metrics in items:
        result["worlds"] += 1
        result["never"] += int(metrics["events"] == 0)
        result["rounding"] += len(metrics["changed"])
        for field in ("at_risk","censored","events","starts"):
            result[field] += metrics[field]
        for name, counts in totals.items():
            for channel in counts:
                counts[channel] += metrics["channels"][name][channel]
    assert result["never"] + result["starts"] == result["worlds"]
    return dict(result, channels=totals)


def readback(histories):
    grouped = defaultdict(list)
    programs = {str(k):[] for k in range(8)}
    cases = {}
    for key, item in histories.items():
        cases[key] = count_one(item)
        programs[key.rsplit("_",2)[1]].append(cases[key])
        grouped[item["commands"]].append(key)
    overall = pool(cases.values())
    by_arm = {k:pool(v) for k,v in programs.items()}
    channels = overall["channels"]
    selected = channels["union"]
    better = overall["events"] != 0
    for comparator in [channels["request"], channels["actual"]]:
        if (selected["false"] > comparator["false"] or selected["never"] > comparator["never"]
                or selected["complete"] <= comparator["complete"] or selected["hits"] < comparator["hits"]):
            better = False
    return dict(records=histories, cases=cases, overall=overall, by_arm=by_arm,
                histories={key:sorted(values) for key,values in grouped.items()},
                unique=len(grouped), diagnostic_lead=better)


def certify(packets, logs, audit, owner, route, plan, histories):
    decision = owner["result"]
    names = set(packets)
    assert names == set(logs) == set(audit) == set(histories)
    assert names == {f"rapier_parry_{body}_1_{arm}_{s}" for body in ([2] if route else [2,4])
                     for arm in range(8) for s in (0,1)}
    assert all(p["host"] == "rapier_parry" and p["decisions"] == (145 if route else 1440)
               for p in packets.values())
    assert decision["worlds"] == len(names) == (16 if route else 32)
    assert decision["controls"] == sum(p["decisions"] for p in packets.values())
    assert decision["route"] is route and decision["all_delivered"] is all(x["delivery"] for x in audit.values())
    assert all(decision[k] is False for k in ("confirmed_gain","training_data_authority","automatic_adoption",
            "equivalence_authority","physical_acceptance_authority","release_authority","qualification_authority"))
    pairs = set()
    for key in names:
        prefix, arm, sign = key.rsplit("_",2)
        if arm == "0":
            continue
        left = prefix+"_0_"+sign
        if arm == "2":
            pairs.add((key,left,"provider"))
        else:
            pairs.add((left,key,"copy" if arm == "1" else "program"))
    problem = False
    for link in decision["comparisons"]:
        a,b,role = link["left"],link["right"],link["comparison"]
        pairs.remove((a,b,role))
        clocks = dict.fromkeys(STATE + COMMAND)
        for t, (x,y) in enumerate(zip(logs[a],logs[b],strict=True)):
            assert x.keys() == y.keys()
            for k in x:
                if clocks[k] is None and x[k] != y[k]:
                    clocks[k] = t
        assert clocks == link["first"]
        if role == "provider":
            changed = clocks["applied"]
            problem |= any(clocks[k] is not None and (changed is None or clocks[k]<=changed)
                           for k in STATE+("baseline",))
        else:
            problem |= any(clocks[k] == 0 for k in STATE)
    assert not pairs and decision["observed_before_response"] is problem is False
    if route:
        assert decision["warnings"] is None and decision["all_delivered"]
    else:
        assert decision["warnings"] == readback(histories)
        assert decision["warnings"]["overall"]["at_risk"] + decision["warnings"]["overall"]["censored"] == 46080
        assert all(v["worlds"] == 4 for v in decision["warnings"]["by_arm"].values())
    return decision
