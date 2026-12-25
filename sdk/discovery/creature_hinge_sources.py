"""Retained inverted-body states for a zero-world load transfer calculation."""

from dataclasses import dataclass
from fractions import Fraction as Q
import itertools
import json
import math
from pathlib import Path
from xml.etree import ElementTree

from creature_frozen_input import DENIED, analysis, bytes_for, canonical, finite, require, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PLAN = HERE / "creature_rocking_hinges_design_v1.json"
SCOPE = dict(subsystem="discovery", engine_scope="mujoco_cpu", authority_mode="archive_only",
             question_class="finite decision")
BODIES, SIGNS, ARMS = (0, 1, 3, 6), (-1, 1), ("counter", "push", "fore", "hind")
EPS = Q(1, 10**8)
GEOMETRY = Q(1, 10**11)
SCALE = 10**12


def design():
    p = json.loads(PLAN.read_bytes())
    require(p["ledger_scope"] == SCOPE and p["schema_version"] == "locolemotion_creature_rocking_hinges_design_v1"
            and p["population"] == dict(bodies=list(BODIES), signs=list(SIGNS), arms=list(ARMS), seed=1061228,
                                        source_starts=128, histories=32, commands_per_history=72, solves_per_command=5,
                                        frequency_hz=600, windows=[360, 60])
            and p["world_build_count"] == p["solver_steps"] == 0 and all(p[k] is False for k in DENIED),
            "Hinge study identity or scope")
    require(len(p["modules"]) == 5 and len({item["path"] for item in p["modules"]}) == 5,
            "Module roster")
    for item in [p["component"], *p["modules"], *p["inputs"].values()]:
        bytes_for(ROOT, item)
    return p


def case_id(key):
    body, sign, arm = key
    require(body in BODIES and sign in SIGNS and arm in ARMS, "Unknown recovery cell")
    tag = "compressed" if arm == "push" else "rocking"
    side = "n" if sign < 0 else "p"
    return f"{tag}_{body}_{arm}_{side}_inverted"


def inputs(archive):
    p = design()
    source = json.loads(bytes_for(ROOT, p["inputs"]["drive"]))
    pilot, main = source["all_owners"]
    require(main["owner"] == "sdk2-drive-rocking-v1" and main["commands"] == 61440 and main["steps"] == 307200,
            "Wrong recovery cohort")
    for job in (pilot, main):
        f = archive / job["owner"]
        require(f.parent == archive and f.resolve(strict=True) == f
                and job["digest"] == job["owner_receipt"]["sha256"]
                and job["sha256"] == job["reader_record"]["receipt"]["sha256"], "Unbound drive")
        r = json.loads(bytes_for(f, job["owner_receipt"]))
        check = analysis(archive, job["reader_record"])
        require(r["ok"] and r["physical_started"] and r["physical_launch_requested"] and not r["synthetic"]
                and r["source_runtime_unchanged"] and r["zero_world_gate_passed"] and check["live"]
                and check["complete"] and check["source_commit"] == r["source_commit"] == source["source_commit"]
                and check["owner_receipt"]["sha256"] == job["digest"] and check["worlds"] == job["finished"]
                and check["controls"] == job["commands"] and check["steps"] == job["steps"]
                and check["plan"] == job["plan"] == source["plan"], "Drive replay mismatch")
        require(r["route"] is (job is pilot) and check["route"] is r["route"], "Wrong drive role")
        declaration = json.loads(bytes_for(f, job["declaration"]))
        gate = json.loads(bytes_for(f, job["gate"]))
        claim = json.loads(bytes_for(f, job["claim"]))
        require(claim["attempt_id"] == job["owner"] and claim["gate_sha256"] == job["gate"]["sha256"]
                and gate["zero_world_gate_passed"] and claim["gate_complete"]
                and declaration["plan"] == json.loads(bytes_for(ROOT, source["plan"])), "Drive input mismatch")
        if job is pilot:
            require(check["coverage"]["complete"] and check["replay"]["serial_agreement"]
                    and check["repeat_pairs"] == 10, "Pilot incomplete")
    require(r["route_receipt"] == check["route_binding"] == main["binding"] == dict(
        source=pilot["owner"], owner_sha256=pilot["digest"], verification=pilot["reader"],
        verification_sha256=pilot["sha256"]), "Inconsistent pilot")
    report = json.loads(bytes_for(f, main["native_result"]))
    require(report["ok"] and report["timing"] == check["timing"] and report["comparison"] == check["comparison"]
            and sorted(report["details"]) == check["claimed"] == check["finished"] and len(check["claimed"]) == 128,
            "Missing drive starts")
    inventory = {item["path"]: item for item in r["artifacts"]}
    require(len(inventory) == len(r["artifacts"]) == check["inventory"], "Duplicated drive artifacts")
    prior = json.loads(bytes_for(ROOT, p["inputs"]["diagnostics"]))["studies"]["rocking-normal"]["attempts"]["1"]
    declaration, controls, raw, review = [analysis(archive, prior[k]) for k in ("declaration", "controls", "read", "verify")]
    require(declaration["designated_main"]["sha256"] == main["plan"]["sha256"] and controls["valid"]
            and raw["decision"] == review["decision"] and review["agreement"] and review["compared"] == 46080
            and review["decision"]["branch"] == "hinges" and review["decision"]["solves"] == 11520,
            "Unverified normal allocation")
    cases = {c["cell"]: c for c in raw["measured"]["cases"]}
    keys = list(itertools.product(BODIES, SIGNS, ARMS))
    require(len(cases) == len(raw["measured"]["cases"]) == 32 and set(cases) == set(map(case_id, keys)),
            "Missing or duplicated normal histories")
    return f, inventory, report, cases, keys


