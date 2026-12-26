"""Require the top three landing programs to reproduce on four fresh slots per pose."""

import hashlib
import json
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_pitch_landing as grid
from creature_pitch_landing import BASE, EPS, HERE, PILOT, ROOT, Record, admit, coverage, same, reset
from creature_tuck_motion import prepared


PLAN = HERE/"creature_landing_repeat_design_v2.json"
PLAN_SHA = "088fdc3fe10c47d3f7b9e94156ec71468d10d5b53db18d783fce97d471a62153"
STUDY = "landing_repeat_v2"
ROLES = ("route", "main")
ROUTE = "creature_landing_repeat_route_v2.json"
REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review(confirmation=True)"
REVIEW_GLOB = "sdk2-landing-repeat-review-route-v2-verification-*"
SEED = 1062571
SELECTED = (1072, 1000, 1144)
SCREENED = (1072, 1000, 1144)
GATES = [*grid.GATES, ("landing-repeat", "test_creature_landing_repeat", 75)]


def predecessor(report, events):
    d = report["decision"]
    order = d["ranking"]
    expected = sorted(order, key=lambda v: (-v["finish"], -v["local"], -v["admissible"],
                                            -v["worst_margin"], -v["worst_last"], v["code"]))
    require(report["technical_refusals"] == report["withheld"] == 0 and report["independent_agreement"]
            and events["independent_agreement"] and events["decision"]["starts"] == d["starts"] == 1024
            and events["decision"]["scored"]["n"] == d["alternatives"] == 864
            and d["unchanged"] == 160 and report["route"]["worlds"] == 32
            and order == expected and len(order) == 216 and {r["code"] for r in order} == set(range(1000, 1216)),
            "Missing full screen")
    for item in order:
        rows = item["cases"]
        require([v["pose"] for v in rows] == [4, 5, 6, 7] and all(
                item[k] == sum(v[k] for v in rows) for k in ("admissible", "finish", "local"))
                and item["worst_margin"] == min(v["margin"] for v in rows)
                and item["worst_last"] == min(v["last"] for v in rows), "Changed earlier grades")
    require(any(v["admissible"] for v in order) and d["top_three"] == [r["code"] for r in order[:3]]
            and tuple(d["top_three"]) == SELECTED and [r["code"] for r in order if r["finish"] == 4] == d["screen_leads"]
            and tuple(k for k in SELECTED if k in d["screen_leads"]) == SCREENED, "Changed landing choices")


def design():
    data = PLAN.read_bytes()
    require(hashlib.sha256(data).hexdigest() == PLAN_SHA, "Unbound landing repeat")
    d = json.loads(data)
    refs = d["antecedents"]
    records = []
    for item in refs:
        raw = (ROOT/item["path"]).read_bytes()
        require(len(raw) == item["byte_length"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
                "Changed screening source")
        records.append(json.loads(raw))
    outcome, panel, effects, registration, original, frozen, first, route, main, failed = records
    require(d["schema_version"] == "locolemotion_creature_landing_repeat_design_v2"
            and frozen["design"] == failed["design"] == refs[6] and failed["prospective_component"] == refs[5]
            and failed["source_commit"] == d["source_parent_commit"] and failed["invalid_worlds"] == 32
            and failed["withheld"] == 128 and failed["graded"] == 0
            and not failed["diagnosis"]["result"]["admission"] and failed["diagnosis"]["result"]["refused"]
            and route["decision"] == main["decision"] == first and first["antecedents"] == refs[:5]
            and all(same(d[key], val) for key, val in first.items()
                    if key not in ("antecedents", "source_parent_commit", "schema_version")),
            "Unbound first pilot or changed question")
    require(outcome["schema_version"] == "locolemotion_creature_comparison_component_v57"
            and outcome["closed_comparisons"] == dict(pitch_landing=refs[1], landing_divergence=refs[2])
            and panel["prospective_component"] == outcome["previous_component"] == refs[3]
            and effects["source_result"] == refs[1] and panel["design"] == registration["design"] == refs[4]
            and same(original, grid.design()) and d["seed"] == SEED and d["cases"] == original["cases"]
            and d["selection_order"] == outcome["top_three"] == list(SELECTED)
            and d["prior_pass"] == list(SCREENED) and d["sequence"] == list(ROLES)
            and d["pilot_codes"] == list(PILOT) and d["control_codes"] == list(BASE)
            and d["pose_order"] == [4, 5, 6, 7], "Changed prior panel or execution order")
    predecessor(panel, effects)
    return d


def file(role):
    require(role in ROLES, "Unknown landing repeat role")
    return f"creature_landing_repeat_{role}_v2.json"


def dependencies():
    current = [PLAN, *(HERE/file(k) for k in ROLES), *(ROOT/r["path"] for r in design()["antecedents"]),
               HERE/"creature_landing_repeat.py", HERE/"check_creature_landing_repeat.py",
               HERE/"test_creature_landing_repeat.py"]
    return list(dict.fromkeys([*grid.dependencies(), *current]))


def assignments(role):
    file(role)
    if role == "route":
        return grid.assignments("route")
    result = []
    # Pair each rank with one original stroke. Complementary masks exchange
    # early and late batches while the same rotation covers each local slot.
    for pose in range(4, 8):
        for turn in range(4):
            for half in range(2):
                for slot in range(4):
                    column = (slot-turn-pose) % 4
                    first = int(("0000", "0011", "0101", "0110")[column][turn])
                    use_choice = column and first ^ half ^ (pose % 2)
                    code = SELECTED[column-1] if use_choice else BASE[column]
                    result.append((pose, 8*turn+4*half+slot, code))
    return result


def declaration_for(role, pose, slot, code):
    result = grid.declaration_for(role, pose, slot, code)
    result["cell_id"] = f"confirm_{role}_{pose}_{slot:03d}"
    return result


def checked(cell):
    group, pose, slot = cell["role"], cell["pose"], cell["slot"]
    size = 8 if group == "route" else 32
    require(type(pose) is int and type(slot) is int and 4 <= pose < 8 and 0 <= slot < size,
            "Invalid repetition or slot")
    spec = assignments(group)[size*(pose-4)+slot]
    require(same(cell, declaration_for(group, *spec)), "Crossed confirmation input")
    return dict(prepared()[pose%4], pitch_degrees=80)


def declaration(role):
    d = design()
    base = grid.declaration("route" if role == "route" else "front_near")
    name, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=name, module=module, count=count))
    base["production_entrypoints"].extend(["sdk/discovery/creature_landing_repeat.py",
                                            "sdk/discovery/check_creature_landing_repeat.py"])
    base.update(study=STUDY, seed=SEED, campaign_id=Path(file(role)).stem, purpose=d["question"]+" Group "+role,
                decision=d, predecessor=d["antecedents"][0], tuck_role=role,
                coverage=["same four prepared poses", "original duration and switch rules",
                          "eight pilot batches" if role == "route" else "four rotated repetitions per pose"])
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role) and c["seed"] == SEED,
            "Unexpected confirmation role")
    template = "route" if role == "route" else "front_near"
    return grid.validates_capture(dict(c, study=grid.STUDY, seed=grid.SEED,
        tuck_role=template, campaign_id=Path(grid.file(template)).stem))


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Invalid landing repetition")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate landing schedule")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])


