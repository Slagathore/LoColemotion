"""Discovery-only schedule. Preserve the prior state at fixed decision ticks for delivery checks."""

import copy
from dataclasses import asdict
from itertools import product
import re

import creature_amplitude_action as amplitude
import creature_gait_action as wave
from creature_batch import require

AXES = ((5, 7), (180, 200, 220, 240, 260, 280), (300, 360, 420, 480, 540, 600), (8, 9, 10))
FACTORS = tuple(product(*AXES))
PROBES = (180, 181, 193, 208, 224, 240, 271, 303, 351, 423, 519)
REFERENCES = (0, 1, 2, 3, 5, 7)
BASE = "lateral_wave"


def parse(name):
    require(type(name) is str and re.fullmatch(r"stride_[24]_[01]_[0-5]_(r[012357]|v[0-9]{3})_[0-9]{3}", name),
            "Stride identity")
    _, body, sign, group, arm, pos = name.split("_")
    code = int(arm[1:])
    require(int(pos) < 252, "Stride slot")
    if arm.startswith("r"):
        return code, None
    require(code < len(FACTORS), "Unknown stride variant")
    return FACTORS[code][0], code


def command(opening, index, tick):
    require(type(tick) is int and 0 <= tick < 520 and type(opening) is int and opening in REFERENCES,
            "Invalid stride step or opening")
    return program(opening, index, tick)


def program(opening, index, tick):
    require(type(opening) is int and opening in REFERENCES and type(tick) is int and 0 <= tick < 1440,
            "Outside discovery program")
    family = BASE
    if index is not None:
        require(type(index) is int and 0 <= index < len(FACTORS) and FACTORS[index][0] == opening,
                "Wrong stride return")
        _, period, reach, swing = FACTORS[index]
        if tick > 180:
            family = f"discovery_stride_{period}_{reach}_{swing}"
    return family, amplitude.level(opening, min(136, tick))


class Cell(wave.GaitCell):
    parse_role = staticmethod(parse)
    select_command = staticmethod(command)
    probes = PROBES

    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        self.opening, self.variant = self.parse_role(declaration["cell_id"])
        require(type(seed) is int and seed == amplitude.SEED and phase_mode == "clocked"
                and declaration["profile"]["id"] == amplitude.PROFILES[self.opening],
                "Stride provider, seed or mode")
        super().__init__(core, declaration, seed=seed, phase_mode=phase_mode)

    def check_observation(self, observation):
        request = super().check_observation(observation)
        cmd = request["command"]
        require(cmd["gait_family_id"] == BASE and cmd["gait_amplitude"] == 1.
                and cmd["phase_progression_mode"] == "clocked" and cmd["desired_heading_rad"] == 0.
                and cmd["desired_yaw_rate_rad_s"] is None
                and cmd["desired_planar_velocity_task_m_s"] == dict(x=.2, y=0., z=0.),
                "Unexpected stride request")
        cmd["gait_family_id"], cmd["gait_amplitude"] = self.select_command(
            self.opening, self.variant, request["state"]["semantic_step"])
        return request

    def record(self, observation, request, baseline, resolution_request, resolution):
        row = super().record(observation, request, baseline, resolution_request, resolution)
        # record runs before commit in both scalar and batch paths.
        if request["state"]["semantic_step"] in self.probes:
            row["stride_prior"] = dict(composition=asdict(self.composition_memory),
                                       provider=copy.deepcopy(self.provider_memory), previous=self.previous.copy())
        return row


class Batch(wave.base.CreatureBatch):
    Controller = Cell
