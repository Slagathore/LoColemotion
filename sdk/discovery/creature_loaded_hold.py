"""Fresh full-duration loading confirmations on the two nominated tilts."""

import math
from pathlib import Path

from creature_batch import require
import creature_loaded_repeat as prior
from creature_loaded_repeat import ANGLES, HERE, placement, pool

# Native dispatch uses Batch for the worker and Cell for independent replay.
Batch = prior.Batch
Cell = prior.Cell

STUDY = "loaded_hold_v1"
PLAN = "creature_loaded_hold_design_v1.json"
PREVIOUS = "creature_loaded_repeat_native_result_v1.json"
BREAK = "creature_loaded_dwell_exit_result_v1.json"
ROUTE = "creature_loaded_hold_route_v1.json"
ROLES = ("route", "reference_inward", "prepared_inward", "prepared_outward", "reference_outward")
TEST = ("loaded-hold", "test_creature_loaded_hold", 22)
GATES = [*prior.GATES, TEST]


def file(role):
    require(role in ROLES, "Unknown confirmation group")
    return "creature_loaded_hold_" + role + "_v1.json"


def dependencies():
    names = [PLAN, PREVIOUS, BREAK, "creature_loaded_hold.py", "test_creature_loaded_hold.py", *map(file, ROLES)]
    return prior.dependencies() + [HERE / f for f in names]


def design():
    require(pool.sha(HERE / PLAN) == "05976d8e797d773750ed3af4f5d13043e88001f9aff8b41d9a9e47bd06b629d6", "Confirmation design drift")
    return pool.read(HERE / PLAN)


def starts(role):
    require(role in ROLES, "Unknown full loading role")
    if role == "route":
        return [(ANGLES[0], "reference", True), (-ANGLES[0], "prepared", False),
                (ANGLES[3], "prepared", False), (-ANGLES[3], "prepared", True)]
    form, rate = role.split("_")
    stages = [0] if form == "reference" else [0, 3]
    return [(sign * ANGLES[k], form, rate == "inward") for k in stages for sign in (1, -1)]


def parameters(role, angle):
    matches = [(pose, inward) for a, pose, inward in starts(role) if angle == a]
    require(len(matches) == 1, "Unscheduled full loading start")
    pose, inward = matches[0]
    name = ("positive_" if angle > 0 else "negative_") + pose
    return placement.pose(name, angle), math.copysign(0.25, -angle if inward else angle)


def initial_arrays(creatures, c):
    return prior.initial_arrays(creatures, c, lookup=parameters)


def settings(ghost):
    return dict(prior.settings(ghost), protocol_sha256=pool.sha(HERE / PLAN))


def check_schedule(c):
    ghost = c["mode"] == "route_ghost"
    role = c["loaded_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and ghost == (role == "route") and c["mode"] in ("route_ghost", "development_discovery")
            and c["outer_steps"] == (74 if ghost else 1440)
            and c["batch_partition"] == "body_shape" and c["maximum_worlds_per_batch"] == 4
            and "admission" not in c and c["maximum_reader_wall_seconds"] == (900 if ghost else 3600)
            and pool.same_bits(c["post_worker"], settings(ghost))
            and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
            "Confirmation schedule changed")
    return True


def declaration(role):
    ghost = role == "route"
    base = "route" if ghost else "long_prepared_inward"
    c = prior.declaration(base)
    require(pool.same_bits(c, pool.read(HERE / prior.file(base))), "Wrong full loading template")
    policy = design()
    c["righting_spec"]["starts"] = [
        dict(id=f"placed_{i}", roll_rad=angle) for i, (angle, _, _) in enumerate(starts(role))
    ]
    c["production_entrypoints"].append("sdk/discovery/creature_loaded_hold.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c.update(
        campaign_id=Path(file(role)).stem, study=STUDY, loaded_role=role,
        purpose=policy["question"] + " Group " + role,
        seed=policy["seed"], decision=policy, post_worker=settings(ghost),
        predecessor=policy["predecessor"],
    )
    return c


def validate(c):
    require(pool.same_bits(c, declaration(c["loaded_role"])) and check_schedule(c), "Confirmation drift")
    proposal = c["decision"]
    parent = pool.read(HERE / PREVIOUS)
    exit_result = pool.read(HERE / BREAK)
    require(
        pool.sha(HERE / PREVIOUS) == proposal["predecessor"]["sha256"]
        and pool.sha(HERE / BREAK) == proposal["dwell_trace"]["sha256"]
        and parent["status"] == "two_short_loading_leads_no_terminal_priority"
        and parent["followup"] == proposal["prospect"]
        and parent["brake_veto"]["lost_terminal_starts"] == 2
        and parent["source_commit"] == proposal["source"] == exit_result["source_commit"]
        and exit_result["status"] == "positive_load_until_front_contact_break"
        and not parent["release_authority"] and not exit_result["release_authority"]
        and proposal["sequence"] == list(ROLES[1:]) and proposal["stages"] == [0, 3]
        and proposal["profiles"] == [p["id"] for p in c["righting_spec"]["profiles"]]
        and c["seed"] == 1061273 and c["capture_mode"] == "full"
        and c["maximum_trace_bytes_per_stream"] == 2**28,
        "Wrong source effect, schedule or budget",
    )


def validates_capture(c):
    return prior.validates_capture(c, issue=declaration, schedule=check_schedule, name=file)


def coverage(folder, c, audit):
    return prior.coverage(folder, c, audit, layout=starts, lookup=parameters)


def grade(arms):
    cells = prior.checked_cells(arms, dict.fromkeys(ROLES[1:], 1440), starts, parameters)
    require(len(cells) == 144, "Confirmation denominator")
    contrasts = prior.contrasts(cells, (0, 3), (0, 3))
    require(len(contrasts) == 76, "Incomplete signed comparisons")
    decisions = []
    for stage, a, b in [(0, ["reference", 2], ["prepared", 2]), (3, ["prepared", 2], ["prepared", 3])]:
        loading, standing = [v for v in contrasts if
                             (v["angle_index"], v["before"], v["after"]) == (stage, a, b)]
        require(not loading["terminal"] and standing["terminal"], "Crossed comparison clocks")
        safe = not loading["trial_crossings"] and not loading["lost_terminal_starts"]
        decisions.append(dict(
            angle_index=stage, before=a, after=b, safety=safe,
            original_loading_credit=loading["priority"], original_terminal_credit=standing["priority"],
            loading_confirmed=safe and loading["priority"], terminal_confirmed=safe and standing["priority"],
        ))
    return dict(
        comparisons=contrasts, decisions=decisions, terminal_denominator=144, loading_denominator=144,
        terminal_eligible=sum(v["eligible"] for v in cells.values()),
        clean_loading=sum(v["early"]["complete_clean"] for v in cells.values()),
        joint_crossings=sum(v["violations"] > 0 for v in cells.values()),
        previous_brake_veto_retained=True, recovery_established=False,
        physical_acceptance_authority=False, training_data_authority=False, release_authority=False,
    )
