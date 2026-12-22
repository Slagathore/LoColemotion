"""Full-capture comparison of gait amplitudes with the same exposed controls."""

import hashlib
import json
import math
import struct
from pathlib import Path

from audit_gpu_batch_execution import same_bits
import creature_gait_transfer as prior
import creature_support_sweep as support
from creature_gait_schedule import HERE, read, population
from creature_batch import require
from creature_amplitude_action import ARMS, PROFILES, SEED, Batch, Cell, level, parse, wave

STUDY = "opening_amplitude_v1"
PLAN = "creature_opening_amplitude_design_v1.json"
ROUTE = "creature_opening_amplitude_route_v1.json"
MAIN = "creature_opening_amplitude_v1.json"
DESIGN_SHA = "8b28e9036191d94062b9b29636b97d74d48f57dbd17420e6951cbe0947818501"
WIDTH = 4
TESTS = [("opening-amplitude", "test_creature_opening_amplitude", 35)]
GATES = support.GATES + [("creature-capture", "test_creature_capture", 10),
                         ("creature-trajectory", "test_creature_trajectory_search", 6)] + TESTS


def design():
    require(hashlib.sha256((HERE/PLAN).read_bytes()).hexdigest() == DESIGN_SHA, "Amplitude design changed")
    return read(PLAN)


def dependencies():
    entries = [HERE.parent.parent / row["path"] for row in design()["antecedents"]]
    scripts = [HERE/name for name in (PLAN, ROUTE, MAIN, "creature_amplitude_action.py",
        "creature_opening_amplitude.py", "check_creature_opening_amplitude.py",
        "creature_amplitude_reconstruction.py", "test_creature_opening_amplitude.py")]
    return list(dict.fromkeys(support.dependencies() + entries + scripts))


def panel(pilot):
    require(type(pilot) is bool, "Amplitude route flag")
    spec = read(prior.source.SOURCE)["population_spec"]
    choices = prior.proposals(spec, prior.donors(read(prior.PREVIOUS)))
    cells, speeds, roles = [], [], []
    for body in ((2,) if pilot else (2, 4, 19)):
        for condition in ((1,) if pilot else (0, 1)):
            # Match the local slot for the fresh 27 copies, and for each hold/return pair.
            order = (0, 2, 1, 3, 4, 6, 5, 7)
            if not (body+condition) % 2:
                order = (1, 3, 0, 2, 5, 7, 4, 6)
            for arm in order:
                profile = choices[(0, 1, 2, 4, 0, 0, 0, 0)[arm]][1]
                require(profile["id"] == PROFILES[arm], "Unexpected amplitude policy")
                for start in ((0, 1) if (body+condition) % 2 else (1, 0)):
                    name = f"amplitude_{body}_{condition}_{arm}_{start}"
                    cells.append(dict(cell_id=name, descriptor=spec["descriptors"][body], profile=profile,
                                      motor_effectiveness=spec["conditions"][condition]["motor_effectiveness"]))
                    speeds.append((-.0045, .0045)[start])
                    roles.append(dict(cell_id=name, body=body, condition=condition, start=start, index=arm,
                                      arm=ARMS[arm], profile_id=profile["id"]))
    return cells, speeds, roles


def declaration(file):
    from creature_native import gates
    require(file in (ROUTE, MAIN), "Amplitude declaration")
    pilot = file == ROUTE
    mode = "route_ghost" if pilot else "development_discovery"
    plan = design()
    c = read(prior.ROUTE)
    del c["gait_transfer"]
    c["ledger_scope"]["authority_mode"] = "development_route_ghost" if pilot else mode
    c["ledger_scope"]["question_class"] = "development" if pilot else "finite decision"
    c["production_entrypoints"].extend("sdk/discovery/"+s for s in (
        "creature_amplitude_action.py", "creature_opening_amplitude.py", "creature_amplitude_reconstruction.py"))
    cells, starts, _ = panel(pilot)
    c.update(study=STUDY, mode=mode, campaign_id=file[:-5], purpose=plan["question"], seed=SEED,
        cells=cells, initial_lateral_velocities_m_s=starts, design_sha256=DESIGN_SHA,
        predecessor=plan["predecessor"], readback=dict(mode="shared_snapshot", reference_check=pilot),
        maximum_worlds_per_batch=WIDTH, outer_steps=144 if pilot else 288, minimum_free_storage_bytes=48*2**30,
        maximum_reader_wall_seconds=1200 if pilot else 3600,
        maximum_worker_wall_seconds=1200 if pilot else 3600, capture_mode="full",
        decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
        coverage=plan["pilot" if pilot else "discovery"],
        covered_code_path_risks=plan["risks"], not_covered=plan["excluded"])
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    return c


