"""Clock the new velocity reference once on a measured support addition."""

from creature_batch import require
from creature_plant_return_session import Landing, PlantSession
from creature_reach_return_inputs import ARM, LENGTH, PROGRAMS, check_packet, policy
from creature_stride_action import program
from creature_stride_repeat_action import Cell as Previous


class Cell(Previous):
    @staticmethod
    def select_command(opening, index, tick):
        require(type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 1440,
                "Unbound reach command")
        if index == ARM:
            require(tick >= 185, "Early reach")
            return ARM, 1.
        require(index is None or type(index) is int and index == 187, "Unregistered stride")
        return program(opening, index, tick)


class Reach(Landing):
    def __init__(self, code):
        require(code in PROGRAMS, "Unregistered reach role")
        # Share the exact warning, one-shot latch and support test. Only
        # the output selected after acquisition differs from a return.
        super().__init__("return" if code == "reach" else code)
        self.program = code

    def variant(self, t):
        if self.program == "reach" and self.acquired is not None and self.acquired <= t < self.acquired + LENGTH:
            return ARM
        return super().variant(t)

    def alternate(self, t, active):
        # At withdrawal compare the actual return with one extra command
        # of tracking on the identical state. No shadow advances the world.
        if self.acquired is not None and self.acquired <= t <= self.acquired + LENGTH:
            return None if active == ARM else ARM
        return 187 if active is None else None


class ReachSession(PlantSession):
    def __init__(self, core, packet):
        self.core, self.packet, self.index = core, packet, 0
        self.controller = Cell(core, policy(packet), seed=packet["seed"])
        try:
            check_packet(packet, self.controller.creature)
            self.landing = Reach(packet["continuation"]["program"])
        except BaseException:
            self.controller.close()
            raise
