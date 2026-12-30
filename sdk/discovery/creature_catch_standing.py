"""Describe the full, uninterrupted ending and the timing of any catch.

Commands use the prepared state. Each recorded standing decision pairs
the completed state with contacts recorded for that same solve. Positive
force is a separate description of support and never changes that grade.
"""

import math

from creature_batch import require
from creature_righting import SELECTION, initial_metrics, measure
from creature_tuck_outcomes import NAMES, RANGES, up, violations


DISTAL = (3, 5, 7, 9)
CHECKS = ("alignment", "height", "angular_speed", "joint_limits", "four_contacts", "torso_clear")
ENDS = (240, 1320, 7200)


class Streak:
    def __init__(self):
        self.n = self.tail = self.longest = self.total = 0
        self.first = self.last = self.first_window = None
        self.longest_start = None

    def see(self, yes):
        self.n += 1
        if not yes:
            self.tail = 0
            return
        if self.first is None:
            self.first = self.n
        self.last = self.n
        self.total += 1
        self.tail += 1
        if self.tail > self.longest:
            self.longest = self.tail
            self.longest_start = self.n + 1 - self.tail
        if self.tail == 300 and self.first_window is None:
            self.first_window = self.n

    def view(self):
        return dict(first=self.first, last=self.last, count=self.total, longest=self.longest,
                    first_longest_start=self.longest_start, terminal=self.tail, first_300_end=self.first_window)


class Standing:
    def __init__(self, model):
        self.model = model
        self.height = model["compiled"]["geometry"]["initial_torso_center_y_m"]
        self.metric = initial_metrics()
        spec = model["compiled"]["morphology"]["morphology_spec"]
        names = model["spec"]["geom_names"]
        require(tuple(names) == NAMES and math.isfinite(self.height) and self.height > 0.
                and tuple(names.index(z["body_id"]+"_geom") for z in spec["contact_sites"]) == DISTAL
                and tuple((j["lower_limit_rad"], j["upper_limit_rad"]) for j in spec["joints"]) == RANGES,
                "Different standing geometry")
        require(tuple(SELECTION[k] for k in ("minimum_upright_dot", "minimum_height_ratio",
                "maximum_angular_speed_rad_s", "required_terminal_dwell_steps",
                "maximum_joint_limit_violation_steps")) == (.95, .75, .5, 300, 0), "Changed standing rule")
        self.n = 0
        self.joint_first = self.first_lost = self.first_terminal_miss = None
        self.failure_counts = {k: 0 for k in CHECKS}
        self.standing, self.pressure, self.both, self.spin_only = (Streak() for _ in range(4))
        self.intervals = {}

    def accept(self, row, loaded):
        q, v = row["qpos"], row["qvel"]
        step = row["step"]
        require(type(step) is int and step == self.n+1 <= 7200 and len(v) == 14
                and all(math.isfinite(t) for t in v), "Catch solve or velocity")
        level = up(q)
        geometry = set()
        for c in row["contacts"]:
            a, b = c["geom"]
            require(type(a) is type(b) is int and (a == 0) != (b == 0) and 1 <= a+b <= 9,
                    "Unexpected catch contact")
            geometry.add(a+b)
        require(loaded == sorted(set(loaded)) and set(loaded) <= geometry
                and all(type(j) is int for j in loaded), "Crossed contact and load")
        speed = math.sqrt(sum(t*t for t in v[3:6]))
        clear = not violations(q)
        feet = all(i in geometry for i in DISTAL)
        bearing = all(i in loaded for i in DISTAL)
        ok = (level >= .95, q[2]/self.height >= .75, speed <= .5, clear, feet, 1 not in geometry)
        passed = all(ok)
        measure(self.metric, row, self.model)
        if not clear and self.joint_first is None:
            self.joint_first = step
        if not passed:
            why = [k for k, state in zip(CHECKS, ok, strict=True) if not state]
            if step >= 6901:
                for key in why:
                    self.failure_counts[key] += 1
            if step >= 6901 and self.first_terminal_miss is None:
                self.first_terminal_miss = [step, why]
            if self.standing.tail and self.first_lost is None:
                self.first_lost = [step, why]
        self.standing.see(passed)
        self.pressure.see(bearing)
        self.both.see(bearing and passed)
        self.spin_only.see(bearing and sum(ok) == 5 and not ok[2])
        require(self.standing.tail == self.metric["terminal_upright_dwell_steps"]
                and self.standing.longest == self.metric["longest_upright_dwell_steps"],
                "Established standing grade differs")
        self.n = step
        if step in ENDS:
            self.intervals[str(step)] = dict(
                supported=self.standing.view(), loaded=self.pressure.view(), supported_loaded=self.both.view(),
                angular_speed_only_while_loaded=self.spin_only.view(), joint_first=self.joint_first,
                joint_solves=self.metric["joint_limit_violation_steps"], first_loss=self.first_lost)

    def finish(self):
        require(self.n == 7200 and tuple(map(int, self.intervals)) == ENDS, "Incomplete catch history")
        return dict(windows=self.intervals, terminal_missing=self.failure_counts,
                    first_terminal_failure=self.first_terminal_miss, last_300_supported=self.standing.tail >= 300,
                    stood=self.standing.tail >= 300 and self.joint_first is None)
