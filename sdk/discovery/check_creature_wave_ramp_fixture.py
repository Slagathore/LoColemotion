"""Ungraded restoration recordings for preflight. No launch or acceptance path."""

import json

from check_creature_feedback import marker
import check_creature_wave_ramp_replay as ramp
import check_creature_wave_tail_replay as tail
from creature_command_sources import checked
from creature_feedback_replay import COMMAND, STATE, identity, messages, recount, replay, survey
import creature_stride_transfer_jobs as jobs
import creature_wave_ramp_contract as campaign


def records(plan):
    archive = campaign.ARCHIVE.resolve(strict=True)
    refs = plan["predecessors"]
    docs = {k: campaign.load(checked(campaign.ROOT, refs[k])) for k in ("refusal", "diagnosis", "replication")}
    stopped, diagnosis = docs["refusal"], docs["diagnosis"]
    area = stopped["artifacts"]
    original = archive / area["owner"]
    rejected = archive / area["reader"]
    workers = archive / area["worker_directory"]
    assert plan["route"] != original.name and plan["id"] != original.name
    for folder in (original, rejected, workers):
        assert folder.parent == archive and folder.resolve(strict=True) == folder
    owner = campaign.load(checked(original, area["owner_receipt"]))
    lost = campaign.load(checked(rejected, area["independent_receipt"]))
    assert owner["ok"] and owner["route"] and not lost["ok"] and lost["exit_code"] == 1
    assert lost["input_receipts"] == {original.name: area["owner_receipt"]["sha256"]}
    assert diagnosis["pilot"] == refs["refusal"] and not diagnosis["original_reader_passed"]
    assert not stopped["pilot_independently_verified"] and not stopped["launch_main"]
    check = diagnosis["observations"]["diagnosis"]
    for folder, tag in ((workers, "readers"), (rejected, "coordinator")):
        for item in check[tag]:
            checked(folder, item)
    binding = checked(workers, area["worker_binding"])
    payload = campaign.load(binding)
    assert payload["order"] == owner["started_cells"] == list(campaign.keys(True))
    assert payload["receipt"] == area["owner_receipt"]["sha256"]
    assert payload["reader"] == rejected.name and payload["source"] == stopped["source_commit"]
    assert payload["archive"] == original.name and payload["image"] == plan["controller_sha256"]
    previous = docs["replication"]["main"]
    earlier = archive / previous["archive_relative_path"]
    assert earlier.resolve(strict=True) == earlier and earlier.parent == archive
    main = campaign.load(checked(earlier, previous["receipt"]))
    assert main["ok"] and not main["route"] and main["source_commit"] == docs["replication"]["source_commit"]
    return original, owner, binding, payload, earlier, main


