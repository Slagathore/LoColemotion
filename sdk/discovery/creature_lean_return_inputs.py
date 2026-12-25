"""Signed Rapier starts for the warning and timing experiments."""

from creature_batch import compile_creature, require
from creature_command_packet import encode
from creature_command_sources import checked
from creature_signed_audit import archive_tables, audit_projection
from creature_signed_envelope import signed_setup
import creature_signed_inputs as initial
import creature_stride_transfer_inputs as earlier
from run_creature_host_caps import ROOT, D, load

SCHEMA = "locolemotion_lean_return_input_v1"
TIMED = "locolemotion_timed_return_input_v1"
ADVANCE = 1080
IMAGE = earlier.IMAGE
PROGRAMS = ("r7", "v187", "return")
TIMED_PROGRAMS = PROGRAMS + ("advance",)
HOST = "rapier_parry"


def schedule(route, *, timed=False):
    require(type(timed) is bool, "Return cohort")
    roster = TIMED_PROGRAMS if timed else PROGRAMS
    require(type(route) is bool, "Lean role")
    for group in range(1 if route else 2):
        for body in ([2] if route else [2, 4]):
            for code in (roster if group == 0 else roster[::-1]):
                for side in (0, 1):
                    yield body, side, code, group


def label(body, side, code, group):
    return f"rapier_parry_{body}_1_7_{side}_{code}_{group}"


def continuation(code, group, *, timed=False):
    require(type(timed) is bool and code in (TIMED_PROGRAMS if timed else PROGRAMS)
            and type(group) is int and group in (0, 1), "Unexpected return program")
    return dict(program=code, repetition=group, first_tick=181,
                family="lateral_wave" if code == "r7" else "discovery_stride_260_420_9",
                monitor_from=182, angle_rad=.2, run_length=3,
                response="lateral_wave" if code in ("return", "advance") else "observe",
                **(dict(fixed_tick=ADVANCE if code == "advance" else None) if timed else {}))


def policy(packet):
    # All stride arms must start with the same provider, including its variant and clock.
    spec = dict(packet["continuation"])
    if spec["program"] in ("return", "advance"):
        spec["program"] = "v187"
    return earlier.policy(dict(packet, continuation=spec))


def _image(timed, reach):
    require(type(timed) is type(reach) is bool and not (timed and reach), "Crossed image role")
    if reach:
        from creature_reach_return_inputs import IMAGE as reachable
        return reachable
    return IMAGE


def check_packet(p, model, *, timed=False, reach=False):
    require(type(timed) is bool and p["schema_version"] == (TIMED if timed else SCHEMA) and p["feedback_schema"] == initial.SESSION
            and p["controller_sha256"] == _image(timed, reach) and p["host"] == HOST
            and not {"jolt_meter", "engine_sha256"}.intersection(p), "Not a Rapier return packet")
    spec = p.get("continuation")
    require(type(spec) is dict and set(spec) == {"program", "repetition", "first_tick", "family",
            "monitor_from", "angle_rad", "run_length", "response"} | ({"fixed_tick"} if timed else set()),
            "Missing warning program")
    code, group = spec["program"], spec["repetition"]
    require(encode(spec) == encode(continuation(code, group, timed=timed)), "Changed warning clock or return")
    cell = p["assignment"]
    b, condition, arm, side = initial.parse(cell["cell_id"])
    saved = load(D / "creature_opening_amplitude_v1.json")
    reference = [v for v in saved["cells"] if v["cell_id"] == cell["cell_id"]]
    require(len(reference) == 1 and encode(cell) == encode(reference[0])
            and b in (2, 4) and condition == 1 and arm == 7 and p["arm"] == "rise_mid"
            and (p["decisions"] == 1440 or (b, group, p["decisions"]) == (2, 0, 1200))
            and type(p["seed"]) is type(p["decisions"]) is type(p["frequency"]) is type(p["input_only_controls"]) is int
            and p["seed"] == 1062259 and p["frequency"] == 120 and p["input_only_controls"] == 8
            and type(p["validate_only"]) is bool and type(p["lateral_velocity_m_s"]) is float
            and p["lateral_velocity_m_s"] == (-.0045, .0045)[side]
            and p["cell_id"] == label(b, side, code, group) and p["descriptor"] == cell["descriptor"] == model["descriptor"]
            and p["name"] == cell["descriptor"]["morphology_id"], "Crossed return assignment")
    initial.check_projection(p, model)
    policy(p)


def build_packets(plan, rev, route, attempt, core, *, timed=False, reach=False):
    path = checked(ROOT, plan["opening"])
    chosen = initial.roster(load(path), [7], route)
    chosen = {k:v for k,v in chosen.items() if initial.parse(k)[2] == 7}
    require(len(chosen) == (2 if route else 4) and plan["hosts"] == [HOST]
            and plan["controller_sha256"] == _image(timed, reach) and plan["seed"] == 1062259
            and plan["route_steps"] == 1200 and plan["steps"] == 1440, "Lean panel size")
    origins = {}
    for cell, speed, source, rows in initial.source_histories(path, plan["opening_result"], chosen):
        model = compile_creature(core, cell["descriptor"], cell["motor_effectiveness"])
        require(encode(model) == encode(source), "Signed opening compilation")
        origins[cell["cell_id"]] = (cell, speed, model, rows)
    packets = []
    tables = archive_tables(load(checked(ROOT, plan["signed_transfer"])))
    for b, side, code, group in schedule(route, timed=timed):
        cell, speed, model, rows = origins[f"amplitude_{b}_1_7_{side}"]
        projection = signed_setup(cell, speed, model)
        binding, morphology = model["binding"], model["compiled"]["morphology"]
        p = dict(schema_version=TIMED if timed else SCHEMA, feedback_schema=initial.SESSION, host=HOST, cell_id=label(b, side, code, group),
                 source_commit=rev, attempt_id=attempt, seed=1062259, controller_sha256=plan["controller_sha256"], frequency=120,
                 decisions=1200 if route else 1440, input_only_controls=8, validate_only=False, arm="rise_mid",
                 assignment=cell, continuation=continuation(code, group, timed=timed), envelope=projection,
                 lateral_velocity_m_s=speed, height=model["spec"]["initial_qpos"][2],
                 descriptor=cell["descriptor"], name=cell["descriptor"]["morphology_id"],
                 morphology=morphology, descriptor_sha256=binding["descriptor_sha256"],
                 morphology_sha256=binding["morphology_spec_sha256"], model_xml_sha256=binding["model_xml_sha256"],
                 xml=model["model_xml"], godot_caps=[m["jolt_impulse"] for m in projection["motors"]],
                 **initial.frames(core, HOST, rows, morphology["ordered_actuator_ids"]))
        check_packet(p, model, timed=timed, reach=reach)
        audit_projection(tables, p)
        packets.append(p)
    require(len(packets) == len({p["cell_id"] for p in packets}) == ((8 if route else 32) if timed else (6 if route else 24)),
            "Return coverage")
    return packets
