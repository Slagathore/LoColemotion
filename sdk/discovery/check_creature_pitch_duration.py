"""Read both fixed duration windows from the captured native clocks."""

import math

from creature_batch import require
from check_creature_tuck_motion import policy, strict
from check_creature_end_pitch import placements, slots, compare


def crosscheck(c, bindings):
    role, poses = c["tuck_role"], placements()
    require(c["study"] == "pitch_duration_v1" and c["seed"] == 1062550
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["readback"]["reference_check"] is (role == "route")
            and (c["outer_steps"], c["internal_steps_per_outer"], c["timestep_s"]) == (264, 5, 1/600)
            and c["capture_mode"] == "full" and "post_worker" not in c, "Duration schedule clock or role")
    for (p, slot, code), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        case = poses[p]
        profile = policy(case, code)
        label = "duration_%s_%d_%03d" % (role, p, slot)
        expected = dict(cell_id=label, code=code, slot=slot, pose=p, role=role, profile=profile,
                        motor_effectiveness=[1]*8, descriptor=case["declaration"]["descriptor"])
        require(strict(expected, cell) and strict(bound, dict(case["binding"], cell_id=label, candidate_id=profile["id"])),
                "Duration nominal pose, command or slot mismatch")


def followup(heights, initial, samples, calls, joints):
    require(len(heights) == len(samples) == 1320 and len(calls) == 264 and len(joints) == 8,
            "Wrong long sample count")
    require(math.isfinite(initial) and all(math.isfinite(v) for v in heights), "Invalid duration record")
    margin = min((min(value-j["lower_limit_rad"], j["upper_limit_rad"]-value), row["step"], k, value)
                 for row in samples for k, (j, value) in enumerate(zip(joints, row["qpos"][7:], strict=True)))
    phases = [q["resolution"]["phase"] for q in calls]
    flags = [p == "upright_stance" for p in phases]
    times = [k for k, v in enumerate(flags) if v]
    changes = [[0, flags[0]]]+[[k+1, b] for k, (a, b) in enumerate(zip(flags, flags[1:])) if a != b]
    prefix = heights[239]
    maximum = max(range(240, 1321), key=lambda t: (heights[t-1], -t))
    peak = heights[maximum-1]
    low, index = min((v, j) for j, v in enumerate(heights, 1) if j >= maximum)

    def markers(reference):
        passed = [k for k, v in enumerate(heights, 1) if v+initial-reference > .00001]
        if not passed:
            return [None]*3
        first, last = min(passed), max(passed)
        drop = max(set(range(1, 1321)).difference(passed), default=0)
        return [first, last, drop+1 if last == 1320 else None]

    down = [j for j, gain in enumerate(heights, 1) if j > 240 and prefix-gain > .00001]
    lost = [j for j, gain in enumerate(heights, 1) if j > 240 and gain <= .00001]
    return dict(stance_changes=changes, stance_commands=len(times), first_stance=times[0] if times else None,
                last_stance=times[-1] if times else None, closest=list(margin), peak=peak, peak_step=maximum,
                subsequent=low, subsequent_step=index, drawdown=peak-low, first_below_240=min(down, default=None),
                first_loss=min(lost, default=None), at_240=prefix, absolute_events=[markers(k/100) for k in (25, 50, 75, 90)],
                cycle_ends=[heights[t-1] for t in (420, 600, 780, 960, 1140, 1320)],
                final_floor=min(heights[-181:]))


def independent_assessment(rows):
    """Read exposure, window eligibility and final-cycle advances independently."""
    early, differences = [], {}
    for r in rows:
        profile = r["prefix"]
        clocks = r["duration"]
        for key in ("cell_id", "seed", "code", "pitch_degrees", "pose", "slot", "first",
                    "target_contact", "initial_up", "gain_120", "gain_79"):
            require(strict(profile[key], r[key]), "Earlier record belongs to a different motion")
        require(profile["final_gain"] == clocks["at_240"] and 120 <= profile["minimum_step"] <= 240
                and r["minimum_step"] in range(240, 1321) and r["final_gain"] == clocks["cycle_ends"][5]
                and len(clocks["cycle_ends"]) == 6 and 240 <= clocks["peak_step"] <= clocks["subsequent_step"] <= 1320,
                "Terminal sample mismatch")
        require(math.isfinite(clocks["closest"][0]) and (clocks["closest"][0] >= 0) == ("joint" not in r["vetoes"])
                and all(k == "unchanged" or k in r["vetoes"] for k in profile["vetoes"])
                and r["minimum"] <= clocks["final_floor"] <= clocks["cycle_ends"][4]
                and r["minimum"] <= clocks["subsequent"] <= r["final_gain"] <= clocks["peak"]
                and r["final_gain"] >= clocks["final_floor"] and profile["final_gain"] <= clocks["peak"],
                "Inconsistent long panel")
        early.append(profile)
        differences[r["cell_id"]] = clocks["final_floor"] - profile["final_gain"]
    first = compare(early, "duration", 1062550)
    second = compare(rows, "duration", 1062550, continuation=True)
    kept, advanced = [], []
    for action in [141, 135, 222]:
        if action in second["pitch_leads"]:
            group = [r for r in rows if r["pitch_degrees"] == 80 and r["code"] == action]
            require(len(group) == 16, "Incomplete duration group")
            kept.append(action)
            if min(differences[r["cell_id"]] for r in group) > .00001:
                advanced.append(action)
    return dict(prefix=first, followup=second, persistent=kept, progress=advanced, final_cycle=differences,
                qualification_authority=False, physical_acceptance_authority=False, release_authority=False,
                training_data_authority=False, automatic_adoption=False)