def validate(c):
    file = c["campaign_id"]+".json"
    plan = design()
    require(same_bits(c, declaration(file)) and same_bits(c["selection"], population.DEFAULT_SELECTION)
            and c["maximum_trace_bytes_per_stream"] == 2**28 and c["native_reads_reduced"] is True
            and plan["levels"] == [.25, .625] and plan["clock"] == [72, 136] and plan["seed"] == SEED
            and plan["worlds"] == 96 and plan["route_worlds"] == 16
            and len(c["cells"]) == (16 if file == ROUTE else 96), "Amplitude design, roles or safety checks changed")
    for row in plan["antecedents"]:
        path = HERE.parent.parent / row["path"]
        require(path.stat().st_size == row["byte_length"] and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"],
                "Changed evidence for gait amplitude")


def targets(row):
    raw = row["native_targets"]
    require(len(raw) == 8 and all(type(v) in (float, int) and math.isfinite(v) and abs(v) <= 3.5 for v in raw),
            "Unsupported amplitude motor command")
    return struct.unpack("<8f", struct.pack("<8f", *raw))


def changed(before, after):
    require(len(before) == len(after) == 8, "Gait amplitude target width")
    require(not any(a == b and math.copysign(1., a) != math.copysign(1., b)
                    for a, b in zip(before, after, strict=True)), "Signed zero changed at amplitude edge")
    return [int(y > x)-int(y < x) for x, y in zip(before, after, strict=True)]


def command(row, arm, tick, prior_values, *, pilot=True):
    return _command(row, arm, tick, prior_values, level(arm, tick), pilot)


def _command(row, arm, tick, prior_values, value, pilot):
    expected = wave.base.bridge._motion_command(tick, "clocked")
    expected["gait_amplitude"] = value
    request = row["resolution_request"]
    require(same_bits(row["request"]["command"], expected)
            and same_bits(request["provider_request"]["command"], expected)
            and row["request"]["state"]["semantic_step"] == tick, "Incorrect gait amplitude")
    resolved = row["resolution"]
    reply = request["provider_response"]
    veto = resolved["safe_no_actuation"]
    require(type(veto) is bool and not (veto and pilot), "Unserved pilot command")
    if arm == 2:
        require(reply is None and resolved["fallback_reason"] == "provider_absent", "Missing absent control")
    else:
        name = wave.PROVIDER if arm == 3 else wave.base.PROVIDER_ID
        require(reply["provenance"]["provider_id"] == name and resolved["fallback_reason"] == ("safe_no_actuation" if veto else "none"),
                "Wrong amplitude provider or fallback")
    limits = [q["applied_correction_rad_s"] for q in resolved["ordered_commands"]]
    require(len(prior_values) == len(limits) == 8 and all(type(x) in (int, float) and abs(x) <= .25
            and (x == 0. if veto else abs(x-y) <= .02000000000001) for x, y in zip(limits, prior_values, strict=True)),
            "Amplitude correction or slew exceeded")
    require(arm != 2 or not any(limits), "Absent provider changed targets")
    return limits


def coverage(folder, c, audit):
    validate({k: v for k, v in c.items() if k != "naconmax"})
    return check_pilot(folder, c, audit, WIDTH, 144)


def original_rows(path):
    with (path/"controller.jsonl").open("rb") as stream:
        yield from map(json.loads, stream)


