"""Lossless development packets and a field-by-field ingestion comparison."""
import math
import struct
from creature_batch import require
from creature_cap_contract import word
from creature_command_packet import encode


TAG = "_f64le"
RESOLVER = dict(failure_code="", model_construction_count=0, ok=True, override_applied=False,
    physical_acceptance_authority=False, physics_state_modified=False,
    schema_version="sporespore_authorized_maximum_impulse_resolution_v1",
    validated_actuator_count=8, world_attempt_count=0, world_build_count=0)


def tagged(value):
    if isinstance(value, dict):
        require(TAG not in value and all(type(k) is str for k in value), "Reserved key")
        return {k:tagged(v) for k,v in value.items()}
    if type(value) is list:
        return list(map(tagged, value))
    if type(value) in (float,int):
        require(type(value) is not int or abs(value)<2**53, "Lossy integer")
        require(math.isfinite(value), "Nonfinite input")
        return {TAG:word(float(value))}
    require(type(value) in (bool,str) or value is None, "Unknown value")
    return value


def numeric(obj):
    require(type(obj) is dict and set(obj)=={TAG}, "Missing numeric tag")
    w = obj[TAG]
    require(type(w) is str and len(w)==16 and all(c in "0123456789abcdef" for c in w),
            "Malformed numeric word")
    value = struct.unpack("<d", bytes.fromhex(w))[0]
    require(math.isfinite(value) and word(value)==w, "Invalid numeric readback")
    return w


def compare(src, received, changes, field=""):
    if type(src) in (float,int):
        a,b = word(src),numeric(received)
        if a != b:
            changes.append(dict(field=field, expected=a, observed=b))
        return 1
    require(type(src)==type(received), "Changed type")
    if isinstance(src,dict):
        require(set(src)==set(received), "Missing or extra field")
        return sum(compare(x,received[k],changes,field+"/"+k) for k,x in src.items())
    if type(src) is list:
        require(len(src)==len(received), "Missing or extra row")
        return sum(compare(v,received[i],changes,field+"/"+str(i)) for i,v in enumerate(src))
    require(src == received, "Changed identifier or mode")
    return 0



VERSION = dict(major=4,minor=7,patch=0,hex=0x040700,status="stable",build="official",
               hash="5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88",string="4.7-stable (official)")
BANNER = "Godot Engine v4.7.stable.official.5b4e0cb0f - https://godotengine.org"


def release_identity(result):
    # Version numbers alone cannot distinguish this build from a custom one.
    # Canonical bytes distinguish booleans and floats from the integer fields.
    require(type(result.get("version")) is dict and encode(result["version"])==encode(VERSION)
            and result.get("engine")==VERSION["string"],"Unexpected Godot build")


def grade_release(packets, previous, results, banners):
    require(set(results)==set(banners)=={"decimal","exact"}
            and all(v==BANNER for v in banners.values()),"Unexpected engine banner")
    for result in results.values():
        release_identity(result)
    agreed=_compare_arms(packets,previous,results)
    return dict(agreed,version=dict(VERSION),banners=dict(banners))


def grade(packets, previous, results):
    # Historical v1 predicate. Reproduce the original false rejection.
    for r in results.values():
        require(r["engine"].startswith("4.7.stable"),"Ingestion controls or runtime")
    return _compare_arms(packets,previous,results)


def _compare_arms(packets, previous, results):
    require(len(packets)==len(previous)==2 and set(results)=={"decimal","exact"}, "Wrong arms")
    checks = {}
    for role,result in results.items():
        require(result["arm"]==role and result["worlds"]==result["steps"]==0 and
                result["refusals"]==12 and result["positive_words"]==4 and
                len(result["rows"])==2,
                "Ingestion controls or runtime")
        rows = []
        for packet,old,observed in zip(packets,previous,result["rows"],strict=True):
            require(packet["host"]=="godot_jolt" and
                    packet["name"]==old["body"]==observed["name"], "Crossed body")
            changes = []
            read_count = compare(packet,observed["imported"],changes)
            parsed = observed["imported"]
            expected_ids=packet["morphology"]["ordered_actuator_ids"]
            require(len(set(expected_ids))==len(expected_ids)==8, "Actuator order")
            require(all(len(f["ordered_commands"])==8 for f in packet["frames"])
                    and len(packet["frames"])==8, "Missing command frame")
            raw = parsed["morphology"]["morphology_spec"]["actuators"]
            resolved = observed["resolver"]
            require(encode({k:v for k,v in resolved.items() if k!="maximum_impulse_by_actuator_id"}) ==
                    encode(tagged(RESOLVER)), "Resolver refused or returned unexpected fields")
            values = resolved["maximum_impulse_by_actuator_id"]
            require(len(values)==len(raw)==len(old["commands"])==8, "Unbound actuator")
            limits = []
            for i,r in enumerate(raw):
                prev=old["commands"][i]
                key=prev["actuator_id"]
                require(r["actuator_id"]==key==expected_ids[i] and
                        word(packet["morphology"]["morphology_spec"]["actuators"][i]["maximum_impulse_nms"])
                        ==word(prev["nominal"]), "Wrong authored budget")
                parsed_word=numeric(r["maximum_impulse_nms"])
                resolved_word=numeric(values[key])
                limits.append(dict(id=key, parsed=parsed_word, resolved=resolved_word,
                    expected=word(prev["nominal"]), matches_original_parse=
                    parsed_word==prev["actual"]["godot_jolt"]["parsed_hex"]))
            levels=observed["target_bits"]
            require(len(levels)==8 and all(len(v)==8 and
                    all(type(i) is int and 0<=i<2**32 for i in v) for v in levels), "Incomplete words")
            projection_errors = [dict(tick=t,index=i,expected=packet["target_bits"][t][i],observed=w)
                                 for t,line in enumerate(levels) for i,w in enumerate(line)
                                 if w!=packet["target_bits"][t][i]]
            rows.append(dict(body=packet["name"], numeric_fields=read_count, changes=changes,
                targets=64,target_errors=projection_errors,limits=limits,
                input_misses=sum(x["field"].endswith("/host_target_velocity_rad_s") for x in changes)))
        checks[role]=rows
    base=[c for q in checks["decimal"] for c in q["limits"]]
    reproduced=(all(v["matches_original_parse"] and v["resolved"]==v["parsed"] for v in base)
                and sum(v["parsed"]!=v["expected"] for v in base)==6)
    preserved=all(not q["changes"] and not q["target_errors"] and
                  all(v["expected"]==v["parsed"]==v["resolved"] for v in q["limits"])
                  for q in checks["exact"])
    require([q["numeric_fields"] for q in checks["decimal"]]==
            [q["numeric_fields"] for q in checks["exact"]], "Inconsistent input counts")
    report = dict(arms=checks, original_reproduced=reproduced, exact_preserved=preserved,
        met_criterion=reproduced and preserved, physical_acceptance_authority=False,
        release_authority=False, training_data_authority=False, world_build_count=0, solver_steps=0)
    encode(report)
    return report
