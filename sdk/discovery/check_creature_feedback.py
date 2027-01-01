"""Offline scalar replay, load and independent grade of a retained feedback run.
Run with assertions enabled. Launches no engine, does not edit a trial.
"""

import pathlib, json, hashlib, os, subprocess

P = pathlib.Path
D = P("sdk/discovery")
E = P("../SporeSpore_Evidence")
j = lambda f: json.loads(P(f).read_bytes())
h = lambda p: hashlib.sha256(P(p).read_bytes()).hexdigest()


def pin(f, base=P(".")):
    f = P(f)
    return dict(path=f.relative_to(base).as_posix(), sha256=h(f), byte_length=f.stat().st_size)


def verified(base, x):
    p = base / x["path"]
    assert pin(p, base)["sha256"] == x["sha256"] and p.stat().st_size == x.get(
        "byte_length", p.stat().st_size
    ), p
    return p


def verifyretained(name, sha):
    d = E / name
    assert h(d / "receipt.json") == sha
    r = j(d / "receipt.json")
    assert r["ok"] and r["source_and_input_receipts_unchanged"] and r["exit_code"] == 0
    for k in ["stdout", "stderr", "invocation"]:
        verified(d, r[k])
    for f, digest in r["input_receipts"].items():
        assert h(E / f / "receipt.json") == digest
    return j(d / "stdout.log"), dict(
        archive_relative_path=name,
        receipt=pin(d / "receipt.json", d),
        **{k: r[k] for k in ["stdout", "stderr", "invocation", "wall_s", "source_commit"]},
    )


from run_contact_sequence_native_v2 import validate_cleanup
from run_residual_native import verify_tests
from creature_batch import bridge

if not __debug__:
    raise RuntimeError("Assertions are mandatory in the feedback reader")

from creature_feedback_replay import (
    identity,
    source_words,
    words,
    double,
    messages,
    survey,
    replay,
    recount,
    contrasts,
    STATE,
    COMMAND,
)


def reconstruct_shutdown(raw, packet):
    """Enumerate the eight legal callback schedules for this terminal decision."""
    prefix = "LOCO_ROUTE_SHUTDOWN "
    suffix = "LOCO_ROUTE_RESULT "
    before, result, after = raw.partition(suffix)
    assert result and suffix not in after and prefix not in after and before.count(prefix) == 1
    row, = [line for line in before.splitlines() if line.startswith(prefix)]

    def unique(fields):
        assert len(fields) == len(dict(fields))
        return dict(fields)

    observed = json.loads(row.removeprefix(prefix), object_pairs_hook=unique)
    assert type(observed) is dict and type(observed.get("initial")) is int and observed["initial"] >= 0
    base = observed["initial"]
    n = packet["decisions"]
    solves = n
    if packet.get("schema_version") == "locolemotion_jolt_landing_input_v3":
        assert (n,packet["solver_hz"],packet["frequency"]) == (264,600,120)
        solves = 1320
    # JSON identity also distinguishes integer counts from booleans and floats.
    expected = [dict(cell=packet["cell_id"], initial=base, terminal=base+solves, tick=n,
                     empty=base+solves+delay, finish=base+solves+delay+2, nodes=29, remaining=0)
                for delay in range(1, 9)]
    assert json.dumps(observed, sort_keys=True) in [json.dumps(x, sort_keys=True) for x in expected]
    return observed


def marker(folder, role, kind):
    f = folder / role
    assert not (f / "stderr.log").read_bytes().strip()
    raw = (f / "stdout.log").read_text(encoding="utf8")
    assert "ERROR" not in raw and raw.count(kind) == 1
    if "rapier_parry" in role:
        assert "test result: ok. 1 passed; 0 failed" in raw
    if "godot_jolt" in role:
        expected = ("Godot Engine v4.7.stable.custom_build.5b4e0cb0f (2026-06-17 18:46:02 UTC) - https://godotengine.org"
                    if "godot_jolt_metered" in role else
                    "Godot Engine v4.7.stable.official.5b4e0cb0f - https://godotengine.org")
        assert raw.splitlines()[0] == expected
    return json.loads(raw.split(kind)[1].splitlines()[0])


