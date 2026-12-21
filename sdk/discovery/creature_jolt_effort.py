"""Bind the four-host comparison to v5, the new design and both optimized engine images."""

import sys

from creature_batch import require
from creature_command_packet import encode
import creature_feedback_contract as stock
import creature_jolt_measurement as meter
from creature_jolt_measurement import decision as decision
from creature_command_sources import checked
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load, marker

PLAN = D / "creature_jolt_effort_v1.json"
COMPONENT = D / "creature_comparison_component_v13.json"
FIELD = "jolt_effort"
READER = D / "check_creature_jolt_effort.py"
ATTEMPT = "locolemotion_jolt_effort_attempt_v1"
PROBE = "sdk/discovery/creature_jolt_effort.gd"
IDENTITY = "sdk/discovery/creature_jolt_identity.gd"
METER = "godot_jolt_metered"
CHECKS = dict(stock.CHECKS, godot_jolt_metered=63)
GATES = stock.GATES + [("jolt-effort", "test_creature_jolt_effort", 54)]
FILES = {
    "creature_feedback_v5.json": "8ac80a86ba4c7b34857af88c6475d3138e95dcb5c194280680df03c1484ff879",
    "creature_feedback_result_v5.json": "48568f3d5f267a2d6134b2bddf6bb9d7baaf18ab1de1d3573c7269ad8656eed6",
    "creature_jolt_measurement_result_v1.json": "47ef1681caf4d7572c94aa10b91bbf4857866f51d01f03159e33565e5557b0a8",
    "creature_jolt_effort_design_v1.json": "b11567739fb4e569dbc8ab0049e8a5a09a66aca692ae6890f8bae7d1c41a0b42",
}


def keys():
    roster = stock.keys()
    return dict(roster, **{k.replace("godot_jolt_", meter.STAMP, 1): CHECKS[METER]
                          for k in roster if k.startswith("godot_jolt_")})


def host(packet):
    return METER if meter.measured(packet) else packet["host"]


def monitor(packet):
    return meter.Monitor(packet) if packet["host"] == "godot_jolt" else None


def runtime(packet, tools):
    if meter.measured(packet):
        return tools["recovery_console"], PROBE
    return tools["Godot_v4.7-stable_win64_console.exe"], stock.PROBE


def template():
    require(all(sha(D / f) == v for f, v in FILES.items()), "Jolt design or antecedent changed")
    previous = load(stock.PLAN)
    stock.validate_plan(previous)
    design = load(D / "creature_jolt_effort_design_v1.json")
    require(design["binaries"][0]["sha256"] == meter.ENGINE
            and design["ledger_scope"]["question_class"] == "finite decision"
            and load(D / "creature_feedback_result_v5.json")["status"] == "complete_transport_no_eligible_intersection"
            and load(D / "creature_jolt_measurement_result_v1.json")["status"] ==
            "stock_effort_unknown_instrumented_binary_available", "Wrong effort predecessor")
    fields = ("seed", "bodies", "body_names", "profiles", "shape_order", "controller", "route_steps", "steps",
              "frequency", "worker_limit_s", "eligibility", "screen", "provider", "controller_sha256",
              "godot_version", "executables", "runtime", "force_policy", "reply_policy", "witness_policy",
              "physical_acceptance_authority", "release_authority", "training_data_authority", "equivalence_authority",
              "challenge_evaluated")
    return dict({k:previous[k] for k in fields}, schema_version="locolemotion_jolt_effort_v1",
                ledger_scope=design["ledger_scope"], source_parent_commit=design["source"],
                id="sdk2-jolt-effort-v1", route="sdk2-jolt-effort-route-v1",
                prior=FILES, experiment=design, hosts=list(CHECKS), worlds_per_role=16,
                gate_only_controls=CHECKS, gates=[list(g) for g in GATES], storage_min_gib=16,
                godot_dependencies=previous["godot_dependencies"] + [PROBE, IDENTITY],
                instrumented_version=meter.VERSION, independent_reader=READER.relative_to(ROOT).as_posix(),
                comparison_clock="Observation and command start at 0. Motion, contact and parameters include reset and terminal. Result compares first failure events at their recorded tick and final screen disposition.",
                route_controls=528, main_controls=23040, route_native_steps=1056, main_native_steps=46080)


