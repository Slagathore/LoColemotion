"""Frozen pose programs for offline predictive sampling on exposed recovery bodies."""

import hashlib
import json
import math
from pathlib import Path
import random

from creature_batch import require
import creature_response_search as response
import creature_restoring_search as staged
import creature_restoring_selector as selector
import creature_righting as righting
import creature_righting_sequence as sequence

HERE = Path(__file__).resolve().parent
PLAN = HERE / "creature_control_points_v1.json"
BODIES = (0, 1, 3, 6)
ARMS = ("fixed", "teacher")
SIGNS = (1, -1)
ANCHORS = ("zero_velocity_brake", "side_timed", "response_unchanged", "inward", "incumbent")
SEED = 1061228
ACTIVE = 336
BRAKE = 24
STEPS = 480
NAMES = ("windup", "drive", "catch", "withdraw")
# Opposite and downhill bank hip and knee coordinates. Map each to the
# observed roll side, reflecting fore to hind. All values are normalized.
NOMINAL = (
    (0.84, 0.79, 0.02, 0.03, 92),
    (0.06, 0.03, 0.74, 0.76, 76),
    (0.05, 0.02, 0.87, 0.16, 70),
    (0.73, 0.04, 0.74, 0.03, 55),
)
SCALE = (0.18, 0.16, 0.18, 0.16, 8.0)
LIMITS = ((0.12, 0.12, 0.12, 0.12, 8),) * 4


def records():
    previous = selector.spec(False)
    standard = staged.spec(False)
    require(
        selector.RECIPE["source_body_indices"] == [0, 1, 2, 3, 4, 6, 8, 16]
        and standard["conditions"] == previous["conditions"]
        and len(standard["conditions"]) == 1,
        "Exposed recovery strata changed",
    )
    for b in (*BODIES, 2):
        idx = selector.RECIPE["source_body_indices"].index(b)
        require(previous["descriptors"][idx] == standard["descriptors"][b], "Crossed recovery geometry")
    return standard, previous


def basis(body, exposed):
    require(type(body) is int and body in (*BODIES, 2), "Only exposed pilot bodies")
    source, old = exposed
    restored = next(
        i
        for i in source["profiles_by_body"][body]
        if i >= 3 and source["profiles"][i]["response_search"]["withdrawal"] == "restore_position"
    )
    fixed = [old["profiles"][k] for k in (0, 1, 2, 4)] + [source["profiles"][restored]]
    require(
        [x["id"] for x in fixed[:3]] == list(ANCHORS[:3])
        and fixed[3]["response_search"] == selector.TREATMENT,
        "Recovery anchors",
    )
    return (
        source["descriptors"][body],
        source["conditions"][0]["motor_effectiveness"],
        dict(zip(ANCHORS, fixed, strict=True)),
    )


def projected(knots):
    require(type(knots) in (tuple, list) and len(knots) == 4, "Expected four recovery knots")
    out = []
    for row, base in zip(knots, NOMINAL, strict=True):
        require(
            type(row) in (tuple, list)
            and len(row) == 5
            and type(row[-1]) is int
            and abs(row[-1] - base[-1]) <= 8
            and all(
                type(x) in (int, float)
                and math.isfinite(x)
                and -0.9 <= x <= 0.9
                and abs(x - x0) <= 0.120000000001
                for x, x0 in zip(row[:4], base[:4], strict=True)
            ),
            "Bad control point or duration",
        )
        out.append(tuple(row))
    return tuple(out)


def draw(body, cycle):
    require(
        type(body) is int and body in (*BODIES, 2) and type(cycle) is int and cycle in (0, 1),
        "Unregistered draw",
    )
    rng = random.Random(SEED + 100 * body + cycle)
    return tuple(tuple(rng.gauss(0.0, s) for s in SCALE) for _ in NAMES)


