"""Use four disjoint offline workers after the final prepared world closes."""

import json
from pathlib import Path
import sys

from check_creature_feedback import marker, reconstruct_shutdown
from check_creature_jolt_landing_inputs import rebuild
from check_creature_jolt_landing_replay import read_case, assessment
from creature_feedback_replay import identity, source_words
import creature_stride_transfer_jobs as jobs


def replay(home, packet, body, report, sha):
    key = packet["cell_id"]
    assert packet["attempt_id"] == home.name and packet["host"] == "godot_jolt" and packet["jolt_meter"] == "motor_v2"
    assert identity(rebuild(body, packet["assignment"], packet["source_commit"], home.name)) == identity(packet)
    name = "motion-" + key
    where = home / name
    assert where.resolve(strict=True) == where and where.parent == home
    raw = (home / (name + ".json")).read_bytes()
    assert jobs.digest(raw) == sha and raw == identity(source_words(packet))
    assert (where / "world-claimed.txt").read_text() == packet["name"]
    metadata = marker(home, name, "LOCO_ROUTE_RESULT ")
    reconstruct_shutdown((where / "stdout.log").read_text(encoding="utf8"), packet)
    grade, trace = read_case(where, packet, body, metadata)
    assert identity(grade) == identity(report)
    return dict(grade=grade, count=264, trace=trace, signals=trace["rows"][::5])


def read_partition():
    from r10v_windows_job import current_in_job

    assert __debug__ and current_in_job()
    file, sha, part = sys.argv[1:]
    path = Path(file)
    i = int(part)
    assert path.name == "bindings.json" and path.resolve(strict=True) == path and 0 <= i < jobs.WIDTH
    assert path.parent.parent == jobs.directory()
    data = path.read_bytes()
    assert jobs.digest(data) == sha
    job = json.loads(data)
    assert path.parent.name == "workers-" + job["reader"]
    home = jobs.directory() / job["archive"]
    assert home.resolve(strict=True) == home and home.parent == jobs.directory()
    assert jobs.digest((home / "receipt.json").read_bytes()) == job["receipt"]
    image = Path(job["library"])
    assert image.resolve(strict=True) == image and image.is_relative_to(jobs.directory())
    assert jobs.digest(image.read_bytes()) == job["image"]
    output = {}
    for key in jobs.divide(job["order"], job["route"], landing=True)[i]:
        cell = job["cells"][key]
        p = cell["request"]
        assert p["controller_sha256"] == job["image"] and p["source_commit"] == job["source"]
        assert p["cell_id"] == key and p["assignment"]["declaration"]["role"] == ("route" if job["route"] else "main")
        model = job["profile"][str(p["assignment"]["body"])]
        output[key] = replay(home, p, model, cell["report"], cell["packet_sha256"])
    sys.stdout.buffer.write(identity(output))


def recheck(proof, reader):
    return jobs.recheck(proof, reader, landing=True, metered=True)


def confirm(d, packets, models, image, record, plan, report, expected):
    home = d.resolve(strict=True)
    route = record["route"]
    ids = list(packets)
    if not record["ok"]:
        assert record["error"] and record["started_cells"] == ids[:len(record["started_cells"])]
        for k, p in packets.items():
            state = record["dispositions"][k]
            where = home / ("motion-" + k)
            if state == "not_started":
                assert k not in record["started_cells"] and not where.exists()
            elif state == "invalid":
                assert k == record["started_cells"][-1] and k in record["errors"]
                report["invalid"][k] = record["errors"][k]
            else:
                assert state == "observed"
                report["verified"][k] = replay(home, p, models[p["assignment"]["body"]],
                                               record["observations"][k], record["packets"][k])["grade"]
        return dict(report, status="interrupted_prepared_drop", complete=False, success=False,
                    worlds=len(record["claimed_worlds"]), controls=264*len(report["verified"]))
    stages = expected + ["motion-" + k for k in ids]
    assert record["completed_stages"] == stages and set(record["wall_by_stage_s"]) == set(stages)
    assert sorted(record["claimed_worlds"]) == sorted("motion-" + k for k in ids)
    audit, rows = jobs.run(home, packets, {"drop":models}, image, record, plan, route, landing=True, metered=True)
    if route:
        repeated = {k:replay(home, p, models[p["assignment"]["body"]], record["observations"][k],
                             record["packets"][k]) for k, p in packets.items()}
        audit["serial"] = jobs.require_repetition(rows, repeated)
    logs = {k:v["grade"] for k, v in rows.items()}
    traces = {k:v["trace"] for k, v in rows.items()}
    result = assessment(packets, logs, traces, route)
    assert identity(result) == identity(record["result"])
    assert result["worlds"] == plan["route_worlds" if route else "main_worlds"]
    assert result["controls"] == plan["route_controls" if route else "main_controls"]
    success = result["route_ready"] if route else bool(result["assessment"]["repeated_programs"])
    return dict(report, partition=audit, verified=logs, controls=result["controls"], worlds=result["worlds"],
                status="prepared_route" if route else "prepared_panel", complete=True, success=success,
                delivery_review=result["all_delivered"], decision=result)
