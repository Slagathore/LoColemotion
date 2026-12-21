"""Earlier neutral extension from a prepared stance, with two unchanged references."""

from copy import deepcopy
import math
from pathlib import Path

from creature_batch import require
import creature_loaded_reach as placed
import creature_loaded_repeat as prior
from creature_loaded_repeat import BRAKE, HERE, HOLD, pool, righting, spread

STUDY = "prepared_turn_v1"
PLAN = "creature_prepared_turn_design_v1.json"
ROLES = ("route", "prepared_inward", "prepared_outward")
ROUTE = "creature_prepared_turn_route_v1.json"
TEST = ("prepared-turn", "test_creature_prepared_turn", 64)
GATES = [*placed.GATES, TEST]
EVENT, FIXED = "turn_extension", "fixed_extension_66"
NAMES = (EVENT, FIXED, spread.PROFILE, prior.POLICY)
FIXED_TICK = 66


def design():
    require(pool.sha(HERE / PLAN) == "90fdf7bba2a3d90b21743a5185ce3aa0df6213fdd590cbe3cdf7c98d7f484d91", "Changed turn protocol")
    return pool.read(HERE / PLAN)


def file(role):
    require(role in ROLES, "Unknown prepared rate")
    return f"creature_prepared_turn_{role}_v1.json"


def dependencies():
    docs = design()["antecedents"]
    return list(dict.fromkeys([
        *placed.dependencies(), HERE / PLAN, HERE / "creature_prepared_turn.py",
        HERE / "test_creature_prepared_turn.py", HERE / "creature_turn_outcomes.py",
        *(HERE / file(role) for role in ROLES), *(HERE.parents[1] / doc["path"] for doc in docs),
    ]))


def starts(role):
    require(role in ROLES, "Unscheduled prepared group")
    if role == "route":
        return [(1.45, "prepared", False), (-1.45, "prepared", True)]
    return placed.starts(role)


def parameters(role, angle):
    match = [toward for a, kind, toward in starts(role) if a == angle and kind == "prepared"]
    require(len(match) == 1, "Unscheduled prepared sign")
    return placed.parameters(ROLES[1] if match[0] else ROLES[2], angle)


def initial_arrays(creatures, c):
    return prior.initial_arrays(creatures, c, lookup=parameters)


def population(route):
    require(type(route) is bool, "Unbound turn population")
    original = pool.read(HERE / placed.file("prepared_inward"))["righting_spec"]
    profiles = original["profiles"]
    require(tuple(v["id"] for v in profiles[2:]) == NAMES[2:] and profiles[3]["half_period_steps"] == BRAKE,
            "Standing references changed")
    # The new clocks are absolute maximum spread-to-extension deadlines.
    # They share the exact twelve-command prefix implemented by the brake arm.
    return dict(original, schema_version=righting.TURN_SCHEMA,
                descriptors=original["descriptors"][1:2] if route else original["descriptors"],
                profiles=[dict(deepcopy(profiles[3]), id=EVENT, half_period_steps=HOLD),
                          dict(deepcopy(profiles[3]), id=FIXED, half_period_steps=FIXED_TICK), *profiles[2:]])


def validate_population(spec):
    require(pool.same_bits(spec, population(len(spec["descriptors"]) == 1)),
            "Changed prepared body, arm, condition or sign")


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
            "Prepared turn schedule changed")
    return True


def declaration(role):
    ghost = role == "route"
    c = placed.declaration(role)
    require(pool.same_bits(c, pool.read(HERE / placed.file(role))), "Prepared template drift")
    policy = design()
    c["production_entrypoints"].extend(["sdk/discovery/creature_prepared_turn.py",
                                        "sdk/discovery/creature_turn_outcomes.py"])
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c.update(campaign_id=Path(file(role)).stem, study=STUDY, loaded_role=role,
             purpose=policy["question"] + " Group " + role, righting_spec=population(ghost),
             seed=policy["seed"], decision=policy, post_worker=settings(ghost),
             predecessor=policy["antecedents"][0], outer_steps=74 if ghost else 1440,
             coverage=["two prepared signs", "both rates", "brake and spread", "fixed and measured release",
                       "ordered observations", "reaction history", "independent replay"],
             covered_code_path_risks=["prepared pose and signed rate", "per-cell measurement memory",
                                       "guard and deadline", "numeric motor delivery", "continuous support"],
             not_covered=["acquisition", "unseen bodies", "portability", "disturbed chained recovery"]
             + (["twelve second standing", "positive inward", "negative outward", "bodies 0 and 2"] if ghost else []))
    return c


def validate(c):
    policy = c["decision"]
    require(pool.same_bits(c, declaration(c["loaded_role"])) and check_schedule(c)
            and policy["sequence"] == list(ROLES) and policy["profiles"] == list(NAMES)
            and c["seed"] == 1061531 and c["capture_mode"] == "full"
            and c["maximum_trace_bytes_per_stream"] == 2**28 and c["native_reads_reduced"] is True
            and c["readback"] == dict(mode="shared_snapshot", reference_check=c["loaded_role"] == "route")
            and policy["route_worlds"] == 8 and policy["main_worlds"] == 48
            and policy["route_steps"] == 74 and policy["main_steps"] == 1440,
            "Changed prepared turn budget")
    for item in policy["antecedents"]:
        path = HERE.parents[1] / item["path"]
        require(path.stat().st_size == item["byte_length"] and pool.sha(path) == item["sha256"],
                "Prepared input drift")


def validates_capture(c):
    return prior.validates_capture(c, issue=declaration, schedule=check_schedule, name=file)


