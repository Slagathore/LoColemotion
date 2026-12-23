"""Extend only the three selected stride programs and the six frozen references to 12 s."""

import re

import creature_stride_action as short
from creature_batch import require

SELECTED = (187, 2, 109)
PROBES = short.PROBES + (520, 600, 720, 840, 960, 1080, 1200, 1320, 1439)
STEPS = 1440


def parse(name):
    require(type(name) is str and re.fullmatch(r"repeat_[24]_[01]_[0-3]_(r[012357]|v002|v109|v187)_[0-9]{2}", name),
            "Stride repeat identity")
    _, _, _, group, tag, pos = name.split("_")
    require(int(pos) < (12 if group == "3" else 22), "Stride repeat slot")
    code = int(tag[1:])
    return (code, None) if tag[0] == "r" else (short.FACTORS[code][0], code)


def command(opening, index, tick):
    require(type(tick) is int and 0 <= tick < STEPS and (index is None or index in SELECTED),
            "Undeclared continuation")
    # Only family and amplitude are selected here. The host and integrated phase
    # see the actual decision number, including every tick past the screen.
    return short.program(opening, index, tick)


class Cell(short.Cell):
    parse_role = staticmethod(parse)
    select_command = staticmethod(command)
    probes = PROBES


class Batch(short.wave.base.CreatureBatch):
    Controller = Cell
