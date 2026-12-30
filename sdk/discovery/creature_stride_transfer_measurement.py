"""Measure the intervention and the two prospective horizons of the same start."""

import copy
import math
import struct

from creature_batch import bridge, require
from creature_command_observation import bits
from creature_command_packet import encode
from creature_feedback_observation import screen
from creature_host_targets import deliver
from creature_stride_repeat_action import Cell, PROBES
from creature_stride_transfer_inputs import policy


def _run(cell, command, variant):
    # Restore all four policy memories from before this decision. No native world is advanced.
    remembered, request = command["stride_prior"], command["request"]
    cell.variant = variant
    cell.memory = copy.deepcopy(request["memory"])
    cell.previous = remembered["previous"].copy()
    cell.composition_memory = bridge.CompositionMemory(**copy.deepcopy(remembered["composition"]))
    cell.provider_memory = copy.deepcopy(remembered["provider"])
    return cell.step(dict(cell_id=cell.cell_id, descriptor_sha256=cell.binding["descriptor_sha256"],
                          model_xml_sha256=cell.binding["model_xml_sha256"], state=request["state"],
                          stability=command["stability"], kinematics=command["kinematics"]))


def _words(host, values):
    require(len(values) == 8 and all(math.isfinite(x) for x in values), "Incomplete delivery probe")
    return [int.from_bytes(struct.pack("<d", x), "little") if host == "mujoco" else bits(x) for x in values]


def activation(packet, controls, core):
    """Match the observed program and measure a switch on identical pre-command inputs."""
    require(packet["decisions"] in (209, 1440), "Stride history length")
    code = packet["continuation"]["program"]
    return measure(packet, controls, core, policy(packet), 187 if code == "v187" else None)


