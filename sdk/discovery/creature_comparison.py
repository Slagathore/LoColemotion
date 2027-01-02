"""Same-freeze route and claim checks for bounded full-capture comparisons."""
import hashlib
import json
from pathlib import Path

from creature_batch import require

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def lane(c):
    if c.get("study") == "rear_start_v2":
        import creature_rear_start
        return creature_rear_start
    if c.get("study") == "front_response_v4":
        import creature_front_response
        return creature_front_response
    if c.get("study") == "landing_repeat_v2":
        import creature_landing_repeat
        return creature_landing_repeat
    if c.get("study") == "pitch_landing_v1":
        import creature_pitch_landing
        return creature_pitch_landing
    if c.get("study") == "pitch_duration_v1":
        import creature_pitch_duration
        return creature_pitch_duration
    if c.get("study") == "end_pitch_v1":
        import creature_end_pitch
        return creature_end_pitch
    if c.get("study") == "tuck_repeat_v1":
        import creature_tuck_repeat
        return creature_tuck_repeat
    if c.get("study") == "tuck_motion_v1":
        import creature_tuck_motion
        return creature_tuck_motion
    require("tuck_role" not in c and "tuck_reactions" not in c, "Missing prepared motion identity")
    if c.get("study") == "pair_clock_v1":
        import creature_pair_clock
        return creature_pair_clock
    if c.get("study") == "amplitude_repeat_v2":
        import creature_amplitude_repeat
        return creature_amplitude_repeat
    if c.get("study") == "opening_amplitude_v1":
        import creature_opening_amplitude
        return creature_opening_amplitude
    if c.get("study") == "support_sweep_v3":
        import creature_support_sweep
        return creature_support_sweep
    if c.get("study") == "stride_duration_v2":
        import creature_stride_clock
        return creature_stride_clock
    if c.get("study") == "stride_duration_v1":
        import creature_stride_duration
        return creature_stride_duration
    if c.get("study") == "stride_breadth_v1":
        import creature_stride_breadth
        return creature_stride_breadth
    if c.get("study") == "stride_repeat_v1":
        import creature_stride_repeat
        return creature_stride_repeat
    if c.get("study") == "stride_sweep_v1":
        if "stride_segment" in c or str(c.get("campaign_id", "")).endswith("_v2"):
            import creature_stride_segments
            return creature_stride_segments
        import creature_stride_sweep
        return creature_stride_sweep
    if c.get("study") == "selector_schedule_v1":
        import creature_selector_schedule
        return creature_selector_schedule
    if c.get("study") == "prepared_turn_v1":
        import creature_prepared_turn
        return creature_prepared_turn
    if c.get("study") == "seek_window_v1":
        import creature_seek_window
        return creature_seek_window
    if c.get("study") == "loaded_reach_v1":
        import creature_loaded_reach
        return creature_loaded_reach
    if c.get("study") == "reaction_timing_v1":
        import creature_reaction_timing
        return creature_reaction_timing
    if c.get("study") == "loaded_hold_v1":
        import creature_loaded_hold
        return creature_loaded_hold
    if c.get("study") == "loaded_repeat_v1":
        import creature_loaded_repeat
        return creature_loaded_repeat
    if c.get("study") == "rear_arrival_v1":
        import creature_rear_arrival
        return creature_rear_arrival
    if c.get("study") == "knee_transfer_v1":
        import creature_knee_transfer
        return creature_knee_transfer
    if c.get("study") == "knee_phase_v1":
        import creature_knee_phase
        return creature_knee_phase
    if c.get("study") == "grounded_action_v1":
        import creature_grounded_action
        return creature_grounded_action
    if c.get("study") == "pulse_return_v1":
        import creature_pulse_return
        return creature_pulse_return
    if c.get("study") == "first_stance_v1":
        import creature_first_stance
        return creature_first_stance
    if c.get("study") == "gait_transfer_v1":
        import creature_gait_transfer
        return creature_gait_transfer
    if c.get("study") == "wider_repeat_v1":
        import creature_wider_repeat
        return creature_wider_repeat
    if c.get("study") == "distal_loading_v1":
        import creature_distal_loading
        return creature_distal_loading
    if c.get("study") == "wider_v1":
        import creature_wider
        return creature_wider
    if c.get("study") == "prepared_repeat_v1":
        import creature_prepared_repeat
        return creature_prepared_repeat
    if c.get("study") == "spread_v1":
        import creature_spread
        return creature_spread
    if c.get("study") == "stand_entry_v1":
        import creature_stand_entry
        return creature_stand_entry
    if c.get("study") == "gait_schedule_v1":
        import creature_gait_schedule
        return creature_gait_schedule
    if c.get("study") == "stand_v1":
        import creature_stand
        return creature_stand
    if c.get("study") == "packed_readback_v1":
        import creature_packed_readback
        return creature_packed_readback
    if c.get("study") == "mass_files_v1":
        import creature_mass_files
        return creature_mass_files
    if c.get("study") == "mass_v1":
        import creature_mass
        return creature_mass
    if c.get("study") == "controller_timing_v1":
        import creature_controller_timing
        return creature_controller_timing
    require("study" not in c, "Unknown native comparison")
    return None


