"""Independent CPU packet, motor, support, delivery and endpoint reconstruction.

Only retained bytes and the original exposed controls are inputs. This reader
does not instantiate a new model, run the controller or call the first scorer.
"""

from dataclasses import dataclass
import math

from check_creature_point_history import D, require, load, digest, encode, body_hash

ARMS = ("fixed27", "repeat", "baseline", "immediate_minus", "knee_repeat", "cue_minus", "cue_plus")
SEEK_ARMS = ("zero_velocity_brake", "seek_prepared_once", "spread_then_extend",
             "brief_brake_then_spread", "seek_prepared_extended")


@dataclass(frozen=True)
class Panel:
    selector: str
    expected: str
    counts: tuple
    horizons: tuple
    digests: tuple

    @property
    def version(self):
        return "v1" if self.selector in ("cpu_prepared_release", "cpu_stopping", "cpu_fold", "cpu_side", "cpu_impact", "cpu_landing") else "v2"

    @property
    def PLAN(self):
        return D / f"creature_{self.selector}_{self.version}.json"

    @property
    def DESIGN(self):
        return D / f"creature_{self.selector}_design_{self.version}.json"

    def source_roles(self, route):
        require(type(route) is bool and digest(self.DESIGN) == self.expected)
        if self is LANDING:
            from creature_cpu_landing_readback import roles
            rows = roles(route)
        elif self is IMPACT:
            from creature_cpu_impact_readback import roles
            rows = roles(route)
        elif self is SIDE:
            from creature_cpu_side_readback import roles
            rows = roles(route)
        elif self is FOLD:
            from creature_cpu_fold_readback import roles
            rows = roles(route)
        elif self is TURN:
            from creature_prepared_cpu_readback import roles
            rows = roles(route)
        elif self is STOP:
            from creature_cpu_stopping_readback import assignments
            rows = assignments(route)
        else:
            rows = approach_rows(route) if self is SEEK else walking_rows(route)
        slot = 0 if route else 1
        require(len(rows) == self.counts[slot] and body_hash(rows) == self.digests[slot]
                and all(r["decisions"] == self.horizons[slot] for r in rows))
        return rows

    def grade(self, folder, route, report):
        from creature_cpu_reconstruction import rebuild
        return rebuild(folder, self, route, report)


LANDING = Panel("cpu_landing", "ae465086172625a237d99794d396e03535f0923cace23492853c167175087078", (16, 56), (264, 264),
                ("c31c775c4b873edd2400ccefff0a12e6cb95859c1d09d44c1336921eafd31bb5",
                 "347f8912b2094990e336b6f4d6ff8dad8e7861e8c22fb648a37b725aaf83f6a9"))
IMPACT = Panel("cpu_impact", "38e396aaf25a745ff5e9170d2d1e22c02c19a0767bd7ff1d622b6a3aa94ce109", (16, 128), (24, 48),
               ("909c44e127eff92fea92bad15489ed74c9c779907d9f71c5813af4b71efe4e0d",
                "d990aeec4e55d27bd6b37267b6f6c80ff965698b4034f039067a0a490bd2e9e1"))
SIDE = Panel("cpu_side", "b4d15d6662935d815fe85b24500ec17aeedbe9ecede6d6c065715ee199a0861d", (16, 48), (74, 1440),
             ("a532a345301da421f2a88ef9b2f8ea5f08377fb225dd1aeb6df610c848df440f",
              "02f195bc791a91cc788bacd8cc1d4af37d5bed6cbfd14e1759ab66ff9f4c46a7"))
FOLD = Panel("cpu_fold", "3524912871c2fc93b2cddaae9d777150decfdb912c7e830d95ab4c12aac1d335", (14, 60), (74, 1440),
             ("40f62481887a933a92676c83d1a5d6b7ae2818f884e2b2d84b7e0e913da3e1a6",
              "b350ef78da98309db7fba0f6b25bf6b3022ec449ddc8132cb31b39f200765ebd"))
