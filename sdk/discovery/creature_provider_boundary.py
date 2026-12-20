"""Fall back from a prior correction at a synthetic recovery boundary. No worlds."""
import copy
import hashlib
import json
import math
from pathlib import Path
import struct

from adaptation_provider import conformance as fixture

PLAN = Path(__file__).with_name("creature_provider_boundary_v1.json")


def exact(x,y):
    return struct.pack(">d",x) == struct.pack(">d",y)


def safe_frame(core,negative):
    adapter = fixture.ReferenceHostAdapter(core)
    source = core.balanced_wave_policy_step(
        fixture.SELECTED_BALANCED_WAVE_POLICY_ID,adapter.build_step_request(0))["actuation"]
    source["safe_no_actuation"] = True
    for v in source["ordered_commands"]:
        v.update(target_velocity_rad_s=0.,residual_contribution_rad_s=0.,safety_contribution_rad_s=0.)
    residuals = [dict(schema_version="sporespore_canonical_velocity_residual_v1",actuator_id=v["actuator_id"],
        canonical_velocity_delta_rad_s=-0. if negative else 0., command_not_measurement=True,
        physical_acceptance_authority=False) for v in source["ordered_commands"]]
    return core.canonical_velocity_compose_v1(dict(schema_version="sporespore_canonical_velocity_compose_request_v1",
        descriptor=adapter.descriptor,source_actuation=source,ordered_stability_residuals=residuals))


def scenario(core,name):
    sample = fixture._fixture(core)
    r = sample["provider_request"]
    ctx = r["controller_context"]
    ctx.update(skill_id="recovery",phase_id="entry")
    for v in r["safety_envelope"]["ordered_actuator_limits"]:
        v["previous_applied_correction_rad_s"] = .4
    if name in ("safe","safe_and_low","safe_absent","negative_zero"):
        r["deterministic_baseline"] = safe_frame(core,name=="negative_zero")
    if name == "invalid_authority":
        r["provider_may_modify_physics_state"] = True
    if name == "invalid_baseline":
        r["deterministic_baseline"]["safe_no_actuation"] = True
        r["deterministic_baseline"]["ordered_commands"][0]["combined_canonical_target_velocity_rad_s"] = 1.
    if name in ("absent","safe_absent","negative_zero","invalid_authority","invalid_baseline"):
        return sample
    kwargs = {}
    if name in ("refused","reset","uncertain","unsupported","no_proposal"):
        kwargs["status"] = name
    if name in ("low_confidence","safe_and_low"):
        kwargs["confidence"] = math.nextafter(.8,0.)
    if name == "far":
        kwargs["support_distance"] = math.nextafter(1.,2.)
    if name == "at_bounds":
        kwargs.update(confidence=.8,support_distance=1.)
    if name == "clamp":
        kwargs["correction"] = -1.
    response = fixture._response(core,sample,**kwargs)
    if name == "stale_phase":
        ctx["phase_id"] = "support"
    if name == "stale_skill":
        ctx["skill_id"] = "bounded_walk"
    if name == "stale_request":
        response["request_id"] = "old"
    if name == "wrong_model":
        response["provenance"]["model_id"] = "wrong"
    if name == "wrong_order":
        response["ordered_corrections"].reverse()
    if name == "mutated_memory":
        response["next_memory"]["weights_mutated"] = True
    if name == "direct_world":
        response["provenance"]["direct_world_access_used"] = True
    if name == "corrupt_digest":
        response["next_memory"]["opaque_state_sha256"] = "sha256:"+"0"*64
    sample["provider_response"] = response
    return sample


def grade(item,expected):
    reason = item["case"]
    a,b = item["calls"]
    faults = []
    if json.dumps(a,sort_keys=True) != json.dumps(b,sort_keys=True):
        faults.append("not_repeatable")
    if "failure_code" in a:
        if expected != a["failure_code"] or expected != "ACTUATION_INVALID":
            faults.append("wrong_host_error")
        return faults
    r = item["request"]["provider_request"]
    baseline = r["deterministic_baseline"]
    active = expected == "none"
    if a["fallback_reason"] != expected or a["adaptation_applied"] is not active or a["deterministic_baseline_fallback_used"] is active:
        faults.append("reason_or_application")
    if (a["safe_no_actuation"] != baseline["safe_no_actuation"] or a["world_build_count"] != 0
        or a["physics_state_modified"] or a["physical_acceptance_authority"]):
        faults.append("authority")
    source = baseline["ordered_commands"]
    if len(a["ordered_commands"]) != len(source) or len(source) != 8:
        return faults+["denominator"]
    for i,(raw,actual) in enumerate(zip(source,a["ordered_commands"],strict=True)):
        original = raw["combined_canonical_target_velocity_rad_s"]
        maximum = raw["maximum_target_speed_rad_s"]
        delta = (.2 if reason == "clamp" else .4) if active else 0.
        velocity = max(-maximum,min(maximum,original+delta)) if active else original
        if reason == "negative_zero" and not exact(original,-0.):
            faults.append(f"invalid_signed_zero_fixture_{i}")
        if actual["actuator_id"] != raw["actuator_id"]:
            faults.append(f"actuator_id_{i}")
        if not exact(actual["applied_correction_rad_s"],delta):
            faults.append(f"applied_delta_{i}")
        if not exact(actual["final_canonical_target_velocity_rad_s"],velocity):
            faults.append(f"final_bits_{i}")
    return faults


def run(name,image):
    p = json.loads(PLAN.read_bytes())
    if len(p["cases"]) != 24 or hashlib.sha256(image.read_bytes()).hexdigest() != p["profiles"][name]:
        raise ValueError("Boundary profile or count")
    core = fixture.LocomotionCore(image)
    results = []
    for case,expected in p["cases"].items():
        entry = {"case":case,"calls":[]}
        try:
            entry["request"] = scenario(core,case)
            for _ in range(2):
                try:
                    result = core.resolve_adaptation_v1(copy.deepcopy(entry["request"]))
                except fixture.LocomotionCoreError as exc:
                    result = {"failure_code":exc.failure_code}
                entry["calls"].append(result)
            entry["faults"] = grade(entry,expected)
        except Exception as exc:
            entry["invalid"] = type(exc).__name__+": "+str(exc)
        results.append(entry)
    return dict(profile=name,sha256=p["profiles"][name],cases=results,world_build_count=0,solver_steps=0,
                training_data_authority=False,physical_acceptance_authority=False,release_authority=False)
