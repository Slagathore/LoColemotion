"""Derive signed transfer packets only from the frozen development assignments.

The eight retained inputs check the mapper in validate-only mode. They are
never fed into a solver. Each host requests a fresh reply before each step.
"""
import json

from creature_amplitude_action import ARMS, SEED, parse
from creature_amplitude_repeat import Cell
from creature_batch import compile_creature, require
from creature_command_packet import encode, verify_frames
from creature_command_sources import checked
from creature_feedback_session import Session
from creature_host_targets import deliver
import creature_jolt_measurement as meter
from creature_signed_agreement import ALL, CONTROL, BODIES
from creature_signed_envelope import signed_setup
from run_creature_host_caps import ROOT, D, ARCHIVE, load, sha


SCHEMA = "locolemotion_signed_feedback_input_v1"
SESSION = "locolemotion_signed_feedback_session_v1"


def identity(host, case):
    b, c, a, s = parse(case)
    require(host in ALL and b in BODIES and c == 1, "Nontransfer case")
    return f"{host}_{b}_{c}_{a}_{s}"


def roster(source, survivors, route):
    require(type(route) is bool and type(survivors) is list and survivors
            and all(type(i) is int and 4 <= i <= 7 for i in survivors)
            and survivors == sorted(set(survivors)), "Invalid carryover selection")
    require(source["seed"] == SEED and len(source["cells"]) == 96 and source["outer_steps"] == 288
            and source["maximum_worlds_per_batch"] == 4, "Opening source identity")
    arms = [*CONTROL, *survivors]
    entries = {}
    for i,(cell,v) in enumerate(zip(source["cells"], source["initial_lateral_velocities_m_s"], strict=True)):
        b, power, arm, sign = parse(cell["cell_id"])
        if b not in (BODIES[:1] if route else BODIES) or not power or arm not in arms:
            continue
        require(cell["cell_id"] not in entries and v == [-.0045,.0045][sign]
                and cell["motor_effectiveness"] == [.75,.75,1.,1.]*2, "Sign or motor assignment")
        entries[cell["cell_id"]] = (i, cell, v)
    require(len(entries) == len(arms)*(2 if route else 4), "Incomplete signed input")
    return entries


def source_histories(path, result, selected):
    summary = load(checked(ROOT, result))
    owner = summary["all_owners"][1]
    d = (ARCHIVE / owner["owner"]).resolve(strict=True)
    require(d.parent == ARCHIVE.resolve(strict=True) and sha(d/"receipt.json") == owner["digest"],
            "Input-only receipt")
    r = load(d/"receipt.json")
    require(r["physical_started"] and r["ok"] and not r["synthetic"] and r["zero_world_gate_passed"]
            and r["source_commit"] == summary["source_commit"] and summary["independent_agreement"]
            and summary["full_capture"] and r["contract"] == dict(load(path), naconmax=96*64),
            "Unverified opening panel")
    artifacts = {z["path"]:z for z in r["artifacts"]}
    require(len(artifacts) == len(r["artifacts"]), "Duplicate input")
    groups = {}
    for case,(i,cell,v) in selected.items():
        group,slot = divmod(i,4)
        place = f"native/batch_{group:03d}/"
        if group not in groups:
            target = checked(d,artifacts[place+"controller.jsonl"])
            with target.open("rb") as stream:
                groups[group] = [json.loads(next(stream)) for _ in range(32)]
        rows = groups[group][slot::4]
        model = load(checked(d,artifacts[place+f"cell_{slot}/creature.json"]))
        require(model["descriptor"] == cell["descriptor"] and model["spec"]["effectiveness_factors"] == cell["motor_effectiveness"],
                "Changed setup")
        for tick,row in enumerate(rows):
            require(row["cell"] == slot and row["outer_step"] == tick and row["binding"]["cell_id"] == case
                    and row["binding"]["model_xml_sha256"] == model["binding"]["model_xml_sha256"]
                    and row["binding"]["descriptor_sha256"] == model["binding"]["descriptor_sha256"],
                    "Misordered input-only frame")
        yield cell,v,model,rows


def frames(core, host, wire, order):
    images, canonical, targets = [], [], []
    for t, row in enumerate(wire):
        request = row["resolution_request"]
        data = deliver(core, request, host)
        baseline = request["provider_request"]["deterministic_baseline"]
        require(encode(row["resolution"]) == encode(data["resolution"]) and baseline["semantic_step"] == t,
                "Input-only adaptation changed")
        images.append(data["baseline_mapping"])
        canonical.append(baseline)
        targets.append([entry["combined_canonical_target_velocity_rad_s"] for entry in baseline["ordered_commands"]])
    words = verify_frames(host, images, targets, order)
    return dict(frames=images, canonical=canonical, targets=targets, target_bits=words)


