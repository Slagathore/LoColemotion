"""Check the complete stride response grid by direct command injection."""

from copy import deepcopy
import math
import struct

from check_creature_stride_sweep import Replay
from check_creature_timed_return_inputs import binding
from creature_batch import bridge
from creature_bearing_inputs import (LIMIT, SCOPE, DENIED, IMAGE, bearing, inputs, read_panel)
from creature_command_packet import encode
from creature_frozen_input import canonical, finite, require, sha
from creature_host_targets import deliver


def family(index):
    if index is None:
        return "lateral_wave"
    require(type(index) is int and 108 <= index <= 215, "Outside fixed opening")
    cycle, remaining = divmod(index-108, 18)
    stroke, duty = divmod(remaining, 3)
    return f"discovery_stride_{180+20*cycle}_{300+60*stroke}_{8+duty}"


def cross(a,b):
    return [a[(j+1)%3]*b[(j+2)%3]-a[(j+2)%3]*b[(j+1)%3] for j in range(3)]


def difference(a,b):
    return [v-w for v,w in zip(a,b,strict=True)]


def coefficient(q, center, axis, pos, anchor):
    unit = [0.,1.,0.]
    first = cross(q[:3], unit)
    second = cross(q[:3], first)
    up = [y + 2*w + 2*q[3]*v for y, v, w in zip(unit, first, second, strict=True)]
    tilt = cross(up, unit)
    side = cross(tilt, unit)
    hinge = cross(axis, difference(pos, anchor))[1]
    lever = cross(difference(pos,center),unit)
    return [-hinge*math.fsum(x*y for x,y in zip(direction,lever,strict=True)) for direction in (tilt,side)]


def replay(core, entry, doc, index):
    require(doc["index"] == index and doc["family"] == family(index), "Altered query")
    actor = Replay(core, binding(entry["packet"]), seed=1062259)
    try:
        saved = deepcopy(entry["ref"]["command"])
        request = deepcopy(saved["request"]["command"])
        request["gait_family_id"] = family(index)
        msg = actor.evaluate(saved, request)
        host = deliver(core, msg["resolution_request"], "rapier_parry")
        require(doc["command_sha256"] == sha(encode(msg)) and doc["delivery_sha256"] == sha(encode(host))
                and msg["request"]["command"] == request and msg["resolution"] == host["resolution"]
                and msg["resolution"]["adaptation_applied"] and not msg["resolution"]["safe_no_actuation"],
                "Direct injection differs")
        targets = finite(host["targets"], 8)
        raw = struct.pack("<8f",*targets)
        bits = list(struct.unpack("<8I", raw))
        require(encode(targets) == encode(doc["targets"]) and bits == doc["words"], "Different motor targets")
        if index is None or index == 187:
            prior = entry["switch" if index is None else "ref"]
            require(bits == prior["reply"]["words"] and encode(host) == encode(prior["delivery"]),
                    "Measured control drift")
        actual = list(struct.unpack("<8f", raw))
        mapped = host["baseline_mapping"]["ordered_commands"]
        live = msg["resolution"]["ordered_commands"]
        ids = entry["packet"]["morphology"]["ordered_actuator_ids"]
        spec = entry["packet"]["morphology"]["morphology_spec"]["actuators"]
        envelope = dict(ids=ids, step=entry["tick"], mapped=[v["maximum_host_target_speed_rad_s"] for v in mapped],
                        resolved=[v["maximum_target_speed_rad_s"] for v in live])
        require(doc["limits"] == envelope and host["baseline_mapping"]["semantic_step"] == entry["tick"],
                "Changed active limits")
        if index is None or index == 187:
            require(envelope == prior["reply"]["limits"], "Changed recorded limits")
        for row, motor, cap, uid, v in zip(live, mapped, spec, ids, actual, strict=True):
            bound = motor["maximum_host_target_speed_rad_s"]
            require(row["actuator_id"] == motor["actuator_id"] == uid and 0. < bound <= cap["maximum_target_speed_rad_s"]
                    <= 3.5 and abs(v) <= bound == row["maximum_target_speed_rad_s"]
                    and abs(row["applied_correction_rad_s"]) <= .25
                    and row["valid_through_step"] == motor["valid_through_step"] == entry["tick"], "Unsafe target")
        return actual
    finally:
        actor.close()


