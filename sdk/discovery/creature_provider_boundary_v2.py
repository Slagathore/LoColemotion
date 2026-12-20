"""Zero-world successor for command identity on withdrawal and explicit reset."""
import copy
import hashlib
import json
from pathlib import Path

import creature_provider_boundary as v1

PLAN = Path(__file__).with_name("creature_provider_boundary_v2.json")
# Epoch increment, cleared sequence, empty opaque state.
RESET = {"reset":(0,0,0), "epoch_only":(1,0,0), "zero_sequence_only":(0,1,0),
         "empty_only":(0,0,1), "missing_epoch":(0,1,1), "missing_empty":(1,1,0),
         "missing_sequence":(1,0,1), "complete_reset":(1,1,1)}
SIGNED = {"negative_zero":"absent", "signed_refused":"refused", "signed_invalid":"refused",
          "signed_stale":"refused", "signed_proposal":"applied", "signed_reset":"reset"}


def request(core, case):
    if case in SIGNED:
        item = v1.scenario(core,"negative_zero")
        if case == "negative_zero":
            return item
        reply = v1.fixture._response(core,item,status=SIGNED[case])
        if case == "signed_invalid":
            reply["next_memory"]["weights_mutated"] = True
        if case == "signed_stale":
            reply["request_id"] = "old"
        item["provider_response"] = reply
    elif case in RESET:
        item = v1.scenario(core,"reset")
    else:
        return v1.scenario(core,case)
    if case in RESET or case == "signed_reset":
        changes = RESET.get(case,(1,1,1))
        prior = item["provider_request"]["provider_memory"]
        nxt = item["provider_response"]["next_memory"]
        if changes[0]:
            nxt["reset_epoch"] = prior["reset_epoch"] + 1
        if changes[1]:
            nxt["sequence"] = 0
        if changes[2]:
            nxt["opaque_state"] = {}
            nxt["opaque_state_sha256"] = v1.fixture.EMPTY_STATE_DIGEST
    return item


def evaluate(row, expected):
    problems = v1.grade(row,expected)
    if expected == "ACTUATION_INVALID":
        if any(call != {"failure_code":expected} for call in row["calls"]):
            problems.append("expected_host_error")
        return problems
    value = row["calls"][0]
    base = row["request"]["provider_request"]
    reply = row["request"]["provider_response"]
    if "failure_code" in value:
        return problems + ["unexpected_host_error"]
    accepted = expected not in ("provider_absent","invalid_provider_response","request_identity_mismatch")
    memory = reply["next_memory"] if accepted else base["provider_memory"]
    if value["next_memory"] != memory or value["provider_status"] != (reply["status"] if accepted else None):
        problems.append("memory_or_status")
    active = expected == "none"
    before = base["deterministic_baseline"]["ordered_commands"]
    for i,(raw,cmd,limit) in enumerate(zip(before,value["ordered_commands"],
            base["safety_envelope"]["ordered_actuator_limits"],strict=True)):
        orig = raw["combined_canonical_target_velocity_rad_s"]
        speed = raw["maximum_target_speed_rad_s"]
        prior = limit["previous_applied_correction_rad_s"]
        bound = limit["maximum_absolute_correction_rad_s"]
        change = limit["maximum_slew_per_step_rad_s"]
        proposed = reply["ordered_corrections"][i]["canonical_velocity_delta_rad_s"] if active else 0.
        limited = max(-bound,min(bound,proposed))
        applied = max(prior-change,min(prior+change,limited)) if active else 0.
        final = (orig+applied) if active else orig
        if row["case"] in SIGNED and not v1.exact(orig,-0.):
            problems.append(f"signed_input_{i}")
        if not (v1.exact(cmd["baseline_canonical_target_velocity_rad_s"],orig)
                and v1.exact(cmd["maximum_target_speed_rad_s"],speed)
                and v1.exact(cmd["proposed_correction_rad_s"],proposed)
                and v1.exact(cmd["applied_correction_rad_s"],applied)
                and cmd["absolute_correction_clamped"] is (proposed!=limited)
                and cmd["slew_clamped"] is (active and applied!=limited)
                and cmd["final_speed_clamped"] is (abs(final)>speed)
                and cmd["valid_through_step"]==raw["valid_through_step"]):
            problems.append(f"command_fields_{i}")
    return problems


def conformance(core):
    f = v1.fixture
    return [cell(core) for cell in (f._cell_a0_contract, f._cell_a1_absent_provider,
            f._cell_a2_bounded_application, f._cell_a3_confidence_and_support,
            f._cell_a4_invalid_and_stale, f._cell_a5_refusal_and_reset,
            f._cell_a6_candidate_only, f._cell_a7_host_fail_closed)]


def execute(name, path, digest):
    plan = json.loads(PLAN.read_bytes())
    if name not in plan["profiles"] or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("Unbound binary")
    core = v1.fixture.LocomotionCore(path)
    controls = conformance(core)
    rows = []
    for case,expected in plan["cases"].items():
        row = dict(case=case,calls=[])
        try:
            row["request"] = request(core,case)
            for _ in range(2):
                try:
                    result = core.resolve_adaptation_v1(copy.deepcopy(row["request"]))
                except v1.fixture.LocomotionCoreError as exc:
                    result = {"failure_code":exc.failure_code}
                row["calls"].append(result)
            row["faults"] = evaluate(row,expected)
        except Exception as exc:
            row["invalid"] = type(exc).__name__+": "+str(exc)
        rows.append(row)
    return dict(profile=name,sha256=digest,conformance=controls,cases=rows,
                world_build_count=0,solver_steps=0,physical_acceptance_authority=False,release_authority=False)
