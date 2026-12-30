"""Rebuild the one-shot switch, motor history and full grid from captured inputs."""

import math

import numpy as np

from creature_batch import bridge, require
from check_creature_tuck_motion import policy, strict
from check_creature_end_pitch import placements


SEQUENCE = ("route", "front_near", "front_side", "rear_near", "rear_side")
CONTROLS = [None, 141, 135, 222]


def slots(role):
    if role == "route":
        return [(p, s, k) for p in (4, 5, 6, 7)
                for s, k in enumerate(CONTROLS + [1000, 1071, 1110, 1215])]
    index = SEQUENCE[1:].index(role)
    cursor = 41*index
    result = []
    for slot in range(256):
        if slot % 28 < 4:
            shift = (index + slot//28) % 4
            k = (CONTROLS[shift:] + CONTROLS[:shift])[slot % 4]
        else:
            k = 1000 + cursor
            cursor = (cursor + 53) % 216
        result.append((index+4, slot, k))
    return result


def decode(code, limb):
    require(type(code) is int and 1000 <= code < 1216 and type(limb) is int and limb in (0, 3),
            "Unknown landing action")
    pair, k = divmod(code-1000, 2)
    hip, opposite = divmod(pair, 3)
    level, same = divmod(hip, 4)
    approach, t = divmod(level, 3)
    offset, bend, far = (-.7, 0., .45, .9)[same], .8*k, .8*(opposite-1)
    if limb == 0:
        pose = [offset, bend, offset, bend, -far, 0., -far, 0.]
    else:
        pose = [far, 0., far, 0., -offset, bend, -offset, bend]
    return (141, 135, 222)[approach], (4, 10, 16)[t]/100, [v or 0. for v in pose]


def crosscheck(c, bindings):
    role, poses = c["tuck_role"], placements()
    require(c["study"] == "pitch_landing_v1" and c["seed"] == 1062554
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["readback"]["reference_check"] is (role == "route")
            and (c["outer_steps"], c["internal_steps_per_outer"], c["timestep_s"]) == (264, 5, 1/600)
            and c["capture_mode"] == "full" and "post_worker" not in c, "Invalid landing clock or role")
    for (p, slot, code), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        case = poses[p]
        if code in CONTROLS:
            profile = policy(case, code)
        else:
            opening, _, _ = decode(code, case["limb"])
            profile = dict(policy(case, opening), id="land_%d_%d" % (p, code))
        label = "landing_%s_%d_%03d" % (role, p, slot)
        expected = dict(cell_id=label, code=code, slot=slot, pose=p, role=role, profile=profile,
                        motor_effectiveness=[1]*8, descriptor=case["declaration"]["descriptor"])
        require(strict(expected, cell) and strict(bound, dict(case["binding"], cell_id=label, candidate_id=profile["id"])),
                "Landing pose, command or slot mismatch")


class Replay:
    def __init__(self, case, code):
        self.code = code
        self.opening, self.level, pose = decode(code, case["limb"])
        self.control = policy(case, self.opening)
        self.hold = dict(self.control, pose_a=pose, pose_b=pose)
        self.alerts = []
        self.differences = []
        self.current = 0

    def changed(self, cmd, q, t, past, body):
        # The host builds its controller pose from the prepared torso matrix.
        # Keep the separate generalized position stream for motion scores.
        sensor = cmd["native_observation"]
        require(sensor["qpos"] == q and len(sensor["xmat"][1]) == 9, "Crossed landing observation")
        pose = cmd["request"]["state"]["base_pose_world"]
        captured = pose["orientation_xyzw"]
        rotation = bridge._canonical_rotation(sensor["xmat"][1])
        require(strict(captured, bridge._quaternion_xyzw(rotation)) and pose["position_m"]["y"] == q[2],
                "Changed landing torso observation")
        return self.from_pose(cmd, q, t, past, body, captured)

    def from_pose(self, cmd, q, t, past, body, captured):
        """The caller has independently verified the engine-specific torso observation."""
        res = cmd["resolution"]
        x, y, z, w = (captured[key] for key in "xyzw")
        up = 1-2*(x*x+z*z)/math.fsum(v*v for v in (w, x, y, z))
        require(type(t) is int and self.current == t and 0 <= t < 264
                and abs(up - res["observed_up_dot"]) < 5e-15
                and (up >= self.level) == (res["observed_up_dot"] >= self.level), "Landing level drift")
        if up >= self.level:
            self.alerts.append(t)
        first = min(self.alerts, default=None)
        self.current += 1

        # The unchanged comparison uses the actual preceding velocities, even after the switch.
        spec = body["compiled"]
        stance = up >= .9 and q[2] >= .6*spec["geometry"]["initial_torso_center_y_m"]
        which = "pose_b" if t//self.control["half_period_steps"] % 2 else "pose_a"
        aim = [0.] * 8 if stance else self.control[which]
        reference = []
        for value, prev, pos, joint in zip(aim, past, q[7:], spec["morphology"]["morphology_spec"]["joints"], strict=True):
            lo, hi = joint["lower_limit_rad"], joint["upper_limit_rad"]
            angle = abs(value)*(lo if value < 0 else hi)
            speed = max(-3.5, min(3.5, (angle-pos)*12))
            limited = min(prev+.2, max(prev-.2, speed))
            reference.append(min(max(0., (hi-pos)/(1/120)), max(limited, min(0., (lo-pos)/(1/120)))))
        old, actual = np.asarray([reference, cmd["native_targets"]], dtype=np.float32)
        changed = np.flatnonzero(old != actual).tolist()
        require(strict(res["landing"], dict(latch=first, opening=self.opening, code=self.code,
                level=self.level, original=reference, changed=changed)) and (not changed or first is not None),
                "Landing continuation, onset or word mismatch")
        if changed:
            self.differences.append(dict(command=t, indices=changed, old=old.tolist(), actual=actual.tolist()))
        return self.hold if self.alerts else self.control

    def summary(self):
        require(self.current == 264, "Incomplete switch history")
        return dict(latch=min(self.alerts, default=None), first=next(iter(self.differences), None),
                    level=self.level, opening=self.opening, count=len(self.differences),
                    delivered=any(d["command"] < 48 for d in self.differences))


def grade_case(r, p, best, before, after):
    absolute = lambda value: value["duration"]["final_floor"] + value["initial_up"]
    a, b, z = r["prefix"]["minimum"], r["minimum"], absolute(r)
    extra = z - (r["prefix"]["final_gain"] + r["initial_up"])
    safe = not (r["prefix"]["vetoes"] or r["vetoes"])
    require(all(math.isfinite(x) for x in (a, b, z, extra, best, before, after))
            and safe == (r["admissible"] and r["prefix"]["admissible"]), "Unknown landing grade")
    local = safe and a > .00001 and b > .00001 and a-before > .00001 and b-after > .00001
    finish = local and z-best > .00001 and extra > .00001
    return dict(cell_id=r["cell_id"], pose=p, early=a, long=b, last=z,
          progress=extra, early_lead=a-before, long_lead=b-after, control_lead=z-best,
          margin=extra if extra < z-best else z-best, admissible=safe, local=local, finish=finish)


def independent_assessment(panels):
    require(list(panels) == list(SEQUENCE[1:]), "Landing grid incomplete")
    summary, cases = [], []
    for p, role in enumerate(SEQUENCE[1:], 4):
        group = panels[role]
        for (pose, slot, code), row in zip(slots(role), group, strict=True):
            require((pose, slot, code, 1062554, 80) == (row["pose"], row["slot"], row["code"], row["seed"],
                    row["pitch_degrees"]) and row["cell_id"] == "landing_%s_%d_%03d" % (role, p, slot),
                    "Unexpected main landing cell")
        old = [r for r in group if r["code"] is None or r["code"] < 1000]
        brakes = [r for r in old if r["code"] is None]
        absolute = lambda value: value["duration"]["final_floor"] + value["initial_up"]
        best = sorted(absolute(r) for r in old)[-1]
        before = sorted(r["prefix"]["minimum"] for r in brakes)[-1]
        after = sorted(r["minimum"] for r in brakes)[-1]
        summary.append(dict(pose=p, role=role, early_brake=before, long_brake=after, last_control=best,
                            controls=[r["cell_id"] for r in old]))
        selected = {}
        for r in group:
            if r["code"] in CONTROLS:
                continue
            selected[r["code"]] = grade_case(r, p, best, before, after)
        cases.append(selected)
    ranking = []
    for code in range(1000, 1216):
        runs = [pose[code] for pose in cases]
        counts = {k: len([r for r in runs if r[k]]) for k in ("admissible", "local", "finish")}
        ranking.append(dict(code=code, cases=runs, **counts, worst_margin=sorted(x["margin"] for x in runs)[0],
                            worst_last=sorted(x["last"] for x in runs)[0]))
    # Stable passes keep the initial ascending code order for a complete tie.
    for key in ("worst_last", "worst_margin", "admissible", "local", "finish"):
        ranking.sort(key=lambda row: row[key], reverse=True)
    return dict(controls=summary, ranking=ranking, screen_leads=[r["code"] for r in ranking
                if all(x["finish"] for x in r["cases"])], top_three=[r["code"] for r in ranking[:3]],
                starts=sum(map(len, panels.values())), alternatives=sum(map(len, cases)), unchanged=4*40,
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
