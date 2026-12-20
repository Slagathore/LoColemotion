"""Compare nominal actuator budgets at three existing adapter boundaries.

These are preparation values. They cannot establish actual motor torque,
support or integration. All comparisons retain the first differing field.
"""
import json
import math
import struct
from xml.etree import ElementTree

from creature_batch import compile_creature, require


def word(x):
    return struct.pack("<d", x).hex()


def single(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(x):
    return int.from_bytes(struct.pack("<f", x), "little")


def prepare(core, plan, population):
    entries = []
    for body, name in zip(plan["bodies"], plan["expected"], strict=True):
        descriptor = population["descriptors"][body]
        require(descriptor["morphology_id"] == name, "Preparation body")
        creature = compile_creature(core, descriptor)
        shape = creature["compiled"]
        require(shape["world_build_count"] == 0 and shape["descriptor"] == descriptor,
                "Unbound public descriptor")
        morphology = shape["morphology"]
        xml = ElementTree.fromstring(creature["model_xml"])
        host = [dict(actuator_id=v.get("name"), joint_id=v.get("joint"),
                     force=list(map(float, v.get("forcerange").split())),
                     gain=float(v.get("kv")), limited=v.get("forcelimited"))
                for v in xml.findall("actuator/velocity")]
        entries.append(dict(body=name, descriptor_sha256=shape["descriptor_sha256"],
            morphology=morphology, xml=creature["model_xml"], mujoco=host,
            timestep=float(xml.find("option").get("timestep"))))
    return entries


def authority(entry):
    morphology = entry["morphology"]
    rows = morphology["morphology_spec"]["actuators"]
    require(len(rows) == len(entry["mujoco"]) == 8, "Missing host pair")
    for key, field in (("ordered_actuator_ids","actuator_id"),("ordered_joint_ids","joint_id")):
        ids = [q[field] for q in rows]
        require(ids == morphology[key] and len(set(ids)) == 8 and
                all(type(x) is str and x for x in ids), "Ordered actuator binding")
    for q in rows:
        x = q["maximum_impulse_nms"]
        require(type(x) in (int, float) and math.isfinite(x) and x > 0.,
                "Malformed canonical impulse")
    return rows


def compare_one(source, xml, motor, cap, i, timing, header):
    limit = source["maximum_impulse_nms"]
    expected = dict(mujoco=limit / (5 * (1. / 600)),
                    rapier_parry=single(limit / single(1. / 120.)), godot_jolt=limit)
    misses = {k: [] for k in expected}

    def match(engine, field, check):
        if not check:
            misses[engine].append(field)

    for host, row in zip(expected, (xml, motor, cap), strict=True):
        for key in ("actuator_id","joint_id"):
            match(host, key, row[key] == source[key])
    m, r, g = tuple(expected)
    match(m, "clock", timing == 1. / 600)
    match(m, "force", xml["force"] == [-expected[m], expected[m]])
    match(m, "servo", xml["gain"] == 10. and xml["limited"] == "true")
    match(r, "compiler", header)
    match(r, "outer_input", str(int.from_bytes(bytes.fromhex(word(limit)), "little")) ==
          motor["outer_impulse_bits"])
    match(r, "projection", bits(expected[r]) == motor["force_bits"])
    match(r, "readback", bits(expected[r]) == motor["readback_bits"])
    match(r, "target", bits((-.125 if i % 2 else .125)) == motor["velocity_bits"])
    match(r, "servo", motor["valid"] is True and motor["force_based"] is True and
          motor["stiffness"] == 0 and motor["damping"] == 10)
    match(g, "order", cap["input_id"] == source["actuator_id"])
    match(g, "parse", cap["parsed_hex"] == word(limit))
    match(g, "resolver", cap["resolved_hex"] == cap["parsed_hex"])
    match(g, "transport", word(cap["emitted"]) == cap["resolved_hex"])
    readback = struct.unpack("<f", struct.pack("<I", motor["readback_bits"]))[0]
    got = {m:xml["force"][1] * (5 * timing), r:readback * single(1. / 120.), g:cap["emitted"]}
    return dict(actuator_id=source["actuator_id"], joint_id=source["joint_id"], nominal=limit,
        host_expectation=expected, actual=dict(mujoco=xml, rapier_parry=motor, godot_jolt=cap),
        outer_errors_nms={k:v-limit for k,v in got.items()}, faults=misses)


def grade(plan, entries, rapier, godot):
    require(plan["bodies"] == [0, 2] and plan["expected"] ==
            ["qsdk_r05_generated_s169", "route_shape_b"] and len(entries) == 2,
            "Wrong development population")
    require(godot["controls"] == 11 and len(rapier["results"]) == len(godot["results"]) == 2,
            "Partial host report")
    hosts = ("mujoco", "rapier_parry", "godot_jolt")
    per_host = {k:0 for k in hosts}
    per_body = []
    for name, src, r, g in zip(plan["expected"], entries, rapier["results"], godot["results"], strict=True):
        require(src["body"] == r["body"] == g["body"] == name and r["world_build_count"] == 0,
                "Crossed adapter population")
        receipt = g["result"]
        require(receipt["ok"] and receipt["validated_actuator_count"] == 8 and
                not receipt["override_applied"] and receipt["world_build_count"] ==
                receipt["world_attempt_count"] == receipt["model_construction_count"] == 0 and
                not receipt["physical_acceptance_authority"] and not receipt["physics_state_modified"],
                "Invalid Godot resolver receipt")
        require(len(r["rows"]) == len(g["rows"]) == 8 and
                {v["actuator_id"]:v["emitted"] for v in g["rows"]} == receipt["maximum_impulse_by_actuator_id"],
                "Incomplete host output")
        ref = authority(src)
        exact = r["descriptor_sha256"] == src["descriptor_sha256"] and r["morphology_sha256"] == \
                src["morphology"]["morphology_spec_sha256"] and r["clock_bits"] == bits(1./120)
        commands = [compare_one(q, src["mujoco"][i], r["rows"][i], g["rows"][i], i, src["timestep"], exact)
                    for i,q in enumerate(ref)]
        good = {k:sum(not q["faults"][k] for q in commands) for k in hosts}
        for k,count in good.items():
            per_host[k] += count
        per_body.append(dict(body=name, commands=commands, matched=good,
                         compiler_and_clock_match=exact, complete=all(n == 8 for n in good.values())))
    return dict(results=per_body, matched=per_host, tested_per_host=16,
                complete_bodies=[z["body"] for z in per_body if z["complete"]],
                exact_preparation=all(n == 16 for n in per_host.values()),
                world_build_count=0, solver_steps=0, physical_acceptance_authority=False,
                release_authority=False, equivalence_authority=False, training_data_authority=False)
