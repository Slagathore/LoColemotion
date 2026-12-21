"""Test an initial brake separately from delayed extension on disturbed placements."""

import copy
import json
import math
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_distal_loading as placement
import creature_post_worker as pool
import creature_righting as righting
import creature_spread as spread

HERE = Path(__file__).resolve().parent
DESIGN = "creature_loaded_repeat_design_v1.json"
PRIOR = "creature_loading_gap_result_v1.json"
PARENT = "creature_distal_loading_native_result_v2.json"
POLICY = "brief_brake_then_spread"
HOLD = spread.HOLD
BRAKE = 12
ANGLES = placement.ANGLES
ROLES = (
    "route",
    "early_reference_inward",
    "early_prepared_inward",
    "early_prepared_outward",
    "early_reference_outward",
    "long_prepared_outward",
    "long_reference_outward",
    "long_reference_inward",
    "long_prepared_inward",
)
ROUTE = "creature_loaded_repeat_route_v1.json"
TEST = ("loaded-repeat", "test_creature_loaded_repeat", 25)
# Keep the same complete comparison controls. The original timing measurement
# applied to an older implementation, so this owner uses serial admission.
GATES = [*placement.GATES, TEST]
TEMPLATES = {
    True: (
        "creature_distal_loading_route_v2.json",
        "8441e44cba1bc4a073594bf56074a3115175fa19b56ea03c3c44351e367916ca",
    ),
    False: (
        "creature_distal_loading_positive_reference_v2.json",
        "74f223d9c3e0ea3cc7f4f7aa629c7eda2d7f70aa2bb980d1141994a85b7451ed",
    ),
}


def file(role):
    require(role in ROLES, "Unknown loading repeat role")
    return "creature_loaded_repeat_" + role + "_v1.json"


def dependencies():
    files = [
        "creature_loaded_repeat.py",
        "test_creature_loaded_repeat.py",
        DESIGN,
        PRIOR,
        PARENT,
        *map(file, ROLES),
    ]
    return [HERE / f for f in files] + placement.dependencies()


def starts(role):
    """Each row supplies tilt, placement and rate direction independently."""
    require(role in ROLES, "Unknown loading repeat group")
    if role == "route":
        return [(a, "reference" if i == 0 else "prepared", a > 0) for i, a in enumerate(placement.GHOST)]
    length, pose_name, direction = role.split("_")
    if length == "long":
        panel = [(2, pose_name)]
    elif pose_name == "reference":
        panel = [(0, pose_name), (3, "prepared")]
    else:
        panel = [(0, pose_name), (1, pose_name)]
    return [
        (a, pose_name, direction == "inward")
        for stage, pose_name in panel
        for a in (ANGLES[stage], -ANGLES[stage])
    ]


def parameters(role, angle):
    matches = [(kind, toward) for a, kind, toward in starts(role) if a == angle]
    require(len(matches) == 1, "Missing or duplicated tilt")
    kind, toward = matches[0]
    key = ("positive_" if angle > 0 else "negative_") + kind
    return placement.pose(key, angle), math.copysign(0.25, -angle if toward else angle)


def population(role):
    spec = spread.population(role == "route")
    spec["starts"] = [dict(id=f"placed_{i}", roll_rad=angle) for i, (angle, _, _) in enumerate(starts(role))]
    spread_arm = spec["profiles"][2]
    # The controller uses the two stored target sets and a single handoff.
    # No periodic cycling is allowed once the brake ends.
    spec["profiles"].append(
        dict(
            spread_arm,
            id=POLICY,
            half_period_steps=BRAKE,
            pose_a=[0.0] * 8,
            pose_b=spread_arm["pose_a"].copy(),
        )
    )
    return spec


def initial_arrays(creatures, c, lookup=parameters):
    q, v = righting.initial_arrays(creatures, c["initial_roll_angles_rad"])
    for i, (body, angle) in enumerate(zip(creatures, c["initial_roll_angles_rad"], strict=True)):
        pose, rate = lookup(c["loaded_role"], angle)
        q[i, 2] = 0.005 - righting.ground_clearance(body, angle, pose)
        q[i, 7:] = pose
        v[i, 3] = rate
    return q, v