def validate_plan(p):
    dynamic = {"binding_digest", "source_pins"}
    require(encode({k:v for k,v in p.items() if k not in dynamic}) == encode(template()) and dynamic <= p.keys(),
            "Comparison design drift")
    names = {q["path"] for q in p["source_pins"]}
    additions = {PROBE, IDENTITY, stock.PROBE, p["independent_reader"]} | {
        "sdk/discovery/" + k for k in (*FILES, "run_creature_jolt_effort.py", "creature_jolt_effort.py",
                                        "creature_jolt_measurement.py", "creature_jolt_reconstruction.py",
                                        "test_creature_jolt_effort.py", "check_creature_feedback.py",
                                        "creature_feedback_replay.py", "run_creature_feedback.py")}
    require(len(names) == len(p["source_pins"]) and additions <= names
            and {r["path"] for r in load(stock.PLAN)["source_pins"]} <= names, "Missing prior or successor input")


def inputs(plan, run):
    head, tools, bindings = stock.inputs(plan, run, sys.modules[__name__])
    for ref in plan["experiment"]["binaries"]:
        tools[ref["role"]] = checked(ARCHIVE, ref)
    return head, tools, bindings


def fresh_packets(plan, commit, route, attempt):
    validate_plan(plan)
    packets = stock.fresh_packets(load(stock.PLAN), commit, route, attempt)
    extra = [dict(p, cell_id=p["cell_id"].replace("godot_jolt_", meter.STAMP, 1),
                  engine_sha256=meter.ENGINE, jolt_meter=meter.KIND) for p in packets if p["host"] == "godot_jolt"]
    all_packets = packets + extra
    require(len(all_packets) == 16 and [p["cell_id"] for p in all_packets] == list(keys())
            and [host(p) for p in all_packets] == [h for h in plan["hosts"] for _ in range(4)],
            "Unexpected cell order")
    return all_packets


def expected_id(metered):
    v = load(stock.PLAN)
    return dict(worlds=0, backend="Jolt Physics", frequency=120, motor_api=metered,
                version=meter.VERSION if metered else v["godot_version"],
                runtime_sha256=meter.ENGINE if metered else v["executables"]["Godot_v4.7-stable_win64.exe"])


def identify(run, folder, tools, site, result, plan):
    """Separate contained launches with fresh homes. Neither entry creates a scene."""
    result["runtime_probes"] = {}
    for active, name in [(False, "Godot_v4.7-stable_win64_console.exe"), (True, "recovery_console")]:
        stage = "identity-" + (METER if active else "godot_jolt")
        home = folder / (stage + "-home")
        home.mkdir()
        cmd = [tools[name], "--headless", "--path", site, "--log-file", folder / (stage+".log"),
               "--script", "res://" + IDENTITY]
        require(sha(site / IDENTITY) == result["project"][IDENTITY] and sha(tools[name]) == result["tool_bindings"][name],
                "Probe inputs changed")
        out = run(stage, cmd, 90, dict(APPDATA=str(home), LOCALAPPDATA=str(home)))
        data = marker(out / "stdout.log", "LOCO_MOTOR_IDENTITY ")
        result["runtime_probes"][stage] = data
        require(not (out / "stderr.log").read_bytes().strip() and not (out / "world-claimed.txt").exists()
                and "ERROR" not in (out / "stdout.log").read_text(encoding="utf8")
                and encode(data) == encode(expected_id(active)), "Engine API, version or path mismatch")


def matches_gate(record):
    require(record["schema_version"] == ATTEMPT and record["runtime_probes"] ==
            {"identity-godot_jolt": expected_id(False), "identity-" + METER:expected_id(True)}
            and record["safety_controls"] == {k:n for k, _, n in GATES}
            and record["adapter_controls"] == keys()
            and record["zero_world_gate_passed"] is True and set(record["packets"]) == set(keys())
            and all(type(q) is str and len(q) == 64 and set(q) <= set("0123456789abcdef")
                    for q in record["packets"].values())
            and not record["physical_started"] and not record["started_cells"] and not record["observations"],
            "Incomplete measurement gate")


def linked_route(plan, rev, review):
    return stock.linked_route(plan, rev, review, sys.modules[__name__])
