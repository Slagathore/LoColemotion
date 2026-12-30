"""Match every held velocity to five solved motor readings and five contact frames."""

import hashlib
import math
from creature_command_packet import encode
from creature_batch import require
from creature_command_observation import permitted_limit
from creature_jolt_measurement import read_budget
from creature_jolt_landing import impulse, DT, word, value
from creature_jolt_landing_contacts import solved, finite
from creature_rapier_landing_grade import verify_start


def shapes(model):
    unit = word(1.)
    pose = [0,0,0, unit,0,0, 0,unit,0, 0,0,unit]
    expected = [["plane",0,unit,0,0,*pose,*pose]]
    for b in model["bodies"]:
        g = b["collision"]
        if g["kind"] == "box":
            expected.append(["box",0]+[word(g["size_m"][k]) for k in "xyz"])
        else:
            require(g["kind"] == "capsule", "Unsupported landing shape")
            r = g["radius_m"]
            expected.append(["capsule", word(.002), word(r), word(2*r+g["length_m"])])
    return expected


def columns(part):
    x,y,z,w = part["xyzw"]
    twice = 2./(x*x+y*y+z*z+w*w)
    return [[1.-twice*(y*y+z*z), twice*(x*y+w*z), twice*(x*z-w*y)],
            [twice*(x*y-w*z), 1.-twice*(x*x+z*z), twice*(y*z+w*x)],
            [twice*(x*z+w*y), twice*(y*z-w*x), 1.-twice*(x*x+y*y)]]


def articulations(sample, core, basis):
    """Rebuild the delivered +Z rotations, rates and anchor defects."""
    parts = sample["bodies"]
    keys = [r["body_id"] for r in core["bodies"]]

    def dot(a,b):
        return sum(u*v for u,v in zip(a,b,strict=True))

    def anchor(index, offset):
        return [v+sum(axis[k]*offset[key] for axis,key in zip(basis[index],"xyz",strict=True))
                for k,v in enumerate(parts[index]["p"])]

    for joint, (angle, speed, gap) in zip(core["joints"], sample["joints"], strict=True):
        a,b = (keys.index(joint[k+"_body_id"]) for k in ("parent","child"))
        w = [v-u for u,v in zip(parts[a]["omega"], parts[b]["omega"], strict=True)]
        xx,xy = (dot(axis,basis[b][0]) for axis in basis[a][:2])
        theta = math.atan2(xy,xx)
        p,q = anchor(a,joint["anchor_parent_m"]),anchor(b,joint["anchor_child_m"])
        require(abs(angle) <= math.pi and math.hypot(xx,xy) > 1e-3
                and abs(math.remainder(angle-theta,2.*math.pi)) <= 3e-6/math.hypot(xx,xy)
                and abs(speed-dot(w,basis[a][2])) <= 2e-6*max(1.,math.hypot(*w))
                and abs(gap - math.dist(p,q)) <= 2e-6*max(1.,*map(abs,p+q)),
                "Changed Jolt joint readback")