class Cell(spread.Cell):
    def plan(self, observation):
        if self.candidate["id"] != POLICY:
            return super().plan(observation)
        return self.brake_and_spread(observation, False)

    def brake_and_spread(self, observation, extend_now):
        # Read the previous real action without changing batch state. The
        # upright guard takes priority even on the first twelve intervals.
        view = copy.copy(self)
        zero = [0.0] * 8
        brake = self.step_index < BRAKE and not self.released
        extend = self.released or self.step_index >= HOLD or extend_now
        if brake:
            view.candidate = dict(self.candidate, mode="zero_velocity_brake", pose_b=zero)
            row = righting.RightingController.plan(view, observation)
            if row["resolution"]["phase"] == "upright_stance":
                brake, extend = False, True
        if not brake:
            target = zero if extend else self.candidate["pose_b"]
            view.candidate = dict(self.candidate, pose_a=target, pose_b=zero, half_period_steps=HOLD)
            row = righting.RightingController.plan(view, observation)
        res = row["resolution"]
        res["brief_brake"] = brake
        res["spread_release"] = extend or res["phase"] == "upright_stance"
        if res["spread_release"]:
            require(
                not brake and all(x["target_position_rad"] == 0 for x in res["ordered_commands"]),
                "Delayed neutral release",
            )
            res["phase"] = "extension"
        elif brake:
            require(not any(row["native_targets"]), "Nonzero brake target")
            res["phase"] = "initial_brake"
        return row


class Batch(righting.RightingBatch):
    Controller = Cell


def rule():
    require(
        pool.sha(HERE / DESIGN) == "092b8f194b9ce35cd0e3f5501b833497c8f314cf47218b1f08bd8492491fa3c1",
        "Loading repeat design changed",
    )
    return pool.read(HERE / DESIGN)


def settings(ghost):
    return dict(
        width=2,
        assignment="alternating_complete_batches",
        serial_reference=ghost,
        protocol_sha256=pool.sha(HERE / DESIGN),
        evidence_sha256=pool.sha(pool.BASIS),
    )


def check_schedule(c):
    ghost = c["mode"] == "route_ghost"
    role = c["loaded_role"]
    require(
        c["study"] == "loaded_repeat_v1"
        and c["campaign_id"] + ".json" == file(role)
        and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
        and c["outer_steps"] == (1440 if role.startswith("long_") else 74)
        and c["capture_mode"] == "full"
        and c["batch_partition"] == "body_shape"
        and c["maximum_worlds_per_batch"] == 4
        and "admission" not in c
        and c["maximum_reader_wall_seconds"] == (900 if ghost else 3600)
        and pool.same_bits(c.get("post_worker"), settings(ghost))
        and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
        "Loading repeat reader schedule",
    )
    return True


def declaration(role):
    ghost = role == "route"
    source, expected = TEMPLATES[ghost]
    require(pool.sha(HERE / source) == expected, "Wrong loading control template")
    c = pool.read(HERE / source)
    for key in ("admission", "distal_role", "distal_rule", "distal_reactions"):
        del c[key]
    c["ledger_scope"]["question_class"] = "development" if ghost else "finite decision"
    require(c["safety_controls"].pop()["name"] == "owner-intervals", "Template gate order")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c["production_entrypoints"].extend(
        ["sdk/discovery/creature_loaded_repeat.py", "sdk/discovery/creature_post_worker.py"]
    )
    c.update(
        campaign_id=Path(file(role)).stem,
        study="loaded_repeat_v1",
        purpose="Test disturbed loading and extension in " + role,
        seed=1061257,
        outer_steps=1440 if role.startswith("long_") else 74,
        maximum_worlds_per_batch=4,
        loaded_role=role,
        loaded_reactions=spread.contact.POLICY,
        decision=rule(),
        righting_spec=population(role),
        post_worker=settings(ghost),
        coverage=[
            "two roll signs",
            "both handoffs",
            "fixed original deadline",
            "initial roll velocity",
            "measured contact forces",
            "four profiles",
        ],
        not_covered=["acquisition", "unseen bodies", "portability", "continuous tilts"]
        + ([] if role.startswith("long_") else ["twelve second standing"]),
        covered_code_path_risks=[
            "start clearance",
            "signed speed",
            "per-cell brake",
            "early handoff and deadline",
            "joint and load history",
            "post-worker replay and raw control stream",
        ],
        predecessor=dict(path="sdk/discovery/" + PRIOR, sha256=pool.sha(HERE / PRIOR)),
    )
    return c


