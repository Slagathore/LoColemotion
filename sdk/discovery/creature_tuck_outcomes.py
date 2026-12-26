"""Full-stream prepared motion measurements, fixed ranking and refusal rules."""

from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import struct

from creature_batch import require
import creature_contact_reactions as reactions
from creature_cpu_impact import reset
from creature_cpu_impact_readback import placement
from creature_point_history import quat_vector
import creature_tuck_motion as trial


EPS = .00001
RANGES = ((-.72, .72), (-.15, 1.1))*4
ANCHORS = {19: (.19270075219979063, .17343067697981154, -.05),
           1: (-.22000000000000003, -.198, -.05)}
NAMES = ("ground", "torso_geom", *(end+"_"+side+"_"+part+"_geom"
         for end in ("front", "rear") for side in ("left", "right") for part in ("upper", "distal")))


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def up(q):
    require(len(q) == 15 and all(math.isfinite(x) for x in q)
            and abs(math.fsum(x*x for x in q[3:7])-1) <= 128*2**-23, "Prepared root state")
    return 1. - 2.*(q[4]**2 + q[5]**2)


def rehearsal(c, creatures, bindings):
    from check_creature_tuck_motion import crosscheck_schedule
    from creature_comparison import lane
    family = lane(c)
    crosscheck_schedule(c, bindings)
    seen = set()
    for decl, creature, ref in zip(c["cells"], creatures, bindings, strict=True):
        role = family.checked(decl)
        pose = decl["pose"]
        require(creature["binding"] == role["binding"] and ref == dict(role["binding"],
                cell_id=decl["cell_id"], candidate_id=decl["profile"]["id"]), "Prepared compile path")
        spec = creature["compiled"]["morphology"]["morphology_spec"]
        anchor = spec["joints"][2*role["limb"]]["anchor_parent_m"]
        require((anchor["x"], -anchor["z"], anchor["y"]) == ANCHORS[role["body"]]
                and tuple((j["lower_limit_rad"], j["upper_limit_rad"]) for j in spec["joints"]) == RANGES
                and [m["maximum_target_speed_rad_s"] for m in spec["actuators"]] == [3.5]*8
                and tuple(creature["spec"]["geom_names"]) == NAMES, "Prepared evaluator model")
        if pose not in seen:
            if c["study"] in ("end_pitch_v1", "pitch_duration_v1", "pitch_landing_v1", "landing_repeat_v1"):
                from check_creature_end_pitch import check_reset
                check_reset(creature, role, *family.reset(creature, role))
            else:
                placement(creature, role, *reset(creature, role))
            seen.add(pose)
    expected = 4 if c["tuck_role"] in ("route", "main") else 1
    require(len(seen) == (8 if c["study"] in ("end_pitch_v1", "pitch_duration_v1") else expected), "Missing prepared pose")


def loaded(row, reaction):
    """The decoded vector acts on geom 1. Reverse it when ground is second."""
    by_geom = defaultdict(list)
    points = []
    for contact, force in zip(row["contacts"], reaction["contacts"], strict=True):
        a, b = contact["geom"]
        require((a == 0) != (b == 0) and 1 <= a+b <= 9 and contact["native_index"] == force["native_index"],
                "Prepared contact identity")
        vertical = force["force_world"][2] * (1. if a == 0 else -1.)
        by_geom[a+b].append(vertical)
        if vertical > 0.:
            points.append((contact["position_m"], vertical))
    return sorted(g for g, terms in by_geom.items() if math.fsum(terms) > 0.), points


def target(role, step, q, reaction, bearing, points):
    if role.get("pitch_degrees") == 80 and role["body"] == 19:
        from creature_end_pitch import corner_error
        offset = corner_error(q, points)
    else:
        pos = quat_vector(q[3:7], ANCHORS[role["body"]]) + q[:3]
        offset = max(math.dist(point[:2], pos[:2]) for point, _ in points)
    vertical = math.fsum(f for _, f in points)
    y = reaction["center_of_mass"][1]
    signed = role["sign"] * math.cos(math.radians(role.get("pitch_degrees", 20))) * math.fsum(
        (point[1]-y)*f for point, f in points)/vertical
    return dict(step=step, bodies=bearing, vertical_n=vertical, error_m=round(offset, 10),
                signed_arm_m=round(signed, 10))


def at_hip(first, limb):
    return bool(first and first["bodies"] == [2+2*limb] and first["error_m"] <= .00005
                and first["signed_arm_m"] > 1.e-8)


