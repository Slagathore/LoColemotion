"""Read the complete four-cell turn groups and grade delivery before mechanism or standing."""

import itertools
import json
import math
import struct

from creature_batch import require

PAIRS = tuple(itertools.combinations(range(4), 2))
NAMES = ("turn_extension", "fixed_extension_66", "spread_then_extend", "brief_brake_then_spread")
GROUPS = ("prepared_inward", "prepared_outward")


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(values):
    require(all(type(x) in (int, float) and math.isfinite(x) for x in values), "Nonfinite channel")
    return struct.pack(f"<{len(values)}d", *values)


def firsts(edges, frames, step):
    """Physical time is one-based. Same-step incoming state precedes the solver input."""
    require(len(frames) == 4 and type(step) is int and step >= 1, "Turn frame denominator")
    for a, b in PAIRS:
        event = edges[f"{a}:{b}"]["first"]
        left, right = frames[a], frames[b]
        require(left.keys() == right.keys(), "Different channel set")
        for name, v in left.items():
            if name in event and (name not in ("target", "ctrl") or name + "_signed_zero" in event):
                continue
            w = right[name]
            if name in ("target", "ctrl"):
                if v != w:
                    event.setdefault(name, step)
                if any(x == y == 0. and math.copysign(1., x) != math.copysign(1., y)
                       for x, y in zip(v, w, strict=True)):
                    event.setdefault(name + "_signed_zero", step)
            elif v != w:
                event[name] = step


def delivery(events, complete):
    """A signed zero alone never establishes delivery. Retain all earlier mismatches."""
    changed = events.get("ctrl")
    if changed is None:
        return not events
    if events.get("target") != changed or (changed - 1) % 5:
        return False
    if not (0 < changed <= complete) or min(events.values()) < changed:
        return False
    return all(events.get(key, complete + 1) > changed for key in ("incoming", "observed"))


def initial(body, arm, angle, toward):
    return dict(body=body, arm=arm, roll=angle, toward=toward, decisions=0, samples=0,
                brake=0, release=None, reason=None, active=False, positive_loads=0,
                window=0, first_gap=None, first_torso=None, gaps=0, torsos=0, first_crossing=None,
                violations=0, terminal=0, longest=0, failures={}, first_failure={}, first_final_failure=None)


def check_command(row, z, spec, history, previous, local):
    tick, arm = z["decisions"], z["arm"]
    op = row["resolution"]
    native = row["native_observation"]
    q = native["qpos"]
    state = row["request"]["state"]
    require(row["cell"] == local and row["outer_step"] == state["semantic_step"] == tick
            and row["binding"]["candidate_id"] == NAMES[arm]
            and len(q) == 15 and len(native["qvel"]) == 14
            and op["previous_canonical_velocities_rad_s"] == previous, "Turn command clock or history")
    orientation = state["base_pose_world"]["orientation_xyzw"]
    x, y, u, w = (orientation[k] for k in "xyzw")
    squared = math.fsum([x*x, y*y, u*u, w*w])
    require(abs(squared - 1.) <= 1e-10, "Invalid public rotation")
    dot = 1. - 2. * (x**2 + u**2) / squared
    require(abs(op["observed_up_dot"] - dot) < 1e-12 and abs(dot - (1 - 2*(q[4]**2 + q[5]**2))) < 2e-5,
            "Changed turn orientation")
    reason = None
    if z["release"] is not None:
        reason = "latched"
    elif op["observed_up_dot"] >= .9 and q[2] >= .6 * spec["height"]:
        reason = "upright"
    elif tick >= 72:
        reason = "deadline"
    elif arm == 1 and tick == 66:
        reason = "fixed"
    elif arm == 0 and 14 <= tick < 72 and history[-1] > history[-2] and dot <= history[-1]:
        reason = "turn"
    if arm < 2:
        require(op["turn"] == dict(tick=tick, prior=history[-2:], dot=dot, reason=reason),
                "Turn release differs from observation history")
    else:
        require("turn" not in op, "Reference changed")
    history.append(dot)
    require(op["spread_release"] is (reason is not None), "Bad neutral extension")
    if reason and z["release"] is None:
        z.update(release=tick, reason=reason)
    brake = arm != 2 and tick < 12 and reason is None
    require(op["mode"] == ("zero_velocity_brake" if brake else "rock")
            and (op["brief_brake"] is brake if arm != 2 else "brief_brake" not in op)
            and (op["phase"] == "extension") == bool(reason)
            and (op["phase"] == "initial_brake") == brake, "Unexpected spread handoff")
    z["brake"] += int(brake)
    pose = [0.] * 8 if brake or reason else [1.2, 0., 1.2, 0., -1.2, 0., -1.2, 0.]
    requested = row["native_targets"]
    for joint, point, actual, bound, last, speed, applied in zip(
        op["ordered_commands"], pose, q[7:], spec["bounds"], previous, spec["speeds"], requested, strict=True
    ):
        target = joint["target_position_rad"]
        lo, hi = bound
        proposal = 0. if brake else 6 * (target - actual)
        slewed = min(last + .1, max(last - .1, max(-speed, min(speed, proposal))))
        corrected = max(min(0., (lo - actual)/(1/120)), min(max(0., (hi - actual)/(1/120)), slewed))
        require(abs(point - target) <= 1e-12 and joint["proposed_velocity_rad_s"] == proposal
                and joint["canonical_velocity_rad_s"] == applied == corrected,
                "Changed ordered motor or joint guard")
    z["active"] |= any(requested)
    z["decisions"] += 1
    return dict(target=requested, observed=bits(q + native["qvel"]),
                command=bits([item["target_position_rad"] for item in op["ordered_commands"]]),
                proposal=bits([item["proposed_velocity_rad_s"] for item in op["ordered_commands"]]))