def sources_for(plan, revision):
    numeric = j(verified(P("."), plan["numeric_result"]))
    b = numeric["reader"]
    check = verifyretained(b["archive_relative_path"], b["receipt"]["sha256"])[0]
    assert (
        numeric["report"] == check
        and check["met_criterion"]
        and check["status"] == "accepted_input"
        and check["exact_preserved"]
    )
    assert numeric["source_commit"] == check["source_commit"] == plan["source_parent_commit"]
    last = E / check["archive_relative_path"]
    assert h(last / "receipt.json") == check["receipt"]["sha256"]
    originals = j(last / "decimal-input.json")
    assert identity(source_words(originals)) == (last / "exact-input.json").read_bytes()
    cap = j(verified(P("."), plan["caps"]))
    host = j(verified(P("."), plan["delivery"]))
    assert host["report"]["by_arm"]["after"]["complete"]
    assert (
        host["report"]
        == verifyretained(
            host["independent_reader"]["archive_relative_path"],
            host["independent_reader"]["receipt"]["sha256"],
        )[0]
    )
    tie = cap["input_commands"]
    predecessor = cap["review"]
    record = E / predecessor["archive_relative_path"]
    assert verified(record, predecessor["receipt"]) == record / "receipt.json"
    records = j(record / "receipt.json")
    for item in records["artifacts"]:
        verified(record, item)
    assert records["ok"] and identity(records["result"]) == identity(cap["projection"])
    resolved = cap["projection"]["results"]
    prior = j(record / "prepared.json")
    raw = tie["command_reader"]
    second = tie["verification"]
    replay = verifyretained(second["archive_relative_path"], second["receipt"]["sha256"])[0]
    assert identity(replay) == identity(tie["reconstruction"]) and replay["usable"]
    commands = verifyretained(raw["archive_relative_path"], raw["receipt"]["sha256"])[0]
    assert commands["failures"] == 0 and commands["controls"] == 10 and len(commands["results"]) == 48
    assert plan["body_ids"] == [q["body"] for q in prior] == [q["body"] for q in resolved] and plan[
        "bodies"
    ] == [0, 2]

    packets = {}
    for host in ("mujoco", "rapier_parry", "godot_jolt"):
        for body, number, p0 in zip(prior, (0, 2), originals, strict=True):
            raw = [row for row in commands["results"] if row["host"] == host and row["body"] == number]
            frames = [f["mapping"] for f in sorted(raw, key=lambda a: a["step"])]
            n = f"{host}_{number}"
            assert len(frames) == 8 and [r["semantic_step"] for r in frames] == list(range(8))
            assert (
                p0["name"] == body["body"]
                and p0["xml"] == body["xml"]
                and p0["morphology"] == body["morphology"]
            )
            assert p0["lateral_velocity_m_s"] == 0.001 and p0["seed"] == 1061249 and p0["validate_only"]
            signed = []
            (stream,) = [x for x in replay["streams"] if x["body"] == number]
            for t, frame in enumerate(frames):
                target = [(-1 if host == "godot_jolt" else 1) * x for x in stream["targets"][t]]
                act = frame["ordered_commands"]
                assert (
                    len(act) == 8
                    and [x["actuator_id"] for x in act] == body["morphology"]["ordered_actuator_ids"]
                )
                assert all(not x["host_clamped"] and x["native_target_position_rad"] is None for x in act)
                assert list(map(double, target)) == [double(x["host_target_velocity_rad_s"]) for x in act]
                signed.append(list(map(words, target)))
            packets[n] = dict(
                p0,
                host=host,
                cell_id=n,
                attempt_id=plan["id"],
                source_commit=revision,
                frames=frames,
                target_bits=signed,
                validate_only=False,
            )
    return packets


