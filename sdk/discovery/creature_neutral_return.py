"""One measured loss of forward speed triggers a neutral interval and a smooth return."""

from creature_batch import require
from creature_command_packet import encode
from creature_cycle_watch import Observer as Original
from creature_feedback_session import Session
from creature_lean_return_inputs import HOST, label
import creature_lean_return_inputs as old
from creature_reach_return_inputs import IMAGE
from creature_signed_inputs import parse
from creature_stride_repeat_action import Cell as Prior


SCHEMA = "locolemotion_neutral_return_input_v1"
PROGRAMS = ("r7", "v187", "neutral")
NEUTRAL = 32
RAMP = 64
OFFSETS = (0, 1, 12, 31, 32, 63, 94, 95, 96)


def schedule(route):
    require(type(route) is bool, "Expected a role")
    for body, side, code, group in old.schedule(route):
        yield body, side, "neutral" if code == "return" else code, group


def continuation(code, repeat):
    require(code in PROGRAMS and type(repeat) is int and repeat in (0, 1), "Invalid neutral role")
    return dict(program=code, repetition=repeat, first_tick=181,
                family="lateral_wave" if code == "r7" else "discovery_stride_260_420_9",
                monitor_from=520, lag=360 if code == "r7" else 260, speed_loss_m_s=.2, run_length=3,
                stop_tilt_rad=.2, neutral_steps=NEUTRAL if code == "neutral" else 0,
                ramp_steps=RAMP if code == "neutral" else 0,
                response="neutral_then_wave" if code == "neutral" else "observe")


def origin(p):
    spec = p["continuation"]
    b, _, _, side = parse(p["assignment"]["cell_id"])
    code, group = spec["program"], spec["repetition"]
    require(p["schema_version"] == SCHEMA and p["controller_sha256"] == IMAGE and p["host"] == HOST
            and encode(spec) == encode(continuation(code, group))
            and p["cell_id"] == label(b, side, code, group), "Wrong neutral intervention")
    prior = "return" if code == "neutral" else code
    return dict(p, schema_version=old.SCHEMA, cell_id=label(b, side, prior, group),
                continuation=old.continuation(prior, group))


def policy(p):
    return old.policy(origin(p))


def packets(plan, rev, route, attempt, core):
    # Reuse only the signed setup, impairment and memory initialization.
    earlier = old.build_packets(plan, rev, route, attempt, core, reach=True)
    built = []
    for record, (b, side, arm, group) in zip(earlier, schedule(route), strict=True):
        p = dict(record, schema_version=SCHEMA, cell_id=label(b, side, arm, group),
                 continuation=continuation(arm, group))
        require(encode(origin(p)) == encode(record), "Neutral start mismatch")
        built.append(p)
    return built


def variant(code, tick, fire):
    require(code in PROGRAMS and type(tick) is int and 0 <= tick < 1440
            and (fire is None or type(fire) is int and 522 <= fire < 1440), "Invalid neutral clock")
    if code == "r7":
        return None
    if code == "neutral" and fire is not None and tick >= fire:
        return ("neutral", fire)
    return 187


class Cell(Prior):
    @staticmethod
    def select_command(opening, index, tick):
        require(type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < 1440,
                "Invalid neutral schedule")
        if index is None or type(index) is int and index == 187:
            return Prior.select_command(opening, index, tick)
        require(type(index) is tuple and len(index) == 2 and index[0] == "neutral"
                and type(index[1]) is int and 522 <= index[1] <= tick, "Bad neutral transition")
        # Change both stance and swing on the running clock. No controller reset.
        age = tick - index[1]
        x = min(RAMP, max(0, age + 1 - NEUTRAL)) / RAMP
        return "lateral_wave", x*x*(3.-2.*x)


def probes(n, fire):
    return tuple(sorted({t for t in Prior.probes if t < n} |
                        ({fire+i for i in OFFSETS if fire+i < n} if fire is not None else set())))


class Observer(Original):
    schema = SCHEMA
    programs = PROGRAMS

    def __init__(self, packet, stream):
        origin(packet)
        self.packet = packet
        super().__init__(packet, stream)
        self.last_frame = None

    def accept(self, frame, t, previous, digest):
        super().accept(frame, t, previous, digest)
        self.last_frame = frame


