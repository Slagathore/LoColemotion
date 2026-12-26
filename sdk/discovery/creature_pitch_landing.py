"""Switch a prepared stroke to one measured, held leg target during ascent."""

import hashlib
import json
import math
from copy import copy
from itertools import product
from pathlib import Path

import numpy as np

from creature_batch import require
from creature_contact_reactions import POLICY
import creature_pitch_duration as previous
from creature_end_pitch import reset, EPS
import creature_tuck_motion as original
from creature_tuck_motion import admit, coverage, same
from creature_tuck_outcomes import LongHistory, f32
from creature_righting import profile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE/"creature_pitch_landing_design_v1.json"
PLAN_SHA = "37cc46f95b99e922dd8973a21d7e77a0126ab500017e5bae42f6cc59f89528e7"
STUDY = "pitch_landing_v1"
ROLES = ("route", "front_near", "front_side", "rear_near", "rear_side")
ROUTE = "creature_pitch_landing_route_v1.json"
REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review(landing=True)"
REVIEW_GLOB = "sdk2-pitch-landing-review-route-v1-verification-*"
SEED = 1062554
GATES = [*previous.GATES, ("pitch-landing", "test_creature_pitch_landing", 95)]
BASE = (None, 141, 135, 222)
PILOT = (1000, 1071, 1110, 1215)
LEVELS = (.04, .10, .16)
GRID = tuple(product(BASE[1:], LEVELS, (-.7, 0, .45, .9), (-.8, 0, .8), (0, .8)))


