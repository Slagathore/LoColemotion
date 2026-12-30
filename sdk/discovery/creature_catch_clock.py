"""Compare the measured history up to the first possible mechanical effect.

The trial stores the raw packets and solves. A small in-memory comparison
retains only the values needed to locate divergences. Slot and batch labels
can differ across copies. They are never observations of the moving body.
"""

import hashlib
import json
import math
import struct

from creature_batch import require
from creature_tuck_outcomes import up


def key(values):
    return hashlib.sha256(json.dumps(values, allow_nan=False, sort_keys=True,
                                     separators=(",",":")).encode()).digest()


def boundary(row, ground, points, total):
    q = row["qpos"]
    center = None
    if points:
        weight = math.fsum(w for _,w in points)
        require(math.isfinite(weight) and weight > 0., "Indefinite center of load")
        center = tuple(math.fsum((p[j]-total[j])*w for p,w in points)/weight for j in (0,1))
    pose = struct.pack("<29f", *q, *row["qvel"])
    return pose, up(q), tuple(ground), center


class Timeline:
    def __init__(self):
        self.start = None
        self.commands = []
        self.states = []

    def observe(self, record):
        require(record["outer_step"] == len(self.commands) and len(self.states) == 5*len(self.commands),
                "Comparison input clock")
        s = record["request"]["state"]
        scoped = [s["base_pose_world"], s["base_twist_world"], s["ordered_joint_observations"],
                  [[p["contact_site_id"],p["presence"],p["bears_support"]]for p in s["ordered_contact_observations"]]]
        raw = struct.pack("<8f", *record["native_targets"])
        self.commands.append((key(scoped),raw))

    def solve(self, row, load, points, center):
        require(row["step"] == len(self.states)+1 and len(self.commands) == 1+len(self.states)//5,
                "Comparison native clock")
        require(struct.pack("<8f",*row["ctrl"]) == self.commands[-1][1], "Unapplied command word")
        if self.start is None:
            self.start = struct.pack("<29f", *row["before_qpos"], *row["before_qvel"])
        self.states.append(boundary(row, load, points, center))


def zone(lo, hi):
    return dict(start=lo if lo <= hi else None, end=hi if lo <= hi else None, count=max(0,hi-lo+1),
                first_alignment=None, first_support=None, first_undefined=None, first_center=None,
                comparable_centers=0, peak_alignment=0., peak_x=None, peak_y=None)


def update(z, tick, l, r):
    _, left, loaded, c = l
    _, right, other, d = r
    z["peak_alignment"] = max(z["peak_alignment"],abs(left-right))
    if abs(left-right) > .00001 and z["first_alignment"] is None:
        z["first_alignment"] = tick
    if loaded != other and z["first_support"] is None:
        z["first_support"] = tick
    if (c is None) != (d is None) and z["first_undefined"] is None:
        z["first_undefined"] = tick
    if c is None or d is None:
        return
    z["comparable_centers"] += 1
    for channel, value in zip(("peak_x","peak_y"),(abs(c[0]-d[0]),abs(c[1]-d[1])),strict=True):
        z[channel] = max(value,z[channel] or 0.)
        if value > .00001 and z["first_center"] is None:
            z["first_center"] = tick


def compare(control, variant, effect):
    require(len(control.commands)==len(variant.commands)==1440
            and len(control.states)==len(variant.states)==7200 and control.start == variant.start
            and control.start is not None and (effect is None or type(effect) is int and 0 <= effect < 1440),
            "Unequal starting state or truncated response")
    possible = 5*effect+1 if effect is not None else None
    stay = 7200 if possible is None else possible-1
    first = dict(observation=None, word=None, numeric=None, state=None)
    for t, ((left,a),(right,b)) in enumerate(zip(control.commands,variant.commands,strict=True)):
        if left != right and first["observation"] is None:
            first["observation"] = t
        if a != b:
            if first["word"] is None:
                first["word"] = t
            if first["numeric"] is None and struct.unpack("<8f",a) != struct.unpack("<8f",b):
                first["numeric"] = t
    early, late = zone(1,stay), zone(stay+1,7200)
    for step,(a,b) in enumerate(zip(control.states,variant.states,strict=True),1):
        if first["state"] is None and a[0] != b[0]:
            first["state"] = step
        update(early if step <= stay else late,step,a,b)
    tolerance = all(early[k] is None for k in ("first_alignment","first_support","first_center","first_undefined"))
    def clean(k,last):
        return first[k] is None or first[k] > last
    exact = (clean("state",stay) and clean("word",stay//5-1)
             and clean("observation",min(stay//5,1439)) and tolerance)
    identified = exact and effect is not None and first["numeric"] == effect
    return dict(effect_command=effect, first_possible_step=possible, first=first, before=early, after=late,
                exact_inputs_and_states=exact, within_envelope=tolerance, identified=identified)
