"""Apply the frozen landing windows to fully verified CPU solves."""

from copy import deepcopy
import math

from creature_batch import require
import creature_cpu_landing as trial
from creature_pitch_landing import BASE, Record, measure_case
from creature_tuck_outcomes import RANGES, target, up, violations


class PreparedFrame:
    """Rebuild the mass center at the time the contacts were measured."""

    def __init__(self, creature):
        from actuation_recovery_mechanics import RigidTree

        self.tree = RigidTree(creature["compiled"]["morphology"]["morphology_spec"])
        require(self.tree.n == 8 and self.tree.joint_ids == creature["spec"]["ordered_joints"],
                "Landing body order")

    def verify(self, row, observation):
        import numpy as np
        from force_recovery_diagnostic_metrics import C, prepared_frame

        # The tree checks the squared norm before normalizing the prepared rotation.
        state = prepared_frame(self.tree, row["before_qpos"])

        def check(expected, native):
            require(expected.shape == native.shape and np.max(np.abs(expected-native)) <= 1.e-11,
                    "Prepared landing geometry")

        check(state["whole_body_com"], C @ row["center_of_mass"])
        if observation is None:
            return
        require(observation["qpos"] == row["before_qpos"] and observation["qvel"] == row["before_qvel"],
                "Motion before control")
        for key, field in (("positions", "xpos"), ("centers", "xipos"), ("anchors", "xanchor"), ("axes", "xaxis")):
            check(state[key], np.asarray(observation[field][1:]) @ C.T)
        rotation = np.asarray(observation["xmat"])
        require(rotation.shape == (10, 9), "Incorrect native rotation population")
        check(state["rotations"], C @ rotation[1:].reshape(9, 3, 3) @ C.T)
        check(state["whole_body_com"], C @ observation["subtree_com"][1])


def check_advance(row, spec, positions):
    """Check the completed step even when no following prepare exists.

    The recorded acceleration is the continuous result. Implicitfast absorbs
    unsaturated velocity servo damping into the integration matrix. A motor
    at either effort limit contributes no derivative on that step.
    """
    from creature_cpu_solver import residual

    previous, velocity = row["before_qvel"], row["qvel"]
    q0, q1 = row["before_qpos"], row["qpos"]
    require(len(previous) == len(velocity) == 14 and len(q0) == len(q1) == 15
            and len(row["actuator_force_nm"]) == 8 and len(positions) == len(row["solver"]["mass"])
            and all(type(x) in (float, int) and math.isfinite(x)
                    for x in previous + velocity + q0 + q1), "Invalid landing state")
    difference = [(new-old)*600. for old, new in zip(previous, velocity, strict=True)]
    solver = row["solver"]
    balance = residual(positions, solver["mass"], difference, solver["smooth"], row["qfrc_constraint"])
    for i, (force, (lo, hi), gain) in enumerate(zip(row["actuator_force_nm"], spec["force_ranges"],
                                                  spec["velocity_gains"], strict=True), 6):
        if lo < force < hi:
            balance[i] += gain*(velocity[i]-previous[i])
    require(len(balance) == 14 and all(abs(x) <= 1e-8 for x in balance), "Implicit landing velocity")

    # The free joint holds a native WXYZ orientation. Angular velocity is
    # local. Apply the increment on the right with the new angular velocity.
    w, x, y, z = q0[3:7]
    u, v, r = velocity[3:6]
    speed = math.hypot(u, v, r)
    half = speed/1200.
    c = math.cos(half)
    factor = math.sin(half)/speed if speed else 1./1200.
    moved = [w*c - (x*u+y*v+z*r)*factor,
             x*c + (w*u+y*r-z*v)*factor,
             y*c + (w*v+z*u-x*r)*factor,
             z*c + (w*r+x*v-y*u)*factor]
    length = math.hypot(*moved)
    require(length > 0. and abs(length-1.) <= 1e-10, "Invalid native orientation")
    expected = [q0[i]+velocity[i]/600. for i in range(3)]
    expected.extend(t/length for t in moved)
    expected.extend(q0[i+1]+velocity[i]/600. for i in range(6,14))
    require(all(abs(a-b) <= 1e-12 for a, b in zip(q1, expected, strict=True)), "CPU landing integration")


