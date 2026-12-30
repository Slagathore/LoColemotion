"""Streaming independent audit of newly retained CPU panel histories."""

from collections import Counter
from contextlib import ExitStack
import itertools
import json
import math
import struct

import numpy as np

from check_creature_point_history import require, encode, load, body_hash
import creature_cpu_readback as proof


def packed(values):
    return struct.pack(f"={len(values)}d", *values)


def check_motor(sample, spec):
    require(len(sample["ctrl"]) == 8 and sample["sensors"][::2] == sample["actuator_force_nm"]
            and sample["sensors"][1::2] == sample["joint_force_nm"] == sample["actuator_force_nm"]
            and sample["joint_generalized"] == [0.]*6 + sample["joint_force_nm"])
    for target, vel, gain, force, bounds in zip(sample["ctrl"], sample["before_qvel"][6:],
                                               spec["velocity_gains"], sample["actuator_force_nm"],
                                               spec["force_ranges"], strict=True):
        wanted = min(bounds[1], max(bounds[0], gain*target - gain*vel))
        require(bounds[0] <= force <= bounds[1] and math.isclose(force, wanted, abs_tol=1e-12, rel_tol=1e-12))


def completed(sample, meta, diagnostics, memory, step):
    q, v, old_time, warm = memory["previous"]
    require(sample["step"] == step and sample["stage"] == "completed_step_before_next_prepare"
            and sample["time_s"] == old_time + 1/600 and not any(sample["warnings"])
            and packed(q + v) == packed(sample["before_qpos"] + sample["before_qvel"])
            and packed(warm) == packed(sample["solver"]["before"]))
    check_motor(sample, meta["spec"])
    ground, vertical, positive, net, hit = proof.support(sample)
    health = sample["solver"]
    require([e["island"] for e in health["iterations"]] ==
            [i for i, total in enumerate(health["counts"]) if total])
    for island in health["iterations"]:
        require(len(island["iterations"]) == health["counts"][island["island"]])
    memory["residual"] = max(memory["residual"], proof.residual(diagnostics, health, sample["qfrc_constraint"]))
    top = max(health["counts"])
    memory["iterations"] = max(memory["iterations"], top)
    if top == diagnostics["iterations"]:
        memory["cap"] += 1
        memory["events"].setdefault("iteration_cap", step)
    for i, (f, x0, x1) in enumerate(zip(sample["joint_force_nm"], q[7:], sample["qpos"][7:], strict=True)):
        memory["work"][i] += f * (x1-x0)
        memory["charge"][i] += max(0., f * (x1-x0))
        if f:
            memory["motors"].add(i)
    increments = np.multiply(sample["joint_force_nm"], np.subtract(sample["qpos"][7:], q[7:]))
    memory["credit"] += float(np.maximum(0., increments).sum())
    memory["debit"] += float(np.minimum(0., increments).sum())
    for pair, w in zip(sample["contacts"], sample["world_wrench_on_geom1"], strict=True):
        a, b = pair["geom"]
        memory["impulse"][a+b] += (-w[2] if a else w[2])/600
    q, v = sample["qpos"], sample["qvel"]
    memory["previous"] = q, v, sample["time_s"], health["after"]
    body = meta["compiled"]
    height = q[2] / body["geometry"]["initial_torso_center_y_m"]
    up = 1. - 2. * (q[4]**2 + q[5]**2)
    angle = math.acos(min(1., max(-1., up)))
    speed = math.sqrt(sum(s*s for s in v[3:6]))
    out = [i for i, (x, j) in enumerate(zip(q[7:], body["morphology"]["morphology_spec"]["joints"], strict=True))
           if not j["lower_limit_rad"] <= x <= j["upper_limit_rad"]]
    if out:
        memory["cross"] += 1
        memory["events"].setdefault("crossing", dict(step=step, joints=out))
    valid = not out and ground == 15 and 1 not in hit and up >= .95 and height >= .75 and speed <= .5
    memory["dwell"] = memory["dwell"] + 1 if valid else 0
    memory["best"] = max(memory["best"], memory["dwell"])
    bearing = set()
    for z, w in zip(sample["contacts"], sample["world_wrench_on_geom1"], strict=True):
        if w[2] * (1 if z["geom"][0] == 0 else -1) > 0:
            bearing.add(max(z["geom"]))
    feet = {3, 5, 7, 9}
    for key, test in (("contact", hit), ("load", bearing), ("foot_load", feet & bearing),
                      ("torso", 1 in hit), ("stand", memory["dwell"] == 300),
                      ("actuator", any(sample["actuator_force_nm"]))):
        if test:
            memory["events"].setdefault(key, step)
    role = memory["role"]
    if role["trial"] == "landing":
        from creature_cpu_landing_readback import trace as read_transfer, verify_integrated
        verify_integrated(sample, meta["spec"], diagnostics)
        memory["landing_frame"].check(sample, memory["landing_input"] if step % 5 == 1 else None)
        read_transfer(sample, meta, memory)
        return
    if role["trial"] == "impact":
        from creature_cpu_impact_readback import trace
        trace(sample, meta, memory)
        return
    if role["trial"] in ("prepared_release", "fold", "side"):
        import creature_prepared_cpu_readback as prepared
        prepared.interval(memory, step, hit, bearing)
        if role["trial"] in ("fold", "side"):
            from creature_cpu_fold_readback import note
            note(memory, sample, bearing)
        return
    if role["trial"] in ("seek_duration", "stopping"):
        limit = 104 if role["index"] in (4, 5) else 72
        if step <= 5 * memory.get("withdraw", limit):
            hip = 2 if role["sign"] > 0 else 0
            miss = max(abs(q[i+7] - (1.44 if i == hip else -1.44 if i == hip+4 else 0.)) for i in range(8))
            memory["near"].append(dict(error=miss, step=step, up=up, feet=sorted(hit & feet),
                                         bearing=sorted(bearing & feet)))
        return
    if 300 <= step <= 540:
        memory["transfer"].append((ground, vertical, positive, net))
    memory["angles"].append(angle)
    memory["height"] = min(memory["height"], q[2])
    memory["torso"] += int(1 in hit)
    memory["ground"] += int(bool(hit))
    memory["force"] += int(any(sample["actuator_force_nm"]))
    if step in (300, 540, 720, 1440):
        memory["trajectory"][str(step)] = dict(planar=q[:2], height=q[2], tilt=angle)
    for code, failure in (("safe_no_actuation", step in memory["safe"]), ("height", q[2] < .25),
                          ("tilt", angle > .6), ("torso_contact", 1 in hit)):
        if failure:
            memory.setdefault("miss", dict(code=code, step=step))