class NeutralSession(Session):
    def __init__(self, core, packet, observer):
        require(type(observer) is Observer and observer.packet is packet and observer.index == 0
                and packet["validate_only"] is False, "Missing neutral observer")
        self.core, self.packet, self.index = core, packet, 0
        self.monitor = observer
        self.code = packet["continuation"]["program"]
        self.controller = Cell(core, policy(packet), seed=packet["seed"])
        try:
            old.check_packet(origin(packet), self.controller.creature, reach=True)
            self.controller.probes = probes(packet["decisions"], None)
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        t = self.index
        fire = self.monitor.rule.first[0]
        require(type(s["tick"]) is int and s["tick"] == t < self.packet["decisions"]
                and self.monitor.index == t+1 and self.monitor.last_frame is s
                and (fire is None or fire <= t), "Stale neutral input")
        require(self.controller.opening == 7 and self.controller.variant == variant(self.code, max(t-1, 0), fire),
                "Unexpected pre-command memory")
        if fire == t:
            self.controller.probes = probes(self.packet["decisions"], fire)
            self.controller.variant = variant(self.code, t, fire)
        return super().respond(s, ticket)


def recorded_clock(folder, p, samples):
    path = folder.parent / ("cycle-"+p["cell_id"]+".jsonl")
    require(folder.name == "motion-"+p["cell_id"] and folder.parent.name == p["attempt_id"]
            and path.resolve(strict=True) == path and len(samples) == p["decisions"]+1, "Changed neutral journal")
    from io import BytesIO
    check = Observer(p, BytesIO())
    # Recompute the causal alert from saved states. The independent reader
    # separately checks every byte link, speed, angle, site and clock.
    from creature_cycle_watch import signals
    from creature_lean_return_session import angle
    from creature_plant_return_session import feet
    with path.open("rb") as stream:
        for t, (sample, line) in enumerate(zip(samples, stream, strict=True)):
            reading = delta = None
            if t < p["decisions"]:
                torso, = [b for b in sample["snapshot"]["ordered_bodies"] if b["body_id"] == "torso"]
                trigger = check.watch.observe(t, angle(torso["orientation_xyzw"]))
                if check.reference or trigger is None or t <= trigger:
                    reading = signals(sample, check.mass)
                    delta = check.rule.accept(t, reading)
            sites = [i for i, present in enumerate(feet(sample)) if present]
            require(line == encode([t, sample["consumed_reply_sha256"], sites, reading, delta,
                                    check.rule.first, check.watch.alert])+b"\n", "Changed alert evidence")
    return check.rule.first[0]


def measure(folder, p, controls, core, samples):
    from creature_stride_transfer_measurement import measure as measured
    cue = recorded_clock(folder, p, samples)
    arm = p["continuation"]["program"]
    base = variant(arm, 0, cue)
    outcome = measured(p, controls, core, policy(p), base, cue=cue, neutral=True)
    outcome["alert"] = cue
    return outcome


def response(result, series, limit):
    cases = []
    for match in result["matched"]:
        key = match["cells"][2]
        origin, cue = match["alerts"][0], match["common"]
        active = series[key]["position"]
        require(len(active) == limit+1, "Missing distance record")
        usable = match["identified"] and origin is None and cue is not None and cue+96 < limit
        if usable:
            distance = active[limit][0]-active[cue+96][0]
            during = active[cue+32][0]-active[cue][0]
            complete = active[cue+96][0]-active[cue+32][0]
        else:
            distance = during = complete = None
        cases.append(dict(cell=key, covered=usable, neutral_m=during, ramp_m=complete,
                          tail_m=distance, positive_tail=usable and distance > 0.))
    return cases


def decision(packets, observed, signals, route):
    from creature_lean_return_comparison import decision as score
    require(all(p["schema_version"] == SCHEMA for p in packets), "Crossed neutral plan")
    result = score(packets, observed, signals, route, neutral=True)
    cases = response(result, signals, 1200 if route else 1440)
    repeated = all(all(v is None for v in row["first"].values())
                   for row in result["comparisons"] if row["comparison"] == "copies")
    sequence = all(row["covered"] for row in cases)
    result["route_ready"] = result["route_ready"] and sequence
    lead = (None if route else result["all_delivered"] and sequence and repeated
            and result["assessment"]["finite_lead"] and all(row["positive_tail"] for row in cases))
    return dict(result, resumption=cases, coverage=sequence, copies_agree=None if route else repeated,
                neutral_lead=lead, walking_authority=False)
