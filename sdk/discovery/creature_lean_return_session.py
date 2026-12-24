"""Evaluate one causal alert on the current Rapier sample, before producing its command."""

import math

from creature_batch import require
from creature_feedback_session import Session
from creature_lean_return_inputs import ADVANCE, check_packet, policy
from creature_stride_repeat_action import Cell


def angle(q):
    if type(q) is dict:
        require(set(q) == set("xyzw"), "Orientation fields")
        q = [q[k] for k in "xyzw"]
    require(type(q) is list and len(q) == 4
            and all(type(v) in (int, float) and math.isfinite(v) for v in q)
            and abs(sum(v*v for v in q) - 1.) < .0001, "Unverified torso orientation")
    return math.acos(max(-1., min(1., 1. - 2. * (q[0]*q[0] + q[2]*q[2]))))


class Watch:
    def __init__(self):
        self.next_tick = 0
        self.run = 0
        self.alert = None

    def observe(self, tick, radians):
        require(type(tick) is int and tick == self.next_tick and tick < 1440
                and type(radians) is float and 0. <= radians <= math.pi, "Alert clock or angle")
        self.next_tick += 1
        self.run = self.run + 1 if tick >= 182 and radians > .2 else 0
        if self.alert is None and self.run == 3:
            self.alert = tick
        return self.alert


def apply(controller, code, alert, tick):
    require(code in ("return", "v187", "r7") and type(tick) is int and 0 <= tick < 1440
            and (alert is None or type(alert) is int and 184 <= alert <= tick), "Unreachable cue")
    returning = code == "return" and alert is not None
    before = None if code == "r7" or (returning and alert < tick) else 187
    require(controller.opening == 7 and controller.variant == before, "Changed policy before warning")
    if tick == alert:
        # Extend the ordinary probe journal without losing a scheduled probe at the same clock.
        controller.probes = tuple(sorted(set(controller.probes) | {tick}))
        if returning:
            controller.variant = None


class ReturnSession(Session):
    timed = False

    def __init__(self, core, packet):
        self.core, self.packet, self.index = core, packet, 0
        self.controller = Cell(core, policy(packet), seed=packet["seed"])
        try:
            check_packet(packet, self.controller.creature, timed=self.timed)
            self.watch = Watch()
            self.code = packet["continuation"]["program"]
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        require(type(s["tick"]) is int and s["tick"] == self.index < self.packet["decisions"], "Stale alert frame")
        torso, = [b for b in s["snapshot"]["ordered_bodies"] if b["body_id"] == "torso"]
        fired = self.watch.observe(self.index, angle(torso["orientation_xyzw"]))
        if self.code == "advance":
            # Keep measuring lean but return on the registered clock even if the warning never fires.
            apply(self.controller, "return", ADVANCE if self.index >= ADVANCE else None, self.index)
        else:
            apply(self.controller, self.code, fired, self.index)
        return super().respond(s, ticket)


class TimedSession(ReturnSession):
    timed = True
