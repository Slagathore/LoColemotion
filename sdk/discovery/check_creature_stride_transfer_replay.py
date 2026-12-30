"""Separate reader of delivery, truncated state histories and signed comparisons."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, product
import hashlib
import math
import struct

from check_creature_stride_transfer_inputs import binding
from creature_feedback_replay import COMMAND, STATE, identity, recount
from creature_host_targets import deliver
from creature_signed_reconstruction import HOSTS, validate_pairs
from creature_stride_repeat_action import Cell


CHECK = (180, 181, 193, 208, 224, 240, 271, 303, 351, 423, 519, 520, 600, 720, 840, 960, 1080,
         1200, 1320, 1439)


def reenact(p, ctrl, event, tick, state, support, kinematics, view, core, *, probes=CHECK, bind=binding):
    # The ordinary replay rebuilds the entire measured command. Use a different cell,
    # seeded from the reader's current memories, to compute only the shadow command.
    cmd = event["command"]
    assert ("stride_prior" in cmd) == (tick in probes)
    request = cmd["request"]["command"]
    want = "discovery_stride_260_420_9" if ctrl.variant == 187 and tick > 180 else "lateral_wave"
    plant = p.get("schema_version") == "locolemotion_plant_return_input_v1"
    reach = p.get("schema_version") == "locolemotion_reach_return_input_v1"
    if reach and ctrl.variant == "discovery_outer_reach_v1":
        want = "discovery_outer_reach_v1"
    if plant and ctrl.variant == 128:
        want = "discovery_stride_200_300_10"
    assert request["gait_family_id"] == want
    view["schedule"] = hashlib.sha256(identity([request])).hexdigest()
    view["observed_input"] = hashlib.sha256(identity([state, support, kinematics])).hexdigest()
    if tick not in probes:
        return
    neutral = p.get("schema_version") == "locolemotion_neutral_return_input_v1"
    tail = p.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1")
    if p.get("schema_version") == "locolemotion_wave_ramp_input_v1":
        from check_creature_wave_ramp_inputs import Cell as Factory
        from check_creature_wave_ramp_replay import request_id
    elif tail:
        from check_creature_wave_tail_inputs import Cell as Factory
        from check_creature_wave_tail_replay import request_id
    elif neutral:
        from check_creature_neutral_return_inputs import Cell as Factory
    elif reach:
        from check_creature_reach_return_inputs import Cell as Factory
    elif plant:
        from check_creature_plant_return_inputs import Cell as Factory
    else:
        Factory = Cell
    shadow = Factory(core, bind(p), seed=1062259)
    try:
        shadow.variant = None if ctrl.variant is not None else 187
        if tail:
            shadow.variant = request_id(p["continuation"]["program"], tick, view["alert"], other=True)
        if neutral and view["alert"] is not None:
            role = p["continuation"]["program"]
            if role != "r7":
                shadow.variant = 187 if role == "neutral" else ("neutral", view["alert"])
        if plant and ctrl.variant is None and view["acquired"] is not None:
            shadow.variant = 128
        if reach and view["acquired"] is not None and tick <= view["acquired"] + 12:
            shadow.variant = "discovery_outer_reach_v1" if ctrl.variant is None else None
        for name in ("previous", "memory", "composition_memory", "provider_memory"):
            setattr(shadow, name, deepcopy(getattr(ctrl, name)))
        test = shadow.step(dict(cell_id=shadow.cell_id, descriptor_sha256=p["descriptor_sha256"],
                                model_xml_sha256=shadow.binding["model_xml_sha256"], state=state,
                                stability=support, kinematics=kinematics))
        other = deliver(core, test["resolution_request"], p["host"])["targets"]
        fmt = ">d" if p["host"] == "mujoco" else ">f"
        def image(values):
            assert len(values) == 8 and all(math.isfinite(x) for x in values)
            data = [struct.pack(fmt, x) for x in values]
            return [int.from_bytes(raw, "big") for raw in data], [struct.unpack(fmt, raw)[0] for raw in data]
        a, actual = image(event["reply"]["targets"])
        b, alternative = image(other)
        changed = [j for j in range(8) if actual[j] != alternative[j]]
        assert tick > 180 or a == b
        view["probe"] = dict(tick=tick, measured=a, alternative=b, changed=changed)
    finally:
        shadow.close()


def switches(views, record):
    probes = [row["probe"] for row in views if "probe" in row]
    assert len(views) in (210, 1441)
    assert [z["tick"] for z in probes] == [t for t in CHECK if t < len(views)-1]
    changed = [z["tick"] for z in probes if z["changed"]]
    a = dict(probes=probes, changed=changed, screen=any(t <= 519 for t in changed),
             extension=None if len(views) == 210 else any(t > 519 for t in changed))
    assert identity(a) == identity(record["activation"])
    return a


def pilot_horizon(p, lean):
    if p.get("schema_version") == "locolemotion_jolt_lean_input_v1":
        assert not lean and p["host"] == "godot_jolt"
        return 300
    if p.get("schema_version") in ("locolemotion_wave_tail_input_v1", "locolemotion_wave_ramp_input_v1"):
        assert lean and p["host"] == "rapier_parry"
        return 1560
    assert lean == (p.get("schema_version") in (
        "locolemotion_lean_return_input_v1", "locolemotion_timed_return_input_v1",
        "locolemotion_plant_return_input_v1", "locolemotion_reach_return_input_v1",
        "locolemotion_neutral_return_input_v1"))
    return 1200 if lean else 209


def windows(p, views, raw, failures, codes, first, path, record, route, effort, grade, *, lean=False):
    horizon = pilot_horizon(p, lean)
    tail = horizon == 1560
    assert len(codes) + 1 == len(views) == (horizon + 1 if route else 2161 if tail else 1441)
    times = ([("screen", 520), ("previous", 1440), ("one_cycle", 1800), ("full", 2160)] if tail else
             [("screen", 520), ("full", 1440)])
    expected = [("route", horizon)] if route else times
    assert set(record["stride"]) == {name for name, _ in expected}
    for v in views:
        v["position"] = v["poses"]["torso"][0]
    assert set(failures) == set(record["delivery"]["failed"])
    cpu = p["host"] == "mujoco"
    moved = next((k for k, x in enumerate(views) if x["angle"] != views[0]["angle"]), None)
    assert moved == record["delivery"]["first_motion_tick"]
    for phase, limit in expected:
        original = record["stride"][phase]
        current = original["screen"]
        veto = {}
        for name, events in failures.items():
            if name == "no_joint_response":
                continue
            step = 5 if cpu and name in ("control", "angle", "force") else 1
            hits = [[t, step * 120, i] for t, i in events if t <= limit * step]
            if hits:
                veto[name] = hits
        if moved is None or moved > limit:
            veto["no_joint_response"] = [[limit, 120, None]]
        native_ok = not veto
        prefix = codes[:limit]
        correction = first if first is not None and first < limit else None
        if path not in prefix:
            veto["provider"] = [[limit, 120, None]]
        if correction is None:
            veto["adaptation"] = [[limit, 120, None]]
        if phase not in ("route", "full"):
            evidence = dict(raw, samples=raw["samples"][:limit+1], updates=raw["updates"][:5*limit] if cpu else [])
            measured = None if effort is None else dict(nonzero_steps=[t for t in effort["nonzero_steps"] if t <= limit])
            if cpu:
                contact = any(x["contacts"] for x in evidence["updates"])
                force = any(any(x["actuator_force_nm"]) for x in evidence["updates"])
                channel = "all_solved_forces"
            else:
                contact = any(x["ground"] for x in views[1:limit+1])
                if p["host"] == "rapier_parry":
                    force = any(x["impulse"] for z in evidence["samples"][1:] for x in z["motors"])
                    channel = "last_substep_impulse"
                elif measured is not None:
                    force = bool(measured["nonzero_steps"])
                    channel = "solved_velocity_motor_impulse"
                else:
                    force = None
                    channel = "configured_only"
            problems = (["delivery"] if not native_ok else []) + ([] if contact else ["contact"])
            problems += ["effort"] if force is False else []
            problems += [k for k in ("provider", "adaptation") if k in veto]
            assert current["effort"] == channel and current["first_clock"] == "step and Hz, control starts at 0"
            compact = dict(screen=current, delivery=dict(eligible=native_ok), gate_failures=problems,
                           first_nonzero_correction=correction, delivery_eligible=not problems,
                           adapted_count=prefix.count("none"), profile="rise_mid", observed=limit+1,
                           eligible=not problems and current["disposition"] == "eligible")
            marks = recount(dict(p, decisions=limit), views[:limit+1], evidence, prefix, correction, path,
                            compact, False, measured)
        else:
            assert identity(record["screen"]) == identity(current)
            marks = grade
        assert current["effort"] == record["screen"]["effort"]
        assert current["first_clock"] == "step and Hz, control starts at 0"
        assert set(current) == {"disposition", "observed_hz", "observed_samples", "metrics", "failures",
                                "unknown", "first_witness", "raw_tracking", "first_clock", "effort"}
        trial = []
        for kind, failures_at in veto.items():
            for pos, rate, where in failures_at:
                trial.append((pos * 600 // rate, ["delivery." + kind, where]))
        for kind, (ix, freq) in marks["failure"].items():
            trial.append((ix * 600 // freq, [kind, None]))
        clock = min((v for v, _ in trial), default=None)
        status = "miss" if trial else "unknown" if marks["unknown"] else "eligible"
        tied = sorted([v for s, v in trial if s == clock], key=identity)
        expected = dict(decisions=limit, verdict=status, first_at_600hz=clock, ties=tied,
                        delivery_failures=veto, screen=current)
        if not route:
            x, _, z = views[limit]["position"]
            initial = views[0]["position"]
            base = views[240]["position"]
            v = (x - base[0]) / ((limit - 240) / 120)
            # Velocity and error were independently reconstructed by recount.
            expected.update(full_m=x-initial[0], displacement_m=x-base[0], lateral_m=base[2]-z,
                            lateral_from_start_m=initial[2]-z, positive=x > initial[0] and x > base[0],
                            speed_m_s=v, post_error_m_s=current["raw_tracking"]["post_two_seconds"]["error_m_s"],
                            full_error_m_s=current["raw_tracking"]["full"]["error_m_s"])
            assert marks["eligible"] is (status == "eligible")
        for field in veto:
            assert sorted(veto[field], key=identity) == sorted(original["delivery_failures"][field], key=identity)
        assert set(veto) == set(original["delivery_failures"])
        assert identity(dict(expected, delivery_failures=original["delivery_failures"])) == identity(original)
    return record["stride"]


def verify_agreement(payload, rows, before=False):
    assert set(payload) == {"images", "intersections", "measured_transfer_lead"}
    assert [x["image"] for x in payload["images"]] == list(HOSTS)
    results = {}
    for view in payload["images"]:
        engine = view["image"]
        assert len(view["starts"]) == 8 and len(view["signed_cases"]) == 4
        assert set(view) == {"image", "starts", "signed_cases", "repetition_counts", "case_counts",
                             "matches_warp", "compared_to_warp", "lead"}
        status, paired = [], []
        for ix in range(8):
            b = 2 if ix < 4 else 4
            s, rep = (ix // 2) % 2, ix % 2
            prefix = f"{engine}_{b}_1_7_{s}_"
            key = prefix + f"v187_{rep}"
            refs = [prefix+"r7_0", prefix+"r7_1"]
            expected = {}
            for step, proof in (("screen", "screen"), ("full", "extension")):
                target = rows[key]["stride"][step]
                reference = [rows[n]["stride"][step] for n in refs]
                states = [v["verdict"] for v in reference]
                distances = [v["displacement_m"] for v in reference]
                eligible_pair = all(x == "eligible" for x in states)
                movement = target["displacement_m"] - max(distances)
                allowed = eligible_pair and target["verdict"] == "eligible"
                why = []
                if target["verdict"] in ("miss", "unknown"):
                    why.append("candidate_" + target["verdict"])
                active = rows[key]["activation"][proof]
                if not active:
                    why.append("no_delivery")
                if min(target["full_m"], target["displacement_m"]) <= 0:
                    why.append("no_progress")
                if not eligible_pair:
                    why.append("reference_veto")
                if allowed and movement <= 0:
                    why.append("no_gain")
                if not active or not target["positive"] or target["verdict"] == "miss":
                    decision = "miss"
                elif not allowed:
                    decision = "unknown"
                else:
                    decision = "gain" if movement > 0 else "miss"
                expected[step] = dict(verdict=decision, reasons=why, reference_verdicts=states,
                    reference_distance_m=distances, active_distance_m=target["displacement_m"],
                    descriptive_margin_m=movement, margin_m=movement if allowed else None,
                    motion_only_ahead=target["displacement_m"] > max(distances))
            flags = {x["verdict"] for x in expected.values()}
            answer = "miss" if "miss" in flags else "gain" if flags == {"gain"} else "unknown"
            assert identity(view["starts"][ix]) == identity(dict(active=key, references=refs,
                                                                endpoints=expected, verdict=answer))
            results[engine, b, s, rep] = answer
            status.append(answer)
            if rep:
                pair = status[-2:]
                value = "gain" if pair.count("gain") == 2 else "miss" if pair.count("miss") else "unknown"
                results[engine, b, s] = value
                paired.append(value)
                assert identity(view["signed_cases"][ix//2]) == identity(dict(body=b, sign=s, verdict=value,
                                                                            repeats=pair, warp="gain"))
        assert view["matches_warp"] == paired.count("gain") and view["compared_to_warp"] == 4
        assert view["lead"] is (not before and status.count("gain") == 8)
        assert view["repetition_counts"] == dict(Counter(status)) and view["case_counts"] == dict(Counter(paired))
    assert len(payload["intersections"]) == 2
    for index, intersection in enumerate(payload["intersections"]):
        engines = ["mujoco", "rapier_parry", HOSTS[3-index]]
        assert intersection["images"] == engines and set(intersection) == {"images", "signed", "starts"}
        for category, cases in (("starts", product([2,4], [0,1], [0,1])), ("signed", product([2,4], [0,1]))):
            table = []
            for case in cases:
                comparison = [results[(h,) + case] for h in engines]
                mark = "unknown" if "unknown" in comparison else "mixed"
                for tag in ("gain", "miss"):
                    if comparison.count(tag) == 3:
                        mark = tag
                table.append(dict(condition=list(case), verdicts=comparison, joint=mark))
            counts = dict(Counter(v["joint"] for v in table))
            assert identity(intersection[category]) == identity(dict(rows=table, counts=counts, denominator=len(table)))
    assert payload["measured_transfer_lead"] is (not before and all(results[h, b, s] == "gain" for h in (HOSTS[0], HOSTS[1], HOSTS[3])
                                                                    for b in (2, 4) for s in (0, 1)))


def certify(directory, packets, logs, rows, owner, route, traces):
    dec = owner["result"]
    assert set(packets) == set(rows) == set(logs) == set(owner["observations"])
    assert set(dec) == {"worlds", "controls", "route", "comparisons", "between_builds", "all_delivered",
                        "observed_before_response", "all_switched", "carryover", "confirmed_gain",
                        "training_data_authority", "automatic_adoption", "equivalence_authority",
                        "physical_acceptance_authority", "release_authority"}
    validate_pairs(directory, packets, owner["observations"], traces, dec["between_builds"])
    assert dec["route"] is route and dec["worlds"] == len(packets) == (16 if route else 64)
    assert dec["controls"] == sum(len(series) - 1 for series in logs.values()) == (3344 if route else 92160)
    assert all(dec[k] is False for k in ("confirmed_gain", "training_data_authority", "automatic_adoption",
               "equivalence_authority", "physical_acceptance_authority", "release_authority"))
    expected = set()
    for body, sign, rep in product([2] if route else [2,4], (0,1), range(1 if route else 2)):
        def cell(host, code):
            return f"{host}_{body}_1_7_{sign}_{code}_{rep}"
        for engine in HOSTS:
            expected.add((cell(engine, "r7"), cell(engine, "v187"), "program"))
        for code in ("r7", "v187"):
            for a, b in combinations(HOSTS, 2):
                expected.add((cell(a, code), cell(b, code), "hosts"))
            if rep == 1:
                for h in HOSTS:
                    end = cell(h, code)
                    expected.add((end[:-1]+"0", end, "copies"))
    bad = False
    for item in dec["comparisons"]:
        assert set(item) == {"comparison", "left", "right", "first"}
        a, b, kind = item["left"], item["right"], item["comparison"]
        expected.remove((a, b, kind))
        first = dict.fromkeys(STATE + COMMAND + ("position", "schedule", "observed_input"))
        for k, (left, right) in enumerate(zip(logs[a], logs[b], strict=True)):
            assert left.keys() == right.keys()
            for tag in left:
                if first[tag] is None and left[tag] != right[tag]:
                    first[tag] = k
        assert identity(item["first"]) == identity(first)
        if kind == "program":
            assert first["schedule"] == 181
            bad |= any(first[name] is not None and first[name] < 182 for name in STATE+("position", "observed_input"))
            bad |= any(first[name] is not None and first[name] < 181 for name in COMMAND)
    assert not expected
    assert dec["all_delivered"] is all(row["delivery"] for row in rows.values())
    assert dec["observed_before_response"] is bad
    candidates = [row for k,row in rows.items() if "_v187_" in k]
    assert len(candidates) * 2 == len(rows)
    assert dec["all_switched"] is all(row["activation"]["screen"] for row in candidates)
    if route:
        assert dec["carryover"] is None
    else:
        verify_agreement(dec["carryover"], rows, bad)
    return dec