STOP = Panel("cpu_stopping", "6ed8c40d1050b0785899bbb1ef46979ad622263d976aeb886403eea541baf875",
             (16, 72), (106, 1440), ("528776ceb6f9959b05867a9ecbfefeff632ec12d4580813b3adce192c8135706",
                                     "4c380b209b62a5f28bd1dda8852273c4483ef706ab7ed3c32d2f7e951df36574"))
TURN = Panel("cpu_prepared_release", "94d5338201d84a5179bfcd66568fc0d1841a3c64f5d5d20474ef4e393e785a49",
             (10, 48), (74, 1440), ("acbd02bef43fd187366e64a41142f7163ab4194c6f55ec25e856c65800c6fed9",
                                   "be94be224289593f8879fe2b14c2bc0ae6e6e612dd63197a7a718875d0d10839"))
SEEK = Panel("cpu_seek_duration", "db14c1081a16cc901d678747c132bc9a701739245ea3875aa25bfbb79de572d9",
             (12, 60), (106, 1440), ("95e03ef313463f57fe04b9454cbada114141d790c9424d4f061ccbc6eb044927",
                                     "8ae9f0f4e9eab763b0d489ada1c273c69eb9f4b9d99b641a7e85876535afd7e1"))
ARRIVAL = Panel("cpu_arrival", "d8d7f5f929cbbff3d6816a256b20942e494441b0686f3f269f094b1585276024",
                (14, 84), (108, 288), ("47b9a90b15b573136fbba7e586b31ac781e707bcfeef41cb7a6baf16d6a06bb3",
                                        "83a4cf0b5c1ebcae5383fd84486c3dd8e9eccf5f64f276e4879a783c0de49d68"))