def measure(packet, controls, core, declaration, initial, *, cue=None, respond=False, landing=None, neutral=False, tail=False):
    n = packet["decisions"]
    ticks = sorted({t for t in PROBES if t < n} | ({cue} if cue is not None else set()))
    factory = Cell
    require(type(tail) is bool and tail == (packet.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1")),
            "Wave tail probe mode")
    if tail:
        if packet["schema_version"] == "locolemotion_wave_ramp_input_v1":
            from creature_wave_ramp import Cell as TailCell, probes, variant as pick, opposite
        else:
            from creature_wave_tail import Cell as TailCell, probes, variant as pick, opposite
        require(not neutral and not respond and landing is None, "Crossed wave probe request")
        factory = TailCell
        ticks = list(probes(n, cue))
    if neutral:
        from creature_neutral_return import Cell as NeutralCell, SCHEMA, probes, variant as pick
        require(packet["schema_version"] == SCHEMA and landing is None and not respond, "Crossed neutral probe")
        factory = NeutralCell
        ticks = list(probes(n, cue))
    if landing is not None:
        from creature_plant_return_session import Cell as PlantCell, follow
        reach = packet["schema_version"] == "locolemotion_reach_return_input_v1"
        if reach:
            from creature_reach_return_session import Cell as ReachCell, Reach
            require(isinstance(landing, Reach) and landing.program == packet["continuation"]["program"],
                    "Unbound reach role")
            factory = ReachCell
        else:
            require(packet["schema_version"] == "locolemotion_plant_return_input_v1"
                    and landing.code == packet["continuation"]["program"], "Unbound landing probes")
            factory = PlantCell
        require(cue == landing.watch.alert, "Wrong warning clock")
        ticks = sorted(set(ticks) | {v for v in follow(landing.acquired) if v < n})
    require(len(controls) == n
            and [t for t, row in enumerate(controls) if "stride_prior" in row["command"]] == ticks,
            "Skipped command probes")
    cell = factory(core, declaration, seed=packet["seed"])
    try:
        cell.probes = tuple(ticks)
        require(cell.variant == initial, "Wrong stride program")
        host = packet["host"]
        rows, changes = [], []
        for tick in ticks:
            variant = None if respond and cue is not None and tick >= cue else initial
            other_variant = 187 if variant is None else None
            if landing is not None:
                variant = landing.variant(tick)
                if reach:
                    other_variant = landing.alternate(tick, variant)
                elif landing.acquired is not None and tick >= landing.acquired:
                    other_variant = 128 if variant is None else None
            if tail:
                role = packet["continuation"]["program"]
                variant, other_variant = pick(role, tick, cue), opposite(role, tick, cue)
            if neutral:
                role = packet["continuation"]["program"]
                variant = pick(role, tick, cue)
                if cue is not None and tick >= cue and role in ("v187", "neutral"):
                    other_variant = 187 if role == "neutral" else pick("neutral", tick, cue)
            recorded = controls[tick]
            actual = recorded["command"]
            require(actual["request"]["state"]["semantic_step"] == tick, "Reordered probe")
            replay = _run(cell, actual, variant)
            require(encode(replay) == encode(actual), "Same-state command replay disagrees")
            applied = deliver(core, replay["resolution_request"], host)
            require(encode(recorded["delivery"]) == encode(applied)
                    and encode(recorded["reply"]["targets"]) == encode(applied["targets"]),
                    "Measured command differs from replay")
            alternative = _run(cell, actual, other_variant)
            control = deliver(core, alternative["resolution_request"], host)
            ours = _words(host, applied["targets"])
            other = _words(host, control["targets"])
            # Signed zero is a wire difference but not evidence of a physical change.
            changed = [i for i, (a, b) in enumerate(zip(ours, other, strict=True))
                       if a != b and (a | b) & ((1 << (63 if host == "mujoco" else 31)) - 1)]
            if tick <= 180:
                require(ours == other, "Opening changed")
            if changed:
                changes.append(tick)
            rows.append(dict(tick=tick, measured=ours, alternative=other, changed=changed))
        return dict(probes=rows, changed=changes, screen=any(180 < t < 520 for t in changes),
                    extension=any(t >= 520 for t in changes) if n == (2160 if tail else 1440) else None)
    finally:
        cell.close()


def _window(packet, views, controls, delivery, grade, end, *, pilot=False):
    cpu = packet["host"] == "mujoco"
    observed = {}
    # CPU force/control/angle are recorded on each solve. All other witnesses use outer ticks.
    for field, hits in delivery["failed"].items():
        hz = 600 if cpu and field in ("control", "force", "angle") else 120
        if field == "no_joint_response":
            continue
        for tick, element in hits:
            if tick * 120 <= hz * end:
                observed.setdefault(field, []).append([tick, hz, element])
    motion = delivery["first_motion_tick"]
    if motion is None or motion > end:
        observed["no_joint_response"] = [[end, 120, None]]
    responses = [x["command"]["resolution"] for x in controls[:end]]
    if not any(q["fallback_reason"] == "none" for q in responses):
        observed["provider"] = [[end, 120, None]]
    if not any(a["applied_correction_rad_s"] for q in responses for a in q["ordered_commands"]):
        observed["adaptation"] = [[end, 120, None]]
    times = [(step * (600 // rate), "delivery." + name, index)
             for name, items in observed.items() for step, rate, index in items]
    times.extend((step * (600 // hz), name, None) for name, (step, hz) in grade["failures"].items())
    earliest = min((item[0] for item in times), default=None)
    ties = sorted([[kind, index] for t, kind, index in times if t == earliest], key=encode)
    state = "miss" if times else "unknown" if grade["unknown"] else "eligible"
    row = dict(decisions=end, verdict=state, first_at_600hz=earliest, ties=ties, delivery_failures=observed,
               screen=grade)
    if end > 240 and not pilot:
        origin, base, terminal = [views[t]["segments"]["torso"]["p"] for t in (0, 240, end)]
        dx = terminal[0] - base[0]
        side = base[2] - terminal[2]
        full = terminal[0] - origin[0]
        post = grade["raw_tracking"]["post_two_seconds"]
        row.update(full_m=full, displacement_m=dx, lateral_m=side, lateral_from_start_m=origin[2]-terminal[2],
                   positive=full > 0 and dx > 0, speed_m_s=post["velocity_m_s"][0],
                   post_error_m_s=post["error_m_s"], full_error_m_s=grade["raw_tracking"]["full"]["error_m_s"])
    return row


def endpoints(packet, raw, views, controls, plan, report, route, motor, *, lean=False):
    size = packet["decisions"]
    tail = packet["schema_version"] in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1")
    require(lean == (tail or packet["schema_version"] in ("locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
                                                  "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
                                                  "locolemotion_neutral_return_input_v1"))
            and (not lean or packet["host"] == "rapier_parry"), "Changed endpoint mode")
    early = packet["schema_version"] == "locolemotion_jolt_lean_input_v1"
    require(not early or packet["host"] == "godot_jolt", "Wrong early Jolt host")
    expected = (1560 if route else 2160) if tail else (1200 if lean else 300 if early else 209) if route else 1440
    require(size == expected and len(views) == size + 1 and len(controls) == size,
            "Wrong endpoint population")
    final = _window(packet, views, controls, report["delivery"], report["screen"], size, pilot=route)
    if route:
        require(not report["eligible"], "Pilot is excluded")
        return dict(route=final)
    require(report["eligible"] is (final["verdict"] == "eligible"), "Whole-history disagreement")
    # Truncation affects the contact and effort witnesses as well as the final pose.
    if tail:
        require(motor is None, "Unexpected effort meter")
        windows = {}
        for key, count in (("screen", 520), ("previous", 1440), ("one_cycle", 1800)):
            early = screen(dict(raw, samples=raw["samples"][:count+1]), views[:count+1], controls[:count],
                           plan["eligibility"], False, signed=True, stride=True, prefix=True, lean=True, tail=True)
            windows[key] = _window(packet, views, controls, report["delivery"], early, count)
        return dict(windows, full=final)
    initial = dict(raw, samples=raw["samples"][:521])
    if packet["host"] == "mujoco":
        initial["updates"] = raw["updates"][:2600]
    impulses = None if motor is None else [t for t in motor["nonzero_steps"] if t <= 520]
    short = screen(initial, views[:521], controls[:520], plan["eligibility"], False, impulses,
                   signed=True, stride=True, prefix=True, lean=lean)
    return dict(screen=_window(packet, views, controls, report["delivery"], short, 520), full=final)


def switch_signals(views, controls):
    def stamp(*values):
        import hashlib
        return hashlib.sha256(encode(list(values))).hexdigest()

    commands = [v["command"] for v in controls]
    return dict(position=[v["segments"]["torso"]["p"] for v in views],
                observed_input=[stamp(v["request"]["state"], v["stability"], v["kinematics"]) for v in commands],
                schedule=[stamp(v["request"]["command"]) for v in commands])