def violations(q):
    return [j for j, ((lo, hi), x) in enumerate(zip(RANGES, q[7:], strict=True)) if not lo <= x <= hi]


class History:
    """One phase-continuous record per start. No stops at a favorable sample."""

    commands = 48

    def __init__(self, decl, i, family=trial):
        self.decl, self.index = decl, i
        self.role = family.checked(decl)
        self.seed = family.SEED
        self.bound = dict(self.role["binding"], cell_id=decl["cell_id"], candidate_id=decl["profile"]["id"])
        self.controls, self.steps = 0, 0
        self.last, self.initial = None, None
        self.velocity = None
        self.passive, self.total_breaches = [], 0
        self.first_breach, self.first_change = None, None
        self.first, self.distal = None, None
        self.gains, self.loads = [], []
        self.guard_count = 0

    def command(self, cmd):
        require(cmd["binding"] == self.bound and cmd["cell"] == self.index
                and cmd["outer_step"] == self.controls and self.controls < self.commands
                and self.controls*5 == self.steps, "Prepared command order")
        obs = cmd["native_observation"]
        require(self.last is None or (obs["qpos"], obs["qvel"]) == self.last, "Prepared command continuity")
        if self.last is None:
            self.initial = up(obs["qpos"])
            self.last = obs["qpos"], obs["qvel"]
        resolution = cmd["resolution"]
        require(type(resolution["safe_no_actuation"]) is bool and resolution["mode"] == self.decl["profile"]["mode"]
                and len(cmd["native_targets"]) == 8 and not resolution["trained"], "Prepared policy")
        self.velocity = [f32(x) for x in cmd["native_targets"]]
        require(all(math.isfinite(x) and abs(x) <= 3.5 for x in self.velocity)
                and [d["canonical_velocity_rad_s"] for d in resolution["ordered_commands"]] == cmd["native_targets"],
                "Prepared motor request")
        if any(self.velocity):
            require(self.decl["code"] is not None, "Prepared brake acted")
            if self.first_change is None:
                self.first_change = self.controls
        self.guard_count += sum(int(j["joint_guard_applied"]) for j in resolution["ordered_commands"])
        if resolution["safe_no_actuation"]:
            self.passive.append(self.controls)
        self.controls += 1

    def solve(self, row, reaction):
        step = self.steps+1
        require(self.controls == 1+self.steps//5 and 1 <= step <= 5*self.commands and row["step"] == step
                and row["cell"] == self.index and (row["before_qpos"], row["before_qvel"]) == self.last
                and row["backend"] == "gpu" and row["ctrl"] == self.velocity
                and not row["overflow"] and not row["warnings"], "Changed prepared solver sample")
        reactions.verify(reaction, row, self.role["binding"], 1, NAMES)
        bearing, points = loaded(row, reaction)
        if not self.loads or self.loads[-1][1] != bearing:
            self.loads.append([step, bearing])
        if bearing and self.first is None:
            self.first = target(self.role, step, row["before_qpos"], reaction, bearing, points)
        if self.distal is None and 3+2*self.role["limb"] in bearing:
            self.distal = step
        q = row["qpos"]
        out = violations(q)
        if out:
            self.total_breaches += 1
            if self.first_breach is None:
                self.first_breach = dict(step=step, slots=out, radians=[q[j+7] for j in out])
        self.gains.append(up(q)-self.initial)
        self.last, self.steps = (q, row["qvel"]), step

    def finish(self):
        require(self.steps == len(self.gains) == 240 and self.controls == 48 and self.loads,
                "Incomplete prepared history")
        return self.measured(120)

    def measured(self, start):
        if "pitch_degrees" in self.role:
            from creature_end_pitch import contact_grade
            hit, extra = contact_grade(self.role, self.first)
        else:
            hit, extra = at_hip(self.first, self.role["limb"]), {}
        active = self.decl["code"] is not None
        codes = [k for k, v in (("initial_load", not hit), ("joint", self.total_breaches),
                 ("safe_no_actuation", self.passive), ("unchanged", active and self.first_change is None)) if v]
        # Solve numbers start at one. Both limits belong to the scoring interval.
        floor = min(self.gains[start-1:])
        result = dict(cell_id=self.decl["cell_id"], pose=self.decl["pose"], slot=self.decl["slot"], code=self.decl["code"],
                    seed=self.seed, initial_up=self.initial, first=self.first, hip_contact=hit, first_distal=self.distal,
                    load_changes=self.loads, safe_commands=self.passive, first_command_change=self.first_change,
                    joint_guard_applications=self.guard_count, joint_limit_steps=self.total_breaches,
                    first_joint_veto=self.first_breach, gain_79=self.gains[78], gain_120=self.gains[119],
                    final_gain=self.gains[-1], minimum=floor, minimum_step=self.gains.index(floor, start-1)+1,
                    admissible=not codes, vetoes=codes)
        result.update(extra)
        return result


