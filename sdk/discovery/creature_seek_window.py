"""One irreversible seek extension, with all original reference arms retained."""

from pathlib import Path
import math

import creature_loaded_reach as prior
from creature_batch import require
from creature_loaded_reach import HERE, HOLD, pool, righting

STUDY = "seek_window_v1"
PLAN = "creature_seek_window_design_v1.json"
PREVIOUS = "creature_loaded_reach_native_result_v1.json"
ROUTE = "creature_seek_window_route_v1.json"
ROLES = ("route", "reference_inward", "reference_outward")
TEST = ("seek-window", "test_creature_seek_window", 52)
GATES = [*prior.GATES, TEST]
EXTENDED = "seek_prepared_extended"
LONG = 104
LAYOUT = ((0, 1, 2, 4), (5, 6, 7, 9), (3, 8))


class Cell(prior.Cell):
    deadlines = {prior.POLICY: HOLD, EXTENDED: LONG}


class Batch(righting.RightingBatch):
    Controller = Cell


def file(role):
    require(role in ROLES, "Unknown seek duration role")
    return "creature_seek_window_" + role + "_v1.json"


def dependencies():
    paths = [PREVIOUS, PLAN, "creature_seek_window.py", "test_creature_seek_window.py", *map(file, ROLES)]
    return prior.dependencies() + [HERE / name for name in paths]


def design():
    require(pool.sha(HERE / PLAN) == "42bcba304b3cf82d2c1c7ac97617991ae53b0bb087a18815e447ff87f43b7b63", "Seek window design changed")
    return pool.read(HERE / PLAN)


def starts(role):
    require(role in ROLES, "Unscheduled approach rate")
    return [(a, "reference", inward) for a, _, inward in prior.starts(role)]


def parameters(role, angle):
    require(any(a == angle for a, _, _ in starts(role)), "Unscheduled approach sign")
    # The old pilot placed its second body. Here both signs start unprepared.
    return prior.parameters(
        "reference_inward" if role == "route" and angle > 0 else
        "reference_outward" if role == "route" else role, angle
    )


def initial_arrays(creatures, c):
    return prior.prior.initial_arrays(creatures, c, lookup=parameters)


def settings(ghost):
    return dict(prior.settings(ghost), protocol_sha256=pool.sha(HERE / PLAN))


def check_schedule(c):
    ghost = c["mode"] == "route_ghost"
    role = c["loaded_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and ghost == (role == "route") and c["mode"] in ("route_ghost", "development_discovery")
            and c["outer_steps"] == (106 if ghost else 1440)
            and c["batch_partition"] == "body_shape" and c["maximum_worlds_per_batch"] == 4
            and "admission" not in c and c["maximum_reader_wall_seconds"] == (900 if ghost else 3600)
            and pool.same_bits(c["post_worker"], settings(ghost))
            and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
            "Seek window schedule changed")
    return True


def declaration(role):
    c = prior.declaration(role)
    require(pool.same_bits(c, pool.read(HERE / prior.file(role))), "Wrong approach template")
    plan = design()
    c["righting_spec"]["profiles"].append(dict(prior.approach_profile(), id=EXTENDED, half_period_steps=LONG))
    c["production_entrypoints"].append("sdk/discovery/creature_seek_window.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c.update(campaign_id=Path(file(role)).stem, study=STUDY, decision=plan, seed=plan["seed"],
             purpose=plan["question"] + " Group " + role, predecessor=plan["predecessor"],
             outer_steps=106 if role == "route" else 1440, post_worker=settings(role == "route"))
    c["coverage"].extend(["four plus four plus two layout", "unprepared starts", "both approach deadlines"])
    c["covered_code_path_risks"].extend(["paired duration dispatch", "second handoff", "mixed sign brake batch"])
    return c


def validate(c):
    require(pool.same_bits(c, declaration(c["loaded_role"])) and check_schedule(c), "Seek window drift")
    old = pool.read(HERE / PREVIOUS)
    p = c["decision"]
    observation = old["diagnoses"]["command_budget"]
    require(pool.sha(HERE / PREVIOUS) == p["predecessor"]["sha256"]
            and old["status"] == "prepared_brake_confirmed_direct_acquisition_absent"
            and old["source_commit"] == p["source"] and not old["release_authority"]
            and observation["horizon"] == p["long"] == LONG and p["short"] == HOLD == 72
            and observation["short"] == {"ideal": 12, "fastest": 12}
            and p["layout"] == list(map(list, LAYOUT)) and p["sequence"] == list(ROLES)
            and p["profile_ids"] == [v["id"] for v in c["righting_spec"]["profiles"]]
            and c["seed"] == 1061413 and c["capture_mode"] == "full"
            and c["maximum_trace_bytes_per_stream"] == 2**28,
            "Unverified reference budget or layout")