@dataclass(frozen=True)
class Point:
    arm: Q
    free: Q
    speed: Q
    moment: tuple


@dataclass(frozen=True)
class Frame:
    points: tuple
    rate: tuple
    force: tuple
    baseline: Q
    power_max: Q


@dataclass(frozen=True)
class Command:
    start: int
    frames: tuple
    targets: tuple
    speed: tuple
    cap: tuple


def model_data(raw, spec):
    doc = ElementTree.fromstring(raw)
    option = doc.find("option")
    require(option.get("integrator") == "implicitfast" and option.get("cone") == "elliptic"
            and float(option.get("timestep")) == 1/600 and doc.find("default") is None, "Unexpected model")
    layout, speed, cap = [], [], []

    def xyz(text):
        return finite(list(map(float, text.split())), 3)

    def descend(node, parent):
        index = len(layout)
        require(node.get("name") == spec["bodies"][index]["body_id"] and len(node.findall("geom")) == 1
                and not set(node.attrib).intersection(("quat", "euler", "axisangle", "xyaxes", "zaxis")),
                "Unexpected body transform")
        joint = node.find("joint")
        if index:
            require(joint.get("name") == spec["actuators"][index-1]["joint_id"] and joint.get("type") == "hinge"
                    and float(joint.get("ref", 0)) == float(joint.get("damping")) == 0., "Hinge identity")
            pos, axis = xyz(joint.get("pos")), xyz(joint.get("axis"))
            require(abs(math.hypot(*axis)-1) < 1e-12, "Unnormalized hinge")
        else:
            require(node.get("name") == "torso" and node.find("freejoint") is not None, "Unexpected root")
            pos = axis = None
        layout.append((parent, xyz(node.get("pos")), pos, axis))
        for child in node.findall("body"):
            descend(child, index)

    world = doc.find("worldbody")
    require(len(world.findall("body")) == len(world.findall("geom")) == 1 and world.find("geom").get("type") == "plane",
            "Unexpected contact domain")
    descend(world.find("body"), None)
    require([v[0] for v in layout] == [None, 0, 1, 0, 3, 0, 5, 0, 7], "Unexpected chain order")
    for item, motor in zip(doc.find("actuator"), spec["actuators"], strict=True):
        lo, hi = map(float, item.get("forcerange").split())
        maximum = motor["maximum_target_speed_rad_s"]
        require(item.tag == "velocity" and item.get("joint") == motor["joint_id"]
                and item.get("name") == motor["actuator_id"] and item.get("gear").split() == ["1", "0", "0", "0", "0", "0"]
                and item.get("ctrllimited") == "false" and item.get("forcelimited") == "true"
                and float(item.get("kv")) == 10 and lo == -hi and hi > 0 and 0 < maximum <= 3.5
                and abs(motor["maximum_impulse_nms"]*120-hi) <= 1e-12, "Unexpected actuator")
        speed.append(Q(maximum))
        cap.append(Q(hi))
    require(len(speed) == 8, "Expected eight hinges")
    return layout, tuple(speed), tuple(cap)


