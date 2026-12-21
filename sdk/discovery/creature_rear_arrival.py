"""Test a causal rear hip correction during a returning foot's descent."""

import json
import math
import struct

from creature_batch import require
import creature_knee_transfer as parent
import creature_rear_cue as cue
from creature_knee_transfer import action, phase, pool, read, reactions, HERE, WIDTH, observe_window


STUDY = "rear_arrival_v1"
ROUTE = "creature_rear_arrival_route_v1.json"
MAIN = "creature_rear_arrival_v1.json"
PLAN = "creature_rear_arrival_design_v1.json"
PREVIOUS = "creature_knee_transfer_native_result_v1.json"
DIAGNOSIS = "creature_rear_unload_result_v1.json"
PROVIDER = "creature_rear_arrival"
VERSION = "untrained_rear_arrival_v1"
KIND = "bounded_creature_rear_arrival_v1"
PROFILES = ("fixed27", "repeat", "baseline", "immediate_minus", "knee_repeat", "cue_minus", "cue_plus")
TEST = ("rear-arrival", "test_creature_rear_arrival", 51)
GATES = [*parent.GATES, TEST]


def dependencies():
    return parent.dependencies() + [HERE / p for p in (
        ROUTE, MAIN, PLAN, PREVIOUS, DIAGNOSIS, "creature_rear_arrival.py",
        "creature_rear_cue.py", "test_creature_rear_arrival.py",
    )]


def design():
    require(pool.sha(HERE / PLAN) == "b2ccdf2c93fe0516d5d102cec6922db4fd25588039e5eecdbe618b3d409b80bf", "Arrival design changed")
    return read(PLAN)


def candidate(value):
    require(type(value) is dict and "pulse" in value, "Missing knee pulse")
    base = action.base.profile({k: v for k, v in value.items() if k not in ("pulse", "cue")})
    require(base["factor"] == 0 and base["id"] in ("immediate_minus", "cue_minus", "cue_plus"),
            "Unknown arrival profile")
    expected = dict(base, pulse=dict(channel="immediate", polarity=-1, start=0, stop=60))
    if base["id"] in PROFILES[5:]:
        expected["cue"] = dict(
            motor=6, sign=-1 if base["id"] == "cue_minus" else 1,
            first=60, stop=108, clearance_m=.02,
        )
    require(pool.same_bits(value, expected), "Changed arrival policy")
    return expected


def proposal(core, packet, profile):
    value = candidate(profile)
    result = phase.parent.bounded_action(
        core, packet, value, PROVIDER, VERSION, KIND, phase.CHANNELS,
        "knee pulse with a predeclared hip response to the current left foot",
    )
    if "cue" in value:
        measured = cue.measure(packet["descriptor"], packet["state"])
        if measured["cue"]:
            result["ordered_corrections"][6]["canonical_velocity_delta_rad_s"] = .25 * value["cue"]["sign"]
    return result


class Cell(action.base.CreatureController):
    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        require(phase_mode == "clocked", "Unexpected arrival clock")
        value = declaration["profile"]
        self.active = "pulse" in value
        if self.active:
            value = candidate(value)
            ordinary = {k: v for k, v in value.items() if k not in ("pulse", "cue")}
            declaration = dict(declaration, profile=ordinary)
        else:
            require("cue" not in value, "Cue without the declared knee background")
        # Keep the ordinary scalar/batch state and resolver. The adaptation
        # request below binds the full intervention, including its polarity.
        super().__init__(core, declaration, seed=seed, phase_mode=phase_mode)
        if self.active:
            self.candidate = value
            self.contract["provider"]["kind"] = KIND
            self.provider_memory["provider_id"] = PROVIDER

    def proposal_input(self, core, request, baseline):
        packet = super().proposal_input(core, request, baseline)
        if self.active:
            packet.update(provider_id=PROVIDER, expected_provider_version=VERSION)
        return packet

    def proposal_output(self, core, packet):
        if self.active:
            return proposal(core, packet, self.candidate)
        return super().proposal_output(core, packet)


class Batch(action.base.CreatureBatch):
    Controller = Cell


