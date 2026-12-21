"""Compare equal-duration rear knee pulses at two fixed onsets."""

import math

import creature_grounded_action as ground
import creature_post_worker as pool
import creature_pulse_return as parent
from creature_batch import require
from creature_gait_schedule import HERE, action, population, read

ROUTE = "creature_knee_phase_route_v1.json"
MAIN = "creature_knee_phase_v1.json"
PREVIOUS = "creature_ground_diagonal_result_v1.json"
PLAN = "creature_knee_phase_design_v1.json"
WIDTH = 4
TEST = ("knee-phase", "test_creature_knee_phase", 44)
GATES = [*ground.GATES, TEST]
PROVIDER = "creature_knee_phase"
VERSION = "untrained_knee_phase_v1"
KIND = "bounded_creature_knee_phase_v1"
CHANNELS = {"immediate": [7], "later": [7]}
PROFILES = (
    "fixed27", "repeat", "baseline", "immediate_minus", "immediate_plus", "later_minus", "later_plus",
)
TEMPLATES = {
    True: (ground.ROUTE, "f0b0d7c801c11e7b527ed456e6b795acef4a090151e3558a2726192cdce6ed67"),
    False: (ground.MAIN, "7dd919b3c940cfaf4ee9de6143c2e4bc62bf654335ad277d97c07c4b43b293e4"),
}


def dependencies():
    return ground.dependencies() + [
        HERE / p
        for p in (
            ROUTE,
            MAIN,
            PLAN,
            PREVIOUS,
            "creature_grounded_action_native_result_v1.json",
            "creature_ground_release_result_v1.json",
            "creature_knee_phase.py",
            "test_creature_knee_phase.py",
        )
    ]


