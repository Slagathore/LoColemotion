"""Score contacts and motion independently of any later standing or walking claim."""

import math
import xml.etree.ElementTree as ET

from creature_batch import require
from creature_cpu_impact import hip_offset
from creature_point_history import quat_vector


def up(q):
    return 1. - 2.*(q[4]**2 + q[5]**2)


def window_ok(values):
    return values is not None and all(math.isfinite(x) for x in values.values())


def terms(sample, direction, axis, center):
    """Keep the normal part and the complete applied wrench about the moving mass center."""
    normal, total, loads, points = [], [], {}, []
    for hit, wrench in zip(sample["contacts"], sample["world_wrench_on_geom1"], strict=True):
        a, b = hit["geom"]
        s = 1 if a == 0 else -1
        fx, fy, fz, tx, _, tz = [s*v for v in wrench]
        x, y, z = [u-v for u, v in zip(hit["position_m"], center, strict=True)]
        loads.setdefault(a+b, []).append(fz)
        if fz > 0.:
            points.append(hit["position_m"])
        normal.append(direction*axis[0]*y*fz)
        total.append(direction*(axis[0]*(y*fz-z*fy+tx) + axis[2]*(x*fy-y*fx+tz)))
    bearing = sorted(k for k, values in loads.items() if math.fsum(values) > 0.)
    return bearing, points, math.fsum(normal), math.fsum(total), math.fsum(math.fsum(row) for row in loads.values())


class Drop:
    def __init__(self, spec, creature):
        self.spec = spec
        self.opt = 2 + 2*spec["limb"]
        self.sign = spec["sign"]
        torso = ET.fromstring(creature["model_xml"]).find("worldbody/body")
        self.anchor = hip_offset(torso.findall("body")[spec["limb"]])
        pitch = math.radians(20)*spec["end"]
        self.axis = (math.cos(pitch), 0., -math.sin(pitch))
        self.step = 0
        self.commands = 0
        self.crossings = 0
        self.hit = None
        self.window = None
        self.normal, self.total, self.rates = [], [], []
        self.initial = self.last = None
        self.changes = []

    def command(self, t, cmd, obs):
        require(t == self.commands and self.step == t*5 and cmd["resolution"]["mode"] == "zero_velocity_brake"
                and cmd["native_targets"] == [0.]*8 and not cmd["resolution"]["safe_no_actuation"]
                and abs(obs["time_s"] - self.step/600.) < 1e-10, "Unexpected impact brake")
        self.commands += 1

    def solve(self, sample, phys):
        self.step += 1
        require(sample["step"] == self.step, "Impact solver clock")
        if self.step == 1:
            self.initial = up(sample["before_qpos"])
        self.crossings += int(bool(phys["out"]))
        self.last = up(sample["qpos"]) - self.initial
        loaded, points, normal, torque, force = terms(
            sample, self.sign, self.axis, sample["center_of_mass"])
        if not self.changes or loaded != self.changes[-1][1]:
            self.changes.append([self.step, loaded])
        if loaded and self.hit is None:
            before = sample["before_qpos"]
            target = quat_vector(before[3:7], self.anchor) + before[:3]
            require(force > 0. and points, "Positive load without support")
            offset = max(math.dist(p[:2], target[:2]) for p in points)
            self.hit = dict(step=self.step, bodies=loaded, error_m=round(offset, 10),
                            signed_arm_m=round(normal/force, 10), vertical_n=force,
                            normal_nm=normal, total_nm=torque)
        if self.hit is not None and self.window is None:
            self.normal.append(normal)
            self.total.append(torque)
            self.rates.append(self.sign * sample["qvel"][3])
            if len(self.normal) == 60:
                self.window = dict(normal_nms=round(math.fsum(self.normal)/600., 10),
                                   total_nms=round(math.fsum(self.total)/600., 10),
                                   rate_rad=round(math.fsum(self.rates)/600., 10),
                                   up_change=round(self.last, 10))

    def finish(self):
        require(self.step == self.spec["decisions"]*5 == self.commands*5, "Missing impact steps")
        target = bool(self.hit and self.hit["bodies"] == [self.opt] and self.hit["error_m"] <= .00005
                      and self.hit["signed_arm_m"] > 1.e-8)
        errors = [code for code, flag in (("joint", self.crossings), ("load", not self.hit),
                  ("window", not window_ok(self.window))) if flag]
        return dict(impact=dict(first=self.hit, window=self.window, target=target, final_up_change=round(self.last, 10),
                                limb=self.spec["limb"], tilt=self.spec["tilt"], supports=self.changes),
                    eligible=not errors, failure_codes=errors)