def panel(route):
    require(type(route) is bool, "Unknown arrival role")
    source, _, names = parent.panel(route)
    # The pilot contains the original immediate-minus template on start 0.
    templates = {(z["body"], z["condition"], z["arm"]): x for z, x in zip(names, source, strict=True)}
    cases, speeds, records = [], [], []
    for body in ([2] if route else [2, 4, 19]):
        if route:
            order = [(i, 1, t) for i in (0, 2, 1, 3) for t in (0, 1)]
            order.extend([(5, 1, 0), (6, 1, 1), (4, 1, 0), (4, 1, 1)])
        else:
            arms = [0, 1, 2, 3, 4] + ([5, 6] if body == 2 else [6, 5])
            order = [(i, p, t) for i in arms for p in (0, 1) for t in ((0, 1) if (body+p)%2 else (1, 0))]
        for i, power, lateral in order:
            role = PROFILES[i]
            original = templates[body, power, PROFILES[min(i, 3)]]
            profile = original["profile"]
            if i >= 5:
                profile = candidate(dict(
                    profile, id=role,
                    cue=dict(motor=6, sign=-1 if i == 5 else 1, first=60, stop=108, clearance_m=.02),
                ))
            ident = f"arrival_{body}_{power}_{i}_{lateral}"
            cases.append(dict(original, cell_id=ident, profile=profile))
            speeds.append((-.0045, .0045)[lateral])
            records.append(dict(cell_id=ident, body=body, condition=power, start=lateral,
                                arm=role, profile_id=profile["id"]))
    require(len(cases) == (12 if route else 84) == len(set(x["cell_id"] for x in cases)), "Arrival population")
    return cases, speeds, records


def settings(route):
    return dict(parent.settings(route), protocol_sha256=pool.sha(HERE / PLAN))


def declaration(route):
    c = parent.declaration(route)
    require(pool.same_bits(c, read(parent.ROUTE if route else parent.MAIN)), "Transfer template changed")
    del c["knee_transfer"]
    plan = design()
    cells, speeds, _ = panel(route)
    c["production_entrypoints"].extend([
        "sdk/discovery/creature_rear_cue.py", "sdk/discovery/creature_rear_arrival.py",
    ])
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c["decision"].update(design=PLAN, stop=plan["stop"])
    c.update(
        campaign_id=(ROUTE if route else MAIN)[:-5], purpose=plan["question"], study=STUDY,
        cells=cells, initial_lateral_velocities_m_s=speeds, seed=plan["seed"],
        rear_arrival=plan, predecessor=plan["predecessor"], post_worker=settings(route),
        coverage=[
            "same-slot fixed and knee controls, absent provider, both hip directions",
            "early knee handback at 60 and causal hip eligibility from 60 through 107",
            "actual hip target direction, caps, loaded interval, raw signed reactions",
            "weak body 2 pilot" if route else "both powers and lateral signs on 2, 4 and protected 19",
        ],
    )
    return c


def check_schedule(c):
    ghost = c["mode"] == "route_ghost"
    require(
        c["mode"] in ("route_ghost", "development_discovery") and c["study"] == STUDY
        and c["campaign_id"] + ".json" == (ROUTE if ghost else MAIN)
        and c["capture_mode"] == "full" and c["batch_partition"] == "body_shape"
        and c["maximum_reader_wall_seconds"] == (900 if ghost else 3600)
        and c["maximum_worlds_per_batch"] == WIDTH == 4 and "admission" not in c
        and c["outer_steps"] == (108 if ghost else 288)
        and len(c["cells"]) == (12 if ghost else 84)
        and pool.same_bits(c["post_worker"], settings(ghost))
        and pool.same_bits(c["knee_reactions"], reactions.POLICY)
        and c["rear_arrival"] == design() and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
        "Invalid arrival schedule",
    )
    return True


def validates_capture(c):
    """Only the exact parent or one of its aligned four-cell projections can use reactions."""
    from creature_native import batch_contract

    ghost = c["mode"] == "route_ghost"
    parent = declaration(ghost)
    require(check_schedule(parent) and pool.same_bits(parent, read(ROUTE if ghost else MAIN)),
            "Unbound reaction source")
    if "naconmax" in c:
        parent["naconmax"] = len(parent["cells"]) * parent["naconmax_per_world"]
    if c.get("batch_partition") == "single":
        require(len(c["cells"]) == WIDTH and "naconmax" in c, "Wrong reaction batch size")
        key = c["cells"][0]["cell_id"]
        indexes = [i for i, a in enumerate(parent["cells"]) if a["cell_id"] == key]
        require(len(indexes) == 1 and indexes[0] % WIDTH == 0, "Crossed reaction batch")
        first = indexes[0]
        parent = batch_contract(parent, list(range(first, first + WIDTH)))
    require(pool.same_bits(c, parent), "Reaction capture drift")
    return True