def neighborhood(body, cycle, center):
    center = projected(center)
    noise = draw(body, cycle)
    values = [center]
    for direction in (-1, 1):
        points = []
        for q, n, base, ranges in zip(center, noise, NOMINAL, LIMITS, strict=True):
            pose = []
            for x, u, x0, spread in zip(q[:4], n[:4], base[:4], ranges[:4], strict=True):
                lo, hi = max(-0.9, x0 - spread), min(0.9, x0 + spread)
                pose.append(round(max(lo, min(hi, x + direction * u)), 9))
            hold = max(base[-1] - 8, min(base[-1] + 8, round(q[-1] + direction * n[-1])))
            points.append(tuple(pose + [hold]))
        values.append(projected(points))
    require(len(set(values)) == 3, "Aliased pose perturbations")
    return values


def program(knots, sign):
    require(type(sign) is int and sign in SIGNS, "Recovery sign")
    phases = []
    for name, k in zip(NAMES, projected(knots), strict=True):
        front = list(k[:4]) if sign == 1 else list(k[2:4] + k[:2])
        phases.append(
            dict(
                id=name,
                pose=front + [-v for v in front],
                limb_delay_steps=[0] * 4,
                minimum_hold_steps=k[4] - 1,
                maximum_hold_steps=k[4],
                advance_when="pose",
                threshold=0.03,
            )
        )
    phases.append(
        dict(
            id="neutral",
            pose=[0.0] * 8,
            limb_delay_steps=[0] * 4,
            minimum_hold_steps=239,
            maximum_hold_steps=240,
            advance_when="pose",
            threshold=0.03,
        )
    )
    return righting.profile(
        dict(
            id="point_search",
            mode=sequence.MODE,
            phases=phases,
            axis_body=[-float(sign), 0.0, 0.0],
            minimum_progress_rate_rad_s=0.0,
            position_gain_s_inv=8.0,
            maximum_speed_rad_s=3.5,
            maximum_slew_rad_s_per_step=0.2,
            response_search=dict(staged.DEFAULT, withdrawal="restore_position"),
        )
    )


def signed(row):
    require(type(row["sign"]) is int and row["sign"] in SIGNS, "Invalid start")
    require(
        type(row["steps"]) is int
        and row["steps"] == STEPS * 5
        and row["decisions"] == STEPS
        and all(
            type(row[k]) is int and 0 <= row[k] <= row["steps"]
            for k in ("crossings", "terminal", "longest", "nonconvergence")
        )
        and row["terminal"] <= row["longest"]
        and row["nonconvergence"] <= STEPS,
        "Incomplete episode",
    )
    require(
        all(
            type(row[k]) in (float, int) and math.isfinite(row[k]) for k in ("peak", "finish", "positive_j")
        )
        and 0 <= row["finish"] <= row["peak"] <= 180
        and row["positive_j"] >= 0,
        "Invalid physical score",
    )
    require(
        row["eligible"] is (row["crossings"] == 0 and row["terminal"] >= 300), "Terminal grade mismatch"
    )
    return row["nonconvergence"] == 0 and row["crossings"] == 0


def admissible(pair):
    require(
        len(pair) == 2
        and tuple(x["sign"] for x in pair) == SIGNS
        and len({x["body"] for x in pair}) == 1
        and pair[0]["program"] == pair[1]["program"],
        "Needs both signs of one program",
    )
    # Validate both even if the first is unsafe.
    return all([signed(x) for x in pair])


def preference(pair):
    require(admissible(pair), "Unsafe rank request")
    return (
        sum(int(r["eligible"]) for r in pair),
        min(r["terminal"] for r in pair),
        min(r["peak"] for r in pair),
        min(r["finish"] for r in pair),
        -math.fsum(r["positive_j"] for r in pair),
    )


