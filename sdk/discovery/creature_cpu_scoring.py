"""One pass over full-precision CPU commands and completed solves, without physics."""

from collections import Counter
import math

from creature_batch import require
import creature_rear_arrival as gait
import creature_seek_window as seek


class Approach:
    def __init__(self, spec):
        self.k = spec["index"]
        self.side = spec["sign"]
        self.goal = [0.] * 8
        active = 2 if self.side == 1 else 0
        self.goal[active], self.goal[active+4] = 1.44, -1.44
        self.limit = 104 if self.k == 4 else 72
        self.release = None
        self.brake = 0
        self.near = self.longest = self.samples = 0
        self.first_five = self.first_exit = self.closest = self.at_hit = None
        self.end = None

    def command(self, tick, cmd, obs):
        u = cmd["resolution"]
        if self.k in (1, 4):
            require(u["approach_side"] == ("pose_a" if self.side == 1 else "pose_b"), "Wrong signed approach")
            withdrawn = u["approach_neutral"]
        else:
            withdrawn = u.get("spread_release", False)
        if self.k != 0:
            if withdrawn:
                if self.release is None:
                    self.release = tick
            require(withdrawn is (self.release is not None) and (withdrawn or tick < self.limit),
                    "Approach reentry or late neutral")
        if self.k == 3:
            require(u["brief_brake"] is (not withdrawn and tick < 12), "Short brake history")
            self.brake += int(u["brief_brake"])
        braking = self.k == 0 or (self.k == 3 and not withdrawn and tick < 12)
        if braking:
            require(u["mode"] == "zero_velocity_brake" and not any(cmd["native_targets"]), "Nonzero brake")
        pose = self.goal if self.k in (1, 4) else [1.2, 0., 1.2, 0., -1.2, 0., -1.2, 0.]
        if withdrawn or braking:
            pose = [0.] * 8
        require(all(abs(r["target_position_rad"] - x) <= 1e-12
                    for r, x in zip(u["ordered_commands"], pose, strict=True)), "Approach pose drift")

    def solve(self, r, state):
        step = r["step"]
        if step > 5 * (self.limit if self.release is None else self.release):
            return
        error = max(abs(x-y) for x, y in zip(r["qpos"][7:], self.goal, strict=True))
        self.samples += 1
        self.near = self.near + 1 if error <= .05 else 0
        self.longest = max(self.longest, self.near)
        point = dict(step=step, error=error, feet=sorted(state["at_floor"] & {3, 5, 7, 9}),
                     bearing=sorted(state["positive"] & {3, 5, 7, 9}), up=state["up"])
        self.end = point
        if self.closest is None or error < self.closest["error"]:
            self.closest = point
        if self.near == 5 and self.first_five is None:
            self.first_five, self.at_hit = step, point
        if self.first_five is not None and not self.near and self.first_exit is None:
            self.first_exit = step

    def finish(self):
        require((self.release is None) == (self.k == 0), "Approach neutral deadline absent")
        history = dict(first_five=self.first_five, samples=self.samples, longest=self.longest, tail=self.near,
                       at_hit=self.at_hit, closest=self.closest, first_exit=self.first_exit, end=self.end)
        item = dict(candidate_index=self.k, approach=history, brake_steps=self.brake,
                    seek_release=self.release if self.k in (1, 4) else None,
                    release=self.release if self.k in (2, 3) else None)
        item["acquired"] = seek.acquired(item)
        return item


def transfer_point(r):
    """Sum forces per foot before testing strict positivity. Geometric contacts stay separate."""
    parts = [[] for _ in range(10)]
    for c, wrench in zip(r["contacts"], r["world_wrench_on_geom1"], strict=True):
        a, b = c["geom"]
        require(min(a, b) == 0 and 0 < a + b < 10, "External geometry")
        parts[a+b].append(wrench[:3] if a == 0 else [-v for v in wrench[:3]])
    loads = [[math.fsum(v[k] for v in values) for k in range(3)] for values in parts]
    force = list(map(math.fsum, zip(*loads, strict=True)))
    positive = math.fsum(max(0., v[2]) for v in loads)
    limbs = (3, 5, 7, 9)
    mask = sum(1 << k for k, g in enumerate(limbs) if parts[g])
    return r["step"], mask, [loads[g][2] for g in limbs], force, positive


