"""Reconstruct signed assignments, actuations, alerts, vetoes and travel through step 8400."""

from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from unittest.mock import patch

import mujoco

from check_creature_stride_breadth import bindings
from check_creature_stride_sweep import D, E, DURATION_READ, read_batch, verify_images
from check_creature_support_sweep import complete, exact, h, j, recompute, study_base
from creature_batch import bridge
import creature_duration_score as primary
import creature_native as native

ROUTE = "creature_stride_duration_route_v1.json"
ORDER = (0, 1, 12, 23)
FILES = [f"creature_stride_duration_b{b}_v1.json" for b in ORDER]


REPAIRED = "creature_stride_duration_route_v2.json"
BODIES = [f"creature_stride_duration_b{b}_v2.json" for b in ORDER]


def layout(file):
    # Translate only the unchanged positions and score keys. Verify each
    # owner using the exact file, runtime, receipt and pilot of its version.
    if file in (ROUTE, *FILES):
        return file
    assert file in (REPAIRED, *BODIES)
    return ROUTE if file == REPAIRED else FILES[BODIES.index(file)]


def assignment(file, pos):
    assert file in (ROUTE, *FILES) and type(pos) is int and 0 <= pos < (8 if file == ROUTE else 18)
    if file == ROUTE:
        b, side, group, active = int(pos >= 6), pos%2, 3, pos >= 4
    else:
        b = ORDER[FILES.index(file)]
        group = pos//6
        side = int(pos%4 in (1,2))
        active = pos%6 in (2,3)
    tag = "v187" if active else "r7"
    return dict(cell_id=f"duration_{b}_1_{side}_{group}_{tag}_{pos:02d}", body=b, condition=1,
                start=side, group=group, slot=pos, profile_id="joint_population_27", seed=1062259,
                opening=7, index=187 if active else None, arm="candidate" if active else "rise_mid")


def grid(file, c):
    assert c["campaign_id"] == file[:-5]
    key = layout(file)
    repaired = key != file
    assert c["study"] == ("stride_duration_v2" if repaired else "stride_duration_v1")
    file = key
    assert c["outer_steps"] == 1680 and c["seed"] == 1062259 and c["timestep_s"] == 1/600
    assert c["internal_steps_per_outer"] == 5 and c["mode"] == ("route_ghost" if file == ROUTE else "development_discovery")
    assert c["maximum_worlds_per_batch"] == 2 and c["capture_mode"] == "full" and "capture_reference" not in c
    assert c["readback"] == dict(mode="shared_snapshot", reference_check=file == ROUTE)
    assert c["maximum_reader_wall_seconds"] == c["maximum_worker_wall_seconds"] == 3600
    assert c["maximum_trace_bytes_per_stream"] == 268435456 and c["minimum_free_storage_bytes"] >= 384*2**30
    plan = D/("creature_stride_duration_design_v2.json" if repaired else "creature_stride_duration_design_v1.json")
    assert c["stride_duration"] == dict(plan=plan.name, sha256=h(plan))
    spec = j(plan)
    assert spec["probes"] == list(DURATION_READ) and spec["files"] == ([REPAIRED,*BODIES] if repaired else [ROUTE,*FILES])
    assert spec["core_sha256"] == c["core_sha256"]
    if repaired:
        earlier = j(D/"creature_stride_duration_design_v1.json")
        assert spec["images"]["original"]["sha256"] == earlier["core_sha256"] != c["core_sha256"]
        assert spec["images"]["duration"]["sha256"] == c["core_sha256"]
        assert all(exact(spec[k], earlier[k]) for k in ("rule", "budget", "warning", "seed", "joint_rule", "factors"))
    assert spec["worlds"] == [8,72] and spec["bodies"] == list(ORDER)
    assert spec["windows"] == [1200,2600,7200,8400] and spec["factors"] == [7,260,420,9]
    pool = j(D/"creature_breadth_v1.json")["population_spec"]
    profile, = [x for x in pool["profiles"] if x["id"] == "joint_population_27"]
    roles = [assignment(file,i) for i in range(8 if file == ROUTE else 18)]
    for r, cell, speed in zip(roles,c["cells"],c["initial_lateral_velocities_m_s"],strict=True):
        assert exact(cell, dict(cell_id=r["cell_id"], descriptor=pool["descriptors"][r["body"]],
                                motor_effectiveness=[.75,.75,1.,1.]*2, profile=profile))
        assert speed == (.0045 if r["start"] else -.0045)
    data = json.dumps([c["cells"],c["initial_lateral_velocities_m_s"],roles],
                      allow_nan=False, sort_keys=True, separators=(",",":")).encode()
    assert c["stride_inputs"] == dict(cells=len(roles), sha256=hashlib.sha256(data).hexdigest())
    return roles


