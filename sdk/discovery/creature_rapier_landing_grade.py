"""Verify each native offer, response and application before reducing a prepared drop."""

import hashlib
import json
import math

import numpy as np

from actuation_recovery_mechanics import RigidTree, quaternion_rotation
from creature_batch import require
from creature_command_packet import encode
from creature_cpu_landing_grade import Score, decision as compare, validate_landing
from creature_feedback_files import audit_names
from creature_feedback_session import read_request, check_consumption
from creature_rapier_landing import HOST, DT, Session, coordinates, f32, value, word


def proof(p, m):
    finite(m["mass_kg"], 9)
    for mass, body in zip(m["mass_kg"], p["morphology"]["morphology_spec"]["bodies"], strict=True):
        require(mass > 0. and abs(mass-body["mass_kg"]) <= 2e-6*body["mass_kg"], "Changed native mass")
    require(encode(m) == encode(dict(body_ids=p["morphology"]["ordered_body_ids"], mass_kg=m["mass_kg"],
            engine=HOST, name=p["name"], clock_bits=word(DT),
            iterations=16, pgs=3, stabilization=5, gravity=[0., f32(-9.8), 0.], friction=f32(.95),
            force_projection=p["reset"]["force"], descriptor_sha256=p["descriptor_sha256"],
            worlds=1, native_steps=1320, cell_id=p["cell_id"], contact_stage="post_pipeline")),
            "Changed integration clock or motor settings")


def finite(vals, n):
    require(type(vals) is list and len(vals) == n and all(type(t) is float and math.isfinite(t)
            and f32(t) == t for t in vals), "Not a native vector")


def verify_start(p, sample):
    """Rebuild all nine transforms, both ends of every joint and the lowest solid."""
    spec = p["morphology"]["morphology_spec"]
    tree = RigidTree(spec)
    q = p["reset"]["qpos"]
    model = tree.kinematics([q[0], q[2], -q[1]], [q[4], q[6], -q[5], q[3]], q[7:])
    clearance = []
    for b, shape, point, rot in zip(sample["bodies"], tree.bodies, model["positions"], model["rotations"], strict=True):
        length = math.hypot(*b["xyzw"])
        require(abs(length-1.) <= 1e-5, "Invalid reset rotation")
        r = quaternion_rotation([v/length for v in b["xyzw"]])
        require(math.dist(b["p"], point) <= 1e-6 and np.max(abs(r-rot)) <= 2e-6
                and not any(b["v"] + b["omega"]), "Changed prepared body")
        geom = shape["collision"]
        if geom["kind"] == "box":
            extent = sum(abs(r[1, i])*geom["size_m"][k]/2 for i, k in enumerate("xyz"))
        else:
            require(geom["kind"] == "capsule", "Unknown collision shape")
            extent = abs(r[1, 1])*geom["length_m"]/2 + geom["radius_m"]
        clearance.append(float(b["p"][1] - extent))
    source = 0 if p["assignment"]["body"] == 19 else 7
    require(not sample["points"] and abs(clearance[source]-.005) <= 1e-6
            and all(v > clearance[source] for i, v in enumerate(clearance) if i != source)
            and all(abs(j[0]-v) <= 2e-6 and j[1] == 0. and j[2] <= 1e-6
                    for j, v in zip(sample["joints"], q[7:], strict=True)),
            "Misplaced solid, joint or velocity")
    return [round(v, 10) for v in clearance]


def hinges(spec, s):
    """Compare all hinge measurements with the two moving bodies, even on the last solve."""
    frames = []
    for body in s["bodies"]:
        x, y, z, w = body["xyzw"]
        # The native quaternion transform is performed in binary32. Keep
        # its measured norm for this cross-check of a raw measurement.
        r = ((w*w+x*x-y*y-z*z, 2*(x*y-w*z), 2*(x*z+w*y)),
             (2*(x*y+w*z), w*w-x*x+y*y-z*z, 2*(y*z-w*x)),
             (2*(x*z-w*y), 2*(y*z+w*x), w*w-x*x-y*y+z*z))
        frames.append((body, r))

    def position(frame, local):
        body, basis = frame
        a, b, c = [f32(local[k]) for k in "xyz"]
        return [v+i*a+j*b+k*c for v, (i, j, k) in zip(body["p"], basis)]

    for i, (joint, observed) in enumerate(zip(spec["joints"], s["joints"], strict=True)):
        parent = frames[0 if i % 2 == 0 else i]
        child = frames[i+1]
        a, b, c, d = parent[0]["xyzw"]
        x, y, z, w = child[0]["xyzw"]
        # The native joint aligns its local X axis with each body's +Z.
        # The reported position uses the sign of the quaternion dot product.
        half = (d*z-c*w+b*x-a*y) * (-1 if a*x+b*y+c*z+d*w < 0 else 1)
        angle, speed, gap = observed
        require(abs(angle) <= f32(math.pi) and abs(math.sin(angle/2)-half) <= 1.25e-6,
                "Hinge position is inconsistent with the measured rotations")
        delta = [v-u for u, v in zip(parent[0]["omega"], child[0]["omega"])]
        velocity = sum(row[2]*v for row, v in zip(parent[1], delta))
        require(abs(velocity-speed) <= 2e-6*max(1., math.hypot(*delta)),
                "Hinge speed differs from the relative angular velocity")
        p, q = position(parent, joint["anchor_parent_m"]), position(child, joint["anchor_child_m"])
        require(abs(gap-math.dist(p, q)) <= 2e-6*max(1., *map(abs, p+q)),
                "Hinge separation differs from the measured anchors")