class Walking:
    def __init__(self, spec):
        self.spec = spec
        self.profile = spec["declaration"]["profile"]
        self.height = math.inf
        self.tilt = 0.
        self.safe = self.ground = self.torso = self.force = self.absent = 0
        self.first = None
        self.window = []
        self.exposures = []
        self.plateau = []
        self.hip_actions = []
        self.fallback = Counter()
        self.safe_steps = set()
        self.early = dict(tilt=None, peak=0.)
        self.caps = self.slew = 0
        self.trajectory = {}

    def command(self, tick, cmd, obs):
        res = cmd["resolution"]
        reason = res["fallback_reason"]
        self.fallback[reason] += 1
        self.absent += int(reason == "provider_absent")
        if res["safe_no_actuation"]:
            self.safe += 1
            self.safe_steps.add(5*tick+1)
        motors = res["ordered_commands"]
        self.caps += sum(x["final_speed_clamped"] for x in motors)
        self.slew += sum(x["slew_clamped"] for x in motors)
        if self.spec["index"] >= 3:
            event = gait.compare_request(dict(cmd, outer_step=tick), self.profile, word=float)
            self.exposures.append(event)
            if event["active"]:
                self.hip_actions.append([tick, event["actual"], event["ordinary"], event["applied"]])
            if tick < 60:
                knee = motors[7]
                require(knee["actuator_id"] == "rear_right_knee_motor"
                        and (knee["proposed_correction_rad_s"] == -.25 or reason != "none"),
                        "Knee actuator or sign")
                self.plateau.append(reason == "none" and (tick < 24 or knee["applied_correction_rad_s"] == -.25))

    def solve(self, r, state):
        t = r["step"]
        angle = math.acos(max(-1., min(1., state["up"])))
        height = r["qpos"][2]
        self.tilt = max(self.tilt, angle)
        self.height = min(self.height, height)
        self.ground += int(bool(r["contacts"]))
        self.force += int(any(r["actuator_force_nm"]))
        torso = 1 in state["at_floor"]
        self.torso += int(torso)
        if self.first is None:
            for code, failed in (("safe_no_actuation", t in self.safe_steps), ("height", height < .25),
                                 ("tilt", angle > .6), ("torso_contact", torso)):
                if failed:
                    self.first = dict(code=code, step=t)
                    break
        if t <= 540:
            self.early["peak"] = max(self.early["peak"], angle)
            if t == 300:
                self.early["tilt"] = angle
            if t >= 300:
                self.window.append(transfer_point(r))
        if t in (300, 540, 720, 1440):
            self.trajectory[str(t)] = dict(planar=r["qpos"][:2], height=height, tilt=angle)

    def finish(self):
        n = self.spec["decisions"]
        codes = [name for name, failed in (("height", self.height < .25), ("tilt", self.tilt > .6),
                 ("torso_contact", self.torso > 0), ("safe_no_actuation", self.safe > 0),
                 ("no_ground_contact", self.ground < 1), ("no_actuator_force", self.force < 1)) if failed]
        if codes and self.first is None:
            self.first = dict(step=n*5, code=codes[0])
        result = dict(minimum_height_m=self.height, maximum_tilt_rad=self.tilt, ground_contact_steps=self.ground,
                      nonzero_force_steps=self.force, torso_contact_steps=self.torso, safe_no_actuation_steps=self.safe,
                      provider_absent=self.absent, fallback=dict(self.fallback), failure_codes=codes,
                      first_miss=self.first, early=self.early, eligible=not codes, reaction_samples=n*5,
                      transfer=gait.observe_window(self.window, self.first), speed_clamps=self.caps,
                      slew_clamps=self.slew, trajectory=self.trajectory)
        if self.spec["index"] >= 3:
            result.update(delivered=len(self.plateau) == 60 and all(self.plateau),
                          hip=gait.evidence(self.exposures, n), hip_actions=self.hip_actions)
        return result
