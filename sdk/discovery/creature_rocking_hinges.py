"""Bound held motor compatibility of a load redistribution on measured paths.

The numeric program proposes targets and prices. Only rational inequalities
on the frozen states decide a case. There is no simulation in this module.
"""

from fractions import Fraction as Q
import math

import numpy as np
from scipy.optimize import linprog

from creature_hinge_sources import (EPS, GEOMETRY, SCALE, ARMS, SCOPE, DENIED, finite, require, inputs,
                                    history, case_id, sha, canonical)

OPTIONS = dict(presolve=True, maxiter=20000, primal_feasibility_tolerance=1e-10,
               dual_feasibility_tolerance=1e-10)
J = range(8)
T = range(5)


def add(x, y, factor=1.):
    return [a+factor*b for a, b in zip(x, y, strict=True)]


def cross(x, y):
    return [x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0]]


def rotate(q, x):
    c = cross(q[1:], x)
    return add(add(x, c, 2*q[0]), cross(q[1:], c), 2.)


def orientation(a, b):
    real = a[0]*b[0]-math.fsum(x*y for x, y in zip(a[1:], b[1:], strict=True))
    return [real] + add(add(cross(a[1:], b[1:]), b[1:], a[0]), a[1:], b[0])


def geometry(layout, q):
    bodies = [(q[:3], q[3:7], [])]
    for j, (parent, offset, anchor, axis) in enumerate(layout[1:]):
        origin, attitude, joints = bodies[parent]
        at = add(origin, rotate(attitude, add(offset, anchor)))
        angle = q[7+j]/2.
        relative = [math.cos(angle)] + [x*math.sin(angle) for x in axis]
        rot = orientation(attitude, relative)
        bodies.append((add(at, rotate(rot, anchor), -1), rot, joints+[(j, at, rotate(attitude, axis))]))
    basis = [[float(i == k) for i in range(3)] for k in range(3)]

    def jacobian(body, point):
        columns = basis + [cross(rotate(q[3:7], e), add(point, q[:3], -1)) for e in basis] + [[0.]*3 for _ in J]
        for j, pivot, axis in bodies[body][2]:
            columns[6+j] = cross(axis, add(point, pivot, -1))
        return columns
    return jacobian


def dot(a, b):
    return sum((x*y for x, y in zip(a, b, strict=True) if x and y), Q(0))


def delta(c, j, t, u):
    sample = c.frames[t]
    return max(-c.cap[j], min(c.cap[j], 10*(u-sample.rate[j])))-sample.force[j]


def wide(frame):
    # At fixed total force, the L1 change cannot exceed twice that total.
    return EPS + 2*GEOMETRY*sum(p.free for p in frame.points)


def knots(c, j):
    """A necessary interval for one target, followed by all its torque breakpoints."""
    lo, hi = -c.speed[j], c.speed[j]
    cuts = set()
    for t, f in enumerate(c.frames):
        rate = f.rate[j]
        cuts.update((rate-c.cap[j]/10, rate+c.cap[j]/10))
        moments = [p.moment[j] for p in f.points] or [Q(0)]
        current = sum(p.free*p.moment[j] for p in f.points) + f.force[j]
        load = sum(p.free for p in f.points)
        low = current-load*max(moments)-wide(f)
        high = current-load*min(moments)+wide(f)
        if low > -c.cap[j]:
            lo = max(lo, rate+low/10)
        if high < c.cap[j]:
            hi = min(hi, rate+high/10)
    require(lo <= c.targets[j] <= hi, "Lost unchanged motor in reach interval")
    return sorted({lo, hi, *(x for x in cuts if lo < x < hi)})


def around(cuts, value):
    if len(cuts) == 1:
        return cuts
    pivot = min(max(value, cuts[0]), cuts[-1])
    a, b = next((a, b) for a, b in zip(cuts, cuts[1:]) if a <= pivot <= b)
    return [a, b]


def prices(c, lambdas, hinge, separate):
    """A certificate for any finite prices. No numerical optimality claim is needed."""
    require(len(lambdas) == len(hinge) == 5 and all(x >= 0 for x in lambdas), "Bad power prices")
    bound = Q(0)
    for t, f in enumerate(c.frames):
        reduced = [p.arm-lambdas[t]*p.speed-dot(hinge[t], p.moment) for p in f.points]
        peak = max(reduced, default=Q(0))
        bound += sum(p.free*(peak-r) for p, r in zip(f.points, reduced, strict=True))
        bound += wide(f)*sum(map(abs, hinge[t]))
    for j in J:
        if separate:
            bound += sum(max(-hinge[t][j]*delta(c, j, t, u) for u in (-c.speed[j], c.speed[j])) for t in T)
        else:
            bound += max(sum(-hinge[t][j]*delta(c, j, t, u) for t in T) for u in knots(c, j))
    require(bound >= 0, "Dual excludes unchanged solution")
    return bound


