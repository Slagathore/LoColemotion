"""Count unchanged 1131 stands per placement. Keep capture faults apart from physical misses."""

from collections import Counter

from creature_batch import require
from creature_catch_action import SEED
from creature_catch_roster import CANDIDATES
from creature_rear_start import assignments, NEAR, ORIGINALS, PITCHES, POSES, ROLES, SIZES, WIDE
from creature_tuck_motion import same


def command(value, limit):
    return type(value) is int and 0 <= value < limit


def check_record(r, role, item):
    """Refuse a malformed record. A late switch, a veto or a fall is a valid outcome."""
    pose, slot, code = item
    label = f"rear_{role}_{pose}_{slot:03d}"
    require(same([r["pose"], r["slot"], r["code"]], [pose, slot, code]) and r["cell_id"] == label
            and r["seed"] == SEED and r["pitch_degrees"] == PITCHES[pose]
            and ("landing" in r) == (code in CANDIDATES)
            and ("response" in r) == ("pairs" in r) == (code in (3001, 3002))
            and ("reversal" in r) == (code == 3002), "Wrong rear program, order or output")
    for sample in (r["prefix"], r["followup"], r):
        require(sample["admissible"] is (not sample["vetoes"])
                and same([sample[k] for k in ("cell_id", "pose", "slot", "seed", "code", "pitch_degrees")],
                         [label, pose, slot, SEED, code, PITCHES[pose]]), "Mismatched rear horizon")
    standing = r["standing"]
    end = standing["windows"]["7200"]
    require(standing["stood"] is (end["supported"]["terminal"] >= 300 and r["joint_limit_steps"] == 0)
            and r["joint_limit_steps"] == end["joint_solves"]
            and r["valid_stand"] is (standing["stood"] and r["admissible"]), "Wrong rear eligibility")
    moved = r["prefix"]["first_command_change"]
    require(moved is None or command(moved, 48), "Movement outside the first 48 commands")
    if code is None:
        require(moved is None and r["first_command_change"] is None, "Rear brake moved")
    if code in CANDIDATES:
        switch = r["landing"]
        latch, first = switch["latch"], switch["first"]
        require((latch is None or command(latch, 1440)) and type(switch["count"]) is int
                and 0 <= switch["count"] <= 1440-(latch or 0) and (first is None) == (switch["count"] == 0)
                and (first is None or latch is not None and latch <= first), "Impossible landing clock")
        require((first is None or command(first, 1440))
                and switch["delivered"] is (switch["first"] is not None and switch["first"] < 48)
                and switch["delivered"] is ("late_or_missing_switch" not in r["vetoes"]), "Wrong switch eligibility")
    if code in (3001, 3002):
        a = r["response"]
        require((a["first"] is not None) == (a["count"] > 0) and (a["count"] == 0) == ("missing_response" in r["vetoes"])
                and len(r["pairs"]) == 2 and r["both_identified"] is all(d["identified"] for d in r["pairs"]),
                "Unverified hip variant")
        require(all(d["effect_command"] == a["first"] for d in r["pairs"])
                and (a["first"] is not None or not r["both_identified"])
                and (not a["count"] or (command(a["first"], 1440 if a["stop"] is None else a["stop"])
                                        and command(a["trigger"], a["first"]+1))), "Wrong hip variant clock")


def switch_reason(switch):
    """Why a switch missed the limit. None means it was delivered in time."""
    if switch["delivered"]:
        return None
    if switch["latch"] is None:
        return "never_reached_latch"
    return "no_motor_change" if switch["first"] is None else "after_command_47"


def by_placement(rows):
    table = []
    for pose in POSES:
        part = [r for r in rows if r["pose"] == pose]
        table.append(dict(
            pose=pose, brakes=[dict(slot=r["slot"], on_target=r["target_contact"], first=r["first"],
                                    reason=None if r["target_contact"] else
                                    "never_touched" if r["first"] is None else "outside_target_bounds")
                               for r in part if r["code"] is None],
            switches=[dict(slot=r["slot"], code=r["code"], latch=r["landing"]["latch"], first=r["landing"]["first"],
                           reason=switch_reason(r["landing"])) for r in part if r["code"] in CANDIDATES]))
    return table