class Score(Record):
    """Keep the original command and scoring path. CPU force and time come from its own reader."""

    def __init__(self, spec):
        super().__init__(spec["declaration"], 0, trial)

    def command(self, tick, cmd, obs):
        require(self.controls == tick, "Changed CPU command index")
        super().command(dict(cmd, outer_step=tick, cell=0, native_observation=obs))

    def solve(self, row, phys):
        step = self.steps + 1
        require(row["step"] == step <= 1320 and self.controls == 1 + self.steps//5
                and self.last == (row["before_qpos"], row["before_qvel"])
                and not any(row["warnings"]), "Discontinuous landing solve")
        # The CPU reader already checks every double precision target against the original command.
        # Here the unchanged float32 test separately identifies a switch at Warp precision.
        totals, points = {}, []
        for hit, force in zip(row["contacts"], row["world_wrench_on_geom1"], strict=True):
            a, b = hit["geom"]
            require((a == 0) != (b == 0) and 1 <= a+b <= 9, "Unknown CPU impact contact")
            vertical = force[2] if not a else -force[2]
            totals.setdefault(a+b, []).append(vertical)
            if vertical > 0.:
                points.append((hit["position_m"], vertical))
        bearing = sorted(k for k, v in totals.items() if math.fsum(v) > 0.)
        self.advance(row, bearing, points, phys["out"])

    def advance(self, row, bearing, points, expected):
        """Apply the same windows after each engine checks its own contact weights."""
        step = self.steps+1
        require(row["step"] == step <= 1320 and self.controls == 1 + self.steps//5
                and self.last == (row["before_qpos"], row["before_qvel"]), "Discontinuous landing history")
        if not self.loads or self.loads[-1][1] != bearing:
            self.loads.append([step, bearing])
        if bearing and self.first is None:
            self.first = target(self.role, step, row["before_qpos"], row, bearing, points)
        if self.distal is None and 3+2*self.role["limb"] in bearing:
            self.distal = step
        q = row["qpos"]
        crossing = violations(q)
        require(crossing == expected, "Native and transfer joint test disagree")
        if crossing:
            self.total_breaches += 1
            if self.first_breach is None:
                self.first_breach = dict(step=step, slots=crossing, radians=[q[7+i] for i in crossing])
        self.steps, self.last = step, (q, row["qvel"])
        self.gains.append(up(q)-self.initial)
        for i, ((lo, hi), x) in enumerate(zip(RANGES, q[7:], strict=True)):
            item = (min(x-lo, hi-x), step, i, x)
            if self.closest is None or self.closest > item:
                self.closest = item
        if step == 240:
            self.prefix = deepcopy(self.measured(120))

    def finish(self):
        r = super().finish()
        pref = r["prefix"]
        duration = r["duration"]
        # Never include a start id in the reduced data used to compare fresh repeats.
        return dict(eligible=r["admissible"], failure_codes=r["vetoes"],
                    profile_id=self.decl["profile"]["id"], landing=dict(
            pose=r["pose"], code=r["code"], initial_up=r["initial_up"],
            first=r["first"], target_contact=r["target_contact"], load_changes=r["load_changes"],
            first_distal=r["first_distal"], first_command_change=r["first_command_change"],
            safe_commands=r["safe_commands"], joint_guard_applications=r["joint_guard_applications"],
            joint_limit_steps=r["joint_limit_steps"], first_joint_veto=r["first_joint_veto"],
            prefix={k: pref[k] for k in ("admissible", "vetoes", "minimum", "minimum_step", "final_gain")},
            admissible=r["admissible"], vetoes=r["vetoes"], minimum=r["minimum"], minimum_step=r["minimum_step"],
            final_gain=r["final_gain"], duration={k: duration[k] for k in ("final_floor", "at_240", "peak", "peak_step",
                "closest", "stance_commands", "first_stance")}, landing=r.get("landing")))