def serial_case(home, owner, plan, key, core, *, fixture_main=False, probe=False):
    """Replay an original input and only then exercise the public window function."""
    route = owner["route"]
    assert route is (not fixture_main) and home.name == owner["archive_relative_path"]
    base = "motion-" + key
    folder = home / base
    assert folder.parent == home and folder.resolve(strict=True) == folder
    packet_file = home / (base + ".json")
    assert campaign.sha(packet_file) == owner["packets"][key]
    p = campaign.load(packet_file)
    case = owner["observations"][key]
    assert p["cell_id"] == key and p["attempt_id"] == home.name and p["source_commit"] == owner["source_commit"]
    assert p["controller_sha256"] == plan["controller_sha256"] and p["host"] == "rapier_parry"
    assert p["schema_version"] == ("locolemotion_wave_ramp_input_v1" if route else "locolemotion_wave_tail_input_v1")
    assert p["decisions"] == (1560 if route else 2160)
    assert marker(home, base, "LOCO_ROUTE_RESULT ") == case["metadata"]
    raw, full, stamps = messages(folder, p, case["metadata"])
    reader = ramp if route else tail
    solved = reader.reconstruct(full, raw["samples"], case)
    assert solved is None
    views, failed = survey(key, full, raw, case["delivery"], plan["godot_version"], solved, signed=p["envelope"])
    codes, first, channel = replay(full, folder, core, p["assignment"]["profile"], views, stamps, raw)
    grade = recount(full, views, raw, codes, first, channel, case, route, solved)

    # The older main supplies its four original scores, including late vetoes.
    # Its signed packet and observed commands stay under their own replay path.
    # Only the duration dispatch receives a second, in-memory schema spelling.
    clock = full if route else dict(full, schema_version="locolemotion_wave_ramp_input_v1")

    def windows(record):
        return ramp.windows(clock, views, raw, failed, codes, first, channel, record, route, solved, grade)

    expected = {"route": 1560} if route else {"screen": 520, "previous": 1440, "one_cycle": 1800, "full": 2160}
    scores = windows(case)
    assert {k: v["decisions"] for k, v in scores.items()} == expected
    assert identity(scores) == identity(case["stride"])
    if probe:
        for name, n in expected.items():
            changed = dict(case, stride=dict(scores))
            changed["stride"][name] = dict(scores[name], decisions=n - 1)
            try:
                windows(changed)
            except AssertionError:
                continue
            raise AssertionError("Window mutation was accepted")
    grade["stride"] = scores
    grade["activation"] = reader.switches(views, case)
    grade["tracking"] = case["screen"]["raw_tracking"]
    fields = STATE + COMMAND + ("position", "schedule", "observed_input", "native_sample")
    logs = [{k: view[k] for k in fields if k in view} for view in views]
    return dict(grade=grade, signals=logs, trace=None, count=len(codes))


def exercise(plan, core):
    """Run only in the contained preflight. No result can serve as a pilot receipt."""
    from r10v_windows_job import current_in_job

    assert __debug__ and current_in_job()
    home, owner, binding, payload, prior, main = records(plan)
    for ref in owner["artifacts"]:
        p = home / ref["path"]
        assert p.resolve(strict=True) == p and p.is_relative_to(home)
        assert p.stat().st_size == ref["bytes"] and campaign.sha(p) == ref["sha256"]
    keys = payload["order"]
    digest = campaign.sha(binding)
    pieces = [jobs.partition_rows(binding, digest, i, lean=True, tail=True, ramp=True)
              for i in range(jobs.WIDTH)]
    merged = jobs.collect(keys, True, pieces, lean=True, tail=True)
    serial = {k: serial_case(home, owner, plan, k, core, probe=True) for k in keys}
    stamp = jobs.require_repetition(merged, serial)
    packets = {k: payload["cells"][k]["request"] for k in keys}
    logs = {k: serial[k]["signals"] for k in keys}
    grades = {k: serial[k]["grade"] for k in keys}
    assert identity(ramp.certify(home, packets, logs, grades, owner, True, {})) == identity(owner["result"])
    proof = dict(route=True, verified=grades, controls=9360, partition=dict(outputs=stamp))
    assert jobs.verify_join(proof, owner, payload, pieces, lean=True, timed=False, plant=False,
                            tail=True, ramp=True) == stamp
    key = keys[-1]
    wrong = dict(serial)
    wrong[key] = dict(serial[key], grade=dict(grades[key], stride={}))
    try:
        jobs.require_repetition(merged, wrong)
    except AssertionError:
        pass
    else:
        raise AssertionError("Lost serial grade was accepted")
    del merged, pieces, serial, wrong, logs
    # Two unchanged streams and an earlier fall cover positive and adverse scores.
    selected = ["rapier_parry_2_1_7_1_" + role + "_0" for role in ("r7", "neutral", "direct")]
    marks = {}
    for cell in selected:
        record = serial_case(prior, main, plan, cell, core, fixture_main=True, probe=True)
        marks[cell] = jobs.digest(identity(record["grade"]["stride"]))
    assert main["observations"][selected[-1]]["stride"]["full"]["verdict"] == "miss"
    assert not any((home.parent / plan[k]).exists() for k in ("route", "id"))
    return dict(partitions=4, pilot=keys, pilot_commands_each_pass=9360, serial_partition_digest=stamp,
                earlier_main_windows=marks, earlier_main_commands=6480, changed_window_refusals=18,
                changed_grade_refused=True, historical_route_accepted=False)