def approaching(memory):
    points = memory["near"]
    run = best = 0
    hit = lost = None
    for z in points:
        run = 1+run if z["error"] <= .05 else 0
        best = max(best, run)
        if hit is None and run >= 5:
            hit = z["step"]
        if run == 0 and lost is None and hit is not None:
            lost = z["step"]
    role = memory["role"]
    k = role["index"]
    failures = (["terminal"] if memory["dwell"] < 300 else []) + (["joint"] if memory["cross"] else [])
    return dict(approach=dict(first_five=hit, first_exit=lost, samples=len(points), longest=best, tail=run,
                              at_hit=points[hit-1] if hit else None, closest=min(points, key=lambda z: z["error"], default=None),
                              end=points[-1] if points else None),
                candidate_index=k, brake_steps=memory["brake"], acquired=hit is not None, sign=role["sign"],
                inward=role["inward"], release=memory["withdraw"] if k in (2, 3) else None,
                seek_release=memory["withdraw"] if k in (1, 4, 5) else None, eligible=not failures, failure_codes=failures)


def walking(memory):
    m = memory
    role = m["role"]
    trials, n = m["hip"], role["decisions"]
    fails = [code for code, bad in (("height", m["height"] < .25), ("tilt", max(m["angles"]) > .6),
                                    ("torso_contact", m["torso"]), ("safe_no_actuation", m["safe"]),
                                    ("no_ground_contact", not m["ground"]), ("no_actuator_force", not m["force"]))
             if bad]
    miss = m.get("miss") or (dict(code=fails[0], step=n*5) if fails else None)
    row = dict(profile_id=role["declaration"]["profile"]["id"], minimum_height_m=m["height"],
               maximum_tilt_rad=max(m["angles"]), torso_contact_steps=m["torso"],
               safe_no_actuation_steps=len(m["safe"]), fallback=dict(m["fallback"]),
               ground_contact_steps=m["ground"], nonzero_force_steps=m["force"],
               provider_absent=m["fallback"]["provider_absent"], first_miss=miss,
               early=dict(tilt=m["angles"][299], peak=max(m["angles"][:540])),
               failure_codes=fails, eligible=not fails, reaction_samples=5*n,
               transfer=proof.transfer(m["transfer"], miss), trajectory=m["trajectory"],
               speed_clamps=m["caps"], slew_clamps=m["slew"])
    if role["index"] >= 3:
        first = trials[0][0] if trials else None
        last = trials[-1][0] if trials else None
        direction = bool(trials and (trials[0][1] - trials[0][2]) * (-1 if role["index"] == 5 else 1) > 0)
        row.update(delivered=m["knee"] == 60, hip_actions=trials,
                   hip=dict(first_tick=first, last_tick=last, decisions=len(trials),
                            first_direction=direction, all_resolved=bool(trials and m["resolved"]),
                            started=direction and m.get("first_resolved", False),
                            returned=bool(trials and last < n-1), active_ticks=[x[0] for x in trials],
                            capped=m["hip_caps"], slew=m["hip_slew"],
                            sum_rad=math.fsum(x[3] for x in trials)/120,
                            same_history_delta_rad=math.fsum(x[1]-x[2] for x in trials)/120))
    return row


