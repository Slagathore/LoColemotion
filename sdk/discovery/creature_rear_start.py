"""Unchanged 1131 on the two rear starts and three nearby pitches per side."""

from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from creature_batch import require
from creature_catch_action import Cell as Response, SEED
from creature_catch_outcomes import Record as Response_record
import creature_catch_roster as origin
from creature_contact_reactions import POLICY
from creature_cpu_impact import hip_offset, vector, verify
import creature_front_response as previous
from creature_pitch_landing import BASE
from creature_righting import RightingBatch
from creature_tuck_motion import admit as previous_owners, HERE, ROOT, same
from creature_tuck_outcomes import ANCHORS, NAMES, RANGES


STUDY = "rear_start_v2"
ROUTE = "creature_rear_start_route_v2.json"
PLAN = HERE/"creature_rear_start_design_v2.json"
PLAN_SHA = "b07dcf593161e88e376e1baf900353b289b668bf1fe5cc27118a2be3afe9d231"
REVIEW = "from check_creature_rear_start import retained_review\nretained_review()"
REVIEW_GLOB = "sdk2-rear-start-review-route-v2-verification-*"
ROLES = ("route", "first", "second")
# Odd placements keep the original right side and even ones its reflection.
PITCHES = {7: 80, 8: 80, 9: 77, 10: 77, 11: 83, 12: 83, 13: 70, 14: 70}
POSES = tuple(PITCHES)
ORIGINALS, NEAR, WIDE = (7, 8), (7, 8, 9, 10, 11, 12), (13, 14)
ACTIVE = (1131, 3001, 1131, 3002)
# Execution order inside one placement and turn. The slot number keeps the
# earlier half assignment even when that half runs second or alone.
LAYOUT = {0: ("controls", "active"), 1: ("active",), 2: ("active",), 3: ("active", "controls")}
TURNS = {"route": (0,), "first": (0, 1), "second": (2, 3)}
SIZES = {"route": 64, "first": 96, "second": 96}
GATES = previous.GATES + [("rear-start", "test_creature_rear_start", 62)]
PROGRAMS = ("creature_rear_start", "creature_rear_start_score", "check_creature_rear_start",
            "check_creature_rear_start_fixture")


@lru_cache(maxsize=1)
def cases():
    sides = {1: origin.placement(7), 0: origin.placement(8)}
    return {p: dict(sides[p % 2], pitch_degrees=angle) for p, angle in PITCHES.items()}


def placement(pose):
    require(type(pose) is int and pose in PITCHES, "Unexpected rear pose")
    return deepcopy(cases()[pose])


def registered(case):
    found = [p for p, known in cases().items() if same(known, case)]
    require(len(found) == 1, "Unregistered rear placement")
    return found[0]


def lowest_point(creature, case, degrees):
    """Place the tucked body at one pitch with its lowest solid 5 mm above the ground."""
    verify(case)
    xml = creature["model_xml"]
    require("recovery_compilation" not in creature and creature["binding"] == case["binding"]
            and hashlib.sha256(xml.encode()).hexdigest() == case["binding"]["model_xml_sha256"]
            and case["tilt"] == case["index"] == 1 and case["end"] == -1 and case["limb"] in (2, 3),
            "Missing nominal rear binding")
    torso = ET.fromstring(xml).find("worldbody/body")
    roll = -case["sign"]*(math.pi/2)
    pitch = case["end"]*math.radians(degrees)
    a, b = math.cos(roll/2), math.sin(roll/2)
    c, d = math.cos(pitch/2), math.sin(pitch/2)
    # World rotation Y(pitch) X(roll). Its bottom row projects local points onto world Z.
    row = (-math.sin(pitch), math.sin(roll)*math.cos(pitch), math.cos(roll)*math.cos(pitch))
    height = sum(abs(n)*u for n, u in zip(row, vector(torso.find("geom"), "size"), strict=True))
    angles = [0.]*8
    angles[2*case["limb"]] = -case["end"]*.67
    limbs = torso.findall("body")
    require(len(limbs) == 4, "Unknown limb set")
    for i, upper in enumerate(limbs):
        h, length = angles[2*i], 0.
        anchor_point = hip_offset(upper)
        for shape in (upper, upper.find("body")):
            joint, geom = shape.find("joint"), shape.find("geom")
            half = vector(joint, "pos")[2]
            require(vector(joint, "axis") == (0., -1., 0.) and joint.get("type") == "hinge"
                    and geom.get("type") == "capsule" and half > 0.
                    and vector(geom, "fromto") == (0., 0., -half, 0., 0., half), "Unexpected rear link")
            for s in (length, length + 2*half):
                point = (anchor_point[0]+s*math.sin(h), anchor_point[1], anchor_point[2]-s*math.cos(h))
                depth = float(geom.get("size")) - math.fsum(x*y for x, y in zip(row, point, strict=True))
                height = max(height, depth)
            length += 2*half
    return [0., 0., height+.005, c*a, c*b, d*a, -d*b] + angles, [0.]*14