def packet_for(core, cell, v, model, rows, h, rev, route, attempt, digest):
    """Build one host input from a checked declaration and its eight input-only frames."""
    require(h in ALL and type(route) is bool, "Unregistered host")
    projected = signed_setup(cell,v,model)
    morphology = model["compiled"]["morphology"]
    binding = model["binding"]
    host = "godot_jolt" if h == ALL[-1] else h
    extras = dict(jolt_meter=meter.KIND, engine_sha256=meter.ENGINE) if h == ALL[-1] else {}
    packet = dict(schema_version=SCHEMA, feedback_schema=SESSION, host=host,
                  name=cell["descriptor"]["morphology_id"], cell_id=identity(h,cell["cell_id"]),
                  attempt_id=attempt, source_commit=rev, seed=SEED, assignment=cell,
                  envelope=projected, arm=ARMS[projected["index"]], descriptor=cell["descriptor"],
                  descriptor_sha256=binding["descriptor_sha256"], morphology=morphology,
                  morphology_sha256=binding["morphology_spec_sha256"], model_xml_sha256=binding["model_xml_sha256"],
                  height=model["spec"]["initial_qpos"][2], lateral_velocity_m_s=v, validate_only=False,
                  xml=model["model_xml"], godot_caps=[m["jolt_impulse"] for m in projected["motors"]],
                  controller_sha256=digest, frequency=120, input_only_controls=8,
                  decisions=145 if route else 1440, **extras, **frames(core,host,rows,morphology["ordered_actuator_ids"]))
    check_packet(packet,model)
    return packet


def build_packets(plan, rev, route, attempt, core):
    path = checked(ROOT,plan["opening"])
    chosen = roster(load(path),plan["survivors"],route)
    require(plan["hosts"] == list(ALL) and plan["seed"] == SEED and plan["route_steps"] == 145
            and plan["steps"] == 1440, "Transfer route or horizon")
    packets = {h:[] for h in ALL}
    for cell,v,source,rows in source_histories(path,plan["opening_result"],chosen):
        model = compile_creature(core,cell["descriptor"],cell["motor_effectiveness"])
        require(encode(model) == encode(source), "Input compilation drift")
        for h in ALL:
            packet = packet_for(core,cell,v,model,rows,h,rev,route,attempt,plan["controller_sha256"])
            packets[h].append(packet)
    ordered = [packet for h in ALL for packet in packets[h]]
    require(len(ordered) == len(set(p["cell_id"] for p in ordered)) == plan["route_worlds" if route else "main_worlds"],
            "Transfer roster")
    return ordered


def check_packet(packet, model):
    p = packet
    cell = p["assignment"]
    b, power, arm, side = parse(cell["cell_id"])
    endpoint = ALL[-1] if meter.measured(p) else p["host"]
    original = load(D / "creature_opening_amplitude_v1.json")
    controls = [x for x in original["cells"] if x["cell_id"] == cell["cell_id"]]
    require(len(controls) == 1 and encode(cell) == encode(controls[0])
            and p["controller_sha256"] == "dea0c355f417b4bb6186a448135e8be4a0f996828f19dc4dfbaafbf7e8a34b2e"
            and type(p["seed"]) is type(p["decisions"]) is type(p["frequency"]) is type(p["input_only_controls"]) is int
            and (p["decisions"] != 145 or b == 2)
            and type(p["lateral_velocity_m_s"]) is float, "Unregistered signed input")
    require("continuation" not in p and p["schema_version"] == SCHEMA and p["feedback_schema"] == SESSION
            and p["host"] in ALL[:-1] and p["cell_id"] == identity(endpoint,cell["cell_id"])
            and p["descriptor"] == cell["descriptor"] == model["descriptor"]
            and p["name"] == p["descriptor"]["morphology_id"] and p["seed"] == SEED
            and p["arm"] == ARMS[arm] and p["decisions"] in (145, 1440) and p["frequency"] == 120
            and p["input_only_controls"] == 8 and type(p["validate_only"]) is bool
            and p["lateral_velocity_m_s"] == [-.0045,.0045][side] and power == 1 and b in BODIES,
            "Crossed host or signed role")
    check_projection(p, model)


def check_projection(p, model):
    """The initial eight frames exercise setup, without providing a live command."""
    cell = p["assignment"]
    require(len(p["canonical"]) == len(p["targets"]) == 8, "Input-only mapping count")
    for t,(base,vector) in enumerate(zip(p["canonical"],p["targets"],strict=True)):
        require(base["semantic_step"] == t and base["world_build_count"] == 0
                and not base["physics_state_modified"] and not base["physical_acceptance_authority"]
                and [a["actuator_id"] for a in base["ordered_commands"]] == p["morphology"]["ordered_actuator_ids"]
                and encode(vector) == encode([a["combined_canonical_target_velocity_rad_s"] for a in base["ordered_commands"]]),
                "Input-only command changed")
    output = signed_setup(cell,p["lateral_velocity_m_s"],model)
    require(encode(output) == encode(p["envelope"])
            and [x["jolt_impulse"] for x in output["motors"]] == p["godot_caps"]
            and p["morphology"] == model["compiled"]["morphology"] and p["xml"] == model["model_xml"]
            and p["descriptor_sha256"] == model["binding"]["descriptor_sha256"]
            and p["morphology_sha256"] == model["binding"]["morphology_spec_sha256"]
            and p["model_xml_sha256"] == output["original_xml"] and p["height"] == model["spec"]["initial_qpos"][2]
            and p["target_bits"] == verify_frames(p["host"],p["frames"],p["targets"],p["morphology"]["ordered_actuator_ids"]),
            "Changed transfer limits or mapping")


class SignedSession(Session):
    def __init__(self,core,packet):
        self.core, self.packet, self.index = core, packet, 0
        self.controller = Cell(core,packet["assignment"],seed=packet["seed"])
        try:
            check_packet(packet,self.controller.creature)
        except BaseException:
            self.controller.close()
            raise