def check_pilot(folder, c, audit, width, length, controller=Cell):
    """Only called after the lane validates its pinned declaration."""
    from contextlib import closing
    require(c["naconmax"] == len(c["cells"])*c["naconmax_per_world"], "Amplitude contact allocation")
    cells, speeds, roles = panel(True)
    n = len(cells)
    require(c["maximum_worlds_per_batch"] == width and c["outer_steps"] == length,
            "Mismatched amplitude batch or controller horizon")
    require(c["mode"] == "route_ghost" and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"] == len(audit["metrics"]) == n
            and audit["reader_world_build_count"] == 0 and audit["native_rows_verified"] == n*length*5
            and audit["readback"]["reference_observations_checked"] == audit["controller_rows_replayed"] == n*length
            and [x["cell_indices"] for x in audit["batches"]] == [list(range(j, j+width)) for j in range(0, n, width)],
            "Incomplete full amplitude route")
    probes = delivery(audit, roles, length)
    steps = [0]*n
    previous = [[0.]*8 for _ in cells]
    active, limited = set(), set()
    first, solved, initial = {}, {}, {}
    for batch in audit["batches"]:
        path = folder/"native"/batch["batch_id"]
        ids = batch["cell_indices"]
        if c.get("study") == "pair_clock_v1":
            from creature_pair_capture import pilot_rows
            data = pilot_rows(path, c)
        else:
            data = original_rows(path)
        with closing(data):
            for seq, row in enumerate(data):
                tick, slot = divmod(seq, width)
                i = ids[slot]
                r = roles[i]
                require(row["cell"] == slot and row["outer_step"] == steps[i] == tick < length
                        and row["binding"]["cell_id"] == r["cell_id"]
                        and row["binding"]["candidate_id"] == r["profile_id"], "Amplitude pilot binding")
                if not tick:
                    key = r["index"], r["start"]
                    require(key not in first and abs(row["native_observation"]["qvel"][1]-speeds[i]) < 1.e-8,
                            "Amplitude lateral initialization")
                    first[key] = targets(row)
                    initial[key] = [row["native_observation"][v] for v in ("qpos", "qvel")]
                value = controller.amplitude_at(r["index"], tick)
                current = _command(row, r["index"], tick, previous[i], value, True)
                if any(current):
                    active.add(i)
                if any(abs(x-y) >= .01999999999 for x, y in zip(current, previous[i], strict=True)):
                    limited.add(i)
                previous[i] = current
                steps[i] += 1
        with (path/"trace.jsonl").open("rb") as traces:
            count = 0
            for seq, line in enumerate(traces):
                row = json.loads(line)
                step, slot = divmod(seq, width)
                require(row["cell"] == slot and row["step"] == step+1, "Amplitude pilot solve order")
                if not step:
                    r = roles[ids[slot]]
                    solved[r["index"], r["start"]] = row
                count += 1
            require(count == length*5*width, "Incomplete amplitude pilot trace")
    expect = {i for i, r in enumerate(roles) if r["index"] != 2}
    require(steps == [length]*n and len(first) == len(solved) == n
            and active == expect and any(roles[i]["index"] >= 4 for i in limited), "Amplitude pilot paths")
    effects = {}
    for s in (0, 1):
        for i in range(8):
            require(same_bits(initial[0, s], initial[i, s]), "Pilot start changed across controls")
        for left, right in ((0, 1), (4, 5), (6, 7)):
            require(solved[left, s]["cell"] == solved[right, s]["cell"], "Replica slot drift")
            prior.same_inputs(solved[left, s], solved[right, s])
        for a, b in ((0, 4), (0, 6), (4, 6)):
            motion = changed(first[a, s], first[b, s])
            require(any(motion), "Opening level was not delivered")
            effects[f"{a}.{b}.{s}"] = motion
    return dict(complete=True, worlds=n, matched_repeats=2, matched_return_starts=4,
                controller_rows=sum(steps), absent=sorted(set(range(n))-active), limited=sorted(limited),
                opening=effects, delivery=probes, reference_checked=n*length, physical_acceptance_authority=False,
                training_data_authority=False, selection_benefit_established=False)


