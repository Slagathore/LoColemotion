"""Reconstruct CPU transfers directly from the motor, contact and solver journals."""

import math
import struct

from check_creature_point_history import require
from check_creature_end_pitch import placements, check_reset
from check_creature_tuck_motion import independent_motor, policy, first_impact
from check_creature_pitch_landing import Replay, decode, grade_case


PROGRAMS = (None, 141, 135, 222, 1072, 1000, 1144)


def roles(route):
    require(type(route) is bool)
    tag = "route" if route else "main"
    layout = [(4, False), (7, False)] if route else [
        (4, False), (5, False), (6, False), (7, False), (7, True), (6, True), (5, True), (4, True)]
    cases = placements()
    items = []
    for pose, repeated in layout:
        bank = list(range(7, 14) if repeated else range(7))
        if pose in ((4, 6) if repeated else (5, 7)):
            bank.reverse()
        if route:
            bank.append(7)
        case = cases[pose]
        for k in bank:
            index = k % 7
            code = PROGRAMS[index]
            op = decode(code, case["limb"])[0] if index >= 4 else code
            profile = policy(case, op)
            if index >= 4:
                profile = dict(profile, id="land_%d_%d" % (pose, code))
            cell = dict(descriptor=case["declaration"]["descriptor"], motor_effectiveness=[1]*8,
                        profile=profile, pose=pose, code=code, role=tag, slot=k,
                        cell_id="cpu_landing_%s_%d_%02d" % (tag, pose, k))
            items.append(dict(body=case["body"], trial="landing", index=index, limb=case["limb"],
                              tilt=case["tilt"], sign=case["sign"], decisions=264, repeat=k >= 7,
                              binding=case["binding"], arm=str(code) if index else "brake",
                              code=code, pose=pose, declaration=cell))
    return items


def placed(c, role, q, v):
    setup = placements()[role["pose"]]
    require(setup["binding"] == role["binding"] == c["binding"] and setup["body"] == role["body"]
            and setup["tilt"] == role["tilt"] and setup["limb"] == role["limb"])
    evidence = check_reset(c, setup, q, v)
    require(evidence["geometry"] == (1 if role["pose"] < 6 else 8)
            and abs(evidence["clearance"] - .005) <= 1e-12)


def groups(route, rows):
    for p in ((4, 7) if route else range(4, 8)):
        active = [r for r in rows if r["pose"] == p]
        active.sort(key=lambda s: (s["repeat"], s["index"]))
        require([s["code"] for s in active] == list(PROGRAMS) + ([None] if route else list(PROGRAMS)))
        yield [p], [s["declaration"]["cell_id"] for s in active]


def motor(cmd, native, role, tick, old, m, c, q, *, replay=Replay):
    if not tick:
        case = placements()[role["pose"]]
        level = 1. - 2.*(q[4]**2 + q[5]**2)
        m["study"] = dict(setup=case, change=replay(case, role["code"]) if role["index"] >= 4 else None,
                          initial=level, acted=[], passive=[], guards=0, upright=[], ups=[], entry=None,
                          first_distal=None, load=[], closest=None, out=[])
    d = m["study"]
    res = cmd["resolution"]
    if d["change"] is None:
        require("landing" not in res)
        controller = policy(d["setup"], role["code"])
    else:
        controller = d["change"].changed(dict(cmd, native_observation=native), q, tick, old, c)
    targets, guards = independent_motor(cmd, q, controller, tick, old, c)
    d["guards"] += guards
    if res["safe_no_actuation"]:
        d["passive"].append(tick)
    if res["phase"] == "upright_stance":
        d["upright"].append(tick)
    if any(struct.unpack("<8f", struct.pack("<8f", *targets))):
        require(role["code"] is not None)
        d["acted"].append(tick)
    return targets


