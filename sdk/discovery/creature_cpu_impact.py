"""Prepared impacts on ordinary walking models, with the same brake on both resets."""

import hashlib
import math
import xml.etree.ElementTree as ET

from creature_batch import compile_creature, identifier, require
from creature_point_permit import identity
from creature_righting import RightingController, profile
from run_creature_host_caps import D, load


def population():
    return load(D / "creature_hip_cap_result_v1.json")["nominal_models"]


def roles(trial, route):
    plan = trial.design()
    models = population()
    require(type(route) is bool and plan["pitch_degrees"] == 20 and plan["tuck_rad"] == .67
            and plan["clearance_m"] == .005 and plan["window_steps"] == 60
            and plan["rolls_rad"] == [1.45, math.pi/2] and tuple(plan["body_order"]) == trial.bodies
            and set(models) == set(map(str, trial.bodies)), "Changed impact design")
    cases = [(19, 0, 0), (19, 0, 3), (19, 1, 1), (19, 1, 2)] if route else [
        (b, t, i) for b in trial.bodies for t in (0, 1) for i in range(4)
    ]
    for b, tilt, i in cases:
        base = models[str(b)]
        slots = range(4) if route else ((1, 0) if tilt else (0, 1))
        for s in slots:
            key = f"cpu_impact_{b}_{tilt}_{i}_{s}"
            declaration = dict(cell_id=key, descriptor=base["descriptor"], profile=plan["brake"],
                               motor_effectiveness=[1]*8)
            yield dict(trial="impact", body=b, tilt=tilt, limb=i, sign=1 if i%2 == 0 else -1,
                       end=1 if i < 2 else -1, index=s%2, arm="tuck" if s%2 else "straight",
                       repeat=s >= 2, decisions=trial.steps[not route], binding=base["binding"],
                       declaration=declaration)


def verify(role):
    i = role["limb"]
    require(role["trial"] == "impact" and type(i) is int and 0 <= i < 4
            and type(role["sign"]) is int and role["sign"] == (-1)**i
            and type(role["end"]) is int and role["end"] == (1 if i < 2 else -1)
            and type(role["tilt"]) is int and role["tilt"] in (0, 1)
            and type(role["index"]) is int and role["index"] in (0, 1)
            and type(role["repeat"]) is bool and role["arm"] == ("straight", "tuck")[role["index"]]
            and role["decisions"] in (24, 48) and not (role["repeat"] and role["decisions"] != 24),
            "Unbound hip placement")


class Cell(RightingController):
    """The brake needs no expanded recovery angles. Compile only the nominal body."""

    def __init__(self, core, role, seed):
        from creature_cpu_trials import IMPACT
        verify(role)
        decl = role["declaration"]
        self.cell_id = decl["cell_id"]
        self.candidate = profile(decl["profile"])
        require(type(seed) is int and seed == IMPACT.seed and identifier(self.cell_id)
                and set(decl) == {"cell_id", "descriptor", "profile", "motor_effectiveness"}
                and self.candidate["mode"] == "zero_velocity_brake"
                and identity(self.candidate) == identity(IMPACT.design()["brake"])
                and identity(decl["motor_effectiveness"]) == identity([1]*8), "Changed impact brake")
        self.creature = compile_creature(core, decl["descriptor"], decl["motor_effectiveness"])
        self.spec = self.creature["compiled"]["morphology"]["morphology_spec"]
        require("recovery_compilation" not in self.creature and self.creature["binding"] == role["binding"]
                and [a["joint_id"] for a in self.spec["actuators"]] == self.creature["spec"]["ordered_joints"]
                and role["binding"] == population()[str(role["body"])]["binding"], "Wrong walking model")
        self.previous, self.step_index, self.closed = [0.]*8, 0, False

    def plan(self, observation):
        require(self.candidate["mode"] == "zero_velocity_brake", "Expected a brake")
        command = super().plan(observation)
        require(command["native_targets"] == [0.]*8, "Changed brake velocity")
        return command


def vector(n, key):
    return tuple(map(float, n.get(key).split()))


def hip_offset(upper):
    x, y, z = vector(upper, "pos")
    return x, y, z + vector(upper.find("joint"), "pos")[2]


def reset(creature, role):
    return placed(creature, role, 20)


def placed(creature, role, magnitude):
    verify(role)
    require(type(magnitude) is int and magnitude in (20, 80), "Unknown end pitch")
    xml = creature["model_xml"]
    require("recovery_compilation" not in creature and creature["binding"] == role["binding"]
            and hashlib.sha256(xml.encode()).hexdigest() == role["binding"]["model_xml_sha256"],
            "Missing nominal impact binding")
    torso = ET.fromstring(xml).find("worldbody/body")
    roll = -role["sign"] * (1.45, math.pi/2)[role["tilt"]]
    pitch = role["end"] * math.radians(magnitude)
    a, b = math.cos(roll/2), math.sin(roll/2)
    c, d = math.cos(pitch/2), math.sin(pitch/2)
    # World rotation Y(pitch) X(roll). Its bottom row projects local points onto world Z.
    row = (-math.sin(pitch), math.sin(roll)*math.cos(pitch), math.cos(roll)*math.cos(pitch))
    height = sum(abs(n)*u for n, u in zip(row, vector(torso.find("geom"), "size"), strict=True))
    angles = [0.]*8
    if role["index"]:
        angles[2*role["limb"]] = -role["end"]*.67
    require(len(torso.findall("body")) == 4, "Unknown limb set")
    for i, upper in enumerate(torso.findall("body")):
        h = angles[2*i]
        lower = upper.find("body")
        anchor = hip_offset(upper)
        length = 0.
        for shape in (upper, lower):
            joint = shape.find("joint")
            geom = shape.find("geom")
            half = vector(joint, "pos")[2]
            require(vector(joint, "axis") == (0., -1., 0.) and joint.get("type") == "hinge"
                    and geom.get("type") == "capsule" and half > 0.
                    and vector(geom, "fromto") == (0., 0., -half, 0., 0., half), "Unexpected impact link")
            # The knee stays straight. Both capsule axes share one direction.
            for s in (length, length + 2*half):
                point = (anchor[0]+s*math.sin(h), anchor[1], anchor[2]-s*math.cos(h))
                depth = float(geom.get("size")) - math.fsum(x*y for x, y in zip(row, point, strict=True))
                height = max(height, depth)
            length += 2*half
    return [0., 0., height+.005, c*a, c*b, d*a, -d*b] + angles, [0.]*14