class LongHistory(History):
    """Keep the original decision at solve 240 and measure the subsequent cycles."""

    commands = 264

    def __init__(self, decl, i, family):
        super().__init__(decl, i, family)
        self.stance = []
        self.closest = None
        self.prefix = None

    def command(self, cmd):
        phase = cmd["resolution"]["phase"]
        require(phase in ("rock_0", "rock_1", "upright_stance"), "Unknown posture phase")
        if phase == "upright_stance":
            self.stance.append(self.controls)
        super().command(cmd)

    def solve(self, row, reaction):
        super().solve(row, reaction)
        for j, ((lo, hi), x) in enumerate(zip(RANGES, row["qpos"][7:], strict=True)):
            event = (min(x-lo, hi-x), self.steps, j, x)
            if self.closest is None or event < self.closest:
                self.closest = event
        if self.steps == 240:
            # Freeze the lists too. Later load changes and vetoes must stay out of this view.
            self.prefix = deepcopy(self.measured(120))

    def finish(self):
        from creature_pitch_duration import metrics
        require(self.controls == self.commands and len(self.gains) == self.steps == self.controls*5
                and self.loads and self.closest and self.prefix is not None, "Incomplete duration history")
        result = self.measured(240)
        result.update(prefix=self.prefix, duration=metrics(self.initial, self.gains, self.stance, self.closest))
        return result


def verified_stream(path, expected, n):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for _ in range(n):
            line = stream.readline()
            require(line, "Short prepared stream")
            h.update(line)
            yield json.loads(line)
        require(not stream.read(1) and h.hexdigest() == expected, "Extra or changed prepared stream")


def open_batch(path, cells, family=trial):
    history = LongHistory if family.STUDY == "pitch_duration_v1" else History
    if family.STUDY in ("pitch_landing_v1", "landing_repeat_v1"):
        history = family.Record
    controls_count = 4*history.commands
    meta = json.loads((path / "worker-result.json").read_bytes())
    require(meta["ok"] is True and meta["synthetic"] is False and meta["model_unchanged"] is True
            and meta["constructed_gpu_worlds"] == 4 and meta["stepped_cpu_worlds"] == 0
            and meta["controller_rows"] == controls_count and meta["native_rows"] == 5*controls_count, "Missing full prepared batch")
    streams = [verified_stream(path/(name+".jsonl"), meta["stream_sha256"][name], n)
               for name, n in (("controller", controls_count), ("trace", 5*controls_count), ("reactions", 5*controls_count))]
    states = [history(decl, i, family) for i, decl in enumerate(cells)]
    for state in states:
        binding = json.loads((path / f"cell_{state.index}/native-model.json").read_bytes())
        require(binding["binding"] == state.role["binding"] and tuple(binding["ordered_geoms"]) == NAMES,
                "Changed prepared model binding")
    controls, samples, contacts = streams
    try:
        for _ in range(history.commands):
            for state in states:
                state.command(next(controls))
            for _ in range(5):
                for state in states:
                    state.solve(next(samples), next(contacts))
        for stream in streams:
            require(next(stream, None) is None, "Prepared stream count")
    finally:
        for stream in streams:
            stream.close()
    return [state.finish() for state in states]


def audit_scope(audit, count, route, *, duration=False):
    ticks = 264 if duration else 48
    require(audit["ok"] is True and audit["synthetic"] is False and audit["reader_world_build_count"] == 0
            and audit["gpu_worlds"] == count and audit["controller_rows_replayed"] == count*ticks
            and audit["native_rows_verified"] == audit["contact_reactions"]["samples_verified"] == count*ticks*5
            and audit["readback"]["reference_observations_checked"] == (count*ticks if route else 0)
            and audit["gpu_batches"] == len(audit["batches"]) == count//4
            and not audit["physical_acceptance_authority"] and not audit["release_authority"],
            "Incomplete prepared independent replay")