def validate(c,path):
    module = lane(c)
    require(c.get("study") in ("selector_schedule_v1","distal_loading_v1","wider_repeat_v1","pulse_return_v1","loaded_repeat_v1","loaded_hold_v1","reaction_timing_v1","loaded_reach_v1","seek_window_v1","prepared_turn_v1","grounded_action_v1","knee_phase_v1","knee_transfer_v1","rear_arrival_v1") or "post_worker" not in c, "Unbound reader schedule")
    if module is None:
        require(not c["campaign_id"].startswith(("creature_rear_start_", "creature_front_response_", "creature_landing_repeat_", "creature_pitch_landing_", "creature_pitch_duration_", "creature_end_pitch_", "creature_tuck_repeat_", "creature_tuck_motion_", "creature_pair_clock_","creature_amplitude_repeat_","creature_opening_amplitude_","creature_support_sweep_","creature_stride_sweep_","creature_stride_repeat_","creature_stride_breadth_","creature_stride_duration_","creature_loaded_repeat_","creature_loaded_hold_","creature_reaction_timing_","creature_loaded_reach_","creature_seek_window_","creature_prepared_turn_","creature_grounded_action_","creature_knee_phase_","creature_knee_transfer_","creature_rear_arrival_","creature_pulse_return_","creature_first_stance_","creature_wider_repeat_","creature_distal_loading_","creature_gait_transfer_","creature_wider_","creature_prepared_repeat_","creature_selector_schedule_","creature_gait_schedule_","creature_support_entry_","creature_stand_","creature_packed_readback_","creature_mass_","creature_controller_timing_"))
                and not path.name.startswith(("creature_rear_start_", "creature_front_response_", "creature_landing_repeat_", "creature_pitch_landing_", "creature_pitch_duration_", "creature_end_pitch_", "creature_tuck_repeat_", "creature_tuck_motion_", "creature_pair_clock_","creature_amplitude_repeat_","creature_opening_amplitude_","creature_support_sweep_","creature_stride_sweep_","creature_stride_repeat_","creature_stride_breadth_","creature_stride_duration_","creature_loaded_repeat_","creature_loaded_hold_","creature_reaction_timing_","creature_loaded_reach_","creature_seek_window_","creature_prepared_turn_","creature_grounded_action_","creature_knee_phase_","creature_knee_transfer_","creature_rear_arrival_","creature_pulse_return_","creature_first_stance_","creature_wider_repeat_","creature_distal_loading_","creature_gait_transfer_","creature_wider_","creature_prepared_repeat_","creature_selector_schedule_","creature_gait_schedule_","creature_support_entry_","creature_stand_","creature_packed_readback_","creature_mass_","creature_controller_timing_")), "Missing comparison identity")
        return
    # Only these separately validated development sweeps may project their streams.
    projected = c.get("study") in ("support_sweep_v3", "stride_sweep_v1") and c["mode"] == "development_discovery"
    require(c["capture_mode"] == ("compact_v1" if projected else "full") and c["batch_partition"] == "body_shape"
            and c["maximum_worlds_per_batch"] <= 4 and c["readback"]["mode"] == "shared_snapshot"
            and c["mode"] in ("route_ghost","development_discovery")
            and path.resolve() == HERE/(c["campaign_id"]+".json"), "Comparison path or capture")
    module.validate(c)


def schedule(c):
    if c.get("study") in ("distal_loading_v1","wider_repeat_v1"):
        import creature_admission
        return creature_admission
    if c.get("study") in ("stand_entry_v1","mass_files_v1","gait_schedule_v1"):
        import creature_gate_schedule
        return creature_gate_schedule
    require("admission" not in c, "Gate settings outside scheduled studies")
    return None


