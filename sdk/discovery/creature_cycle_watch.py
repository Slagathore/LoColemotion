"""A read-only cycle comparison on live Rapier frames, before the next reply."""

from collections import deque
import hashlib
import math

from creature_batch import require
from creature_command_packet import encode
from creature_lean_return_session import Watch, angle
from creature_plant_return_session import feet
from creature_reach_return_inputs import IMAGE, PROGRAMS, SCHEMA


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def weights(morphology):
    ids = morphology["ordered_body_ids"]
    bodies = morphology["morphology_spec"]["bodies"]
    mass = [b["mass_kg"] for b in bodies]
    require(len(set(ids)) == len(ids) == 9 and ids[0] == "torso" and ids == [b["body_id"] for b in bodies]
            and all(number(x) and x > 0 for x in mass)
            and abs(math.fsum(mass) - morphology["total_mass_kg"]) < 1.e-10
            and all(b["center_of_mass_local_m"] == dict(x=0., y=0., z=0.) for b in bodies),
            "Unexpected warning mass model")
    return dict(zip(ids, mass, strict=True))


def signals(sample, mass):
    states = sample["stability"]["ordered_body_states"]
    require([s["body_id"] for s in states] == list(mass), "Changed stability order")
    velocities = [s["twist_world"]["linear_velocity_m_s"] for s in states]
    require(all(set(v) == set("xyz") and all(number(x) for x in v.values()) for v in velocities),
            "Invalid velocity")
    orientation = states[0]["pose_world"]["orientation_xyzw"]
    require(set(orientation) == set("xyzw") and all(number(x) for x in orientation.values()),
            "Invalid cycle orientation")
    norm = math.hypot(*orientation.values())
    require(abs(norm - 1.) <= .0001, "Nonunit cycle orientation")
    x, y, z, w = (orientation[k]/norm for k in "xyzw")
    # Horizontal right is the XZ projection of torso local Z. Rotate it toward forward.
    right_x, right_z = 2.*(x*z + w*y), 1.-2.*(x*x + y*y)
    horizontal = math.hypot(right_x, right_z)
    require(horizontal > .6, "Indeterminate heading in warning window")
    total = math.fsum(mass.values())
    vx, vz = (math.fsum(m*v[k] for m, v in zip(mass.values(), velocities, strict=True))/total for k in "xz")
    forward = (right_z*vx-right_x*vz)/horizontal
    nose = math.asin(max(-1., min(1., 2.*(x*y+w*z))))
    require(number(forward) and number(nose), "Invalid cycle signal")
    return forward, nose


class Cycle:
    """The lag buffer stores exactly one cycle. It cannot inspect a deadline."""

    def __init__(self, lag):
        require(type(lag) is int and lag in (260, 360), "Unregistered cycle")
        self.index = 0
        self.before = deque(maxlen=lag)
        self.run = [0]*3
        self.first = [None]*3

    def accept(self, tick, reading):
        require(type(tick) is int and tick == self.index < 1440 and len(reading) == 2
                and all(number(x) for x in reading), "Missing or invalid cycle frame")
        delta = None
        if tick >= 520:
            earlier, (speed, nose) = self.before[0]
            require(earlier == tick-self.before.maxlen, "Wrong cycle age")
            loss, rise = speed-reading[0], reading[1]-nose
            require(number(loss) and number(rise), "Nonfinite cycle difference")
            delta = [loss, rise]
            a, b = loss > .2, rise > .1
            for i, crossed in enumerate((a, b, a and b)):
                self.run[i] = self.run[i]+1 if crossed else 0
                if self.run[i] == 3 and self.first[i] is None:
                    self.first[i] = tick
        self.before.append((tick, tuple(reading)))
        self.index += 1
        return delta


class Observer:
    """Record the measured comparison before the controller is allowed to reply."""

    schema = SCHEMA
    programs = PROGRAMS
    durations = (1200, 1440)

    def __init__(self, packet, output):
        role = packet["continuation"]["program"]
        require(packet["schema_version"] == self.schema and packet["controller_sha256"] == IMAGE
                and packet["host"] == "rapier_parry" and packet["frequency"] == 120
                and packet["decisions"] in self.durations and packet["validate_only"] is False
                and role in self.programs and output.tell() == 0, "Invalid warning role")
        self.steps = packet["decisions"]
        # Later observations cannot create a warning beyond the original decision window.
        self.watched = min(self.steps, 1440)
        self.reference = role == "r7"
        self.index = 0
        self.mass = weights(packet["morphology"])
        self.watch = Watch()
        self.rule = Cycle(360 if self.reference else 260)
        self.output = output

    def accept(self, frame, t, previous, digest):
        require(type(t) is type(frame["tick"]) is int and self.index == t == frame["tick"] <= self.steps
                and digest == frame["consumed_reply_sha256"]
                and ((t == 0 and previous is None and digest == "") or
                     (t > 0 and previous is not None and hashlib.sha256(encode(previous)).hexdigest() == digest)),
                "Cycle observation is stale or belongs to another reply")
        sites = [j for j, present in enumerate(feet(frame)) if present]
        reading = change = None
        if t < self.watched:
            torso, = [s for s in frame["snapshot"]["ordered_bodies"] if s["body_id"] == "torso"]
            cue = self.watch.observe(t, angle(torso["orientation_xyzw"]))
            if self.reference or cue is None or t == cue:
                reading = signals(frame, self.mass)
                change = self.rule.accept(t, reading)
        row = [t, digest, sites, reading, change, self.rule.first, self.watch.alert]
        self.output.write(encode(row)+b"\n")
        self.output.flush()
        require(self.output.tell() <= 2**20, "Excess warning trace")
        self.index += 1

    def finish(self):
        require(self.index == self.steps+1 and self.watch.next_tick == self.watched
                and self.rule.index == (self.watched if self.reference or self.watch.alert is None
                                        else self.watch.alert+1), "Incomplete warning observation")


