"""Reconstruct prepared side impacts from the stored walking descriptor, controls and constraint rows."""

import math

import numpy as np

from check_creature_point_history import D, encode, load, require


def roles(route):
    figures = load(D / "creature_hip_cap_result_v1.json")["nominal_models"]
    brake = dict(mode="zero_velocity_brake", id="zero_velocity_brake", pose_a=[0.]*8, pose_b=[0.]*8,
                 half_period_steps=120, position_gain_s_inv=8., maximum_speed_rad_s=3.5,
                 maximum_slew_rad_s_per_step=.2)
    declarations = []
    for b in ([19] if route else [19, 0, 1, 2, 4, 12, 21, 23]):
        for tilt in range(2):
            for limb in (((0, 3), (1, 2))[tilt] if route else range(4)):
                for slot in range(4 if route else 2):
                    tag = 1-slot if tilt and not route else slot
                    choice = int(tag in (1, 3))
                    base = figures[str(b)]
                    key = "_".join(map(str, ("cpu_impact", b, tilt, limb, tag)))
                    desc = dict(cell_id=key, motor_effectiveness=[1]*8, profile=brake, descriptor=base["descriptor"])
                    declarations.append(dict(body=b, trial="impact", tilt=tilt, sign=(1, -1)[limb%2],
                        end=(1, -1)[limb//2], index=choice, limb=limb, arm=["straight", "tuck"][choice],
                        repeat=tag in (2, 3), decisions=24 if route else 48, declaration=desc, binding=base["binding"]))
    return declarations


def placement(c, role, q, v):
    check_placement(c, role, q, v, 1, 1+2*role["limb"])


def check_placement(c, role, q, v, ninths, lowest):
    from actuation_recovery_mechanics import RigidTree
    tree = RigidTree(c["compiled"]["morphology"]["morphology_spec"])
    roll = (1.45 if role["tilt"] == 0 else math.pi/2) * -role["sign"]
    pitch = math.pi * role["end"]*ninths/9
    angles = [0.]*8
    if role["arm"] == "tuck":
        angles[role["limb"]*2] = -.67*role["end"]
    cr, sr = math.cos(roll/2), math.sin(roll/2)
    cp, sp = math.cos(pitch/2), math.sin(pitch/2)
    # Canonical Y is native Z. Canonical Z is native negative Y.
    quaternion = [cp*sr, -sp*sr, -sp*cr, cp*cr]
    data = tree.kinematics([0., 0., 0.], quaternion, angles)
    levels = []
    for item, p, mat in zip(tree.bodies, data["positions"], data["rotations"], strict=True):
        collision = item["collision"]
        if collision["kind"] == "box":
            vertical = sum(abs(mat[1, i])*collision["size_m"][k]/2 for i, k in enumerate("xyz"))
        else:
            require(collision["kind"] == "capsule")
            vertical = collision["radius_m"] + abs(mat[1, 1])*collision["length_m"]/2
        levels.append(p[1]-vertical)
    require(len(levels) == 9 and len(q) == 15 and q[:2] == [0., 0.] and v == [0.]*14
            and c["binding"] == role["binding"] and "recovery_compilation" not in c
            and max(abs(x-y) for x, y in zip(q[3:7], [cr*cp, sr*cp, cr*sp, -sr*sp], strict=True)) < 1e-13
            and abs(float(min(levels)) + q[2] - .005) < 1e-12 and q[7:] == angles)
    if role["index"]:
        require(levels.index(min(levels)) == lowest)
    return tree, levels


def motor(cmd, role, t, old, memory, c, q):
    v = cmd["resolution"]
    root = cmd["binding"]
    state = cmd["request"]["state"]
    settings = role["declaration"]["profile"]
    expected = dict(c["binding"], cell_id=role["declaration"]["cell_id"], candidate_id="zero_velocity_brake")
    require(encode(root) == encode(expected) and v["mode"] == settings["mode"] == "zero_velocity_brake"
            and v["schema_version"] == "locolemotion_righting_commands_v1" and not v["safe_no_actuation"]
            and not v["physical_acceptance_authority"] and not v["release_authority"] and not v["trained"]
            and v["previous_canonical_velocities_rad_s"] == old == cmd["native_targets"] == [0.]*8
            and len(v["ordered_commands"]) == 8 and state["sample_time_s"] == t*(1/120))
    model = c["compiled"]["morphology"]["morphology_spec"]
    violations = []
    for i, (action, joint, act, obs) in enumerate(zip(v["ordered_commands"], model["joints"],
                               model["actuators"], state["ordered_joint_observations"], strict=True)):
        require(math.isclose(obs["position_rad"], q[7+i], abs_tol=1e-10))
        breach = not joint["lower_limit_rad"] <= obs["position_rad"] <= joint["upper_limit_rad"]
        violations.append(breach)
        require(action["actuator_id"] == act["actuator_id"] and action["joint_id"] == joint["joint_id"] == obs["joint_id"]
                and action["proposed_velocity_rad_s"] == action["canonical_velocity_rad_s"] == 0.
                and action["maximum_speed_rad_s"] == min(3.5, act["maximum_target_speed_rad_s"])
                and not any(action[x] for x in ("speed_limited", "slew_limited", "joint_guard_applied"))
                and action["observed_joint_limit_breach"] is breach)
    require(violations == v["observed_joint_limit_breaches"])
    return cmd["native_targets"]


def point_error(points, q, c, limb):
    joint = c["compiled"]["morphology"]["morphology_spec"]["joints"][2*limb]
    xyz = joint["anchor_parent_m"]
    offset = np.array([xyz["x"], -xyz["z"], xyz["y"]])
    w, spin = q[3], np.asarray(q[4:7])
    target = q[:3] + offset + 2.*np.cross(spin, w*offset + np.cross(spin, offset))
    return round(max(math.hypot(p[0]-target[0], p[1]-target[1]) for p in points), 10)


def trace(sample, c, memory):
    role = memory["role"]
    if "impact" not in memory:
        first = sample["before_qpos"]
        memory["impact"] = dict(initial=1.-2.*(first[4]**2+first[5]**2), entry=None, changes=[], values=[])
    record = memory["impact"]
    facing = (1, -1)[role["limb"]%2]
    a = role["end"] * math.radians(20.)
    x, z = math.cos(a), -math.sin(a)
    normals, moments, forces, points = [], [], {}, []
    for hit, reaction in zip(sample["contacts"], sample["reactions"], strict=True):
        # Read the constraint vector at the original address, independently of the stored world wrench.
        dim, start = reaction["dim"], reaction["address"]
        local = sample["constraint"][start:start+dim]+[0.]*(6-dim) if start >= 0 else [0.]*6
        orientation = 1 if hit["geom"][0] == 0 else -1
        force = [orientation*math.fsum(w*n for w, n in zip(local[:3], hit["frame"][i::3], strict=True))
                 for i in range(3)]
        couple = [orientation*math.fsum(w*n for w, n in zip(local[3:], hit["frame"][i::3], strict=True))
                  for i in range(3)]
        r = np.subtract(hit["position_m"], sample["center_of_mass"])
        axis_moment = np.cross(r, force) + couple
        normals.append(facing*x*float(r[1])*force[2])
        moments.append(facing*(x*float(axis_moment[0]) + z*float(axis_moment[2])))
        forces.setdefault(sum(hit["geom"]), []).append(force[2])
        if force[2] > 0.:
            points.append(hit["position_m"])
    active = sorted(i for i in forces if math.fsum(forces[i]) > 0.)
    if not record["changes"] or active != record["changes"][-1][1]:
        record["changes"].append([sample["step"], active])
    if active and record["entry"] is None:
        normal = math.fsum(normals)
        upward = math.fsum(math.fsum(terms) for terms in forces.values())
        require(upward > 0. and len(points) > 0)
        miss = point_error(points, sample["before_qpos"], c, role["limb"])
        record["entry"] = dict(step=sample["step"], bodies=active, error_m=float(miss),
            signed_arm_m=round(normal/upward, 10), vertical_n=upward, normal_nm=normal, total_nm=math.fsum(moments))
    if record["entry"] and sample["step"] < record["entry"]["step"] + 60:
        record["values"].append((math.fsum(normals), math.fsum(moments), facing*sample["qvel"][3]))
    q = sample["qpos"]
    record["final"] = round(1.-2.*(q[4]**2+q[5]**2)-record["initial"], 10)
    if record["entry"] and sample["step"] == record["entry"]["step"] + 59:
        record["upright"] = record["final"]


def finish(m):
    r = m["impact"]
    first, arm = r["entry"], m["role"]["limb"]
    fields, errors = None, []
    if m["cross"]:
        errors.append("joint")
    if first is None:
        errors.append("load")
    if len(r["values"]) != 60:
        errors.append("window")
    else:
        nz, net, speed = [round(math.fsum(x)/600., 10) for x in zip(*r["values"], strict=True)]
        fields = dict(normal_nms=nz, total_nms=net, rate_rad=speed, up_change=r["upright"])
    hit = bool(first and first["bodies"] == [2*(arm+1)] and first["error_m"] <= 5.e-5 and first["signed_arm_m"] > 1.e-8)
    return dict(profile_id="zero_velocity_brake", eligible=not errors, failure_codes=errors,
        impact=dict(first=first, window=fields, target=hit, final_up_change=r["final"], limb=arm,
                    tilt=m["role"]["tilt"], supports=r["changes"]))


def verdict(route, samples, banks, duplicates):
    if route:
        require(len(duplicates) == 8 and all(not v["first"] and v["grade_equal"] for v in duplicates)
                and len(samples) == 16 and all(v["impact"]["window"] is not None for v in samples.values()))
        return dict(complete=True, windows=len(samples), duplicates=len(duplicates), common_brake=True), None
    require(not duplicates and len(banks) == 64 and len(samples) == 128)
    cases = []
    for bank in banks:
        controls, placement = bank["ids"]
        a, b = samples[controls], samples[placement]
        require(a["arm"] == "straight" and b["arm"] == "tuck" and a["nonzero"] == b["nonzero"] == 0)
        x, y = a["impact"], b["impact"]
        load = x["first"] is not None and not x["target"] and y["target"]
        clean = not a["failure_codes"] and not b["failure_codes"]
        ref, candidate = x["window"], y["window"]
        checks = {}
        for key in ("rate_rad", "up_change", "total_nms"):
            checks[key] = bool(ref and candidate and min(candidate[key], candidate[key]-ref[key]) > .00000001)
        cases.append(dict(case=bank["case"], straight=controls, tuck=placement, loaded=load,
                          admissible=clean, improves=checks, turn=all(checks.values()) and load and clean))
    return None, dict(cases=cases, loaded=sum(x["loaded"] for x in cases), turns=sum(x["turn"] for x in cases),
        admissible=sum(x["admissible"] for x in cases), common_load=all(x["loaded"] for x in cases),
        common_turn=all(x["turn"] for x in cases))