def measure(z, frame, loads, spec, target, total):
    step = z["samples"] + 1
    require(frame["step"] == loads["step"] == step and frame["time_s"] == loads["time_s"]
            and frame["cell"] == loads["cell"] == z["arm"] and frame["backend"] == "gpu"
            and loads["sampling_stage"] == "completed_step_before_next_prepare"
            and bits(frame["ctrl"]) == bits([f32(x) for x in target]), "Turn solver input or time")
    hits = set()
    ordered = []
    forces = []
    positive = False
    for touch, contact in zip(frame["contacts"], loads["contacts"], strict=True):
        g = touch["geom"]
        require(touch["world"] == frame["cell"] and touch["native_index"] == contact["native_index"]
                and len(g) == 2 and g.count(0) == 1, "Turn contact binding")
        hits.add(max(g))
        ordered.append((tuple(g), bits([touch["distance_m"], *touch["position_m"], *touch["frame"]])))
        force = contact["force_world"]
        positive |= (force[2] if g[0] == 0 else -force[2]) > 0
        forces.append(bits(force))
    z["positive_loads"] += int(positive)
    feet = hits & spec["feet"]
    q, v = frame["qpos"], frame["qvel"]
    no_crossing = all(lo <= angle <= hi for angle, (lo, hi) in zip(q[7:], spec["bounds"], strict=True))
    if not no_crossing:
        z["violations"] += 1
        z["first_crossing"] = z["first_crossing"] or step
    if 361 <= step <= 720:
        z["window"] += 1
        if not feet:
            z["first_gap"] = z["first_gap"] or step
            z["gaps"] += 1
        if 1 in hits:
            z["first_torso"] = z["first_torso"] or step
            z["torsos"] += 1
    success = dict(support=feet == spec["feet"], joint=no_crossing, torso=1 not in hits,
                   tilt=1 - 2*(q[4]**2 + q[5]**2) >= .95, height=q[2]/spec["height"] >= .75,
                   speed=math.sqrt(sum(x*x for x in v[3:6])) <= .5)
    for name, ok in success.items():
        if not ok:
            z["failures"][name] = z["failures"].get(name, 0) + 1
            z["first_failure"].setdefault(name, step)
            if step > total - 300 and z["first_final_failure"] is None:
                z["first_final_failure"] = step
    z["samples"] = step
    z["terminal"] = z["terminal"] + 1 if all(success.values()) else 0
    z["longest"] = max(z["longest"], z["terminal"])
    return dict(incoming=bits(frame["before_qpos"] + frame["before_qvel"]), ctrl=frame["ctrl"],
                state=bits(q + v), motor=bits(frame["actuator_force_nm"] + frame["joint_force_nm"]),
                contact=tuple(ordered), feet=sorted(feet), reaction=tuple(forces),
                constraint=bits(loads["generalized_constraint_force"]))


def check_initial(observation, angle, toward):
    speed = math.copysign(.25, -angle if toward else angle)
    hip = 2 if angle > 0 else 0
    pose = [0.] * 8
    pose[hip], pose[hip + 4] = f32(1.44), f32(-1.44)
    require(observation["qvel"] == [0.] * 3 + [speed] + [0.] * 10
            and observation["qpos"][3:] == [f32(math.cos(angle/2)), f32(math.sin(angle/2)), 0., 0.] + pose
            and observation["time_s"] == 0., "Unprepared or swapped turn start")


