"""Independently verify hinge assignments, contact prices and both impulse windows.

This reader needs no optimization library. It rebuilds the point Jacobians
by rotations and tests certificates as rational inequalities.
"""

from dataclasses import replace
from fractions import Fraction as R
import math

import numpy as np

from creature_hinge_sources import (EPS, GEOMETRY, SCALE, ARMS, SCOPE, DENIED, finite, require, inputs,
                                    history, case_id, sha, canonical)


def skew(v):
    x, y, z = v
    return np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])


def geometry(layout, q):
    eye = np.eye(3)
    w = skew(q[4:7])
    root = eye + 2.*(q[3]*w + w@w)
    centers = [np.asarray(q[:3])]
    matrices, axes, anchors = [root], [], []
    for n, (parent, shift, offset, unit) in enumerate(layout[1:]):
        parent_axes = matrices[parent]
        anchors.append(centers[parent] + parent_axes@(np.array(shift)+offset))
        axes.append(parent_axes@unit)
        a = skew(unit)
        angle = q[n+7]
        m = parent_axes@(eye+math.sin(angle)*a+(1.-math.cos(angle))*(a@a))
        matrices.append(m)
        centers.append(anchors[-1]-m@offset)

    def at(body, p):
        j = np.zeros((3, 14))
        j[:, :3] = eye
        j[:, 3:6] = -skew(np.asarray(p)-centers[0])@root
        while body:
            j[:, body+5] = skew(anchors[body-1]-p)@axes[body-1]
            body = layout[body][0]
        return j.T.tolist()

    return at


def agreed(block, anchors):
    require(len(anchors) == len(block.frames) == 5, "Unexpected solve count")
    frames = []
    for frame, table in zip(block.frames, anchors, strict=True):
        points = []
        for point, column in zip(frame.points, table, strict=True):
            actual = tuple(map(R, finite(column, 8)))
            require(max(abs(a-b) for a, b in zip(point.moment, actual, strict=True)) <= GEOMETRY,
                    "Hinge moment disagrees")
            points.append(replace(point, moment=actual))
        frames.append(replace(frame, points=tuple(points)))
    return replace(block, frames=tuple(frames))


def power_limit(f):
    # Price vertical power. Slope changes occur only at intersections of two sites.
    sites = f.points
    if not sites:
        require(not f.power_max, "No loaded points")
        return R(0)
    prices = {R(0)}
    for a in sites:
        for b in sites:
            if a.speed > b.speed and a.arm > b.arm:
                prices.add((a.arm-b.arm)/(a.speed-b.speed))
    calculated = []
    for price in prices:
        intercept = max(p.arm-price*p.speed for p in sites)
        calculated.append(sum((intercept+price*p.speed-p.arm)*p.free for p in sites))
    require(min(calculated) == f.power_max >= 0, "Power optimum disagrees")
    return f.power_max


def force(c, j, sample, speed):
    cap = c.cap[j]
    raw = 10*speed-10*sample.rate[j]
    return -cap if raw < -cap else cap if raw > cap else raw


def support(f, j, s):
    # Supremum of s times the contact change, including a zero original state.
    maximum = max((s*p.moment[j] for p in f.points), default=R(0))
    return sum((maximum-s*p.moment[j])*p.free for p in f.points)


def residual(f):
    return EPS + sum(2*GEOMETRY*p.free for p in f.points)


def envelope(c, j, rates, instantaneous):
    lo, hi = -c.speed[j], c.speed[j]
    if instantaneous:
        return sum(max(r*(f.force[j]-force(c, j, f, x)) for x in (lo, hi))
                   for r, f in zip(rates, c.frames, strict=True))
    candidates = []
    for row in c.frames:
        minimum = row.force[j]-support(row, j, 1)-residual(row)
        maximum = row.force[j]+support(row, j, -1)+residual(row)
        if minimum > -c.cap[j]:
            lo = max(lo, (10*row.rate[j]+minimum)/10)
        if maximum < c.cap[j]:
            hi = min(hi, (10*row.rate[j]+maximum)/10)
        candidates.extend((row.rate[j]+c.cap[j]/10, row.rate[j]-c.cap[j]/10))
    require(lo <= c.targets[j] <= hi, "No original target in interval")
    values = []
    for x in [lo, hi, *candidates]:
        if lo <= x <= hi:
            values.append(sum(r*(f.force[j]-force(c, j, f, x)) for f, r in zip(c.frames, rates, strict=True)))
    return max(values)


