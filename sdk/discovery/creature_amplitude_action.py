"""Change the public opening command without changing the adaptation provider."""

import re

import creature_gait_action as wave
from creature_batch import require

ARMS = ("fixed27", "repeat", "baseline", "scheduler", "hold_low", "rise_low", "hold_mid", "rise_mid")
PROFILES = ("joint_population_27", "joint_population_27", "baseline", "wave_0") + ("joint_population_27",)*4
SEED = 1062259


def parse(name):
    require(type(name) is str and re.fullmatch(r"amplitude_(2|4|19)_[01]_[0-7]_[01]", name),
            "Gait amplitude cell identity")
    return tuple(map(int, name.split("_")[1:]))


def level(index, tick):
    require(type(tick) is int and 0 <= tick < 288 and type(index) is int and 0 <= index < 8,
            "Command program or tick")
    if index < 4:
        return 1.
    initial = .25 if index < 6 else .625
    # The two return programs share the held input through decision 72.
    # Restore full amplitude over 64 decisions, using exactly representable fractions.
    progress = max(0, min(64, tick-72))/64 if index in (5, 7) else 0.
    return initial + (1.-initial)*progress*progress*(3.-2.*progress)


class Cell(wave.GaitCell):
    amplitude_at = staticmethod(level)

    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        _, _, self.index, _ = parse(declaration["cell_id"])
        require(declaration["profile"]["id"] == PROFILES[self.index] and seed == SEED
                and type(seed) is int and phase_mode == "clocked", "Unexpected gait amplitude control")
        super().__init__(core, declaration, seed=seed, phase_mode=phase_mode)

    def check_observation(self, observation):
        request = super().check_observation(observation)
        command = request["command"]
        require(command["gait_amplitude"] == 1. and command["phase_progression_mode"] == "clocked"
                and command["desired_planar_velocity_task_m_s"] == {"x": .2, "y": 0., "z": 0.},
                "Inherited gait command changed")
        command["gait_amplitude"] = self.amplitude_at(self.index, request["state"]["semantic_step"])
        return request


class Batch(wave.base.CreatureBatch):
    Controller = Cell