def validate(c):
    role = c["loaded_role"]
    expected = declaration(role)
    require(pool.same_bits(c, expected) and check_schedule(c), "Different loading repeat inputs")
    prev = pool.read(HERE / PRIOR)
    plan = c["decision"]
    bind = plan["binding"]
    require(
        pool.sha(HERE / PRIOR) == bind["gap_sha256"]
        and bind["review"] == prev["source_commit"]
        and bind["source"] == prev["plan"]["revision"]
        and prev["status"] == "loss_precedes_release"
        and len(prev["programs"]) == 2
        and prev["parent"]["path"] == "sdk/discovery/" + PARENT
        and prev["parent"]["sha256"] == bind["previous_sha256"] == pool.sha(HERE / PARENT)
        and prev["results"]["solver_samples"] == 345600
        and len(prev["results"]["events"]) == 144
        and len(prev["results"]["contrasts"]) == 120
        and prev["release_authority"] is prev["training_data_authority"] is False
        and plan["sequence"] == list(ROLES[1:])
        and plan["angles_rad"] == list(ANGLES)
        and plan["programs"] == [p["id"] for p in c["righting_spec"]["profiles"]]
        and plan["brief_steps"] == BRAKE
        and plan["release_deadline"] == HOLD
        and plan["seed"] == c["seed"],
        "Loading repeat predecessor or schedule",
    )


def validates_capture(c, issue=declaration, schedule=check_schedule, name=file, layout=None):
    """Rebuild the exact parent before permitting a single reaction group."""
    from creature_native import batch_contract

    role = c["loaded_role"]
    parent = issue(role)
    require(
        schedule(parent) and pool.same_bits(parent, pool.read(HERE / name(role))),
        "Loading capture parent mismatch",
    )
    if "cells" in c:
        parent.update(righting.expand(parent["righting_spec"]))
        if "naconmax" in c:
            parent["naconmax"] = len(parent["cells"]) * parent["naconmax_per_world"]
    if c.get("batch_partition") == "single":
        require(c["cells"] and "naconmax" in c, "Loading capture width")
        start = c["cells"][0]["cell_id"]
        offsets = [i for i, cell in enumerate(parent["cells"]) if cell["cell_id"] == start]
        require(len(offsets) == 1, "Loading capture start")
        if layout is None:
            require(len(c["cells"]) == 4 and offsets[0] % 4 == 0, "Loading group alignment")
            ids = list(range(offsets[0], offsets[0] + 4))
        else:
            allowed = [g for g in layout(len(parent["cells"])) if g[0] == offsets[0]]
            require(len(allowed) == 1 and len(c["cells"]) == len(allowed[0]), "Loading capture layout")
            ids = allowed[0]
        parent = batch_contract(parent, ids)
    require(pool.same_bits(c, parent), "Loading capture projection changed")
    return True