def certify(c, attempt, instant):
    if attempt["status"] == 0:
        power = list(map(R, finite(attempt["power"], 5)))
        columns = [list(map(R, finite(v, 8))) for v in attempt["hinge"]]
    else:
        require("power" not in attempt and "hinge" not in attempt, "Missing price provenance")
        power, columns = [R(0)]*5, [[R(0)]*8 for _ in range(5)]
    require(min(power) >= 0 and len(columns) == 5, "Invalid support price")
    total = R(0)
    for f, p, h in zip(c.frames, power, columns, strict=True):
        total += residual(f)*sum(abs(v) for v in h)
        for previous in f.points:
            # Compare every possible destination against this source, allowing
            # arbitrary splitting. The best destination sets the bound.
            def reward(dest):
                movement = dest.arm-previous.arm - p*(dest.speed-previous.speed)
                return movement-sum(r*(m-n) for r, m, n in zip(h, dest.moment, previous.moment, strict=True))
            total += previous.free*max(reward(dest) for dest in f.points)
    for j, values in enumerate(zip(*columns, strict=True)):
        total += envelope(c, j, values, instant)
    require(total >= 0, "Upper below baseline")
    return total


def transfer(frame, raw):
    n = [p.free for p in frame.points]
    values = [R(y) if y > 0 else R(0) for y in finite(raw, len(n))]
    mass = sum(n)
    norm = sum(values)
    if not mass or not norm:
        return [R(0)]*len(n)
    change = [mass*v/norm-x for v, x in zip(values, n, strict=True)]
    speeds = [q.speed for q in frame.points]
    power = sum(v*y for v, y in zip(speeds, change, strict=True))
    if power > 0:
        k = speeds.index(min(speeds))
        reserve = sum((v-speeds[k])*x for v, x in zip(speeds, n, strict=True))
        for i in range(len(n)):
            change[i] = (reserve*change[i]+power*((mass if i == k else 0)-n[i]))/(power+reserve)
    require(not sum(change) and all(dx >= -x for dx, x in zip(change, n, strict=True))
            and sum(v*y for v, y in zip(speeds, change, strict=True)) <= 0, "Load or power contradiction")
    return change


def earned(c, guess):
    target = tuple(map(R, finite(guess["targets"], 8)))
    if any(abs(u) > b for u, b in zip(target, c.speed, strict=True)):
        return "speed", None
    result = R(0)
    require(len(guess["residuals"]) == 5, "Incomplete witness")
    for t, (f, raw) in enumerate(zip(c.frames, guess["residuals"], strict=True)):
        change = transfer(f, raw)
        for j, u in enumerate(target):
            gap = force(c, j, f, u) - f.force[j]
            lower, upper = gap, gap
            for site, amount in zip(f.points, change, strict=True):
                lower += site.moment[j]*amount-GEOMETRY*abs(amount)
                upper += site.moment[j]*amount+GEOMETRY*abs(amount)
            if lower < -EPS or upper > EPS:
                return f"hinge_{t}_{j}", None
        result += sum(site.arm*amount for site, amount in zip(f.points, change, strict=True))
    return "valid", result


