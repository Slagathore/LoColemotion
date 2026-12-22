"""Finite signed carryover. Missing predicates never establish a new served pair."""
from collections import Counter
import math

from creature_batch import require
from creature_amplitude_action import parse


STOCK = "godot_jolt"
MEASURED = ("mujoco", "rapier_parry", "godot_jolt_metered")
ALL = (*MEASURED[:2], STOCK, MEASURED[2])
CONTROL = (0, 1, 2, 3)
BODIES = (2, 4)
SIGNS = (0, 1)


def signed_row(packet, host, report, views):
    """Read the horizontal position at both required boundaries. Preserve stock unknowns."""
    require(packet["decisions"] == 1440 and len(views) == 1441 and host in ALL, "Missing full history")
    cell = packet["envelope"]["cell_id"]
    b, p, arm, side = parse(cell)
    require(b in BODIES and p == 1 and packet["lateral_velocity_m_s"] == [-.0045, .0045][side],
            "Changed signed assignment")
    screen = report["screen"]
    unknown = screen["unknown"]
    require(screen["disposition"] in ("eligible", "miss", "unknown")
            and (not unknown or unknown == ["nonzero_force"])
            and ((host == STOCK) == (screen["effort"] == "configured_only"))
            and (host != STOCK or bool(unknown)), "Unavailable effort mislabeled")
    # A known miss stays visible even if another predicate is unavailable.
    known_miss = bool(screen["failures"] or set(report["gate_failures"]) - {"effort"})
    if "effort" in report["gate_failures"] and not unknown:
        known_miss = True
    verdict = "miss" if known_miss else "unknown" if unknown else "eligible"
    require(report["eligible"] is (verdict == "eligible"), "Inconsistent eligibility")
    first, ramp, end = [views[i]["segments"]["torso"]["p"] for i in (0, 136, 1440)]
    full, late = end[0]-first[0], end[0]-ramp[0]
    require(all(math.isfinite(a) for point in (first, ramp, end) for a in point), "Nonfinite trajectory")
    tail = [(end[0]-ramp[0])*120/1304, (ramp[2]-end[2])*120/1304]
    return dict(cell=cell, host=host, body=b, index=arm, start=side, verdict=verdict,
                unknown=unknown, full_m=full, late_m=late, progress=full > 0 and late > 0,
                full_error=screen["raw_tracking"]["full"]["error_m_s"],
                late_error=math.dist(tail, [.2, 0.]))


def both(a, b):
    if "miss" in (a, b):
        return "miss"
    if a == b == "eligible":
        return "eligible"
    return "unknown"


def panel(table, host, arm):
    def pair(i, b):
        x, y = (table[host, i, b, k] for k in SIGNS)
        return both(x["verdict"], y["verdict"])
    records = []
    for b in BODIES:
        status = pair(arm, b)
        controls = [pair(i, b) for i in CONTROL]
        progress = all(table[host, arm, b, s]["progress"] for s in SIGNS)
        need = "eligible" in controls
        free = all(s == "miss" for s in controls)
        add = status == "eligible" and free
        lost = status == "miss" and need
        # Compare the best and worst resolutions of every unmeasured predicate.
        possible_loss = status != "eligible" and not free
        possible_stall = status != "miss" and not need and not progress
        records.append(dict(body=b, eligibility=status, controls=controls, progress=progress,
                            protects_control=need, added=add, stalled=add and not progress, lost=lost,
                            possible_loss=possible_loss, possible_stall=possible_stall))
    return dict(host=host, cases=records, additions=[r["body"] for r in records if r["added"] and not r["stalled"]],
                preserved=not any(r["possible_loss"] for r in records),
                no_stall=not any(r["possible_stall"] for r in records))