def validate_landing(row, spec):
    r = row["landing"]
    i = spec["declaration"]["slot"]
    m = r["duration"]
    require(row["cell_id"] == spec["declaration"]["cell_id"] and row["steps"] == 1320 and row["decisions"] == 264
            and row["repeat"] is (i >= 7) and row["violations"] == r["joint_limit_steps"]
            and r["pose"] == spec["pose"] and row["profile_id"] == spec["declaration"]["profile"]["id"]
            and row["eligible"] is r["admissible"] and row["failure_codes"] == r["vetoes"] and r["code"] == trial.ARMS[i%7]
            and r["admissible"] is (not r["vetoes"])
            and r["prefix"]["admissible"] is (not r["prefix"]["vetoes"])
            and r["prefix"]["final_gain"] == m["at_240"]
            and r["minimum"] <= m["at_240"] and r["minimum"] <= m["final_floor"] <= r["final_gain"]
            and 120 <= r["prefix"]["minimum_step"] <= 240 <= r["minimum_step"] <= 1320
            and 240 <= m["peak_step"] <= 1320 and m["peak"] >= max(r["final_gain"], m["at_240"])
            and all(math.isfinite(v) for v in (r["initial_up"], r["minimum"], r["prefix"]["minimum"],
                                               m["peak"], m["at_240"], m["final_floor"]))
            and (m["closest"][0] < 0.) == ("joint" in r["vetoes"])
            and (r["landing"] is None) == (i%7 < 4), "Invalid placement history")
    loads, impact = r["load_changes"], r["first"]
    require(loads and loads[0][0] == 1 and all(type(t) is int and 1 <= t <= 1320
            and bodies == sorted(set(bodies)) and all(type(x) is int and 1 <= x <= 9 for x in bodies)
            for t, bodies in loads)
            and all(a < b and previous != new for (a, previous), (b, new) in zip(loads, loads[1:])),
            "Unbound support changes")
    event = next((v for v in loads if v[1]), None)
    require((impact is None) == (event is None)
            and (impact is None or (event == [impact["step"], impact["bodies"]]
                 and math.isfinite(impact["signed_arm_m"]) and 0 <= impact["error_m"] < math.inf)),
            "First loaded solve disagrees with support changes")
    correct = bool(impact and impact["bodies"] == ([1] if spec["pose"] in (4, 5) else [8])
                   and impact["error_m"] <= .00005 and impact["signed_arm_m"] > 1e-8)
    require(r["target_contact"] is correct and correct == ("initial_load" not in r["vetoes"])
            and (correct and impact["step"] <= 240) == ("initial_load" not in r["prefix"]["vetoes"]),
            "Unbound first contact")
    if r["landing"] is not None:
        action = r["landing"]
        first = action["first"]
        require(action["opening"] == (135, 141, 222)[i%7-4] and action["level"] == .04
                and (action["latch"] is None or 0 <= action["latch"] < 264)
                and (first is None) == (action["count"] == 0)
                and (first is None or (action["latch"] is not None and
                     action["latch"] <= first["command"] <= 264-action["count"] and first["indices"]
                     and len(first["old"]) == len(first["actual"]) == 8
                     and first["indices"] == [j for j in range(8) if first["old"][j] != first["actual"][j]]))
                and action["delivered"] is (first is not None and first["command"] < 48)
                and action["delivered"] is ("late_or_missing_switch" not in r["vetoes"]), "Unbound change")


def intervention(bank, index, row):
    change = row["landing"]
    control = BASE.index(change["opening"]) + (7 if index >= 7 else 0)
    edge = bank["edges"][f"{control}:{index}"]["first"]
    action = change["first"]
    if action is None:
        return False
    at = 5*action["command"]+1
    # Intended targets can move before a velocity does when slew saturates.
    # Neither a metadata difference nor the sign of zero counts as actuation.
    request = edge.get("request")
    return bool(change["delivered"] and edge.get("numeric") == at
                and type(request) is int and request == edge.get("control")
                and 1 <= request <= at and request % 5 == 1
                and (request == at or request == edge.get("signed_zero"))
                and all(edge.get(k, 1321) > at for k in ("warm", "prepared", "observation"))
                and all(edge.get(k, 1321) >= at for k in ("state", "geometry", "feet", "constraint",
                                                          "reaction", "force", "solver")))


