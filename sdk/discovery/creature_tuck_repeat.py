"""Fresh position-balanced repeats of the three selected prepared strokes."""

import hashlib
import json
import math
from pathlib import Path

from creature_batch import require
from creature_contact_reactions import POLICY
import creature_tuck_motion as original
from creature_tuck_motion import admit, coverage, same


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE/"creature_tuck_repeat_design_v1.json"
PLAN_SHA = "1ff9ae01734f2a1ebe0567caf9e21df45de4034870ecb104ca3f55e39147f5fa"
STUDY = "tuck_repeat_v1"
ROLES = ("route", "main")
ROUTE = "creature_tuck_repeat_route_v1.json"
REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review(repeat=True)"
REVIEW_GLOB = "sdk2-tuck-repeat-review-route-v1-verification-*"
SEED = 1062543
ORDER = (None, 141, 135, 222)
GATES = [*original.GATES, ("tuck-repeat", "test_creature_tuck_repeat", 68)]


def selected(prior):
    from creature_tuck_outcomes import rank
    result = rank(prior["scored_rows"])
    require(same(result, prior["decision"]) and prior["independent_agreement"] is True
            and not result["leads"] and result["repeat"] == list(ORDER[1:])
            and prior["main"]["worlds"] == 1024 and prior["withheld"] == 0
            and prior["technical_refusals"] == 0, "Changed search or repeat selection")
    return result["repeat"]


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Changed repeat design")
    spec = json.loads(raw)
    for item in spec["antecedents"]:
        data = (ROOT/item["path"]).read_bytes()
        require(len(data) == item["byte_length"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "Changed repeat predecessor")
    results = json.loads((HERE/"creature_tuck_motion_result_v1.json").read_bytes())
    require(spec["cases"] == list(map(list, original.CASES)) and spec["seed"] == SEED
            and spec["sequence"] == list(ROLES) and spec["repetitions"] == 4
            and spec["codes"] == selected(results), "Changed repeat cases")
    return spec


def file(role):
    require(role in ROLES, "Unknown prepared repeat role")
    return f"creature_tuck_repeat_{role}_v1.json"


def dependencies():
    files = [*original.dependencies(), PLAN, *(HERE/file(k) for k in ROLES),
             *(ROOT/item["path"] for item in design()["antecedents"]),
             *(HERE/name for name in ("creature_tuck_repeat.py", "check_creature_tuck_repeat.py",
                                       "test_creature_tuck_repeat.py"))]
    return list(dict.fromkeys(files))


def assignments(role):
    file(role)
    return [(pose, slot, ORDER[(slot%4 + slot//4)%4]) for pose in range(4)
            for slot in range(4 if role == "route" else 16)]


def declaration_for(role, pose, slot, code):
    data = original.declaration_for(role, pose, slot, code)
    data["cell_id"] = f"repeat_{role}_{pose}_{slot:03d}"
    return data


def checked(cell):
    role, pose, slot = cell["role"], cell["pose"], cell["slot"]
    width = 4 if role == "route" else 16
    require(role in ROLES and type(pose) is int and 0 <= pose < 4 and type(slot) is int and 0 <= slot < width,
            "Invalid prepared repeat slot")
    expected = assignments(role)[pose*width + slot]
    require(same(cell, declaration_for(role, *expected)), "Changed selected motion or repeat order")
    return original.prepared()[pose]


def declaration(role):
    ghost = role == "route"
    spec = design()
    base = original.declaration("route" if ghost else "front_near")
    key, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=key, module=module, count=count))
    base["production_entrypoints"].extend(["sdk/discovery/creature_tuck_repeat.py",
                                            "sdk/discovery/check_creature_tuck_repeat.py"])
    base.update(campaign_id=Path(file(role)).stem, purpose=spec["question"]+" Group "+role, study=STUDY,
                seed=SEED, decision=spec, predecessor=spec["antecedents"][0], tuck_role=role,
                coverage=["identical four prepared poses", "three selected strokes and matched brake",
                          "one full repetition" if ghost else "four balanced repetitions"],
                covered_code_path_risks=["exact selection", "full native delivery", "contact force reconstruction",
                                         "all 240 solve limits", "command continuity and complete streams"],
                not_covered=["standing", "push entry", "learning", "transfer", "new bodies"]
                            + (["repeat consistency", "motion decisions"] if ghost else []))
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4
            and c["batch_partition"] in ("single", "body_shape") and c["outer_steps"] == 48
            and same(c["tuck_reactions"], POLICY) and c["seed"] == SEED
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Changed repeat capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Changed repeat declaration")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate prepared repeat assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])


def initial_arrays(creatures, c):
    return original.initial_arrays(creatures, c, checked)


class Cell(original.Cell):
    expected_seed = SEED
    check_cell = staticmethod(checked)


class Batch(original.Batch):
    Controller = Cell


def assess(rows):
    """Compare every active start to the best raw brake at that pose, even if vetoed."""
    groups = {(pose, code): [] for pose in range(4) for code in ORDER}
    require(len(rows) == 64, "Missing repeat")
    for row, item in zip(rows, assignments("main"), strict=True):
        pose, slot, code = item
        require(same([row["pose"], row["slot"], row["code"]], item)
                and row["cell_id"] == f"repeat_main_{pose}_{slot:03d}" and row["seed"] == SEED
                and row["admissible"] is (not row["vetoes"])
                and (row["first_joint_veto"] is not None) == ("joint" in row["vetoes"])
                and all(type(row[k]) in (int, float) and math.isfinite(row[k])
                        for k in ("minimum", "gain_79", "gain_120", "final_gain"))
                and row["minimum"] <= min(row["gain_120"], row["final_gain"]), "Invalid repeat record")
        groups[pose, code].append(row)
    strongest, ranges, brakes = [], [], []
    for pose in range(4):
        brakes.extend(groups[pose, None])
        for code in ORDER:
            scores = [r["minimum"] for r in groups[pose, code]]
            low, high = min(scores), max(scores)
            ranges.append(dict(pose=pose, code=code, low=low, high=high, spread=high-low))
            if code is None:
                strongest.append(high)
    outcomes = []
    for code in ORDER[1:]:
        active = [r for p in range(4) for r in groups[p, code]]
        gains = [r["minimum"] for r in active]
        margins = [r["minimum"] - strongest[r["pose"]] for r in active]
        count = sum(r["admissible"] for r in active)
        advantage = count == 16 and min(margins) > .00001
        outcomes.append(dict(code=code, cells=[r["cell_id"] for r in active], admissible=count, gains=gains,
                             margins=margins, worst_gain=min(gains), worst_margin=min(margins),
                             worst_terminal=min(r["final_gain"] for r in active), repeated_margin=advantage,
                             sustained=advantage and min(gains) > .00001))
    def matches(row):
        violation = row["first_joint_veto"]
        if row["pose"] in (1, 3):
            return violation is None
        return violation is not None and violation["slots"] == [0 if row["pose"] == 0 else 6]
    clean = all(row["first_joint_veto"] is None for row in rows if row["code"] is not None)
    return dict(strongest_raw_brake=strongest, ranges=ranges, strokes=outcomes,
                joint_pattern=clean and all(matches(r) for r in brakes),
                sustained_codes=[o["code"] for o in outcomes if o["sustained"]],
                search_lead=False, automatic_adoption=False, training_data_authority=False,
                physical_acceptance_authority=False, release_authority=False)
