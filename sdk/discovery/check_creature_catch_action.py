"""Read every proposal and applied target from the prepared state and prior velocities."""

import math
import struct

from creature_batch import bridge, require
from check_creature_catch_roster import originals, stroke
from check_creature_pitch_landing import decode
from check_creature_tuck_motion import strict


def word(x):
    return struct.pack(">f", x)


def action(pose, theta, past, index, bias):
    raw = -12.*theta if pose is None else 12.*(pose-theta)
    if index in (0,2):
        raw += bias
    limited = min(max(-3.5,raw),3.5)
    slewed = min(max(past-.2,limited),past+.2)
    lo, hi = (-.15,1.1) if index%2 else (-.72,.72)
    y = min(max(0., (hi-theta)/(1/120)), max(min(0., (lo-theta)/(1/120)), slewed))
    return raw, limited, slewed, y


def adjusted(state, status, invocation, t, ready, up, case, arm):
    def compare(x,y):
        return math.isfinite(x) and math.isclose(x,y, abs_tol=1.e-12,rel_tol=1.e-12)
    u = state["base_pose_world"]["orientation_xyzw"]
    x, y, z, w = [u[k] for k in "xyzw"]
    scale = math.fsum(k*k for k in (x,y,z,w))
    twist = state["base_twist_world"]["angular_velocity_rad_s"]
    a, b, c = [twist[k] for k in "xyz"]
    speed = math.sqrt(a*a+b*b+c*c)
    value = (2*(x*z+y*w)*a + 2*(y*z-x*w)*b + (scale-2*(x*x+y*y))*c)/scale
    contribution = -2*(x*y+w*z)*value/scale
    feet = [r["presence"] for r in state["ordered_contact_observations"]]
    seen = [j for j,site in enumerate(feet) if site]
    trigger = ready and up >= .985 and value < -.5 and contribution > 0. and seen == [2,3]
    start, stop = status
    if start is None and trigger:
        start = t
    if start is not None and stop is None and not trigger:
        stop = t
    active = 0 if start is None else (1 if stop is None else 2)
    bias = (1.2 if arm == 3001 else -1.2) if active == 1 else 0.
    changed = invocation["catch"]
    expected = dict(program=arm, stage_before=0 if status[0] is None else (1 if status[1] is None else 2),
                    stage=active, condition=trigger, presence=feet, raw_command=t)
    require(set(changed) == set(expected) | {"speed","pitch","contribution","velocity_bias","same_input","changed"}
            and strict({k:changed[k] for k in expected},expected)
            and all(compare(changed[k],v) for k,v in (("speed",speed),("pitch",value),
                    ("contribution",contribution),("velocity_bias",bias))), "Different front hip observation")
    return (start,stop), bias


