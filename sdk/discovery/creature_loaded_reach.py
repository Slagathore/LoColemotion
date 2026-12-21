"""Confirm one placed brake contrast and measure bounded joint approach separately."""

import copy
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_loaded_hold as parent
import creature_loaded_repeat as prior
from creature_loaded_repeat import ANGLES, BRAKE, HERE, HOLD, placement, pool, righting, spread

STUDY = "loaded_reach_v1"
PLAN = "creature_loaded_reach_design_v1.json"
PREVIOUS = "creature_loaded_hold_native_result_v1.json"
BREAK = "creature_loaded_hold_warning_result_v1.json"
ROUTE = "creature_loaded_reach_route_v1.json"
ROLES = parent.ROLES
TEST = ("loaded-reach", "test_creature_loaded_reach", 34)
GATES = [*parent.GATES, TEST]
POLICY = "seek_prepared_once"


def signed_choice(q):
    # Sign of the initial local up vector along canonical z. The two
    # antipodal representations of a unit quaternion must select one side.
    require(type(q) is dict and set(q) == set("xyzw") and all(
        type(v) in (int, float) and math.isfinite(v) for v in q.values()
    ) and abs(sum(x * x for x in q.values()) - 1) < 2e-5, "Invalid approach orientation")
    side = 2.0 * (q["x"] * q["w"] + q["y"] * q["z"])
    require(abs(side) > 0.9, "Approach outside side-start domain")
    return "pose_a" if side > 0 else "pose_b"


class Cell(prior.Cell):
    """Read the first real orientation and commit a single neutral handoff."""

    deadlines = {POLICY: HOLD}
    approach_side = None
    neutral = False

    def plan(self, observation):
        deadline = self.deadlines.get(self.candidate["id"])
        if deadline is None:
            return super().plan(observation)
        require((self.approach_side is None) == (self.step_index == 0), "Approach memory lost")
        choice = self.approach_side or signed_choice(observation["state"]["base_pose_world"]["orientation_xyzw"])
        view = copy.copy(self)
        target = [0.] * 8 if self.neutral or self.step_index >= deadline else self.candidate[choice]
        view.candidate = dict(self.candidate, pose_a=target, pose_b=target)
        result = righting.RightingController.plan(view, observation)
        resolution = result["resolution"]
        neutral = self.neutral or self.step_index >= deadline or resolution["phase"] == "upright_stance"
        resolution.update(approach_side=choice, approach_neutral=neutral)
        if neutral:
            require(all(x["target_position_rad"] == 0 for x in resolution["ordered_commands"]),
                    "Approach deadline missed")
            resolution["phase"] = "extension"
        else:
            resolution["phase"] = "approach"
        return result

    def commit(self, row):
        deadline = self.deadlines.get(self.candidate["id"])
        if deadline is not None:
            result = row["resolution"]
            side, neutral = result["approach_side"], result["approach_neutral"]
            require(side in ("pose_a", "pose_b") and self.approach_side in (None, side)
                    and type(neutral) is bool and (neutral or not self.neutral and self.step_index < deadline),
                    "Changed approach side or release")
            self.approach_side, self.neutral = side, neutral
        super().commit(row)


class Batch(righting.RightingBatch):
    Controller = Cell


def approach_profile():
    base = prior.population("route")["profiles"][1]
    return dict(base, id=POLICY, half_period_steps=HOLD,
                pose_a=[0., 0., .9, 0., 0., 0., -.9, 0.],
                pose_b=[.9, 0., 0., 0., -.9, 0., 0., 0.])


def goal(angle):
    require(abs(angle) == ANGLES[0], "Approach tilt")
    return placement.pose(("positive" if angle > 0 else "negative") + "_prepared", angle)


def file(role):
    require(role in ROLES, "Unknown reach group")
    return "creature_loaded_reach_" + role + "_v1.json"


