"""Frozen CPU duration and walking trials. Only public, exposed development inputs."""

from dataclasses import dataclass
import math

from creature_batch import require
from creature_point_permit import identity
from run_creature_host_caps import ROOT, D, load, sha
import creature_rear_arrival as walking
import creature_seek_window as standing
import creature_prepared_turn as prepared
import creature_seek_stopping as braking

REPLAY_CONTROLS = ("replay-roles", "test_creature_replay_roles", 13)
CORE_CONTROLS = ("cpu-protocol", "test_creature_cpu_trials", 31)
SEEK_CONTROLS = ("cpu-seek", "test_creature_cpu_seek_duration", 25)
ARRIVAL_CONTROLS = ("cpu-arrival", "test_creature_cpu_arrival", 34)


@dataclass(frozen=True)
class Trial:
    code: str
    DESIGN_SHA: str
    seed: int
    counts: tuple
    steps: tuple
    bodies: tuple
    controls: tuple

    @property
    def __name__(self):
        return "creature_cpu_" + self.code

    @property
    def selector(self):
        return "cpu_" + self.code

    @property
    def version(self):
        return "v1" if self.code in ("prepared_release", "stopping", "fold", "side", "impact", "landing") else "v2"

    @property
    def DESIGN(self):
        return D / (self.__name__ + "_design_" + self.version + ".json")

    @property
    def PLAN(self):
        return D / (self.__name__ + "_" + self.version + ".json")

    def name(self, route):
        require(type(route) is bool, "Unbound CPU role")
        return "sdk2-" + self.selector.replace("_", "-") + ("-route-" if route else "-") + self.version

    def total(self, route):
        require(type(route) is bool, "Unknown CPU comparison")
        count, horizon = self.counts[not route], self.steps[not route]
        return count, count * horizon, count * horizon * 5

    def design(self):
        require(sha(self.DESIGN) == self.DESIGN_SHA, "Changed prospective trial")
        v = load(self.DESIGN)
        if self in (SIDE, IMPACT, LANDING):
            for item in v["antecedents"]:
                path = ROOT / item["path"]
                require(path.stat().st_size == item["byte_length"] and sha(path) == item["sha256"],
                        "Side trial evidence changed")
        require(v["seed"] == self.seed and v["route_steps"] == self.steps[0]
                and v["main_steps" if self is SEEK else "outer_steps"] == self.steps[1]
                and v["world_build_count"] == v["solver_steps"] == 0
                and not v["training_data_authority"] and not v["release_authority"]
                and not v["challenge_execution_authority"] and not v["physical_acceptance_authority"],
                "Changed development boundary")
        return v

    def schedule(self, route):
        n, decisions, _ = self.total(route)
        self.design()
        if self is LANDING:
            from creature_cpu_landing import roles
            rows = roles(self, route)
        else:
            from creature_cpu_impact import roles as impacts
            rows = list({IMPACT: lambda role: impacts(self, role), SEEK: seek, ARRIVAL: arrival, TURN: prepared_rows,
                         STOP: stopping_rows, FOLD: fold_rows, SIDE: side_rows}[self](route))
        if self in (TURN, STOP, FOLD, SIDE, IMPACT, LANDING):
            require(identity(rows) == self.design()["assignments"]["route" if route else "main"],
                    "CPU assignment drift")
        require(len(rows) == n == len({s["declaration"]["cell_id"] for s in rows})
                and sum(v["decisions"] for v in rows) == decisions
                and all(s["trial"] == self.code and s["body"] in self.bodies for s in rows),
                "Incomplete CPU comparison")
        return rows

    def execute(self, route, run):
        return dict(reports=[run(s) for s in self.schedule(route)], design_sha256=self.DESIGN_SHA, route=route)

    def validate_report(self, specs, rows):
        for spec, row in zip(specs, rows, strict=True):
            require(row["cell"] == spec["declaration"]["cell_id"] and row["decisions"] == spec["decisions"]
                    and row["steps"] == 5 * row["decisions"] and row["input_sha256"] == identity(spec)
                    and len(row["controls_sha256"]) == len(row["solves_sha256"]) == 64,
                    "Incomplete CPU episode")