def choose(groups):
    require(
        len(groups) in (3, 6) and len({r["body"] for g in groups for r in g}) == 1, "Crossed pilot cohorts"
    )
    pool = {}
    for i, pair in enumerate(groups):
        safe = admissible(pair)
        k = pair[0]["program"]
        if k in pool:
            if not safe:
                pool[k] = None
        else:
            pool[k] = i if safe else None
    eligible = [n for n in pool.values() if n is not None]
    return max(eligible, key=lambda i: preference(groups[i]), default=None)


def pivot(arm, base, pairs):
    require(arm in ARMS and len(base) == len(pairs) == 3, "Missing first wave")
    i = choose(pairs)
    recenter = i if arm == "teacher" and i is not None else 0
    return dict(eligible_choice=i, center=recenter, moved=recenter != 0), projected(base[recenter])


def compare(a, b, controls):
    require(set(controls) == set(ANCHORS), "Missing comparator")
    require(all(len(pair) == 2 for pair in controls.values()), "Unpaired anchor")
    for pair in controls.values():
        admissible(pair)
    if a is None:
        return dict(
            selected=False,
            terminal_pair=False,
            rotation_lead=False,
            regression=False,
            beats_other=False,
            advantage=False,
        )
    require(admissible(a), "Unclean selection")
    if b is not None:
        require(admissible(b), "Unclean opposite")
    all_refs = list(controls.values())
    refs = all_refs + ([b] if b is not None else [])

    def lead(pair):
        return all(r["peak"] - ctrl[i]["peak"] >= 5.0 for ctrl in all_refs for i, r in enumerate(pair))

    def drops(pair):
        return any(ctrl[i]["eligible"] and not r["eligible"] for ctrl in refs for i, r in enumerate(pair))

    terminal = all(r["eligible"] for r in a)
    improves = b is not None and all(x["peak"] - y["peak"] >= 5.0 for x, y in zip(a, b, strict=True))
    loss = drops(a) or (b is not None and lead(b) and not lead(a))
    versus = [[x["peak"] - ref[k]["peak"] for k, x in enumerate(a)] for ref in refs]
    return dict(
        selected=True,
        peak_deltas=versus,
        terminal_pair=terminal,
        rotation_lead=lead(a),
        regression=loss,
        beats_other=improves,
        advantage=improves and lead(a) and not loss,
    )


def after(active, stage):
    require(stage in ("brake", "stand"), "Unknown handoff")
    return righting.profile(
        dict(
            id="points_" + stage,
            mode="zero_velocity_brake" if stage == "brake" else "rock",
            pose_a=[0.0] * 8,
            pose_b=[0.0] * 8,
            half_period_steps=120,
            position_gain_s_inv=active["position_gain_s_inv"],
            maximum_speed_rad_s=active["maximum_speed_rad_s"],
            maximum_slew_rad_s_per_step=active["maximum_slew_rad_s_per_step"],
        )
    )


def content_digest(value):
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def role(body, label, sign, base, *, cycle=None, index=None, knots=None, start="inverted", steps=STEPS):
    require(
        type(sign) is int and sign in SIGNS and start in ("inverted", "upright", "upper"),
        "Unexpected direction or pose",
    )
    desc, power, controls = basis(body, base)
    sampled = label in ARMS
    if sampled:
        require(
            type(cycle) is int and cycle in (0, 1) and type(index) is int and 0 <= index < 3,
            "Unexpected sample",
        )
        value = program(knots, sign)
        tag = f"{label}_{cycle}_{index}"
        ident = content_digest(projected(knots))
    else:
        require(
            label in ANCHORS and knots is cycle is index is None and start == "inverted",
            "Unrecognized reference",
        )
        value = controls[label]
        tag = label
        ident = content_digest(value)
    require(
        type(steps) is int and steps in (18, STEPS) and (steps == STEPS or body == 2),
        "Horizon outside scope",
    )
    side = "p" if sign > 0 else "n"
    cell = f"points_{body}_{tag}_{side}_{start}"
    declaration = dict(cell_id=cell, descriptor=desc, profile=value, motor_effectiveness=power)
    return dict(
        body=body,
        sign=sign,
        label=label,
        start=start,
        program=ident,
        cycle=cycle,
        index=index,
        points=[list(v) for v in projected(knots)] if sampled else None,
        declaration=declaration,
        decisions=steps,
    )