def project(before, after, terms, measured):
    delta = difference(after, before)
    require([i for i,x in enumerate(delta) if x] == measured["changed"], "Numeric changes disagree")
    result = [math.fsum(d*r for d,r in zip(delta,col,strict=True)) for col in zip(*terms,strict=True)]
    require(len(result) == 2 and math.dist(result, [measured["right"], measured["transverse"]]) < 1e-12,
            "Support projections disagree")
    return result


def verify_one(core, entry, doc):
    cmd = entry["ref"]["command"]
    keys, terms = bearing(cmd["request"]["state"], cmd["kinematics"], coefficient)
    require(keys == doc["bearing"] == entry["old"]["bearing"] and doc["tick"] == entry["tick"]
            and entry["stamp"] == doc["input_sha256"] and max(math.dist(a,b) for a,b in
                zip(terms,doc["terms"],strict=True)) < 1e-12, "Unmatched inputs or geometry")
    require(entry["ref"]["reply"]["words"] == doc["reference"], "Wrong baseline")
    before = struct.unpack("<8f", struct.pack("<8I", *doc["reference"]))
    result = {}
    for index, trial in zip(range(215,107,-1), reversed(doc["grid"]), strict=True):
        after = replay(core, entry, trial, index)
        result[index] = project(before, after, terms, trial)
    switched = doc["switched"]
    control = replay(core, entry, switched, None)
    r, t = project(before, control, terms, switched)
    require(abs(r-entry["old"]["switch"]) < 1e-12, "Lost prior projection")
    for doc in doc["grid"]:
        right, trans = result[doc["index"]]
        safe = bool(keys and doc["changed"])
        delta = right-max(r,0.)
        saving = abs(t)-abs(trans)
        require(abs(delta-doc["improvement"]) < 1e-12 and abs(saving-doc["reduction"]) < 1e-12
                and doc["stronger"] is (safe and delta > LIMIT and saving >= -LIMIT)
                and doc["quieter"] is (safe and right > LIMIT and saving > LIMIT), "Screen disagreement")


def ordered(schedule):
    require(len(schedule) == 8 and all(len(r["grid"]) == 108 for r in schedule), "Incomplete roster")
    table = []
    priority, quiet = [], []
    for k in range(108,216):
        rows = [p["grid"][k-108] for p in schedule]
        require(all(x["index"] == k for x in rows), "Changed index")
        item = dict(index=k,changed=sum(1 for r in rows if r["changed"]))
        for key in ("stronger","quieter"):
            item[key] = sum(1 for r in rows if r[key])
        for key in ("right","improvement","reduction"):
            item[key] = round(sorted(r[key] for r in rows)[0], 12)
        table.append(item)
        if min(r["stronger"] for r in rows):
            priority.append((item["improvement"],item["reduction"],-k))
        if min(r["quieter"] for r in rows):
            quiet.append((item["reduction"],item["right"],-k))
    return dict(stronger=[-v[2] for v in sorted(priority,reverse=True)],
                quieter=[-v[2] for v in sorted(quiet,reverse=True)], outcomes=table)


def verify(archive, proof):
    source, assigned, previous, image = read_panel(archive)
    measured = proof["measured"]
    require(proof["ok"] and proof["ledger_scope"] == SCOPE and proof["evaluated"] == 1744
            and proof["world_build_count"] == proof["solver_steps"] == 0 and not any(proof[k] for k in DENIED)
            and sha(canonical(measured)) == proof["measured_sha256"] and set(measured) == set(assigned),
            "Wrong evidence scope")
    core = bridge.LocomotionCore(image)
    for name in sorted(assigned,reverse=True):
        views = inputs(source, name, assigned[name], previous[name])
        require(set(measured[name]) == {"warning","early"}, "Missing input")
        for tag in ("warning","early"):
            verify_one(core, views[tag], measured[name][tag])
    summary = {k:ordered([row[k] for row in measured.values()]) for k in ("warning","early")}
    leads = []
    for label in ("stronger","quieter"):
        ranking = summary["warning"][label]
        if ranking and ranking[0] not in leads:
            leads.append(ranking[0])
    expected = dict(assessments=summary, nominated=leads, physical_effect=False)
    require(canonical(expected) == canonical(proof["decision"]) and sha(image.read_bytes()) == IMAGE,
            "Selection or image changed")
    return dict(ok=True, agreement=True, ledger_scope=SCOPE, measured_sha256=proof["measured_sha256"],
                decision=expected, evaluated=1744, world_build_count=0,solver_steps=0, **{k:False for k in DENIED})