SEEK = Trial("seek_duration", "db14c1081a16cc901d678747c132bc9a701739245ea3875aa25bfbb79de572d9", 1061413, (12, 60), (106, 1440), (0, 1, 2), SEEK_CONTROLS)
ARRIVAL = Trial("arrival", "d8d7f5f929cbbff3d6816a256b20942e494441b0686f3f269f094b1585276024", 1061271, (14, 84), (108, 288), (2, 4, 19), ARRIVAL_CONTROLS)
TURN = Trial("prepared_release", "94d5338201d84a5179bfcd66568fc0d1841a3c64f5d5d20474ef4e393e785a49", 1061531,
             (10, 48), (74, 1440), (0, 1, 2), ("cpu-prepared", "test_creature_cpu_prepared_release", 20))
STOP = Trial("stopping", "6ed8c40d1050b0785899bbb1ef46979ad622263d976aeb886403eea541baf875", 1061723, (16, 72), (106, 1440),
             (0, 1, 2), ("cpu-stopping", "test_creature_cpu_stopping", 27))
FOLD = Trial("fold", "3524912871c2fc93b2cddaae9d777150decfdb912c7e830d95ab4c12aac1d335", 1061921, (14, 60), (74, 1440),
             (0, 1, 2), ("cpu-fold", "test_creature_cpu_fold", 28))
SIDE = Trial("side", "b4d15d6662935d815fe85b24500ec17aeedbe9ecede6d6c065715ee199a0861d", 1062331, (16, 48), (74, 1440),
             (0, 1, 2), ("cpu-side", "test_creature_cpu_side", 30))
IMPACT = Trial("impact", "38e396aaf25a745ff5e9170d2d1e22c02c19a0767bd7ff1d622b6a3aa94ce109", 1062511,
               (16, 128), (24, 48), (19, 0, 1, 2, 4, 12, 21, 23),
               ("cpu-impact", "test_creature_cpu_impact", 36))
LANDING = Trial("landing", "ae465086172625a237d99794d396e03535f0923cace23492853c167175087078", 1062571,
                (16, 56), (264, 264), (19, 1), ("cpu-landing", "test_creature_cpu_landing", 77))
TRIALS = (SEEK, ARRIVAL, TURN, STOP, FOLD, SIDE, IMPACT, LANDING)
ATTEMPTS = {v.name(role): v for v in TRIALS for role in (True, False)}


def stopping_rows(route):
    inputs = [standing.declaration(name)["righting_spec"] for name in standing.ROLES[1:]]
    require(inputs[0] == inputs[1] and len(inputs[0]["profiles"]) == 5, "Changed stopping references")
    template = inputs[0]
    arms = template["profiles"] + [dict(template["profiles"][4], id=braking.ID)]
    require([a["id"] for a in arms] == STOP.design()["profile_ids"]
            and arms[4]["half_period_steps"] == braking.END, "Unknown stopping arm")
    cases = [(0, 1, True), (0, -1, False)] if route else [
        (b, s, inward) for inward in (True, False) for b in STOP.bodies for s in (1, -1)
    ]
    for b, sign, inward in cases:
        for k in range(8 if route else 6):
            index = k if k < 6 else k - 2
            key = f"cpu_stop_{b}_{int(inward)}_{int(sign < 0)}_{k}"
            decl = dict(cell_id=key, descriptor=template["descriptors"][b],
                        profile=arms[index], motor_effectiveness=[1]*8)
            yield dict(trial=STOP.code, index=index, sign=sign, body=b, arm=arms[index]["id"],
                       inward=inward, repeat=k >= 6, declaration=decl, decisions=STOP.steps[not route])