def power_bound(f):
    """Enumerate the vertices of the one-constraint normal allocation."""
    total = sum(p.free for p in f.points)
    if not total:
        require(f.power_max == 0, "Positive impulse without movable support")
        return Q(0)
    old = sum(p.arm*p.free for p in f.points)
    max_power = sum(p.speed*p.free for p in f.points)
    values = [p.arm*total for p in f.points if p.speed*total <= max_power]
    for a in f.points:
        for b in f.points:
            if a.speed*total < max_power < b.speed*total:
                r = (max_power-a.speed*total)/(b.speed-a.speed)
                values.append((total-r)*a.arm+r*b.arm)
    require(max(values)-old == f.power_max >= 0, "Previous power bound disagrees")
    return f.power_max


def repair(f, raw):
    """Use exact shares and move any power surplus toward a minimum-speed point."""
    available = sum(p.free for p in f.points)
    shares = [max(Q(x), Q(0)) for x in finite(raw, len(f.points))]
    if not available or not sum(shares):
        return [p.free for p in f.points]
    ratio = available/sum(shares)
    shares = [x*ratio for x in shares]
    energy = sum(x*p.speed for x, p in zip(shares, f.points, strict=True))
    old = sum(p.speed*p.free for p in f.points)
    if energy > old:
        slow = min(range(len(f.points)), key=lambda i: f.points[i].speed)
        part = (energy-old)/(energy-available*f.points[slow].speed)
        shares = [x*(1-part) for x in shares]
        shares[slow] += part*available
    return shares


def witness(c, values, loads):
    require(len(loads) == 5, "Incomplete trial")
    u = [Q(v) for v in finite(values, 8)]
    if any(abs(u[j]) > c.speed[j] for j in J):
        return "speed", None
    gain = Q(0)
    for t, (f, raw) in enumerate(zip(c.frames, loads, strict=True)):
        x = repair(f, raw)
        diff = [y-p.free for y, p in zip(x, f.points, strict=True)]
        require(not sum(diff) and all(y >= 0 for y in x)
                and dot(diff, (p.speed for p in f.points)) <= 0, "Normal assignment invalid")
        gain += dot(diff, (p.arm for p in f.points))
        uncertainty = GEOMETRY*sum(map(abs, diff))
        for j in J:
            balance = delta(c, j, t, u[j])+dot(diff, (p.moment[j] for p in f.points))
            if abs(balance)+uncertainty > EPS:
                return f"hinge_{t}_{j}", None
    return "valid", gain


def propose(c, mode, table):
    """Generate prices or a candidate, using one common set of weights per held hinge."""
    separate = mode == "instant"
    numeric = mode in ("instant", "relaxed")
    rows = []
    cursor = 0
    for f in c.frames:
        rows.append(slice(cursor, cursor+len(f.points)))
        cursor += len(f.points)
    weights = []
    if not separate:
        for piece in table:
            weights.append(slice(cursor, cursor+len(piece)))
            cursor += len(piece)
    if not cursor:
        return dict(mode=mode, status="empty", iterations=0)
    eq = np.zeros((len(rows)+len(weights), cursor))
    rhs = np.ones(len(eq))
    ub = np.zeros((85, cursor))
    ceilings = np.zeros(len(ub))
    objective = np.zeros(cursor)
    for j, s in enumerate(weights):
        eq[5+j, s] = 1.
    for t, (s, f) in enumerate(zip(rows, c.frames, strict=True)):
        eq[t, s], rhs[t] = 1., float(sum(p.free for p in f.points))
        objective[s] = [-float(p.arm) for p in f.points]
        ub[t, s] = [float(p.speed) for p in f.points]
        ceilings[t] = float(sum(p.speed*p.free for p in f.points))
        slack = wide(f) if numeric else EPS/4
        for j in J:
            k = 5+t*8+j
            ub[k, s] = [float(p.moment[j]) for p in f.points]
            current = sum(p.moment[j]*p.free for p in f.points)
            if not separate:
                ub[k, weights[j]] = [float(delta(c, j, t, u)) for u in table[j]]
            ub[k+40] = -ub[k]
            lower = delta(c, j, t, -c.speed[j]) if separate else 0
            upper = delta(c, j, t, c.speed[j]) if separate else 0
            ceilings[k], ceilings[k+40] = float(current+slack-lower), float(slack-current+upper)
    fit = linprog(objective, A_ub=ub, b_ub=ceilings, A_eq=eq, b_eq=rhs, bounds=(0., None),
                  method="highs-ds", options=OPTIONS)
    out = dict(mode=mode, status=int(fit.status), iterations=int(fit.nit or 0))
    if not fit.success:
        out.update(message=str(fit.message))
        return out
    out.update(objective=float(fit.fun))
    if numeric:
        multipliers = -fit.ineqlin.marginals
        out.update(power=np.maximum(0., multipliers[:5]).tolist(),
                   hinge=(multipliers[5:45]-multipliers[45:]).reshape((5, 8)).tolist())
    if not separate:
        targets = []
        for j, s in enumerate(weights):
            raw = math.fsum(float(u)*float(y) for u, y in zip(table[j], fit.x[s], strict=True))
            targets.append(min(float(c.speed[j]), max(-float(c.speed[j]), raw)))
        out.update(targets=targets, residuals=[fit.x[s].tolist() for s in rows])
    return out