def pilot_coverage(details, groups, pairs):
    """A completely measured miss remains a result, and cannot authorize scoring."""
    require(len(groups) == len(pairs) == 2 and len(details) == 16, "Incomplete landing pilot")
    rows, exact = [], 0
    for pose, bank, pair in zip((4, 7), groups, pairs, strict=True):
        ids = bank["ids"]
        require(bank["case"] == [pose] and len(ids) == 8 and (pair["left"], pair["right"]) == (ids[0], ids[7]),
                "Wrong brake duplicates")
        require(type(pair["grade_equal"]) is bool and isinstance(pair["first"], dict)
                and pair["first"] == bank["edges"]["0:7"]["first"], "Malformed duplicate comparison")
        exact += int(pair["grade_equal"] is True and not pair["first"])
        for i, key in enumerate(ids):
            raw = details[key]
            obs = raw["landing"]
            controller = trial.ARMS[i % 7]
            require(type(obs["target_contact"]) is bool and (obs["landing"] is not None) == (4 <= i <= 6)
                    and obs["pose"] == pose and obs["code"] == controller, "Wrong pilot order")
            applied = raw["first"].get("control")
            count = raw["nonzero"]
            first = obs["first_command_change"]
            require(type(count) is int and 0 <= count <= 264 and (count == 0) == (applied is None)
                    and (applied is None or (type(applied) is int and 1 <= applied <= 1316
                         and applied % 5 == 1 and (applied-1)//5+count <= 264))
                    and (first is None or type(first) is int and 0 <= first < 264),
                    "Missing command application evidence")
            switch, at, matched = obs["landing"], None, None
            if switch is not None:
                require(switch["opening"] == (135, 141, 222)[i-4], "Unexpected switch control")
                baseline = BASE.index(switch["opening"])
                at = bank["edges"][f"{baseline}:{i}"]["first"].get("numeric")
                matched = intervention(bank, i, obs)
            rows.append(dict(cell=key, pose=pose, slot=i, program=controller, nonzero=count,
                             first_command=first, first_control=applied, on_target=obs["target_contact"],
                             latch=switch["latch"] if switch else None,
                             effect=switch["first"]["command"] if switch and switch["first"] else None,
                             first_difference=at, matched=matched))
    require({r["cell"] for r in rows} == set(details), "Duplicate or omitted pilot cell")
    active = [r for r in rows if r["program"] is not None]
    brakes = [r for r in rows if r["program"] is None]
    timely = sum(r["first_command"] is not None and r["first_command"] < 48
                 and r["first_control"] is not None and r["first_control"] <= 236 for r in active)
    quiet = sum(r["first_command"] is None and r["nonzero"] == 0 for r in brakes)
    targets = sum(r["on_target"] is True for r in brakes)
    delivered = sum(r["effect"] is not None and r["effect"] < 48 for r in rows)
    changed = sum(r["matched"] is True for r in rows)
    ready = (timely, quiet, targets, delivered, changed, exact) == (12, 4, 4, 6, 6, 2)
    return dict(route=True, complete=True, ready=ready, cells=16, controls=4224, steps=21120,
                active=len(active), brakes=len(brakes), variants=6, changed_active=timely, quiet_brakes=quiet,
                brakes_on_target=targets, delivered=delivered, switched=changed, identical_pairs=exact,
                cases_observed=rows, physical_acceptance_authority=False, automatic_adoption=False,
                training_data_authority=False, qualification_authority=False, release_authority=False)


def require_ready(result):
    """Re-derive all six switch and both brake comparisons from the verified panel."""
    from creature_command_packet import encode
    measured = pilot_coverage(result["details"], result["timing"], result["pairs"])
    require(result["comparison"] is None and result["coverage"].get("ready") is True
            and measured["ready"] and encode(result["coverage"]) == encode(measured),
            "This recorded pilot does not authorize scored landing starts")


def decision(route, details, groups, pairs):
    same = all(x["grade_equal"] and not x["first"] for x in pairs)
    require(len(pairs) == (2 if route else 28), "Incomplete replication")
    if route:
        return pilot_coverage(details, groups, pairs), None
    cases, controls = [], []
    for g in groups:
        pose, = g["case"]
        rows = [details[key]["landing"] for key in g["ids"]]
        before = max(rows[j]["prefix"]["minimum"] for j in (0, 7))
        after = max(rows[j]["minimum"] for j in (0, 7))
        base = [rows[j] for j in range(14) if j%7 < 4]
        best = max(v["initial_up"] + v["duration"]["final_floor"] for v in base)
        controls.append(dict(pose=pose, early_brake=before, long_brake=after, last_control=best,
                             admissible=sum(v["admissible"] for v in base)))
        for j in (4, 5, 6):
            starts = []
            for k in (j, j+7):
                item = dict(rows[k], cell_id=g["ids"][k])
                grade = measure_case(item, pose, before, after, best)
                starts.append(dict(grade, identified=intervention(g, k, rows[k])))
            clean = all(x["grade_equal"] and not x["first"] for x in pairs if x["left"] in g["ids"])
            passes = all(s["finish"] for s in starts)
            cases.append(dict(pose=pose, code=trial.ARMS[j], copies=starts, repeat_agreement=clean,
                              both_finish=passes, attributed=passes and clean and all(s["identified"] for s in starts)))
    confirmed = [k for k in trial.ARMS[4:] if sum(c["code"] == k and c["attributed"] for c in cases) == 4]
    return None, dict(cases=cases, controls=controls, copies_agree=same, unchanged=32, variants=24,
                      finishes=sum(x["finish"] for c in cases for x in c["copies"]),
                      both_finish=sum(c["both_finish"] for c in cases),
                      attributed=sum(c["attributed"] for c in cases), repeated_programs=confirmed,
                      physical_acceptance_authority=False, automatic_adoption=False,
                      training_data_authority=False, qualification_authority=False, release_authority=False)