def seek(route):
    policy = SEEK.design()
    tab = [standing.declaration(name)["righting_spec"] for name in standing.ROLES[1:]]
    require(tab[0] == tab[1] and tab[0]["conditions"] == [dict(id="nominal", motor_effectiveness=[1] * 8)]
            and [p["id"] for p in tab[0]["profiles"]] == policy["profile_ids"],
            "Different duration template")
    data = tab[0]
    groups = [(0, 1, True), (0, -1, False)] if route else [
        (b, side, inward) for inward in (True, False) for b in SEEK.bodies for side in (1, -1)
    ]
    for body, sign, toward in groups:
        for k in range(6 if route else 5):
            slot = min(k, 4)
            key = f"cpu_seek_{body}_{int(toward)}_{int(sign == -1)}_{k}"
            decl = dict(cell_id=key, descriptor=data["descriptors"][body],
                        profile=data["profiles"][slot], motor_effectiveness=[1] * 8)
            yield dict(trial=SEEK.code, body=body, arm=policy["profile_ids"][slot], index=slot,
                       sign=sign, inward=toward, repeat=k == 5, declaration=decl,
                       decisions=SEEK.steps[not route])


def prepared_rows(route):
    template = prepared.population(False)
    ids = TURN.design()["profiles"]
    require([p["id"] for p in template["profiles"]] == ids == list(prepared.NAMES), "Changed prepared controls")
    cases = [(1, 1, False), (1, -1, True)] if route else [
        (b, s, toward) for toward in (True, False) for b in TURN.bodies for s in (1, -1)
    ]
    for b, side, toward in cases:
        for label in range(5 if route else 4):
            arm = min(label, 3)
            name = f"cpu_prepared_{b}_{int(toward)}_{int(side < 0)}_{label}"
            desc = dict(cell_id=name, profile=template["profiles"][arm], descriptor=template["descriptors"][b],
                        motor_effectiveness=[1]*8)
            yield dict(trial=TURN.code, body=b, index=arm, arm=ids[arm], inward=toward, sign=side,
                       declaration=desc, decisions=TURN.steps[not route], repeat=label == 4)


def fold_rows(route):
    template = prepared.population(False)
    profile = template["profiles"][3]
    require(profile["id"] == FOLD.design()["profile"] == "brief_brake_then_spread",
            "Unknown placement controller")
    cases = [(1, 1, False), (1, -1, True)] if route else [
        (b, s, inward) for inward in (True, False) for b in FOLD.bodies for s in (1, -1)
    ]
    for body, side, inward in cases:
        for ordinal, slot in enumerate([0, 1, 2, 3, 4] + ([1, 4] if route else [])):
            name = f"cpu_fold_{body}_{int(inward)}_{int(side < 0)}_{ordinal}"
            decl = dict(cell_id=name, profile=profile, descriptor=template["descriptors"][body],
                        motor_effectiveness=[1]*8)
            yield dict(trial=FOLD.code, body=body, index=3, arm=profile["id"], inward=inward, sign=side,
                       declaration=decl, decisions=FOLD.steps[not route], placement=slot, repeat=ordinal > 4)


def fold_angles(side, placement):
    require(type(side) is int and side in (1, -1) and type(placement) is int and 0 <= placement < 5,
            "Unknown initial fold")
    _, hip, knee = FOLD.design()["placements"][placement]
    return placed_angles(side, hip, knee)


def placed_angles(side, hip, knee):
    hip, knee = float(hip), float(knee)
    fore = [hip, knee, 0., 0.] if side < 0 else [0., 0., hip, knee]
    return fore + [-x if x else 0. for x in fore]


def side_rows(route):
    # Replicate the original angle before testing the side-lying panel.
    template, plan = prepared.population(False), SIDE.design()
    controller = template["profiles"][3]
    require(controller["id"] == plan["profile"] == "brief_brake_then_spread"
            and plan["rolls_rad"] == [1.45, math.pi/2]
            and plan["placements"] == [["prepared", 1.44, 0], ["long_bent", 1.44, .36]],
            "Changed side-lying comparison")
    cases = [(1, 1, False), (1, -1, True)] if route else [
        (b, s, inward) for b in SIDE.bodies for s in (1, -1) for inward in (True, False)
    ]
    for tilt in range(2):
        for body, side, inward in cases:
            for index in range(4 if route else 2):
                key = f"cpu_side_{tilt}_{body}_{int(side < 0)}_{int(inward)}_{index}"
                decl = dict(cell_id=key, profile=controller, descriptor=template["descriptors"][body],
                            motor_effectiveness=[1]*8)
                yield dict(trial=SIDE.code, tilt=tilt, body=body, index=3, arm=controller["id"],
                           inward=inward, sign=side, declaration=decl, decisions=SIDE.steps[not route],
                           placement=index % 2, repeat=index >= 2)


