"""Paired starting poses with a single measured controller and no entry claim."""

import math

from creature_batch import require
from creature_prepared_cpu_grade import PreparedScore


class SupportScore(PreparedScore):
    """Keep the original post-release gap check separate from pre-deadline load."""

    def __init__(self, spec, creature):
        super().__init__(spec, creature)
        self.slot = spec["placement"]
        self.side = spec["sign"]
        self.initial_z = self.deadline = None
        self.loaded = self.torso = self.n = 0

    def solve(self, row, info):
        super().solve(row, info)
        i = row["step"]
        if i == 1:
            self.initial_z = row["center_of_mass"][2]
        if 331 <= i <= 360:
            self.loaded += bool(info["positive"] & {3, 5, 7, 9})
            self.torso += int(1 in info["positive"])
            self.n += 1
        if i == 360:
            x, y = row["qpos"][4:6]
            self.deadline = [row["center_of_mass"][2], 1. - 2. * (x*x + y*y),
                             self.side * row["qvel"][3]]

    def finish(self):
        require(self.n == 30 and self.deadline is not None and self.initial_z is not None,
                "Incomplete placement observation")
        return dict(super().finish(), placement=self.slot, initial_com_z=self.initial_z,
                    deadline=self.deadline, loaded=self.loaded, torso_loaded=self.torso)


def verify_pairs(group, rows, route, *, side=False):
    first = [0, 1] if side else list(range(5))
    slots = first + (([0, 1] if side else [1, 4]) if route else [])
    ids = group["ids"]
    require(len(ids) == len(set(ids)) == len(slots), "Placement group size")
    for n, (slot, name) in enumerate(zip(slots, ids, strict=True)):
        row = rows[name]
        failures = [k for k, failed in (("terminal", row["terminal"] < 300),
                                         ("joint", row["violations"] > 0)) if failed]
        case = [row["body"], row["sign"], row["inward"]]
        if side:
            require(type(row["tilt"]) is int, "Unbound side angle")
            case.append(row["tilt"])
        require(case == group["case"]
                and type(row["violations"]) is int and type(row["terminal"]) is int
                and row["failure_codes"] == failures and type(row["placement"]) is int
                and len(row["deadline"]) == 3 and all(type(x) in (int, float) and math.isfinite(x)
                        for x in [row["initial_com_z"], *row["deadline"]]), "Incomplete pose or veto")
        require(row["placement"] == slot and row["candidate_index"] == 3 and row["brake"] == 12
                and row["first"].get("control") == 61 and 12 <= row["release"] <= 72
                and row["repeat"] is (n >= len(first))
                and all(type(row[k]) is int and 0 <= row[k] <= 30 for k in ("loaded", "torso_loaded")),
                "Placement role or pre-deadline sample")
        for a in range(n):
            pair = group["edges"][f"{a}:{n}"]
            hit = pair["first"]
            if slots[a] == slot:
                require(not hit, "Unstable placement replica")
            else:
                require(not pair["delivered"] and hit.get("observation") == hit.get("prepared")
                        == hit.get("state") == 1 and hit.get("numeric", 61) >= 61,
                        "Placement is a start difference, not a command intervention")


def decision(route, rows, groups, repeats):
    require(len(groups) == (2 if route else 12) and len(rows) == (14 if route else 60),
            "Incomplete placement panel")
    for group in groups:
        verify_pairs(group, rows, route)
    if route:
        require(len(repeats) == 4 and all(pair["grade_equal"] and not pair["first"] for pair in repeats),
                "Pilot placement repeat differs")
        return dict(complete=True, repeat_pairs=4, cases=2, placements=5,
                    endpoint_authority=False, release_authority=False), None
    require(not repeats, "Unscheduled main replica")
    subjects = sorted(groups, key=lambda g: tuple(g["case"]))
    keys = [g["case"] for g in subjects]
    require(keys == [[b, s, i] for b in range(3) for s in (-1, 1) for i in (False, True)],
            "Missing or duplicate placement case")
    winners, unsafe, whole = [], [], []
    for slot in range(5):
        cells = [rows[g["ids"][slot]] for g in subjects]
        hits = {n for n, r in enumerate(cells) if r["eligible"]}
        winners.append(hits)
        unsafe.append([n for n, r in enumerate(cells) if r["violations"]])
        whole.append([b for b in range(3) if all(b*4+i in hits for i in range(4))])
    deltas = [dict(control=a, candidate=b, gains=sorted(winners[b]-winners[a]),
                   losses=sorted(winners[a]-winners[b])) for b in range(1, 5) for a in range(b)]
    gain = sorted(set(whole[4])-set(whole[2]))
    lost = sorted(set.union(*winners[:4])-winners[4])
    lead = len(winners[4]) >= 10 and not lost and not unsafe[4] and len(gain) >= 2
    return None, dict(cases=keys, eligible=[sorted(t) for t in winners], whole=whole, crossings=unsafe,
                      pairs=deltas, complete_gains=gain, lost=lost, priority=lead,
                      all_twelve=len(winners[4]) == 12, controller_advantage=False,
                      recovery_established=False, release_authority=False)
