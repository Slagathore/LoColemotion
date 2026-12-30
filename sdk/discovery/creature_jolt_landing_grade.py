"""Read and score a metered Jolt placement without using previous native states."""

from creature_batch import require
from creature_command_packet import encode
from creature_cpu_landing_grade import Score, validate_landing
from creature_feedback_files import audit_names
from creature_feedback_session import read_request, check_consumption, reply_bytes
from creature_jolt_measurement import VERSION
from creature_jolt_landing import Session, name, value
from creature_jolt_landing_monitor import Monitor
from creature_rapier_landing import coordinates
from creature_rapier_landing_grade import center, digest, paired


def case(folder, p, metadata, core):
    expected = dict(engine="godot_jolt", name=p["name"], cell_id=p["cell_id"], version=VERSION,
                    gravity=9.8, native_steps=1320, worlds=1, commands=264,
                    contact_stage="contact_detection_before_integration", backend=metadata["backend"])
    require(metadata["backend"] and encode(metadata) == encode(expected), "Wrong Jolt build or clock")
    accesses = audit_names([f.name for f in folder.iterdir()], lambda k:(folder/k).read_bytes(), 264, "godot_jolt")
    logged = (folder/"control.jsonl").read_bytes().splitlines(keepends=True)
    require(len(logged) == 264, "Changed command count")
    run = Session(core, p)
    score = Score(p["assignment"])
    signals = dict(state=[], numeric=[], words=[])
    prior, consumed, targets = None, "", [0]*8
    monitor = Monitor(p)
    requests, reported = [], []
    try:
        for t in range(265):
            data = (folder/f"ask_{t:04}.json").read_bytes()
            frame = read_request(data, p, t)
            check_consumption(frame, consumed)
            requests.append(len(data))
            support = monitor.block(frame, t, targets, consumed)
            for sample, (solids, points) in zip(frame["samples"], support, strict=True):
                step = len(signals["state"])
                # Compare measured motion and support. Instance numbers and frame
                # counters identify observations within one run only.
                physical = dict(step=step, bodies=sample["bodies"], joints=sample["joints"], solids=solids,
                                points=sorted(points))
                signals["state"].append(digest(encode(physical)))
                q, v = coordinates(sample)
                if step:
                    reported.append(len(sample["contacts"]["frames"]["points"]))
                    before, past = coordinates(prior)
                    row = dict(step=step, before_qpos=before, before_qvel=past, qpos=q, qvel=v)
                    if solids and not score.first:
                        row["center_of_mass"] = center(prior, p["morphology"]["morphology_spec"])
                    crossed = [i for i,j in enumerate(p["morphology"]["morphology_spec"]["joints"])
                               if not j["lower_limit_rad"] <= q[7+i] <= j["upper_limit_rad"]]
                    score.advance(row, solids, points, crossed)
                prior = sample
            require(step == 5*t, "Incomplete integration block")
            if t < 264:
                event = run.respond(frame, digest(data))
                actual = (folder/f"reply_{t:04}.json").read_bytes()
                require(encode(event)+b"\n" == logged[t] and reply_bytes(p,event["reply"]) == actual,
                        "Changed metered response")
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
    traffic = dict(ask_bytes=sum(requests), largest_bytes=max(requests),
                   largest_command=requests.index(max(requests)), max_points=max(reported))
    return dict(grade=grade, metadata=metadata, access=accesses, traffic=traffic, **monitor.finish()), signals


def decision(packets, results, signals, route):
    return paired(packets, results, signals, route, name)
