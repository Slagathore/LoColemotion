"""Isolate three motors during the same original first-stance pulse."""

import creature_post_worker as pool
import creature_pulse_return as parent
from creature_batch import require
from creature_gait_schedule import HERE, action, population, read

ROUTE = "creature_grounded_action_route_v1.json"
MAIN = "creature_grounded_action_v1.json"
PREVIOUS = "creature_hip_demand_result_v1.json"
PLAN = "creature_grounded_action_design_v1.json"
WIDTH = 4
TEST = ("grounded-action", "test_creature_grounded_action", 31)
GATES = [*parent.GATES, TEST]
PROVIDER = "creature_grounded_action"
VERSION = "untrained_grounded_action_v1"
KIND = "bounded_creature_grounded_action_v1"
CHANNELS = {"frontknee": [1], "rearhip": [6], "rearknee": [7]}
PROFILES = (
    "fixed27",
    "repeat",
    "baseline",
    "frontknee_minus",
    "frontknee_plus",
    "rearhip_minus",
    "rearhip_plus",
    "rearknee_minus",
    "rearknee_plus",
)
TEMPLATES = {
    True: (parent.ROUTE, "d51b57b77eab5f6ce9f30ab4dc996c363e5d91ef369dd5fa721fe1ba1e045541"),
    False: (parent.MAIN, "b4b9ad026e1b275871ace90509db756597de0f2600747160c7e48afc23775bfb"),
}


def dependencies():
    return parent.dependencies() + [
        HERE / p
        for p in (
            ROUTE,
            MAIN,
            PLAN,
            PREVIOUS,
            "creature_grounded_action.py",
            "test_creature_grounded_action.py",
        )
    ]


def candidate(value):
    require(isinstance(value, dict) and "pulse" in value, "Missing pulse")
    raw = {k: v for k, v in value.items() if k != "pulse"}
    base = action.base.profile(raw)
    spec = value["pulse"]
    require(base["factor"] == 0 and base["id"] in PROFILES[3:], "Stance identity")
    shape, sign = base["id"].split("_")[:2]
    stop = 60
    require(
        isinstance(spec, dict)
        and spec == dict(channel=shape, polarity=-1 if sign == "minus" else 1, stop=stop)
        and type(spec["polarity"]) is int
        and type(spec["stop"]) is int,
        "Stance pulse fields",
    )
    return dict(base, pulse=spec.copy())


def proposal(core, request, value):
    return parent.bounded_action(
        core,
        request,
        candidate(value),
        PROVIDER,
        VERSION,
        KIND,
        CHANNELS,
        "one grounded motor within the declared walking support",
    )


class Cell(action.base.CreatureController):
    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        require(phase_mode == "clocked", "Pulse clock")
        value = declaration["profile"]
        self.active = "pulse" in value
        if self.active:
            value = candidate(value)
            declaration = dict(declaration, profile={k: v for k, v in value.items() if k != "pulse"})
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
    spec = read(parent.parent.parent.source.SOURCE)["population_spec"]
    (original,) = [r for r in spec["profiles"] if r["id"] == "joint_population_27"]
    (absent,) = [r for r in spec["profiles"] if r["factor"] is None]
    profiles = [original, original, absent]
    for name in PROFILES[3:]:
        channel, sign = name.split("_")[:2]
        profiles.append(
            candidate(
                dict(
                    original,
                    id=name,
                    pulse=dict(
                        channel=channel,
                        polarity=-1 if sign == "minus" else 1,
                        stop=60,
                    ),
                )
            )
        )
    cells = []
    speeds = []
    names = []
    for b in [2] if route else [2, 4, 19]:
        # Preserve both local slots and power order across the two controls.
        if route:
            layout = [(i, 1, t) for i in (0, 2, 1) for t in (0, 1)]
            layout += [(i, 1, (i - 3) % 2) for i in range(3, 9)]
        else:
            sequence = [0, 1, 2] + ([3, 4, 5, 6, 7, 8] if b == 2 else [8, 7, 6, 5, 4, 3])
            layout = [
                (i, p, t) for i in sequence for p in (0, 1) for t in ((0, 1) if (b + p) % 2 else (1, 0))
            ]
        for i, p, t in layout:
            profile = profiles[i]
            ident = f"grounded_{b}_{p}_{i}_{t}"
            cells.append(
                dict(
                    cell_id=ident,
                    descriptor=spec["descriptors"][b],
                    profile=profile,
                    motor_effectiveness=spec["conditions"][p]["motor_effectiveness"],
                )
            )
            speeds.append((-0.0045, 0.0045)[t])
            names.append(
                dict(cell_id=ident, body=b, condition=p, start=t, arm=PROFILES[i], profile_id=profile["id"])
            )
    return cells, speeds, names


def settings(route):
    return dict(
        width=2,
        assignment="alternating_complete_batches",
        serial_reference=route,
        protocol_sha256=pool.sha(HERE / PLAN),
        evidence_sha256=pool.sha(pool.BASIS),
    )


def design():
    require(
        pool.sha(HERE / PLAN) == "93dd52f30c648fcfa4a0c2f1d5105e504f70e97585d1152e56f4af5478b4599a",
        "Changed single-motor design",
    )
    return read(PLAN)


