"""Independent reconstruction of the three frozen leads and all 96 fresh controls."""

from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
from unittest.mock import patch

import mujoco
from check_creature_stride_sweep import D, E, REFS, LONG_READ, factors, read_batch, verify_images
from check_creature_support_sweep import complete, exact, h, j, recompute, study_base, verify_bindings
from creature_batch import bridge
import creature_native as native
import creature_stride_retention as primary

ROUTE = "creature_stride_repeat_route_v1.json"
LEADS = (187, 2, 109)
FILES = [f"creature_stride_repeat_b{b}_r{k}_s{p}_v1.json"
         for k in range(3) for b in ((4, 2) if k == 1 else (2, 4)) for p in (0, 1)]
# Independent pilot map. Negative entries encode control number plus one.
FIRST = (-1, -1, -2, -2, -8, 187, -3, -4, -6, 2, -8, 109)


def assignment(file, offset):
    assert type(offset) is int and offset >= 0
    if file == ROUTE:
        assert offset < 12
        slot, cycle, body = offset, 3, 4 if offset >= 6 else 2
        sign = (0, 1, 0, 1, 1, 1, 0, 1, 0, 0, 1, 1)[offset]
        code = FIRST[offset]
    else:
        assert file in FILES
        group, section = divmod(FILES.index(file), 2)
        body, cycle = (2, 4, 4, 2, 2, 4)[group], group // 2
        assert offset < (10 if section else 12)
        slot = 12*section + offset
        pair = slot // 2
        sign = (slot + pair + cycle + (body // 2 - 1)) % 2
        if pair in (0, 9):
            code = -6
        elif pair in (3, 6):
            code = -8
        else:
            k = (1, 2, 4, 5, 7, 8, 10).index(pair)
            code = (-1, 187, -3, 109, -4, 2, -2)[(k + (0, 1, 3, 2, 4, 5)[group]) % 7]
    index = code if code > 0 else None
    opening = factors(code)[0] if code > 0 else -1-code
    tag = f"v{index:03d}" if index is not None else f"r{opening}"
    name = f"repeat_{body}_{sign}_{cycle}_{tag}_{slot:02d}"
    return dict(cell_id=name, body=body, start=sign, group=cycle, slot=slot, opening=opening, index=index,
                arm="candidate" if index is not None else REFS[opening], condition=1, seed=1062259,
                profile_id={2: "baseline", 3: "wave_0"}.get(opening, "joint_population_27"))


def verify_grid(file, c):
    assert file in (ROUTE, *FILES) and c["campaign_id"] == file[:-5] and c["study"] == "stride_repeat_v1"
    assert c["outer_steps"] == 1440 and c["seed"] == 1062259 and c["timestep_s"] == 1/600
    assert c["maximum_worlds_per_batch"] == 2 and c["capture_mode"] == "full" and "capture_reference" not in c
    assert c["mode"] == ("route_ghost" if file == ROUTE else "development_discovery")
    assert c["readback"] == dict(mode="shared_snapshot", reference_check=file == ROUTE)
    assert c["maximum_reader_wall_seconds"] == c["maximum_worker_wall_seconds"] == 3600
    assert c["maximum_trace_bytes_per_stream"] == 268435456 and c["minimum_free_storage_bytes"] >= 384*2**30
    plan = D/"creature_stride_repeat_design_v1.json"
    assert c["stride_repeat"] == dict(plan=plan.name, sha256=h(plan))
    design = j(plan)
    assert design["selected"] == list(LEADS) and design["probes"] == list(LONG_READ)
    assert design["files"] == [ROUTE, *FILES] and design["worlds"] == [12, 132]
    frozen = j(D/"creature_stride_sweep_result_v2.json")
    assert frozen["ranking"][:3] == frozen["prioritized"] == list(LEADS) and not frozen["confirmed_gain"]
    assert frozen["selection"] == design["selection"] and frozen["selection"]["source_commit"] == design["source"]
    pool = j(D/"creature_breadth_v1.json")["population_spec"]
    coefficient, = [p for p in pool["profiles"] if p["id"] == "joint_population_27"]
    absent, = [p for p in pool["profiles"] if p["id"] == "baseline"]
    clock = dict(coefficient, id="wave_0", schedule=dict(period_steps=348, swing_steps=72,
                                                        front_lag_steps=90, knee_peak_mrad=1835))
    records = []
    for i, (cell, speed) in enumerate(zip(c["cells"], c["initial_lateral_velocities_m_s"], strict=True)):
        role = assignment(file, i)
        expected = dict(cell_id=role["cell_id"], descriptor=pool["descriptors"][role["body"]],
                        profile={2: absent, 3: clock}.get(role["opening"], coefficient),
                        motor_effectiveness=pool["conditions"][1]["motor_effectiveness"])
        assert exact(expected, cell) and speed == (.0045 if role["start"] else -.0045)
        records.append(role)
    assert len(records) == (10 if "_s1_" in file else 12)
    data = [c["cells"], c["initial_lateral_velocities_m_s"], records]
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert c["stride_inputs"] == dict(cells=len(records), sha256=hashlib.sha256(raw).hexdigest())
    return records


def checked_window(proof, values, early):
    assert proof["checked"] == list(LONG_READ)
    pos = proof["screen_end" if early else "end"]
    assert pos == [values["metrics"][k+"_displacement_m"] for k in ("forward", "lateral")]
    dx = pos[0]-proof["start"][0]
    dy = pos[1]-proof["start"][1]
    first = proof["first_crossing"]
    crossed = first is not None and first <= (2600 if early else 7200)
    safe = values["eligible"] and not crossed
    seconds = (2600-1200)/600 if early else (7200-1200)/600
    changed = any(tick <= 519 if early else tick >= 520 for tick in proof["changed"])
    return dict(displacement=dx, lateral=dy, excess=max(0., dx-.2*seconds), safe=safe, joint=crossed,
                moving=dx > 0. and pos[0] > 0., delivered=changed,
                tracking=math.hypot(dx/seconds-.2, dy/seconds) if safe else None)


def study(folder, file, commit):
    assert file in (ROUTE, *FILES)
    return full_study(folder, file, commit, verify_grid, verify_bindings, ROUTE, 12)


def full_study(folder, file, commit, grid, check_bindings, pilot, pilot_size):
    """Read every pair from the native streams before applying the panel-specific score."""
    receipt, arc, out = study_base(folder, file, commit)
    verify_images(folder, receipt)
    c = receipt["contract"]
    roles = grid(file, c)
    pre = receipt["preflight"]["bindings"]
    check_bindings(pre, roles)
    assert not any(receipt[k] for k in native.FLAGS)
    path, = [Path(k) for k, digest in receipt["bindings"]["runtime"].items()
             if digest == c["core_sha256"] and k.lower().endswith(".dll")]
    assert path.resolve(strict=True).is_relative_to(E.resolve()) and h(path) == c["core_sha256"]
    a = receipt["audit"]
    metrics, prefix, probes, delivery, events = [], [], [], [], []
    with ExitStack() as trap:
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            trap.enter_context(patch.object(mujoco, name, side_effect=AssertionError("Physics in repeat review")))
        core = bridge.LocomotionCore(path)
        for index, batch in enumerate(a["batches"]):
            with ExitStack() as local:
                tracks, proof, counts = read_batch(core, c, batch, arc, roles, pre, True, local)
            m = [x["metrics"] for x in tracks]
            screen = [x["screen"] for x in tracks]
            assert exact(m, batch["audit"]["metrics"]) and exact(screen, batch["audit"]["stride_screen_metrics"])
            assert exact(m, receipt["worker"]["groups"][index]["result"]["metrics"])
            metrics.extend(m)
            prefix.extend(screen)
            probes.extend(proof)
            delivery.extend(counts)
            events.extend(x["diagnostics"] for x in tracks)
    complete(arc)
    assert len(metrics) == len(pre) == len(roles) == len(probes) == len(events) == len(prefix)
    assert exact(metrics, a["metrics"]) and h(path) == c["core_sha256"]
    if file == pilot:
        coverage = out["coverage"]
        assert coverage["complete"] and coverage["worlds"] == coverage["identities_checked"] == pilot_size
        assert coverage["reference_checked"] == coverage["compact_checked"] == pilot_size * 1440
        assert coverage["matched_repeats"] == 2
        assert coverage["stride_delivery"] == {str(i): p["changed"] for i, p in enumerate(probes)}
        for p, role in zip(probes, roles, strict=True):
            assert any(t < 520 for t in p["changed"]) == (role["index"] is not None)
            assert any(t >= 520 for t in p["changed"]) == (role["index"] is not None)
        out["pilot_probes"] = probes
    else:
        episodes = primary.measure(file, metrics, prefix, pre, probes)
        for i, row in enumerate(episodes):
            assert exact(roles[i], {k: row[k] for k in roles[i]}) and exact(row["proof"], probes[i])
            for early, m, value in ((True, prefix[i], row["screen"]), (False, metrics[i], row)):
                score = recompute(m, (2600 if early else 7200)*c["timestep_s"])
                assert exact(score, {k: value[k] for k in score}) and exact(m, value["metrics"])
                assert exact(value["window"], checked_window(probes[i], value, early))
            assert row["later_displacement_m"] == metrics[i]["forward_displacement_m"]-prefix[i]["forward_displacement_m"]
            assert set(row["failure_codes"])-{"no_actuator_force", "no_ground_contact"} == set(events[i])
        out["episodes"] = episodes
    for item, p in zip(events, probes, strict=True):
        if p["first_crossing"] is not None:
            item["joint"] = p["first_crossing"]
    assert h(folder/"receipt.json") == out["owner_receipt"]["sha256"]
    return dict(out, file=file, validation_agreement=True, source_commit=commit, confirmed_gain=False,
                delivery=delivery, first_breach=events, physical_acceptance_authority=False,
                release_authority=False, training_data_authority=False)


def decide(items):
    assert [r["file"] for r in items] == FILES
    candidates = {k: [] for k in LEADS}
    controls = {}
    identities = set()
    for item in items:
        assert len(item["episodes"]) == (10 if "_s1_" in item["file"] else 12)
        for i, row in enumerate(item["episodes"]):
            spec = assignment(item["file"], i)
            assert exact(spec, {k: row[k] for k in spec}) and row["cell_id"] not in identities
            identities.add(row["cell_id"])
            proof = row["proof"]
            assert proof["cell_id"] == row["cell_id"]
            for early, value in ((True, row["screen"]), (False, row)):
                v = recompute(value["metrics"], (2600 if early else 7200)*(1/600))
                assert exact(v, {k: value[k] for k in v})
                assert exact(value["window"], checked_window(proof, value, early))
            if spec["index"] is None:
                controls.setdefault((spec["body"], spec["start"], spec["opening"]), []).append(row)
            else:
                candidates[spec["index"]].append(row)
    assert len(identities) == 132 and sum(map(len, controls.values())) == 96
    programs = []
    keep = []
    for index, rows in candidates.items():
        cases = []
        assert len(rows) == 12
        for r in rows:
            key = r["body"], r["start"], r["opening"]
            references = controls[key]
            assert len(references) == 6 and all(sum(x["group"] == j for x in references) == 2 for j in range(3))
            result = dict(cell=r["cell_id"], body=r["body"], start=r["start"], group=r["group"])
            proof = r["proof"]
            clean = True
            for label, checkpoint, candidates_at in (("screen", 2600, "screen_end"), ("full", 7200, "end")):
                def grade(x):
                    return x["screen"] if checkpoint == 2600 else x

                def joint(x):
                    return (x["proof"]["first_crossing"] or 7201) <= checkpoint

                def distance(x):
                    return x["proof"][candidates_at][0] - x["proof"]["start"][0]

                bad = list(grade(r)["failure_codes"])
                if joint(r):
                    bad.append("joint")
                if min(proof[candidates_at][0], distance(r)) <= 0:
                    bad.append("no_progress")
                if not any((t < 520) == (checkpoint == 2600) for t in proof["changed"]):
                    bad.append("no_delivery")
                delta = None
                if not all(grade(x)["eligible"] and not joint(x) for x in references):
                    bad.append("reference_veto")
                elif not joint(r) and grade(r)["eligible"]:
                    delta = min(distance(r)-distance(x) for x in references)
                    if not delta > 0:
                        bad.append("no_gain")
                result[label] = {"margin": delta, "reasons": bad}
                clean = clean and not bad
            cases.append(dict(result, passed=clean))
        programs.append(dict(index=index, cases=cases, passes=sum(q["passed"] for q in cases)))
        if all(q["passed"] for q in cases):
            keep.append(index)
    return dict(programs=programs, survivors=keep, starts=len(identities), controls=96, transfer_established=False,
                qualification_authority=False, release_authority=False, training_data_authority=False,
                automatic_adoption=False, physical_acceptance_authority=False)


def verified_repeats(route, items, commit):
    if not __debug__:
        raise RuntimeError("Active assertions required")
    assert route["file"] == ROUTE and route["worlds"] == 12 and route["coverage"]["complete"]
    assert "episodes" not in route and len(route["pilot_probes"]) == 12
    assert len(items) == len(FILES) and [x["file"] for x in items] == FILES
    assert len({x["archive_relative_path"] for x in [route, *items]}) == 13
    for row in [route, *items]:
        assert row["validation_agreement"] and row["source_commit"] == commit
        assert row["worlds"] == (10 if "_s1_" in row["file"] else 12)
        assert row["controller_rows_replayed"] == row["projected_rows"] == row["worlds"]*1440
        assert row["native_samples_verified"] == row["projected_samples"] == row["worlds"]*7200
        assert not any(row[k] for k in ("training_data_authority", "confirmed_gain", "release_authority",
                                        "physical_acceptance_authority"))
    for item in items:
        prior = item["route_prerequisite"]
        assert prior["receipt_sha256"] == route["owner_receipt"]["sha256"]
        assert prior["archive_relative_path"] == route["archive_relative_path"] and prior["source_commit"] == commit
        assert prior["coverage_complete"] is True and prior["route_worlds"] == 12
    answer = decide(items)
    assert exact(answer, primary.summarize({v["file"]: v["episodes"] for v in items}))
    return answer


def verified_role(name, contract, commit):
    if not __debug__:
        raise RuntimeError("Active assertions required")
    assert contract in (ROUTE, *FILES)
    assert re.fullmatch("sdk2-" + re.escape(contract[:-5].replace("_", "-")) + "-[0-9a-f]{32}", name)
    folder = E/name
    assert folder.resolve(strict=True) == E.resolve(strict=True)/name
    for branch in ("HEAD", "origin/main", "main"):
        assert subprocess.check_output(["git", "rev-parse", branch]).decode().strip() == commit
    assert not subprocess.check_output(["git", "status", "--short"])
    result = study(folder, contract, commit)
    assert not subprocess.check_output(["git", "status", "--short"])
    assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == commit
    return result


if __name__ == "__main__":
    print(json.dumps(verified_role(os.environ["LOCO_STRIDE_ARCHIVE"], os.environ["LOCO_STRIDE_FILE"],
                                   os.environ["LOCO_STRIDE_COMMIT"]), allow_nan=False, separators=(",", ":")))
