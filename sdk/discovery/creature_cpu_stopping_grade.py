"""Check the delivery boundary before granting any acquisition credit."""

from itertools import product

from creature_batch import require
from creature_cpu_scoring import Approach


class StoppingScore(Approach):
    def __init__(self, spec):
        # Arm 5 and reference 4 share the full 104-command measurement window.
        self.index = spec["index"]
        super().__init__(dict(spec, index=4) if self.index == 5 else spec)

    def finish(self):
        return dict(super().finish(), candidate_index=self.index)


def boundary(group, data, ref):
    change = group["edges"][f"{ref}:5"]
    if ref not in (1, 4):
        return change["delivered"]
    first = change["first"]
    ids = group["ids"]
    front = 1 + group["case"][1]
    active = [j for j, t in enumerate(change["motors"]) if t == 361]
    return bool(change["delivered"] and first.get("command") == first.get("numeric") == 361
                and active == [front, front+4] and not first.get("signed_zero") == 361
                and data[ids[5]]["seek_release"] > 72
                and (data[ids[ref]]["seek_release"] == 72 if ref == 1 else data[ids[ref]]["seek_release"] > 72))


def decision(route, details, groups, pairs):
    expected = {(0, 1, True), (0, -1, False)} if route else set(product(range(3), (1, -1), (True, False)))
    require({tuple(g["case"]) for g in groups} == expected and len(expected) == len(groups)
            and len(details) == (16 if route else 72) and len(pairs) == (4 if route else 0)
            and all(x["grade_equal"] and not x["first"] for x in pairs), "Changed stopping groups or repeats")
    if route:
        for g in groups:
            rows = [details[key] for key in g["ids"]]
            require([r["seek_release"] for r in rows] == [None, 72, None, None, 104, 104, 104, 104]
                    and rows[3]["brake_steps"] == 12 and 0 < rows[2]["release"] <= 72
                    and 12 < rows[3]["release"] <= 72 and not rows[0]["nonzero"]
                    and all(r["nonzero"] for r in rows[1:])
                    and all(boundary(g, details, k) for k in range(5)), "Unproven stopping delivery")
        return dict(complete=True, endpoint_authority=False, release_authority=False, repeat_pairs=4,
                    changes=[361, 361], worlds=16), None
    return None, comparison(groups, details)


def comparison(groups, details):
    # Reorder by body before testing the four sign-rate cells for each body.
    ordered = sorted(groups, key=lambda g: (g["case"][0], -g["case"][1], not g["case"][2]))
    data = [[details[z["ids"][k]] for z in ordered] for k in range(6)]
    flags = [[r["acquired"] for r in rows] for rows in data]
    whole = [[all(row[i:i+4]) for i in (0, 4, 8)] for row in flags]
    tests = []
    for k in range(5):
        delivery = [boundary(z, details, k) for z in ordered]
        delta = [int(a) - int(b) for a, b in zip(whole[5], whole[k], strict=True)]
        loss = [i for i in range(12) if data[k][i]["eligible"] and not data[5][i]["eligible"]]
        unsafe = [i for i in range(12) if data[5][i]["violations"]]
        tests.append(dict(reference=k, target_first=delivery, body_changes=delta, losses=loss, crossings=unsafe,
                          priority=delta.count(1) >= 2 and -1 not in delta and not loss and not unsafe and all(delivery)))
    return dict(records=tests, starts=[g["case"] for g in ordered], counts=list(map(sum, flags)), acquisition=flags,
                whole_bodies=whole, priority=all(v["priority"] for v in tests),
                terminal_eligible=[sum(r["eligible"] for r in rows) for rows in data],
                crossings=[sum(r["violations"] > 0 for r in rows) for rows in data],
                recovery_established=False, release_authority=False)
