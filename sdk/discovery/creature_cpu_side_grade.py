"""A prepared start can demonstrate standing capacity, never entry or recovery."""

from creature_batch import require
from creature_cpu_fold_grade import verify_pairs


def check_identity(bank):
    body, sign, inward, tilt = bank
    require(type(body) is type(sign) is type(tilt) is int and type(inward) is bool
            and tilt in (0, 1) and sign in (-1, 1) and body in range(3), "Invalid side case")
    return body, sign, inward


def table(tilt, rows, ordered):
    keys, hits, crossings = [], [[], []], [[], []]
    for g in ordered:
        subject = check_identity(g["case"])
        if g["case"][3] != tilt:
            continue
        keys.append(list(subject))
        for n, name in enumerate(g["ids"]):
            if rows[name]["eligible"]:
                hits[n].append(len(keys)-1)
            if rows[name]["violations"]:
                crossings[n].append(len(keys)-1)
    require(keys == [[b, s, i] for b in range(3) for s in (-1, 1) for i in (False, True)],
            "Missing or duplicate side start")
    full = [[b for b in range(3) if all(4*b+j in passed for j in range(4))] for passed in hits]
    return dict(cases=keys, eligible=hits, crossings=crossings, whole=full,
                gains=sorted(set(hits[1])-set(hits[0])), losses=sorted(set(hits[0])-set(hits[1])),
                complete_gains=sorted(set(full[1])-set(full[0])))


def decision(route, rows, groups, repeats):
    require(type(route) is bool and len(groups) == (4 if route else 24)
            and len(rows) == (16 if route else 48), "Incomplete side panel")
    names = [key for g in groups for key in g["ids"]]
    require(len(set(names)) == len(names) == len(rows) and set(names) == set(rows),
            "Repeated or missing side history")
    for g in groups:
        check_identity(g["case"])
        for name in g["ids"]:
            row = rows[name]
            require(type(row["body"]) is type(row["sign"]) is int and type(row["inward"]) is bool
                    and row["cell_id"] == name and type(row["brake"]) is type(row["release"]) is int,
                    "Changed placement identity")
        verify_pairs(g, rows, route, side=True)
    if route:
        require({tuple(g["case"]) for g in groups}
                == {(1, s, s == -1, t) for s in (-1, 1) for t in range(2)}
                and [(r["left"], r["right"]) for r in repeats]
                == [(g["ids"][i], g["ids"][i+2]) for g in groups for i in (0, 1)]
                and len(repeats) == 8 and all(r["grade_equal"] is True and not r["first"] for r in repeats),
                "Pilot must exercise both tilts and every replica")
        return dict(complete=True, repeat_pairs=8, cases=4, placements=2, tilts=2,
                    endpoint_authority=False, release_authority=False), None
    require(not repeats, "Unexpected side replica")
    ordered = sorted(groups, key=lambda g: tuple(g["case"]))
    original, side = [table(t, rows, ordered) for t in (0, 1)]
    # Original missed both outward rates on subject 1, at positions 4 and 6.
    repeated = original["eligible"] == [[j for j in range(12) if j not in (4, 6)], list(range(12))]
    clean = all(not v["losses"] and not v["crossings"][1] for v in (original, side))
    extended = len(side["complete_gains"]) >= 2
    return None, dict(original=original, side=side, repeated=repeated, extended=extended, clean=clean,
                      priority=repeated and extended and clean, controller_advantage=False,
                      recovery_established=False, release_authority=False)