def dependencies():
    names = [PLAN, PREVIOUS, BREAK, "creature_loaded_reach.py", "test_creature_loaded_reach.py", *map(file, ROLES)]
    return parent.dependencies() + [HERE / f for f in names]


def design():
    require(pool.sha(HERE / PLAN) == "089c3f08d5219d89ccfeccd81057d65c13fb2ceae2749f87b34439cdbc198bcd", "Reach design changed")
    return pool.read(HERE / PLAN)


def starts(role):
    require(role in ROLES, "Unknown reach role")
    if role == "route":
        return [(ANGLES[0], "reference", True), (-ANGLES[0], "prepared", False)]
    form, rate = role.split("_")
    return [(sign * ANGLES[0], form, rate == "inward") for sign in (1, -1)]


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
    c = parent.declaration(role)
    require(pool.same_bits(c, pool.read(HERE / parent.file(role))), "Wrong full loading template")
    policy = design()
    c["righting_spec"]["starts"] = [
        dict(id=f"placed_{i}", roll_rad=angle) for i, (angle, _, _) in enumerate(starts(role))
    ]
    c["righting_spec"]["profiles"][1] = approach_profile()
    c["production_entrypoints"].append("sdk/discovery/creature_loaded_reach.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c.update(
        campaign_id=Path(file(role)).stem, study=STUDY, loaded_role=role,
        purpose=policy["question"] + " Group " + role,
        seed=policy["seed"], decision=policy, post_worker=settings(role == "route"),
        predecessor=policy["predecessor"],
        coverage=["both signed starts", "initial orientation", "joint approach", "prior brake and spread",
                  "reaction history", "neutral deadline", "independent replay"],
        not_covered=["chained recovery", "unseen bodies", "portability", "continuous tilts"]
        + (["twelve second standing"] if role == "route" else []),
    )
    c["covered_code_path_risks"].extend(["side choice", "joint approach and one-way neutral handoff"])
    return c


def validate(c):
    require(pool.same_bits(c, declaration(c["loaded_role"])) and check_schedule(c), "Reach drift")
    proposal = c["decision"]
    earlier = pool.read(HERE / PREVIOUS)
    losses = pool.read(HERE / BREAK)
    require(
        pool.sha(HERE / PREVIOUS) == proposal["predecessor"]["sha256"]
        and pool.sha(HERE / BREAK) == proposal["warning"]["sha256"]
        and earlier["status"] == "near_inversion_loading_only_lower_brake_exploratory"
        and earlier["trial"]["previous_brake_veto_retained"] and not earlier["trial"]["recovery_established"]
        and earlier["source_commit"] == proposal["source"] == losses["source_commit"]
        and losses["status"] == "front_warning_failed_competing_rear_losses"
        and not earlier["release_authority"] and not losses["release_authority"]
        and proposal["sequence"] == list(ROLES[1:]) and proposal["stages"] == [0]
        and proposal["profiles"] == [p["id"] for p in c["righting_spec"]["profiles"]]
        and c["seed"] == 1061339 and c["capture_mode"] == "full"
        and c["maximum_trace_bytes_per_stream"] == 2**28,
        "Wrong source effect, schedule or budget",
    )


def validates_capture(c):
    return prior.validates_capture(c, issue=declaration, schedule=check_schedule, name=file)


def coverage(folder, c, audit):
    groups = [list(range(i, i + 4)) for i in range(0, 8, 4)]
    return check_route(folder, c, audit, groups, [a for a, _, _ in starts("route")],
                       parameters, {1: HOLD}, 4, 74)