def coverage(folder, c, audit, layout=starts, lookup=parameters):
    groups = [list(range(i, i + 4)) for i in range(0, 16, 4)]
    require(
        c["loaded_role"] == "route"
        and c["mode"] == "route_ghost"
        and audit["ok"]
        and not audit["synthetic"]
        and audit["gpu_worlds"] == 16
        and audit["controller_rows_replayed"] == 1184
        and audit["native_rows_verified"] == 5920
        and audit["reader_world_build_count"] == 0
        and audit["readback"]["reference_observations_checked"] == 1184
        and audit["contact_reactions"]["samples_verified"] == 5920
        and audit["contact_reactions"]["controller_input"] is False
        and [g["cell_indices"] for g in audit["batches"]] == groups,
        "Incomplete loading route",
    )
    counts = [0] * 16
    loads = [0] * 16
    releases = {}
    active = set()
    for group, (angle, _, _) in zip(audit["batches"], layout("route"), strict=True):
        ids = group["cell_indices"]
        root = folder / "native" / group["batch_id"]
        pose, rate = lookup("route", angle)
        with (root / "controller.jsonl").open("rb") as stream:
            for n, line in enumerate(stream):
                row = json.loads(line)
                k = n % 4
                i = ids[k]
                step = n // 4
                require(row["cell"] == k and step == row["outer_step"] == counts[i], "Crossed loading action")
                res = row["resolution"]
                if step == 0:
                    ob = row["native_observation"]
                    vel = [0.0] * 14
                    vel[3] = rate
                    require(
                        ob["qvel"] == vel and ob["qpos"][7:] == np.array(pose, np.float32).tolist(),
                        "Fresh loading rate or pose mismatch",
                    )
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
                require(r["cell"] == n % 4 and r["step"] == n // 4 + 1, "Crossed reaction clock")
                loads[ids[n % 4]] += int(spread.has_support(json.loads(sample), r))
                n += 1
            require(n == 1480, "Missing reaction rows")
    require(
        counts == [74] * 16
        and active == {i for i in range(16) if i % 4}
        and min(loads) > 0
        and set(releases) == {i for i in range(16) if i % 4 in (2, 3)}
        and all(0 < t <= HOLD for t in releases.values())
        and HOLD in releases.values(),
        "Unverified loading route",
    )
    return dict(
        complete=True,
        worlds=16,
        brake_prefix=BRAKE,
        reaction_samples=5920,
        loaded_samples=loads,
        release_steps=[releases[i] for i in sorted(releases)],
        controller_input=False,
        physical_acceptance_authority=False,
    )


def grade(arms):
    """Reduce only complete scored roles. Never turn a short record into standing."""
    horizons = {role: 1440 if role.startswith("long_") else 74 for role in ROLES[1:]}
    cells = checked_cells(arms, horizons, starts, parameters)
    require(len(cells) == 288, "Loading repeat denominator")
    records = contrasts(cells, range(4), (2,))
    repeated = [
        cells[2, "prepared", 2, 1, sign, toward]["eligible"]
        for sign in (True, False)
        for toward in (True, False)
    ]
    return dict(
        comparisons=records,
        corner_000=repeated,
        repeated_hold=all(repeated),
        terminal_eligible=sum(v["eligible"] for k, v in cells.items() if k[0] == 2),
        clean_loading=sum(v["early"]["complete_clean"] for v in cells.values()),
        joint_crossings=sum(v["violations"] > 0 for v in cells.values()),
        terminal_denominator=96,
        loading_denominator=288,
        fresh_confirmation_required=True,
        physical_acceptance_authority=False,
        training_data_authority=False,
        release_authority=False,
    )


def checked_cells(arms, horizons, layout, setup, *, extended=False):
    """Bind every signed observation to the supplied exact schedule."""
    require(set(arms) == set(horizons), "Loading repeat roles")
    cells = {}
    for role, horizon in horizons.items():
        expected = [(b, s, p) for b in range(3) for s in range(len(layout(role))) for p in range(5 if extended else 4)]
        require(len(arms[role]) == len(expected), "Loading repeat population")
        for (b, s, p), row in zip(expected, arms[role], strict=True):
            theta, kind, toward = layout(role)[s]
            pose, rate = setup(role, theta)
            window = row["early"]
            require(
                (row["body_index"], row["start_index"], row["candidate_index"]) == (b, s, p)
                and row["condition_index"] == 0
                and row["roll_rad"] == theta
                and row["pose"] == pose
                and row["roll_rate_rad_s"] == rate
                and row["decisions"] == horizon
                and row["steps"] == row["reactions"] == horizon * 5
                and all(
                    type(row[k]) is int and 0 <= row[k] <= horizon * 5 for k in ("terminal", "violations")
                )
                and (window["crossing"] is None) == (row["violations"] == 0)
                and row["eligible"] is (row["terminal"] >= 300 and row["violations"] == 0)
                and type(window["complete_clean"]) is bool,
                "Loading repeat denominator or predicate",
            )
            require(
                (row["release"] is None and row["brake_steps"] == 0)
                if p in (0, 1, 4)
                else (
                    type(row["release"]) is int
                    and 0 <= row["release"] <= HOLD
                    and row["brake_steps"] == (min(BRAKE, row["release"]) if p == 3 else 0)
                ),
                "Loading repeat brake interval",
            )
            key = (ANGLES.index(abs(theta)), kind, p, b, theta > 0, toward)
            require(key not in cells, "Duplicate scored start")
            cells[key] = row
    return cells


def contrasts(cells, stages, terminal_stages):
    """Use the same directional tests on each genuinely observed horizon."""
    def compare(stage, a, b, terminal):
        require(not terminal or stage in terminal_stages, "Short start standing")

        def outcomes(which):
            return [
                cells[stage, *which, body, sign, toward]
                for body in range(3)
                for sign in (True, False)
                for toward in (True, False)
            ]

        def success(q):
            return q["eligible"] if terminal else q["early"]["complete_clean"]

        def four(flags):
            return [all(flags[j : j + 4]) for j in range(0, 12, 4)]

        def window_crossed(q):
            first, crossing = q["early"]["foot"], q["early"]["crossing"]
            return crossing is not None and (first is None or crossing < first + 30)

        base, trial = outcomes(a), outcomes(b)
        old, new = list(map(success, base)), list(map(success, trial))
        paired_old, paired_new = four(old), four(new)
        delta = [int(v) - int(u) for u, v in zip(paired_old, paired_new, strict=True)]
        changes = [int(v) - int(u) for u, v in zip(old, new, strict=True)]
        total_crossings = sum(x["violations"] > 0 for x in trial)
        introduced = sum(
            x["violations"] == 0 and y["violations"] > 0 for x, y in zip(base, trial, strict=True)
        )
        standing_losses = (
            sum(x["eligible"] and not y["eligible"] for x, y in zip(base, trial, strict=True))
            if stage in terminal_stages
            else None
        )
        prefix = all(x["brake_steps"] == BRAKE for x in trial) if b[1] == 3 else None
        early_crossings = sum(map(window_crossed, trial))
        qualifies = delta.count(1) >= 2 and -1 not in delta
        delayed = a == ("reference", 2) and b == ("prepared", 2)
        brief = a[0] == b[0] and a[1] == 2 and b[1] == 3
        # Placement itself changes the entry state. Only within one placement
        # should the target change come before any separation in the response.
        resolved = None
        if a[0] == b[0]:
            higher, lower = (trial, a[1]) if a[1] < b[1] else (base, b[1])
            resolved = []
            for row in higher:
                events = row["divergences"][str(lower)]
                require(
                    all(type(step) is int and 1 <= step <= row["steps"] for step in events.values()),
                    "Invalid divergence clock",
                )
                first = events.get("ctrl")
                resolved.append(first is not None and first == min(events.values()))
            qualifies &= all(resolved)
        if terminal:
            qualifies &= (brief or delayed) and not total_crossings
        else:
            qualifies &= (delayed and stage == 0) or (
                brief and b[0] == "prepared" and not early_crossings and not introduced
            )
        if brief:
            qualifies &= bool(prefix and not standing_losses)
        return dict(
            angle_index=stage,
            before=list(a),
            after=list(b),
            terminal=terminal,
            base_succeeded=old,
            trial_succeeded=new,
            all_four_base=paired_old,
            all_four_trial=paired_new,
            changes=changes,
            body_changes=delta,
            new_crossings=introduced,
            trial_crossings=total_crossings,
            early_trial_crossings=early_crossings,
            lost_terminal_starts=standing_losses,
            full_brake_prefix=prefix,
            target_first=resolved,
            priority=qualifies,
        )

    records = []
    for stage in stages:
        kinds = ("reference", "prepared") if stage in (0, 2) else ("prepared",)
        pairs = [(("reference", p), ("prepared", p)) for p in range(4)] if len(kinds) == 2 else []
        pairs += [
            ((kind, i), (kind, j)) for kind in kinds for i, j in ((0, 2), (1, 2), (2, 3), (0, 3), (1, 3))
        ]
        for terminal in (False, True) if stage in terminal_stages else (False,):
            for a, b in pairs:
                records.extend([compare(stage, a, b, terminal), compare(stage, b, a, terminal)])
    return records
