"""Read the original prepared-drop journals without using the acquisition session."""

import hashlib
import json
import math

from check_creature_pitch_landing import Replay
from check_creature_rapier_landing_inputs import pack, scalar
import creature_cpu_landing_readback as evaluator
from creature_feedback_replay import identity, read_names


def sha(data):
    return hashlib.sha256(data).hexdigest()


def f32(x):
    return scalar(pack(x))


def finite(vector, n):
    assert type(vector) is list and len(vector) == n
    assert all(type(x) is float and math.isfinite(x) and x == f32(x) for x in vector)


def unit(body):
    a, b, c, d = body["xyzw"]
    size = math.sqrt(a*a+b*b+c*c+d*d)
    assert 1.-1e-5 <= size <= 1.+1e-5
    return a/size, b/size, c/size, d/size


def axes(body):
    x, y, z, w = unit(body)
    return [(1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
            (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
            (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y))]


def project(body, offset):
    return [x+sum(v*offset[k] for v, k in zip(row, "xyz")) for x, row in zip(body["p"], axes(body))]


def reset(p, row):
    parts = row["bodies"]
    tree = p["morphology"]["morphology_spec"]
    assert len(parts) == 9 and len(row["joints"]) == 8 and row["points"] == []
    q = p["reset"]["qpos"]
    x, y, z, w = unit(parts[0])
    assert math.dist(parts[0]["p"], [0., q[2], 0.]) < 1e-6
    error = math.dist([w, x, -z, y], q[3:7])
    if p["schema_version"] == "locolemotion_jolt_landing_input_v2":
        error = min(error, math.dist([-w, -x, z, -y], q[3:7]))
    assert error < 1e-6
    levels = []
    for i, (actor, spec) in enumerate(zip(parts, tree["bodies"], strict=True)):
        assert all(x == 0. for x in actor["omega"]+actor["v"])
        mat = axes(actor)
        if i:
            j = tree["joints"][i-1]
            parent = parts[i-1 if i%2 == 0 else 0]
            a = project(actor, j["anchor_child_m"])
            b = project(parent, j["anchor_parent_m"])
            assert math.dist(a, b) <= 1e-6
            angle, speed, gap = row["joints"][i-1]
            expected = q[i+6]
            assert abs(angle-expected) <= 2e-6 and speed == 0. and gap <= 1e-6
            sine, cosine = math.sin(expected), math.cos(expected)
            for before, after in zip(axes(parent), mat):
                a, b, c = before
                assert math.dist(after, [a*cosine+b*sine, b*cosine-a*sine, c]) < 3e-6
        shape = spec["collision"]
        if i == 0:
            r = sum(abs(val)*shape["size_m"][letter] for letter, val in zip("xyz", mat[1]))*.5
        else:
            r = shape["radius_m"]+.5*shape["length_m"]*abs(mat[1][1])
        levels.append(actor["p"][1]-r)
    lowest = 7 if p["assignment"]["pose"] >= 6 else 0
    assert sorted(levels)[1] > levels[lowest] == min(levels) and abs(min(levels)-.005) <= 1e-6
    return [round(v, 10) for v in levels]


def match_hinges(parts, layout, readings):
    # Reconstruct from both measured world poses; do not differentiate
    # the sequence of reported angles or assume the root is upright.
    norm2 = [math.fsum(x*x for x in b["xyzw"]) for b in parts]
    rotations = [axes(b) for b in parts]
    names = {b["body_id"]: i for i, b in enumerate(layout["bodies"])}
    assert len(names) == 9 and len(layout["joints"]) == len(readings) == 8

    def location(index, offset):
        return [math.fsum([v, *(c*f32(offset[k])*norm2[index] for k, c in zip("xyz", row))])
                for v, row in zip(parts[index]["p"], rotations[index])]

    for j, (position, rate, distance) in zip(layout["joints"], readings, strict=True):
        p, q = names[j["parent_body_id"]], names[j["child_body_id"]]
        before, after = parts[p], parts[q]
        # Rotate into the parent's frame. The projected quaternion
        # component is the sine of half of the engine's hinge reading.
        u, v = unit(before), unit(after)
        sign = -1. if math.fsum(x*y for x, y in zip(u, v)) < 0. else 1.
        sine = math.fsum((u[3]*v[2], -u[2]*v[3], -u[0]*v[1], u[1]*v[0]))
        assert -f32(math.pi) <= position <= f32(math.pi)
        assert math.isclose(math.sin(position*.5), sign*sine*math.sqrt(norm2[p]*norm2[q]),
                            rel_tol=0., abs_tol=1.25e-6)
        relative = [x-y for x, y in zip(after["omega"], before["omega"])]
        projected = math.fsum(c*axis[2] for c, axis in zip(relative, rotations[p]))*norm2[p]
        assert math.isclose(projected, rate, rel_tol=0., abs_tol=2e-6*max(1., math.dist(before["omega"], after["omega"])))
        left = location(p, j["anchor_parent_m"])
        right = location(q, j["anchor_child_m"])
        length = math.sqrt(math.fsum((l-r)**2 for l, r in zip(left, right)))
        assert math.isclose(length, distance, rel_tol=0., abs_tol=2e-6*max(1., max(map(abs, left+right))))


def read_sample(p, row, t, words):
    assert sorted(row) == ["bodies", "floor", "joints", "motors", "points", "step"] and identity(row["step"]) == identity(t)
    plane = row["floor"]
    assert p["floor"] == "fixed_halfspace_y0" and sorted(plane) == ["axis", "fixed", "kind", "origin"]
    assert plane["kind"] == "halfspace" and plane["fixed"] is True
    finite(plane["axis"], 3)
    finite(plane["origin"], 3)
    assert plane["axis"] == [0., 1., 0.] and plane["origin"] == [0.]*3
    assert len(row["bodies"]) == 9 and len(row["motors"]) == len(row["joints"]) == 8
    for actor in row["bodies"]:
        assert sorted(actor) == ["omega", "p", "v", "xyzw"]
        for part, vals in actor.items():
            finite(vals, 4 if part == "xyzw" else 3)
        unit(actor)
    for i, joint in enumerate(row["joints"]):
        finite(joint, 3)
        assert joint[-1] >= 0.
        name = p["morphology"]["ordered_actuator_ids"][i]
        f = p["reset"]["force"][i][1]
        cap = pack(scalar(f)*f32(1./600.)/16.)
        m = row["motors"][i]
        impulse = m["impulse"]
        finite([impulse], 1)
        assert abs(impulse) <= scalar(cap) and (t > 0 or impulse == 0.)
        expected = dict(id=name, force=f, target=words[i], damping=pack(10), stiffness=pack(0),
                        small_cap=cap, impulse=impulse)
        assert identity(m) == identity(expected)
    match_hinges(row["bodies"], p["morphology"]["morphology_spec"], row["joints"])
    base = row["bodies"][0]
    a, b, c, d = unit(base)
    x, y, z = base["p"]
    return [x, -z, y, d, a, -c, b] + [v[0] for v in row["joints"]]


def support(row, model, prior):
    owners, loc, scale, groups = [], [], [], {}
    for v in row["points"]:
        assert sorted(v) == sorted("ground local gap normal body body_first point manifold solver "
                                   "last impulse enabled count".split())
        i, m, j, n = v["body"], v["manifold"], v["point"], v["count"]
        assert all(type(x) is int and 0 <= x for x in (i, m, j, n)) and i in range(1, 10)
        assert type(v["body_first"]) is bool and type(v["enabled"]) is bool
        assert not n or v["enabled"]
        assert prior["step"] == row["step"]-1
        for field in ("local", "ground", "normal"):
            finite(v[field], 3)
        finite([v["gap"], v["last"], v["impulse"]], 3)
        assert min(v["impulse"], v["last"]) >= 0.
        groups.setdefault((i, m), []).append(v)
        match = v["solver"]
        if match is None:
            continue
        assert set(match) == set("slot id incoming mu restitution dist mid".split())
        assert type(match["slot"]) is type(match["id"]) is int and match["id"] == j < 256
        finite([match[k] for k in ["mu", "restitution", "incoming", "dist"]], 4)
        assert match["dist"] == v["gap"] and match["mu"] == f32(.95) and match["restitution"] == 0.
        assert 0. <= match["incoming"] <= v["impulse"] and v["impulse"] >= v["last"]
        finite(match["mid"], 3)
        x, y, z = v["ground"]
        plane = (x, y, z)
        assert -10. < x < 10. and -10. < z < 10.
        moving = project(prior["bodies"][i-1], dict(zip("xyz", v["local"], strict=True)))
        for a, b, observed in zip(plane, moving, match["mid"], strict=True):
            assert abs(a+b-2*observed) <= 4e-6*max(1., abs(a), abs(b), abs(observed))
        assert abs(plane[1]) <= .00001 and max(abs(a-b) for a,b in zip(v["normal"], [0.,1.,0.])) <= .00001
        recent = v["impulse"]-match["incoming"]
        if recent:
            owners.append(i)
            loc.append([x, -z, plane[1]])
            scale.append(recent*v["normal"][1])
    for series in groups.values():
        assert [v["point"] for v in series] == list(range(len(series)))
        for field in ("normal", "count", "enabled", "body_first"):
            assert all(v[field] == series[0][field] for v in series)
        slots = sorted(v["solver"]["slot"] for v in series if v["solver"] is not None)
        assert slots == list(range(series[0]["count"])) and len(slots) <= len(series)
    # Only the transverse center enters the horizontal signed moment.
    solids = model["bodies"]
    assert all(not any(s["center_of_mass_local_m"].values()) for s in solids)
    weights = [s["mass_kg"] for s in solids]
    center = math.fsum(-b["p"][2]*m for b, m in zip(prior["bodies"], weights, strict=True))/math.fsum(weights)
    return sorted(set(owners)), loc, scale, center


class Independent(Replay):
    def changed(self, cmd, q, t, past, body):
        captured = cmd["request"]["state"]["base_pose_world"]["orientation_xyzw"]
        assert [captured[k] for k in "xyzw"] == [q[4], q[6], -q[5], q[3]]
        return self.from_pose(cmd, q, t, past, body, captured)


def verify_command(p, c, sample, q, k, old, entry, memory, ticket):
    event = json.loads(entry)
    assert identity(event) + b"\n" == entry and sorted(event) == ["command", "reply"]
    cmd = event["command"]
    spec = p["assignment"]
    src = spec["declaration"]
    ordered = p["morphology"]["ordered_joint_ids"]
    base = dict(position_m=dict(x=q[0], y=q[2], z=-q[1]), orientation_xyzw=dict(w=q[3], x=q[4], y=q[6], z=-q[5]))
    inputs = dict(semantic_step=k, sample_time_s=k*(1./120.), base_pose_world=base,
                  ordered_joint_observations=[dict(joint_id=name, position_rad=v[0], velocity_rad_s=v[1])
                                              for name, v in zip(ordered, sample["joints"], strict=True)])
    assert identity(cmd["request"]) == identity(dict(state=inputs))
    assert cmd["kinematics"] is cmd["stability"] is None
    assert cmd["binding"] == dict(c["binding"], cell_id=src["cell_id"], candidate_id=src["profile"]["id"])
    res = cmd["resolution"]
    assert res["physical_acceptance_authority"] is res["release_authority"] is res["trained"] is False
    assert res["schema_version"] == "locolemotion_righting_commands_v1"
    assert abs(res["observed_up_dot"] - (1-2*(q[4]*q[4]+q[5]*q[5]))) < 5e-15
    speeds = evaluator.motor(cmd, None, spec, k, old, memory, c, q, replay=Independent)
    for item, breached in zip(res["ordered_commands"], res["observed_joint_limit_breaches"], strict=True):
        assert item["maximum_speed_rad_s"] == 3.5 and item["observed_joint_limit_breach"] is breached
    target = cmd["native_targets"]
    assert speeds == target and all(abs(x) <= 3.5 for x in target)
    return event, target


def command(p, c, sample, q, k, old, entry, memory, ticket):
    event, target = verify_command(p, c, sample, q, k, old, entry, memory, ticket)
    bits = [pack(v) for v in target]
    expected = dict(attempt=p["attempt_id"], cell_id=p["cell_id"], engine="rapier_parry", tick=k, sha256=ticket,
                    limits=dict(ids=p["morphology"]["ordered_actuator_ids"], step=k, mapped=[3.5]*8, resolved=[3.5]*8),
                    targets=target, canonical=target, words=bits)
    assert identity(expected) == identity(event["reply"])
    return identity(expected), target, bits


def impulse_budget(old, current, masses):
    vertical, saved, end, measured = [], [], [], []
    rounds = predicted = 0
    for hit in current["points"]:
        meta = hit["solver"]
        if meta is None:
            continue
        up = hit["normal"][1]
        a, b = hit["impulse"], meta["incoming"]
        vertical.append(a*up)
        saved.append(b*up)
        end.append(hit["last"]*up)
        if a != b:
            measured.append((a-b)*up)
            predicted += int(meta["dist"] > 0.)
        elif hit["last"] != 0.:
            rounds += 1
    dp = []
    gravity = f32(-9.8)*f32(1/600)
    for i,m in enumerate(masses):
        delta = current["bodies"][i]["v"][1]-old["bodies"][i]["v"][1]
        dp.append(m*(delta-gravity))
    values = [math.fsum(v) for v in (vertical, saved, end, measured, dp)]
    return [len(current["points"]), len(saved), len(measured), predicted, rounds, *values, values[-1]-values[-2]]


def aggregate(data):
    assert len(data) == 1320
    columns = "reported selected positive positive_gap unresolved_last accumulated_ns incoming_ns last_ns corrected_ns required_ns residual_ns".split()
    series = {k: [r[j] for r in data] for j,k in enumerate(columns)}
    residual = [abs(num) for num in series["residual_ns"]]
    totals = {k: (sum(v) if type(v[0]) is int else math.fsum(v)) for k,v in series.items()}
    return dict(columns=columns, sums=totals, peak_step=residual.index(max(residual))+1,
                peak_absolute_ns=max(residual), series_sha256=sha(identity(data)))


def read_case(where, p, body, metadata):
    ledger = []
    kg = metadata["mass_kg"]
    finite(kg, 9)
    solids = body["compiled"]["morphology"]["morphology_spec"]["bodies"]
    assert all(abs(value-part["mass_kg"]) <= part["mass_kg"]*.000002 and value>0.
               for value, part in zip(kg, solids, strict=True))
    proof = dict(body_ids=body["compiled"]["morphology"]["ordered_body_ids"], mass_kg=kg,
                 engine="rapier_parry", clock_bits=pack(1/600), iterations=16, pgs=3, stabilization=5,
                 name=body["descriptor"]["morphology_id"], gravity=[0., f32(-9.8), 0.], friction=f32(.95),
                 force_projection=p["reset"]["force"], descriptor_sha256=body["binding"]["descriptor_sha256"],
                 worlds=1, native_steps=5*p["decisions"], cell_id=p["cell_id"], contact_stage="post_pipeline")
    assert identity(metadata) == identity(proof)
    names = [v.name for v in where.iterdir()]
    exceptions = read_names(names, lambda name:(where/name).read_bytes(), 264, "rapier_parry")
    memory = dict(cross=0, role=p["assignment"])
    commands = (where/"control.jsonl").read_bytes().splitlines(keepends=True)
    assert len(commands) == 264
    rows, actions = [], []
    old, targets, consumed = [0.]*8, [0]*8, ""
    for k in range(265):
        raw = (where/("ask_%04d.json" % k)).read_bytes()
        doc = json.loads(raw)
        current = doc["snapshot"]
        assert identity(doc) == identity(dict(cell_id=p["cell_id"], attempt=p["attempt_id"], snapshot=current))
        ack = dict(tick=k-1, integrations=5, applications=40) if k else None
        samples = current["samples"]
        assert len(samples) == (1 if k == 0 else 5)
        assert identity(current) == identity(dict(samples=samples, tick=k, consumed_reply_sha256=consumed,
                                                  previous_update=ack))
        for s in samples:
            i = len(rows)
            q = read_sample(p, s, i, targets)
            if i == 0:
                levels = reset(p, s)
            else:
                solids, points, weights, lateral = support(s, p["morphology"]["morphology_spec"], previous)
                ledger.append(impulse_budget(previous, s, kg))
                measure = dict(step=i, qpos=q, before_qpos=start, center_of_mass=[None, lateral, None])
                evaluator.evaluate(measure, body, memory, solids, points, weights)
                memory["cross"] += int(bool(memory["study"]["out"] and memory["study"]["out"][-1]["step"] == i))
            rows.append(sha(identity({k:v for k,v in s.items() if k != "motors"})))
            start, previous = q, s
        assert len(rows) == 5*k+1
        if k < 264:
            msg, old, targets = command(p, body, previous, start, k, old, commands[k], memory, sha(raw))
            assert msg == (where/("reply_%04d.json" % k)).read_bytes()
            consumed = sha(msg)
            actions.append(targets)
    result = evaluator.finish(memory)
    if result["landing"]["first"]:
        item = result["landing"]["first"]
        item["vertical_impulse_weight"] = item.pop("vertical_n")
    return dict(grade=result, metadata=proof, clearance=levels, access=exceptions,
                vertical=aggregate(ledger)), dict(rows=rows, actions=actions)


def onset(one, other):
    a, b = one["actions"], other["actions"]
    assert len(a) == len(b) == 264 and len(one["rows"]) == len(other["rows"]) == 1321
    out = {}
    for t in range(264):
        if a[t] == b[t]:
            continue
        same = all(x == y or scalar(x) == scalar(y) for x, y in zip(a[t], b[t], strict=True))
        if not out:
            out.update(control=1+5*t, request=1+5*t)
            if same:
                out["signed_zero"] = 1+5*t
        if not same:
            out["numeric"] = 1+5*t
            break
    for step, (x, y) in enumerate(zip(one["rows"], other["rows"], strict=True)):
        if x != y:
            assert step > 0
            out["state"] = step
            if step < 1320:
                out["observation"] = math.ceil(step/5)*5+1
            break
    return out


def assessment(packets, logs, traces, route):
    grades = {}
    for cell, recorded in logs.items():
        active = [t for t, row in enumerate(traces[cell]["actions"]) if any(scalar(bit) != 0. for bit in row)]
        grades[cell] = dict(recorded["grade"], nonzero=len(active),
                            first=dict(control=active[0]*5+1) if active else {})
    assert set(grades) == set(traces) == set(packets)
    panels, duplicates = [], []
    earlier = False
    for place in sorted({p["assignment"]["pose"] for p in packets.values()}):
        at = {p["assignment"]["declaration"]["slot"]: k
              for k, p in packets.items() if p["assignment"]["pose"] == place}
        names = [at[i] for i in range(8 if route else 14)]
        edges = {}
        for k, name in enumerate(names):
            if k >= 7:
                left = names[k-7]
                same = identity(grades[left]) == identity(grades[name])
                comparison = onset(traces[left], traces[name])
                duplicates.append(dict(left=left, right=name, grade_equal=same, first=comparison))
                if route:
                    edges["0:7"] = dict(first=comparison)
            program = packets[name]["assignment"]["code"]
            if program in evaluator.PROGRAMS[4:]:
                i = {1000: 1, 1072: 2, 1144: 3}[program] + (7 if k >= 7 else 0)
                marks = onset(traces[names[i]], traces[name])
                earlier = earlier or marks.get("state", 1322) < marks.get("numeric", 1321)
                edges["%d:%d" % (i, k)] = dict(first=marks)
        panels.append(dict(case=[place], ids=names, edges=edges))
    pilot, assessment = evaluator.verdict(route, grades, panels, duplicates)
    return dict(worlds=len(packets), controls=len(logs)*264, integrations=len(logs)*1320, route=route,
                pilot=pilot, assessment=assessment, groups=panels, pairs=duplicates, all_delivered=True,
                observed_before_response=earlier, route_ready=bool(pilot and pilot["ready"] is True),
                physical_acceptance_authority=False, training_data_authority=False, automatic_adoption=False,
                qualification_authority=False, release_authority=False)