def initial_arrays(creatures, c):
    inputs = [reset(b, checked(d)) for b, d in zip(creatures, c["cells"], strict=True)]
    return tuple(np.asarray(items, np.float32) for items in zip(*inputs, strict=True))


class Cell(grid.Cell):
    expected_seed = SEED
    check_cell = staticmethod(checked)


class Batch(grid.Batch):
    Controller = Cell


def coverage_metrics(rows, route):
    role = "route" if route else "main"
    expected = assignments(role)
    require(len(rows) == len(expected) == (32 if route else 128), "Missing confirmation rows")
    for r, (p, s, k) in zip(rows, expected, strict=True):
        require(r["cell_id"] == f"confirm_{role}_{p}_{s:03d}" and r["seed"] == SEED
                and r["pitch_degrees"] == 80 and (r["pose"], r["slot"], r["code"]) == (p, s, k)
                and r["admissible"] is (not r["vetoes"]) and r["prefix"]["admissible"] is (not r["prefix"]["vetoes"])
                and ("landing" in r) == (k not in BASE), "Reordered or inconsistent repeat")
        grid.validate_action(r, k)
    brakes = [v for v in rows if v["code"] is None]
    variants = [v for v in rows if "landing" in v]
    hits = sum(r["target_contact"] for r in brakes)
    valid = sum(r["landing"]["delivered"] for r in variants)
    changes = sum(r["prefix"]["first_command_change"] is not None for r in rows)
    require(len(brakes) == (4 if route else 32) and len(variants) == (16 if route else 48)
            and all(v["first_command_change"] is None for v in brakes), "Changed brake or missing role")
    if route:
        require(changes == 28 and hits == 4 and valid == 16, "Incomplete repeat pilot")
    return dict(complete=True, route=route, worlds=len(rows), commands=len(rows)*264, steps=len(rows)*1320,
                active=len(rows)-len(brakes), brakes=len(brakes), brakes_on_target=hits, changed_active=changes,
                variants=len(variants), delivered=valid, physical_acceptance_authority=False, release_authority=False)


def assess(rows):
    coverage_metrics(rows, False)
    groups = {k: [] for k in SELECTED}
    controls = []
    for p in range(4, 8):
        panel = [v for v in rows if v["pose"] == p]
        brakes = [v for v in panel if v["code"] is None]
        original = [v for v in panel if v["code"] in BASE]
        require(len(panel) == 32 and len(brakes) == 8 and len(original) == 20, "Missing paired controls")
        early = max(v["prefix"]["minimum"] for v in brakes)
        long = max(v["minimum"] for v in brakes)
        last = max(v["initial_up"]+v["duration"]["final_floor"] for v in original)
        controls.append(dict(pose=p, early_brake=early, long_brake=long, last_control=last,
                             controls=[r["cell_id"] for r in original]))
        for k in SELECTED:
            arm = [r for r in panel if r["code"] == k]
            cases = [dict(grid.measure_case(r, p, early, long, last), repetition=r["slot"]//8, slot=r["slot"]%4,
                          half=(r["slot"]//4)%2, delivered=r["landing"]["delivered"]) for r in arm]
            require([v["repetition"] for v in cases] == list(range(4))
                    and sorted(v["slot"] for v in cases) == list(range(4))
                    and sum(v["half"] for v in cases) == 2, "Unbalanced selection")
            counts = {field: sum(v[field] for v in cases) for field in ("delivered", "admissible", "local", "finish")}
            groups[k].append(dict(pose=p, cases=cases, **counts, passed=counts["finish"] == 4))
    reports = []
    for code in SELECTED:
        poses = groups[code]
        counts = {k: sum(v[k] for v in poses) for k in ("delivered", "admissible", "local", "finish")}
        repeat = counts["finish"] == 16
        screened = code in SCREENED
        reports.append(dict(code=code, poses=poses, **counts, screened=screened, repeat=repeat, confirmed=screened and repeat))
    return dict(controls=controls, results=reports, repeats=[v["code"] for v in reports if v["repeat"]],
                confirmed=[v["code"] for v in reports if v["confirmed"]], starts=128, alternatives=48, unchanged=80,
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