def starting_state(creature, case):
    pose = registered(case)
    if pose in ORIGINALS:
        # The two original starts keep the exact path used in the last comparison.
        return origin.starting_state(creature, case)
    degrees = case["pitch_degrees"]
    require(type(degrees) is int and degrees in (70, 77, 83), "Unknown nearby pitch")
    return lowest_point(creature, case, degrees)


def anchor(case):
    registered(case)
    x, y, z = ANCHORS[1]
    return (x, -y, z) if case["limb"] == 2 else (x, y, z)


def assignments(role):
    require(role in ROLES, "Unknown rear group")
    rows = []
    for turn in TURNS[role]:
        for pose in POSES if turn % 2 == 0 else reversed(POSES):
            for kind in LAYOUT[turn]:
                half = turn % 2 if kind == "active" else 1 - turn % 2
                codes = ACTIVE if kind == "active" else BASE
                rows.extend((pose, 8*turn + 4*half + local, codes[(local-turn-7) % 4]) for local in range(4))
    return rows


def declared(role, pose, slot, code):
    # The opening, reflection and permanent hold depend on the side alone.
    side = 7 if pose % 2 else 8
    cell = origin.declared(role, side, slot, code)
    require(placement(pose)["binding"] == origin.placement(side)["binding"], "Changed rear body")
    if code in origin.CANDIDATES:
        cell["profile"]["id"] = f"{'land' if code == 1131 else 'catch'}_{pose}_{code}"
    cell.update(cell_id=f"rear_{role}_{pose}_{slot:03d}", pose=pose)
    return cell


@lru_cache(maxsize=3)
def orders(role):
    rows = assignments(role)
    table = {(p, s): declared(role, p, s, k) for p, s, k in rows}
    require(len(table) == len(rows) == SIZES[role], "Duplicate rear slot")
    return table


def checked(cell):
    p, s, role = cell["pose"], cell["slot"], cell["role"]
    require(type(p) is type(s) is int and role in ROLES and (p, s) in orders(role)
            and same(cell, orders(role)[p, s]), "Different rear movement or order")
    return placement(p)


class Cell(Response):
    """The previous controller, including both hip variants, on the wider table of starts."""

    check_cell = staticmethod(checked)


class Batch(RightingBatch):
    Controller = Cell


class Record(Response_record):
    contact_anchor = staticmethod(anchor)


def precedent(history):
    """The question rests on the published 16 of 16. Nothing else here is a premise."""
    result, design_, close, latest = (history[k] for k in ("result", "design", "closure", "checkpoint"))
    pins = history["pins"]
    standing = result["decision"]["original_standing"]
    require(close["closed_comparisons"] == {"front_response": pins["result"]}
            and result["design"] == pins["design"] and result["independent_agreement"] is True
            and result["schema_version"] == "locolemotion_creature_front_response_result_v4"
            and design_["schema_version"] == "locolemotion_creature_front_response_design_v4"
            and close["receipt_digests"] == result["receipt_digests"] and len(result["receipt_digests"]) == 5
            and same(standing, previous.unchanged_standing(result["decision"]["turns"]))
            and standing["repeated"] is True and standing["rear_stands"] == standing["rear_starts"] == 16
            and latest["schema_version"] == "locolemotion_creature_comparison_component_v99"
            and latest["world_build_count"] == latest["solver_steps"] == 0, "Missing repeated rear stands")
    for role in ROLES:
        old = history[role]
        require(result["declarations"][role] == pins[role] and old["study"] == "front_response_v4"
                and old["decision"] == design_ and old["campaign_id"]+".json" == previous.file(role) != file(role),
                "Reused standing identity")