def inputs(plan, rev, role, attempt):
    previous = j(verified(P("."), plan["delivery_result"]))
    numeric = j(verified(P("."), plan["initial_result"]))
    assert numeric["source_commit"] == plan["delivery_commit"] == previous["source_commit"]
    assert plan["schema_version"] == "locolemotion_feedback_walk_v5"
    assert plan["witness_policy"] == "before_after_copy_and_point_ids_v1"
    assert plan["id"] == "sdk2-feedback-walk-v5" and plan["route"] == "sdk2-feedback-walk-route-v5"
    assert h(D / "test_creature_feedback_witness.py") == plan["witness_tests_sha256"]
    contact = j(verified(P("."), plan["contact_interruption"]))
    v4 = j(verified(P("."), contact["plan"]))
    assert v4["id"] == "sdk2-feedback-walk-v4" and v4["route"] == "sdk2-feedback-walk-route-v4"
    assert contact["source_commit"] == plan["witness_design"]["source"] == plan["source_parent_commit"]
    assert contact["next"] == plan["id"] == plan["witness_design"]["experiment"]
    assert contact["status"] == "incomplete_jolt_shape_pair_after_eight_full_starts"
    assert contact["counts"] == {"observed": 8, "invalid": 1, "not_started": 3}
    assert contact["first"]["site"] == "rear_right_foot" and contact["first"]["tick"] == 1365
    assert contact["first"]["reading"]["issues"] == ["ids"] and contact["first"]["reading"]["raw"] == 2
    assert v4["cpu_interval"]["fixture"] == plan["cpu_interval"]["fixture"]
    assert all(plan[k] == v4[k] for k in (
        "cpu_interruption", "eligibility", "profiles", "route_steps", "steps", "seed", "controller_sha256",
        "controller", "budget", "screen", "measurement", "coverage", "stop", "worker_limit_s", "frequency",
    ))
    halt = j(verified(P("."), plan["cpu_interruption"]))
    assert halt["source_commit"] == v4["source_parent_commit"] and halt["next"] == v4["id"]
    assert halt["status"] == "route_interrupted_cpu_pair_check_after_one_solve" and not halt["main_started"]
    earlier = j(verified(P("."), halt["plan"]))
    assert earlier["route"] == "sdk2-feedback-walk-route-v3"
    assert halt["counts"] == {"invalid": 1, "observed": 8, "not_started": 3}
    assert halt["failure"]["old"] is False and halt["failure"]["unpacked"] is True
    policy = plan["cpu_interval"]
    assert policy["policy"] == "accepted_targets_and_digest_v1"
    assert len(policy["fixture"]) == 4
    for name, digest in policy["fixture"].items():
        assert h(E / earlier["route"] / name) == digest
    assert h(D / "creature_feedback_cpu.py") == policy["cpu_sha256"]
    assert h(D / "test_creature_feedback_cpu.py") == policy["tests_sha256"]
    assert all(plan[k] == earlier[k] for k in (
        "eligibility", "profiles", "seed",
        "controller_sha256", "coverage", "interruption", "force_result", "transport_plan", "stop",
        "route_steps", "steps", "controller", "budget", "measurement", "screen"))
    broken = j(verified(P("."), plan["interruption"]))
    original = j(verified(P("."), broken["plan"]))
    assert broken["source_commit"] == earlier["source_parent_commit"]
    assert original["delivery_commit"] == plan["delivery_commit"]
    assert broken["status"] == "full_feedback_interrupted_one_observed_three_invalid_eight_unstarted"
    assert broken["scores"]["counts"]["access_logs"] == 6 and broken["scores"]["counts"]["replies"] == 5013
    inward = j(verified(P("."), plan["force_result"]))
    assert inward["source_commit"] == earlier["source_parent_commit"]
    assert inward["assessment"]["counts"]["reduced"] == 8 and inward["assessment"]["counts"]["proposed_excesses"] == 0
    assert plan["force_policy"] == "inward_both_products_v1"
    assert plan["reply_policy"] == "complete_count_consumption_digest_v1"
    fixture = E / "sdk2-feedback-walk-v2" / "motion-godot_jolt_0_baseline"
    assert {key: h(fixture / key) for key in ("ask_0692.json", "reply_0692.json")} == plan["transport_plan"]["fixture"]
    assert all(original[k] == plan[k] for k in ("eligibility", "delivery_result", "initial_result", "controller_sha256"))
    prior = j(verified(P("."), previous["contract"]))
    assert previous["all_six_verified"] and previous["owner"]["success"]
    for x in (previous["independent"], numeric["first_reader"], numeric["independent"]):
        proof, bind = verifyretained(x["archive_relative_path"], x["receipt"]["sha256"])
        assert bind == x
        if x == previous["independent"]:
            assert proof == previous["owner"]
    build = j(verified(P("."), plan["provider"]))["postbuild"]
    image = verified(E / build["archive_relative_path"], build["binary"])
    assert build["binary"]["sha256"] == plan["controller_sha256"]
    assert (
        verifyretained(build["archive_relative_path"], build["receipt"]["sha256"])[0]["image"]
        == build["binary"]
    )
    prepared = sources_for(prior, rev)
    assert (
        plan["route_steps"] == 33
        and plan["steps"] == 1440
        and plan["frequency"] == 120
        and plan["worlds_per_role"] == 12
    )
    assert plan["gate_only_controls"] == dict(mujoco=20, rapier_parry=44, godot_jolt=55)
    assert plan["profiles"] == ["baseline", "joint_population_27"] and plan["seed"] == 1061250
    assert plan["eligibility"] == j(D / "creature_breadth_v1.json")["selection"]
    packets = {}
    for base, p in prepared.items():
        for a in plan["profiles"][:: 1 if base.endswith("_0") else -1]:
            k = base + "_" + a
            packets[k] = dict(
                p,
                cell_id=k,
                arm=a,
                attempt_id=attempt,
                seed=1061250,
                controller_sha256=h(image),
                input_only_controls=8,
                feedback_schema="locolemotion_feedback_session_v3",
                frequency=120,
                decisions=33 if role else 1440,
            )
    assert len(packets) == 12
    library = j(D / "creature_breadth_v1.json")["population_spec"]["profiles"]
    return packets, {a["id"]: a for a in library if a["id"] in plan["profiles"]}, image


