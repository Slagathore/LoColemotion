"""Wait for the first addition to the alert diagonal. Never rearm after a different change."""

from creature_batch import require
from creature_feedback_session import Session
from creature_lean_return_session import Watch, angle
from creature_plant_return_inputs import ARM, PROGRAMS, check_packet, policy
from creature_stride_action import program
from creature_stride_repeat_action import Cell as Previous

SITES = ("front_left_foot", "front_right_foot", "rear_left_foot", "rear_right_foot")
DIAGONAL = (True, False, False, True)
THREE = (True, False, True, True)


def feet(frame):
    contacts = frame["state"]["ordered_contact_observations"]
    require(tuple(z["contact_site_id"] for z in contacts) == SITES
            and all(type(z["presence"]) is bool and z["presence"] is z["bears_support"] for z in contacts),
            "Unbound contact sites")
    return tuple(z["presence"] for z in contacts)


class Cell(Previous):
    @staticmethod
    def select_command(opening, index, tick):
        require(opening == 7 and index in (None, 187, 128) and (index != 128 or tick >= 185),
                "Plant program outside return")
        family, amplitude = program(opening, index, tick)
        require(index != 128 or family == ARM, "Unexpected candidate")
        return family, amplitude


def follow(tick):
    return {tick + x for x in (0, 1, 6, 12)} if tick is not None else set()


class Landing:
    def __init__(self, code):
        require(code in PROGRAMS, "Unregistered plant role")
        self.code = code
        self.watch = Watch()
        self.waiting = False
        self.acquired = None

    def observe(self, t, radians, sites):
        require(type(sites) is tuple and len(sites) == 4 and all(type(x) is bool for x in sites),
                "Incomplete prepared contact")
        fire = self.watch.observe(t, radians)
        if self.code not in ("return", "plant"):
            return
        if t == fire:
            self.waiting = sites == DIAGONAL
        elif self.waiting and sites != DIAGONAL:
            self.waiting = False
            if sites == THREE:
                self.acquired = t

    def variant(self, t):
        if self.code == "r7":
            return None
        if self.code == "v187" or self.watch.alert is None or t < self.watch.alert:
            return 187
        if self.code == "plant" and self.acquired is not None and t >= self.acquired:
            return 128
        return None

    def apply(self, controller, t):
        require(self.watch.next_tick == t + 1 and controller.opening == 7
                and controller.variant == self.variant(t-1), "Changed policy before contact")
        if t in (self.watch.alert, self.acquired):
            controller.probes = tuple(sorted(set(controller.probes) | {t} | follow(self.acquired)))
        controller.variant = self.variant(t)


class PlantSession(Session):
    def __init__(self, core, packet):
        self.core, self.packet, self.index = core, packet, 0
        self.controller = Cell(core, policy(packet), seed=packet["seed"])
        try:
            check_packet(packet, self.controller.creature)
            self.landing = Landing(packet["continuation"]["program"])
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        require(type(s["tick"]) is int and s["tick"] == self.index < self.packet["decisions"], "Stale plant frame")
        torso, = [b for b in s["snapshot"]["ordered_bodies"] if b["body_id"] == "torso"]
        self.landing.observe(self.index, angle(torso["orientation_xyzw"]), feet(s))
        self.landing.apply(self.controller, self.index)
        return super().respond(s, ticket)