def inherited(spec, old):
    """Keep the measurement, the controller and every veto of the last comparison."""
    fixed = ("seed", "sequence", "controls", "test_batch", "trigger", "action", "delivery", "prefix",
             "standing", "vetoes", "evaluator", "contact_measurement")
    require(all(same(spec[k], old[k]) for k in fixed), "Changed controller, measurement or veto")
    changed = ("worlds", "batches", "total_commands", "total_solves", "reference")
    budget, earlier = spec["budget"], old["budget"]
    require(set(budget) == set(earlier) and all(same(budget[k], earlier[k]) for k in set(earlier)-set(changed))
            and budget["worlds"] == list(SIZES.values()) and budget["batches"] == [n//4 for n in SIZES.values()]
            and budget["total_commands"] == 1440*sum(SIZES.values())
            and budget["total_solves"] == 7200*sum(SIZES.values())
            and (budget["worker_s"], budget["reader_s"], budget["independent_s"]) == (10800, 10800, 14400),
            "Changed recording or timing budget")


def claims(spec):
    require(spec["placements"] == [dict(pose=p, pitch_degrees=-a, side="right" if p % 2 else "left")
                                   for p, a in PITCHES.items()]
            and spec["near"] == dict(program=1131, poses=list(NEAR), originals=list(ORIGINALS), required=48)
            and spec["wide"] == dict(program=1131, poses=list(WIDE), starts=16, always_reported=True,
                                     affects_near=False)
            and spec["pilot"] == dict(
                starts=64, every_placement=["complete_record", "quiet_brakes", "motion_before_48"],
                original_sides=["brakes_on_target", "switches_before_48", "both_hip_variants_exercised"],
                new_placement_outcome_refuses=False), "Changed standing claims")


def superseded(spec):
    """The first freeze was replaced before publication. Keep its files and receipts bound, and never its rule."""
    past = spec["supersedes"]
    for role in ("design", *ROLES):
        pin = past["files"][role]
        blob = (HERE/f"creature_rear_start_{role}_v1.json").read_bytes()
        require(pin == dict(path=f"sdk/discovery/creature_rear_start_{role}_v1.json", byte_length=len(blob),
                            sha256=hashlib.sha256(blob).hexdigest()), "Changed superseded rear start plan")
    first = json.loads((HERE/"creature_rear_start_design_v1.json").read_bytes())
    fixed = ("question", "placements", "near", "wide", "rule", "wide_rule", "comparators", "positions", "reset_check",
             "arrangement", "slots", "limits", "stop", "after", "budget", "regression", "antecedents", "revised_sources")
    require(all(same(spec[k], first[k]) for k in fixed) and spec["route_rule"] != first["route_rule"]
            and "pilot" not in first and len(past["receipts"]) == 6 and past["physical_observations"] == 0
            and set(past["files"]) == {"design", *ROLES}, "Changed more than the pilot rule")


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Unbound rear start design")
    spec = json.loads(raw)
    history = {}
    for key, pin in spec["antecedents"].items():
        path = (ROOT/pin["path"]).resolve(strict=True)
        blob = path.read_bytes()
        require(path.is_relative_to(ROOT) and hashlib.sha256(blob).hexdigest() == pin["sha256"]
                and len(blob) == pin["byte_length"], "Changed rear start source")
        history[key] = json.loads(blob)
    require(set(history) == {"checkpoint", "closure", "result", "design", *ROLES}, "Missing rear start source")
    history["pins"] = spec["antecedents"]
    precedent(history)
    inherited(spec, history["design"])
    claims(spec)
    superseded(spec)
    require(spec["schema_version"] == "locolemotion_creature_rear_start_design_v2" and spec["seed"] == SEED
            and spec["poses"] == list(POSES) and spec["sequence"] == list(ROLES)
            and spec["slots"] == {k: [list(v) for v in assignments(k)] for k in ROLES}, "Changed rear start plan")
    return spec


def file(role):
    require(role in ROLES, "Unknown rear start role")
    return f"creature_rear_start_{role}_v2.json"


def dependencies():
    spec = design()
    source = [PLAN, *(HERE/file(k) for k in ROLES), *(ROOT/p["path"] for p in spec["antecedents"].values())]
    source += [ROOT/p["path"] for p in spec["supersedes"]["files"].values()]
    source += [HERE/(name+".py") for name in (*PROGRAMS, GATES[-1][1])]
    return list(dict.fromkeys([*previous.dependencies(), *source]))


def declaration(role):
    pilot = role == "route"
    spec = design()
    base = previous.declaration(role)
    name, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=name, module=module, count=count))
    base["production_entrypoints"].extend("sdk/discovery/"+n+".py" for n in PROGRAMS)
    base.update(study=STUDY, seed=SEED, campaign_id=Path(file(role)).stem, purpose=spec["question"]+" Group "+role,
                decision=spec, predecessor=spec["antecedents"]["checkpoint"], tuck_role=role, outer_steps=1440,
                maximum_worker_wall_seconds=spec["budget"]["worker_s"],
                maximum_reader_wall_seconds=spec["budget"]["reader_s"],
                coverage=["one original body on two rear sides", "four pitches per side",
                          "two copies of 1131 alongside both hip variants",
                          "one brake and three older controls once per placement",
                          f"{SIZES[role]//4} four-slot {'pilot' if pilot else 'scored'} groups"],
                covered_code_path_risks=["original reset beside three new pitches", "reflected hip contact",
                                         "one control block per group", "uninterrupted solve clocks",
                                         "earlier joint violations and all six final standing conditions",
                                         "physical misses kept apart from capture faults"],
                not_covered=["fresh disturbances", "other rolls or bodies", "later walking", "transfer",
                             "learning", "release"] + (["standing counts"] if pilot else []))
    return base