def coverage_metrics(rows, role):
    roster = assignments(role)
    require(len(rows) == len(roster) == SIZES[role] and len({(r["pose"], r["slot"]) for r in rows}) == len(rows),
            "Incomplete rear role or duplicate slot")
    for r, item in zip(rows, roster, strict=True):
        check_record(r, role, item)
    brakes = [r for r in rows if r["code"] is None]
    switches = [r for r in rows if r["code"] in CANDIDATES]
    started = sum(r["code"] is not None and r["prefix"]["first_command_change"] is not None for r in rows)
    astray = [r["cell_id"] for r in brakes if not r["target_contact"]]
    late = [r["cell_id"] for r in switches if not r["landing"]["delivered"]]
    known = [r for r in rows if r["pose"] in ORIGINALS]
    known_hits = sum(r["target_contact"] for r in known if r["code"] is None)
    known_switches = [r["landing"]["delivered"] for r in known if r["code"] in CANDIDATES]
    exercised = sorted({r["code"] for r in rows if r["code"] in (3001, 3002) and r["pose"] in ORIGINALS
                        and r["response"]["count"]})
    active = len(rows)-len(brakes)
    pilot = role == "route"
    # Only the two established sides judge the run. A new placement that switches late is an outcome.
    passed = (started == active and known_hits == len(ORIGINALS) and all(known_switches)
              and exercised == [3001, 3002])
    return dict(complete=True, role=role, route=pilot, ready=passed if pilot else None, worlds=len(rows),
                commands=1440*len(rows), steps=7200*len(rows), brakes=len(brakes),
                brakes_on_target=len(brakes)-len(astray), off_target_brakes=astray,
                active=active, changed_active=started, variants=len(switches), delivered=len(switches)-len(late),
                late_switches=late, original_brakes_on_target=known_hits, original_switches=len(known_switches),
                original_delivered=sum(known_switches), original_sides_exercised=exercised,
                placements=by_placement(rows),
                physical_acceptance_authority=False, release_authority=False)


def group(levels, poses):
    chosen = [v for v in levels if v["pose"] in poses]
    starts, stood = (sum(v[k] for v in chosen) for k in ("starts", "stood"))
    return dict(poses=list(poses), starts=starts, stood=stood, held=stood == starts)


def assess(panels):
    require(tuple(panels) == ROLES[1:], "Require both scored rear roles")
    rows = []
    for key, part in panels.items():
        coverage_metrics(part, key)
        rows.extend(part)
    levels, comparators, misses = [], [], []
    for pose in POSES:
        copies = [r for r in rows if r["pose"] == pose and r["code"] == 1131]
        # Two copies in each of four turns. Never count one slot twice.
        require(len({r["slot"] for r in copies}) == 8
                and sorted(r["slot"]//8 for r in copies) == [0, 0, 1, 1, 2, 2, 3, 3], "Missing or repeated 1131 copy")
        levels.append(dict(pose=pose, pitch_degrees=-PITCHES[pose], side="right" if pose % 2 else "left", starts=8,
                           stood=sum(r["valid_stand"] for r in copies),
                           by_turn=[sum(r["valid_stand"] for r in copies if r["slot"]//8 == t) for t in range(4)]))
        misses.extend(dict(cell_id=r["cell_id"], pose=pose, slot=r["slot"], vetoes=list(r["vetoes"]),
                           ending_held=r["standing"]["stood"], first_joint_veto=r["first_joint_veto"],
                           switch={k: r["landing"][k] for k in ("latch", "first")},
                           first_terminal_failure=r["standing"]["first_terminal_failure"])
                      for r in copies if not r["valid_stand"])
        for code in (None, 141, 135, 222, 3001, 3002):
            same_code = [r for r in rows if r["pose"] == pose and r["code"] == code]
            comparators.append(dict(pose=pose, code=code, starts=len(same_code),
                                    stood=sum(r["valid_stand"] for r in same_code)))
    originals, near, wide = (group(levels, p) for p in (ORIGINALS, NEAR, WIDE))
    require(near["starts"] == 48 and wide["starts"] == originals["starts"] == 16, "Wrong standing denominator")
    return dict(worlds=len(rows), commands=1440*len(rows), steps=7200*len(rows), by_pose=levels,
                originals=originals, near=near, wide=wide, misses=misses, comparators=comparators,
                valid_stands=sum(r["valid_stand"] for r in rows),
                unconditional_endings=sum(r["standing"]["stood"] for r in rows),
                vetoes=dict(Counter(v for r in rows for v in r["vetoes"])),
                automatic_adoption=False, physical_acceptance_authority=False)
