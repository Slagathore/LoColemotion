"""Check carryover from an independently decoded history.

For each host, body and program, enumerate both truth values for each
unobserved signed response. Keep only statements true under all completions.
"""
from collections import Counter
from itertools import product
import math


HOSTS = ["mujoco", "rapier_parry", "godot_jolt", "godot_jolt_metered"]
TRACEABLE = [HOSTS[i] for i in (0, 1, 3)]


def alternatives(left, right):
    def options(verdict):
        return {"unknown": (False, True), "miss": (False,), "eligible": (True,)}[verdict]
    return set(a and b for a in options(left) for b in options(right))


def kind(outcomes):
    return "unknown" if len(outcomes) == 2 else "eligible" if True in outcomes else "miss"


def check_statement(out, cells, earlier, proposals):
    """Recount the closed table. Unknown results remain in every denominator."""
    assert __debug__ and len(earlier) == 3 and proposals == sorted(set(proposals)) and proposals
    assert all(type(i) is int and 4 <= i < 8 for i in proposals)
    ids = [0, 1, 2, 3] + proposals
    cohort = [(i, b, s) for i in ids for b in (2, 4) for s in (0, 1)]
    assert out["program_order"] == ids and out["hosts"] == HOSTS and out["measured_order"] == TRACEABLE
    assert out["signed_starts"] == len(cohort)
    live = {}
    for r in cells:
        key = (r["index"], r["body"], r["start"])
        host = r["host"]
        i, b, s = key
        assert host in HOSTS and key in cohort and (host, key) not in live
        assert r["cell"] == "amplitude_%d_1_%d_%d" % (b, i, s)
        assert r["verdict"] in ("unknown", "miss", "eligible")
        assert not r["unknown"] or r["verdict"] != "eligible"
        assert host != HOSTS[2] or r["unknown"] == ["nonzero_force"]
        assert r["verdict"] != "unknown" or r["unknown"] == ["nonzero_force"]
        assert all(math.isfinite(r[k]) for k in ("full_m", "late_m", "full_error", "late_error"))
        assert r["progress"] is (r["full_m"] > 0 and r["late_m"] > 0)
        live[host, key] = r
    assert len(live) == len(cohort)*4
    old = [{(r["index"], r["body"], r["start"]):r for r in values if r["condition"] == 1}
           for values in earlier]
    assert all(len(values) == 96 for values in earlier) and all(len(table) == 48 for table in old)
    assert len(out["warp_comparisons"]) == 12
    for index, r in enumerate(out["warp_comparisons"]):
        h, j = divmod(index, 3)
        assert (r["host"], r["repeat"]) == (HOSTS[h], j+1)
        directions = Counter()
        agree = different = unknown = 0
        for key in cohort:
            z = live[HOSTS[h], key]["verdict"]
            valid = old[j][key]["eligible"]
            directions[("eligible" if valid else "miss")+"_to_"+z] += 1
            if z == "unknown":
                unknown += 1
            elif (z == "eligible") == valid:
                agree += 1
            else:
                different += 1
        assert r["counts"] == dict(directions)
        assert (r["total"], r["agree"], r["differ"], r["unknown"]) == (len(cohort),agree,different,unknown)
    joint = Counter()
    for r, key in zip(out["same_cases"], cohort, strict=True):
        labels = [live[h, key]["verdict"] for h in TRACEABLE]
        outcome = "unknown" if "unknown" in labels else "mixed" if "miss" in labels and "eligible" in labels else labels[-1]
        assert r == dict(cell=live[HOSTS[0], key]["cell"], verdicts=labels, triplet=outcome,
                         warp=[t[key]["eligible"] for t in old])
        joint[outcome] += 1
    assert dict(joint) == out["joint_counts"]
    fixed = []
    for h,b,s in product(HOSTS,(2,4),(0,1)):
        fixed.append(dict(host=h, body=b, start=s, decisions=[live[h,(i,b,s)]["verdict"] for i in (0,1)]))
    assert fixed == out["fixed_copies"]
    ranking = []
    for row, i in zip(out["programs"], proposals, strict=True):
        assert row["index"] == i
        shared = {2,4}
        for original,t in zip(row["original"],old,strict=True):
            served = [{b for b in (2,4) if t[j,b,0]["eligible"] and t[j,b,1]["eligible"]}
                      for j in [0,1,2,3,i]]
            needed = set.union(*served[:4])
            assert needed <= served[-1]
            added = served[-1]-needed
            assert added and original == sorted(added)
            assert all(t[i,b,s]["progress"] for s in (0,1) for b in added)
            shared &= added
        admissible = True
        for block,h in zip(row["panels"],HOSTS,strict=True):
            assert block["host"] == h
            gains = []
            unsafe = stopped = False
            for detail,b in zip(block["cases"],(2,4),strict=True):
                possible = []
                for arm in (0,1,2,3,i):
                    possible.append(alternatives(*(live[h,(arm,b,s)]["verdict"] for s in (0,1))))
                progress = all(live[h,(i,b,s)]["progress"] for s in (0,1))
                must, win, loss = [], [], []
                for scenario in product(*possible):
                    baseline = any(scenario[:4])
                    must.append(baseline)
                    win.append(not baseline and scenario[4])
                    loss.append(baseline and not scenario[4])
                assert detail == dict(body=b, eligibility=kind(possible[-1]), controls=list(map(kind,possible[:4])),
                                      progress=progress, protects_control=all(must), added=all(win),
                                      stalled=all(win) and not progress, lost=all(loss),
                                      possible_loss=any(loss), possible_stall=any(win) and not progress)
                unsafe |= any(loss)
                stopped |= any(win) and not progress
                if all(win) and progress:
                    gains.append(b)
            assert block["preserved"] == (not unsafe) and block["no_stall"] == (not stopped)
            assert block["additions"] == gains
            if h in TRACEABLE:
                shared &= set(gains)
                admissible &= not (unsafe or stopped)
        assert row["common"] == sorted(shared)
        assert row["lead"] is (admissible and bool(shared))
        if admissible and shared:
            ranking.append(i)
    assert ranking == out["leads"] and all(out[k] is False for k in (
        "physical_acceptance_authority", "equivalence_authority", "automatic_adoption",
        "training_data_authority", "confirmed_gain", "release_authority"))
    return ranking