class NativeFrame:
    """Independent local -Y hinge transforms in the MuJoCo coordinate frame."""

    def __init__(self, creature):
        import numpy as np

        model = creature["compiled"]["morphology"]["morphology_spec"]
        native = lambda v: np.array([v["x"], -v["z"], v["y"]])
        members = model["bodies"]
        names = [v["body_id"] for v in members]
        require(len(members) == len(set(names)) == 9 and len(model["joints"]) == 8)
        self.mass = np.array([v["mass_kg"] for v in members])
        self.center = [native(v["center_of_mass_local_m"]) for v in members]
        self.parts = []
        for child, item in enumerate(model["joints"], 1):
            parent = names.index(item["parent_body_id"])
            require(parent < child and names[child] == item["child_body_id"]
                    and native(item["axis_parent_unit"]).tolist() == [0., -1., 0.]
                    and item["joint_id"] == creature["spec"]["ordered_joints"][child-1])
            self.parts.append((parent, native(item["anchor_parent_m"]), native(item["anchor_child_m"])))

    def check(self, sample, observation):
        import numpy as np

        pose = sample["before_qpos"]
        # Check the existing squared-norm limit in the same axis order to avoid
        # a rounding difference exactly at the boundary. Build the native rotation below.
        xyzw = np.asarray([pose[4], pose[6], -pose[5], pose[3]], dtype=float)
        require(abs(float(xyzw @ xyzw)-1.) <= 1e-10)
        w, x, y, z = np.asarray(pose[3:7]) / np.linalg.norm(xyzw)
        root = np.array([[1.-2.*(y*y+z*z), 2.*(x*y-w*z), 2.*(x*z+w*y)],
                         [2.*(x*y+w*z), 1.-2.*(x*x+z*z), 2.*(y*z-w*x)],
                         [2.*(x*z-w*y), 2.*(y*z+w*x), 1.-2.*(x*x+y*y)]])
        pos, rotations = [np.array(pose[:3])], [root]
        anchors, axes = [], []
        for angle, (base, pin, offset) in zip(pose[7:], self.parts, strict=True):
            parent = rotations[base]
            anchor = pos[base] + parent @ pin
            sn, cs = math.sin(angle), math.cos(angle)
            rotation = parent @ [[cs, 0., -sn], [0., 1., 0.], [sn, 0., cs]]
            rotations.append(rotation)
            pos.append(anchor - rotation @ offset)
            anchors.append(anchor)
            axes.append(-parent[:, 1])
        centers = [p + r @ o for p, r, o in zip(pos, rotations, self.center, strict=True)]
        com = self.mass @ np.array(centers) / math.fsum(self.mass)

        def match(left, right):
            require(np.shape(left) == np.shape(right) and np.max(np.abs(np.subtract(left, right))) <= 1e-11)

        match(com, sample["center_of_mass"])
        if observation is not None:
            match(pose, observation["qpos"])
            match(sample["before_qvel"], observation["qvel"])
            match(com, observation["subtree_com"][1])
            match(pos, observation["xpos"][1:])
            match(centers, observation["xipos"][1:])
            match(np.reshape(rotations, (9, 9)), observation["xmat"][1:])
            match(anchors, observation["xanchor"][1:])
            match(axes, observation["xaxis"][1:])