def check_route(folder, c, audit, groups, angles, setup, deadlines, profiles, steps):
    """Index observations by global cell, even when a batch spans both signed starts."""
    worlds = len(angles) * profiles
    commands = worlds * steps
    samples = commands * 5
    require(
        c["loaded_role"] == "route"
        and c["mode"] == "route_ghost"
        and audit["ok"]
        and not audit["synthetic"]
        and audit["gpu_worlds"] == worlds
        and audit["controller_rows_replayed"] == commands
        and audit["native_rows_verified"] == samples
        and audit["reader_world_build_count"] == 0
        and audit["readback"]["reference_observations_checked"] == commands
        and audit["contact_reactions"]["samples_verified"] == samples
        and audit["contact_reactions"]["controller_input"] is False
        and [g["cell_indices"] for g in audit["batches"]] == groups,
        "Incomplete loading route",
    )
    counts = [0] * worlds
    loads = [0] * worlds
    releases = {}
    handoffs = {}
    active = set()
    for group in audit["batches"]:
        ids = group["cell_indices"]
        root = folder / "native" / group["batch_id"]
        width = len(ids)
        with (root / "controller.jsonl").open("rb") as stream:
            for n, line in enumerate(stream):
                row = json.loads(line)
                local = n % width
                i = ids[local]
                angle = angles[i // profiles]
                k = i % profiles
                step = n // width
                require(row["cell"] == local and step == row["outer_step"] == counts[i], "Crossed loading action")
                res = row["resolution"]
                if step == 0:
                    pose, rate = setup("route", angle)
                    ob = row["native_observation"]
                    vel = [0.0] * 14
                    vel[3] = rate
                    require(
                        ob["qvel"] == vel and ob["qpos"][7:] == np.array(pose, np.float32).tolist(),
                        "Fresh loading rate or pose mismatch",
                    )
                if k in deadlines:
                    require(res["approach_side"] == ("pose_a" if angle > 0 else "pose_b"),
                            "Wrong signed approach")
                    if res["approach_neutral"]:
                        handoffs.setdefault(i, step)
                    else:
                        require(i not in handoffs and step < deadlines[k], "Approach reentered")
                    target = [0.] * 8 if i in handoffs else goal(angle)
                    require(len(res["ordered_commands"]) == 8 and all(
                        abs(v["target_position_rad"] - value) <= 1e-12
                        for v, value in zip(res["ordered_commands"], target, strict=True)
                    ), "Approach target changed")
                if k in (2, 3):
                    if res["spread_release"]:
                        releases.setdefault(i, step)
                    else:
                        require(i not in releases and step < HOLD, "Missed deadline or reentry")
                if k == 3:
                    require(res["brief_brake"] is (step < BRAKE), "Missing brake prefix")
                    if step < BRAKE:
                        require(
                            not any(row["native_targets"]) and res["mode"] == "zero_velocity_brake",
                            "Wrong brake command",
                        )
                    if step == BRAKE:
                        require(
                            res["mode"] == "rock"
                            and any(row["native_targets"])
                            and not res["spread_release"],
                            "Missing first spread",
                        )
                if any(row["native_targets"]):
                    active.add(i)
                counts[i] += 1
        with (root / "reactions.jsonl").open("rb") as stream, (root / "trace.jsonl").open("rb") as trace:
            n = 0
            for reaction, sample in zip(stream, trace, strict=True):
                r = json.loads(reaction)
                require(r["cell"] == n % width and r["step"] == n // width + 1, "Crossed reaction clock")
                loads[ids[n % width]] += int(spread.has_support(json.loads(sample), r))
                n += 1
            require(n == width * steps * 5, "Missing reaction rows")
    require(
        counts == [steps] * worlds
        and active == {i for i in range(worlds) if i % profiles}
        and min(loads) > 0
        and set(handoffs) == {i for i in range(worlds) if i % profiles in deadlines}
        and all(0 < t <= deadlines[i % profiles] for i, t in handoffs.items())
        and set(releases) == {i for i in range(worlds) if i % profiles in (2, 3)}
        and all(0 < t <= HOLD for t in releases.values())
        and HOLD in releases.values(),
        "Unverified loading route",
    )
    return dict(
        complete=True,
        worlds=worlds,
        brake_prefix=BRAKE,
        reaction_samples=samples,
        loaded_samples=loads,
        approach_steps=[handoffs[i] for i in sorted(handoffs)],
        release_steps=[releases[i] for i in sorted(releases)],
        controller_input=False,
        physical_acceptance_authority=False,
    )


def approach_outcomes(cells):
    # Only the unprepared starts can earn acquisition credit.
    groups = {}
    for index in range(4):
        group = groups[index] = []
        for body in range(3):
            for sign in (True, False):
                for inward in (True, False):
                    item = cells[0, "reference", index, body, sign, inward]
                    result = item["approach"]
                    end = (item["seek_release"] if index == 1 else item["release"]) if index else HOLD
                    n = result["samples"]
                    first = result["first_five"]
                    best = result["closest"]
                    require(type(end) is int and 0 < end <= HOLD and type(n) is int and n == 5 * end
                            and type(result["longest"]) is int and 0 <= result["longest"] <= n
                            and ((first is None) == (result["longest"] < 5))
                            and (first is None or type(first) is int and 5 <= first <= n)
                            and type(best["step"]) is int and 1 <= best["step"] <= n
                            and math.isfinite(best["error"]) and best["error"] >= 0
                            and (best["error"] <= .05) == (result["longest"] > 0),
                            "Missing approach denominator or impossible hit")
                    group.append(item)

    def reached(group):
        values = [v["approach"]["first_five"] is not None for v in group]
        return values, [all(values[i:i + 4]) for i in range(0, 12, 4)]

    target = groups[1]
    new, whole = reached(target)
    records = []
    for other in (0, 2, 3):
        reference = groups[other]
        old, earlier = reached(reference)
        diff = [int(x) - int(y) for x, y in zip(whole, earlier, strict=True)]
        causal = []
        for a, b in zip(reference, target, strict=True):
            events = (b if other == 0 else a)["divergences"][str(min(other, 1))]
            require(all(type(t) is int and 0 < t <= 7200 for t in events.values()), "Bad acquisition timing")
            edge = events.get("ctrl")
            causal.append(edge is not None and edge == min(events.values()))
        losses = sum(a["eligible"] and not b["eligible"] for a, b in zip(reference, target, strict=True))
        unsafe = sum(v["violations"] > 0 for v in target)
        records.append(dict(
            reference=other, target=1, before=old, after=new, body_changes=diff, target_first=causal,
            terminal_losses=losses, crossings=unsafe,
            priority=diff.count(1) >= 2 and -1 not in diff and not losses and not unsafe and all(causal),
        ))
    return dict(records=records, count=sum(new), whole_bodies=whole, priority=all(v["priority"] for v in records))


def grade(arms):
    cells = prior.checked_cells(arms, dict.fromkeys(ROLES[1:], 1440), starts, parameters)
    require(len(cells) == 96, "Reach denominator")
    contrasts = prior.contrasts(cells, (0,), (0,))
    require(len(contrasts) == 56, "Incomplete signed comparisons")
    loading, standing = [x for x in contrasts if
                         (x["before"], x["after"]) == (["prepared", 2], ["prepared", 3])]
    require(not loading["terminal"] and standing["terminal"], "Crossed comparison clocks")
    safe = not standing["trial_crossings"] and not standing["lost_terminal_starts"]
    return dict(
        comparisons=contrasts, terminal_confirmed=safe and standing["priority"], approach=approach_outcomes(cells),
        terminal_denominator=96, loading_denominator=96,
        terminal_eligible=sum(v["eligible"] for v in cells.values()),
        clean_loading=sum(v["early"]["complete_clean"] for v in cells.values()),
        joint_crossings=sum(v["violations"] > 0 for v in cells.values()),
        previous_brake_veto_retained=True, recovery_established=False,
        physical_acceptance_authority=False, training_data_authority=False, release_authority=False,
    )