def inspect(path, spec, expected):
    summary, c, meta = proof.start(path, spec)
    m = dict(role=spec, previous=(meta["initial"], meta["velocity"], 0., [0.]*14), knee=0,
             hip=[], hip_caps=0, hip_slew=0, caps=0, slew=0, resolved=True, fallback=Counter(), safe=set(),
             angles=[], height=math.inf, torso=0, ground=0, force=0, transfer=[], trajectory={},
             impulse=[0.]*10, credit=0., debit=0., iterations=0, residual=0., cap=0, dwell=0, best=0, cross=0, events={},
             nonzero=0, work=[0.]*8, charge=[0.]*8, motors=set(), near=[], brake=0)
    walking_arm = spec["trial"] == "arrival"
    prepared_arm = spec["trial"] in ("prepared_release", "fold", "side")
    if prepared_arm:
        import creature_prepared_cpu_readback as prepared
    duration = spec["decisions"]
    old = [0.]*8
    with (path / "control.jsonl").open("rb") as actions, (path / "solves.jsonl").open("rb") as solves:
        for t in range(duration):
            packet = json.loads(next(actions))
            cmd, obs = packet["command"], packet["native_observation"]
            q, v, seconds, _ = m["previous"]
            require(packed(obs["qpos"]+obs["qvel"]) == packed(q+v) and obs["time_s"] == seconds
                    and packet["outer_step"] == cmd["request"]["state"]["semantic_step"] == t
                    and cmd["binding"]["cell_id"] == summary["cell"])
            if walking_arm:
                old = proof.walk_motor(cmd, spec, t, old, m)
                if m["hip"]:
                    m.setdefault("first_resolved", m["resolved"])
            elif spec["trial"] == "landing":
                from creature_cpu_landing_readback import motor as transfer, NativeFrame
                if not t:
                    m["landing_frame"] = NativeFrame(c)
                m["landing_input"] = obs
                old = transfer(cmd, obs, spec, t, old, m, c, q)
            elif spec["trial"] == "impact":
                from creature_cpu_impact_readback import motor as brake
                old = brake(cmd, spec, t, old, m, c, q)
            elif spec["trial"] == "stopping" and spec["index"] == 5:
                from creature_cpu_stopping_readback import stopping_motor
                old = stopping_motor(cmd, spec, t, old, m, c, q)
            else:
                motor = prepared.motor if prepared_arm else proof.seek_motor
                old = motor(cmd, spec, t, old, m, c, q)
            if any(cmd["native_targets"]):
                m["events"].setdefault("control", t*5+1)
                m["nonzero"] += 1
            for j in range(5):
                sample = json.loads(next(solves))
                require(packed(sample["ctrl"]) == packed(cmd["native_targets"]))
                if not j:
                    require(encode(obs["contacts"]) == encode(sample["contacts"]))
                completed(sample, c, meta["diagnostics"], m, t*5+j+1)
        require(next(actions, None) is next(solves, None) is None)
    row = dict(spec_sha256=summary["input_sha256"], cell_id=summary["cell"], body=spec["body"],
               arm=spec["arm"], condition=spec.get("condition", 0), start=spec.get("start"), repeat=spec["repeat"],
               steps=summary["steps"], decisions=duration, first=m["events"], nonzero=m["nonzero"],
               terminal=m["dwell"], longest=m["best"], violations=m["cross"], signed_work_j=m["work"],
               joint_positive_j=m["charge"], active_motors=sorted(m["motors"]), impulses_ns=m["impulse"],
               maximum_residual=m["residual"], maximum_iterations=m["iterations"], iteration_limit_samples=m["cap"])
    if spec["trial"] == "landing":
        from creature_cpu_landing_readback import finish as finish_transfer
        row.update(finish_transfer(m))
    elif spec["trial"] == "impact":
        from creature_cpu_impact_readback import finish
        row.update(finish(m))
    else:
        row.update(prepared.finish(m) if prepared_arm else walking(m) if walking_arm else approaching(m))
    if spec["trial"] in ("fold", "side"):
        from creature_cpu_fold_readback import fold_features
        row.update(fold_features(m))
        if spec["trial"] == "side":
            row["tilt"] = spec["tilt"]
    row.update(sampled_positive_j=m["credit"], sampled_negative_j=m["debit"])
    require(encode(row) == encode(expected))
    return summary, row