def initial(creature, spec):
    start = spec["start"]
    angles = [0.0] * 8
    roll = 0.0 if start == "upright" else spec["sign"] * (math.pi - 0.05)
    if start.startswith(("leverage_", "reversal_")):
        # Active trials reuse the coupled geometry, never a stored simulator state.
        mode = spec["timing"]
        active = start.startswith("reversal_")
        prefix, owner = ("reversal_", "rev_") if active else ("leverage_", "lever_")
        allowed = ("neutral", "front", "rear", "both", "coupled_front", "coupled_rear")
        if active:
            allowed += ("reverse_front", "reverse_rear")
        require(mode in allowed and start == prefix + mode and spec["declaration"]["cell_id"].startswith(owner)
                and spec["decisions"] == STEPS and type(spec["sign"]) is int and spec["sign"] in SIGNS,
                "Unbound leverage placement")
        if active:
            mode = mode.replace("reverse_", "coupled_")
        if mode == "coupled_front":
            angles = [1.54, .72] * 2 + [-1.2, 0.] * 2
        elif mode == "coupled_rear":
            angles = [1.2, 0.] * 2 + [-1.54, -.72] * 2
        else:
            if mode in ("front", "both"):
                angles[:4] = [1.44, .90] * 2
            if mode in ("rear", "both"):
                angles[4:] = [-1.44, -.90] * 2
    if start.startswith("braced_"):
        # This branch sets the initial placement once. All active commands remain unchanged.
        mode = spec["timing"]
        require(mode in ("neutral", "front", "rear", "both") and start == "braced_" + mode
                and spec["declaration"]["cell_id"].startswith("brace_") and spec["decisions"] == STEPS
                and type(spec["sign"]) is int and spec["sign"] in SIGNS, "Unbound braced placement")
        if mode in ("front", "both"):
            angles[:4] = [1.44, .90] * 2
        if mode in ("rear", "both"):
            angles[4:] = [-1.44, -.90] * 2
    if start == "upper":
        angles[0] = (
            creature["compiled"]["morphology"]["morphology_spec"]["joints"][0]["upper_limit_rad"] * 0.98
        )
    h = 0.005 - righting.ground_clearance(creature, roll, angles)
    return [0.0, 0.0, h, math.cos(roll * 0.5), math.sin(roll * 0.5), 0.0, 0.0, *angles]


class Policy:
    """The end skills inherit clock and actual prior targets, never a new physical state."""

    def __init__(self, core, spec):
        self.spec = spec
        self.declaration = spec["declaration"]
        self.sampled = spec["label"] in ARMS
        self.core = core
        self.controller = response.SearchController(core, self.declaration, seed=SEED)
        self.creature = self.controller.creature
        self.tick = 0

    def step(self, observation, native):
        require(
            self.tick == self.controller.step_index and self.tick < self.spec["decisions"],
            "Policy clock exceeded",
        )
        skill = "active"
        if self.sampled and self.tick >= ACTIVE:
            skill = "brake" if self.tick < ACTIVE + BRAKE else "stand"
            if self.tick in (ACTIVE, ACTIVE + BRAKE):
                old = self.controller
                new = after(self.declaration["profile"], skill)
                fresh = righting.RightingController(
                    self.core, dict(self.declaration, profile=new), seed=SEED
                )
                require(
                    fresh.creature == self.creature and fresh.cell_id == old.cell_id, "Handoff changed body"
                )
                fresh.previous = old.previous[:]
                fresh.step_index = old.step_index
                old.close()
                self.controller = fresh
        command = self.controller.step(response.observe(self.controller, observation, native))
        self.tick += 1
        return dict(skill=skill, command=command)

    def close(self):
        self.controller.close()