def validate(c):
    plan = design()
    prior = read(PREVIOUS)
    evidence = read(DIAGNOSIS)
    require(
        check_schedule(c) and validates_capture(c)
        and plan["predecessor"]["sha256"] == pool.sha(HERE / PREVIOUS)
        and plan["diagnosis"]["sha256"] == pool.sha(HERE / DIAGNOSIS)
        and prior["status"] == "early_knee_signal_without_complete_load_gain"
        and evidence["status"] == "observable_descent_precedes_rear_right_unloading"
        and evidence["next"] == plan["experiment"] == MAIN[:-5] and plan["pilot"] == ROUTE[:-5]
        and evidence["prospective_arrival"] == plan["declaration"]
        and plan["profiles"] == list(PROFILES) and plan["motors"] == [7, 6] and plan["starts"] == [0, 60]
        and plan["bodies"] == [2, 4, 19] and plan["powers"] == [0, 1]
        and plan["route_worlds"] == 12 and plan["main_worlds"] == plan["count"] == 84
        and plan["seed"] == 1061271 and plan["starts_m_s"] == [-.0045, .0045]
        and c["selection"] == phase.population.DEFAULT_SELECTION
        and c["maximum_trace_bytes_per_stream"] == 2**28,
        "Changed arrival evidence or schedule",
    )
    parent.validate(parent.declaration(c["mode"] == "route_ghost"))


