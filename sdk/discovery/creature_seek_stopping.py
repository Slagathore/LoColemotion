"""Unprepared approach with a finite stopping distance for two assigned hip motors."""

import math

from creature_batch import require
import creature_seek_window as former

ID = "seek_stopping_envelope"
BEGIN, END = 72, 104
SLEW = .1
CAP = 2.5
DT = 1. / 120.


def speed(delta, bound):
    require(type(delta) in (int, float) and math.isfinite(delta)
            and type(bound) in (int, float) and math.isfinite(bound) and bound > 0.,
            "Invalid stopping distance or speed bound")
    if not delta:
        return 0.
    # To brake from v, the first n commands travel at least
    # (n*v - .05*n*(n-1))/120. At the speed cap, 25 commands suffice.
    # The tightest linear constraint is the one at the stopping step.
    limit = min((120.*abs(delta) + .05*n*(n-1))/n for n in range(1, 26))
    return math.copysign(min(limit, bound, CAP), delta)


def guarded(prior, current, lo, hi, requested, cap):
    require(all(type(x) in (int, float) and math.isfinite(x)
                for x in (prior, current, lo, hi, requested, cap))
            and lo < 0. < hi and 0. < cap <= CAP and abs(prior) <= cap,
            "Invalid stopping guard input")
    limited = max(-cap, min(cap, requested))
    slew = max(prior-SLEW, min(prior+SLEW, limited))
    # Preserve the existing position override even when a model is already out of range.
    final = max(min(0., (lo-current)/DT), min(max(0., (hi-current)/DT), slew))
    return dict(proposed_velocity_rad_s=requested, canonical_velocity_rad_s=final,
                speed_limited=limited != requested, slew_limited=slew != limited,
                joint_guard_applied=final != slew)


class Cell(former.Cell):
    deadlines = {**former.Cell.deadlines, ID: END}

    def plan(self, observation):
        record = super().plan(observation)
        if self.candidate["id"] != ID:
            return record
        require(self.candidate["mode"] == "rock" and "joint_braking" not in self.candidate
                and self.candidate["maximum_slew_rad_s_per_step"] == SLEW
                and self.candidate["maximum_speed_rad_s"] == CAP
                and self.candidate["position_gain_s_inv"] == 6. and self.candidate["half_period_steps"] == END,
                "Changed stopping policy or guard")
        resolution = record["resolution"]
        if self.step_index < BEGIN or resolution["approach_neutral"]:
            return record
        require(self.step_index < END and resolution["phase"] == "approach", "Outside stopping interval")
        # Only these two hip proposals change. The side latch, release guard and
        # remaining six commands still come from the original approach.
        side = resolution["approach_side"]
        require(side in ("pose_a", "pose_b"), "Unassigned side")
        front = 2 if side == "pose_a" else 0
        joints = record["request"]["state"]["ordered_joint_observations"]
        targets = record["native_targets"]
        for i in (front, front+4):
            order = resolution["ordered_commands"][i]
            joint = self.spec["joints"][i]
            lo, hi = joint["lower_limit_rad"], joint["upper_limit_rad"]
            cap = min(CAP, self.spec["actuators"][i]["maximum_target_speed_rad_s"])
            goal = .9*(hi if i == front else lo)
            x = joints[i]["position_rad"]
            require(goal == order["target_position_rad"] and cap == order["maximum_speed_rad_s"]
                    and resolution["previous_canonical_velocities_rad_s"][i] == self.previous[i],
                    "Changed stopping target or previous velocity")
            patch = guarded(self.previous[i], x, lo, hi, speed(goal-x, cap), cap)
            order.update(patch)
            targets[i] = patch["canonical_velocity_rad_s"]
        return record