def channels(r):
    return dict(state=packed(r["qpos"] + r["qvel"]), force=packed(r["actuator_force_nm"] + r["joint_force_nm"]),
                prepared=packed(r["before_qpos"] + r["before_qvel"]), control=packed(r["ctrl"]),
                warm=packed(r["solver"]["before"]), constraint=packed(r["constraint"]+r["qfrc_constraint"]),
                feet=sorted(set(max(c["geom"]) for c in r["contacts"]) & {3, 5, 7, 9}),
                geometry=encode(r["contacts"]), solver=encode(r["solver"]),
                reaction=encode([r["reactions"], r["world_wrench_on_geom1"]]))


def edge_report(paths, n):
    result = {}
    for a in range(len(paths)):
        for b in range(a+1, len(paths)):
            result[f"{a}:{b}"] = dict(motors=[None]*8, first={}, direction=[0]*8)
    for source, count in (("solves", n*5), ("control", n)):
        with ExitStack() as stack:
            streams = [stack.enter_context((p / f"{source}.jsonl").open("rb")) for p in paths]
            for pos in range(count):
                group = [json.loads(next(g)) for g in streams]
                if source == "solves":
                    require(all(v["step"] == pos + 1 and v["time_s"] == group[0]["time_s"] for v in group))
                    tick = pos + 1
                    parts = [channels(v) for v in group]
                else:
                    require(all(v["outer_step"] == pos for v in group))
                    tick = pos*5 + 1
                    parts = [dict(command=encode(v["command"]["resolution"]["ordered_commands"]),
                                  observation=encode(v["native_observation"]),
                                  request=packed(v["command"]["native_targets"])) for v in group]
                for a, b in itertools.combinations(range(len(paths)), 2):
                    edge = result[f"{a}:{b}"]
                    changes = edge["first"]
                    for field, left in parts[a].items():
                        if field not in changes and left != parts[b][field]:
                            changes[field] = tick
                    if source != "solves" or parts[a]["control"] == parts[b]["control"]:
                        continue
                    for axis, (x, y) in enumerate(zip(group[a]["ctrl"], group[b]["ctrl"], strict=True)):
                        if x == y:
                            if x or math.copysign(1, x) == math.copysign(1, y):
                                continue
                            changes.setdefault("signed_zero", tick)
                        elif edge["motors"][axis] is None:
                            changes.setdefault("numeric", tick)
                            edge["direction"][axis] = int(x < y) - int(x > y)
                            edge["motors"][axis] = tick
                        if axis != 6:
                            changes.setdefault("other6", tick)
                        if axis != 7:
                            changes.setdefault("other7", tick)
            require(all(next(k, None) is None for k in streams))
    for item in result.values():
        values = item["first"]
        onset = values.get("control")
        item["delivered"] = bool(onset and values.get("request") == values.get("numeric") == onset
                                 and (onset-1) % 5 == 0 and all(
                                     t > onset if k in ("observation", "prepared", "warm") else t >= onset
                                     for k, t in values.items()))
    return result


def grouped(role, route, rows):
    if role is proof.LANDING:
        from creature_cpu_landing_readback import groups
        yield from groups(route, rows)
    elif role is proof.IMPACT:
        stride = 4 if route else 2
        for i in range(0, len(rows), stride):
            group = sorted(rows[i:i+stride], key=lambda x: (x["repeat"], x["index"]))
            indices = [[x[k] for k in ("body", "tilt", "limb")] for x in group]
            require(len(group) == stride and indices == [indices[0]]*stride)
            yield indices[0], [v["declaration"]["cell_id"] for v in group]
    elif role in (proof.SEEK, proof.TURN, proof.STOP, proof.FOLD, proof.SIDE):
        stride = {proof.SIDE: (4, 2), proof.FOLD: (7, 5),
                   proof.TURN: (5, 4), proof.SEEK: (6, 5), proof.STOP: (8, 6)}[role][not route]
        for start in range(0, len(rows), stride):
            group = rows[start:start+stride]
            head = group[0]
            key = [head["body"], head["sign"], head["inward"]]
            if role is proof.SIDE:
                key.append(head["tilt"])
            yield key, [s["declaration"]["cell_id"] for s in group]
    else:
        for b in ((2,) if route else (2,4,19)):
            for power in ((1,) if route else (0,1)):
                for which in ((0,1) if (b+power) % 2 else (1,0)):
                    yield [b, power, which], [f"cpu_arrival_{b}_{power}_{a}_{which}" for a in range(7)]


