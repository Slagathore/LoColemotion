"""Begin the same restoration ramp on cue or after a 32-command wait."""

from io import BytesIO

import creature_lean_return_inputs as lean
import creature_neutral_return as original
from creature_wave_tail import Cell as Restored
from creature_batch import require
from creature_command_packet import encode
from creature_cycle_watch import Observer as Base, signals
from creature_feedback_session import Session
from creature_lean_return_inputs import HOST, label
from creature_lean_return_session import angle
from creature_plant_return_session import feet
from creature_reach_return_inputs import IMAGE
from creature_signed_inputs import parse
from creature_stride_transfer_measurement import measure as measured


SCHEMA = "locolemotion_wave_ramp_input_v1"
PROGRAMS = ("r7", "ramp", "neutral")
EARLIER = 1440
END = 2160
PILOT = 1560
EXTRA = (1440, 1559, 1620, 1799, 1800, 1980, 2159)


def schedule(route):
    for body, side, code, group in original.schedule(route):
        yield body, side, "ramp" if code == "v187" else code, group


def continuation(code, repeat):
    require(code in PROGRAMS, "Unexpected wave role")
    spec = original.continuation("v187" if code == "ramp" else code, repeat)
    if code == "ramp":
        spec.update(program=code, ramp_steps=64, response="ramp_on_alarm")
    return dict(spec, monitor_end=EARLIER, end_family="lateral_wave")


def predecessor(p):
    """Recover the signed opening independently of the new endpoint."""
    spec = p["continuation"]
    body, condition, arm, side = parse(p["assignment"]["cell_id"])
    code, group = spec["program"], spec["repetition"]
    steps = p["decisions"]
    require(p["schema_version"] == SCHEMA and p["controller_sha256"] == IMAGE and p["host"] == HOST
            and body in (2, 4) and (condition, arm) == (1, 7) and type(steps) is int
            and (steps == END or (body, group, steps) == (2, 0, PILOT))
            and p["cell_id"] == label(body, side, code, group)
            and "engine_sha256" not in p and "jolt_meter" not in p
            and encode(spec) == encode(continuation(code, group)), "Unbound restoration ramp")
    old = "v187" if code == "ramp" else code
    return dict(p, schema_version=original.SCHEMA, decisions=1200 if steps == PILOT else EARLIER,
                cell_id=label(body, side, old, group), continuation=original.continuation(old, group))


def packets(plan, rev, route, attempt, core):
    require(type(route) is bool and plan["route_steps"] == PILOT and plan["steps"] == END,
            "Wrong wave exposure")
    # Only regenerate the eight original preparation frames. No physics or previous state is reused.
    setup = original.packets(dict(plan, route_steps=1200, steps=EARLIER), rev, route, attempt, core)
    out = []
    for packet, (b, side, role, rep) in zip(setup, schedule(route), strict=True):
        full = dict(packet, schema_version=SCHEMA, decisions=PILOT if route else END,
                    cell_id=label(b, side, role, rep), continuation=continuation(role, rep))
        require(encode(predecessor(full)) == encode(packet), "Prepared wave history changed")
        out.append(full)
    return out


def variant(role, tick, fire):
    require(role in PROGRAMS and type(tick) is int and 0 <= tick < END
            and (fire is None or type(fire) is int and 522 <= fire < EARLIER), "Restoration clock")
    if role == "r7":
        return None
    if fire is not None and tick >= fire:
        return (role, fire)
    # No late invocation of the limited stride. A missed alarm is still recorded.
    return 187 if tick < EARLIER else None


def opposite(role, tick, fire):
    if role == "r7":
        return 187 if tick < EARLIER else None
    if fire is None or tick < fire:
        return None
    return variant("neutral" if role == "ramp" else "ramp", tick, fire)


class Cell(Restored):
    @staticmethod
    def select_command(opening, index, tick):
        if type(index) is tuple and index and index[0] == "ramp":
            require(type(opening) is int and opening == 7 and type(tick) is int and 0 <= tick < END
                    and len(index) == 2 and type(index[1]) is int
                    and 522 <= index[1] < EARLIER and index[1] <= tick,
                    "Invalid onset of the restoration ramp")
            # Include the alarm command, with no intervening hold.
            x = min(64, tick-index[1]+1) / 64.
            return "lateral_wave", x*x*(3.-2.*x)
        return Restored.select_command(opening, index, tick)


def probes(n, fire):
    require(type(n) is int and n in (PILOT, END), "Unexpected ramp duration")
    variant("r7", 0, fire)
    times = set(original.probes(n, fire)) | set(EXTRA)
    if fire is not None:
        times.update((fire+62, fire+64))
    return tuple(sorted(t for t in times if t < n))


class Observer(Base):
    schema = SCHEMA
    programs = PROGRAMS
    durations = (PILOT, END)

    def __init__(self, packet, stream):
        predecessor(packet)
        self.packet = packet
        self.last_frame = None
        super().__init__(packet, stream)

    def accept(self, frame, t, previous, digest):
        super().accept(frame, t, previous, digest)
        self.last_frame = frame


class RampSession(Session):
    def __init__(self, core, packet, observer):
        require(type(observer) is Observer and observer.packet is packet and observer.index == 0
                and packet["validate_only"] is False, "Unbound wave observer")
        self.core, self.packet, self.index = core, packet, 0
        self.monitor = observer
        self.code = packet["continuation"]["program"]
        old = predecessor(packet)
        self.controller = Cell(core, original.policy(old), seed=packet["seed"])
        try:
            lean.check_packet(original.origin(old), self.controller.creature, reach=True)
            self.controller.probes = probes(packet["decisions"], None)
        except BaseException:
            self.controller.close()
            raise

    def respond(self, s, ticket):
        t = self.index
        fire = self.monitor.rule.first[0]
        require(type(s["tick"]) is int and s["tick"] == t < self.packet["decisions"]
                and self.monitor.index == t+1 and self.monitor.last_frame is s
                and (fire is None or fire <= t), "Stale wave observation")
        require(self.controller.opening == 7 and self.controller.variant == variant(self.code, max(t-1, 0), fire),
                "Unexpected previous wave command")
        if fire == t:
            self.controller.probes = probes(self.packet["decisions"], fire)
        self.controller.variant = variant(self.code, t, fire)
        return super().respond(s, ticket)


def measure(folder, p, controls, core, samples):
    path = folder.parent / ("cycle-"+p["cell_id"]+".jsonl")
    require(folder.name == "motion-"+p["cell_id"] and folder.parent.name == p["attempt_id"]
            and path.resolve(strict=True) == path and len(samples) == p["decisions"]+1, "Changed wave journal")
    check = Observer(p, BytesIO())
    with path.open("rb") as stream:
        for t, (sample, line) in enumerate(zip(samples, stream, strict=True)):
            reading = delta = None
            if t < EARLIER:
                torso, = [b for b in sample["snapshot"]["ordered_bodies"] if b["body_id"] == "torso"]
                trigger = check.watch.observe(t, angle(torso["orientation_xyzw"]))
                if check.reference or trigger is None or t <= trigger:
                    reading = signals(sample, check.mass)
                    delta = check.rule.accept(t, reading)
            sites = [i for i, present in enumerate(feet(sample)) if present]
            require(line == encode([t, sample["consumed_reply_sha256"], sites, reading, delta,
                                    check.rule.first, check.watch.alert])+b"\n", "Changed wave warning evidence")
    cue = check.rule.first[0]
    role = p["continuation"]["program"]
    result = measured(p, controls, core, original.policy(predecessor(p)), variant(role, 0, cue),
                      cue=cue, tail=True)
    result["alert"] = cue
    return result
