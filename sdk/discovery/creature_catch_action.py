"""Move the front feet during approach while only the rear feet are present.

Derive the correction from the state delivered to the controller. Keep
the original landing program's latch. No solved contact force or later
observation participates in planning the current command.
"""

import math

from creature_batch import bridge, require
from creature_catch_roster import CANDIDATES, checked
from creature_pitch_landing import Cell as Landing
from creature_righting import RightingBatch, finite, quaternion_rotation
from creature_tuck_motion import Cell as Prepared
from creature_tuck_outcomes import f32


SEED = 1062602
HIPS = (0, 2)


def cue(state, spec, res, previous, code):
    require(type(previous) is int and previous in (0,1,2) and type(code) is int and code in (3001,3002),
            "Unknown front hip intervention")
    contacts = state["ordered_contact_observations"]
    require(type(contacts) is list and len(contacts) == 4
            and [v["contact_site_id"] for v in contacts] == [v["contact_site_id"] for v in spec["contact_sites"]]
            and all(type(c["presence"]) is type(c["bears_support"]) is bool
                    and (c["presence"] or not c["bears_support"]) for c in contacts), "Unexpected foot observation")
    q = state["base_pose_world"]["orientation_xyzw"]
    spin = state["base_twist_world"]["angular_velocity_rad_s"]
    require(set(q) == set("xyzw") and set(spin) == set("xyz")
            and all(finite(x) for x in [*q.values(), *spin.values()]), "Unexpected pitch input")
    r = quaternion_rotation([q[a] for a in "xyzw"])
    wx, wy, wz = [spin[a] for a in "xyz"]
    magnitude = math.hypot(wx, wy, wz)
    pitch = float(wx*r[0,2] + wy*r[1,2] + wz*r[2,2])
    # d(up)/dt due to positive local Z rotation.
    derivative = float(-r[1,0]*pitch)
    feet = [v["presence"] for v in contacts]
    require(res["observed_up_dot"] == float(r[1,1]) and all(finite(x) for x in (pitch,derivative,magnitude)),
            "Inconsistent trunk orientation")
    visible = (res["phase"] == "upright_stance" and feet == [False, False, True, True]
               and res["observed_up_dot"] >= .985 and pitch < -.5 and derivative > 0.)
    # 0 waits, 1 applies while the condition holds, 2 never re-arms.
    stage = 2 if previous == 2 else (1 if visible else 2 if previous == 1 else 0)
    sign = 1 if code == 3001 else -1
    bias = sign*1.2 if stage == 1 else 0.
    return dict(program=code, stage_before=previous, stage=stage, condition=visible,
                speed=magnitude, pitch=pitch, contribution=derivative, presence=feet,
                velocity_bias=bias, raw_command=state["semantic_step"])


def intervene(planned, spec, stage, code):
    res = planned["resolution"]
    state = planned["request"]["state"]
    change = cue(state, spec, res, stage, code)
    reference = list(planned["native_targets"])
    commands = res["ordered_commands"]
    require(len(reference) == len(commands) == 8 and not res["safe_no_actuation"]
            and not res["trained"] and res["landing"]["code"] == 1131, "Missing original response")
    if change["stage"] == 1:
        for j in HIPS:
            joint = spec["joints"][j]
            angle = state["ordered_joint_observations"][j]["position_rad"]
            cmd = commands[j]
            previous = res["previous_canonical_velocities_rad_s"][j]
            require(joint["axis_parent_unit"] == dict(x=0.,y=0.,z=1.)
                    and spec["actuators"][j]["maximum_target_speed_rad_s"] == cmd["maximum_speed_rad_s"] == 3.5
                    and cmd["proposed_velocity_rad_s"] == -12.*angle
                    and cmd["target_position_rad"] == 0., "Unexpected upright hip proposal")
            speed = cmd["proposed_velocity_rad_s"]+change["velocity_bias"]
            limited = min(3.5, max(-3.5, speed))
            ramp = max(previous-.2, min(previous+.2, limited))
            # Respect the original joint guard even if it overrides slew.
            low = min(0., (joint["lower_limit_rad"]-angle)/bridge.CONTROLLER_DT_S)
            high = max(0., (joint["upper_limit_rad"]-angle)/bridge.CONTROLLER_DT_S)
            target = max(low, min(high, ramp))
            cmd.update(proposed_velocity_rad_s=speed, canonical_velocity_rad_s=target,
                       speed_limited=limited != speed, slew_limited=ramp != limited, joint_guard_applied=ramp != target)
            planned["native_targets"][j] = target
    after = planned["native_targets"]
    change.update(same_input=reference, changed=[j for j in HIPS if f32(reference[j]) != f32(after[j])])
    res["catch"] = change
    return planned


class Cell(Landing):
    expected_seed = SEED
    check_cell = staticmethod(checked)

    def __init__(self, core, declaration, seed):
        Prepared.__init__(self, core, declaration, seed)
        limb = self.check_cell(declaration)["limb"]
        self.treatment = declaration["code"]
        code = 1131 if self.treatment in CANDIDATES else self.treatment
        # The permanent 1131 hold is symmetric. Its opening has already
        # been mapped left or right by the placement declaration.
        self.configure(code, 3 if limb == 2 else limb)
        self.stage = 0

    def plan(self, observation):
        require(self.step_index < 1440, "Catch horizon exceeded")
        record = super().plan(observation)
        if self.treatment not in (3001,3002):
            return record
        return intervene(record, self.spec, self.stage, self.treatment)

    def commit(self, record):
        require(record["request"]["state"]["semantic_step"] == self.step_index, "Catch command out of order")
        stage = self.stage
        if self.treatment in (3001,3002):
            tick = record["resolution"]["catch"]
            require(tick["program"] == self.treatment and tick["stage_before"] == stage
                    and tick["raw_command"] == self.step_index and tick["stage"] in (0,1,2)
                    and stage <= tick["stage"] <= stage+1, "Changed catch history")
            stage = tick["stage"]
        else:
            require("catch" not in record["resolution"], "Control altered by the response")
        super().commit(record)
        self.stage = stage


class Batch(RightingBatch):
    Controller = Cell
