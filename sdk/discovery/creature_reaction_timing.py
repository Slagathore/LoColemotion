"""ABBA timing of the capture validator only, with unchanged post-worker replay."""

import json
import math
from pathlib import Path
import struct

import numpy as np

from creature_batch import require
import creature_contact_reactions as reactions
import creature_loaded_hold as parent
import creature_loaded_repeat as prior
from creature_loaded_repeat import ANGLES, BRAKE, Batch, Cell, HERE, HOLD, pool, spread

STUDY = "reaction_timing_v1"
PLAN = "creature_reaction_timing_design_v1.json"
PREVIOUS = "creature_capture_reader_result_v1.json"
ROUTE = "creature_reaction_timing_route_v1.json"
ROLES = ("route", "original_first", "direct_first", "direct_second", "original_second")
TEST = ("reaction-timing", "test_creature_reaction_timing", 25)
GATES = [*parent.GATES, TEST]


def _cross3(a, b):
    return np.array([a[1]*b[2] - a[2]*b[1],
                     a[2]*b[0] - a[0]*b[2],
                     a[0]*b[1] - a[1]*b[0]], dtype=float)


def verify(row, native, binding, cone, geom_names):
    return reactions._verify(row, native, binding, cone, geom_names, _cross3)


def words(fields):
    require(tuple(fields) == ("force_by_geom", "moment_by_geom", "force_balance_error",
                              "moment_balance_error"), "Unexpected validator output")
    a, b, c, d = fields.values()
    require(a.shape == b.shape == (10, 3) and a.dtype == b.dtype == np.dtype("<f8")
            and np.isfinite(a).all() and np.isfinite(b).all()
            and type(c) is float and type(d) is float and math.isfinite(c) and math.isfinite(d),
            "Invalid moment words")
    return a.tobytes() + b.tobytes() + struct.pack("<dd", c, d)


def variant(c):
    role = c["loaded_role"]
    require(c["study"] == STUDY and role in ROLES and (role == "route") == (c["mode"] == "route_ghost")
            and c["campaign_id"] == Path(file(role)).stem, "Unbound timing arm")
    return "dual" if role == "route" else role.split("_")[0]


def check_account(c, account, replay):
    method = variant(c)
    n = 5 * c["outer_steps"] * len(c["cells"])
    expected = dict(variant=method, reference=n if method != "direct" else 0,
                    direct=n if method != "original" else 0, matched_words=62 * n if method == "dual" else 0)
    require(replay["samples_verified"] == n and pool.same_bits(account, expected), "Timing accounting mismatch")
    return expected


class WorkerReader(reactions.Reader):
    """Only the scheduled capture worker can own a non-reference accumulator."""

    def __init__(self, c, creatures, cones):
        super().__init__(c, creatures, cones)
        self.method = variant(c)
        self.calls = dict(variant=self.method, reference=0, direct=0, matched_words=0)

    def validate(self, *args):
        if self.method != "direct":
            original = reactions.verify(*args)
            self.calls["reference"] += 1
        if self.method != "original":
            direct = verify(*args)
            self.calls["direct"] += 1
        if self.method == "dual":
            require(words(original) == words(direct), "Pilot validator difference")
            self.calls["matched_words"] += 62
        return direct if self.method == "direct" else original

    def account(self):
        return check_account(self.c, self.calls, dict(samples_verified=sum(q["samples"] for q in self.rows)))


def file(role):
    require(role in ROLES, "Unknown timing group")
    return "creature_reaction_timing_" + role + "_v1.json"


def dependencies():
    names = [PLAN, PREVIOUS, "creature_reaction_timing.py", "test_creature_reaction_timing.py", *map(file, ROLES)]
    return parent.dependencies() + [HERE / f for f in names]


def design():
    require(pool.sha(HERE / PLAN) == "53f2ea086727e87471611a94d739ba1fd6705d8c5102be52c176b23669bc6bf0", "Timing design changed")
    return pool.read(HERE / PLAN)


def starts(role):
    require(role in ROLES, "Unknown timing arm")
    return [(ANGLES[0], "prepared", True), (-ANGLES[0], "prepared", True)]


def parameters(role, angle):
    require(role in ROLES and abs(angle) == ANGLES[0], "Unknown timing start")
    return parent.parameters("prepared_inward", angle)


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
    base = "route" if role == "route" else "prepared_inward"
    c = parent.declaration(base)
    require(pool.same_bits(c, pool.read(HERE / parent.file(base))), "Wrong timing parent")
    policy = design()
    c["righting_spec"]["starts"] = [
        dict(id=f"placed_{i}", roll_rad=angle) for i, (angle, _, _) in enumerate(starts(role))
    ]
    c["righting_spec"]["descriptors"] = c["righting_spec"]["descriptors"][:1]
    c["production_entrypoints"].append("sdk/discovery/creature_reaction_timing.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c.update(
        campaign_id=Path(file(role)).stem, study=STUDY, loaded_role=role,
        purpose=policy["question"] + " Group " + role,
        seed=policy["seed"], decision=policy, post_worker=settings(role == "route"),
        predecessor=policy["predecessor"],
        coverage=["both signed starts", "unchanged controls", "original replay", "full contact retention"],
        not_covered=["unseen bodies", "portability", "locomotion improvement", "release"]
        + (["complete owner comparison"] if role == "route" else []),
    )
    c["covered_code_path_risks"].extend(["moment arithmetic", "mode and validator counts"])
    return c


