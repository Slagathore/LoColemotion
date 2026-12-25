"""Separate typed role for the twelve-command rear right reference."""

from creature_batch import require
from creature_command_packet import encode
from creature_lean_return_inputs import HOST, label
import creature_lean_return_inputs as warning
import creature_signed_inputs as initial

SCHEMA = "locolemotion_reach_return_input_v1"
IMAGE = "f01be8b18e046f0b0f9c841cac9c056e9071b7a2db3343f67b17ee9f0e0a2707"
ARM = "discovery_outer_reach_v1"
EVENT = "first_03_to_023_from_alert"
LENGTH = 12
PROGRAMS = ("r7", "v187", "return", "reach")


def schedule(route):
    require(type(route) is bool, "Expected a role")
    for repeat in range(1 if route else 2):
        for body in ([2] if route else [2, 4]):
            for code in PROGRAMS if not repeat else PROGRAMS[::-1]:
                for side in (0, 1):
                    yield body, side, code, repeat


def continuation(code, repeat):
    require(code in PROGRAMS, "Unknown reach comparison")
    role = "return" if code == "reach" else code
    return dict(warning.continuation(role, repeat), program=code,
                observe=EVENT if role == "return" else None,
                reach_family=ARM if code == "reach" else None,
                reach_commands=LENGTH if code == "reach" else 0)


def base(packet):
    spec = packet["continuation"]
    code, group = spec["program"], spec["repetition"]
    b, _, _, side = initial.parse(packet["assignment"]["cell_id"])
    require(packet["schema_version"] == SCHEMA and packet["controller_sha256"] == IMAGE
            and encode(spec) == encode(continuation(code, group))
            and packet["cell_id"] == label(b, side, code, group), "Unbound reach rule")
    role = "return" if code == "reach" else code
    # Project only the assignment. Retain the actual image through validation.
    return dict(packet, schema_version=warning.SCHEMA, cell_id=label(b, side, role, group),
                continuation=warning.continuation(role, group))


def policy(packet):
    return warning.policy(base(packet))


def check_packet(packet, model):
    warning.check_packet(base(packet), model, reach=True)


def build_packets(plan, rev, route, attempt, core):
    originals = {p["cell_id"]: p for p in warning.build_packets(plan, rev, route, attempt, core, reach=True)}
    rows = []
    for b, side, code, repeat in schedule(route):
        source = originals[label(b, side, "return" if code == "reach" else code, repeat)]
        packet = dict(source, schema_version=SCHEMA, cell_id=label(b, side, code, repeat),
                      continuation=continuation(code, repeat))
        require(encode(base(packet)) == encode(source), "Crossed reach assignment")
        rows.append(packet)
    require(len(originals) == (6 if route else 24) and len(rows) == (8 if route else 32), "Reach roster")
    return rows