def side_initial(c, spec):
    side, tilt, slot = spec["sign"], spec["tilt"], spec["placement"]
    require(type(tilt) is type(slot) is type(side) is int and side in (-1, 1)
            and tilt in (0, 1) and slot in (0, 1) and type(spec["inward"]) is bool,
            "Unknown tilt, rate or placement")
    angle = side * (1.45, math.pi/2)[tilt]
    _, hip, knee = SIDE.design()["placements"][slot]
    pose = placed_angles(side, hip, knee)
    height = .005 - prepared.righting.ground_clearance(c, angle, pose)
    spin = side * (-.25 if spec["inward"] else .25)
    return ([0., 0., height, math.cos(angle/2), math.sin(angle/2), 0., 0.] + pose,
            [0., 0., 0., spin] + [0.]*10)


def arrival(route):
    profiles = ARRIVAL.design()["profiles"]
    cases, speeds, names = walking.panel(False)
    pos = [(role, lateral) for role in (0, 2, 1, 3, 4, 5, 6) for lateral in (0, 1)]
    indices = list(range(len(cases)))
    if route:
        indices = [next(i for i, m in enumerate(names)
                        if (m["body"], m["condition"], m["arm"], m["start"]) == (2, 1, profiles[k], side))
                   for k, side in pos]
    for i in indices:
        v = names[i]
        arm = profiles.index(v["arm"])
        side = v["start"]
        require(cases[i]["cell_id"] == v["cell_id"] and speeds[i] == (-.0045, .0045)[side],
                "Unrecognized gait start")
        yield dict(trial=ARRIVAL.code, body=v["body"], arm=v["arm"], index=arm, condition=v["condition"],
                   start=side, velocity=speeds[i], repeat=arm in (1, 4),
                   declaration=dict(cases[i], cell_id="cpu_" + v["cell_id"]),
                   decisions=ARRIVAL.steps[not route])


def initial(c, spec):
    if spec["trial"] == LANDING.code:
        from creature_cpu_landing import initial as reset_landing
        return reset_landing(c, spec)
    if spec["trial"] == "impact":
        from creature_cpu_impact import reset
        return reset(c, spec)
    if spec["trial"] == SIDE.code:
        return side_initial(c, spec)
    if spec["trial"] == ARRIVAL.code:
        return c["spec"]["initial_qpos"][:], [0., spec["velocity"]] + [0.] * 12
    if spec["trial"] in (TURN.code, FOLD.code):
        angle = spec["sign"] * 1.45
        pose, rate = prepared.parameters("prepared_inward" if spec["inward"] else "prepared_outward", angle)
        if spec["trial"] == FOLD.code:
            pose = fold_angles(spec["sign"], spec["placement"])
        initial = .005 - prepared.righting.ground_clearance(c, angle, pose)
        position = [0., 0., initial, math.cos(angle/2), math.sin(angle/2), 0., 0.] + pose
        return position, [0., 0., 0., rate] + [0.]*10
    require(spec["trial"] in (SEEK.code, STOP.code), "Unrecognized CPU reset")
    roll = spec["sign"] * 1.45
    spin = math.copysign(.25, -roll if spec["inward"] else roll)
    height = .005 - standing.righting.ground_clearance(c, roll)
    q = [0., 0., height, math.cos(roll / 2), math.sin(roll / 2), 0., 0.] + [0.] * 8
    return q, [0., 0., 0., spin] + [0.] * 10