def inspect(p, s, step, targets, prior=None):
    require(set(s) == {"bodies", "floor", "joints", "points", "motors", "step"} and s["step"] == step
            and type(step) is type(s["step"]) is int and len(s["bodies"]) == 9
            and len(s["motors"]) == len(s["joints"]) == 8, "Missing solver observation")
    require(p["floor"] == "fixed_halfspace_y0" and s["floor"].get("kind") == "halfspace"
            and s["floor"].get("fixed") is True and set(s["floor"]) == {"kind", "fixed", "origin", "axis"},
            "Wrong floor type")
    for name, vector in (("axis", [0., 1., 0.]), ("origin", [0., 0., 0.])):
        finite(s["floor"][name], 3)
        require(s["floor"][name] == vector, "Floor transform moved")
    for part in s["bodies"]:
        require(set(part) == {"p", "v", "xyzw", "omega"}, "Body observation changed")
        for k in part:
            finite(part[k], 4 if k == "xyzw" else 3)
        require(abs(math.hypot(*part["xyzw"])-1.) <= 1e-5, "Invalid measured rotation")
    for j in s["joints"]:
        finite(j, 3)
        require(j[2] >= 0., "Invalid anchor separation")
    hinges(p["morphology"]["morphology_spec"], s)
    for m, key, pair, target in zip(s["motors"], p["morphology"]["ordered_actuator_ids"],
                                    p["reset"]["force"], targets, strict=True):
        cap = f32(value(pair[1])*DT/16)
        impulse = m["impulse"]
        require(encode(m) == encode(dict(id=key, target=target, force=pair[1], damping=word(10.),
                stiffness=0, small_cap=word(cap), impulse=impulse)) and abs(impulse) <= cap
                and (step or impulse == 0.), "Changed motor readback")
        finite([impulse], 1)
    solids, points = set(), []
    roster = {}
    for item in s["points"]:
        require(set(item) == {"body", "manifold", "point", "body_first", "gap", "ground", "local",
                              "normal", "impulse", "last", "enabled", "count", "solver"},
                "Incomplete contact witness")
        body, mid, index = item["body"], item["manifold"], item["point"]
        size = item["count"]
        require(all(type(n) is int and n >= 0 for n in (body, mid, index, size))
                and 1 <= body <= 9 and type(item["body_first"]) is type(item["enabled"]) is bool
                and (item["enabled"] or not size) and prior is not None and prior["step"]+1 == step,
                "Unbound contact")
        for k in ("ground", "local", "normal"):
            finite(item[k], 3)
        finite([item["gap"], item["impulse"], item["last"]], 3)
        require(item["impulse"] >= 0. and item["last"] >= 0., "Negative normal multiplier")
        key = body, mid
        common = (size, item["enabled"], item["body_first"], item["normal"])
        group = roster.setdefault(key, dict(header=common, count=0, slots=set()))
        require(group["header"] == common and index == group["count"], "Mixed or repeated manifold")
        group["count"] += 1
        # A persistent tracked point may still carry the preceding solve's data.
        solver = item["solver"]
        if solver is None:
            continue
        require(set(solver) == {"id", "slot", "mid", "dist", "mu", "restitution", "incoming"}
                and type(solver["id"]) is type(solver["slot"]) is int and solver["id"] == index <= 255
                and 0 <= solver["slot"] < size and solver["slot"] not in group["slots"],
                "Missing solver assignment")
        group["slots"].add(solver["slot"])
        finite(solver["mid"], 3)
        finite([solver[k] for k in ("dist", "incoming", "mu", "restitution")], 4)
        require(solver["dist"] == item["gap"] and solver["mu"] == f32(.95)
                and solver["restitution"] == 0. and 0. <= solver["incoming"] <= item["impulse"]
                and item["last"] <= item["impulse"], "Invalid solver coefficients")
        # Detection uses the rigid transforms at the start of the integration.
        old = prior["bodies"][body-1]
        rot = quaternion_rotation([v/math.hypot(*old["xyzw"]) for v in old["xyzw"]])
        body_point = rot @ item["local"] + old["p"]
        floor_point = list(item["ground"])
        for x, y, z in zip(body_point, floor_point, solver["mid"], strict=True):
            require(abs(.5*(x+y)-z) <= 2e-6*max(1., abs(x), abs(y), abs(z)), "Stale contact frame")
        nx, ny, nz = item["normal"]
        x, h, z = floor_point
        require(max(abs(nx), abs(ny-1.), abs(nz), abs(h)) <= 1e-5
                and max(abs(x), abs(z)) < 10., "Non-floor selected contact")
        # The tracked total includes one incoming multiplier before the 16 tiny
        # steps. Subtract it once. The final multiplier stays in the record.
        weight = (item["impulse"]-solver["incoming"])*ny
        if weight > 0.:
            solids.add(body)
            points.append(([x, -z, h], weight))
    require(all(len(row["slots"]) == row["header"][0] for row in roster.values()),
            "Incomplete solver selection")
    return sorted(solids), points