def approach_rows(route):
    parent = load(D / "creature_seek_window_reference_inward_v1.json")["righting_spec"]
    require(parent == load(D / "creature_seek_window_reference_outward_v1.json")["righting_spec"])
    rows = []
    for i in range(12 if route else 60):
        group, k = divmod(i, 6 if route else 5)
        inward = group == 0 if route else group < 6
        b = (group // 2) % 3
        side = 1 - 2 * (group % 2)
        role = 4 if k == 5 else k
        name = f"cpu_seek_{b}_{int(inward)}_{group % 2}_{k}"
        require(parent["profiles"][role]["id"] == SEEK_ARMS[role])
        description = dict(cell_id=name, profile=parent["profiles"][role],
                           descriptor=parent["descriptors"][b], motor_effectiveness=[1]*8)
        rows.append(dict(arm=SEEK_ARMS[role], body=b, sign=side, inward=inward, index=role, repeat=k == 5,
                         trial="seek_duration", declaration=description, decisions=106 if route else 1440))
    return rows


def walking_rows(route):
    prior = load(D / "creature_rear_arrival_v1.json")
    cells = {r["cell_id"]: r for r in prior["cells"]}
    require(len(cells) == 84)
    out = []
    for b in ((2,) if route else (2, 4, 19)):
        order = (0, 2, 1, 3, 4, 5, 6) if route else (0, 1, 2, 3, 4, 5, 6) if b == 2 else (0, 1, 2, 3, 4, 6, 5)
        for k in order:
            for power in ((1,) if route else (0, 1)):
                for start in ((0, 1) if (power + b) % 2 else (1, 0)):
                    original = f"arrival_{b}_{power}_{k}_{start}"
                    value = cells[original]
                    require(value["motor_effectiveness"] == ([.75, .75, 1, 1]*2 if power else [1]*8))
                    out.append(dict(trial="arrival", arm=ARMS[k], condition=power, body=b, index=k,
                                    start=start, velocity=-.0045 if start == 0 else .0045,
                                    repeat=k in (1, 4), decisions=108 if route else 288,
                                    declaration=dict(value, cell_id="cpu_" + original)))
    return out


def start(path, role):
    spec = role["declaration"]
    name = spec["cell_id"]
    require(path.resolve(strict=True) == path and path.name == name and encode(role) == encode(load(path / "role.json")))
    require(load(path / "world-claimed.json") == dict(cell=name, attempt_id=path.parent.parent.name,
            role_sha256=digest(path / "role.json"), claim=digest(path.parent.parent / "consumed.json")))
    c, data = load(path / "creature.json"), load(path / "metadata.json")
    require(c["descriptor"] == spec["descriptor"] and c["binding"] == data["model"]["binding"]
            and c["spec"]["effectiveness_factors"] == spec["motor_effectiveness"]
            and c["binding"]["model_xml_sha256"] == digest(path / "model.xml")
            and c["model_xml"].encode() == (path / "model.xml").read_bytes()
            and data["timestep"] == 1/600 and data["cone"] == 1 and data["integrator"] == 3)
    q, v = data["initial"], data["velocity"]
    if role["trial"] == "landing":
        from creature_cpu_landing_readback import placed as place_transfer
        place_transfer(c, role, q, v)
    elif role["trial"] == "impact":
        from creature_cpu_impact_readback import placement
        placement(c, role, q, v)
    elif role["trial"] == "arrival":
        require(encode(q) == encode(c["spec"]["initial_qpos"]) and v == [0., role["velocity"]] + [0.]*12)
    else:
        from actuation_recovery_mechanics import RigidTree
        tree = RigidTree(c["compiled"]["morphology"]["morphology_spec"])
        a = role["sign"] * 1.45
        speed = role["sign"] * (-.25 if role["inward"] else .25)
        angles = [0.]*8
        if role["trial"] == "side":
            from creature_cpu_side_readback import placed
            a, angles = placed(role)
        elif role["trial"] == "fold":
            from creature_cpu_fold_readback import columns
            angles = columns(role)
        elif role["trial"] == "prepared_release":
            hip = 2 if role["sign"] > 0 else 0
            angles[hip], angles[hip+4] = 1.44, -1.44
        else:
            require(role["trial"] in ("seek_duration", "stopping"))
        rot = [math.sin(a/2), 0., 0., math.cos(a/2)]
        pose = tree.kinematics([0., 0., 0.], rot, angles)
        low = []
        for body, center, mat in zip(tree.bodies, pose["positions"], pose["rotations"], strict=True):
            geometry = body["collision"]
            if geometry["kind"] == "capsule":
                distance = abs(float(mat[1, 1])) * geometry["length_m"]/2 + geometry["radius_m"]
            else:
                require(geometry["kind"] == "box")
                import numpy as np
                extent = np.array([geometry["size_m"][k] for k in "xyz"])/2
                distance = float(abs(mat[1]) @ extent)
            low.append(float(center[1]) - distance)
        require(q == [0., 0., .005-min(low), rot[3], rot[0], 0., 0.] + angles
                and v == [0.]*3 + [speed] + [0.]*10)
    summary = dict(cell=name, steps=role["decisions"]*5, decisions=role["decisions"],
                   input_sha256=body_hash(role), controls_sha256=digest(path / "control.jsonl"),
                   solves_sha256=digest(path / "solves.jsonl"))
    require(load(path / "summary.json")["result"] == summary)
    return summary, c, data


def projection(shape, state):
    """Compute the left rear capsule height and vertical velocity in the public Y-up frame."""
    q = state["base_pose_world"]["orientation_xyzw"]
    vec = [q[c] for c in "xyz"]
    real = q["w"]
    norm = vec[0]*vec[0] + vec[1]*vec[1] + vec[2]*vec[2] + real*real
    require(abs(norm - 1.) <= 2e-5)

    def entry(i, j):
        if i == j:
            a, b = [v for k, v in enumerate(vec) if k != i]
            return 1. - (2./norm)*(a*a + b*b)
        rest = vec[3-i-j]*real
        return (2./norm)*(vec[i]*vec[j] + (rest if (i-j) % 3 == 1 else -rest))

    matrix = [[entry(r, c) for c in range(3)] for r in range(3)]
    f, span = shape["upper_length_fraction"], shape["hip_span_scale"]
    lengths = .35*f, .35*(1-f)
    a, b = state["ordered_joint_observations"][4:6]
    theta = a["position_rad"]
    phi = theta + b["position_rad"]
    along = lengths[0]*math.sin(theta) + lengths[1]*math.sin(phi)
    vertical = -lengths[0]*math.cos(theta) - lengths[1]*math.cos(phi)
    own = matrix[1][1]*along - matrix[1][0]*vertical
    lever = along - .20*span, vertical - .05, -.18*span
    world = [math.fsum(k*v for k, v in zip(lever, row, strict=True)) for row in matrix]
    control = state["base_twist_world"]
    angular = control["angular_velocity_rad_s"]
    rate = control["linear_velocity_m_s"]["y"]
    rate += angular["z"]*world[0]
    rate -= angular["x"]*world[2]
    rate += own*a["velocity_rad_s"]
    knee = lengths[1]*(matrix[1][0]*math.cos(phi) + matrix[1][1]*math.sin(phi))
    rate += knee*b["velocity_rad_s"]
    height = state["base_pose_world"]["position_m"]["y"] + world[1] - .04*shape["foot_radius_scale"]
    require(math.isfinite(height) and math.isfinite(rate))
    return height, rate


def arrival_cue(packet):
    state = packet["state"]
    step = state["semantic_step"]
    contacts = state["ordered_contact_observations"]
    require([z["contact_site_id"] for z in contacts] ==
            [part + "_foot" for part in ("front_left", "front_right", "rear_left", "rear_right")])
    gap, rate = projection(packet["descriptor"], state)
    present = tuple(i for i, k in enumerate(contacts) if k["presence"])
    return present in ((0, 3), (0, 1, 3)) and step in range(60, 108) and 0. < gap <= .02 and rate < 0.


def walk_motor(cmd, role, tick, old, ledger):
    exchange = cmd["resolution_request"]
    p, response = exchange["provider_request"], exchange["provider_response"]
    res = cmd["resolution"]
    require(p["state"]["semantic_step"] == p["command"]["valid_through_step"] == tick
            and p["state"] == cmd["request"]["state"]
            and cmd["composition"]["host_mapping"]["canonical_to_host_velocity_sign"] == 1)
    profile = role["declaration"]["profile"]
    base = p["deterministic_baseline"]["ordered_commands"]
    limits = p["safety_envelope"]["ordered_actuator_limits"]
    fallback = res["fallback_reason"]
    require((response is None) == (role["index"] == 2) == (fallback == "provider_absent"))
    require(fallback in ("provider_absent", "safe_no_actuation", "none"))
    if res["safe_no_actuation"]:
        ledger["safe"].add(5*tick + 1)
    ledger["fallback"][fallback] += 1
    active = "cue" in profile and arrival_cue(p)
    next_values = []
    for i, (control, limit, output, ratio, before, word) in enumerate(zip(
        base, limits, res["ordered_commands"], profile["ordered_coefficients"], old,
        cmd["native_targets"], strict=True
    )):
        require(limit["actuator_id"] == output["actuator_id"] == control["actuator_id"]
                and limit["maximum_absolute_correction_rad_s"] == .25
                and limit["maximum_slew_per_step_rad_s"] == .02
                and limit["previous_applied_correction_rad_s"] == before and output["valid_through_step"] == tick)
        value = control["combined_canonical_target_velocity_rad_s"]
        maximum = control["maximum_target_speed_rad_s"]
        proposal = ratio * value
        if i == 7 and role["index"] >= 3 and tick < 60:
            proposal = -.25
        if i == 6 and active:
            ordinary = min(before+.02, max(before-.02, max(-.25, min(.25, proposal))))
            plain = max(-maximum, min(maximum, value + ordinary))
            proposal = -.25 if role["index"] == 5 else .25
        if response is not None:
            item = response["ordered_corrections"][i]
            require(item["actuator_id"] == output["actuator_id"]
                    and item["canonical_velocity_delta_rad_s"] == proposal)
        applied = 0.
        if fallback == "none":
            bounded = max(-.25, min(.25, proposal))
            applied = min(before+.02, max(before-.02, bounded))
            require(output["proposed_correction_rad_s"] == proposal
                    and output["absolute_correction_clamped"] is (bounded != proposal)
                    and output["slew_clamped"] is (applied != bounded))
        final = 0. if res["safe_no_actuation"] else value + applied
        require(output["applied_correction_rad_s"] == applied and output["final_speed_clamped"] is (abs(final) > maximum)
                and word == output["final_canonical_target_velocity_rad_s"] == min(maximum, max(-maximum, final)))
        ledger["caps"] += int(output["final_speed_clamped"])
        ledger["slew"] += int(output["slew_clamped"])
        if i == 7 and tick < 60 and role["index"] >= 3:
            ledger["knee"] += int(fallback == "none" and (tick < 24 or applied == -.25))
        if i == 6 and active:
            ledger["hip"].append([tick, word, plain, applied])
            ledger["hip_caps"] += int(output["final_speed_clamped"])
            ledger["hip_slew"] += int(output["slew_clamped"])
            ledger["resolved"] &= fallback == "none"
        next_values.append(applied)
    return next_values


def seek_motor(cmd, role, tick, old, ledger, c, q):
    action = cmd["resolution"]
    base = c["compiled"]["morphology"]["morphology_spec"]
    name = role["index"]
    require(action["previous_canonical_velocities_rad_s"] == old)
    up = 1 - 2 * (q[4]**2 + q[5]**2)
    require(abs(action["observed_up_dot"] - up) < 2e-10)
    upright = (action["observed_up_dot"] >= .9 and q[2] >= .6*c["compiled"]["geometry"]["initial_torso_center_y_m"])
    if name and (upright or tick >= (104 if name == 4 else 72)):
        ledger.setdefault("withdraw", tick)
    released = "withdraw" in ledger
    if name in (1, 4):
        require(action["approach_side"] == ("pose_a" if role["sign"] > 0 else "pose_b")
                and action["approach_neutral"] is released)
    elif name:
        require(action["spread_release"] is released)
    braking = name == 0 or name == 3 and tick < 12 and not released
    if name == 3:
        require(action["brief_brake"] is braking)
        ledger["brake"] += int(braking)
    require(action["mode"] == ("zero_velocity_brake" if braking else "rock"))
    wanted = [0.] * 8
    if not braking and not released:
        if name in (1, 4):
            at = 2 if role["sign"] == 1 else 0
            wanted[at], wanted[at+4] = .9, -.9
        else:
            wanted[::2] = [.75, .75, -.75, -.75]
    for normalized, joint, motor, prior, current, order, actual in zip(
        wanted, base["joints"], base["actuators"], old, q[7:], action["ordered_commands"], cmd["native_targets"],
        strict=True
    ):
        lo, hi = joint["lower_limit_rad"], joint["upper_limit_rad"]
        position = normalized * (-lo if normalized < 0 else hi)
        proposed = 0. if braking else (position - current) * 6.
        bound = min(2.5, motor["maximum_target_speed_rad_s"])
        slew = max(prior - .1, min(prior + .1, min(bound, max(-bound, proposed))))
        value = min(max(0., (hi-current)/(1/120)), max(min(0., (lo-current)/(1/120)), slew))
        require(order["target_position_rad"] == position and order["proposed_velocity_rad_s"] == proposed
                and actual == value == order["canonical_velocity_rad_s"])
    return cmd["native_targets"]


def support(r):
    """Decode each signed contact and verify the local constraint-force assignment."""
    contributions = [[[] for _ in range(3)] for _ in range(10)]
    seen = set()
    mask = 0
    for i, (p, a, measured) in enumerate(zip(r["contacts"], r["reactions"], r["world_wrench_on_geom1"], strict=True)):
        require(p["world"] == 0 and i == p["native_index"] == a["index"])
        g, h = p["geom"]
        require(min(g, h) == 0 and 1 <= g+h <= 9)
        seen.add(g+h)
        if g+h in (3, 5, 7, 9):
            mask |= 1 << ((g+h-3)//2)
        wrench, addr, size = a["wrench"], a["address"], a["dim"]
        require(len(wrench) == 6 and size in (1, 3, 4, 6) and not any(wrench[size:]))
        require(wrench[:size] == r["constraint"][addr:addr+size] if addr >= 0 else not any(wrench))
        for k in range(6):
            z = p["frame"][k%3::3]
            sample = math.fsum(z[j] * wrench[(k//3)*3 + j] for j in range(3))
            require(sample == measured[k])
            if k < 3:
                contributions[g+h][k].append(sample if h else -sample)
    applied = [list(map(math.fsum, axes)) for axes in contributions]
    net = [math.fsum(v) for v in zip(*applied, strict=True)]
    require(all(math.isclose(f, other, rel_tol=1e-9, abs_tol=1e-9)
                for f, other in zip(net, r["qfrc_constraint"][:3], strict=True)))
    positive = math.fsum(max(0., force[2]) for force in applied)
    return mask, [applied[g][2] for g in (3, 5, 7, 9)], positive, net, seen


def transfer(samples, miss):
    require(len(samples) == 241)
    signs = {s: sum((1 << k) for k, value in enumerate(point[1]) if value > 0)
             for s, point in enumerate(samples, 300)}
    touch = {s: point[0] for s, point in enumerate(samples, 300)}

    def timeline(flags):
        active = [s for s in range(301, 541) if flags[s] & 13 == 13]
        lost = next((s for s in range(301, 541) if flags[s] & 9 != 9), None)
        initial = min(active, default=None)
        run = 0
        for s in active:
            if s != initial + run:
                break
            run += 1
        return active, initial, run, lost

    contacts, foot, foot_run, broken = timeline(touch)
    loads, on, load_run, release = timeline(signs)
    rear = math.fsum(samples[i-300][1][2] for i in loads)
    all_load = math.fsum(samples[i-300][2] for i in loads)
    same = on is not None and foot == on
    clean = same and signs[300] & 9 == 9 and not touch[300] & 4 and (not release or on < release)
    return dict(mask_at_300=touch[300], load_at_300=signs[300], first_contact=foot, first_load=on,
                contact_loss=broken, load_loss=release,
                at_contact_n=samples[foot-300][1] if foot else None, at_load_n=samples[on-300][1] if on else None,
                contact_run=foot_run, load_run=load_run, contact_solves=len(contacts), load_solves=len(loads),
                simultaneous=same, clean=bool(clean and (not miss or on < miss["step"])), rear_ns=rear/600,
                upward_ns=all_load/600, share=rear/all_load if loads else None,
                external_ns=[math.fsum(item[3][axis] for item in samples[1:]) / 600 for axis in range(3)])


def residual(info, source, forces):
    accum = [[] for _ in range(14)]
    for i, (start, length) in enumerate(zip(info["offsets"], info["rows"], strict=True)):
        for k in range(start, start + length):
            j = info["columns"][k]
            m = source["mass"][k]
            accum[i].append(m * source["acceleration"][j])
            if j != i:
                accum[j].append(m * source["acceleration"][i])
    values = [abs(math.fsum(row + [-source["smooth"][i], -forces[i]])) for i, row in enumerate(accum)]
    require(values == list(map(abs, source["residual"])))
    return max(values)
