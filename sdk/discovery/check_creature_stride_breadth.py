"""Independent breadth roster, raw replay, reference matching and protected-body decision."""

import hashlib
import json
import os
import re
import subprocess

from check_creature_stride_repeat import checked_window, full_study
from check_creature_stride_sweep import D, E, LONG_READ
from check_creature_support_sweep import exact, h, j, recompute
import creature_stride_breadth as primary

ROUTE = "creature_stride_breadth_route_v1.json"
ORDER = (0, 1, 12, 19, 21, 23, 23, 21, 19, 12, 1, 0)
FILES = [f"creature_stride_breadth_b{body}_c{int(n < 6)}_v1.json" for n, body in enumerate(ORDER)]


def assignment(file, i):
    assert type(i) is int and 0 <= i < (10 if file == ROUTE else 22)
    pair, offset = divmod(i, 2)
    if file == ROUTE:
        b, condition, g, side = int(i >= 6), int(i < 6), 3, offset
        code = (7, 7, 187, 0, 187)[pair]
    else:
        index = FILES.index(file)
        b, condition, side = ORDER[index], int(index < 6), (i + pair) % 2
        g = (0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 1)[pair]
        code = 0 if pair in (0, 10) else 187 if pair in (2, 5, 8) else 7
    tag = "v187" if code == 187 else f"r{code}"
    return dict(cell_id=f"breadth_{b}_{condition}_{side}_{g}_{tag}_{i:02d}", body=b,
                condition=condition, start=side, group=g, slot=i, profile_id="joint_population_27",
                seed=1062259, opening=min(7, code), index=187 if code == 187 else None,
                arm={7: "rise_mid", 187: "candidate", 0: "fixed27"}[code])