def premise(sample, support, margins, moment, friction):
    require(all(r["independent_agreement"] and r["decision"]["persistent"] == r["decision"]["progress"] == []
                for r in (sample, support, margins, moment, friction)), "Unverified duration result")
    rows = [r for r in sample["scored_rows"] if r["pose"] >= 4 and r["code"] is not None]
    require(len(sample["scored_rows"]) == 128 and sample["withheld"] == sample["technical_refusals"] == 0
            and len(rows) == friction["decision"]["steep"]["total"] == 48
            and sum(r["admissible"] for r in rows) == 12 and sum("joint" in r["vetoes"] for r in rows) == 36
            and all(r["duration"]["first_stance"] is None and r["duration"]["peak"] > r["duration"]["at_240"]
                    and r["duration"]["final_floor"] < r["duration"]["at_240"] for r in rows)
            and margins["decision"]["opposing"] == margins["decision"]["crossed"] == 52
            and margins["decision"]["clipped"] == 36, "Changed pitch trajectory basis")


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Changed pitch landing design")
    spec = json.loads(raw)
    records = []
    for item in spec["antecedents"]:
        data = (ROOT/item["path"]).read_bytes()
        require(len(data) == item["byte_length"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "Changed landing predecessor")
        records.append(json.loads(data))
    prior, closed, source, sample, support, margins, moment, friction, baseline = records
    keys = ("pitch_duration", "peak_support", "duration_margin", "upright_moment", "friction_reserve")
    require(prior["schema_version"] == "locolemotion_creature_comparison_component_v55"
            and closed["schema_version"] == "locolemotion_creature_comparison_component_v51"
            and [closed["closed_comparisons"][k] for k in keys] == spec["antecedents"][3:8]
            and source["schema_version"] == "locolemotion_creature_comparison_component_v50"
            and sample["design"] == spec["antecedents"][-1] and same(baseline, previous.design()),
            "Unreviewed prepared result")
    premise(sample, support, margins, moment, friction)
    require(spec["seed"] == SEED and spec["sequence"] == list(ROLES) and spec["cases"] == baseline["cases"]
            and spec["pose_order"] == [4, 5, 6, 7] and spec["pilot_codes"] == list(PILOT)
            and spec["control_codes"] == list(BASE) and spec["budget"]["per_world_commands"] == 264
            and spec["grid"]["codes"] == [1000, 1215]
            and tuple(product(*(spec["grid"][k] for k in
                        ("start", "switch_up", "near_hip", "far_hip", "near_knee")))) == GRID,
            "Changed pitch landing schedule")
    return spec


def file(role):
    require(role in ROLES, "Unknown pitch landing role")
    return f"creature_pitch_landing_{role}_v1.json"


def dependencies():
    files = [*previous.dependencies(), PLAN, *(HERE/file(k) for k in ROLES),
             *(ROOT/item["path"] for item in design()["antecedents"]),
             *(HERE/s for s in ("creature_pitch_landing.py", "check_creature_pitch_landing.py",
                                "test_creature_pitch_landing.py"))]
    return list(dict.fromkeys(files))


def assignments(role):
    file(role)
    if role == "route":
        return [(p, s, k) for p in range(4, 8) for s, k in enumerate(BASE+PILOT)]
    p = ROLES.index(role)+3
    slots = []
    j = 0
    for batch in range(64):
        for i in range(4):
            if batch % 7 == 0:
                code = BASE[(batch//7 + p + i) % 4]
            else:
                code = 1000 + (53*j + 41*(p-4)) % 216
                j += 1
            slots.append((p, len(slots), code))
    return slots


def program(code, limb):
    require(limb in (0, 3) and type(limb) is int and (code is None or type(code) is int),
            "Invalid landing input")
    if code in BASE:
        return code, None, None
    require(1000 <= code <= 1215, "Unknown landing code")
    opening, level, near, far, knee = GRID[code-1000]
    goal = []
    for i in range(4):
        prepared = (i//2 == limb//2)
        value = near if prepared else far
        hip = value if i < 2 else -value
        goal.extend([float(hip) if hip else 0., float(knee) if prepared else 0.])
    return opening, level, goal


def declaration_for(role, pose, slot, code):
    opening = program(code, original.prepared()[pose%4]["limb"])[0]
    v = original.declaration_for(role, pose%4, slot, opening)
    if code != opening:
        v["profile"]["id"] = f"land_{pose}_{code}"
    return dict(v, code=code, pose=pose, cell_id=f"landing_{role}_{pose}_{slot:03d}")


def checked(cell):
    role, p, s = cell["role"], cell["pose"], cell["slot"]
    pilot = role == "route"
    require(role in ROLES and type(p) is int and 4 <= p <= 7 and type(s) is int and 0 <= s < (8 if pilot else 256),
            "Invalid landing slot")
    item = assignments(role)[(p-4)*8 + s if pilot else s]
    require(same(cell, declaration_for(role, *item)), "Unbound landing case")
    return dict(original.prepared()[p%4], pitch_degrees=80)


def declaration(role):
    spec = design()
    base = previous.declaration("route" if role == "route" else "main")
    key, module, count = GATES[-1]
    base["safety_controls"].append(dict(name=key, module=module, count=count))
    base["production_entrypoints"].extend(["sdk/discovery/creature_pitch_landing.py",
                                            "sdk/discovery/check_creature_pitch_landing.py"])
    base.update(campaign_id=Path(file(role)).stem, purpose=spec["question"]+" Group "+role, study=STUDY,
                seed=SEED, decision=spec, predecessor=spec["antecedents"][0], tuck_role=role,
                coverage=["80 degree prepared pitch", "three unchanged strokes and unchanged brake",
                          "eight pilot batches" if role == "route" else "216 placements and ten control batches"],
                covered_code_path_risks=["measured latch, held commands and original overrides",
                                         "full original streams, controls and joint guards",
                                         "all 1320 steps with complete reaction and timing checks",
                                         "single precision word comparisons against same-input continuations"])
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4
            and c["batch_partition"] in ("single", "body_shape") and c["outer_steps"] == 264
            and same(c["tuck_reactions"], POLICY) and c["seed"] == SEED
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Changed landing capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])), "Changed landing declaration")