def read_group(path, ids, c, audit):
    route = c["loaded_role"] == "route"
    group = ids[0] // 4
    body = 1 if route else group // 2
    angle = -1.45 if group % 2 else 1.45
    toward = bool(group % 2) if route else c["loaded_role"] == GROUPS[0]
    horizon = 74 if route else 1440
    n = 5 * horizon
    edges = {f"{a}:{b}": dict(first={}) for a, b in PAIRS}
    records, previous, memories, specs = [], [], [], []
    for k, i in enumerate(ids):
        meta = c["righting_metadata"][i]
        require(meta["candidate_index"] == k and meta["candidate_id"] == NAMES[k]
                and meta["condition_index"] == 0 and meta["start_index"] == group % 2
                and meta["body_index"] == group // 2 and c["initial_roll_angles_rad"][i] == angle,
                "Prepared group slot or sign")
        creature = json.loads((path / f"cell_{k}" / "creature.json").read_bytes())
        model = creature["compiled"]["morphology"]["morphology_spec"]
        feet = {creature["spec"]["geom_names"].index(s["body_id"] + "_geom") for s in model["contact_sites"]}
        require(len(feet) == 4 and 1 not in feet, "Prepared distal contact sites")
        specs.append(dict(bounds=[(j["lower_limit_rad"], j["upper_limit_rad"]) for j in model["joints"]],
                          speeds=[min(2.5, a["maximum_target_speed_rad_s"]) for a in model["actuators"]],
                          feet=feet, height=creature["compiled"]["geometry"]["initial_torso_center_y_m"]))
        previous.append([0.] * 8)
        memories.append([])
        records.append(initial(body, k, angle, toward))
    require(specs.count(specs[0]) == 4, "Different body or motor definition")
    with (path / "controller.jsonl").open("rb") as controls, (path / "trace.jsonl").open("rb") as states, (
        path / "reactions.jsonl"
    ).open("rb") as forces:
        for t in range(horizon):
            commands = []
            for k, i in enumerate(ids):
                op = json.loads(next(controls))
                require(op["binding"]["cell_id"] == c["cells"][i]["cell_id"], "Crossed turn cell")
                if not t:
                    check_initial(op["native_observation"], angle, toward)
                frame = check_command(op, records[k], specs[k], memories[k], previous[k], k)
                commands.append(frame)
                previous[k] = frame["target"]
            firsts(edges, commands, t * 5 + 1)
            for sub in range(1, 6):
                frames = [measure(r, json.loads(next(states)), json.loads(next(forces)), s, target, n)
                          for r, s, target in zip(records, specs, previous, strict=True)]
                firsts(edges, frames, t * 5 + sub)
        require(all(next(stream, None) is None for stream in (controls, states, forces)), "Extra turn sample")
    for row, i in zip(records, ids, strict=True):
        metric = audit["metrics"][i]
        ep = audit["assessment"]["episodes"][i]
        row["eligible"] = row["terminal"] >= 300 and not row["violations"]
        row["failure_codes"] = ep["failure_codes"]
        require(row["samples"] == n and row["window"] == min(360, n - 360)
                and row["terminal"] == metric["terminal_upright_dwell_steps"]
                and row["longest"] == metric["longest_upright_dwell_steps"]
                and row["violations"] == metric["joint_limit_violation_steps"]
                and row["release"] is not None and 0 <= row["release"] <= 72
                and row["eligible"] is ep["eligible"] and ep["cell_id"] == c["cells"][i]["cell_id"],
                "Disputed prepared result")
    for edge in edges.values():
        edge["delivered"] = delivery(edge["first"], n)
    return dict(cells=records, edges=edges)


def panel(folder, c, audit):
    role = c["loaded_role"]
    count = 8 if role == "route" else 24
    require(role in ("route", *GROUPS) and c["outer_steps"] == (74 if count == 8 else 1440)
            and len(c["cells"]) == len(c["righting_metadata"]) == len(audit["metrics"]) == count
            and [g["cell_indices"] for g in audit["batches"]] == [list(range(i, i+4)) for i in range(0, count, 4)]
            and len(audit["assessment"]["episodes"]) == count, "Missing prepared group")
    output = []
    for b, g in enumerate(audit["batches"]):
        require(g["batch_id"] == f"batch_{b:03d}", "Prepared batch order")
        output.append(read_group(folder / "native" / g["batch_id"], g["cell_indices"], c, audit))
    return output