def center(sample, spec):
    masses = [b["mass_kg"] for b in spec["bodies"]]
    require(all(not any(b["center_of_mass_local_m"].values()) for b in spec["bodies"]), "Shifted mass")
    # Use the actual positions before this solve, including any measured hinge error.
    return [math.fsum(sign*b["p"][i]*w for b, w in zip(sample["bodies"], masses, strict=True))/math.fsum(masses)
            for i, sign in [(0, 1.), (2, -1.), (1, 1.)]]


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def balance(sample, prior, kg, credited):
    # Record normal solver impulse and whole-system momentum on one integration.
    # These are diagnostics only. The two signals need not coincide exactly.
    selected = [q for q in sample["points"] if q["solver"] is not None]
    raw = math.fsum(q["impulse"]*q["normal"][1] for q in selected)
    incoming = math.fsum(q["solver"]["incoming"]*q["normal"][1] for q in selected)
    current = math.fsum(w for _,w in credited)
    last = math.fsum(q["last"]*q["normal"][1] for q in selected)
    change = math.fsum(m*((b["v"][1]-a["v"][1])-f32(-9.8)*DT)
                       for a,b,m in zip(prior["bodies"], sample["bodies"], kg, strict=True))
    rounded = sum(q["last"] > 0. and q["impulse"] == q["solver"]["incoming"] for q in selected)
    predictive = sum(q["gap"] > 0. and q["impulse"] > q["solver"]["incoming"] for q in selected)
    return [len(sample["points"]), len(selected), len(credited), predictive, rounded,
            raw, incoming, last, current, change, change-current]


def diagnostics(rows):
    require(len(rows) == 1320, "Incomplete momentum history")
    names = ("reported", "selected", "positive", "positive_gap", "unresolved_last",
             "accumulated_ns", "incoming_ns", "last_ns", "corrected_ns", "required_ns", "residual_ns")
    totals = [sum(v) if i < 5 else math.fsum(v) for i, v in enumerate(zip(*rows, strict=True))]
    largest = max(range(len(rows)), key=lambda i: abs(rows[i][-1]))
    return dict(columns=list(names), sums=dict(zip(names, totals, strict=True)), peak_step=largest+1,
                peak_absolute_ns=abs(rows[largest][-1]), series_sha256=digest(encode(rows)))