def proposals(c):
    table = [knots(c, j) for j in J]
    relaxed = propose(c, "relaxed", table)
    attempts = [propose(c, "instant", None), relaxed]
    original = [around(table[j], c.targets[j]) for j in J]
    attempts.append(propose(c, "current", original))
    if "targets" in relaxed:
        adjacent = [around(table[j], Q(relaxed["targets"][j])) for j in J]
        if adjacent != original:
            attempts.append(propose(c, "adjacent", adjacent))
    return attempts


def units(gain, upper=False):
    scaled = gain*SCALE/600
    return math.ceil(scaled) if upper else math.floor(scaled)


def solve(c):
    require(len(c.frames) == 5, "Partial command")
    cap = sum(power_bound(f) for f in c.frames)
    values = proposals(c)
    held = instant = cap
    best, selected = Q(0), "unchanged"
    for v in values:
        if v["mode"] in ("instant", "relaxed"):
            lam = list(map(Q, finite(v.get("power", [0]*5), 5)))
            h = [list(map(Q, finite(row, 8))) for row in v.get("hinge", [[0]*8]*5)]
            if v["mode"] == "instant":
                instant = min(instant, prices(c, lam, h, True))
            else:
                held = min(held, prices(c, lam, h, False))
        if "targets" in v:
            reason, earned = witness(c, v["targets"], v["residuals"])
            v["outcome"] = reason
            v["lower_units"] = None if earned is None else units(earned)
            if earned is not None and earned > best:
                best, selected = earned, v["mode"]
    held = min(held, instant)
    require(0 <= best <= held <= instant <= cap, "Contradictory bounds")
    bounds = [units(best), units(held, True), units(instant, True), units(cap, True)]
    geometry_rows = [[[float(v) for v in p.moment] for p in f.points] for f in c.frames]
    return dict(first=c.start, moments=geometry_rows, proposals=values, selected=selected, bounds=bounds)


def windows(blocks, reports):
    require(len(blocks) == len(reports) == 72, "Incomplete history")
    windows = []
    for offset in (0, 60):
        old = sum(f.baseline for c in blocks[offset:] for f in c.frames)
        additions = [Q(sum(r["bounds"][i] for r in reports[offset:]), SCALE) for i in range(4)]
        cover = [v > EPS and old+v > EPS for v in additions]
        windows.append(dict(solves=5*(72-offset), old=float(old), gains=list(map(float, additions)),
                            impulses=[float(old+v) for v in additions], passes=cover))
    passing = [all(window["passes"][i] for window in windows) for i in range(4)]
    verdict = "witness" if passing[0] else "open" if passing[1] else "excluded"
    return dict(windows=windows, passes=passing, verdict=verdict,
                improved=sum(r["bounds"][0] > 0 for r in reports),
                first_restricted=next((r["first"] for r in reports if r["bounds"][1] < r["bounds"][3]), None))


def tally(scores):
    counts = {}
    for arm in ARMS:
        values = [v for key, v in scores.items() if f"_{arm}_" in key]
        require(len(values) == 8, "Missing signed history")
        counts[arm] = {label: sum(row["verdict"] == label for row in values)
                       for label in ("witness", "open", "excluded")}
        counts[arm]["instant_excluded"] = sum(not row["passes"][2] for row in values)
    main = counts["counter"]
    branch = "posture" if main["excluded"] else "tighten" if main["open"] else "causality"
    return dict(counts=counts, next=branch, cases=scores)


def primary(archive):
    base, inv, source, cases, keys = inputs(archive)
    traces, scores = {}, {}
    for key in keys:
        name = case_id(key)
        blocks = history(base, inv, source, cases, key, geometry)
        data = [solve(c) for c in blocks]
        traces[name] = data
        scores[name] = windows(blocks, data)
    return dict(ok=True, ledger_scope=SCOPE, measured=traces, measured_sha256=sha(canonical(traces)),
                decision=tally(scores), world_build_count=0, solver_steps=0, **{k: False for k in DENIED})