def checked(groups):
    require(set(groups) == set(GROUPS) and all(len(p) == 6 for p in groups.values()), "Two prepared rates")
    out = []
    for i in range(6):
        for role in GROUPS:
            packet = groups[role][i]
            cells = packet["cells"]
            require(len(cells) == 4 and set(packet["edges"]) == {f"{a}:{b}" for a, b in PAIRS},
                    "Missing turn contrast")
            for k, z in enumerate(cells):
                require((z["body"], z["arm"], z["roll"], z["toward"]) ==
                        (i // 2, k, -1.45 if i % 2 else 1.45, role == GROUPS[0])
                        and z["samples"] == 7200 and z["decisions"] == 1440 and z["window"] == 360
                        and 0 <= z["terminal"] <= z["longest"] <= 7200 and 0 <= z["violations"] <= 7200
                        and z["eligible"] is (z["terminal"] >= 300 and not z["violations"])
                        and 0 <= z["release"] <= 72 and z["brake"] == (0 if k == 2 else min(z["release"], 12))
                        and all(0 <= z[count] <= 360 and ((z[count] > 0) == (z[first] is not None))
                                and (z[first] is None or 361 <= z[first] <= 720)
                                for count, first in (("gaps", "first_gap"), ("torsos", "first_torso"))),
                        "Turn score denominator, contact interval or eligibility")
            for e in packet["edges"].values():
                require(set(e["first"]) <= {"incoming", "observed", "target", "ctrl", "target_signed_zero",
                                           "ctrl_signed_zero", "command", "proposal", "state", "motor",
                                           "contact", "feet", "reaction", "constraint"}
                        and all(type(x) is int and 1 <= x <= 7200 for x in e["first"].values())
                        and e["delivered"] is delivery(e["first"], 7200), "Inconsistent delivery claim")
            out.append(packet)
    return out


def compare(data, changes, ref):
    """Starts are sorted by body, sign and then rate. Keep complete-body and individual losses."""
    key = f"{min(changes, ref)}:{max(changes, ref)}"
    a = [p["cells"][changes] for p in data]
    b = [p["cells"][ref] for p in data]
    differences = [p["edges"][key] for p in data]
    qualified = []
    for x, y, edge in zip(a, b, differences, strict=True):
        prefix = all(v["arm"] == 2 or v["brake"] == 12 for v in (x, y))
        departed = "ctrl" in edge["first"]
        qualified.append(prefix and edge["delivered"] and (departed or
                         (x["release"] == y["release"] and x["eligible"] == y["eligible"])))
    loss = [i for i in range(12) if b[i]["eligible"] and not a[i]["eligible"]]
    gained = [i for i in range(12) if a[i]["eligible"] and not b[i]["eligible"]]
    whole = lambda rows: [all(v["eligible"] for v in rows[i:i+4]) for i in range(0, 12, 4)]
    delta = [int(v) - int(w) for v, w in zip(whole(a), whole(b), strict=True)]
    crossings = [i for i, z in enumerate(a) if z["violations"]]
    priority = all(qualified) and delta.count(1) >= 2 and -1 not in delta and not loss and not crossings
    return dict(arm=changes, reference=ref, delivered=qualified, losses=loss, gains=gained,
                crossings=crossings, body_changes=delta, terminal_lead=priority)


def rescue(data, arm, comparison):
    expected = (5, 7)
    earlier, loss, saved, protected = [], [], [], []
    for i, packet in enumerate(data):
        candidate, brake = packet["cells"][arm], packet["cells"][3]
        if i not in expected:
            protected.append(brake["eligible"] and candidate["eligible"])
            continue
        loss.append(not brake["eligible"] and brake["gaps"] > 0)
        moment = packet["edges"][f"{arm}:3"]["first"].get("ctrl")
        earlier.append(candidate["reason"] == ("turn" if arm == 0 else "fixed")
                       and candidate["release"] < brake["release"] and moment is not None
                       and candidate["release"]*5 < moment <= brake["release"]*5)
        saved.append(candidate["eligible"] and candidate["gaps"] == candidate["torsos"] == 0)
    veto = not all(comparison["delivered"]) or bool(comparison["crossings"])
    return dict(premise=loss, earlier=earlier, saved=saved, preserved=protected, veto=veto,
                supported=not veto and all(loss + earlier + saved + protected))


def grade(groups):
    data = checked(groups)
    records = {f"{a}:{b}": compare(data, a, b) for a, b in ((0, 3), (0, 1), (0, 2), (1, 3), (1, 2), (3, 2))}
    event, fixed = (rescue(data, k, records[f"{k}:3"]) for k in (0, 1))
    clocks = [p["cells"][0]["release"] != p["cells"][1]["release"] for p in data]
    distinct = ["ctrl" in p["edges"]["0:1"]["first"] for p in data]
    attribution = (records["0:1"]["terminal_lead"] and event["supported"]
                   and any(clocks[i] and distinct[i] for i in records["0:1"]["gains"]))
    return dict(records=records, event=event, fixed=fixed, distinct_release=clocks, distinct_target=distinct,
                event_over_fixed=attribution, eligible=[sum(p["cells"][k]["eligible"] for p in data) for k in range(4)],
                terminal_lead=all(records[f"0:{k}"]["terminal_lead"] for k in (1, 2, 3)),
                worlds=48, starts_per_arm=12, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False)