def native(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def compare_request(row, profile, *, word=native):
    """Use the current request's actual incoming slew state. Do not roll forward a second command."""
    exchange = row["resolution_request"]
    p = exchange["provider_request"]
    t = row["outer_step"]
    policy = candidate(profile)
    require(
        p["state"]["semantic_step"] == p["command"]["valid_from_step"] == p["command"]["valid_through_step"] == t
        and p["provider_id"] == PROVIDER and p["expected_provider_version"] == VERSION
        and p["expected_model_id"] == profile["id"],
        "Stale arrival exchange",
    )
    sample = cue.measure(p["descriptor"], p["state"])
    observed = row["resolution"]["ordered_commands"][6]
    pose = p["deterministic_baseline"]["ordered_commands"]
    expected = [v["combined_canonical_target_velocity_rad_s"]*k
                for v, k in zip(pose, profile["ordered_coefficients"], strict=True)]
    limit = p["safety_envelope"]["ordered_actuator_limits"][6]
    require(
        limit["actuator_id"] == observed["actuator_id"] == action.MOTORS[6] == "rear_right_hip_motor"
        and limit["maximum_absolute_correction_rad_s"] == .25
        and limit["maximum_slew_per_step_rad_s"] == .02,
        "Unexpected hip envelope",
    )
    old = limit["previous_applied_correction_rad_s"]
    speed = pose[6]["maximum_target_speed_rad_s"]
    base = pose[6]["combined_canonical_target_velocity_rad_s"]
    bounded = min(.25, max(-.25, expected[6]))
    ordinary = min(old+.02, max(old-.02, bounded))
    target = word(max(-speed, min(speed, base + ordinary)))
    if t < 60:
        expected[7] = -.25
    active = "cue" in policy and sample["cue"]
    sign = policy["cue"]["sign"] if active else 0
    if active:
        expected[6] = .25 * sign
    response = exchange["provider_response"]
    orders = response["ordered_corrections"]
    require(
        response["provenance"]["provider_id"] == PROVIDER
        and [x["actuator_id"] for x in orders] == action.MOTORS
        and [x["canonical_velocity_delta_rad_s"] for x in orders] == expected
        and row["composition"]["host_mapping"]["canonical_to_host_velocity_sign"] == 1,
        "Unscheduled arrival request",
    )
    applied = word(row["native_targets"][6])
    return dict(
        tick=t, **sample, active=active, ordinary=target, actual=applied,
        applied=observed["applied_correction_rad_s"], previous=old, cap=observed["final_speed_clamped"],
        slew=observed["slew_clamped"], resolved=row["resolution"]["fallback_reason"] == "none",
        distinct=active and sign*(applied-target) > 0,
    )


def evidence(events, steps):
    require(type(steps) is int and steps in (108, 288)
            and [r["tick"] for r in events] == list(range(steps)), "Missing arrival samples")
    active = [r for r in events if r["active"]]
    for r in active:
        require(60 <= r["tick"] < 108 and r["cue"], "Mistimed hip response")
    first = active[0] if active else None
    last = active[-1]["tick"] if active else None
    return dict(
        first_tick=first and first["tick"], last_tick=last, decisions=len(active),
        first_direction=bool(first and first["distinct"]), all_resolved=bool(active) and all(e["resolved"] for e in active),
        started=bool(first and first["distinct"] and first["resolved"]),
        returned=last is not None and last+1 < steps and not events[last+1]["active"],
        active_ticks=[v["tick"] for v in active],
        capped=sum(r["cap"] for r in active), slew=sum(r["slew"] for r in active),
        sum_rad=math.fsum(v["applied"] for v in active)/120,
        same_history_delta_rad=math.fsum(v["actual"]-v["ordinary"] for v in active)/120,
    )


def coverage(folder, c, a):
    cells, speeds, names = panel(True)
    # Preserve the original knee route, full replay, slew, return, absent
    # controller, and identical initial-state checks. Add both cue signs.
    base = phase.parent.pulse_coverage(
        folder, c, a, (cells, speeds, names), PROFILES, phase.CHANNELS, PROVIDER, 12, 108,
    )
    report = a["contact_reactions"]
    require(
        report["samples_verified"] == a["native_rows_verified"] == 6480
        and not report["controller_input"] and not report["recovery_authority"]
        and len(report["cells"]) == len(c["cells"]) == 12
        and all(x["cell_id"] == k["cell_id"] and x["samples"] == 540
                for x, k in zip(report["cells"], c["cells"], strict=True)),
        "Incomplete arrival reaction coverage",
    )
    traces, initial, shapes = {i: [] for i in range(6, 12)}, {}, {}
    for batch in a["batches"]:
        root = folder / "native" / batch["batch_id"]
        ids = batch["cell_indices"]
        for idx, i in enumerate(ids):
            if i >= 6:
                model = json.loads((root / f"cell_{idx}/creature.json").read_bytes())
                shapes[i] = [model[k] for k in ("descriptor", "compiled", "model_xml", "spec")]
        with (root / "trace.jsonl").open("rb") as stream:
            for line in stream:
                z = json.loads(line)
                if z["step"] == 1:
                    initial[ids[z["cell"]]] = z
                if all(i in initial for i in ids):
                    break
        with (root / "controller.jsonl").open("rb") as stream:
            for line in stream:
                row = json.loads(line)
                i = ids[row["cell"]]
                if i in traces:
                    traces[i].append(compare_request(row, cells[i]["profile"]))
    for i in (6, 7):
        require(shapes[i] == shapes[i+4] and initial[i]["cell"] == initial[i+4]["cell"] == i%4,
                "Repeated knee geometry or slot changed")
        phase.parent.parent.parent.same_inputs(initial[i], initial[i+4])
    result = {names[i]["arm"]: evidence(traces[i], 108) for i in (8, 9)}
    require(all(x["started"] and x["all_resolved"] and x["returned"] for x in result.values()),
            "No signed cue delivery and handback")
    return dict(base, reactions=6480, matched_knee=2, hip=result)


def clock_ok(clock, tick, side):
    """At an aligned first trigger only hip 6 may move before the next prepared observation."""
    require(side in (-1, 1) and type(side) is int and clock["motor"] == 6, "Wrong arrival axis")
    keys = {"control", "target", "other", "prepared", "state", "force", "feet"}
    require(
        set(clock) == keys | {"motor", "direction"}
        and type(clock["direction"]) is int and clock["direction"] in (-1, 0, 1)
        and all(clock[k] is None or type(clock[k]) is int and 1 <= clock[k] <= 1440 for k in keys),
        "Wrong arrival clock",
    )
    if tick is None:
        return False
    require(type(tick) is int and 60 <= tick < 108, "Hip request outside cue period")
    t = tick*5+1
    return (
        t == clock["target"] == clock["control"] and clock["direction"] == side
        and all(clock[k] is None or clock[k] > t for k in ("other", "prepared"))
        and all(clock[k] is None or clock[k] >= t for k in ("force", "state", "feet"))
    )


def mechanism(current, refs):
    require(len(refs) == 5, "Missing arrival comparator")
    entries = [row["transfer"] for row in [current, *refs]]
    for r in entries:
        require(
            type(r["clean"]) is bool
            and type(r["load_run"]) is type(r["load_solves"]) is int
            and 0 <= r["load_run"] <= r["load_solves"] <= 240
            and math.isfinite(r["rear_ns"]) and r["rear_ns"] >= 0
            and bool(r["load_run"]) == bool(r["load_solves"]) == bool(r["rear_ns"]),
            "Invalid loaded interval",
        )

    def margin(key):
        here, a, b, c, d, opposite = [r[key] for r in entries]
        improvement = here - max(a, b, c, d, opposite)
        spread = max(abs(a-b), abs(c-d))
        return dict(margin=improvement, spread=spread, improves=improvement > spread)

    def miss(r):
        return r["first_miss"]["step"] if r["first_miss"] else 1441

    metrics = {key: margin(key) for key in ("load_run", "load_solves", "rear_ns")}
    stable = all(miss(current) >= miss(r) for r in refs[:4])
    clean = current["transfer"]["clean"]
    return dict(
        **metrics, clean=clean, no_earlier_miss=stable,
        improves=clean and stable and all(m["improves"] for m in metrics.values()),
    )


def grade(rows):
    cases = {}
    for row, assignment in zip(rows, panel(False)[2], strict=True):
        require(
            all(row[k] == v for k, v in assignment.items())
            and row["steps"] == row["reaction_samples"] == 1440 and row["decisions"] == 288
            and row["eligible"] is (not row["failure_codes"]) and row["eligible"] is (row["first_miss"] is None)
            and 0 <= row["early"]["tilt"] <= row["early"]["peak"] <= row["maximum_tilt_rad"] <= 3.142,
            "Unmatched arrival result",
        )
        k = tuple(assignment[tag] for tag in ("arm", "body", "condition", "start"))
        require(k not in cases, "Duplicate arrival member")
        cases[k] = row
    require(len(cases) == 84, "Incomplete arrival comparison")
    bodies = [2, 4, 19]
    cohort = [(b, p, t) for b in bodies for p in (0, 1) for t in (0, 1)]

    def pair(arm, body, power):
        return all(cases[arm, body, power, t]["eligible"] for t in (0, 1))

    passes = {a: [[b for b in bodies if pair(a, b, p)] for p in (0, 1)] for a in PROFILES}
    flips = {
        a: [list(key) for key in cohort if cases[a, *key]["eligible"] != cases[b, *key]["eligible"]]
        for a, b in (PROFILES[:2], PROFILES[3:5])
    }
    trials, confirm = {}, []
    for arm in PROFILES[3:]:
        test = arm in PROFILES[5:]
        reference = PROFILES[:5] if test else PROFILES[:3]
        protected = {(b, p) for b in bodies for p in (0, 1) if any(pair(a, b, p) for a in reference)}
        gains = [b for b in (2, 4) if (b, 1) not in protected and pair(arm, b, 0) and pair(arm, b, 1)]
        losses = [list(k) for k in sorted(protected) if not pair(arm, *k)]
        confirm.extend(dict(arm=arm, body=b) for b in gains)
        contrasts = []
        for b, p, t in cohort:
            current = cases[arm, b, p, t]
            clocks = current["first_differences"]
            require(set(clocks) == {"fixed27", "repeat"} and type(current["delivered"]) is bool,
                    "Incomplete knee time series")
            start = all(phase.evidence_first(edge, 0, -1) for edge in clocks.values())
            active = start and current["delivered"]
            detail = {}
            if test:
                side = -1 if arm == "cue_minus" else 1
                opposite = "cue_plus" if side < 0 else "cue_minus"
                observation = current["hip"]
                edges = current["hip_differences"]
                required = [*PROFILES[3:5], opposite]
                require(set(edges) == set(required), "Missing hip contrast")
                timings = [clock_ok(edges[k], observation["first_tick"], side) for k in required]
                matched = cases[opposite, b, p, t]["hip"]["first_tick"] == observation["first_tick"]
                active = bool(active and matched and all(timings) and observation["started"]
                              and observation["all_resolved"] and observation["returned"])
                refs = [cases[key, b, p, t] for key in ("fixed27", "repeat", *required)]
                detail = mechanism(current, refs)
            if p == 1 and b in (2, 4):
                contrasts.append(dict(body=b, start=t, active=active, **detail))
        delivery = all(r["active"] for r in contrasts)
        valid = delivery and not any(flips.values()) and not losses
        trials[arm] = dict(
            gains=gains, losses=losses, delivery=delivery, transfer=contrasts,
            priority=bool(gains and valid),
            mechanism=bool(test and valid and all(q["improves"] for q in contrasts)),
        )
    return dict(
        passing=passes, swaps=flips, profiles=trials, requires_confirmation=confirm,
        confirmed_gain=False, selection_benefit=False, adoption=False,
        physical_acceptance_authority=False, release_authority=False,
    )