def controller(trial, core, spec):
    require(trial in TRIALS and spec["trial"] == trial.code, "Crossed CPU program")
    if trial is LANDING:
        from creature_cpu_landing import Cell
        return Cell(core, spec["declaration"], trial.seed)
    if trial is IMPACT:
        from creature_cpu_impact import Cell
        return Cell(core, spec, trial.seed)
    kind = {SEEK: standing.Cell, ARRIVAL: walking.Cell, TURN: prepared.Cell, STOP: braking.Cell, FOLD: prepared.Cell,
            SIDE: prepared.Cell}[trial]
    return kind(core, spec["declaration"], seed=trial.seed)


def controls(trial, inherited):
    from creature_native import gates as native_gates
    if trial is LANDING:
        from creature_cpu_landing import controls as transfer_controls
        return transfer_controls(controls(IMPACT, inherited), trial)
    if trial is IMPACT:
        # Retain both the complete ordinary model and prepared impact predecessor checks.
        checks = controls(SIDE, inherited)
        known = {row[1]: row for row in checks}
        for row in [*controls(ARRIVAL, inherited), trial.controls]:
            if row[1] in known:
                require(known[row[1]] == row, "Conflicting impact controls")
            else:
                known[row[1]] = row
                checks.append(row)
        require(len(checks) == len({name for name, _, _ in checks}), "Duplicate impact gate")
        return checks
    c = (standing.declaration("route") if trial in (SEEK, STOP) else
         prepared.declaration("route") if trial in (TURN, FOLD, SIDE) else walking.declaration(True))
    tests = list(inherited)
    known = {m: count for _, m, count in tests}
    for name, module, count in native_gates(c):
        if module in known:
            require(known[module] == count, "Different inherited gate count")
        else:
            tests.append(("panel-" + name, module, count))
            known[module] = count
    checks = tests + [CORE_CONTROLS, trial.controls, REPLAY_CONTROLS]
    if trial is STOP:
        checks.append(SEEK_CONTROLS)
    if trial in (FOLD, SIDE):
        checks.append(TURN.controls)
    if trial is SIDE:
        checks.append(FOLD.controls)
    require(len({r[0] for r in checks}) == len({r[1] for r in checks}) == len(checks),
            "Duplicate comparison check")
    return checks


def plan_template(trial, gates):
    base = trial.design()
    reference = dict(path=trial.DESIGN.relative_to(ROOT).as_posix(),
                     sha256=trial.DESIGN_SHA, byte_length=trial.DESIGN.stat().st_size)
    return dict(schema_version="locolemotion_" + trial.selector + "_" + trial.version, ledger_scope=base["ledger_scope"],
                 id=trial.name(False), route=trial.name(True), worlds=trial.counts[1], route_worlds=trial.counts[0],
                 reader_parts=4 if trial in (TURN, FOLD, SIDE) else 2, serial_pilot_required=True, source_parent_commit=base["source"],
                 design=reference, experiment=base, gates=[list(g) for g in gates], seed=trial.seed,
                 bodies=list(trial.bodies), route_body=1 if trial in (FOLD, SIDE) else trial.bodies[0], solver_hz=600, decision_hz=120,
                 steps=trial.steps[1], route_steps=trial.steps[0], substeps=5, maximum_bytes=2**28,
                 storage_min_gib=30, worker_wall_seconds=3600, reader_wall_seconds=3600,
                 qualification_authority=False, equivalence_authority=False, physical_acceptance_authority=False,
                 training_data_authority=False, release_authority=False, challenge_evaluated=False)


def validate_plan(plan, trial, gates):
    fixed = plan_template(trial, gates)
    dynamic = {"source_pins", "runtime_sha256", "core_sha256", "baseline_sha256"}
    require(type(plan) is dict and dynamic.issubset(plan)
            and identity({k:v for k, v in plan.items() if k not in dynamic}) == identity(fixed)
            and fixed["ledger_scope"] == dict(engine_scope="mujoco_cpu", subsystem="discovery",
                                             authority_mode="development_discovery", question_class="finite decision"),
            "CPU panel design, cost or validity changed")