def schedule(exposed, route, run):
    """Interleave simulation and selection. The reader calls the same schedule with no simulator."""
    plans = {}
    reports = []
    for b in (2,) if route else BODIES:

        def request(*args, **kw):
            s = role(b, *args, **kw)
            z = run(s)
            require(
                z["body"] == b
                and z["program"] == s["program"]
                and z["sign"] == s["sign"]
                and z["label"] == s["label"]
                and z["cell"] == s["declaration"]["cell_id"]
                and z["decisions"] == s["decisions"],
                "Crossed evidence for control point",
            )
            reports.append(z)
            return z

        for i, a in enumerate(ANCHORS):
            for sign in (SIGNS[i % 2],) if route else SIGNS:
                request(a, sign, exposed, steps=18 if route else STEPS)
        if route:
            request("fixed", 1, exposed, cycle=0, index=0, knots=NOMINAL, start="upright", steps=18)
            request(
                "fixed",
                -1,
                exposed,
                cycle=0,
                index=1,
                knots=neighborhood(b, 0, NOMINAL)[1],
                start="upper",
                steps=18,
            )
        order = ARMS if b in BODIES[::2] else ARMS[::-1]
        for label in ("teacher",) if route else order:
            base = neighborhood(b, 0, NOMINAL)
            pairs = []
            for cycle in (0, 1):
                if cycle == 1:
                    info, center = pivot(label, base, pairs)
                    plans[f"{b}_{label}"] = info
                    wave = neighborhood(b, 1, center)
                else:
                    wave = base
                for i, knots in enumerate(wave):
                    pairs.append(
                        [request(label, s, exposed, cycle=cycle, index=i, knots=knots) for s in SIGNS]
                    )
            plans[f"{b}_{label}"]["winner"] = choose(pairs)
    require(
        len(reports) == len({r["cell"] for r in reports}) == (19 if route else 136)
        and sum(q["decisions"] for q in reports) == (5886 if route else 65280),
        "Teacher population",
    )
    return dict(reports=reports, plans=plans)


def outcome(report, matched):
    rows = report["reports"]
    require(
        len(rows) == 136 and type(matched) is bool and len({x["cell"] for x in rows}) == 136,
        "Incomplete bank",
    )
    groups = {}
    for b in BODIES:

        def pair(key):
            a = [z for z in rows if z["body"] == b and z["label"] == key]
            if key in ARMS:
                require(len(a) == 12, "Control point trial count")
                win = report["plans"][f"{b}_{key}"]["winner"]
                require(win == choose([a[i : i + 2] for i in range(0, 12, 2)]), "Wrong selected program")
                return None if win is None else a[2 * win : 2 * win + 2]
            require(len(a) == 2, "Reference trial count")
            return a

        controls = {k: pair(k) for k in ANCHORS}
        a, c = pair("teacher"), pair("fixed")
        groups[str(b)] = dict(
            teacher=compare(a, c, controls),
            fixed=compare(c, a, controls),
            winners={k: [r["cell"] for r in v] if v else [] for k, v in (("teacher", a), ("fixed", c))},
        )
    wins = sum(v["teacher"]["advantage"] for v in groups.values())
    losses = sum(v["fixed"]["advantage"] for v in groups.values())
    complete = all(v[a]["selected"] for v in groups.values() for a in ARMS)
    regressed = any(v["teacher"]["regression"] for v in groups.values())
    leads = {
        k: [b for b, v in groups.items() if v[k]["terminal_pair"] or v[k]["rotation_lead"]] for k in ARMS
    }
    return dict(
        bodies=groups,
        teacher_wins=wins,
        fixed_wins=losses,
        teacher_regression=regressed,
        complete_safe_comparison=complete,
        repeat_agreement=matched,
        leads=leads,
        teacher_priority=complete and matched and wins >= 2 and losses == 0 and not regressed,
        recovery_demonstrated=False,
        training_authority=False,
        release_authority=False,
    )