def grid(file, c):
    assert file in (ROUTE, *FILES) and c["study"] == "stride_breadth_v1" and c["campaign_id"] == file[:-5]
    assert c["mode"] == ("route_ghost" if file == ROUTE else "development_discovery")
    assert c["outer_steps"] == 1440 and c["seed"] == 1062259 and c["timestep_s"] == 1/600
    assert c["maximum_worlds_per_batch"] == 2 and c["capture_mode"] == "full" and "capture_reference" not in c
    assert c["readback"] == dict(mode="shared_snapshot", reference_check=file == ROUTE)
    assert c["maximum_reader_wall_seconds"] == c["maximum_worker_wall_seconds"] == 3600
    assert c["maximum_trace_bytes_per_stream"] == 268435456 and c["minimum_free_storage_bytes"] >= 384*2**30
    plan = D/"creature_stride_breadth_design_v1.json"
    assert c["stride_breadth"] == dict(plan=plan.name, sha256=h(plan))
    design = j(plan)
    assert design["probes"] == list(LONG_READ) and design["files"] == [ROUTE, *FILES]
    assert design["bodies"] == list(ORDER[:6]) and design["worlds"] == [10, 264]
    assert j(D/"creature_stride_repeat_result_v1.json")["survivors"] == [187]
    pool = j(D/"creature_breadth_v1.json")["population_spec"]
    fixed, = [p for p in pool["profiles"] if p["id"] == "joint_population_27"]
    roles = [assignment(file, i) for i in range(10 if file == ROUTE else 22)]
    for r, cell, v in zip(roles, c["cells"], c["initial_lateral_velocities_m_s"], strict=True):
        scale = .75 if r["condition"] else 1.
        assert exact(cell, dict(cell_id=r["cell_id"], descriptor=pool["descriptors"][r["body"]],
                                motor_effectiveness=[scale, scale, 1., 1.]*2, profile=fixed))
        assert v == (-.0045, .0045)[r["start"]]
    raw = json.dumps([c["cells"], c["initial_lateral_velocities_m_s"], roles],
                     sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert c["stride_inputs"] == dict(cells=len(roles), sha256=hashlib.sha256(raw).hexdigest())
    return roles


def bindings(pre, roles):
    # Independently recover the compiler identities from the earlier exposed cohort.
    episodes = j(D/"creature_confirmation_native_result_v1.json")["assessment"]["episodes"]
    for value, role in zip(pre, roles, strict=True):
        assert value["cell_id"] == role["cell_id"] and value["candidate_id"] == "joint_population_27"
        for key in ("descriptor_sha256", "body_shape_sha256"):
            assert {e[key] for e in episodes if e["body_index"] == role["body"]} == {value[key]}


def evaluate(file, rows):
    assert file in FILES and len(rows) == 22
    checks = []
    for i, row in enumerate(rows):
        expected = assignment(file, i)
        assert exact(expected, {k: row[k] for k in expected})
        proof = row["proof"]
        assert proof["cell_id"] == row["cell_id"]
        assert expected["index"] is not None or proof["changed"] == []
        clean = True
        for early, value in ((True, row["screen"]), (False, row)):
            grade = recompute(value["metrics"], (2600 if early else 7200)*(1/600))
            assert exact(grade, {k: value[k] for k in grade})
            w = checked_window(proof, value, early)
            assert exact(w, value["window"])
            clean &= w["moving"] and w["safe"] and (expected["index"] is None or w["delivered"])
        checks.append(clean)
    cases = []
    for side in (0, 1):
        picks = [i for i, r in enumerate(rows) if r["start"] == side]
        by_arm = {a: [i for i in picks if rows[i]["arm"] == a] for a in ("candidate", "rise_mid", "fixed27")}
        assert list(map(len, by_arm.values())) == [3, 6, 2]
        counts = {k: sum(checks[i] for i in ids) for k, ids in by_arm.items()}
        comparisons = []
        for i in by_arm["candidate"]:
            r = rows[i]
            item = dict(cell=r["cell_id"], body=r["body"], group=r["group"], start=side)
            for key, limit, end in (("screen", 2600, "screen_end"), ("full", 7200, "end")):
                def sample(index):
                    return rows[index] if limit == 7200 else rows[index]["screen"]

                def crossed(index):
                    return (rows[index]["proof"]["first_crossing"] or 7201) <= limit

                def distance(index):
                    p = rows[index]["proof"]
                    return p[end][0]-p["start"][0]

                reasons = list(sample(i)["failure_codes"])
                if crossed(i):
                    reasons.append("joint")
                if min(distance(i), r["proof"][end][0]) <= 0:
                    reasons.append("no_progress")
                if not any((t <= 519) == (limit == 2600) for t in r["proof"]["changed"]):
                    reasons.append("no_delivery")
                delta = None
                if any(crossed(k) or not sample(k)["eligible"] for k in by_arm["rise_mid"]):
                    reasons.append("reference_veto")
                elif sample(i)["eligible"] and not crossed(i):
                    delta = min(distance(i)-distance(k) for k in by_arm["rise_mid"])
                    if delta <= 0:
                        reasons.append("no_gain")
                item[key] = dict(reasons=reasons, margin=delta)
            comparisons.append(dict(item, passed=not (item["screen"]["reasons"] or item["full"]["reasons"])))
        served = counts["candidate"] == 3
        any_control = counts["rise_mid"] + counts["fixed27"] > 0
        cases.append(dict(sign=side, counts=counts, comparisons=comparisons,
                          gain=sum(x["passed"] for x in comparisons) == 3, walking=served,
                          loss=any_control and not served, added=served and not any_control))
    return dict(body=rows[0]["body"], condition=rows[0]["condition"], cases=cases,
                gain=all(c["gain"] for c in cases), walking=all(c["walking"] for c in cases))


def verified_panel(route, items, commit):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    assert route["file"] == ROUTE and route["coverage"]["complete"] and len(route["pilot_probes"]) == 10
    assert [i["file"] for i in items] == FILES and "episodes" not in route
    assert len({r["archive_relative_path"] for r in (route, *items)}) == 13
    for r in (route, *items):
        assert r["source_commit"] == commit and r["validation_agreement"]
        n = 10 if r is route else 22
        assert r["worlds"] == n and r["projected_rows"] == r["controller_rows_replayed"] == n*1440
        assert r["native_samples_verified"] == r["projected_samples"] == n*7200
        assert not any(r[k] for k in ("physical_acceptance_authority", "confirmed_gain",
                                      "training_data_authority", "release_authority"))
        if r is not route:
            link = r["route_prerequisite"]
            assert link["receipt_sha256"] == route["owner_receipt"]["sha256"] and link["coverage_complete"]
            assert link["archive_relative_path"] == route["archive_relative_path"] and link["source_commit"] == commit
    decisions = [evaluate(r["file"], r["episodes"]) for r in items]
    protected = [d["body"] for d, other in zip(decisions[:6], decisions[6:][::-1], strict=True)
                 if d["gain"] and other["walking"]]
    result = dict(decisions=decisions, protected=protected)
    assert exact(result, primary.summarize({r["file"]: r["episodes"] for r in items}))
    return result


def verified_role(name, file, commit):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    assert file in (ROUTE, *FILES)
    assert re.fullmatch("sdk2-" + re.escape(file[:-5].replace("_", "-")) + "-[0-9a-f]{32}", name)
    folder = E/name
    assert folder.resolve(strict=True) == E.resolve(strict=True)/name

    def stable():
        assert not subprocess.check_output(["git", "status", "--short"])
        for branch in ("HEAD", "origin/main", "main"):
            assert subprocess.check_output(["git", "rev-parse", branch]).decode().strip() == commit

    stable()
    result = full_study(folder, file, commit, grid, bindings, ROUTE, 10)
    if file != ROUTE:
        result["comparison"] = evaluate(file, result["episodes"])
        assert exact(result["comparison"], primary.assess(result["episodes"]))
    stable()
    return result


if __name__ == "__main__":
    print(json.dumps(verified_role(os.environ["LOCO_STRIDE_ARCHIVE"], os.environ["LOCO_STRIDE_FILE"],
                                   os.environ["LOCO_STRIDE_COMMIT"]), allow_nan=False, separators=(",", ":")))