def coverage(rows, route, *, repeat=False):
    require(len(rows) == (16 if route else (64 if repeat else 256)), "Incomplete prepared panel")
    brakes = [r for r in rows if r["code"] is None]
    active = [r for r in rows if r["code"] is not None]
    require(len(brakes) == (4 if route else (16 if repeat else 13)) and all(r["first_command_change"] is None for r in brakes),
            "Missing or active prepared brake")
    changes = sum(r["first_command_change"] is not None for r in active)
    hip = sum(r["hip_contact"] for r in brakes)
    if route:
        require(hip == 4 and changes == 12, "Missing selected load or active prepared command")
    return dict(complete=True, route=route, worlds=len(rows), commands=48*len(rows), steps=240*len(rows),
                brakes=len(brakes), active=len(active), brakes_at_hip=hip, changed_active=changes,
                physical_acceptance_authority=False, release_authority=False)


def inspect_role(folder, c, audit):
    from creature_comparison import lane
    family = lane(c)
    role = c["tuck_role"]
    route = role == "route"
    order = family.assignments(role)
    count = len(order)
    audit_scope(audit, count, route, duration=c["study"] in ("pitch_duration_v1", "pitch_landing_v1", "landing_repeat_v1"))
    require(len(c["cells"]) == count and family.validates_capture(c), "Incomplete tuck motion declaration")
    rows = []
    for i, report in enumerate(audit["batches"]):
        indices = list(range(4*i, 4*i+4))
        require(report["batch_id"] == f"batch_{i:03d}" and report["cell_indices"] == indices
                and report["audit"]["ok"] and report["audit"]["contact_reactions"]["samples_verified"] == 20*c["outer_steps"],
                "Prepared partition changed")
        cells = [c["cells"][index] for index in indices]
        require(all(trial.same(cell, family.declaration_for(role, *order[index]))
                    for cell, index in zip(cells, indices, strict=True)), "Missing prepared stroke")
        rows.extend(open_batch(Path(folder)/"native"/report["batch_id"], cells, family))
    if c["study"] in ("end_pitch_v1", "pitch_duration_v1", "pitch_landing_v1", "landing_repeat_v1"):
        return dict(coverage=family.coverage_metrics(rows, route), observations=rows)
    return dict(coverage=coverage(rows, route, repeat=role == "main"), observations=rows)


def ordering(row):
    return (-row["admissible_cases"], -row["worst_minimum"], -row["worst_margin"], -row["worst_terminal"], row["code"])


def rank(panels):
    require(tuple(panels) == trial.ROLES[1:], "All four pose panels required")
    best, arms = [], defaultdict(list)
    for pose, (role, panel) in enumerate(panels.items()):
        order = trial.assignments(role)
        require(len(panel) == 256 and [(r["pose"], r["slot"], r["code"]) for r in panel] == order
                and len({r["cell_id"] for r in panel}) == 256, "Missing or reordered pose program")
        for r in panel:
            require(r["admissible"] is (not r["vetoes"]) and r["seed"] == trial.SEED
                    and r["cell_id"] == f"tuck_{role}_{pose}_{r['slot']:03d}"
                    and all(type(r[k]) in (int, float) and math.isfinite(r[k])
                            for k in ("minimum", "final_gain", "gain_79", "gain_120"))
                    and r["minimum"] <= min(r["gain_120"], r["final_gain"]), "Invalid pose metric")
            if r["code"] is not None:
                arms[r["code"]].append(r)
        best.append(max(r["minimum"] for r in panel if r["code"] is None))
    require(set(arms) == set(range(243)), "Incomplete prepared variants")
    ranked = []
    for code, rows in arms.items():
        require([r["pose"] for r in rows] == list(range(4)), "Unpaired stroke")
        valid = sum(r["admissible"] for r in rows)
        low = min(r["minimum"] for r in rows)
        margins = [r["minimum"] - baseline for r, baseline in zip(rows, best, strict=True)]
        margin = min(margins)
        ranked.append(dict(code=code, cells=[r["cell_id"] for r in rows], admissible_cases=valid,
                           worst_minimum=low, margins=margins, worst_margin=margin,
                           worst_terminal=min(r["final_gain"] for r in rows),
                           lead=valid == 4 and low > EPS and margin > EPS))
    ranked.sort(key=ordering)
    eligible = [item["code"] for item in ranked if item["admissible_cases"] == 4]
    return dict(strongest_raw_brake=best, ranking=ranked, eligible=eligible,
                leads=[item["code"] for item in ranked if item["lead"]], repeat=eligible[:3],
                confirmed_gain=False, automatic_adoption=False, training_data_authority=False,
                physical_acceptance_authority=False, release_authority=False)
