"""Native input projections for the exposed signed development assignments.

A projection records what each host can represent. Neither a ceiling nor the
presence of contact proves that a solver delivered a nonzero force.
"""
from fractions import Fraction
import hashlib
import math
import struct
from xml.etree import ElementTree as ET

from creature_amplitude_action import parse, PROFILES
from creature_batch import require
from creature_command_packet import godot_cap


def bits32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def decoded(word):
    return struct.unpack("<f", struct.pack("<I", word))[0]


def binary32(value):
    return decoded(bits32(value))


def rapier_limit(impulse):
    """Bound the configured outer product and all sixteen small-step caps."""
    require(type(impulse) is float and 1e-6 <= impulse < 1., "Invalid impulse")
    dt = binary32(1/120)
    nearest = bits32(impulse/dt)
    for proposed in (nearest, nearest-1):
        force = decoded(proposed)
        small_step = binary32(binary32(force*dt)/16.)
        if 0 < force*dt <= impulse and 0 < 16*small_step <= impulse:
            return nearest, proposed
    raise ValueError("Rapier force projection outside one-word budget")


def cpu_limit(original, maximum, factor):
    """Reduce by at most three words. Never raise even an already conservative ceiling."""
    require(type(maximum) is float and 1e-6 <= maximum < 1.
            and type(original) is float and 0 < original < 256.
            and type(factor) in (int, float) and factor in (.75, 1.), "Invalid CPU force")
    limit = min(Fraction(maximum)*Fraction(factor), Fraction(maximum*factor))
    dt = 1/600
    value = original
    for distance in range(4):
        step = value*dt
        running = 0.
        for _ in range(5):
            running += step
        products = (Fraction(value)/120, Fraction(value)*Fraction(dt)*5,
                    Fraction(value*(5*dt)), Fraction(5*step), Fraction(running))
        if min(products) > 0 and max(products) <= limit:
            return value, distance
        value = math.nextafter(value, 0.)
    raise ValueError("CPU force projection outside three-word budget")


def signed_setup(cell, speed, creature):
    """Project the immutable compilation result. Keep the controller's original binding."""
    body, power, arm, start = parse(cell["cell_id"])
    factors = [.75, .75, 1., 1.]*2 if power else [1.]*8
    compiled = creature["compiled"]
    morphology = compiled["morphology"]
    binding = creature["binding"]
    spec = creature["spec"]
    require(cell["profile"]["id"] == PROFILES[arm]
            and cell["descriptor"] == creature["descriptor"] == compiled["descriptor"]
            and type(speed) is float and speed == (-.0045, .0045)[start]
            and cell["motor_effectiveness"] == spec["effectiveness_factors"] == factors
            and all(type(v) in (int, float) for v in cell["motor_effectiveness"])
            and all(type(v) in (int, float) for v in spec["effectiveness_factors"])
            and compiled["descriptor_sha256"] == binding["descriptor_sha256"]
            and morphology["morphology_spec_sha256"] == binding["morphology_spec_sha256"]
            and compiled["world_build_count"] == binding["world_build_count"] == 0
            and not binding["physical_acceptance_authority"], "Crossed development cell")
    raw = creature["model_xml"].encode()
    root = ET.fromstring(raw)
    controls = root.findall("actuator/velocity")
    motors = morphology["morphology_spec"]["actuators"]
    require(len(controls) == len(motors) == len(spec["force_ranges"]) == len(spec["velocity_gains"]) == 8
            and spec["ordered_actuators"] == morphology["ordered_actuator_ids"]
            and spec["ordered_joints"] == morphology["ordered_joint_ids"]
            and len(set(spec["ordered_actuators"])) == len(set(spec["ordered_joints"])) == 8
            and hashlib.sha256(raw).hexdigest() == binding["model_xml_sha256"], "Controller input mismatch")
    projected = []
    for i, (control, motor, f) in enumerate(zip(controls, motors, factors, strict=True)):
        nominal = motor["maximum_impulse_nms"]
        require(type(nominal) is float and 1.e-6 <= nominal < 1., "Impulse domain")
        effort = nominal*f
        force = nominal/(5*(1/600))*f
        gain = 10.*f
        require(control.get("joint") == motor["joint_id"] == spec["ordered_joints"][i]
                and control.get("name") == motor["actuator_id"] == spec["ordered_actuators"][i]
                and float(control.get("kv")) == spec["velocity_gains"][i] == gain
                and list(map(float, control.get("forcerange").split())) == spec["force_ranges"][i]
                == [-force, force], "Actuator order, force or gain drift")
        applied, words = cpu_limit(force, nominal, f)
        control.set("forcerange", "%.17g %.17g" % (-applied, applied))
        prior, selected = rapier_limit(effort)
        projected.append(dict(id=motor["actuator_id"], factor=f, desired_impulse=effort,
                              cpu_force=applied, cpu_words=words, cpu_gain=gain,
                              rapier_stock=rapier_limit(nominal)[0], rapier_nearest=prior,
                              rapier_force=selected, proposed_rapier_damping=bits32(gain),
                              rapier_damping=bits32(10.),
                              jolt_impulse=godot_cap(effort), jolt_gain=None))
    proposed = ET.tostring(root, encoding="utf8", xml_declaration=False) + b"\n"
    verify = ET.fromstring(proposed)
    original_controls = ET.fromstring(raw).findall("actuator/velocity")
    for q, el, initial in zip(projected, verify.findall("actuator/velocity"), original_controls, strict=True):
        require(list(map(float, el.get("forcerange").split())) == [-q["cpu_force"], q["cpu_force"]],
                "Non-round-tripping force limit")
        el.set("forcerange", initial.get("forcerange"))
    require(ET.tostring(verify, encoding="utf8", xml_declaration=False) + b"\n" == raw,
            "Only CPU force ranges may change")
    return dict(schema_version="locolemotion_signed_envelope_v1", cell_id=cell["cell_id"],
                body=body, condition=power, index=arm, start=start, speed=speed,
                initial_z_bits=bits32(-speed), original_xml=binding["model_xml_sha256"],
                cpu_xml_sha256=hashlib.sha256(proposed).hexdigest(), cpu_xml=proposed.decode("utf8"),
                motors=projected, measured_impulse=False, gain_equivalence=False, world_build_count=0,
                solver_steps=0, physical_acceptance_authority=False, training_data_authority=False,
                release_authority=False)