def validate(c):
    require(pool.same_bits(c, declaration(c["loaded_role"])) and check_schedule(c), "Timing drift")
    policy = c["decision"]
    original = pool.read(HERE / PREVIOUS)
    require(
        pool.sha(HERE / PREVIOUS) == policy["predecessor"]["sha256"]
        and original["status"] == "direct_moment_readback_faster_offline"
        and original["screen"]["result"]["verdict"]["advance"] is True
        and original["source_commit"] == policy["source"] and not original["release_authority"]
        and policy["sequence"] == list(ROLES[1:]) and c["seed"] == 1061347
        and policy["profiles"] == [p["id"] for p in c["righting_spec"]["profiles"]]
        and c["capture_mode"] == "full" and c["maximum_trace_bytes_per_stream"] == 2**28,
        "Wrong timing source, schedule or capture",
    )
    variant(c)


def validates_capture(c):
    return prior.validates_capture(c, issue=declaration, schedule=check_schedule, name=file)


def coverage(folder, c, audit):
    groups = [list(range(i, i + 4)) for i in range(0, 8, 4)]
    require(
        c["loaded_role"] == "route"
        and c["mode"] == "route_ghost"
        and audit["ok"]
        and not audit["synthetic"]
        and audit["gpu_worlds"] == 8
        and audit["controller_rows_replayed"] == 592
        and audit["native_rows_verified"] == 2960
        and audit["reader_world_build_count"] == 0
        and audit["readback"]["reference_observations_checked"] == 592
        and audit["contact_reactions"]["samples_verified"] == 2960
        and audit["contact_reactions"]["controller_input"] is False
        and [g["cell_indices"] for g in audit["batches"]] == groups,
        "Incomplete loading route",
    )
    counts = [0] * 8
    loads = [0] * 8
    releases = {}
    active = set()
    for group, (angle, _, _) in zip(audit["batches"], starts("route"), strict=True):
        ids = group["cell_indices"]
        root = folder / "native" / group["batch_id"]
        worker = pool.read(root / "worker-result.json")
        require(pool.same_bits(worker["reaction_timing"], dict(variant="dual", reference=1480, direct=1480,
                                                               matched_words=62 * 1480)),
                "Missing dual reaction verification")
        pose, rate = parameters("route", angle)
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
        counts == [74] * 8
        and active == {i for i in range(8) if i % 4}
        and min(loads) > 0
        and set(releases) == {i for i in range(8) if i % 4 in (2, 3)}
        and all(0 < t <= HOLD for t in releases.values())
        and HOLD in releases.values(),
        "Unverified loading route",
    )
    return dict(
        complete=True,
        worlds=8,
        brake_prefix=BRAKE,
        reaction_samples=2960,
        loaded_samples=loads,
        paired_words=62 * 2960,
        release_steps=[releases[i] for i in sorted(releases)],
        controller_input=False,
        physical_acceptance_authority=False,
    )


STAGES = ("capture_validation_write_s", "worker_wall_s", "owner_wall_s")
FLOORS = (20, 10, 5)


def grade(rows, equal):
    roles = ROLES[1:]
    require([r["role"] for r in rows] == list(roles)
            and len({r["archive_relative_path"] for r in rows}) == 4,
            "Timing order or duplicate owner")
    for q in rows:
        a, b, c = [q[k] for k in STAGES]
        require(all(type(v) in (float, int) and math.isfinite(v) for v in (a, b, c))
                and 0 < a <= b <= c and q["solves"] == 57600 and q["commands"] == 11520
                and q["verified"] is True, "Missing timing or incomplete replay")
    require(type(equal) is list and len(equal) == 6 and all(type(q) is bool for q in equal),
            "Missing pair or invalid identity")
    comparisons = []
    for base, changed in ((0, 1), (3, 2)):
        before, after = rows[base], rows[changed]
        savings = {k: 1. - after[k] / before[k] for k in STAGES}
        met = {}
        for k, floor in zip(STAGES, FLOORS, strict=True):
            # Compare the actual stored values before rounding for display.
            b, d = before[k].as_integer_ratio(), after[k].as_integer_ratio()
            met[k] = (100 - floor) * b[0] * d[1] >= 100 * d[0] * b[1]
        comparisons.append(dict(original=before["role"], direct=after["role"],
                                reductions=savings, met=met, faster=all(met.values())))
    return dict(comparisons=comparisons, all_exact=all(equal),
                lead=all(equal) and all(pair["faster"] for pair in comparisons),
                automatic_adoption=False, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False)