def case(folder, p, metadata, core):
    proof(p, metadata)
    ledger = []
    accesses = audit_names([f.name for f in folder.iterdir()], lambda k:(folder/k).read_bytes(), 264, HOST)
    logged = (folder/"control.jsonl").read_bytes().splitlines(keepends=True)
    require(len(logged) == 264, "Changed command count")
    run = Session(core, p)
    score = Score(p["assignment"])
    signals = dict(state=[], numeric=[], words=[])
    prior, consumed, targets = None, "", [0]*8
    try:
        for t in range(265):
            data = (folder/f"ask_{t:04}.json").read_bytes()
            frame = read_request(data, p, t)
            check_consumption(frame, consumed)
            ack = None if not t else dict(tick=t-1, applications=40, integrations=5)
            require(set(frame) == {"tick", "previous_update", "consumed_reply_sha256", "samples"}
                    and encode(frame["previous_update"]) == encode(ack)
                    and len(frame["samples"]) == (5 if t else 1), "Unmatched held command")
            for sample in frame["samples"]:
                step = len(signals["state"])
                solids, points = inspect(p, sample, step, targets, prior)
                # A commanded speed is already part of the separate actions.
                # Compare the measured state and contacts before crediting motion.
                physical = {k:sample[k] for k in ("bodies", "floor", "joints", "points", "step")}
                signals["state"].append(digest(encode(physical)))
                q, v = coordinates(sample)
                if not step:
                    clearance = verify_start(p, sample)
                else:
                    ledger.append(balance(sample, prior, metadata["mass_kg"], points))
                    before, past = coordinates(prior)
                    row = dict(step=step, before_qpos=before, before_qvel=past, qpos=q, qvel=v)
                    if solids and not score.first:
                        row["center_of_mass"] = center(prior, p["morphology"]["morphology_spec"])
                    crossed = [i for i, j in enumerate(p["morphology"]["morphology_spec"]["joints"])
                               if not j["lower_limit_rad"] <= q[7+i] <= j["upper_limit_rad"]]
                    score.advance(row, solids, points, crossed)
                prior = sample
            require(step == 5*t, "Incomplete integration block")
            if t < 264:
                event = run.respond(frame, digest(data))
                actual = (folder/f"reply_{t:04}.json").read_bytes()
                require(encode(event)+b"\n" == logged[t] and encode(event["reply"]) == actual,
                        "Command or response replay changed")
                consumed = digest(actual)
                score.command(t, event["command"], dict(qpos=q, qvel=v))
                targets = event["reply"]["words"]
                signals["words"].append(targets)
                signals["numeric"].append([value(x) for x in targets])
    finally:
        run.close()
    grade = score.finish()
    validate_landing(dict(grade, cell_id=p["assignment"]["declaration"]["cell_id"], steps=1320, decisions=264,
                          repeat=p["assignment"]["repeat"], violations=score.total_breaches), p["assignment"])
    hit = grade["landing"]["first"]
    if hit:
        hit["vertical_impulse_weight"] = hit.pop("vertical_n")
    return dict(grade=grade, metadata=metadata, clearance=clearance, access=accesses,
                vertical=diagnostics(ledger)), signals


def contrasts(a, b):
    require(all(len(x["state"]) == 1321 and len(x["numeric"]) == len(x["words"]) == 264 for x in (a, b)),
            "Incomplete native comparison")
    first = {}
    for key in ("numeric", "words", "state"):
        for k, (x, y) in enumerate(zip(a[key], b[key], strict=True)):
            if x == y:
                continue
            if key == "state":
                first[key] = k
                if k < 1320:
                    first["observation"] = ((k+4)//5)*5+1
            elif key == "numeric":
                first[key] = k*5+1
            else:
                first["request"] = first["control"] = k*5+1
                if a["numeric"][k] == b["numeric"][k]:
                    first["signed_zero"] = k*5+1
            break
    require(first.get("state") != 0, "Fresh starts disagree at reset")
    return first


def decision(packets, results, signals, route):
    from creature_rapier_landing import name
    return paired(packets, results, signals, route, name)


def paired(packets, results, signals, route, name):
    from creature_cpu_landing import declare, order
    expected = [name(declare(route, *key)) for key in order(route)]
    require([p["cell_id"] for p in packets] == list(results) == list(signals) == expected, "Crossed landing panel")
    details = {}
    for key, item in results.items():
        times = [5*t+1 for t, word in enumerate(signals[key]["numeric"]) if any(word)]
        details[key] = dict(item["grade"], first={"control":times[0]} if times else {}, nonzero=len(times))
    groups, pairs = [], []
    for pose in ((4, 7) if route else range(4, 8)):
        ids = [name(declare(route, pose, slot % 7, slot//7)) for slot in range(8 if route else 14)]
        edges = {}
        for k in range(1 if route else 2):
            for i, j in ((2, 4), (1, 5), (3, 6)):
                i += 7*k
                j += 7*k
                edges[f"{i}:{j}"] = dict(first=contrasts(signals[ids[i]], signals[ids[j]]))
        for i in range(1 if route else 7):
            x, y = ids[i], ids[i+7]
            first = contrasts(signals[x], signals[y])
            if route:
                edges["0:7"] = dict(first=first)
            pairs.append(dict(left=x, right=y, grade_equal=encode(details[x]) == encode(details[y]), first=first))
        groups.append(dict(case=[pose], ids=ids, edges=edges))
    pilot, assessment = compare(route, details, groups, pairs)
    return dict(worlds=len(details), controls=264*len(details), integrations=1320*len(details),
                route=route, route_ready=bool(pilot and pilot["ready"] is True), pilot=pilot, assessment=assessment,
                groups=groups, pairs=pairs, all_delivered=True,
                observed_before_response=any(edge["first"].get("state", 1322) < edge["first"].get("numeric", 1321)
                                             for g in groups for name, edge in g["edges"].items() if name != "0:7"),
                physical_acceptance_authority=False, training_data_authority=False, automatic_adoption=False,
                qualification_authority=False, release_authority=False)
