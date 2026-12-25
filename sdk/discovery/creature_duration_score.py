"""Evaluate the three predeclared clocks and both warning horizons without selecting runs."""

from collections import Counter
import math

from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import population
import creature_stride_duration as plan

CLOCKS = ((520, "screen_end", 181), (1440, "reference_end", 520), (1680, "end", 1440))


def rehearse(file, bindings, protocol=plan):
    c = protocol.expanded(file)
    roles = protocol.panel(file)[2]
    protocol.validate_bindings(bindings, roles)
    for clock, _, _ in CLOCKS:
        m = dict(minimum_height_m=.35, torso_contact_steps=0, safe_no_actuation_steps=0, ground_contact_steps=1,
                 nonzero_force_steps=1, forward_displacement_m=.4, lateral_displacement_m=.01)
        source = [dict(m, maximum_tilt_rad=.6 if i % 2 else .61) for i in range(len(roles))]
        results = population.episode_results(dict(c, outer_steps=clock), source, bindings, roles, c["selection"])
        require(all(r["eligible"] is bool(i % 2) for i, r in enumerate(results)), "Duration eligibility rehearsal")


def validate(proof, role):
    required = {"cell_id", "start", "screen_end", "reference_end", "end", "checked", "changed",
                "first_crossing", "peak_excess", "crossed_samples", "warning", "events"}
    require(set(proof) == required and proof["cell_id"] == role["cell_id"]
            and same_bits(proof["checked"], list(plan.PROBES)), "Missing duration proof")
    ticks = proof["changed"]
    require(type(ticks) is list and all(type(t) is int and t in plan.PROBES[1:] for t in ticks)
            and ticks == sorted(set(ticks)) and (role["index"] is not None or not ticks), "Wrong delivery clock")
    for k in ("start", "screen_end", "reference_end", "end"):
        require(type(proof[k]) is list and len(proof[k]) == 2 and all(
            type(v) in (int, float) and math.isfinite(v) for v in proof[k]), "Bad duration endpoint")
    n, first, peak = proof["crossed_samples"], proof["first_crossing"], proof["peak_excess"]
    require(type(n) is int and 0 <= n <= 8400 and type(peak) in (int, float) and math.isfinite(peak)
            and (first is None and n == peak == 0 or type(first) is int and 1 <= first <= 8401-n
                 and n > 0 and peak > 0), "Impossible joint count")
    warning, events = proof["warning"], proof["events"]
    require(warning is None or type(warning) is int and 184 <= warning < 1680, "Bad duration alert")
    require(type(events) is dict and not set(events)-{"height", "torso_contact", "tilt", "safe_no_actuation"}
            and all(type(x) is int and 1 <= x <= 8400 for x in events.values()), "Bad duration veto clocks")


def timing(proof, clock, eligible):
    at = proof["warning"]
    alert = at if at is not None and at < clock else None
    events = dict(proof["events"])
    if proof["first_crossing"] is not None:
        events["joint"] = proof["first_crossing"]
    first = min((i for i in events.values() if i <= 5*clock), default=None)
    lead = first - 5*alert if first is not None and alert is not None else None
    if first is not None:
        status = "absent" if alert is None else "timely" if lead >= 60 else "late"
    elif eligible:
        status = "quiet" if alert is None else "extra"
    else:
        status = "unresolved"
    return dict(warning=alert, first=first, lead=lead, outcome=status,
                causes=sorted(k for k, v in events.items() if v == first))


