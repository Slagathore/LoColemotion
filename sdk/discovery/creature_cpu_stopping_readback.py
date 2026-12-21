"""Rebuild the stopping panel, every actuator word and the paired decision from retained records."""

from itertools import product
import math
import struct

from check_creature_point_history import D, require, load
from creature_cpu_readback import SEEK_ARMS


def assignments(route):
    template = load(D / "creature_seek_window_reference_inward_v1.json")["righting_spec"]
    require(template == load(D / "creature_seek_window_reference_outward_v1.json")["righting_spec"])
    prior = template["profiles"]
    require(tuple(s["id"] for s in prior) == SEEK_ARMS and prior[-1]["half_period_steps"] == 104)
    schedules = {i: p for i, p in enumerate(prior)}
    schedules[5] = dict(schedules[4], id="seek_stopping_envelope")
    values = []
    for i in range(16 if route else 72):
        group, local = divmod(i, 8 if route else 6)
        inward = not group if route else group < 6
        b = (group//2) % 3
        signed = 1 - 2*(group % 2)
        idx = (0, 1, 2, 3, 4, 5, 4, 5)[local]
        name = "cpu_stop_%d_%d_%d_%d" % (b, int(inward), group % 2, local)
        desc = dict(cell_id=name, descriptor=template["descriptors"][b],
                    profile=schedules[idx], motor_effectiveness=[1]*8)
        values.append(dict(trial="stopping", index=idx, sign=signed, body=b, arm=schedules[idx]["id"],
                           declaration=desc, inward=inward, repeat=local > 5, decisions=106 if route else 1440))
    return values


def proposal(delta, cap):
    require(math.isfinite(delta) and math.isfinite(cap) and 0. < cap <= 2.5)
    # Reconstruct the binary64 word, then independently invert the 25 terms
    # of the braking sum. The second check never substitutes a rounded word.
    maximum = cap
    for j in range(25, 0, -1):
        trial = (j*.05*(j-1) + abs(delta)*120.)/j
        if trial < maximum:
            maximum = trial
    left, right = 0., cap
    for _ in range(60):
        guess = (left+right)/2
        travel = math.fsum(max(0., guess-k/10.) for k in range(25))/120.
        if travel > abs(delta):
            right = guess
        else:
            left = guess
    require(abs(maximum-left) <= 1.e-12)
    return -maximum if delta < 0. else maximum


def stopping_motor(cmd, role, tick, old, ledger, c, q):
    action = cmd["resolution"]
    base = c["compiled"]["morphology"]["morphology_spec"]
    require(role["index"] == 5 and role["trial"] == "stopping" and role["sign"] in (1, -1)
            and cmd["binding"]["candidate_id"] == role["arm"] == "seek_stopping_envelope"
            and cmd["request"]["state"]["semantic_step"] == tick
            and struct.pack("8d", *old) == struct.pack("8d", *action["previous_canonical_velocities_rad_s"]))
    dot = 1. - 2.*(q[4]**2 + q[5]**2)
    require(abs(dot-action["observed_up_dot"]) < 2.e-10)
    if tick >= 104 or (action["observed_up_dot"] >= .9
                       and q[2] >= .6*c["compiled"]["geometry"]["initial_torso_center_y_m"]):
        ledger.setdefault("withdraw", tick)
    neutral = "withdraw" in ledger
    front = 2 if role["sign"] > 0 else 0
    require(action["approach_side"] == ("pose_a" if front else "pose_b")
            and action["approach_neutral"] is neutral and action["mode"] == "rock"
            and action["phase"] == ("extension" if neutral else "approach"))
    for i, (item, actuator, angle, last, record, sent) in enumerate(zip(
            base["joints"], base["actuators"], q[7:], old,
            action["ordered_commands"], cmd["native_targets"], strict=True)):
        lo, hi = item["lower_limit_rad"], item["upper_limit_rad"]
        cap = min(2.5, actuator["maximum_target_speed_rad_s"])
        goal = 0. if neutral else {front: hi*.9, front+4: lo*.9}.get(i, 0.)
        delta = goal-angle
        raw = proposal(delta, cap) if goal and tick >= 72 else delta*6.
        limited = max(-cap, min(raw, cap))
        command = max(last-.1, min(limited, last+.1))
        applied = min(max(0., (hi-angle)/(1./120.)), max(min(0., (lo-angle)/(1./120.)), command))
        actual = (record["target_position_rad"], record["proposed_velocity_rad_s"], record["maximum_speed_rad_s"],
                  record["canonical_velocity_rad_s"], sent)
        require(struct.pack("5d", *actual) == struct.pack("5d", goal, raw, cap, applied, applied))
        require(record["speed_limited"] is (raw != limited) and record["slew_limited"] is (command != limited)
                and record["joint_guard_applied"] is (command != sent)
                and record["observed_joint_limit_breach"] is (not lo <= angle <= hi))
    return cmd["native_targets"]


def onset(entry, samples, comparator):
    contrast = entry["edges"][str(comparator)+":5"]
    if comparator in (1, 4):
        start = contrast["first"]
        expected = {0, 4} if entry["case"][1] < 0 else {2, 6}
        if {i for i, step in enumerate(contrast["motors"]) if step == 361} != expected:
            return False
        if any(start.get(k) != 361 for k in ("numeric", "command", "control", "request")) or start.get("signed_zero") == 361:
            return False
        periods = [samples[key]["seek_release"] for key in entry["ids"]]
        if periods[5] < 73 or (periods[1] != 72 if comparator == 1 else periods[4] < 73):
            return False
    return contrast["delivered"]


def verdict(route, rows, groups, duplicates):
    table = {tuple(x["case"]): x for x in groups}
    require(len(table) == len(groups) and len(rows) == (16 if route else 72))
    if not route:
        require(not duplicates)
        return None, judge(table, rows)
    require(set(table) == {(0, 1, True), (0, -1, False)} and len(duplicates) == 4
            and all(not v["first"] and v["grade_equal"] for v in duplicates))
    for group in table.values():
        records = [rows[key] for key in group["ids"]]
        require(all(onset(group, rows, i) for i in range(5))
                and len(records) == 8 and not records[0]["nonzero"]
                and all(k["nonzero"] for k in records[1:])
                and 12 < records[3]["release"] <= 72 and 0 < records[2]["release"] <= 72
                and records[3]["brake_steps"] == 12
                and [records[i]["seek_release"] for i in (1, 4, 5, 6, 7)] == [72, 104, 104, 104, 104])
    return dict(worlds=16, repeat_pairs=4, changes=[361, 361], complete=True, release_authority=False,
                endpoint_authority=False), None


def judge(table, rows):
    keys = list(product(range(3), (1, -1), (True, False)))
    require(set(table) == set(keys))
    passes, entries, claims = [], [], []
    for k in range(6):
        flags = [rows[table[x]["ids"][k]]["approach"]["longest"] >= 5 for x in keys]
        passes.append(flags)
        entries.append([sum(flags[4*i:4*i+4]) == 4 for i in range(3)])
    faults = [[i for i, x in enumerate(keys) if rows[table[x]["ids"][k]]["violations"]] for k in range(6)]
    eligible = [{i for i, x in enumerate(keys) if rows[table[x]["ids"][k]]["eligible"]} for k in range(6)]
    for r in range(5):
        matches = [onset(table[x], rows, r) for x in keys]
        lost = sorted(eligible[r] - eligible[5])
        changes = [int(entries[5][i]) - int(entries[r][i]) for i in range(3)]
        good = sum(v > 0 for v in changes) >= 2 and min(changes) >= 0 and not lost and not faults[5] and all(matches)
        claims.append(dict(reference=r, target_first=matches, body_changes=changes, losses=lost,
                           crossings=faults[5], priority=good))
    return dict(starts=list(map(list, keys)), whole_bodies=entries, counts=[row.count(True) for row in passes],
                acquisition=passes, records=claims, terminal_eligible=list(map(len, eligible)),
                crossings=list(map(len, faults)), priority=all(v["priority"] for v in claims),
                recovery_established=False, release_authority=False)
