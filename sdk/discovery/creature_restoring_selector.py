"""Pair the same nine-action selector with zero and inward withdrawal.

The exposed body strata come from the completed six-second reference arm.
A new live reference accompanies every start. Nothing here qualifies recovery.
"""
import copy
import math
from pathlib import Path

from creature_batch import require
import creature_restoring_search as staged

ROOT = Path(__file__).resolve().parents[2]
SOURCE = dict(path="sdk/discovery/creature_restoring_trajectory_native_result_v1.json",
              sha256="90d7360d774c760b0f4acbe74047142e1ada21ec653bc9f2e177d9701dccf922")
ROUTE = "sdk/discovery/creature_restoring_selector_route_v1.json"
SEARCH = "sdk/discovery/creature_restoring_selector_v1.json"
SCHEMA = "locolemotion_restoring_selector_policy_v1"
TREATMENT = dict(schema_version=SCHEMA, selection="model", direction=-1, maximum_rate_rad_s=.75,
                 replan_steps=6, reserve_method="fixed", feasibility="stopping", withdrawal="restore_position")
RECIPE = dict(schema_version="locolemotion_restoring_selector_search_v1", seed=1061149,
              source_body_indices=[0, 1, 2, 3, 4, 6, 8, 16], route_body_index=0,
              prior_strata=dict(clean_gain=[3, 4], clean_no_gain=[0, 16],
                                crossing_gain=[6, 8], crossing_no_gain=[1, 2]),
              starts_rad=[math.pi-.05, -math.pi+.05], outer_steps=1440, route_outer_steps=2,
              route_positive_roll_normalized_joints=staged.RECIPE["route_normalized_joint_positions"],
              route_negative_roll_normalized_joints=[0.]*8,
              references=["zero_velocity_brake", "side_timed", "response_unchanged"],
              zero="rollneg_fixed_stopping", restore="rollneg_fixed_stopping_restore",
              nonconvergence="zero_velocity_and_model_failure",
              restoration_margin_rad=staged.RESTORE_MARGIN, restoration_gain_s_inv=staged.RESTORE_GAIN,
              restoration_maximum_speed_rad_s=staged.RESTORE_SPEED,
              progress_gain_degrees=5., maximum_joint_violations=0, maximum_model_failures=0,
              same_arm_required_at_both_starts=True, qualification_requires_fresh_confirmation=True,
              stopping_guaranteed=False, controller_adopted=False)