def layout(n):
    require(type(n) is int and n in (10, 30), "Seek population changed")
    return [[start + offset for offset in group] for start in range(0, n, 10) for group in LAYOUT]


def batches(groups, metadata):
    chunks = layout(len(metadata))
    expected = [list(range(i, i + 10)) for i in range(0, len(metadata), 10)]
    require(list(groups.values()) == expected, "Approach body alias or order")
    for i, row in enumerate(metadata):
        require((row["body_index"], row["condition_index"], row["start_index"], row["candidate_index"])
                == (i // 10, 0, (i // 5) % 2, i % 5), "Crossed seek layout")
    return chunks


def validates_capture(c):
    return prior.prior.validates_capture(c, issue=declaration, schedule=check_schedule, name=file, layout=layout)


def coverage(folder, c, audit):
    result = prior.check_route(folder, c, audit, layout(10), [1.45, -1.45], parameters,
                               {1: HOLD, 4: LONG}, 5, 106)
    require(result["approach_steps"] == [HOLD, LONG, HOLD, LONG], "Missing paired deadline exposure")
    return result


def acquired(row):
    """The closest pose and longest uninterrupted dwell must refer to the same window."""
    k = row["candidate_index"]
    end = row["seek_release"] if k in (1, 4) else row["release"] if k else HOLD
    limit = LONG if k == 4 else HOLD
    q = row["approach"]
    hit, best, span = q["first_five"], q["closest"], q["longest"]
    require(type(end) is int and 0 < end <= limit and (k in (1, 4) or row["seek_release"] is None)
            and type(q["samples"]) is int and q["samples"] == end * 5
            and type(span) is int and 0 <= span <= end * 5
            and type(q["tail"]) is int and 0 <= q["tail"] <= span
            and type(best["step"]) is int and 1 <= best["step"] <= end * 5
            and type(best["error"]) in (float, int) and math.isfinite(best["error"]) and best["error"] >= 0
            and (best["error"] <= .05) == (span > 0)
            and ((hit is None) == (span < 5) == (q["at_hit"] is None)),
            "Invalid acquisition history")
    if hit is not None:
        point = q["at_hit"]
        require(type(hit) is int and 5 <= hit <= end * 5 and hit + span - 5 <= end * 5
                and point["step"] == hit and best["error"] <= point["error"] <= .05, "Invalid first dwell")
    return hit is not None


def grade(arms):
    cells = prior.prior.checked_cells(arms, dict.fromkeys(ROLES[1:], 1440), starts, parameters, extended=True)
    require(len(cells) == 60, "Approach denominator")
    groups = [[cells[0, "reference", p, b, sign, inward] for b in range(3)
               for sign in (True, False) for inward in (True, False)] for p in range(5)]
    flags = [list(map(acquired, rows)) for rows in groups]
    whole = [[all(hits[j:j + 4]) for j in (0, 4, 8)] for hits in flags]
    comparisons = []
    target = groups[4]
    for z in target:
        require(set(z["divergences"]) == {"0", "1", "2", "3"}, "Missing duration comparison")
    for k, original in enumerate(groups[:4]):
        confirmed = []
        for a, b in zip(original, target, strict=True):
            edges = b["divergences"][str(k)]
            require(set(edges) <= {"ctrl", "motor", "contact", "foot_load", "state", "command", "incoming"}
                    and all(type(t) is int and 1 <= t <= 7200 for t in edges.values()),
                    "Invalid duration comparison")
            ctrl = edges.get("ctrl")
            first = ctrl is not None and ctrl == min(edges.values())
            if k == 1:
                # A different history before withdrawal cannot identify a duration effect.
                first = (first and a["seek_release"] == HOLD and b["seek_release"] > HOLD
                         and edges.get("command") == ctrl == 5 * HOLD + 1)
            confirmed.append(first)
        diff = [int(y) - int(x) for x, y in zip(whole[k], whole[4], strict=True)]
        loss = sum(a["eligible"] and not b["eligible"] for a, b in zip(original, target, strict=True))
        unsafe = sum(z["violations"] > 0 for z in target)
        comparisons.append(dict(reference=k, body_changes=diff, target_first=confirmed,
                                terminal_losses=loss, crossings=unsafe,
                                priority=diff.count(1) >= 2 and -1 not in diff and all(confirmed)
                                and not loss and not unsafe))
    return dict(records=comparisons, acquisition=flags, whole_bodies=whole, counts=[sum(v) for v in flags],
                priority=all(r["priority"] for r in comparisons), denominator=len(cells),
                terminal_eligible=sum(v["eligible"] for v in cells.values()),
                joint_crossings=sum(v["violations"] > 0 for v in cells.values()),
                clean_loading=sum(v["early"]["complete_clean"] for v in cells.values()),
                recovery_established=False, physical_acceptance_authority=False,
                training_data_authority=False, release_authority=False)