def expand(c):
    require(c["study"] == STUDY and "cells" not in c and "initial_lateral_velocities_m_s" not in c,
            "Duplicate prepared landing assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *item) for item in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])


def initial_arrays(creatures, c):
    inputs = [reset(b, checked(d)) for b, d in zip(creatures, c["cells"], strict=True)]
    return tuple(np.asarray(items, np.float32) for items in zip(*inputs, strict=True))


class Cell(previous.Cell):
    """Evaluate both programs on a shared observation and commit only the delivered one."""

    expected_seed = SEED
    check_cell = staticmethod(checked)

    def __init__(self, core, declaration, seed):
        super().__init__(core, declaration, seed)
        self.configure(declaration["code"], original.prepared()[declaration["pose"]%4]["limb"])

    def configure(self, code, limb):
        self.code, self.latch = code, None
        self.opening, self.level, goal = program(code, limb)
        self.hold = None if goal is None else profile(dict(self.candidate, pose_a=goal, pose_b=goal))

    def plan(self, observation):
        before = super().plan(observation)
        if self.hold is None:
            return before
        latch = self.latch
        if latch is None and before["resolution"]["observed_up_dot"] >= self.level:
            latch = self.step_index
        after = before
        if latch is not None:
            # The second read cannot move either clock or update previous velocities.
            actor = copy(self)
            actor.candidate = self.hold
            after = super(Cell, actor).plan(observation)
        reference = list(before["native_targets"])
        after["resolution"]["landing"] = dict(
            code=self.code, opening=self.opening, level=self.level, latch=latch, original=reference,
            changed=[i for i, (x, y) in enumerate(zip(reference, after["native_targets"], strict=True))
                     if f32(x) != f32(y)])
        return after

    def commit(self, record):
        next_latch = None
        if self.hold is not None:
            landing = record["resolution"]["landing"]
            next_latch = self.latch
            if next_latch is None and record["resolution"]["observed_up_dot"] >= self.level:
                next_latch = self.step_index
            require(landing["code"] == self.code and landing["latch"] == next_latch, "Changed landing commit")
        super().commit(record)
        self.latch = next_latch


class Batch(previous.Batch):
    Controller = Cell


class Record(LongHistory):
    """Keep the old prefix and the separately checked change in applied motor words."""

    def __init__(self, decl, i, family):
        super().__init__(decl, i, family)
        self.opening, self.level, _ = program(decl["code"], self.role["limb"])
        self.latch, self.changed, self.first_words = None, 0, None

    def command(self, cmd):
        t = self.controls
        super().command(cmd)
        res = cmd["resolution"]
        if self.level is None:
            require("landing" not in res, "Control switched")
            return
        if self.latch is None and res["observed_up_dot"] >= self.level:
            self.latch = t
        ref = res["landing"]["original"]
        require(len(ref) == 8 and all(math.isfinite(v) and abs(v) <= 3.5 for v in ref), "Invalid landing reference")
        old = [f32(v) for v in ref]
        diff = [i for i, value in enumerate(self.velocity) if value != old[i]]
        require(same(res["landing"], dict(code=self.decl["code"], opening=self.opening, level=self.level,
                latch=self.latch, original=ref, changed=diff)) and (self.latch is not None or not diff),
                "Unidentified landing command")
        if diff:
            self.changed += 1
            if self.first_words is None:
                self.first_words = dict(command=t, indices=diff, old=old, actual=self.velocity[:])

    def finish(self):
        r = super().finish()
        if self.level is not None:
            delivered = self.first_words is not None and self.first_words["command"] < 48
            r["landing"] = dict(opening=self.opening, level=self.level, latch=self.latch,
                                first=self.first_words, count=self.changed, delivered=delivered)
            if not delivered:
                r["vetoes"].append("late_or_missing_switch")
                r["admissible"] = False
        return r


def validate_action(r, k):
    previous.validate_row(r)
    if k not in BASE:
        v = r["landing"]
        opening, level, _ = program(k, 0)
        first, latch = v["first"], v["latch"]
        require(v["opening"] == opening and v["level"] == level
                and (latch is None or type(latch) is int and 0 <= latch < 264)
                and 0 <= v["count"] <= 264 and (first is None) == (v["count"] == 0)
                and (first is None or latch is not None and latch <= first["command"] <= 264-v["count"]
                     and len(first["old"]) == len(first["actual"]) == 8 and first["indices"]
                     and first["indices"] == [i for i in range(8) if first["old"][i] != first["actual"][i]])
                and v["delivered"] is (first is not None and first["command"] < 48)
                and v["delivered"] is ("late_or_missing_switch" not in r["vetoes"]), "Changed landing attribution")


def coverage_metrics(rows, route):
    require(len(rows) == (32 if route else 256), "Incomplete landing panel")
    expected = assignments("route" if route else ROLES[rows[0]["pose"]-3])
    for r, item in zip(rows, expected, strict=True):
        p, s, k = item
        role = "route" if route else ROLES[p-3]
        require(r["cell_id"] == f"landing_{role}_{p}_{s:03d}" and r["seed"] == SEED
                and r["pitch_degrees"] == 80 and (r["pose"], r["slot"], r["code"]) == item
                and r["admissible"] is (not r["vetoes"]) and r["prefix"]["admissible"] is (not r["prefix"]["vetoes"])
                and ("landing" in r) == (k not in BASE), "Changed landing measurement")
        validate_action(r, k)
    brakes = [r for r in rows if r["code"] is None]
    variants = [r for r in rows if "landing" in r]
    changes = sum(r["prefix"]["first_command_change"] is not None for r in rows)
    hits = sum(r["target_contact"] for r in brakes)
    valid = sum(r["landing"]["delivered"] for r in variants)
    require(len(brakes) == (4 if route else 10) and len(variants) == (16 if route else 216)
            and all(r["first_command_change"] is None for r in brakes), "Wrong control population")
    if route:
        require(changes == 28 and hits == 4 and valid == 16, "Incomplete landing pilot")
    return dict(complete=True, route=route, worlds=len(rows), commands=len(rows)*264, steps=len(rows)*1320,
                active=len(rows)-len(brakes), brakes=len(brakes), brakes_on_target=hits, changed_active=changes,
                variants=len(variants), delivered=valid, physical_acceptance_authority=False, release_authority=False)


def measure_case(r, p, early, long, last):
    a, b = r["prefix"]["minimum"], r["minimum"]
    floor = r["initial_up"] + r["duration"]["final_floor"]
    progress = floor - (r["initial_up"] + r["duration"]["at_240"])
    lead = floor-last
    safe = r["admissible"] and r["prefix"]["admissible"]
    local = safe and min(a, b, a-early, b-long) > EPS
    finish = local and min(progress, lead) > EPS
    return dict(
        cell_id=r["cell_id"], pose=p, admissible=safe, early=a, long=b, last=floor,
        early_lead=a-early, long_lead=b-long, control_lead=lead, progress=progress,
        margin=min(progress, lead), local=local, finish=finish)


def assess(panels):
    require(tuple(panels) == ROLES[1:], "Missing or crossed pitch panel")
    summaries, results = [], {k: [] for k in range(1000, 1216)}
    for p, (role, rows) in enumerate(panels.items(), 4):
        coverage_metrics(rows, False)
        require(rows[0]["pose"] == p, "Wrong landing pose")
        controls = [r for r in rows if r["code"] in BASE]
        brakes = [r for r in controls if r["code"] is None]
        early = max(r["prefix"]["minimum"] for r in brakes)
        long = max(r["minimum"] for r in brakes)
        last = max(r["initial_up"] + r["duration"]["final_floor"] for r in controls)
        summaries.append(dict(pose=p, role=role, early_brake=early, long_brake=long, last_control=last,
                              controls=[r["cell_id"] for r in controls]))
        for r in rows:
            if r["code"] in BASE:
                continue
            results[r["code"]].append(measure_case(r, p, early, long, last))
    ranking = []
    for k, measurements in results.items():
        require([m["pose"] for m in measurements] == list(range(4, 8)), "Unmatched landing code")
        counts = {name: sum(m[name] for m in measurements) for name in ("finish", "local", "admissible")}
        ranking.append(dict(code=k, cases=measurements, **counts, worst_margin=min(m["margin"] for m in measurements),
                            worst_last=min(m["last"] for m in measurements)))
    ranking.sort(key=lambda x: (-x["finish"], -x["local"], -x["admissible"],
                                -x["worst_margin"], -x["worst_last"], x["code"]))
    return dict(controls=summaries, ranking=ranking, screen_leads=[r["code"] for r in ranking if r["finish"] == 4],
                top_three=[r["code"] for r in ranking[:3]], starts=1024, alternatives=864, unchanged=160,
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