def measure(file, bindings, proofs, metrics):
    require(file in plan.FILES and set(metrics) == {520, 1440, 1680}, "Missing duration horizon or ungraded pilot")
    c = plan.expanded(file)
    roles = plan.panel(file)[2]
    plan.validate_bindings(bindings, roles)
    out = []
    for r, b, p in zip(roles, bindings, proofs, strict=True):
        validate(p, r)
        out.append(dict(r, proof=p, descriptor_sha256=b["descriptor_sha256"], body_shape_sha256=b["body_shape_sha256"],
                        windows={}))
    prev = 0
    for clock, key, low in CLOCKS:
        graded = population.episode_results(dict(c, outer_steps=clock), metrics[clock], bindings, roles, c["selection"])
        for row, result in zip(out, graded, strict=True):
            p, m, codes = row["proof"], result["metrics"], result["failure_codes"]
            require(p[key] == [m["forward_displacement_m"], m["lateral_displacement_m"]], "Wrong duration endpoint")
            require({k for k,v in p["events"].items() if v <= 5*clock} ==
                    set(codes)-{"no_actuator_force", "no_ground_contact"}, "Inconsistent duration veto")
            if prev:
                prior = row["windows"][str(prev)]["metrics"]
                require(m["minimum_height_m"] <= prior["minimum_height_m"]
                        and m["maximum_tilt_rad"] >= prior["maximum_tilt_rad"]
                        and all(0 <= m[k]-prior[k] <= (clock-prev)*(1 if k == "safe_no_actuation_steps" else 5)
                                for k in m if k.endswith("_steps")), "Inconsistent duration prefixes")
            dx, dy = [a-b for a,b in zip(p[key], p["start"], strict=True)]
            joint = p["first_crossing"] is not None and p["first_crossing"] <= clock*5
            clean = result["eligible"] and not joint
            advancing = dx > 0. and p[key][0] > 0.
            row["windows"][str(clock)] = dict(
                metrics=m, eligible=result["eligible"], failure_codes=codes, velocity_error_m_s=result["velocity_error_m_s"],
                joint=joint, walking=clean and advancing, moving=advancing, distance=dx, lateral=dy,
                delivered=any(low <= t < clock for t in p["changed"]), timing=timing(p, clock, clean and advancing))
        prev = clock
    return out


def assess(file, rows):
    require(file in plan.FILES and len(rows) == 18, "Incomplete duration owner")
    for row, role in zip(rows, plan.panel(file)[2], strict=True):
        require(same_bits({k:row[k] for k in role}, role), "Mixed duration roles")
    windows = {}
    for key in ("520", "1440", "1680"):
        results = []
        for sign in (0, 1):
            control, active = [[r["windows"][key] for r in rows if r["start"] == sign and r["arm"] == arm]
                               for arm in ("rise_mid","candidate")]
            require(len(control) == 6 and len(active) == 3, "Missing duration pair")
            matched = all(r["walking"] for r in control)
            best = max(r["distance"] for r in control) if matched else None
            wins = [matched and r["walking"] and r["delivered"] and r["distance"] > best for r in active]
            results.append(dict(sign=sign, controls=sum(r["walking"] for r in control),
                                walks=sum(r["walking"] for r in active), best=best, wins=wins, gain=all(wins)))
        windows[key] = results
    return dict(body=plan.FILES[file], windows=windows,
                retained=all(x["gain"] for result in windows.values() for x in result))


def warning_panel(rows):
    require(len(rows) == 72 and len({r["cell_id"] for r in rows}) == 72, "Incomplete warning panel")
    counts, exposures = {}, []
    for arm, n in (("candidate", 24), ("rise_mid", 48)):
        group = [r for r in rows if r["arm"] == arm]
        require(len(group) == n, "Wrong duration warning arm")
        counts[arm] = {k:dict(Counter(r["windows"][k]["timing"]["outcome"] for r in group))
                       for k in ("1440", "1680")}
    for r in rows:
        before, after = [r["windows"][k]["timing"] for k in ("1440","1680")]
        if before["outcome"] == "extra":
            require(after["warning"] == before["warning"] and (after["first"] is None or after["first"] > 7200),
                    "Earlier warning disappeared")
            exposures.append(dict(cell_id=r["cell_id"], body=r["body"], arm=r["arm"], start=r["start"],
                                  warning=before["warning"], first=after["first"], lead=after["lead"]))
    candidates = [x for x in exposures if x["arm"] == "candidate"]
    covered = {0, 1}.issubset({x["body"] for x in candidates})
    return dict(counts=counts, extras=exposures, both_exposed=covered,
                all_followed=covered and all(x["first"] is not None for x in candidates),
                separated=set(counts["candidate"]["1680"]).issubset({"quiet", "timely"}))


def summarize(groups):
    require(list(groups) == list(plan.FILES), "Duration order or missing owner")
    result, all_rows = [], []
    for file, rows in groups.items():
        bindings = [{k:r[k] for k in ("cell_id","profile_id","descriptor_sha256","body_shape_sha256")} for r in rows]
        for b in bindings:
            b["candidate_id"] = b.pop("profile_id")
        measured = measure(file, bindings, [r["proof"] for r in rows],
                           {c:[r["windows"][str(c)]["metrics"] for r in rows] for c,_,_ in CLOCKS})
        require(same_bits(measured, rows), "Altered duration scores")
        result.append(assess(file, rows))
        all_rows.extend(rows)
    retained = [d["body"] for d in result if d["retained"]]
    return dict(by_body=result, retained=retained, all_prior={0,12,23}.issubset(retained),
                warning=warning_panel(all_rows))