def window(m, proof, clock, events):
    metrics = recompute(m, clock*5*(1/600))
    end = proof[{520:"screen_end",1440:"reference_end",1680:"end"}[clock]]
    assert end == [m["forward_displacement_m"],m["lateral_displacement_m"]]
    dx = end[0]-proof["start"][0]
    dy = end[1]-proof["start"][1]
    good = dx > 0 and end[0] > 0
    violations = sorted((v,k) for k,v in events.items() if v <= 5*clock)
    codes = {k for _,k in violations}
    assert codes-{"joint"} == set(metrics["failure_codes"])-{"no_actuator_force","no_ground_contact"}
    walking = good and metrics["eligible"] and "joint" not in codes
    low = {520:181,1440:520,1680:1440}[clock]
    delivered = bool(set(range(low,clock)).intersection(proof["changed"]))
    cue = proof["warning"]
    if cue is not None and cue >= clock:
        cue = None
    first = violations[0][0] if violations else None
    difference = None if first is None or cue is None else first-5*cue
    if violations:
        grade = "absent" if cue is None else ("late" if cue*5+60 > first else "timely")
    else:
        grade = ("quiet" if cue is None else "extra") if walking else "unresolved"
    return dict(metrics=m, **metrics, distance=dx, lateral=dy, moving=good, walking=walking,
                joint="joint" in codes, delivered=delivered,
                timing=dict(warning=cue, first=first, lead=difference, outcome=grade,
                            causes=[k for v,k in violations if v == first]))


def evaluate(file, rows):
    assert file in FILES and len(rows) == 18
    for i, row in enumerate(rows):
        role = assignment(file,i)
        assert exact(role, {k:row[k] for k in role})
        events = row["proof"]["events"].copy()
        if row["proof"]["first_crossing"] is not None:
            events["joint"] = row["proof"]["first_crossing"]
        assert set(row["windows"]) == {"520","1440","1680"}
        for k,v in row["windows"].items():
            assert exact(window(v["metrics"], row["proof"], int(k), events), v)
    results = {}
    for k in ("520","1440","1680"):
        results[k] = []
        for sign in range(2):
            group = [r for r in rows if r["start"] == sign]
            original = [r["windows"][k] for r in group if r["index"] is None]
            changed = [r["windows"][k] for r in group if r["index"] == 187]
            controls = sum(x["walking"] for x in original)
            best = max(v["distance"] for v in original) if controls == 6 else None
            wins = [c["delivered"] and c["walking"] and all(
                v["walking"] and v["distance"] < c["distance"] for v in original) for c in changed]
            results[k].append(dict(sign=sign, controls=controls, walks=sum(v["walking"] for v in changed),
                                   best=best, wins=wins, gain=sum(wins) == 3))
    return dict(body=ORDER[FILES.index(file)], windows=results,
                retained=sum(sum(x["wins"]) for s in results.values() for x in s) == 18)


def read_owner(folder, file, commit):
    receipt, arc, out = study_base(folder,file,commit)
    verify_images(folder,receipt)
    c = receipt["contract"]
    roles = grid(file,c)
    pre = receipt["preflight"]["bindings"]
    bindings(pre, roles)
    assert not any(receipt[k] for k in native.FLAGS)
    image, = [Path(p) for p,sha in receipt["bindings"]["runtime"].items()
              if sha == c["core_sha256"] and p.lower().endswith(".dll")]
    assert image.resolve(strict=True).is_relative_to(E.resolve()) and h(image) == c["core_sha256"]
    measurements = {520:[], 1440:[], 1680:[]}
    proofs, events, delivery = [], [], []
    with ExitStack() as guard:
        for key in ("MjModel","MjData","mj_step","mj_step1","mj_step2","mj_forward"):
            guard.enter_context(patch.object(mujoco,key,side_effect=AssertionError("Physics in duration replay")))
        core = bridge.LocomotionCore(image)
        for i,b in enumerate(receipt["audit"]["batches"]):
            with ExitStack() as local:
                tracks, proof, counts = read_batch(core,c,b,arc,roles,pre,True,local)
            for clock, key, stored in ((520,"screen","stride_screen_metrics"),
                                       (1440,"reference","stride_reference_metrics"),(1680,"metrics","metrics")):
                block = [t[key] for t in tracks]
                assert exact(block,b["audit"][stored])
                measurements[clock].extend(block)
            assert exact([t["metrics"] for t in tracks], receipt["worker"]["groups"][i]["result"]["metrics"])
            for t,p in zip(tracks,proof,strict=True):
                vetoes = t["diagnostics"].copy()
                if p["first_crossing"] is not None:
                    vetoes["joint"] = p["first_crossing"]
                events.append(vetoes)
            proofs.extend(proof)
            delivery.extend(counts)
    complete(arc)
    assert len(proofs) == len(events) == len(roles) == len(pre) and h(image) == c["core_sha256"]
    assert exact(measurements[1680],receipt["audit"]["metrics"])
    key = layout(file)
    if key == ROUTE:
        cov = out["coverage"]
        assert cov["complete"] and cov["worlds"] == cov["identities_checked"] == 8
        assert cov["reference_checked"] == cov["compact_checked"] == 13440 and cov["matched_repeats"] == 2
        assert cov["stride_delivery"] == {str(i):p["changed"] for i,p in enumerate(proofs)}
        for i,p in enumerate(proofs):
            for a,b in ((181,520),(520,1440),(1440,1680)):
                assert any(a <= k < b for k in p["changed"]) == (i >= 4)
        out["pilot_probes"] = proofs
    else:
        rows = primary.measure(key,pre,proofs,measurements)
        for i,row in enumerate(rows):
            assert exact(row["proof"],proofs[i])
            for clock in measurements:
                assert exact(window(measurements[clock][i],proofs[i],clock,events[i]),row["windows"][str(clock)])
        out["comparison"] = evaluate(key,rows)
        assert exact(primary.assess(key,rows),out["comparison"])
        out["episodes"] = rows
    assert h(folder/"receipt.json") == out["owner_receipt"]["sha256"]
    return dict(out, file=file, validation_agreement=True, source_commit=commit, delivery=delivery,
                first_breach=events, confirmed_gain=False, physical_acceptance_authority=False,
                release_authority=False, training_data_authority=False)