def candidate(value):
    require(isinstance(value, dict) and "pulse" in value, "Missing pulse")
    raw = {k: v for k, v in value.items() if k != "pulse"}
    base = action.base.profile(raw)
    spec = value["pulse"]
    require(base["factor"] == 0 and base["id"] in PROFILES[3:], "Stance identity")
    shape, sign = base["id"].split("_")[:2]
    start = 12 if shape == "later" else 0
    require(
        isinstance(spec, dict)
        and spec == dict(channel=shape, polarity=-1 if sign == "minus" else 1, start=start, stop=start+60)
        and type(spec["polarity"]) is int
        and type(spec["start"]) is int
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
        "single rear knee pulse in the declared activity window",
        start=value["pulse"]["start"],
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
        channel, sign = name.split("_")
        start = 12 if channel == "later" else 0
        profiles.append(
            candidate(
                dict(
                    original,
                    id=name,
                    pulse=dict(
                        channel=channel,
                        polarity=-1 if sign == "minus" else 1,
                        start=start,
                        stop=start+60,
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
            layout += [(3, 1, 0), (4, 1, 1)]
            layout += [(i, 1, t) for i in (5, 6) for t in (0, 1)]
        else:
            sequence = [0, 1, 2] + ([3, 4, 5, 6] if b == 2 else [6, 5, 4, 3])
            layout = [
                (i, p, t) for i in sequence for p in (0, 1) for t in ((0, 1) if (b + p) % 2 else (1, 0))
            ]
        for i, p, t in layout:
            profile = profiles[i]
            ident = f"knee_{b}_{p}_{i}_{t}"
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
        pool.sha(HERE / PLAN) == "0777fc6c4c7d65d43aee7f741af9e97a8cea60067b77ededb507d0b151d9a890",
        "Changed single-motor design",
    )
    return read(PLAN)


def declaration(route):
    base, digest = TEMPLATES[route]
    require(pool.sha(HERE / base) == digest, "Pulse template drift")
    c = read(base)
    del c["grounded_action"]
    plan = design()
    cells, speeds, _ = panel(route)
    c["production_entrypoints"].append("sdk/discovery/creature_knee_phase.py")
    c["safety_controls"].append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c["decision"].update(design=PLAN, stop=plan["stop"])
    c["ledger_scope"]["question_class"] = "development" if route else "finite decision"
    c.update(
        campaign_id=(ROUTE if route else MAIN)[:-5],
        purpose=plan["question"],
        study="knee_phase_v1",
        cells=cells,
        initial_lateral_velocities_m_s=speeds,
        seed=plan["seed"],
        outer_steps=74 if route else 288,
        knee_phase=plan,
        predecessor=plan["predecessor"],
        post_worker=settings(route),
        coverage=[
            "unchanged and absent controls",
            "both signs of the immediate and later knee pulse",
            "return to the profile 27 proposal at tick 60 or 72",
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
        and c["study"] == "knee_phase_v1"
        and c["campaign_id"] + ".json" == (ROUTE if route else MAIN)
        and c["capture_mode"] == "full"
        and c["batch_partition"] == "body_shape"
        and c["maximum_reader_wall_seconds"] == (900 if route else 3600)
        and c["maximum_worlds_per_batch"] == WIDTH
        and "admission" not in c
        and c["outer_steps"] == (74 if route else 288)
        and pool.same_bits(c.get("post_worker"), settings(route))
        and read(PLAN) == c["knee_phase"]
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
        and prior["status"] == "left_offset_smaller_but_persistent"
        and prior["cases"] == 108
        and prior["prospective_timing"] == plan["declaration"]
        and all(pool.sha(HERE / item["path"].split("/")[-1]) == item["sha256"] for item in plan["antecedents"])
        and prior["world_build_count"] == 0
        and not prior["release_authority"]
        and plan["profiles"] == list(PROFILES)
        and plan["starts_m_s"] == [-0.0045, 0.0045]
        and plan["motors"] == [7]
        and plan["starts"] == [0, 12] and plan["count"] == 60
        and plan["seed"] == 1061261
        and c["selection"] == population.DEFAULT_SELECTION
        and c["maximum_trace_bytes_per_stream"] == 2**28
        and len(c["cells"]) == (12 if route else 84),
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



def evidence_first(clock, start, polarity):
    """Resolve precedence in solver time. A command precedes its own post-solve state."""
    required = {"control","target","other","prepared","state","force","feet"}
    require(
        set(clock) == required | {"motor","direction"}
        and clock["motor"] == 7 and clock["direction"] in (-1,0,1)
        and all(clock[k] is None or type(clock[k]) is int and 1<=clock[k]<=1440 for k in required),
        "Invalid phase onset",
    )
    t = clock["target"]
    return bool(
        t and t==clock["control"] and (t-1)%5==0 and 5*start < t <= 5*(start+60)
        and clock["direction"]==polarity
        and all(clock[k] is None or clock[k]>t for k in ("prepared","other"))
        and all(clock[k] is None or clock[k]>=t for k in ("state","feet","force"))
    )


def timing_effect(later, immediate, fixed, repeat):
    """Two fixed prepared observations, with solved tilt kept on a separate clock."""
    rows=(later,immediate,fixed,repeat)
    times=[v["first_miss"]["step"] if v["first_miss"] else 1441 for v in rows]
    entries=[]
    for position,tick in enumerate((59,71)):
        tilt=[r["timed_tilt"][position] for r in rows]
        require(all(math.isfinite(q) and 0<=q<=r["maximum_tilt_rad"]
                    for r,q in zip(rows,tilt,strict=True)), "Invalid timed tilt")
        offsets=[r["offsets"][position] for r in rows]
        require(all(v is None or math.isfinite(v) for v in offsets), "Invalid measured diagonal")
        measured=None not in offsets and min(times)>5*(tick+1)
        gap=offsets[1]-offsets[0] if measured else None
        noise=abs(offsets[2]-offsets[3]) if measured else None
        entries.append(dict(
            tick=tick, solve=5*(tick+1), tilt_reduction=tilt[1]-tilt[0], tilt_spread=abs(tilt[3]-tilt[2]),
            offset_reduction_m=gap,offset_spread_m=noise,measured=measured,
            improves=measured and gap>noise and tilt[1]-tilt[0]>abs(tilt[3]-tilt[2]),
        ))
    peak=immediate["early"]["peak"]-later["early"]["peak"]
    return dict(samples=entries,peak_reduction=peak,no_earlier_failure=times[0]>=times[1],
                improves=peak>0 and times[0]>=times[1] and all(c["improves"] for c in entries))


def grade(rows):
    keys, passed, swaps, tests = parent.compare_signed(rows, panel(False)[2], PROFILES)
    impaired = [(b,t) for b in (2,4) for t in (0,1)]
    immediate_set = {(b,p) for arm in PROFILES[3:5] for p in (0,1) for b in passed[arm][p]}
    exposed = []
    for name, check in tests.items():
        mode, sense = name.split("_")
        rival = mode + ("_plus" if sense=="minus" else "_minus")
        matched = ("immediate_" if mode=="later" else "later_") + sense
        start = 12 if mode=="later" else 0
        direction = -1 if sense=="minus" else 1
        delivered = []
        for body,t in impaired:
            test=keys[name,body,1,t]
            moments=test["first_differences"]
            require(set(moments)=={"fixed27","repeat",rival,matched}
                    and type(test["delivered"]) is bool, "Missing signed change")
            controls = [evidence_first(moments[k], start, direction) for k in ("fixed27","repeat",rival)]
            # In a whole-policy comparison, the first difference is at the
            # immediate pulse. The later one has no causal credit yet.
            before=evidence_first(moments[matched],0,-direction if start else direction)
            delivered.append(dict(body=body,start=t,intervened=test["delivered"] and all(controls),timing=before))
        check.update(
            delivery=delivered,mechanism=check["early_signal"] and all(v["intervened"] for v in delivered),
            screen_priority=check.pop("priority"),
            screened_before=[b for b in check["gains"] if b in passed[matched][1] and b in passed[matched][0]],
        )
        exposed.extend((name,b) for b in check["gains"])

    for name in PROFILES[5:]:
        peer=name.replace("later","immediate")
        test=tests[name]
        paired=[]
        for i,(b,t) in enumerate(impaired):
            shift=timing_effect(*(keys[a,b,1,t] for a in (name,peer,"fixed27","repeat")))
            actual=all(tests[k]["delivery"][i]["intervened"] and tests[k]["delivery"][i]["timing"]
                       for k in (name,peer))
            paired.append(dict(body=b,start=t,precedence=actual,**shift))
        new=[b for b in test["gains"] if b not in test["screened_before"]]
        lost=[list(v) for v in sorted(immediate_set) if v[0] not in passed[name][v[1]]]
        preserved = not (lost or swaps or test["losses"])
        active = all(c["precedence"] for c in paired)
        mechanism = active and all(c["improves"] for c in paired)
        test.update(
            phase_gains=new, immediate_losses=lost, timing=paired, preserved=preserved,
            phase_priority=bool(preserved and active and new), timing_mechanism=mechanism,
            timing_priority=preserved and mechanism,
        )
    return dict(
        passing=passed, swaps=[list(s) for s in swaps], profiles=tests,
        requires_confirmation=[dict(arm=arm,body=b) for arm,b in exposed],
        confirmed_gain=False,selection_benefit=False,adoption=False,
        physical_acceptance_authority=False,release_authority=False,
    )