def projection(q):
    require(type(q) is dict and set(q) == set("xyzw")
            and all(type(x) in (int, float) and math.isfinite(x) and abs(x) <= 1.00001 for x in q.values()),
            "Nonfinite turn orientation")
    norm = math.fsum(x * x for x in q.values())
    require(abs(norm - 1.) <= 1e-10, "Unnormalized turn orientation")
    return 1 - 2 * (q["x"] ** 2 + q["z"] ** 2) / norm


def handoff(name, tick, recent, current, released):
    require(name in (EVENT, FIXED) and type(tick) is int and tick >= 0
            and type(released) is bool and type(recent) is tuple and len(recent) == min(tick, 2)
            and all(type(v) is float and math.isfinite(v) and abs(v) <= 1.000000000001
                    for v in (*recent, current)), "Invalid turn window")
    if released:
        return "latched"
    if tick >= HOLD:
        return "deadline"
    if name == FIXED:
        return "fixed" if tick >= FIXED_TICK else None
    if tick >= BRAKE + 2 and recent[0] < recent[1] >= current:
        return "turn"
    return None


class Cell(prior.Cell):
    recent = ()

    def plan(self, observation):
        name = self.candidate["id"]
        if name not in (EVENT, FIXED):
            return super().plan(observation)
        state = observation["state"]
        dot = projection(state["base_pose_world"]["orientation_xyzw"])
        reason = handoff(name, self.step_index, self.recent, dot, self.released)
        row = self.brake_and_spread(observation, reason is not None)
        outcome = row["resolution"]
        height = state["base_pose_world"]["position_m"]["y"]
        if (not self.released and outcome["observed_up_dot"] >= .9
                and height >= .6 * self.creature["compiled"]["geometry"]["initial_torso_center_y_m"]):
            reason = "upright"
        require(outcome["spread_release"] is (reason is not None), "Inconsistent neutral guard")
        outcome["turn"] = dict(tick=self.step_index, prior=list(self.recent), dot=dot, reason=reason)
        return row

    def commit(self, row):
        if self.candidate["id"] not in (EVENT, FIXED):
            return super().commit(row)
        rec = row["resolution"]
        choice = rec["turn"]
        state = row["request"]["state"]
        dot = projection(state["base_pose_world"]["orientation_xyzw"])
        reason = handoff(self.candidate["id"], self.step_index, self.recent, dot, self.released)
        if (not self.released and rec["observed_up_dot"] >= .9
                and state["base_pose_world"]["position_m"]["y"] >=
                .6 * self.creature["compiled"]["geometry"]["initial_torso_center_y_m"]):
            reason = "upright"
        require(choice == dict(tick=self.step_index, prior=list(self.recent), dot=dot, reason=reason)
                and self.step_index == state["semantic_step"] and rec["spread_release"] is (reason is not None),
                "Stale prepared observation or release")
        super().commit(row)
        self.recent = (*self.recent[-1:], dot)


class Batch(righting.RightingBatch):
    Controller = Cell


def coverage(folder, c, audit):
    from creature_turn_outcomes import panel
    validate(declaration("route"))
    require(c["study"] == STUDY and c["loaded_role"] == "route" and c["mode"] == "route_ghost"
            and c["righting_spec"] == population(True)
            and c["outer_steps"] == 74 and c["seed"] == 1061531 and c["readback"]["reference_check"]
            and audit["ok"] and not audit["synthetic"] and audit["gpu_worlds"] == 8
            and audit["controller_rows_replayed"] == audit["readback"]["reference_observations_checked"] == 592
            and audit["native_rows_verified"] == audit["contact_reactions"]["samples_verified"] == 2960
            and not audit["contact_reactions"]["controller_input"] and audit["reader_world_build_count"] == 0,
            "Missing prepared pilot replay")
    records = panel(folder, c, audit)
    return rehearsal(records)


def rehearsal(records):
    require(len(records) == 2 and all(len(r["cells"]) == 4 and len(r["edges"]) == 6 for r in records),
            "Prepared route groups")
    for i, packet in enumerate(records):
        angle, pose, toward = starts("route")[i]
        for k, z in enumerate(packet["cells"]):
            require((z["roll"], z["toward"], z["body"], z["arm"]) == (angle, toward, 1, k)
                    and z["decisions"] == 74 and z["samples"] == 370 and z["positive_loads"] > 0
                    and z["brake"] == (0 if k == 2 else 12) and z["active"]
                    and 12 < z["release"] <= HOLD, "Prepared route exposure")
    plus, minus = records
    require(plus["cells"][0]["reason"] == "turn" and minus["cells"][0]["reason"] in ("upright", "deadline")
            and plus["cells"][1]["reason"] == "fixed" and plus["cells"][1]["release"] == FIXED_TICK
            and plus["cells"][3]["release"] == HOLD, "Missing turn or fixed exposure")
    for k in (0, 1):
        edge = plus["edges"][f"{k}:3"]
        t = plus["cells"][k]["release"]
        at = edge["first"].get("ctrl")
        require(at and t * 5 < at <= HOLD * 5 and edge["first"].get("target") == at
                and (at - 1) % 5 == 0, "Missing pre-deadline numeric handoff")
    return dict(complete=True, worlds=8, reaction_samples=2960, decisions=592, brake_prefix=12,
                releases=[[z["release"] for z in p["cells"]] for p in records],
                reasons=[[z["reason"] for z in p["cells"]] for p in records],
                differences=[p["edges"] for p in records], terminal_evidence=False,
                controller_input=False, physical_acceptance_authority=False)