def controls(c):
    m = lane(c)
    timing = schedule(c)
    return [] if m is None else [("comparison","test_creature_comparison",11),*m.GATES,
                                 *([timing.TESTS] if timing else [])]


def dependencies(c):
    module = lane(c)
    timing = schedule(c)
    return [] if module is None else [HERE/"test_creature_comparison.py", *module.dependencies(),
                                      *(timing.dependencies(c) if timing else [])]


def requires_route(c):
    return lane(c) is not None and c["mode"] != "route_ghost"


def ready(receipt,source,bindings,route,controls):
    require(receipt["contract"] == route and receipt["source_commit"] == source
            and receipt["source_status"] == [] and receipt["bindings"] == bindings
            and receipt["ok"] is True and receipt["zero_world_gate_passed"] is True
            and receipt["synthetic"] is False and receipt["physical_launch_requested"] is True
            and receipt["physical_started"] is True and receipt["source_runtime_unchanged"] is True
            and receipt["safety_controls"] == controls and route["mode"] == "route_ghost",
            "Comparison needs completed same-freeze route")
    audit = receipt["audit"]
    n = len(route["cells"])
    require(audit["ok"] is True and audit["synthetic"] is False and audit["reader_world_build_count"] == 0
            and audit["gpu_worlds"] == n and audit["controller_rows_replayed"] == n*route["outer_steps"]
            and audit["native_rows_verified"] == n*route["outer_steps"]*5,
            "Comparison incomplete route replay")


def verify_route(folder,receipt):
    c = receipt["contract"]
    require(c["mode"] == "route_ghost" and lane(c) is not None, "Comparison route scope")
    if c.get("study") in ("selector_schedule_v1","distal_loading_v1","wider_repeat_v1","pulse_return_v1","loaded_repeat_v1","loaded_hold_v1","reaction_timing_v1","loaded_reach_v1","seek_window_v1","prepared_turn_v1","grounded_action_v1","knee_phase_v1","knee_transfer_v1","rear_arrival_v1"):
        import creature_post_worker as readers
        readers.validate_route(folder,receipt)
    return lane(c).coverage(folder,c,receipt["audit"])


def route_receipt(path,c,source,bindings,evidence):
    from creature_native import declaration, gates
    from creature_trajectory_diagnosis import Archive
    from run_contact_sequence_native_v2 import validate_cleanup
    path = Path(path).resolve(strict=True)
    evidence = Path(evidence).resolve(strict=True)
    require(requires_route(c) and path.name == "receipt.json" and path.parent.parent == evidence,
            "Comparison route archive boundary")
    raw = path.read_bytes()
    receipt = json.loads(raw)
    route_path = HERE/(lane(c).route_file(c) if c.get("study") == "pair_clock_v1" else lane(c).ROUTE)
    route = declaration(route_path)
    counts = {n:k for n,_,k in gates(c)}
    ready(receipt,source,bindings,route,counts)
    arc = Archive(path.parent,receipt)
    for name in arc.inventory:
        for _ in arc.lines(name):
            pass
    claim = arc.document("consumed.json")
    gate = arc.document("gate-receipt.json")
    require(claim["attempt_id"] == path.parent.name and claim["source_commit"] == source == gate["source_commit"]
            and claim["gate_receipt_sha256"] == arc.inventory["gate-receipt.json"]["sha256"]
            and claim["contract_sha256"] == hashlib.sha256(route_path.read_bytes()).hexdigest()
            and gate["ok"] is True and gate["safety_controls"] == counts
            and gate["declaration_sha256"] == arc.inventory["declaration.json"]["sha256"]
            and gate["preflight"] == receipt["preflight"] and gate["preflight"]["world_build_count"] == 0
            and gate["preflight"]["solver_steps"] == 0
            and arc.document("independent-audit.json") == receipt["audit"]
            and arc.document("native/worker-result.json") == receipt["worker"]
            and receipt["worker"]["ok"] is True, "Comparison route gate or claim")
    for name in [*(k+"-gate" for k in counts),"runtime-gate","native","reader"]:
        validate_cleanup(arc.document(name+"/cleanup.json"))
    coverage = verify_route(path.parent,receipt)
    require(receipt.get("comparison_route_coverage") == coverage and coverage["complete"] is True,
            "Comparison route coverage drift")
    return dict(archive_relative_path=path.parent.name,receipt_sha256=hashlib.sha256(raw).hexdigest(),
                source_commit=source,artifacts_verified=len(arc.verified),route_worlds=len(route["cells"]),
                coverage_complete=True,physical_acceptance_authority=False)