def assembly(sample, core, table):
    capture = sample["reset"]["assembly"]
    nominal = capture["nominal"]
    before = capture["before"]
    require(set(capture) == {"nominal","before"} and len(nominal)==9 and len(before)==8
            and encode(before)==encode(sample["reset"]["after"]), "Changed hinge nodes during placement")
    keys = [b["body_id"] for b in core["bodies"]]
    unit = [[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
    expect = [[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]]
    for node in nominal:
        finite(node["p"])
        require(set(node)=={"p","basis"} and len(node["basis"])==3, "Incomplete nominal placement")
        for ref,col in zip(unit,node["basis"],strict=True):
            finite(col)
            require(ref==col, "Hinge connected with a rotated body")
    start = sample["bodies"][0]["p"]
    require(math.dist(start,nominal[0]["p"])<1e-6, "Root shifted during placement")
    registered = set(table)
    for row,link in zip(before,core["joints"],strict=True):
        require(set(row)=={"id","parent","child","pivot","axes","limited"} and row["limited"] is True
                and len(row["axes"])==3 and row["id"] not in registered and row["id"]!=0
                and all(type(row[k]) is int for k in ("id","parent","child")), "Unbound hinge")
        registered.add(row["id"])
        finite(row["pivot"])
        for given,want in zip(row["axes"],expect,strict=True):
            finite(given)
            require(given==want, "Wrong assembly axis")
        for end in ("parent","child"):
            i = keys.index(link[end+"_body_id"])
            require(table[row[end]]==i+1, "Exchanged endpoint")
            offset = [link["anchor_"+end+"_m"][axis] for axis in "xyz"]
            actual = [a-b for a,b in zip(row["pivot"],nominal[i]["p"])]
            require(math.dist(offset,actual)<1.e-6, "Nominal hinge anchor")


def callbacks(sample, core, table, step, masses):
    if step == 0:
        reset = sample["reset"]
        require(set(reset) == {"counts","motors","solved","frames","solver","basis","assembly","after","cache"}
                and encode(reset["cache"]) == encode([[True,False,False]]*2)
                and len(reset["counts"]) == 9 and all(type(x) is int and x == 0 for x in reset["counts"])
                and len(reset["motors"]) == 8 and all(x is False for x in reset["motors"])
                and all(reset[k] is False for k in ("solved","frames","solver")), "Active reset")
        assembly(sample, core, table)
        bases = reset["basis"]
        require(len(bases) == 9, "Missing initial body basis")
        for body,axes in zip(sample["bodies"],bases,strict=True):
            require(len(axes) == 3, "Missing initial column")
            for col,expected in zip(axes,columns(body),strict=True):
                finite(col)
                require(max(abs(v-q) for v,q in zip(col,expected)) < 1e-6, "Changed reset rotation")
        return bases
    flags = sample["solver"]
    require(flags["schema"] == "sporespore.godot_jolt_solver_energy_exchange_telemetry.v2"
            and flags["profile_id"] == "godot_4_7_jolt_sporespore_solver_energy_exchange_telemetry_v6"
            and all(flags[k] is True for k in ("snapshot_is_current_space_step","captured_during_active_step",
                        "source_measurement"))
            and all(type(flags[k]) is int and flags[k] == step for k in ("capture_space_step_sequence",
                        "read_space_step_sequence","telemetry_sequence"))
            and type(flags["complete"]) is bool and type(flags["ccd_active_body_count"]) is int
            and 0 <= flags["ccd_active_body_count"] <= 9 and (not flags["complete"] or flags["ccd_active_body_count"] == 0)
            and type(flags["collision_step_count"]) is int and flags["collision_step_count"] == 1
            and type(flags["update_error_bits"]) is int and flags["update_error_bits"] == 0
            and len(flags)==12 and len(sample["direct"]) == 9, "Missing Jolt solve")
    result = []
    for k, (body, seen, spec) in enumerate(zip(sample["bodies"], sample["direct"], core["bodies"], strict=True)):
        require(set(seen)=={"id","count","dt","kg","inverse","gravity","p","v","omega","columns"}
                and type(seen["id"]) is type(seen["count"]) is int
                and table[seen["id"]]==k+1 and seen["count"]==step, "Crossed direct callback")
        for field in ("p","omega","v","gravity"):
            finite(seen[field])
        finite([seen["kg"],seen["inverse"],seen["dt"]])
        require(all(seen[key] == body[key] for key in ("p","omega","v"))
                and seen["dt"] == DT and seen["kg"] == value(word(spec["mass_kg"]))
                and seen["gravity"] == [0.,value(word(-9.8)),0.]
                and abs(seen["kg"]*seen["inverse"]-1.) <= 2.e-6
                and masses.setdefault(k,seen["inverse"])==seen["inverse"], "Direct state mismatch")
        measured = seen["columns"]
        require(len(measured)==3, "Incomplete body basis")
        for actual, expected in zip(measured, columns(body), strict=True):
            finite(actual)
            require(max(abs(x-y) for x,y in zip(actual, expected)) < 1.e-6, "Changed callback rotation")
        result.append(measured)
    return result


def transport(sample, prior, table):
    # One observation per dynamic side. The solver already includes
    # any warm start in its final applied lambda and both tangential terms.
    points = sample["contacts"]["frames"]["points"]
    vertical, gaps, axis = [], [0.], [0.]
    for hit in points:
        side = "1" if table[hit["body1_instance_id"]] else "2"
        vertical.append(hit["impulse"+side+"_world_ns"][1])
        k = table[hit["body"+side+"_instance_id"]]-1
        origin,*basis = hit["body"+side+"_transform_at_detection"]
        position, _, previous = prior[k]
        gaps.append(math.dist(origin,position))
        axis.extend(abs(v-u) for a,b in zip(previous,basis,strict=True) for v,u in zip(a,b,strict=True))
    net = math.fsum(vertical)
    # Use the inverse mass reported by each solver body and retain the
    # nominal mass discrepancy separately. No residual threshold is implied.
    demand = math.fsum(((d["v"][1]-prior[i][1])-d["dt"]*d["gravity"][1])/d["inverse"]
                       for i,d in enumerate(sample["direct"]))
    info = sample["solver"]
    return [len(points),sum(v<0. for v in vertical),info["ccd_active_body_count"],int(not info["complete"]),
            net,demand,demand-net,max(gaps),max(axis)]


def summary(rows, core, masses):
    require(len(rows) == 1320 and len(masses) == 9, "Incomplete impulse diagnostics")
    vectors = list(zip(*rows,strict=True))
    values = [math.fsum(v) for v in vectors[4:7]]
    peak = max(range(len(rows)),key=lambda i:abs(rows[i][6]))
    bins = {}
    for key,present in (("free",False),("contact",True)):
        selected = [abs(x[6]) for x in rows if bool(x[0]) == present]
        bins[key] = [len(selected),math.fsum(selected),max(selected,default=0.)]
    return dict(method="v3_signed_vertical_v7_detection", inverse_kg=[masses[k] for k in range(9)],
                peak_mass_delta_kg=max(abs(1./masses[i]-b["mass_kg"]) for i,b in enumerate(core["bodies"])),
                points=sum(vectors[0]), negative_points=sum(vectors[1]),
                ccd_steps=sum(k>0 for k in vectors[2]), incomplete_energy_steps=sum(vectors[3]),
                solved_ns=values[0], required_ns=values[1], signed_residual_ns=values[2],
                mean_absolute_ns=math.fsum(map(abs,vectors[6]))/len(rows), peak_step=peak+1,
                peak_absolute_ns=abs(rows[peak][6]), absolute_by_presence=bins,
                prepared_delta=rows[0][7:], prior_callback_delta=[max(v[1:]) for v in vectors[7:]],
                series_sha256=hashlib.sha256(encode(rows)).hexdigest())


class Monitor:
    def __init__(self, p):
        self.p = p
        self.stamp = None
        self.clock = None
        self.index = 0
        self.ids = {}
        self.levels = None
        self.touches = []
        self.initial = [None]*8
        self.maximum = [0.]*8
        self.nonzero = [0]*8
        self.count = 0
        self.masses = {}
        self.ledger = []
        self.prior = None
        self.peak_gap = 0.

    def solve(self, sample, words, receipt):
        p = self.p
        t = self.index
        at = sample["frame"]
        require(sample["step"] == t and type(sample["step"]) is type(at) is int and at >= 0
                and abs(sample["delta"]-1./600) <= 1e-10 and sample["consumed"] == receipt
                and len(sample["bodies"]) == 9 and len(sample["motors"]) == len(sample["joints"]) == 8,
                "Crossed Jolt callback")
        core = p["morphology"]["morphology_spec"]
        expected = {"step","space","frame","delta","bodies","joints","motors","consumed"}
        require(set(sample) == expected | ({"contacts","direct","solver"} if t else {"population","solids","reset"}), "Missing frame envelope")
        if not t:
            require(sample["solids"] == shapes(core) and all(type(x) is int for row in sample["solids"] for x in row[1:]),
                    "Changed collision dimensions")
            self.clock = at
            self.space = sample["space"]
            table = sample["population"]
            bodies = ["floor"]+[b["body_id"] for b in core["bodies"]]
            require(set(table) == set(bodies) and len(set(table.values())) == 10
                    and all(type(v) is int and v != 0 for v in table.values()), "Crossed body labels")
            self.population = {table[k]:i for i,k in enumerate(bodies)}
        require(type(sample["space"]) is int and sample["space"] == self.space != 0, "Changed Jolt space")
        require(self.clock+t == at, "Discontinuous callback")
        for part in sample["bodies"]:
            require(set(part) == {"p","v","omega","xyzw"}, "Partial rigid transform")
            finite(part["xyzw"], 4)
            require(abs(math.hypot(*part["xyzw"])-1.) <= 1.e-5, "Invalid orientation")
            for key in ("p","v","omega"):
                finite(part[key])
        for j in sample["joints"]:
            finite(j)
            require(j[2] >= 0., "Negative hinge separation")
            self.peak_gap = max(self.peak_gap, j[2])
        basis = callbacks(sample, core, self.population, t, self.masses)
        articulations(sample, core, basis)
        for i, (m, joint, actuator, cap, target) in enumerate(zip(sample["motors"], core["joints"],
                core["actuators"], p["godot_caps"], words, strict=True)):
            limits = [permitted_limit(-joint["upper_limit_rad"], False),
                      permitted_limit(-joint["lower_limit_rad"], True)]
            require(m["id"] == joint["joint_id"] == actuator["joint_id"] and m["enabled"] is True
                    and m["limits"] == limits and m["velocity"] == target and m["cap"] == cap
                    and ("solver" in m) == bool(t), "Changed motor envelope")
            if not t:
                continue
            stamp, seq, signed, bound, *_ = read_budget(m["solver"], i, joint, actuator, m, target, cap, DT, 5, impulse)
            if self.stamp is None:
                self.stamp = stamp
            if t == 1:
                self.initial[i] = seq
            require(stamp == seq == t, "Motor clock skipped or active before command zero")
            self.maximum[i] = max(self.maximum[i], abs(signed)/bound)
            self.nonzero[i] += int(signed != 0.)
        prior = self.prior
        self.prior = [(body["p"],body["v"][1],r) for body,r in zip(sample["bodies"],basis,strict=True)]
        self.index += 1
        if not t:
            self.levels = verify_start(p, dict(sample, points=[]))
            return [], []
        data = sample["contacts"]
        load, points, touches = solved(data, self.stamp+t-1, self.population, self.ids)
        self.ledger.append(transport(sample, prior, self.population))
        self.count += len(data["frames"]["points"])
        if not self.touches or self.touches[-1][1] != touches:
            self.touches.append([t, touches])
        return load, points

    def accept(self, frame, tick, reply, receipt):
        require(frame["tick"] == tick and frame["consumed_reply_sha256"] == receipt
                and ((not tick and reply is None and not receipt)
                     or (tick and reply["tick"] == tick-1 and len(receipt) == 64)),
                "Incorrect landing sequence")
        self.block(frame, tick, [0]*8 if not tick else reply["words"], receipt)

    def block(self, frame, tick, words, receipt):
        seq = frame["samples"]
        require(len(seq) == (5 if tick else 1) and self.index == (5*tick-4 if tick else 0)
                and set(frame) == {"tick","consumed_reply_sha256","samples"}, "Incomplete 600 Hz block")
        return [self.solve(s, words, receipt) for s in seq]

    def finish(self):
        require(self.index == 1321 and self.clock is not None and self.levels and self.stamp is not None
                and self.count and self.touches and min(self.initial) > 0 and max(self.maximum) <= 1.,
                "Missing Jolt drop evidence")
        balance = summary(self.ledger, self.p["morphology"]["morphology_spec"], self.masses)
        return dict(clearance=self.levels, balance=balance, monitor=dict(first_frame=self.clock, first_space=self.stamp,
                    first_motor=self.initial, maximum_fractions=self.maximum, nonzero=self.nonzero,
                    contacts=self.count, touches=self.touches, maximum_gap=self.peak_gap))