def validate_drop(row, role):
    data = row["impact"]
    start, window = data["first"], data["window"]
    count = role["decisions"] * 5
    require(row["nonzero"] == 0 and data["limb"] == role["limb"] and data["tilt"] == role["tilt"]
            and row["profile_id"] == role["declaration"]["profile"]["id"] == "zero_velocity_brake"
            and type(row["violations"]) is int and 0 <= row["violations"] <= count
            and math.isfinite(data["final_up_change"]), "Impact role changed")
    timeline = data["supports"]
    require(timeline and timeline[0][0] == 1 and all(
            type(t) is int and 1 <= t <= count and ids == sorted(set(ids))
            and all(type(n) is int and 1 <= n <= 9 for n in ids) for t, ids in timeline)
            and all(i[0] < j[0] and i[1] != j[1] for i, j in zip(timeline, timeline[1:])),
            "Incomplete impact timeline")
    entry = next((x for x in timeline if x[1]), None)
    require((entry is None) == (start is None) and (start is None or (
        entry == [start["step"], start["bodies"]] and start["vertical_n"] > 0.
        and start["error_m"] >= 0. and math.isfinite(start["total_nm"])
        and start["signed_arm_m"] == round(start["normal_nm"]/start["vertical_n"], 10))),
        "Missing first impact")
    require((window is not None) == (start is not None and start["step"]+59 <= count)
            and (window is None or window_ok(window) and set(window) == {
                "normal_nms", "total_nms", "rate_rad", "up_change"}), "Impact window changed")
    target = bool(start and start["bodies"] == [2 + 2*role["limb"]]
                  and start["error_m"] <= .00005 and start["signed_arm_m"] > 1.e-8)
    codes = [k for k, failed in (("joint", row["violations"]), ("load", not start),
             ("window", window is None)) if failed]
    require(data["target"] is target and row["failure_codes"] == codes and row["eligible"] is (not codes),
            "Impact grade changed")


def contrast(left, right):
    x, y = left["impact"], right["impact"]
    cap = bool(x["first"] and not x["target"] and y["target"])
    valid = left["eligible"] and right["eligible"]
    wins = {k: bool(x["window"] and y["window"] and y["window"][k] > 1e-8
                    and y["window"][k] - x["window"][k] > 1e-8)
            for k in ("total_nms", "rate_rad", "up_change")}
    return dict(loaded=cap, admissible=valid, improves=wins, turn=cap and valid and all(wins.values()))


def decision(route, details, groups, pairs):
    require(len(details) == (16 if route else 128) and len(groups) == (4 if route else 64)
            and len(pairs) == (8 if route else 0), "Incomplete impact comparison")
    results = []
    for group in groups:
        before, after = group["ids"][:2]
        events = group["edges"]["0:1"]["first"]
        require(details[before]["arm"] == "straight" and details[after]["arm"] == "tuck"
                and events.get("prepared") == events.get("observation") == 1
                and not any(k in events for k in ("control", "request", "numeric")), "Crossed impact pair")
        results.append(dict(case=group["case"], straight=before, tuck=after,
                            **contrast(details[before], details[after])))
    if route:
        require(all(v["impact"]["window"] for v in details.values())
                and all(p["grade_equal"] and not p["first"] for p in pairs), "Impact route incomplete")
        return dict(complete=True, windows=16, duplicates=8, common_brake=True), None
    count = lambda field: sum(r[field] for r in results)
    return None, dict(cases=results, loaded=count("loaded"), turns=count("turn"),
                      admissible=count("admissible"), common_load=count("loaded") == 64,
                      common_turn=count("turn") == 64)