def compare(rows, past, survivors):
    """Order by program, body and sign, never by response or rank."""
    require(type(survivors) is list and survivors and sorted(set(survivors)) == survivors
            and all(type(i) is int and 4 <= i < 8 for i in survivors), "No verified shortlist")
    active = [*CONTROL, *survivors]
    cases = [(a, b, s) for a in active for b in BODIES for s in SIGNS]
    table = {}
    for row in rows:
        key = tuple(row[k] for k in ("host", "index", "body", "start"))
        host, a, b, s = key
        require(all(type(k) is int for k in (a, b, s)) and host in ALL and (a, b, s) in cases
                and row["cell"] == f"amplitude_{b}_1_{a}_{s}" and key not in table,
                "Duplicated or crossed signed case")
        require(row["verdict"] in ("eligible", "miss", "unknown")
                and (row["verdict"] != "unknown" or row["unknown"])
                and (not row["unknown"] or row["verdict"] != "eligible")
                and (host != STOCK or row["unknown"] == ["nonzero_force"])
                and (not row["unknown"] or host in (STOCK, "rapier_parry"))
                and all(type(row[k]) in (int, float) and math.isfinite(row[k])
                        for k in ("full_m", "late_m", "full_error", "late_error"))
                and min(row["full_error"], row["late_error"]) >= 0
                and row["progress"] is (min(row["full_m"], row["late_m"]) > 0),
                "Unsupported measurement or progress")
        table[key] = row
    require(len(table) == len(cases)*len(ALL) and len(past) == 3, "Missing host or repeat")
    previous = []
    for repeat in past:
        history = {(r["index"], r["body"], r["start"]): r for r in repeat
                   if r["condition"] == 1 and r["body"] in BODIES and r["index"] in active}
        require(len(repeat) == len({r["cell_id"] for r in repeat}) == 96
                and set(history) == set(cases), "Incomplete repeat")
        for (a, b, s), r in history.items():
            require(r["cell_id"] == f"amplitude_{b}_1_{a}_{s}" and type(r["eligible"]) is bool
                    and type(r["progress"]) is bool, "Repeat identity")
        previous.append(history)
    # An agreement can include two failures. Always keep the direction.
    carry = []
    for host in ALL:
        for n, warp in enumerate(previous, 1):
            counts = Counter()
            for key in cases:
                row = table[(host, *key)]
                before = "eligible" if warp[key]["eligible"] else "miss"
                counts[before+"_to_"+row["verdict"]] += 1
            agree = counts["eligible_to_eligible"]+counts["miss_to_miss"]
            unknown = counts["eligible_to_unknown"]+counts["miss_to_unknown"]
            carry.append(dict(host=host, repeat=n, counts=dict(counts), total=len(cases), agree=agree,
                              unknown=unknown, differ=len(cases)-agree-unknown))
    joint = []
    for key in cases:
        values = [table[(h, *key)]["verdict"] for h in MEASURED]
        row = dict(cell=table[(MEASURED[0], *key)]["cell"], verdicts=values,
                   warp=[panel[key]["eligible"] for panel in previous])
        row["triplet"] = ("unknown" if "unknown" in values else
                          values[0] if len(set(values)) == 1 else "mixed")
        joint.append(row)
    decisions = []
    for arm in survivors:
        prior_add = []
        for run in previous:
            def serves(i, body):
                return all(run[i, body, s]["eligible"] for s in SIGNS)
            new = [b for b in BODIES if serves(arm, b) and not any(serves(i, b) for i in CONTROL)]
            require(new and all(run[arm, b, k]["progress"] for b in new for k in SIGNS)
                    and all(serves(arm, b) or not any(serves(i, b) for i in CONTROL) for b in BODIES),
                    "Prior eligibility or progress changed")
            prior_add.append(new)
        panels = [panel(table, h, arm) for h in ALL]
        needed = [v for v in panels if v["host"] in MEASURED]
        common = sorted(set.intersection(*(set(x) for x in prior_add+[v["additions"] for v in needed])))
        lead = bool(common) and all(v["preserved"] and v["no_stall"] for v in needed)
        decisions.append(dict(index=arm, original=prior_add, panels=panels, common=common, lead=lead))
    fixed = [dict(host=h, body=b, start=s, decisions=[table[h, i, b, s]["verdict"] for i in (0, 1)])
             for h in ALL for b in BODIES for s in SIGNS]
    return dict(signed_starts=len(cases), hosts=list(ALL), measured_order=list(MEASURED),
                program_order=active, warp_comparisons=carry, same_cases=joint, fixed_copies=fixed,
                joint_counts=dict(Counter(c["triplet"] for c in joint)), programs=decisions,
                leads=[r["index"] for r in decisions if r["lead"]], confirmed_gain=False,
                automatic_adoption=False, training_data_authority=False, equivalence_authority=False,
                physical_acceptance_authority=False, release_authority=False)
