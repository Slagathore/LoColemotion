"""One additional return arm on the same signed assignments and controller image."""

from creature_batch import require
from creature_command_packet import encode
from creature_lean_return_inputs import HOST, IMAGE, label
import creature_lean_return_inputs as warning
import creature_signed_inputs as initial

SCHEMA = "locolemotion_plant_return_input_v1"
ARM = "discovery_stride_200_300_10"
EVENT = "first_03_to_023_from_alert"
PROGRAMS = ("r7", "v187", "return", "plant")


def schedule(route):
    require(type(route) is bool, "Expected a role")
    for repeat in range(1 if route else 2):
        for body in ([2] if route else [2, 4]):
            for code in PROGRAMS if not repeat else PROGRAMS[::-1]:
                for side in (0, 1):
                    yield body, side, code, repeat


def continuation(code, repeat):
    require(code in PROGRAMS, "Unknown plant comparison")
    before = "return" if code == "plant" else code
    return dict(warning.continuation(before, repeat), program=code,
                observe=EVENT if before == "return" else None,
                plant_family=ARM if code == "plant" else None)


def base(packet):
    spec = packet["continuation"]
    code, group = spec["program"], spec["repetition"]
    b, _, _, side = initial.parse(packet["assignment"]["cell_id"])
    require(packet["schema_version"] == SCHEMA and encode(spec) == encode(continuation(code, group))
            and packet["cell_id"] == label(b, side, code, group), "Unbound contact rule")
    role = "return" if code == "plant" else code
    return dict(packet, schema_version=warning.SCHEMA, cell_id=label(b, side, role, group),
                continuation=warning.continuation(role, group))


def policy(packet):
    return warning.policy(base(packet))


def check_packet(packet, model):
    warning.check_packet(base(packet), model)


def build_packets(plan, rev, route, attempt, core):
    originals = {p["cell_id"]:p for p in warning.build_packets(plan, rev, route, attempt, core)}
    result = []
    for b, side, code, repeat in schedule(route):
        prior = originals[label(b, side, "return" if code == "plant" else code, repeat)]
        p = dict(prior, schema_version=SCHEMA, cell_id=label(b, side, code, repeat),
                 continuation=continuation(code, repeat))
        require(encode(base(p)) == encode(prior), "Changed assignment")
        # The projection and frames were audited on the existing signed path.
        result.append(p)
    require(len(originals) == (6 if route else 24) and len(result) == (8 if route else 32), "Plant roster")
    return result