def verify_integrated(sample, spec, structure):
    """Rebuild the dense solve and quaternion independently at all boundaries."""
    import numpy as np

    source = sample["solver"]
    sizes, columns, starts = (structure[k] for k in ("rows", "columns", "offsets"))
    require(len(starts) == len(sizes) == 14 and len(columns) == len(source["mass"]))
    mass = np.zeros((14, 14))
    cursor = 0
    for i, (start, n) in enumerate(zip(starts, sizes, strict=True)):
        indices = columns[start:start+n]
        require(start == cursor and n > 0 and len(indices) == n and indices == sorted(set(indices))
                and indices[0] >= 0 and indices[-1] == i)
        cursor += n
        mass[i, indices] = mass[indices, i] = source["mass"][start:cursor]
    require(cursor == len(columns))
    efforts = sample["actuator_force_nm"]
    require(len(efforts) == 8)
    for j, (bounds, value, strength) in enumerate(zip(spec["force_ranges"], efforts, spec["velocity_gains"], strict=True)):
        if value != bounds[0] and value != bounds[1]:
            require(bounds[0] < value < bounds[1])
            mass[6+j, 6+j] += strength/600.
    rhs = np.add(source["smooth"], sample["qfrc_constraint"])
    dt = 1./600.
    before = np.asarray(sample["before_qvel"])
    actual = np.asarray(sample["qvel"])
    require(rhs.shape == actual.shape == before.shape == (14,))
    predicted = before + dt*np.linalg.solve(mass, rhs)
    require(np.max(np.abs(predicted-actual)) <= 1e-10
            and np.max(np.abs(mass @ ((actual-before)/dt)-rhs)) <= 1e-8)
    begin, end = sample["before_qpos"], sample["qpos"]
    require(len(begin) == len(end) == 15)
    require(np.max(np.abs(np.subtract(end[:3]+end[7:], begin[:3]+begin[7:]) -
                          dt*np.concatenate((actual[:3], actual[6:])))) <= 1e-12)
    scalar, axis = begin[3], np.asarray(begin[4:7])
    rotation = actual[3:6]*(dt*.5)
    radius = float(np.linalg.norm(rotation))
    delta = rotation*(math.sin(radius)/radius) if radius else rotation
    angle = math.cos(radius)
    imaginary = axis*angle + scalar*delta + np.cross(axis, delta)
    q = np.array([scalar*angle - axis @ delta, *imaginary])
    norm = float(np.linalg.norm(q))
    require(abs(norm-1.) <= 1e-10 and np.max(np.abs(q/norm - end[3:7])) <= 1e-12)


def trace(sample, body, m):
    d = m["study"]
    step = sample["step"]
    require(step == len(d["ups"])+1 and step <= 1320)
    # Read the vertical component directly from each constraint address.
    contributions, points, forces = {}, [], []
    for pair, receipt in zip(sample["contacts"], sample["reactions"], strict=True):
        addr, size = receipt["address"], receipt["dim"]
        local = sample["constraint"][addr:addr+size] if addr >= 0 else []
        f = math.fsum(v*axis for v, axis in zip((local+[0.]*3)[:3], pair["frame"][2::3], strict=True))
        if not pair["geom"][1]:
            f = -f
        contributions.setdefault(sum(pair["geom"]), []).append(f)
        if f > 0.:
            points.append(pair["position_m"])
            forces.append(f)
    loaded = sorted(k for k in contributions if math.fsum(contributions[k]) > 0.)
    evaluate(sample, body, m, loaded, points, forces)


def evaluate(sample, body, m, loaded, points, forces):
    d, step = m["study"], sample["step"]
    require(step == len(d["ups"])+1 and step <= 1320)
    if not d["load"] or d["load"][-1][1] != loaded:
        d["load"].append([step, loaded])
    if loaded and d["entry"] is None:
        d["entry"] = first_impact(d["setup"], body, step, sample, sample, loaded, points, forces)
    if d["first_distal"] is None and (3 if m["role"]["body"] == 19 else 9) in loaded:
        d["first_distal"] = step
    q = sample["qpos"]
    d["ups"].append(1. - 2.*(q[4]**2 + q[5]**2)-d["initial"])
    slots = []
    for i, joint in enumerate(body["compiled"]["morphology"]["morphology_spec"]["joints"]):
        value = q[i+7]
        clearance = min(value-joint["lower_limit_rad"], joint["upper_limit_rad"]-value)
        if clearance < 0.:
            slots.append(i)
        event = (clearance, step, i, value)
        if not d["closest"] or d["closest"] > event:
            d["closest"] = event
    if slots:
        d["out"].append(dict(step=step, slots=slots, radians=[q[7+j] for j in slots]))


