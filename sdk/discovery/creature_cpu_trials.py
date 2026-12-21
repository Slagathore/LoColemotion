"""Frozen CPU duration and walking trials. Only public, exposed development inputs."""

from dataclasses import dataclass
import math

from creature_batch import require
from creature_point_permit import identity
from run_creature_host_caps import ROOT, D, load, sha
import creature_rear_arrival as walking
import creature_seek_window as standing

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
    def DESIGN(self):
        return D / (self.__name__ + "_design_v1.json")

    @property
    def PLAN(self):
        return D / (self.__name__ + "_v1.json")

    def name(self, route):
        require(type(route) is bool, "Unbound CPU role")
        return "sdk2-" + self.selector.replace("_", "-") + ("-route-v1" if route else "-v1")

    def total(self, route):
        require(type(route) is bool, "Unknown CPU comparison")
        count, horizon = self.counts[not route], self.steps[not route]
        return count, count * horizon, count * horizon * 5

    def design(self):
        require(sha(self.DESIGN) == self.DESIGN_SHA, "Changed prospective trial")
        v = load(self.DESIGN)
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
        rows = list(seek(route) if self is SEEK else arrival(route))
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


SEEK = Trial("seek_duration", "b37ae256927ba46e933d83da091ca12a56823f7837283287b0b6907ca32681eb", 1061413, (12, 60), (106, 1440), (0, 1, 2), SEEK_CONTROLS)
ARRIVAL = Trial("arrival", "38b1da8a3b0538163247b86338ecb374d5d974f2069395dcbe6edc5b25c71972", 1061271, (14, 84), (108, 288), (2, 4, 19), ARRIVAL_CONTROLS)
TRIALS = (SEEK, ARRIVAL)
ATTEMPTS = {v.name(role): v for v in TRIALS for role in (True, False)}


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
    if spec["trial"] == ARRIVAL.code:
        return c["spec"]["initial_qpos"][:], [0., spec["velocity"]] + [0.] * 12
    require(spec["trial"] == SEEK.code, "Unrecognized CPU reset")
    roll = spec["sign"] * 1.45
    spin = math.copysign(.25, -roll if spec["inward"] else roll)
    height = .005 - standing.righting.ground_clearance(c, roll)
    q = [0., 0., height, math.cos(roll / 2), math.sin(roll / 2), 0., 0.] + [0.] * 8
    return q, [0., 0., 0., spin] + [0.] * 10


def controller(trial, core, spec):
    require(trial in TRIALS and spec["trial"] == trial.code, "Crossed CPU program")
    kind = standing.Cell if trial is SEEK else walking.Cell
    return kind(core, spec["declaration"], seed=trial.seed)


def controls(trial, inherited):
    from creature_native import gates as native_gates
    c = (standing.declaration("route") if trial is SEEK else walking.declaration(True))
    tests = list(inherited)
    known = {m: count for _, m, count in tests}
    for name, module, count in native_gates(c):
        if module in known:
            require(known[module] == count, "Different inherited gate count")
        else:
            tests.append(("panel-" + name, module, count))
            known[module] = count
    checks = tests + [CORE_CONTROLS, trial.controls]
    require(len({r[0] for r in checks}) == len({r[1] for r in checks}) == len(checks),
            "Duplicate comparison check")
    return checks


def plan_template(trial, gates):
    base = trial.design()
    reference = dict(path=trial.DESIGN.relative_to(ROOT).as_posix(),
                     sha256=trial.DESIGN_SHA, byte_length=trial.DESIGN.stat().st_size)
    return dict(schema_version="locolemotion_" + trial.selector + "_v1", ledger_scope=base["ledger_scope"],
                 id=trial.name(False), route=trial.name(True), worlds=trial.counts[1], route_worlds=trial.counts[0],
                 reader_parts=2, serial_pilot_required=True, source_parent_commit=base["source"],
                 design=reference, experiment=base, gates=[list(g) for g in gates], seed=trial.seed,
                 bodies=list(trial.bodies), route_body=trial.bodies[0], solver_hz=600, decision_hz=120,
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
             f"run_{study.__name__}.py", f"check_{study.__name__}.py", f"test_{study.__name__}.py"]
    names += ([standing.file(role) for role in standing.ROLES[1:]] + ["creature_seek_window.py"]
              if study is SEEK else [walking.MAIN, "creature_rear_arrival.py", "creature_rear_cue.py"])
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