def replicate(groups, pairs, rows):
    verified = []
    for bank in groups:
        for i, j in pairs:
            left, right = [bank["ids"][k] for k in (i, j)]
            # The controllers were freshly constructed with distinct cell ids.
            omit = {"cell_id", "arm", "spec_sha256", "repeat"}
            same = all(encode(value) == encode(rows[right][name]) for name, value in rows[left].items()
                       if name not in omit)
            verified.append(dict(left=left, right=right, first=bank["edges"][f"{i}:{j}"]["first"], grade_equal=same))
    return verified


def rebuild(folder, panel, route, report):
    from creature_cpu_verdict import verdict
    rows = panel.source_roles(route)
    count, horizon = panel.counts[not route], panel.horizons[not route]
    grades, samples = [], {}
    ids = [s["declaration"]["cell_id"] for s in rows]
    require(set(ids) == set(report["details"]) and len(ids) == count)
    for name, role in zip(ids, rows, strict=True):
        result, info = inspect(folder / name, role, report["details"][name])
        samples[name] = info
        grades.append(result)
    raw = dict(reports=grades, route=route, design_sha256=panel.expected)
    require(encode(load(folder / "worker.json")) == encode(report["decisions"]) == encode(raw))
    timing = []
    for case, members in grouped(panel, route, rows):
        edges = edge_report([folder / k for k in members], horizon)
        timing.append(dict(case=case, ids=members, edges=edges))
    require(encode(timing) == encode(report["timing"]))
    checks = ([(4, 5)] if route else []) if panel is proof.SEEK else [(0, 1), (3, 4)]
    if panel is proof.LANDING:
        checks = [(0, 7)] if route else list(zip(range(7), range(7, 14), strict=True))
    elif panel in (proof.SIDE, proof.IMPACT):
        checks = [(0, 2), (1, 3)] if route else []
    elif panel is proof.FOLD:
        checks = [(1, 5), (4, 6)] if route else []
    elif panel is proof.TURN:
        checks = [(3, 4)] if route else []
    elif panel is proof.STOP:
        checks = [(4, 6), (5, 7)] if route else []
    pairs = replicate(timing, checks, samples)
    require(encode(pairs) == encode(report["pairs"]))
    if panel is proof.LANDING:
        from creature_cpu_landing_readback import verdict as landing_verdict
        coverage, comparison = landing_verdict(route, samples, timing, pairs)
    elif panel is proof.IMPACT:
        from creature_cpu_impact_readback import verdict as impact_verdict
        coverage, comparison = impact_verdict(route, samples, timing, pairs)
    elif panel is proof.SIDE:
        from creature_cpu_side_readback import verdict as side_verdict
        coverage, comparison = side_verdict(route, samples, timing, pairs)
    elif panel is proof.FOLD:
        from creature_cpu_fold_readback import verdict as placement
        coverage, comparison = placement(route, samples, timing, pairs)
    elif panel is proof.TURN:
        from creature_prepared_cpu_readback import verdict as prepared_verdict
        coverage, comparison = prepared_verdict(route, samples, timing, pairs)
    elif panel is proof.STOP:
        from creature_cpu_stopping_readback import verdict as stopping_verdict
        coverage, comparison = stopping_verdict(route, samples, timing, pairs)
    else:
        coverage, comparison = verdict(panel, route, samples, timing, pairs)
    require(encode([coverage, comparison]) == encode([report["coverage"], report["comparison"]]))
    return dict(worlds=count, controls=count*horizon, steps=5*count*horizon, pairs=pairs,
                timing=timing, coverage=coverage, comparison=comparison, episodes=[samples[k] for k in ids],
                maximum_residual=max(s["maximum_residual"] for s in samples.values()),
                solver_cap_samples=sum(s["iteration_limit_samples"] for s in samples.values()),
                physical_acceptance_authority=False, release_authority=False, training_data_authority=False)