class ControlReader:
    def __init__(self, cell, placements=originals, movement=stroke):
        self.p = cell["pose"]
        self.arm = cell["code"]
        self.program = movement(self.p,self.arm)
        self.binding = dict(placements()[self.p]["binding"],cell_id=cell["cell_id"],candidate_id=self.program["id"])
        self.velocities = [0.]*8
        self.latch = self.first_switch = self.first_effect = self.first_motion = None
        self.switches = self.effects = self.guards = self.t = 0
        self.status = (None,None)
        self.stance = []
        self.fallback = []

    def accept(self, cmd, body):
        t = self.t
        s = cmd["request"]["state"]
        native = cmd["native_observation"]
        q = native["qpos"]
        marks = cmd["resolution"]
        geometry = body["compiled"]["morphology"]["morphology_spec"]
        require(type(cmd["outer_step"]) is int and cmd["outer_step"] == s["semantic_step"] == t < 1440
                and s["sample_time_s"] == t*(1/120) and strict(cmd["binding"],self.binding)
                and len(q) == 15 and marks["previous_canonical_velocities_rad_s"] == self.velocities
                and marks["mode"] == self.program["mode"] and type(marks["safe_no_actuation"]) is bool
                and marks["trained"] is False, "Inconsistent catch input")
        if marks["safe_no_actuation"]:
            self.fallback.append(t)
        pose = s["base_pose_world"]
        captured = pose["orientation_xyzw"]
        rotation = bridge._canonical_rotation(native["xmat"][1])
        require(strict(captured,bridge._quaternion_xyzw(rotation)) and pose["position_m"]["y"] == q[2],
                "Crossed catch observation")
        x, y, z, w = [captured[k] for k in "xyzw"]
        up = 1.-2*(x*x+z*z)/math.fsum(v*v for v in (w,x,y,z))
        require(abs(marks["observed_up_dot"]-up) <= 5.e-15, "Catch alignment readback")
        upright = up >= .9 and q[2] >= .6*body["compiled"]["geometry"]["initial_torso_center_y_m"]
        half = self.program["half_period_steps"]
        second = t%(2*half) >= half
        phase = "upright_stance" if upright else ("rock_1" if second else "rock_0")
        if upright:
            self.stance.append(t)
        require(marks["phase"] == phase, "Catch posture phase")
        origin = [0.]*8 if upright else self.program["pose_b" if second else "pose_a"]
        goal = origin
        variant = self.arm in (1131,3001,3002)
        if variant:
            opening,level,hold = decode(1131,0 if self.p in (4,5) else 3)
            require(opening == 135 and level == .16, "Wrong landing shape")
            if self.latch is None and up >= level:
                self.latch = t
            if not upright and self.latch is not None:
                goal = hold
        else:
            require("landing" not in marks, "Control cannot switch")
        if self.arm in (3001,3002):
            self.status, bias = adjusted(s,self.status,marks,t,upright,up,self.p,self.arm)
        else:
            require("catch" not in marks, "Control cannot intervene")
            bias = 0.
        before, original, effective, breached = [], [], [], []
        for j,(pos,prior,a,b,joint,act,entry,source) in enumerate(zip(q[7:],self.velocities,origin,goal,
                geometry["joints"],geometry["actuators"],marks["ordered_commands"],
                s["ordered_joint_observations"],strict=True)):
            lo, hi = (-.15,1.1) if j%2 else (-.72,.72)
            require(joint["lower_limit_rad"] == lo and joint["upper_limit_rad"] == hi
                    and joint["joint_id"] == entry["joint_id"] == source["joint_id"]
                    and act["actuator_id"] == entry["actuator_id"] and entry["maximum_speed_rad_s"] == 3.5
                    and source["position_rad"] == pos, "Crossed catch joint or limit")
            crossed = not lo <= pos <= hi
            breached.append(crossed)
            first, desired = [abs(k)*(lo if k < 0 else hi) for k in (a,b)]
            # The brake requests zero velocity regardless of the residual angle.
            basic = pos if self.arm is None else desired
            original.append(action(pos if self.arm is None else first,pos,prior,j,0.)[3])
            before.append(action(basic,pos,prior,j,0.)[3])
            proposed, limited, slew, speed = action(basic,pos,prior,j,bias)
            actual = entry["canonical_velocity_rad_s"]
            require(entry["target_position_rad"] == desired and entry["observed_joint_limit_breach"] is crossed
                    and abs(entry["proposed_velocity_rad_s"]-proposed) <= 1.e-12
                    and entry["speed_limited"] is (proposed != limited)
                    and entry["slew_limited"] is (limited != slew) and entry["joint_guard_applied"] is (slew != speed)
                    and abs(actual-speed) <= 1.e-12 and word(actual) == word(speed), "Changed catch velocity")
            effective.append(actual)
            self.guards += int(slew != speed)
        require(len(effective) == 8 and effective == cmd["native_targets"]
                and strict(marks["observed_joint_limit_breaches"],breached), "Catch velocity packet")
        def different(a,b):
            return [j for j,(x,y) in enumerate(zip(a,b,strict=True)) if word(x) != word(y) and (x or y)]
        if variant:
            which = different(original,before)
            require(strict(marks["landing"],dict(code=1131,opening=135,level=.16,latch=self.latch,
                    original=original,changed=which)), "Changed landing onset")
            if which:
                self.switches += 1
                if self.first_switch is None:
                    self.first_switch = t
        if self.arm in (3001,3002):
            changed = different(effective,before)
            require(all(j in (0,2) for j in changed) and strict(marks["catch"]["same_input"],before)
                    and strict(marks["catch"]["changed"],changed), "Unmatched front hip effect")
            if changed:
                self.effects += 1
                if self.first_effect is None:
                    self.first_effect = t
        if self.first_motion is None and any(struct.unpack(">f",word(x))[0] for x in effective):
            self.first_motion = t
        self.velocities = effective
        self.t += 1
        return [struct.unpack(">f",word(x))[0] for x in effective]