def confirmation_chunks(groups, metadata):
    """Both selector arms share one native batch. Alternate their slots."""
    chunks = []
    require(len(groups) in (1, 7) and len(metadata) == 10*len(groups), "Confirmation shape population")
    for bi, indices in enumerate(groups.values()):
        require(indices == list(range(10*bi,10*bi+10)) and all(
            (metadata[i]["body_index"], metadata[i]["start_index"], metadata[i]["candidate_index"])
            == (bi, j//5, j%5) for j,i in enumerate(indices)), "Confirmation crossed shape or role")
        # All three fresh references travel together for each signed start.
        # Keep the earlier four-world cap and the same number of batches.
        slots = (3,4,9,8) if bi%2 == 0 else (4,3,8,9)
        chunks.extend([indices[:3], indices[5:8], [indices[j] for j in slots]])
    require(sorted(i for batch in chunks for i in batch) == list(range(len(metadata))),
            "Confirmation incomplete partition")
    return chunks


CONFIRM_SOURCE = dict(path="sdk/discovery/creature_restoring_selector_native_result_v1.json",
                      sha256="1220accd8ea1e0decd875edfe5840d595b5ecd21f16d07e595961b7cf26c2e88")
CONFIRM_ROUTE = "sdk/discovery/creature_selector_confirmation_route_v1.json"
CONFIRM = "sdk/discovery/creature_selector_confirmation_v1.json"
CONFIRM_RECIPE = {k:copy.deepcopy(v) for k,v in RECIPE.items() if k != "prior_strata"}
CONFIRM_RECIPE.update(schema_version="locolemotion_selector_confirmation_v1", seed=1061153,
    source_body_indices=[1,2,3,4,6,8,16], starts_rad=[math.pi-.035, -math.pi+.035],
    prior_both=[4], prior_restore_only=[1,2,3,6,8,16], complete_lead_population=True)


def confirming(c):
    return c is not None and c.get("response_search", {}).get("schema_version") == CONFIRM_RECIPE["schema_version"]


def validate_leads(prior):
    # Every clean prior pair enters. Discovery grades and control outcomes
    # stay on their original source. Do not let a filtered shortlist substitute.
    require(prior["source_commit"] == "753c064d2d739a79c92f05bed60576e0adf59bdf"
            and prior["evidence"]["study"]["owner_receipt"]["sha256"] ==
                "16f0e1ab52c7526b43a234dfe028241b635476601be73e6ec7457681470b0bd7"
            and prior["full_controller_replay"] and prior["outcomes"]["finite_screen_signal"]
            and prior["outcomes"]["worlds"] == 80, "Selector predecessor receipt or denominator")
    rows = prior["body_coverage"]
    require([v["source_body_index"] for v in rows] == RECIPE["source_body_indices"]
            and [v["source_body_index"] for v in rows if v["classification"] != "neither"] ==
                CONFIRM_RECIPE["source_body_indices"]
            and all(v["classification"] == ("both" if v["source_body_index"] == 4 else
                    "neither" if v["source_body_index"] == 0 else "restore_only") for v in rows),
            "Selector confirmation lead set")


def timing(c):
    return c is not None and c.get("response_search",{}).get("schema_version") == "locolemotion_controller_timing_v1"


SCHEDULE_STUDY = "locolemotion_selector_schedule_v1"
SHORT = dict(TREATMENT, schema_version="locolemotion_selector_three_interval_v1", replan_steps=3)
INWARD_SCHEMAS = (SCHEMA, SHORT["schema_version"])


def scheduled(c):
    return c is not None and c.get("response_search",{}).get("schema_version") == SCHEDULE_STUDY


def enabled(c):
    return scheduled(c) or timing(c) or confirming(c) or c.get("response_search", {}).get("schema_version") == RECIPE["schema_version"]


def policy(p):
    require(type(p) is dict, "Restoring selector policy type")
    expected = SHORT if p.get("schema_version")==SHORT["schema_version"] else TREATMENT
    require(p == expected and all(type(p[k]) is type(v) for k, v in expected.items()),
            "Restoring selector frozen treatment")
    return copy.deepcopy(p)


def spec(route, confirm=False):
    plan = CONFIRM_RECIPE if confirm else RECIPE
    import creature_response_search as search
    original = search.spec(protected=True)
    indices = [plan["route_body_index"]] if route else plan["source_body_indices"]
    profiles = [copy.deepcopy(original["profiles"][i]) for i in (0, 1, 2, 6)]
    require([p["id"] for p in profiles] == RECIPE["references"] + [RECIPE["zero"]]
            and dict(profiles[3]["response_search"], schema_version=SCHEMA,
                     withdrawal="restore_position") == TREATMENT, "Restoring selector reference changed")
    profiles.append(dict(copy.deepcopy(profiles[3]), id=RECIPE["restore"], response_search=copy.deepcopy(TREATMENT)))
    return dict(schema_version=original["schema_version"], profiles=profiles,
                descriptors=[copy.deepcopy(original["descriptors"][i]) for i in indices],
                profiles_by_body=[list(range(5)) for _ in indices], conditions=original["conditions"],
                starts=[dict(id="inverted_positive_roll", roll_rad=plan["starts_rad"][0]),
                        dict(id="inverted_negative_roll", roll_rad=plan["starts_rad"][1])])


def validate(c):
    if scheduled(c):
        import creature_selector_schedule as study
        study.expanded(c)
        return
    if timing(c):
        import creature_controller_timing as cost
        cost.expanded(c)
        return
    import creature_response_search as search
    import creature_trajectory_search as trajectory
    route = c["mode"] == "route_ghost"
    confirm = confirming(c)
    plan = CONFIRM_RECIPE if confirm else RECIPE
    study, canary, previous = (CONFIRM, CONFIRM_ROUTE, CONFIRM_SOURCE) if confirm else (SEARCH, ROUTE, SOURCE)
    n = 1 if route else len(plan["source_body_indices"])
    require(c["mode"] in ("route_ghost", "development_discovery")
            and c["campaign_id"] == Path(canary if route else study).stem
            and c["response_search"] == plan and c["predecessor"] == previous
            and c["predictor_component"] == search.probe.ACTUATOR_COMPONENT
            and c["righting_spec"] == spec(route, confirm) and c["seed"] == plan["seed"]
            and c["trajectory_screen"] == trajectory.POLICY and c["trajectory_reference_by_body"] == [2]*n
            and len(c["cells"]) == 10*n and c["outer_steps"] == (2 if route else 1440)
            and c["maximum_worlds_per_batch"] == 4 and c["capture_mode"] == "full"
            and c["readback"] == dict(mode="shared_snapshot", reference_check=False)
            and c["retain_planning_state"] is True and c["minimum_free_storage_bytes"] >= 128*2**30
            and not any(k in c for k in ("compact_capture", "capture_reference", "response_probe",
                "response_confirmation", "post_native_path_screen", "contact_reactions")),
            "Restoring selector frozen comparison or scope")
    search.source_document(SOURCE)
    if confirm:
        validate_leads(search.source_document(previous))
    for pin in search.source_document(search.probe.ACTUATOR_COMPONENT)["source_pins"]:
        search.source_document_bytes(pin)


def source_dependencies(c=None):
    extra = [ROOT/p for p in (CONFIRM_ROUTE, CONFIRM, CONFIRM_SOURCE["path"],
        "sdk/discovery/test_creature_selector_confirmation.py")] if confirming(c) else []
    return extra + staged.source_dependencies() + [ROOT/p for p in (ROUTE, SEARCH, SOURCE["path"],
        "sdk/discovery/creature_restoring_selector.py", "sdk/discovery/test_creature_restoring_selector.py")]


def initial_arrays(creatures, c):
    import creature_righting as righting
    # Only the positive route start exercises the near-limit branch. The
    # second start must still execute the ordinary action selector.
    q, v = righting.initial_arrays(creatures, c["initial_roll_angles_rad"])
    if c["mode"] == "route_ghost":
        near, _ = staged.initial_arrays(creatures, c)
        for i, roll in enumerate(c["initial_roll_angles_rad"]):
            if roll > 0:
                q[i] = near[i]
    return q, v


def validate_decision(d, targets):
    from gpu_quadruped_model import f32
    policy(d["policy"])
    forecast = d["constraints"]["withdrawal_prediction"]
    reason = d["selection_reason"]
    require(d["held_value"] == "action_pattern_only" and len(targets) == 8
            and all(type(v) in (float, int) and math.isfinite(v) for v in targets),
            "Restoring selector finite targets and hold")
    if d["applied_action"] != 9:
        require(reason in ("replanned", "held_pattern", "upright_stance") and forecast is None,
                "Restoring selector ordinary action")
        return
    require(reason in ("position_restoration", "model_nonconvergence")
            and type(forecast) is dict and forecast["native_targets"] == [f32(v) for v in targets]
            and all(abs(v) <= staged.RESTORE_SPEED for v in targets)
            and (forecast["converged"] is True if reason == "position_restoration" else targets == [0.]*8),
            "Restoring selector applied withdrawal forecast or fallback")


def assess(c, screen):
    """Grade each arm before pairing. Validate identity and recompute both margins."""
    route = c["mode"] == "route_ghost"
    plan = c["response_search"] if timing(c) else CONFIRM_RECIPE if confirming(c) else RECIPE
    indices = [plan["route_body_index"]] if route else plan["source_body_indices"]
    expected = {(m["body_index"], m["start_index"], m["candidate_index"]): m
                for m in c["righting_metadata"]}
    require(len(expected) == len(c["righting_metadata"]) == 10*len(indices), "Selector metadata denominator")
    found = {}
    for group in screen["groups"]:
        bi, si = group["body_index"], group["start_index"]
        require(group["condition_index"] == 0 and group["reference_candidate_index"] == 2
                and group["reference_candidate_id"] == RECIPE["references"][2]
                and (bi, si) not in found and len(group["observations"]) == 5,
                "Selector duplicate group or crossed reference")
        obs = {}
        for row in group["observations"]:
            pi = row["candidate_index"]
            key = (bi, si, pi)
            require(key in expected and pi not in obs and all(row[k] == v for k, v in expected[key].items())
                    and all(type(row[k]) is int and row[k] >= 0 for k in
                            ("joint_limit_violation_steps", "response_model_withdrawals"))
                    and all(type(row[k]) in (float, int) and math.isfinite(row[k]) for k in
                            ("peak_rotation_degrees", "peak_gain_against_timed_degrees",
                             "peak_gain_against_reference_degrees")), "Selector episode identity or measurements")
            obs[pi] = row
        require(set(obs) == set(range(5)), "Selector missing control")
        pair = {}
        for pi, arm in ((3, "zero"), (4, "restore")):
            row = obs[pi]
            failures = []
            for col, ref, label in (("timed", 1, "timed"), ("reference", 2, "unchanged")):
                gain = row["peak_rotation_degrees"] - obs[ref]["peak_rotation_degrees"]
                require(gain == row[f"peak_gain_against_{col}_degrees"], "Selector gain differs")
                if gain < RECIPE["progress_gain_degrees"]:
                    failures.append("insufficient_gain_against_"+label)
            if row["joint_limit_violation_steps"]:
                failures.append("joint_limit_violation")
            if row["response_model_withdrawals"]:
                failures.append("response_model_withdrawal")
            pair[arm] = dict(row, passed=not failures, failure_codes=failures)
        found[bi, si] = pair
    require(set(found) == {(i, s) for i in range(len(indices)) for s in range(2)}, "Selector incomplete starts")
    pairs = []
    for i, source in enumerate(indices):
        starts = [found[i, s] for s in range(2)]
        zero, restore = [all(a[arm]["passed"] for a in starts) for arm in ("zero", "restore")]
        label = ("both" if zero else "restore_only") if restore else ("zero_only" if zero else "neither")
        pairs.append(dict(source_body_index=source, body_id=starts[0]["zero"]["body_id"], starts=starts,
                          classification="route_only" if route else label))
    counts = {k: sum(p["classification"] == k for p in pairs) for k in ("both", "restore_only", "zero_only", "neither")}
    def crossing(p, arm):
        return p[arm]["joint_limit_violation_steps"] > 0
    repaired = sum(crossing(p, "zero") and not crossing(p, "restore") for p in found.values())
    introduced = sum(crossing(p, "restore") and not crossing(p, "zero") for p in found.values())
    failures = sum(p[a]["response_model_withdrawals"] for p in found.values() for a in ("zero", "restore"))
    return dict(pairs=pairs, classifications=counts, crossings_removed=repaired, crossings_added=introduced,
                model_failure_intervals=failures,
                finite_screen_signal=not timing(c) and not route and counts["restore_only"] > 0 and counts["zero_only"] == 0
                and repaired > 0 and introduced == failures == 0,
                recovery_benefit_established=False, stopping_guaranteed=False, controller_adopted=False)


def verify_route(receipt):
    import creature_response_search as search
    c, a = receipt["contract"], receipt["audit"]
    require(enabled(c) and c["mode"] == "route_ghost" and a["ok"] and not a["synthetic"]
            and a["gpu_worlds"] == 10 and a["controller_rows_replayed"] == 20
            and a["native_rows_verified"] == 100 and len(a["metrics"]) == 10,
            "Selector full route replay")
    covered = {}
    for m, metric in zip(c["righting_metadata"], a["metrics"], strict=True):
        search.validate_metrics(c, m, metric)
        require(metric["response_search_failures"] == metric["joint_limit_violation_steps"] == 0,
                "Selector route model or joint failure")
        pi, si = m["candidate_index"], m["start_index"]
        if pi not in (3, 4):
            continue
        if si == 0:
            name = "brakes" if pi == 3 else "restores"
            require(metric["response_search_"+name] == 2
                    and metric["response_search_nonzero_restores"] == (2 if pi == 4 else 0),
                    "Selector route missing withdrawal or nonzero restoration")
        else:
            require(metric["response_search_replans"] >= 1 and metric["response_search_brakes"] == 0
                    and metric["response_search_restores"] == 0, "Selector route missing ordinary selection")
        covered[pi, si] = m["cell_id"]
    require(set(covered) == {(p, s) for p in (3, 4) for s in (0, 1)}, "Selector route missing roles")
    return dict(complete=True, worlds=10, cells=sorted(covered.values()), recovery_benefit_established=False,
                physical_acceptance_authority=False)
