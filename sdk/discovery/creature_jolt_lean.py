"""A single change of gait family using only the current Jolt observation."""

import math
from copy import deepcopy

from creature_batch import require
from creature_command_packet import encode
from creature_feedback_session import Session as Original
import creature_stride_transfer_inputs as base
from creature_stride_repeat_action import Cell
from run_creature_host_caps import load, D

SCHEMA = "locolemotion_jolt_lean_input_v1"
PROJECTS = ("godot_jolt", "godot_jolt_metered")
EARLY_END = 300
ACTIONS = ("keep", "swap", "v109")
VARIANT = {"r7": None, "v187": 187, "v109": 109}
FAMILY = {"r7": "lateral_wave", "v187": "discovery_stride_260_420_9",
          "v109": "discovery_stride_180_300_9"}


def schedule(route):
    require(type(route) is bool, "Jolt response role")
    for entry in base.schedule(route):
        if entry[0] in PROJECTS:
            for action in ACTIONS if entry[4] == 0 else ACTIONS[::-1]:
                yield (*entry, action)


def label(image, body, side, program, repeat, action):
    return base.label(image, body, side, program, repeat) + "_" + action


def variant(program, action, latched):
    require(program in ("r7", "v187") and action in ACTIONS and type(latched) is bool, "Unknown response")
    if not latched or action == "keep":
        return program
    if action == "v109":
        return action
    return "v187" if program == "r7" else "r7"


def previous(p):
    spec = p["continuation"]
    name = p["cell_id"]
    suffix = "_" + spec["action"]
    require(p["schema_version"] == SCHEMA and p["host"] == PROJECTS[0] and name.endswith(suffix)
            and spec["action"] in ACTIONS and type(p["decisions"]) is int
            and p["decisions"] in (EARLY_END, 1440)
            and encode(spec) == encode(dict(base.continuation(spec["program"], spec["repetition"]),
                                            action=spec["action"])), "Crossed Jolt response")
    # This projection checks the signed preparation only. Run the new packet with
    # its declared duration, ID and action throughout the actual session.
    return dict(p, cell_id=name[:-len(suffix)], schema_version=base.SCHEMA,
                decisions=209 if p["decisions"] == EARLY_END else 1440,
                continuation=base.continuation(spec["program"], spec["repetition"]))


def build_packets(plan, rev, route, attempt, core):
    frozen = load(D / "creature_stride_transfer_v1.json")
    require(plan["hosts"] == list(PROJECTS) and plan["controller_sha256"] == base.IMAGE
            and (plan["route_steps"], plan["steps"], plan["seed"]) == (300, 1440, 1062259),
            "Unregistered Jolt horizon")
    source = base.build_packets(frozen, rev, route, attempt, core)
    old = {p["cell_id"]: p for p in source}
    packets = []
    for case in schedule(route):
        prior = old[base.label(*case[:-1])]
        p = dict(deepcopy(prior), schema_version=SCHEMA, cell_id=label(*case),
                 decisions=EARLY_END if route else 1440,
                 continuation=dict(prior["continuation"], action=case[-1]))
        require(encode(previous(p)) == encode(prior), "Changed Jolt preparation")
        packets.append(p)
    require(len(packets) == len({p["cell_id"] for p in packets}) == (24 if route else 96),
            "Missing or duplicate Jolt response")
    return packets


def angle(snapshot):
    torso, = [r for r in snapshot["segments"] if r["id"] == "torso"]
    q = torso["q"]
    x, y, z, w = [q[k] for k in "xyzw"] if type(q) is dict else q
    require(all(type(u) in (int, float) and math.isfinite(u) for u in (x,y,z,w))
            and abs(x*x + y*y + z*z + w*w - 1.) < .0001, "Invalid Jolt orientation")
    return math.acos(min(1., max(-1., 1. - 2. * (x*x + z*z))))


class Watch:
    def __init__(self):
        self.tick = 0
        self.run = 0
        self.cue = None

    def accept(self, tick, tilt):
        require(type(tick) is int and tick == self.tick and 0 <= tick < 1440
                and type(tilt) in (int, float) and 0 <= tilt <= math.pi, "Invalid Jolt command boundary")
        self.tick += 1
        if 182 <= tick < EARLY_END and self.cue is None:
            self.run = self.run + 1 if tilt > .20 else 0
            if self.run == 3:
                self.cue = tick
        return self.cue


class LeanSession(Original):
    def __init__(self, core, packet):
        p = previous(packet)
        self.core, self.packet, self.index = core, packet, 0
        self.watch = Watch()
        self.controller = Cell(core, base.policy(p), seed=packet["seed"])
        try:
            base.check_packet(p, self.controller.creature)
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        cue = self.watch.accept(s["tick"], angle(s))
        spec = self.packet["continuation"]
        code = variant(spec["program"], spec["action"], cue is not None)
        # Preserve phase, memory, previous target and actuator limits.
        self.controller.variant = VARIANT[code]
        return super().respond(s, ticket)


def activation(p, samples, controls):
    n = p["decisions"]
    spec = p["continuation"]
    old = spec["program"]
    watch = Watch()
    require(len(samples) == n + 1 and len(controls) == n, "Incomplete early Jolt stream")
    first = None
    for k,c in enumerate(controls):
        cue = watch.accept(samples[k]["tick"], angle(samples[k]))
        expected = variant(old, spec["action"], cue is not None)
        command = c["command"]["request"]
        family = command["command"]["gait_family_id"]
        require(command["state"]["semantic_step"] == k and c["reply"]["tick"] == k
                and family == FAMILY["r7" if k < 181 else expected], "Wrong Jolt family or switch clock")
        if k > 180 and family != FAMILY[old] and first is None:
            first = k
    require(samples[-1]["tick"] == n and first == (None if spec["action"] == "keep" else watch.cue),
            "Missing final Jolt step or wrong response")
    return dict(cue=watch.cue, first=first, initial=old, action=spec["action"],
                terminal=variant(old, spec["action"], watch.cue is not None))