def inspect_feedback(name, effort=False, *, signed=False, warning=False, stride=False, lean=False, timed=False, plant=False, reach=False, cycle=False,
                     neutral=False, tail=False, landing=False, metered_drop=False, ramp=False, early=False):
    assert type(early) is bool and (not early or stride and not (lean or tail or ramp or landing))
    assert type(ramp) is bool and (not ramp or tail and not landing)
    assert type(metered_drop) is bool and (not metered_drop or landing is True)
    assert type(landing) is bool and (not landing or effort and signed and not (warning or stride))
    if metered_drop:
        import check_creature_jolt_landing_inputs as prepared
        import creature_jolt_landing_jobs as prepared_jobs
    elif landing:
        import check_creature_rapier_landing_inputs as prepared
        import creature_rapier_landing_jobs as prepared_jobs
    assert type(tail) is bool and (not tail or lean and not (neutral or cycle or reach or plant or timed))
    assert type(neutral) is bool and (not neutral or lean and not (cycle or reach or plant or timed))
    assert type(cycle) is bool and (not cycle or reach)
    assert type(reach) is bool and (not reach or plant and lean and not timed)
    assert type(plant) is bool and (not plant or lean and not timed)
    assert type(lean) is type(timed) is bool and (not lean or stride) and (not timed or lean)
    if stride:
        assert effort and signed and not warning
        if early:
            import check_creature_jolt_lean_inputs as continuation
            import check_creature_jolt_lean_replay as experiment
            import creature_jolt_lean_jobs as jobs
        elif ramp:
            import check_creature_wave_ramp_inputs as continuation
            import check_creature_wave_ramp_replay as experiment
            import creature_wave_ramp_jobs as jobs
        elif tail:
            import check_creature_wave_tail_inputs as continuation
            import check_creature_wave_tail_replay as experiment
            import creature_wave_tail_jobs as jobs
        elif neutral:
            import check_creature_neutral_return_inputs as continuation
            import check_creature_neutral_return_replay as experiment
            import creature_neutral_return_jobs as jobs
        elif cycle:
            import check_creature_cycle_watch_inputs as continuation
            import check_creature_cycle_watch_replay as experiment
            import creature_reach_return_jobs as jobs
        elif reach:
            import check_creature_reach_return_inputs as continuation
            import check_creature_plant_return_replay as experiment
            import creature_reach_return_jobs as jobs
        elif plant:
            import check_creature_plant_return_inputs as continuation
            import check_creature_plant_return_replay as experiment
            import creature_plant_return_jobs as jobs
        elif timed:
            import check_creature_timed_return_inputs as continuation
            import check_creature_timed_return_replay as experiment
            import creature_timed_return_jobs as jobs
        elif lean:
            import check_creature_lean_return_inputs as continuation
            import check_creature_lean_return_replay as experiment
            import creature_lean_return_jobs as jobs
        else:
            import check_creature_stride_transfer_inputs as continuation
            import check_creature_stride_transfer_replay as experiment
            import creature_stride_transfer_jobs as jobs
    if warning:
        assert signed and effort
        import check_creature_rapier_alarms as review
    if signed:
        import creature_signed_reconstruction as transfer
        assert effort
    if effort:
        import creature_jolt_reconstruction as meter
    assert P(name).name == name
    d = E / name
    assert d.resolve().parent == E.resolve()
    f = D / ("creature_jolt_effort_v1.json" if effort else "creature_feedback_v5.json")
    if signed:
        f = D / ("creature_rapier_warning_v1.json" if warning else "creature_signed_feedback_v2.json")
    if stride:
        f = D / ("creature_jolt_lean_v2.json" if early else
                 "creature_wave_ramp_v3.json" if ramp else "creature_wave_tail_v1.json" if tail else "creature_neutral_return_v4.json" if neutral else
                 "creature_cycle_watch_v2.json" if cycle else "creature_reach_return_v1.json" if reach else
                 "creature_plant_return_v1.json" if plant else "creature_timed_return_v1.json" if timed else
                 "creature_lean_return_v3.json" if lean else "creature_stride_transfer_v1.json")
    if landing:
        f = D / ("creature_jolt_landing_v3.json" if metered_drop else "creature_rapier_landing_v2.json")
    plan = j(f)
    prior = prepared.design(plan) if landing else continuation.design(plan) if stride else review.design(plan) if warning else transfer.design(plan) if signed else meter.design(plan) if effort else plan
    r = j(d / "receipt.json")
    start = j(d / "declaration.json")
    live = r["physical_launch_requested"]
    route = r["route"]
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    if live:
        s = j(D / ("creature_comparison_component_v13.json" if effort else "creature_comparison_component_v12.json"))
        field = "jolt_effort" if effort else "feedback"
        if signed:
            s = j(D/("creature_comparison_component_v27.json" if warning else "creature_comparison_component_v23.json"))
            field = "rapier_warning" if warning else "signed_feedback"
            if landing:
                s = j(D / ("creature_comparison_component_v74.json" if metered_drop else "creature_comparison_component_v68.json"))
                field = "jolt_landing" if metered_drop else "rapier_landing"
            if stride:
                s = j(D / ("creature_comparison_component_v93.json" if early else
                           "creature_comparison_component_v88.json" if ramp else
                           "creature_comparison_component_v62.json" if tail else
                           "creature_comparison_component_v60.json" if neutral else
                           "creature_comparison_component_v48.json" if cycle else
                           "creature_comparison_component_v39.json" if reach else
                           "creature_comparison_component_v36.json" if plant else
                           "creature_comparison_component_v31.json" if timed else
                           "creature_comparison_component_v30.json" if lean else "creature_comparison_component_v28.json"))
                field = "jolt_lean" if early else "wave_ramp" if ramp else "wave_tail" if tail else "neutral_return" if neutral else "cycle_watch" if cycle else "reach_return" if reach else "plant_return" if plant else "lean_return" if lean else "stride_transfer"
            assert subprocess.check_output(["git","rev-parse","HEAD^"]).decode().strip() == plan["source_parent_commit"]
        assert verified(P("."), s[field]) == f and name == plan["route" if route else "id"]
    else:
        assert (signed or route) and name.startswith(plan["id"] + "-gate-") and rev == plan["source_parent_commit"]
    for ref in plan["source_pins"]:
        verified(P("."), ref)
    assert start.pop("plan") == plan and r["source_commit"] == start["source_commit"] == rev
    for k in (
        "archive_relative_path",
        "ledger_scope",
        "tool_bindings",
        "declaration_sha256",
        "bindings",
        "route",
        "review",
        "route_binding",
        "physical_launch_requested",
        "synthetic",
    ):
        assert r[k] == start[k]
    assert r["declaration_sha256"] == h(f) and r["synthetic"] is not live
    assert (
        not start["physical_started"]
        and not start["zero_world_gate_passed"]
        and r["archive_relative_path"] == name
    )
    assert not any(
        r[k]
        for k in (
            "training_data_authority",
            "model_trained",
            "release_authority",
            "equivalence_authority",
            "physical_acceptance_authority",
        )
    )
    assert hashlib.sha256(identity(r["bindings"])).hexdigest() == plan["binding_digest"]
    tools = dict(plan["executables"], **plan["runtime"], feedback=plan["controller_sha256"])
    if effort:
        schema = "locolemotion_signed_feedback_attempt_v2" if signed else "locolemotion_jolt_effort_attempt_v1"
        if warning:
            schema = "locolemotion_rapier_warning_attempt_v1"
        if stride:
            schema = ("locolemotion_jolt_lean_attempt_v1" if early else
                      "locolemotion_wave_ramp_attempt_v3" if ramp else
                      "locolemotion_wave_tail_attempt_v1" if tail else
                      "locolemotion_neutral_return_attempt_v4" if neutral else
                      "locolemotion_cycle_watch_attempt_v2" if cycle else
                      "locolemotion_reach_return_attempt_v1" if reach else
                      "locolemotion_plant_return_attempt_v1" if plant else
                      "locolemotion_timed_return_attempt_v1" if timed else "locolemotion_lean_return_attempt_v1"
                      if lean else "locolemotion_stride_transfer_attempt_v1")
        if landing:
            schema = "locolemotion_jolt_landing_attempt_v3" if metered_drop else "locolemotion_rapier_landing_attempt_v2"
        assert r["schema_version"] == schema and r["ledger_scope"] == plan["ledger_scope"]
        if signed:
            assert r["world_limit"] == plan["route_worlds" if route else "main_worlds"]
        for b in plan["experiment"]["binaries"]:
            tools[b["role"]] = h(verified(E, b))
    assert r["tool_bindings"] == tools
    for section in ("source", "runtime"):
        for path, digest in r["bindings"][section].items():
            assert h(path) == digest
    refs = {x["path"]: x for x in r["artifacts"]}
    assert len(refs) == len(r["artifacts"]) and set(refs) == {
        q.relative_to(d).as_posix() for q in d.rglob("*") if q.is_file() and q != d / "receipt.json"
    }
    for a in refs.values():
        assert verified(d, a).stat().st_size == a["bytes"]
    out = dict(
        archive_relative_path=d.name,
        receipt=pin(d / "receipt.json", d),
        declaration=pin(d / "declaration.json", d),
        source_commit=rev,
        plan=pin(f),
        inventory_files=len(refs),
        bytes=sum(q["bytes"] for q in refs.values()),
        physical_started=r["physical_started"],
        claimed=r["claimed_worlds"],
        observed=len(r["observations"]),
        dispositions=r["dispositions"],
        owner_s=r["wall_s"],
        by_stage_s=r["wall_by_stage_s"],
        route=route,
        controller_s=r["controller_wall_s"],
        prior=r["route_binding"],
        worlds=0,
        controls=0,
        verified={},
        invalid={},
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )
    if early or plant or timed or neutral or tail or landing:
        assert type(r["inventory_ns"]) is int and r["inventory_ns"] > 0
        out["inventory_ns"] = r["inventory_ns"]
    stages = list(r["wall_by_stage_s"])
    for phase in stages:
        validate_cleanup(j(d / phase / "cleanup.json"))
    out["cleanup_jobs"] = len(stages)
    assert r["ok"] or r.get("error")
    if not r["zero_world_gate_passed"]:
        assert (
            not r["ok"]
            and not r["physical_started"]
            and not r["claimed_worlds"]
            and not (d / "consumed.json").exists()
        )
        return dict(out, status="gate_refused", complete=False, success=False)
    if route or (signed and not live):
        assert not r["review"] and not r["route_binding"]
    else:
        prv = r["route_binding"]
        prev, check = verifyretained(prv["verification"], prv["verification_sha256"])
        source = E / prv["source"]
        assert prev["success"] and prev["complete"] and prv["verification"] == r["review"]
        assert prev["archive_relative_path"] == prv["source"] == plan["route"]
        assert prev["worlds"] == plan["route_worlds" if signed else "worlds_per_role"]
        assert prev["controls"] == (264 if landing else 300 if early else 1560 if tail else 1200 if lean else 209 if stride else 145 if signed else 33) * prev["worlds"]
        if landing:
            assert prev["decision"]["route_ready"] and prev["decision"]["assessment"] is None
            prepared_jobs.recheck(prev, prv["verification"])
        if stride:
            assert prev["decision"]["all_switched"]
            if lean or early:
                assert prev["decision"]["route_ready"] and prev["decision"]["assessment"] is None
            else:
                assert prev["decision"]["carryover"] is None
            jobs.recheck(prev, prv["verification"])
        assert prev["route"] and prev["source_commit"] == check["source_commit"] == rev
        assert prev["receipt"]["sha256"] == prv["owner_sha256"] == h(source / "receipt.json")
        assert prev["decision"] == j(source / "receipt.json")["result"]
        assert not prev["decision"]["observed_before_response"] and prev["decision"]["all_delivered"]
    if signed:
        if landing:
            packets, library, image = prepared.inputs(plan, rev, route, name)
        elif stride:
            packets, library, image = continuation.inputs(plan, rev, route, name)
        elif warning:
            packets, library, image = review.inputs(prior,rev,route,name)
        else:
            packets, library, image = transfer.inputs(plan, rev, route, name)
        assert len(packets) == r["world_limit"]
    else:
        packets, library, image = inputs(prior, rev, route, name)
        if effort:
            packets.update(meter.expand(packets))
    ids = list(packets)
    assert (
        r["safety_controls"] == {k: n for k, _, n in plan["gates"]}
        and sum(r["safety_controls"].values()) == (prepared.TOTAL if landing else continuation.TOTAL if (lean or early) else 939 if stride else 755 if warning else 729 if signed else 379 if effort else 325)
        and r["safety_controls"]["feedback-witness"] == 32
    )
    if stride:
        continuation.launch_evidence(plan, d)
    for k, _, count in plan["gates"]:
        verify_tests(d / (k + "-gate"), count)
    assert h(d / "rapier-cap-check.exe") == r["image_sha256"]
    for filename, digest in r["project"].items():
        assert h(d / "isolated" / filename) == digest
        if filename != "project.godot":
            assert h(filename) == digest
    if metered_drop:
        assert not (d / "isolated" / "override.cfg").exists()
        prepared.check_project((d / "isolated" / "project.godot").read_bytes())
        assert r["project"]["project.godot"] == plan["contact_cache"]["project_sha256"]
    config = (d / "isolated" / "project.godot").read_text(encoding="utf8")
    assert all(
        t in config
        for t in (
            '3d/physics_engine="Jolt Physics"',
            "3d/default_gravity=9.8\n",
            "physics_ticks_per_second=120\n",
        )
    )
    expected = [k + "-gate" for k, _, _ in plan["gates"]] + ["build"] + ["probe-" + k for k in ids]
    gate = j(d / "gate-receipt.json")
    if effort:
        expected = meter.check_engines(d, plan, r, gate, marker) + expected
    assert (
        gate["completed_stages"] == expected
        and not gate["started_cells"]
        and not gate["physical_started"]
        and gate["zero_world_gate_passed"]
    )
    assert all(
        gate[k] == r[k]
        for k in (
            "safety_controls",
            "source_commit",
            "declaration_sha256",
            "packets",
            "bindings",
            "adapter_controls",
        )
    )
    def lane(p):
        return "godot_jolt_metered" if effort and "jolt_meter" in p else p["host"]
    assert r["adapter_controls"] == {k: plan["gate_only_controls"][lane(p)] for k, p in packets.items()}
    for k, p in packets.items():
        tag = p["host"] == "godot_jolt"
        base = source_words(p) if tag else p
        path = "probe-" + k
        probe = dict(p, validate_only=True)
        assert (d / (path + ".json")).read_bytes() == identity(source_words(probe) if tag else probe)
        assert marker(d, path, "LOCO_ROUTE_CHECK ") == dict(
            body=p["name"], controls=r["adapter_controls"][k], worlds=0
        )
        if landing and not metered_drop:
            prepared.check_floor_queries(plan, marker(d, path, "LOCO_FLOOR_QUERIES "))
        assert not (d / path / "world-claimed.txt").exists()
        assert r["packets"][k] == hashlib.sha256(identity(base)).hexdigest()
    out.update(
        gate=pin(d / "gate-receipt.json", d),
        source_pins=len(plan["source_pins"]),
        packets=r["packets"],
        gate_controls=sum(r["safety_controls"].values()),
        adapter_controls=sum(r["adapter_controls"].values()),
        image_sha256=r["image_sha256"],
    )
    if not live or not (d / "consumed.json").is_file():
        assert (
            not r["observations"]
            and not r["started_cells"]
            and not r["claimed_worlds"]
            and not r["physical_started"]
        )
        assert not (d / "consumed.json").exists() and not (live and r["ok"])
        return dict(
            out,
            status="synthetic_only" if r["ok"] else "preclaim_interruption",
            complete=r["ok"],
            success=False,
        )
    claim = j(d / "consumed.json")
    assert claim["attempt_id"] == d.name and claim["source_commit"] == rev and claim["gate_complete"]
    assert claim["packets"] == r["packets"] and claim["gate_receipt_sha256"] == out["gate"]["sha256"]
    assert (
        claim["route"] is route
        and claim["route_binding"] == r["route_binding"]
        and claim["declaration_sha256"] == h(f)
    )
    assert set(r["dispositions"]) == set(ids) and len(set(r["started_cells"])) == len(r["started_cells"])
    out["claim"] = pin(d / "consumed.json", d)
    if landing:
        return prepared_jobs.confirm(d, packets, library, image, r, plan, out, expected)
    core = bridge.LocomotionCore(image)
    logs, traces, histories = {}, {}, {}
    stopped = set()
    partitioned = stride and r["ok"]
    if partitioned:
        audit, panels = jobs.run(d, packets, library, image, r, plan, route)
        if not route:
            for k, row in panels.items():
                logs[k] = row["signals"]
                out["verified"][k] = row["grade"]
                out["worlds"] += 1
                out["controls"] += row["count"]
                if packets[k]["host"] == "godot_jolt":
                    traces[k] = row["trace"]
                else:
                    assert row["trace"] is None

    # Replay the complete pilot again here. Interrupted attempts always follow the serial path.
    for k, p in (() if partitioned and not route else packets.items()):
        path = "motion-" + k
        where = d / path
        status = r["dispositions"][k]
        if k not in r["started_cells"]:
            assert not where.exists() and status == "not_started" and not r["ok"]
            continue
        assert lane(p) not in stopped and (not signed or not stopped)
        assert h(d / (path + ".json")) == r["packets"][k]
        if status == "invalid":
            assert not r["ok"] and k in r["errors"] and k not in r["observations"]
            stopped.add(lane(p))
            import re

            ordered = sorted(item.name for item in where.iterdir() if item.is_file())
            out["invalid"][k] = dict(
                sidecars=[item for item in ordered if item.endswith(".access.json")],
                pending=[item for item in ordered if item.endswith(".writing")],
                asked=sum(bool(re.fullmatch(r"ask_[0-9]{4}\.json", item)) for item in ordered),
                answered=sum(bool(re.fullmatch(r"reply_[0-9]{4}\.json", item)) for item in ordered),
                cleanup=pin(where / "cleanup.json", d),
                stdout=pin(where / "stdout.log", d),
                stderr=pin(where / "stderr.log", d),
            )
            continue
        assert (where / "world-claimed.txt").read_text() == p["name"] and status == "observed"
        case = r["observations"][k]
        metadata = marker(d, path, "LOCO_ROUTE_RESULT ")
        assert metadata == case["metadata"] and metadata["engine"] == p["host"]
        if signed and p["host"] == "godot_jolt":
            reconstruct_shutdown((where / "stdout.log").read_text(encoding="utf8"), p)
        raw, full, stamps = messages(where, p, metadata)
        if stride:
            from creature_stride_transfer_jobs import reconstruct_delivery
            solved = reconstruct_delivery(full, raw["samples"], case, experiment, meter, plant, timed, neutral, tail, ramp, early)
        else:
            solved = meter.reconstruct(full, raw["samples"], case) if effort else None
        version = plan["instrumented_version"] if solved is not None else plan["godot_version"]
        if signed:
            views, failed = survey(k, full, raw, case["delivery"], version, solved, signed=p["envelope"])
        else:
            views, failed = survey(k, full, raw, case["delivery"], version, solved)
        codes, first, condition = replay(full, where, core, library[p["arm"]], views, stamps, raw)
        grade = recount(full, views, raw, codes, first, condition, case, route, solved)
        if effort and p["host"] == "godot_jolt":
            traces[k] = meter.streams(where, raw, case)
            grade["solved_motors"] = solved
        if stride:
            grade["stride"] = experiment.windows(full, views, raw, failed, codes, first, condition,
                                                  case, route, solved, grade)
            grade["activation"] = experiment.switches(views, case, p) if plant or timed else experiment.switches(views, case)
        elif signed:
            grade["signed"] = transfer.row(p,grade,views,case,route)
        if warning:
            histories[k] = review.recover(full,raw,case)
        grade["tracking"] = case["screen"]["raw_tracking"]
        out["verified"][k] = grade
        fields = STATE + COMMAND
        if stride:
            fields += ("position", "schedule", "observed_input")
            if lean:
                fields += ("native_sample",)
        logs[k] = [{field: x[field] for field in fields if field in x} for x in views]
        out["controls"] += len(codes)
        out["worlds"] += 1
        del views, raw
    if partitioned:
        if route:
            serial = {
                k: dict(signals=logs[k], grade=out["verified"][k], trace=traces.get(k),
                        count=len(logs[k])-1)
                for k in ids
            }
            audit["serial"] = jobs.require_repetition(panels, serial)
        out["partition"] = audit
        del panels
    assert set(logs) == set(r["observations"])
    if not r["ok"]:
        return dict(out, status="invalid", complete=False, success=False)
    assert (
        r["source_runtime_unchanged"]
        and r["started_cells"] == ids
        and not r["errors"]
        and r["physical_started"]
    )
    assert r["completed_stages"] == expected + ["motion-" + k for k in ids] and set(stages) == set(
        r["completed_stages"]
    )
    assert sorted(r["claimed_worlds"]) == sorted("motion-" + k for k in ids)
    if signed:
        if stride:
            assert partitioned and (not route or audit["serial"] == audit["outputs"])
            decision = experiment.certify(d, packets, logs, out["verified"], r, route, traces)
            assert out["controls"] == decision["controls"] == plan["route_controls" if route else "main_controls"]
            assert out["worlds"] == decision["worlds"] == r["world_limit"]
            technical = decision["all_delivered"] and decision["all_switched"] and not decision["observed_before_response"]
            if early:
                admitted = technical and decision["route_ready"] if route else decision["assessment"]["lead"]
                return dict(out, status="jolt_lean_route" if route else "jolt_lean", complete=True,
                            delivery_review=technical, success=admitted, decision=decision)
            if lean:
                path_ok = decision["route_ready"] if route else technical and all(t["identified"] for t in decision["matched"])
                if tail:
                    phase = ("ramp_route" if route else "wave_ramp") if ramp else ("tail_route" if route else "wave_tail")
                    return dict(out, status=phase, complete=True,
                                success=path_ok and (decision["coverage"] if route else
                                                    any(decision["assessment"]["persists"].values())),
                                delivery_review=path_ok, decision=decision)
                if neutral:
                    return dict(out, status="neutral_route" if route else "neutral_return", complete=True,
                                success=path_ok and (decision["coverage"] if route else decision["neutral_lead"]),
                                delivery_review=path_ok, decision=decision)
                if cycle:
                    timing = decision["cycle"]
                    return dict(out, status="cycle_route" if route else "cycle_watch", complete=True,
                                success=path_ok and (timing["coverage"] if route else timing["speed_lead"]),
                                delivery_review=path_ok, decision=decision)
                scored = path_ok if route else decision["assessment"]["joint_lead" if reach else "finite_lead"]
                return dict(out, status=("reach_route" if route else "reach_return") if reach else (
                            "plant_route" if route else "plant_return") if plant else (
                            "timed_route" if route else "timed_return") if timed else (
                            "lean_route" if route else "lean_return"), complete=True,
                            success=scored, delivery_review=path_ok, decision=decision)
            scored = technical if route else (not decision["observed_before_response"]
                                                and decision["carryover"]["measured_transfer_lead"])
            return dict(out, status="stride_route" if route else "stride_transfer", complete=True,
                        success=scored, delivery_review=technical, decision=decision)
        if warning:
            decision = review.certify(packets, logs, out["verified"], r, route, plan, histories)
            assert out["controls"] == decision["controls"] == plan["route_controls" if route else "main_controls"]
            assert out["worlds"] == decision["worlds"] == r["world_limit"]
            return dict(out, status="warning_route" if route else "warning_diagnostic", complete=True,
                        success=decision["all_delivered"] if route else decision["warnings"]["diagnostic_lead"],
                        delivery_review=decision["all_delivered"], decision=decision)
        decision = transfer.certify(d, packets, logs, out["verified"], r, route, traces, prior, plan)
        assert out["controls"] == decision["controls"] == plan["route_controls" if route else "main_controls"]
        assert out["worlds"] == r["world_limit"]
        technical = decision["all_delivered"] and not decision["observed_before_response"]
        return dict(out, status="signed_route" if route else "signed_comparison", complete=True,
                    success=technical and (route or bool(decision["carryover"]["leads"])), decision=decision,
                    delivery_review=technical)
    if effort:
        decision = meter.dual(packets, logs, out["verified"], route, traces)
        assert identity(decision) == identity(r["result"])
        assert out["controls"] == plan["route_controls" if route else "main_controls"]
        assert out["worlds"] == 16
    else:
        decision = contrasts(packets, logs, out["verified"], route)
        assert decision == r["result"] and len(decision["paired"]) == 18
    outcome = (
        decision["all_delivered"]
        and not decision["observed_before_response"]
        and (route or bool(decision["common"]))
    )
    return dict(
        out,
        status="feedback_route" if route else "walking_comparison",
        complete=True,
        success=outcome,
        decision=decision,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"]), allow_nan=False, separators=(",", ":")
        )
    )