def finish(m):
    d, spec = m["study"], m["role"]
    values, first = d["ups"], d["entry"]
    require(len(values) == 1320 and len(d["out"]) == m["cross"])
    target = [1] if spec["pose"] in (4, 5) else [8]
    valid = bool(first and first["bodies"] == target and first["error_m"] <= 5e-5
                 and first["signed_arm_m"] > 1e-8)
    change = d["change"].summary() if d["change"] is not None else None
    switched = change is not None and not change["delivered"]

    def interval(left, right):
        tests = [("initial_load", not valid or first["step"] > right),
                 ("joint", any(e["step"] <= right for e in d["out"])),
                 ("safe_no_actuation", any(t < right//5 for t in d["passive"])),
                 ("unchanged", spec["index"] != 0 and not any(t < right//5 for t in d["acted"])),
                 ("late_or_missing_switch", right == 1320 and switched)]
        vetoes = [k for k, fail in tests if fail]
        step = min(range(left, right + 1), key=lambda t: values[t-1])
        return dict(admissible=not vetoes, vetoes=vetoes, minimum=values[step-1],
                    minimum_step=step, final_gain=values[right-1])

    peak = max(range(240, 1321), key=lambda i: values[i-1])
    duration = dict(final_floor=min(values[-181:]), at_240=values[239], peak=values[peak-1],
                    peak_step=peak, closest=list(d["closest"]), stance_commands=len(d["upright"]),
                    first_stance=next(iter(d["upright"]), None))
    landing = dict(pose=spec["pose"], code=spec["code"], initial_up=d["initial"],
                   first=first, target_contact=valid, load_changes=d["load"], first_distal=d["first_distal"],
                   first_command_change=next(iter(d["acted"]), None), safe_commands=d["passive"],
                   joint_guard_applications=d["guards"], joint_limit_steps=m["cross"],
                   first_joint_veto=next(iter(d["out"]), None), prefix=interval(120, 240),
                   duration=duration, landing=change, **interval(240, 1320))
    return dict(profile_id=spec["declaration"]["profile"]["id"], landing=landing,
                eligible=landing["admissible"], failure_codes=landing["vetoes"])


def attribution(row, bank, col):
    proposal = row["landing"]
    if proposal is None or not proposal["delivered"]:
        return False
    original = {1072: 2, 1000: 1, 1144: 3}[row["code"]] + (col//7)*7
    first = bank["edges"]["%d:%d" % (original, col)]["first"]
    at = first.get("numeric")
    if at is None or divmod(at-1, 5) != (proposal["first"]["command"], 0):
        return False
    word = first.get("control")
    if type(word) is not int or word != first.get("request") or word not in range(1, at+1, 5):
        return False
    if word < at and first.get("signed_zero") != word:
        return False
    for key, t in first.items():
        if key in ("warm", "prepared", "observation") and t <= at:
            return False
        if key not in ("warm", "prepared", "observation", "command", "signed_zero",
                        "other6", "other7", "control", "request") and t < at:
            return False
    return True


def pilot_result(samples, banks, pairs):
    verified = []
    require(len(banks) == 2 and len(samples) == 16 and len(pairs) == 2)
    echoes = 0
    for k, group in enumerate(banks):
        expected = [4, 7][k]
        names = group["ids"]
        require(group["case"] == [expected] and len(names) == 8)
        repeat = pairs[k]
        require(names[0] == repeat["left"] and names[-1] == repeat["right"])
        require(type(repeat["grade_equal"]) is bool and type(repeat["first"]) is dict
                and group["edges"]["0:7"]["first"] == repeat["first"])
        if not repeat["first"] and repeat["grade_equal"] is True:
            echoes += 1
        for col, (code, name) in enumerate(zip(PROGRAMS+(None,), names, strict=True)):
            entry = samples[name]
            data = entry["landing"]
            require(type(data["target_contact"]) is bool)
            require(data["code"] == code and data["pose"] == expected)
            count, arrival = entry["nonzero"], entry["first"].get("control")
            require(type(count) is int and 0 <= count <= 264)
            if count:
                require(type(arrival) is int and arrival in range(1, 1321, 5)
                        and (arrival-1)//5 <= 264-count)
            else:
                require(arrival is None)
            first = data["first_command_change"]
            require(first is None or type(first) is int and first in range(264))
            switch = data["landing"]
            effect = onset = recorded = latch = None
            if col in (4, 5, 6):
                require(switch is not None and switch["opening"] == {4: 135, 5: 141, 6: 222}[col])
                latch = switch["latch"]
                if switch["first"] is not None:
                    effect = switch["first"]["command"]
                onset = group["edges"][{4:"2:4", 5:"1:5", 6:"3:6"}[col]]["first"].get("numeric")
                recorded = attribution(data, group, col)
            else:
                require(switch is None)
            verified.append(dict(cell=name, pose=expected, slot=col, program=code, nonzero=count,
                                 first_command=first, first_control=arrival, on_target=data["target_contact"],
                                 latch=latch, effect=effect, first_difference=onset, matched=recorded))
    require({r["cell"] for r in verified} == set(samples))
    still = [r for r in verified if r["slot"] in (0, 7)]
    strokes = [r for r in verified if 0 < r["slot"] < 7]
    proposals = [r for r in strokes if r["slot"] >= 4]
    quiet = len([r for r in still if r["first_control"] is None and r["first_command"] is None])
    contact = len([r for r in still if r["on_target"] is True])
    moved = len([r for r in strokes if r["first_command"] in range(48)
                 and r["first_control"] in range(1, 241, 5)])
    changed = len([r for r in proposals if r["effect"] in range(48)])
    effects = len([r for r in proposals if r["matched"] is True])
    permit = quiet == contact == 4 and moved == 12 and changed == effects == 6 and echoes == 2
    return dict(route=True, complete=True, ready=permit, cells=len(samples), controls=len(samples)*264,
                steps=len(samples)*1320, active=len(strokes), brakes=len(still), variants=len(proposals),
                changed_active=moved, quiet_brakes=quiet, brakes_on_target=contact, delivered=changed,
                switched=effects, identical_pairs=echoes, cases_observed=verified, physical_acceptance_authority=False,
                automatic_adoption=False, training_data_authority=False, qualification_authority=False,
                release_authority=False)


def verdict(route, samples, banks, pairs):
    exact = [not p["first"] and p["grade_equal"] for p in pairs]
    if route:
        return pilot_result(samples, banks, pairs), None

    require(len(pairs) == 28 and len(banks) == 4 and len(samples) == 56)
    results, limits = [], []
    agreement = {p: [] for p in PROGRAMS[4:]}
    for bank in banks:
        pose, = bank["case"]
        ids = bank["ids"]
        panel = [dict(samples[k]["landing"], cell_id=k) for k in ids]
        brakes = [v for v in panel if v["code"] is None]
        reference = [v for v in panel if v["landing"] is None]
        initial = max(v["prefix"]["minimum"] for v in brakes)
        long = max(v["minimum"] for v in brakes)
        last = max(v["initial_up"] + v["duration"]["final_floor"] for v in reference)
        limits.append(dict(pose=pose, early_brake=initial, long_brake=long, last_control=last,
                           admissible=len([v for v in reference if v["admissible"]])))
        checks = [same for p, same in zip(pairs, exact, strict=True) if p["right"] in ids]
        require(len(checks) == 7 and len(reference) == 8 and len(brakes) == 2)
        for code in PROGRAMS[4:]:
            two = []
            for pos, row in enumerate(panel):
                if row["code"] == code:
                    grade = grade_case(row, pose, last, initial, long)
                    grade.update(identified=attribution(row, bank, pos))
                    two.append(grade)
            require(len(two) == 2)
            both = two[0]["finish"] and two[1]["finish"]
            hit = all(checks) and both and all(item["identified"] for item in two)
            results.append(dict(pose=pose, code=code, copies=two, repeat_agreement=all(checks),
                                both_finish=both, attributed=hit))
            agreement[code].append(hit)
    return None, dict(cases=results, controls=limits, copies_agree=all(exact), unchanged=32, variants=24,
                      finishes=sum(item["finish"] for pair in results for item in pair["copies"]),
                      both_finish=sum(all(item["finish"] for item in pair["copies"]) for pair in results),
                      attributed=sum(sum(v) for v in agreement.values()),
                      repeated_programs=[k for k, v in agreement.items() if v == [True]*4],
                      physical_acceptance_authority=False, automatic_adoption=False,
                      training_data_authority=False, qualification_authority=False, release_authority=False)
