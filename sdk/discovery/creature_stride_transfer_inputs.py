"""Fresh continuations from one registered opening on the exposed signed cases."""

from functools import lru_cache

from creature_batch import compile_creature, require
from creature_command_packet import encode
from creature_command_sources import checked
from creature_feedback_session import Session
from creature_signed_agreement import ALL
from creature_signed_audit import archive_tables, audit_projection
from creature_signed_envelope import signed_setup
import creature_signed_inputs as initial
import creature_stride_repeat as repeats
from creature_stride_repeat_action import Cell
from run_creature_host_caps import ROOT, D, load


SCHEMA = "locolemotion_stride_transfer_input_v1"
IMAGE = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd"
PROGRAMS = ("r7", "v187")
FAMILY = ("lateral_wave", "discovery_stride_260_420_9")


def schedule(route):
    require(type(route) is bool, "Stride transfer role")
    for host in ALL:
        for group in range(1 if route else 2):
            for body in ([2] if route else [2, 4]):
                for code in (PROGRAMS if group == 0 else PROGRAMS[::-1]):
                    for side in (0, 1):
                        yield host, body, side, code, group


def label(host, body, side, code, group):
    return f"{host}_{body}_1_7_{side}_{code}_{group}"


def continuation(code, group):
    require(code in PROGRAMS and type(group) is int and group in (0, 1), "Unregistered continuation")
    return dict(program=code, repetition=group, first_tick=181, family=FAMILY[PROGRAMS.index(code)])


@lru_cache(maxsize=16)
def template(body, side, code, group):
    """Resolve the policy declaration only. No prior simulator, outcome or state."""
    choices = []
    for file, (b, rep, _) in repeats.FILES.items():
        if (b, rep) != (body, group):
            continue
        for cell, speed, role in zip(*repeats.panel(file), strict=True):
            if role["start"] == side and role["opening"] == 7 and role["index"] == (187 if code == "v187" else None):
                require(speed == (-.0045, .0045)[side], "Stride start")
                choices.append((role["slot"], cell))
    require(len(choices) == (1 if code == "v187" else 2), "Stride policy coverage")
    # Both matching returns have the same definition. Bind the first declared slot.
    selected = min(choices, key=lambda item: item[0])[1]
    require(all(encode(dict(v, cell_id=selected["cell_id"])) == encode(selected) for _, v in choices),
            "Unequal control assignments")
    return selected


def policy(packet):
    b, power, opening, side = initial.parse(packet["assignment"]["cell_id"])
    spec = packet["continuation"]
    require((power, opening) == (1, 7) and b in (2, 4), "Wrong paired opening")
    cell = template(b, side, spec["program"], spec["repetition"])
    require(encode(cell) == encode(dict(packet["assignment"], cell_id=cell["cell_id"])),
            "Stride template differs from signed assignment")
    return dict(cell)


def check_packet(p, model):
    require(p["schema_version"] == SCHEMA and p["feedback_schema"] == initial.SESSION
            and p["controller_sha256"] == IMAGE, "Stride transfer schema or image")
    spec = p.get("continuation")
    require(type(spec) is dict and set(spec) == {"program", "repetition", "first_tick", "family"},
            "Missing continuation")
    code, group = spec["program"], spec["repetition"]
    require(encode(spec) == encode(continuation(code, group)), "Stride command schedule")
    cell = p["assignment"]
    b, condition, arm, side = initial.parse(cell["cell_id"])
    host = ALL[-1] if initial.meter.measured(p) else p["host"]
    saved = load(D / "creature_opening_amplitude_v1.json")
    reference = [v for v in saved["cells"] if v["cell_id"] == cell["cell_id"]]
    require(len(reference) == 1 and encode(cell) == encode(reference[0])
            and b in (2, 4) and condition == 1 and arm == 7 and p["arm"] == "rise_mid"
            and (p["decisions"] == 1440 or (b, group, p["decisions"]) == (2, 0, 209))
            and type(p["seed"]) is type(p["decisions"]) is type(p["frequency"]) is type(p["input_only_controls"]) is int
            and p["seed"] == 1062259 and p["frequency"] == 120 and p["input_only_controls"] == 8
            and type(p["validate_only"]) is bool and type(p["lateral_velocity_m_s"]) is float
            and p["lateral_velocity_m_s"] == (-.0045, .0045)[side] and p["host"] in ALL[:-1]
            and p["cell_id"] == label(host, b, side, code, group) and p["descriptor"] == cell["descriptor"] == model["descriptor"]
            and p["name"] == cell["descriptor"]["morphology_id"], "Crossed stride assignment")
    initial.check_projection(p, model)
    policy(p)


def build_packets(plan, rev, route, attempt, core):
    path = checked(ROOT, plan["opening"])
    chosen = initial.roster(load(path), [7], route)
    chosen = {k:v for k,v in chosen.items() if initial.parse(k)[2] == 7}
    require(len(chosen) == (2 if route else 4) and plan["hosts"] == list(ALL)
            and plan["controller_sha256"] == IMAGE and plan["seed"] == 1062259
            and plan["route_steps"] == 209 and plan["steps"] == 1440, "Stride panel size")
    origins = {}
    for cell, speed, source, rows in initial.source_histories(path, plan["opening_result"], chosen):
        model = compile_creature(core, cell["descriptor"], cell["motor_effectiveness"])
        require(encode(model) == encode(source), "Setup compilation")
        origins[cell["cell_id"]] = (cell, speed, model, rows)
    packets = []
    tables = archive_tables(load(checked(ROOT, plan["signed_transfer"])))
    for h, b, side, code, group in schedule(route):
        cell, speed, model, rows = origins[f"amplitude_{b}_1_7_{side}"]
        host = ALL[2] if h == ALL[-1] else h
        image = dict(jolt_meter=initial.meter.KIND, engine_sha256=initial.meter.ENGINE) if h == ALL[-1] else {}
        projection = signed_setup(cell, speed, model)
        binding, morphology = model["binding"], model["compiled"]["morphology"]
        p = dict(schema_version=SCHEMA, feedback_schema=initial.SESSION, host=host, cell_id=label(h,b,side,code,group),
                 source_commit=rev, attempt_id=attempt, seed=1062259, controller_sha256=IMAGE, frequency=120,
                 decisions=209 if route else 1440, input_only_controls=8, validate_only=False, arm="rise_mid",
                 assignment=cell, continuation=continuation(code, group), envelope=projection,
                 lateral_velocity_m_s=speed, height=model["spec"]["initial_qpos"][2],
                 descriptor=cell["descriptor"], name=cell["descriptor"]["morphology_id"],
                 morphology=morphology, descriptor_sha256=binding["descriptor_sha256"],
                 morphology_sha256=binding["morphology_spec_sha256"], model_xml_sha256=binding["model_xml_sha256"],
                 xml=model["model_xml"], godot_caps=[m["jolt_impulse"] for m in projection["motors"]],
                 **image, **initial.frames(core, host, rows, morphology["ordered_actuator_ids"]))
        check_packet(p, model)
        audit_projection(tables, p)
        packets.append(p)
    require(len(packets) == len({p["cell_id"] for p in packets}) == (16 if route else 64), "Stride coverage")
    return packets


class StrideSession(Session):
    def __init__(self, core, packet):
        self.core, self.packet, self.index = core, packet, 0
        self.controller = Cell(core, policy(packet), seed=packet["seed"])
        try:
            check_packet(packet, self.controller.creature)
        except BaseException:
            self.controller.close()
            raise