def evaluate(block, doc):
    require(block.start == doc["first"] and block.start % 5 == 1, "Shifted clock")
    c = agreed(block, doc["moments"])
    values = doc["proposals"]
    names = [v["mode"] for v in values]
    require(names in (["instant", "relaxed", "current"], ["instant", "relaxed", "current", "adjacent"]),
            "Incomplete numerical record")
    candidates = {"unchanged": R(0)}
    for k, v in enumerate(values):
        status = v["status"]
        require(status == "empty" or (type(status) is int and status in range(5)), "Bad solver status")
        require(type(v["iterations"]) is int and 0 <= v["iterations"] <= 20000, "Solver iteration budget")
        if status != 0:
            require("targets" not in v and "residuals" not in v and "outcome" not in v
                    and "objective" not in v and (status == "empty" or v["message"]), "Unverified proposal")
            continue
        require(math.isfinite(v["objective"]), "Bad numerical objective")
        if k:
            why, gain = earned(c, v)
            units = None if gain is None else gain*SCALE//600
            require(why == v["outcome"] and v["lower_units"] == units, "Witness verdict disagrees")
            if gain is not None:
                candidates[v["mode"]] = gain
    cap = sum(map(power_limit, c.frames))
    instant = min(certify(c, values[0], True), cap)
    held = min(certify(c, values[1], False), instant)
    winner = max(candidates, key=candidates.get)
    gain = candidates[winner]
    bounds = [gain*SCALE//600] + [-((-bound*SCALE)//600) for bound in (held, instant, cap)]
    require(gain <= held and doc["selected"] == winner and all(type(x) is int for x in doc["bounds"])
            and bounds == doc["bounds"], "Invalid interval or witness selection")
    return bounds


def score(blocks, records):
    require(len(blocks) == len(records) == 72, "Partial path")
    bounds = [evaluate(b, r) for b, r in zip(blocks, records, strict=True)]
    checks = []
    passes = [True]*4
    for n in (72, 12):
        old = sum(state.baseline for b in blocks[-n:] for state in b.frames)
        increments = [R(sum(col), SCALE) for col in zip(*bounds[-n:], strict=True)]
        totals = [old+v for v in increments]
        keep = [min(x, y) > EPS for x, y in zip(increments, totals, strict=True)]
        passes = [x and y for x, y in zip(passes, keep, strict=True)]
        checks.append(dict(solves=5*n, old=float(old), gains=list(map(float, increments)),
                           impulses=list(map(float, totals)), passes=keep))
    verdict = "excluded" if not passes[1] else "witness" if passes[0] else "open"
    restricted = [b.start for b, row in zip(blocks, bounds, strict=True) if row[1] != row[3]]
    return dict(windows=checks, passes=passes, verdict=verdict,
                improved=sum(bool(row[0]) for row in bounds), first_restricted=min(restricted, default=None))


def verify(archive, proof):
    require(proof["ok"] and proof["ledger_scope"] == SCOPE and proof["world_build_count"] == proof["solver_steps"] == 0
            and all(proof[k] is False for k in DENIED), "Wrong evidence scope")
    raw = proof["measured"]
    base, inv, report, cases, keys = inputs(archive)
    require(set(raw) == set(cases) and proof["measured_sha256"] == sha(canonical(raw)), "Wrong witness inventory")
    counts = {arm: dict(witness=0, open=0, excluded=0, instant_excluded=0) for arm in ARMS}
    scores = {}
    for key in reversed(keys):
        name = case_id(key)
        path = history(base, inv, report, cases, key, geometry)
        result = score(path, raw[name])
        counts[key[-1]][result["verdict"]] += 1
        counts[key[-1]]["instant_excluded"] += int(not result["passes"][2])
        scores[name] = result
    primary = counts["counter"]
    next_action = "causality" if primary["witness"] == 8 else "posture" if primary["excluded"] else "tighten"
    decision = dict(counts=counts, cases=scores, next=next_action)
    require(canonical(proof["decision"]) == canonical(decision), "Independent assessment disagrees")
    return dict(ok=True, agreement=True, decision=decision, measured_sha256=proof["measured_sha256"],
                ledger_scope=SCOPE, world_build_count=0, solver_steps=0, histories=32,
                commands=2304, solves_checked=11520, hinge_checks=92160, **{k: False for k in DENIED})