def declaration(route):
    base, digest = TEMPLATES[route]
    require(pool.sha(HERE / base) == digest, "Pulse template drift")
    c = read(base)
    del c["pulse_return"]
    plan = design()
    cells, speeds, _ = panel(route)
    c["production_entrypoints"].append("sdk/discovery/creature_grounded_action.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c["decision"].update(design=PLAN, stop=plan["stop"])
    c["ledger_scope"]["question_class"] = "development" if route else "finite decision"
    c.update(
        campaign_id=(ROUTE if route else MAIN)[:-5],
        purpose=plan["question"],
        study="grounded_action_v1",
        cells=cells,
        initial_lateral_velocities_m_s=speeds,
        seed=plan["seed"],
        outer_steps=74 if route else 288,
        grounded_action=plan,
        predecessor=plan["predecessor"],
        post_worker=settings(route),
        coverage=[
            "unchanged and absent controls",
            "six signed single-motor changes",
            "return to profile 27 at tick 60",
            "original paired power and start screen"
            if not route
            else "weak body 2 with fixed repeats in matching slots",
        ],
    )
    return c


def check_schedule(c):
    route = c["mode"] == "route_ghost"
    require(
        c["mode"] in ("route_ghost", "development_discovery")
        and c["study"] == "grounded_action_v1"
        and c["campaign_id"] + ".json" == (ROUTE if route else MAIN)
        and c["capture_mode"] == "full"
        and c["batch_partition"] == "body_shape"
        and c["maximum_reader_wall_seconds"] == (900 if route else 3600)
        and c["maximum_worlds_per_batch"] == WIDTH
        and "admission" not in c
        and c["outer_steps"] == (74 if route else 288)
        and pool.same_bits(c.get("post_worker"), settings(route))
        and read(PLAN) == c["grounded_action"]
        and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
        "Unbound single-motor replay",
    )
    return True


def validate(c):
    route = c["mode"] == "route_ghost"
    expected = declaration(route)
    # Expansion adds the total contact capacity after input validation.
    if "naconmax" in c:
        expected["naconmax"] = len(expected["cells"]) * expected["naconmax_per_world"]
    require(pool.same_bits(c, expected) and check_schedule(c), "Single-motor declaration drift")
    prior = read(PREVIOUS)
    plan = design()
    require(
        pool.sha(HERE / PREVIOUS) == plan["predecessor"]["sha256"]
        and prior["grounded_candidates"] == [1, 6, 7]
        and len(prior["critical"]) == 8
        and prior["drive_screen"] == dict(drive=True, brake=False)
        and prior["world_build_count"] == 0
        and not prior["release_authority"]
        and plan["profiles"] == list(PROFILES)
        and plan["starts_m_s"] == [-0.0045, 0.0045]
        and plan["motor_indices"] == {k: v[0] for k, v in CHANNELS.items()}
        and plan["seed"] == 1061261
        and c["selection"] == population.DEFAULT_SELECTION
        and c["maximum_trace_bytes_per_stream"] == 2**28
        and len(c["cells"]) == (12 if route else 108),
        "Wrong demand evidence or acted channel",
    )
    predecessor = parent.parent.parent
    budget = read(predecessor.PREVIOUS)["storage"]
    predecessor.capacity(budget)
    size = budget["reconstruction"]["maxima"]
    projected = max(
        size["controller"] + 2048, size["readback"] + 2048, size["timing"] + 256, 5 * (size["trace"] + 256)
    )
    require(projected * WIDTH * 288 < 0.96 * 2**28, "Single-motor capture capacity")


def coverage(folder, c, a):
    return parent.pulse_coverage(folder, c, a, panel(True), PROFILES, CHANNELS, PROVIDER, 12, 74)


def grade(rows):
    keys, passed, swaps, tests = parent.compare_signed(rows, panel(False)[2], PROFILES)
    for name, assessment in tests.items():
        (motor,) = CHANNELS[name.split("_")[0]]
        witnesses = []
        for body in (2, 4):
            for start in (0, 1):
                r = keys[name, body, 1, start]
                clocks = r["first_differences"]
                require(
                    set(clocks) == {"fixed27", "repeat"} and type(r["delivered"]) is bool,
                    "Missing control contrast",
                )
                usable = r["delivered"]
                for v in clocks.values():
                    require(
                        v["motor"] == motor
                        and all(
                            q is None or type(q) is int and 1 <= q <= 1440
                            for k, q in v.items()
                            if k != "motor"
                        ),
                        "Invalid onset",
                    )
                    first = v["target"]
                    # Control is issued before the post-solve state at that sample.
                    usable &= (
                        first is not None
                        and first <= 300
                        and first == v["control"]
                        and (v["prepared"] is None or first < v["prepared"])
                        and all(v[k] is None or first <= v[k] for k in ("force", "feet", "state"))
                    )
                witnesses.append(dict(body=body, start=start, intervened=usable))
        assessment.update(
            delivery=witnesses,
            mechanism=assessment["early_signal"] and all(x["intervened"] for x in witnesses),
        )
    return dict(
        passing=passed,
        swaps=[list(x) for x in swaps],
        profiles=tests,
        confirmed_gain=False,
        selection_benefit=False,
        adoption=False,
    )