def validates_capture(c):
    role = c["tuck_role"]
    pilot = role == "route"
    require(c["study"] == STUDY and c["seed"] == SEED and c["campaign_id"]+".json" == file(role)
            and c["mode"] == ("route_ghost" if pilot else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4 and c["outer_steps"] == 1440
            and all(type(c.get(k)) is int and c[k] == 10800
                    for k in ("maximum_worker_wall_seconds", "maximum_reader_wall_seconds"))
            and c["internal_steps_per_outer"] == 5 and c["timestep_s"] == 1/600
            and c["batch_partition"] in ("single", "body_shape") and same(c["tuck_reactions"], POLICY)
            and c["readback"] == dict(mode="shared_snapshot", reference_check=pilot)
            and c["maximum_trace_bytes_per_stream"] == 268435456 and c["minimum_free_storage_bytes"] >= 64*2**30
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Unbound rear start capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Rear start inputs differ")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate rear start assignment")
    role = c["tuck_role"]
    c["cells"] = [declared(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.]*len(c["cells"])


def initial_arrays(creatures, c):
    states = [starting_state(b, checked(k)) for b, k in zip(creatures, c["cells"], strict=True)]
    return tuple(np.asarray(z, np.float32) for z in zip(*states, strict=True))


def partitions(c, bindings):
    from check_creature_rear_start import crosscheck
    crosscheck(c, bindings)
    require(c["batch_partition"] == "body_shape" and c["maximum_worlds_per_batch"] == 4
            and len({b["body_shape_sha256"] for b in bindings}) == 1, "Wrong rear start width or body")
    return [list(range(i, i+4)) for i in range(0, len(bindings), 4)]


def rehearsal(c, creatures, bindings):
    from check_creature_rear_start import reset_evidence
    require(len(partitions(c, bindings)) == SIZES[c["tuck_role"]]//4, "Wrong rehearsal denominator")
    seen = {}
    for model, row in zip(creatures, c["cells"], strict=True):
        case = checked(row)
        spec = model["compiled"]["morphology"]["morphology_spec"]
        joint = spec["joints"][2*case["limb"]]["anchor_parent_m"]
        require(model["binding"] == case["binding"] and tuple(model["spec"]["geom_names"]) == NAMES
                and (joint["x"], -joint["z"], joint["y"]) == anchor(case)
                and tuple((a["lower_limit_rad"], a["upper_limit_rad"]) for a in spec["joints"]) == RANGES
                and [a["maximum_target_speed_rad_s"] for a in spec["actuators"]] == [3.5]*8,
                "Different rear start model")
        if row["pose"] not in seen:
            seen[row["pose"]] = reset_evidence(model, case, *starting_state(model, case))
    require(set(seen) == set(POSES), "Missing rear placement")
    return seen


def declaration_for(role, *item):
    return declared(role, *item)


def coverage_metrics(rows, role):
    from creature_rear_start_score import coverage_metrics as measured
    return measured(rows, role)


def coverage(folder, c, audit):
    from creature_catch_outcomes import inspect_role
    import creature_rear_start as family
    require(c["mode"] == "route_ghost" and c["tuck_role"] == "route", "Pilot coverage only")
    return inspect_role(Path(folder), c, audit, family=family, record=Record)["coverage"]


def ready(proof):
    """Every placement must record and move. The two original sides must also land and switch on time.

    A late switch or another first contact on a new placement is an outcome, so it is listed and never
    refuses the pilot. A refused pilot withholds all scored starts.
    """
    outcomes = ("late_switches", "off_target_brakes")
    require(proof["complete"] is proof["route"] is proof["ready"] is True and proof["role"] == "route"
            and proof["worlds"] == 64 and proof["commands"] == 92160 and proof["steps"] == 460800
            and proof["brakes"] == 8 and proof["variants"] == 32
            and proof["active"] == proof["changed_active"] == 56
            and all(type(proof[k]) is list for k in (*outcomes, "placements"))
            and [x["pose"] for x in proof["placements"]] == list(POSES)
            and proof["delivered"] == 32-len(proof["late_switches"])
            and proof["brakes_on_target"] == 8-len(proof["off_target_brakes"])
            and not any(int(v.split("_")[2]) in ORIGINALS for k in outcomes for v in proof[k])
            and proof["original_brakes_on_target"] == 2
            and proof["original_switches"] == proof["original_delivered"] == 8
            and proof["original_sides_exercised"] == [3001, 3002], "Pilot did not exercise the rear starts")


def admit(evidence, folder, c, receipt):
    past = previous_owners(evidence, folder, c, receipt)
    if c["tuck_role"] != "route":
        content = (evidence/past["route"]["owner"]/"receipt.json").read_bytes()
        require(hashlib.sha256(content).hexdigest() == past["route"]["sha256"], "Rear start pilot changed")
        ready(json.loads(content)["comparison_route_coverage"])
    return past