def verified_panel(route, items, commit):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    assert route["file"] in (ROUTE, REPAIRED) and route["coverage"]["complete"] and len(route["pilot_probes"]) == 8
    expected = FILES if route["file"] == ROUTE else BODIES
    assert [i["file"] for i in items] == expected and "episodes" not in route
    assert len({r["archive_relative_path"] for r in (route,*items)}) == 5
    for r in (route,*items):
        assert r["source_commit"] == commit and r["validation_agreement"]
        n = 8 if r is route else 18
        assert r["worlds"] == n and r["projected_rows"] == r["controller_rows_replayed"] == n*1680
        assert r["native_samples_verified"] == r["projected_samples"] == n*8400
        assert not any(r[k] for k in ("physical_acceptance_authority","confirmed_gain","training_data_authority","release_authority"))
        if r is not route:
            link = r["route_prerequisite"]
            assert link["receipt_sha256"] == route["owner_receipt"]["sha256"] and link["coverage_complete"]
            assert link["archive_relative_path"] == route["archive_relative_path"] and link["source_commit"] == commit
    cases = [evaluate(layout(r["file"]),r["episodes"]) for r in items]
    assert all(exact(r["comparison"],d) for r,d in zip(items,cases,strict=True))
    good = [r["body"] for r in cases if r["retained"]]
    counts = {s:{k:Counter() for k in ("1440","1680")} for s in ("rise_mid","candidate")}
    extra, aligned = [], 0
    for row in (e for r in items for e in r["episodes"]):
        a,b = [row["windows"][k]["timing"] for k in ("1440","1680")]
        arm = row["arm"]
        counts[arm]["1440"][a["outcome"]] += 1
        counts[arm]["1680"][b["outcome"]] += 1
        aligned += int(arm == "candidate" and b["outcome"] in ("timely","quiet"))
        if a["outcome"] == "extra":
            extra.append(dict(cell_id=row["cell_id"], arm=arm, body=row["body"], start=row["start"],
                              warning=a["warning"], first=b["first"], lead=b["lead"]))
    candidates = [e for e in extra if e["arm"] == "candidate"]
    covered = all(any(x["body"] == b for x in candidates) for b in (0,1))
    warning = dict(counts=json.loads(json.dumps(counts)), extras=extra, both_exposed=covered,
                   all_followed=covered and not any(x["first"] is None for x in candidates), separated=aligned == 24)
    decision = dict(by_body=cases, retained=good, all_prior=all(i in good for i in [0,12,23]), warning=warning)
    assert exact(primary.summarize({layout(r["file"]):r["episodes"] for r in items}), decision)
    return decision


def verified_role(name,file,commit):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    assert file in (ROUTE,*FILES,REPAIRED,*BODIES)
    assert re.fullmatch("sdk2-" + re.escape(file[:-5].replace("_","-")) + "-[0-9a-f]{32}",name)
    folder = E/name
    assert folder.resolve(strict=True) == E.resolve(strict=True)/name
    def stable():
        assert not subprocess.check_output(["git","status","--short"])
        for ref in ("HEAD","origin/main","main"):
            assert subprocess.check_output(["git","rev-parse",ref]).decode().strip() == commit
    stable()
    result = read_owner(folder,file,commit)
    stable()
    return result


if __name__ == "__main__":
    print(json.dumps(verified_role(os.environ["LOCO_STRIDE_ARCHIVE"],os.environ["LOCO_STRIDE_FILE"],
                                   os.environ["LOCO_STRIDE_COMMIT"]), allow_nan=False,separators=(",",":")))