def positive_plan(cell, row, value):
    """Check the whole scheduled load transfer using the actual commanded amplitude."""
    bridge = wave.base.bridge
    stability = row["stability"]
    gravity = stability["gravity_world_m_s2"]
    shape = cell.context.morphology
    available = any(x["bears_support"] is True for x in stability["ordered_support_contacts"])
    weight = shape["total_mass_kg"] * math.sqrt(sum(float(gravity[k])**2 for k in ("x", "y", "z")))
    limbs = bridge._ordered_limb_steps(row["request"]["memory"], shape["ordered_limb_ids"])
    request = dict(schema_version="sporespore_scheduled_load_transfer_request_v3", policy_id=bridge.STABILITY_POLICY_ID,
                   semantic_step=stability["semantic_step"], observation_available=available,
                   observation_unavailable_reason=None if available else bridge.NO_QUALIFIED_SUPPORT_CONTACT_REASON,
                   gait_amplitude=value, cycle_steps=360, swing_steps=72, characterized_friction_coefficient=.94,
                   maximum_normal_force_n=weight, feasibility_tolerance=1.e-5,
                   ordered_limb_gait_steps=limbs, stability_state=stability)
    check = cell.core.plan_scheduled_load_transfer_v3(dict(
        schema_version="sporespore_plan_scheduled_load_transfer_request_v3", descriptor=cell.descriptor, request=request))
    require(same_bits(check, row["composition"]["scheduled_load_transfer"]), "Amplitude changed transfer planner")


def event(held, actual, tick, *, opening):
    directions = changed(targets(held), targets(actual))
    if opening:
        require(tick == 0 and any(directions), "Unobserved opening change")
    elif not any(directions):
        require(0 <= tick < 135, "No return effect by the end of the ramp")
        return None
    else:
        require(73 <= tick <= 135, "Return changed outside the ramp")
    return dict(tick=tick, directions=directions)


class Probe:
    """Fresh non-stepping controllers on the observed history inside the contained reader."""
    Controller = Cell
    lengths = (144, 288)

    def __init__(self, core, cell, stack):
        self.name = cell["cell_id"]
        b, power, self.arm, start = parse(self.name)
        self.previous = [0.]*8
        self.count = 0
        self.opening = self.restore = None

        def comparison(index):
            copy = dict(cell, cell_id=f"amplitude_{b}_{power}_{index}_{start}")
            shadow = self.Controller(core, copy, seed=SEED)
            stack.callback(shadow.close)
            return shadow

        self.fixed = comparison(0) if self.arm >= 4 else None
        self.held = comparison(self.arm-1) if self.arm in (5, 7) else None

    def observe(self, actual, observation, row, tick):
        require(self.count == tick and row["binding"]["cell_id"] == self.name
                and actual.cell_id == self.name, "Amplitude replay order")
        expected = self.Controller.amplitude_at(self.arm, tick)
        self.previous = _command(row, self.arm, tick, self.previous, expected, False)
        positive_plan(actual, row, expected)
        if not tick and self.fixed is not None:
            other = self.fixed.step(dict(observation, cell_id=self.fixed.cell_id))
            self.opening = event(other, row, tick, opening=True)
        if self.held is not None and self.restore is None:
            other = self.held.step(dict(observation, cell_id=self.held.cell_id))
            self.restore = event(other, row, tick, opening=False)
        self.count += 1

    def finish(self, length):
        require(length in self.lengths and self.count == length and (self.opening is not None) == (self.arm >= 4)
                and (self.restore is not None) == (self.arm in (5, 7)), "Incomplete amplitude counterfactual")
        return dict(cell_id=self.name, plans=self.count, opening=self.opening, restore=self.restore)


def delivery(audit, roles, length):
    effects = [v for group in audit["batches"] for v in group["audit"]["amplitude_delivery"]]
    return check_delivery(effects, roles, length)


def check_delivery(effects, roles, length):
    for v, r in zip(effects, roles, strict=True):
        require(v["cell_id"] == r["cell_id"] and v["plans"] == length, "Amplitude replay identity or length")
        for key, active, lo, hi in (("opening", r["index"] >= 4, 0, 0), ("restore", r["index"] in (5, 7), 73, 135)):
            hit = v[key]
            require((hit is not None) == active, "Amplitude replay event scope")
            if active:
                require(type(hit["tick"]) is int and lo <= hit["tick"] <= hi and len(hit["directions"]) == 8
                        and all(type(x) is int and x in (-1, 0, 1) for x in hit["directions"])
                        and any(hit["directions"]), "Amplitude event direction or time")
    return effects