def classify(first, deadline, identified):
    if not identified or deadline is None:
        return "unidentified"
    if first is None:
        return "absent"
    advance = deadline-first
    if advance > 260:
        return "early"
    return "late" if advance < 24 else "usable"


def excerpt(data):
    # Exclude the reply digest because it identifies a particular role.
    return [row[2:] for row in data]


def paired(root, packets, motion, route):
    import json
    count = 1200 if route else 1440
    series = {}
    require(len(packets) == len({p["cell_id"] for p in packets}) == (8 if route else 32), "Missing observer input")
    for p in packets:
        cell = p["cell_id"]
        path = root / ("cycle-"+cell+".jsonl")
        require(path.resolve(strict=True) == path and path.parent == root and root.name == p["attempt_id"],
                "Changed warning journal location")
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        require(len(rows) == count+1 and all(len(r) == 7 and r[0] == t for t, r in enumerate(rows))
                and rows[count][3:5] == [None, None] and rows[count][5:] == rows[count-1][5:],
                "Incomplete pre-command journal")
        series[cell] = rows
    require({p.name for p in root.glob("cycle-*.jsonl")} == {"cycle-"+k+".jsonl" for k in series},
            "Extra warning stream")

    return summarize(series, motion, route)


def summarize(series, motion, route):
    from collections import Counter
    rules = ("speed", "angle", "simultaneous")
    count = 1200 if route else 1440
    pairs, seen = [], set()
    for stride, warning in zip(motion["matched"], motion["warning"]["matched"], strict=True):
        positive, returned, reach = stride["cells"]
        reference, past, control = warning["cells"]
        require((positive, returned) == (past, control), "Different timing comparison")
        names = [reference, positive, returned, reach]
        seen.update(names)
        a, b, c, d = (series[k] for k in names)
        cue = stride["common"]
        deadline = stride["acquired"]
        shared = (cue is not None and cue == warning["common"] and 522 <= cue < count
                  and excerpt(b[:cue+1]) == excerpt(c[:cue+1]) == excerpt(d[:cue+1]))
        identified = bool(shared and stride["identified"] and warning["identified"] and deadline is not None
                          and stride["acquisitions"] == [deadline]*2 and cue < deadline < count)
        if not route:
            screen = warning["assessment"]
            identified = bool(identified and screen["attributable"] and stride["warning_tilt_first"]
                              and all(screen["original"][phase]["reference_verdicts"] == ["eligible"]*2
                                      for phase in ("screen", "full")))
        first, negative = b[count][5], a[count][5]
        delta = [deadline-t if t is not None and deadline is not None else None for t in first]
        score = None if route else [classify(t, deadline, identified) for t in first]
        quiet = None if route else [t is None for t in negative]
        pairs.append(dict(cells=names, common=cue, acquired=deadline, shared_prefix=shared, identified=identified,
                          first=first, reference=negative, lead_commands=None if route else delta, labels=score,
                          quiet=quiet, feet=None if first[0] is None else b[first[0]][2],
                          speed_loss=None if first[0] is None else b[first[0]][4][0]))
    require(seen == set(series) and len(pairs)*4 == len(seen), "Missing cycle pairs")
    ok = (all(x["identified"] for x in pairs) and motion["all_switched"] and motion["all_delivered"]
          and not motion["observed_before_response"])
    checked = sum(1 for rows in series.values() for row in rows if row[4] is not None)
    silent = any(row[4] is not None and row[5][0] is None for rows in series.values() for row in rows)
    coverage = bool(route and motion["route_ready"] and ok and silent and any(x["first"][0] is not None for x in pairs))
    results = {}
    if not route:
        for j, name in enumerate(rules):
            positive = dict(Counter(pair["labels"][j] for pair in pairs))
            quiet = sum(pair["quiet"][j] for pair in pairs)
            results[name] = dict(positive=positive, quiet=quiet, nuisance=8-quiet,
                                 timing_lead=bool(ok and positive == {"usable": 8} and quiet == 8))
    return dict(coverage=coverage, comparisons=checked, rows=(count+1)*len(series), pairs=pairs,
                scores=results, speed_lead=None if route else results["speed"]["timing_lead"],
                policy_changed=False, walking_authority=False)