def project(row, stored, baseline, sign, layout, geometry):
    """Check original contact forces and point velocities before introducing alternatives."""
    q, v = finite(row["before_qpos"], 15), finite(row["before_qvel"], 14)
    measured = finite(row["qfrc_constraint"], 14)
    com = finite(row["center_of_mass"], 3)
    require(stored["solve"] == row["step"] and not any(row["warnings"]), "Unmatched solved state")
    jacobian = geometry(layout, q)
    loads = {e[0]: e for e in stored["points"]}
    fixed = {e[0]: e for e in stored["unchanged"]}
    require(set(loads).isdisjoint(fixed) and len(loads)+len(fixed) == len(row["contacts"])
            and set(loads) | set(fixed) == set(range(len(row["contacts"]))), "Missing contact")
    torque, force = [0.]*8, [0.]*3
    points, seen = [], set()
    roll = 0.
    for i, (c, r) in enumerate(zip(row["contacts"], row["reactions"], strict=True)):
        a, b = c["geom"]
        g, side = max(a, b), 1 if not a else -1
        p = finite(c["position_m"], 3)
        frame = finite(c["frame"], 9)
        wrench = finite(r["wrench"], 6)
        mu = finite(r["friction"], 5)
        require(min(a, b) == 0 and 1 <= g <= 9 and i == c["native_index"] == r["index"] and r["dim"] == 3
                and 0 < mu[0] == mu[1] and math.hypot(*wrench[3:]) <= 1e-10
                and math.dist(frame[:3], [0, 0, side]) < 1e-9, "Contact convention")
        if r["address"] >= 0:
            for k in range(3):
                index = r["address"] + k
                require(index not in seen and abs(row["constraint"][index]-wrench[k]) <= 1e-8,
                        "Inconsistent constraint force")
                seen.add(index)
        else:
            require(not any(wrench), "Unassigned reaction")
        f = [side*math.fsum(frame[3*j+k]*wrench[j] for j in range(3)) for k in range(3)]
        columns = jacobian(g-1, p)
        require(len(columns) == 14, "Wrong point Jacobian")
        for k, x in enumerate(f):
            force[k] += x
        for j, col in enumerate(columns[6:]):
            torque[j] += math.fsum(x*y for x, y in zip(col, f, strict=True))
        roll -= sign*((p[1]-com[1])*f[2] - (p[2]-com[2])*f[1])
        normal = wrench[0]
        if normal <= 0:
            require(fixed[i] == [i, g, normal] and normal >= -1e-10, "Invalid unloaded contact")
            continue
        index, geom, arm, load, floor, tick, outside = loads[i]
        sq = (Q(wrench[1])**2+Q(wrench[2])**2)/Q(mu[0])**2
        require(index == i and g == geom and arm == -sign*p[1] and load == normal and type(floor) is int
                and floor >= 0 and Q(floor, 2**40)**2 <= sq < Q(floor+1, 2**40)**2
                and outside is (sq > Q(normal)**2), "Friction reserve drift")
        speed = math.fsum(component[2]*vel for component, vel in zip(columns, v, strict=True))
        require(type(tick) is int and abs(speed-tick/10**7) <= 5e-8+1e-12, "Point velocity drift")
        free = max(Q(0), Q(normal)-Q(floor, 2**40))
        points.append(Point(Q(arm), free, Q(tick, 10**7), tuple(Q(float(c[2])) for c in columns[6:])))
    require(seen == set(range(row["nefc"])) and len(seen) == len(row["constraint"])
            and max(abs(x-y) for x, y in zip(force+torque, measured[:3]+measured[6:], strict=True)) <= 1e-8
            and abs(roll/600-baseline) <= 1e-10, "Load, moment or impulse reconstruction")
    return Frame(tuple(points), tuple(map(Q, v[6:])), tuple(map(Q, finite(row["actuator_force_nm"], 8))),
                 Q(baseline), Q(*stored["upper"]["power"]))