def bound_sources(study):
    names = ["creature_cpu_trials.py", "creature_cpu_episode.py", "creature_cpu_history.py",
             "creature_cpu_solver.py", "creature_cpu_contrasts.py", "creature_cpu_readback.py",
             "creature_cpu_reconstruction.py", "creature_cpu_verdict.py",
             "creature_cpu_scoring.py", "creature_cpu_decisions.py", "test_creature_cpu_trials.py",
             "test_creature_replay_roles.py",
             f"run_{study.__name__}.py", f"check_{study.__name__}.py", f"test_{study.__name__}.py"]
    if study is LANDING:
        import creature_landing_repeat as confirmed
        names.extend(("creature_cpu_landing.py", "creature_cpu_landing_grade.py", "creature_cpu_landing_readback.py",
                      "creature_cpu_impact_v1.json", "creature_landing_repeat_result_v2.json"))
        return ({"sdk/discovery/" + name for name in names} | bound_sources(IMPACT)
                | {path.relative_to(ROOT).as_posix() for path in confirmed.dependencies()}
                | {p["path"] for p in study.design()["antecedents"]})
    if study is IMPACT:
        names += ["creature_cpu_impact.py", "creature_cpu_impact_grade.py", "creature_cpu_impact_readback.py",
                  "creature_cpu_side_v1.json", "creature_cpu_arrival_v2.json", "creature_hip_cap_result_v1.json"]
        return ({"sdk/discovery/" + name for name in names} | bound_sources(SIDE) | bound_sources(ARRIVAL)
                | {p["path"] for p in study.design()["antecedents"]})
    if study is STOP:
        names.extend(["creature_seek_stopping.py", "creature_cpu_stopping_grade.py",
                      "creature_cpu_stopping_readback.py", "test_creature_cpu_seek_duration.py"])
    if study is SIDE:
        names.extend(["creature_cpu_side_grade.py", "creature_cpu_side_readback.py", "test_creature_cpu_fold.py"])
    if study in (FOLD, SIDE):
        names.extend(["creature_cpu_fold_grade.py", "creature_cpu_fold_readback.py",
                      "test_creature_cpu_prepared_release.py"])
    if study in (TURN, FOLD, SIDE):
        names.extend([prepared.file(role) for role in prepared.ROLES] + [
            "creature_prepared_turn.py", "creature_prepared_turn_design_v1.json", "creature_turn_outcomes.py",
            "creature_prepared_cpu_grade.py", "creature_prepared_cpu_readback.py",
        ])
        return {"sdk/discovery/" + name for name in names}
    names += ([standing.file(role) for role in standing.ROLES[1:]] + ["creature_seek_window.py"]
              if study in (SEEK, STOP) else [walking.MAIN, "creature_rear_arrival.py", "creature_rear_cue.py"])
    return {"sdk/discovery/" + name for name in names}


def exercise(trial, core, fake, observations):
    rows = []
    for route in (True, False):
        for spec in trial.schedule(route):
            cell = controller(trial, core, spec)
            try:
                q, v = initial(cell.creature, spec)
                obs, _ = observations(fake, cell)
                state = obs["state"]
                state["base_pose_world"]["orientation_xyzw"] = dict(x=q[4], y=q[6], z=-q[5], w=q[3])
                state["base_pose_world"]["position_m"]["y"] = q[2]
                state["base_twist_world"]["angular_velocity_rad_s"] = dict(x=v[3], y=0., z=0.)
                for joint, pos in zip(state["ordered_joint_observations"], q[7:], strict=True):
                    joint["position_rad"] = pos
                request = cell.step(obs)
                require(len(q) == 15 and len(v) == 14 and len(request["native_targets"]) == 8,
                        "CPU request refused")
                rows.append(identity([spec, q, v, request]))
            finally:
                cell.close()
    require(len(rows) == sum(trial.counts), "Missing CPU probe")
    return dict(timings=len(rows), timing_sha256=identity(rows))