def history(base, inv, report, cases, key, geometry):
    name = case_id(key)
    body, sign, arm = key
    prefix = "episodes/" + name + "/"

    def get(label):
        return bytes_for(base, inv[prefix+label])

    case = cases[name]
    role = json.loads(get("role.json"))
    who = json.loads(get("world-claimed.json"))
    require(who["cell"] == name == role["declaration"]["cell_id"] and who["attempt_id"] == base.name
            and who["role_sha256"] == sha(get("role.json")) and who["claim"] == inv["consumed.json"]["sha256"]
            and role["body"] == body and role["sign"] == sign and role["timing"] == arm and case["key"] == list(key)
            and role["start"] == "inverted" and not role["repeat"] and role["decisions"] == 480, "Wrong measured role")
    creature = json.loads(get("creature.json"))
    metadata = json.loads(get("metadata.json"))
    model = get("model.xml")
    require(sha(model) == creature["binding"]["model_xml_sha256"] and creature["model_xml"].encode() == model
            and metadata["model"]["binding"] == creature["binding"] and creature["descriptor"] == role["declaration"]["descriptor"]
            and metadata["timestep"] == 1/600 and metadata["integrator"] == 3 and metadata["cone"] == 1,
            "Unexpected model binding")
    layout, speed, cap = model_data(model, creature["compiled"]["morphology"]["morphology_spec"])
    timing, = [s for s in report["timing"] if (s["body"], s["sign"]) == (body, sign)]
    pulse = timing["onset"][arm]
    require(timing["delivered"] and timing["signals"][arm]["complete"]
            and pulse == timing["signals"][arm]["pulse"] and 1 <= pulse <= 1680 and pulse % 5 == 1, "Drive onset")
    first = pulse + 120
    detail = report["details"][name]
    control, solutions = get("control.jsonl"), get("solves.jsonl")
    require(sha(control) == detail["control_sha256"] and sha(solutions) == detail["sha256"], "Stream identity")
    controls, lines = control.splitlines(), solutions.splitlines()
    require(len(controls) == 480 and len(lines) == 2400 and len(case["baseline"]) == len(case["rows"]) == 360,
            "Incomplete drive stream")
    records = []
    previous = None
    for block in range(72):
        begin = first+block*5
        command = json.loads(controls[(begin-1)//5])
        require(command["outer_step"]*5+1 == begin and command["command"]["binding"]["cell_id"] == name,
                "Stale command")
        targets = finite(command["command"]["native_targets"], 8)
        samples = []
        for i in range(begin, begin+5):
            row = json.loads(lines[i-1])
            require(row["step"] == i and row["ctrl"] == targets and (not previous or
                    (row["before_qpos"] == previous["qpos"] and row["before_qvel"] == previous["qvel"])),
                    "Hinge command or state discontinuity")
            sample = project(row, case["rows"][i-first], case["baseline"][i-first], sign, layout, geometry)
            for j, target in enumerate(targets):
                applied = min(cap[j], max(-cap[j], 10*(Q(target)-sample.rate[j])))
                require(abs(target) <= speed[j] and abs(applied-sample.force[j]) <= Q(1, 10**10), "Unmatched torque")
            previous = row
            samples.append(sample)
        records.append(Command(begin, tuple(samples), tuple(map(Q, targets)), speed, cap))
    return records
