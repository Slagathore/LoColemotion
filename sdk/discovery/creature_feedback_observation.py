"""Grade complete native histories at the observed cadence. No synthetic effort."""

from itertools import combinations
import hashlib
import json
import math
import struct

from creature_batch import require
from creature_command_observation import assess_one, ground, quaternion, match64, HOSTS, bits
from creature_command_packet import encode
from creature_feedback_files import audit_names
from creature_feedback_session import check_consumption, feedback, read_request, reply_bytes, speed_envelope, check_speeds


def observe(m, views):
    if m["engine"] == "mujoco":
        for update in m["updates"]:
            x, y, z, w, i, j, k = update["qpos"][:7]
            quaternion([i, j, k, w])
            contacts = ground(update, m["bodies"], m["geom_body"])
            require(all(0 in c["geom"] for c in update["contacts"]), "Unexpected CPU non-floor contact")
            yield z, i * i + j * j, contacts, any(f != 0 for f in update["actuator_force_nm"])
    else:
        rap = m["engine"] == "rapier_parry"
        for t, v in enumerate(views[1:], 1):
            torso = v["segments"]["torso"]
            i, j, k, w = torso["q"]
            effort = any(z["impulse"] != 0 for z in m["samples"][t]["motors"]) if rap else None
            yield torso["p"][1], i * i + k * k, v["ground"], effort


def screen(m, views, controls, threshold, route, motor_steps=None, *, signed=False, stride=False, prefix=False, lean=False,
           tail=False, early=False):
    engine = m["engine"]
    n = len(controls)
    require(type(stride) is bool and type(prefix) is bool and (not stride or signed is True)
            and type(lean) is bool and (not lean or (stride and engine == "rapier_parry"))
            and (not prefix or (stride and route is False)), "Undeclared stride endpoint")
    require(type(tail) is bool and (not tail or lean), "Unbound wave horizon")
    require(type(early) is bool and (not early or (stride and not lean and engine == "godot_jolt")),
            "Crossed early angle screen")
    horizon = (300 if early else 1200 if lean else 209 if stride else 145 if signed else 33) if route else (520 if prefix else 1440)
    if tail:
        require((route and n == 1560) or (not route and (n in (520, 1440, 1800) if prefix else n == 2160)),
                "Undeclared wave checkpoint")
        horizon = n
    require(n == horizon and len(views) == n + 1, "Wrong feedback horizon")
    hz = 600 if engine == "mujoco" else 120
    if motor_steps is not None:
        require(engine == "godot_jolt" and motor_steps == sorted(set(motor_steps))
                and all(type(t) is int and 1 <= t <= n for t in motor_steps), "Crossed effort clock")
        motor_steps = set(motor_steps)
    # Missing effort on stock Jolt stays unknown even if a different predicate fails.
    result = dict(
        minimum_height_m=math.inf,
        maximum_tilt_rad=0.0,
        torso_contact_steps=0,
        ground_contact_steps=0,
        nonzero_force_steps=None if engine == "godot_jolt" and motor_steps is None else 0,
        safe_no_actuation_steps=0,
    )
    first = {}
    evidence = {}
    partial = []
    for tick, c in enumerate(controls):
        res = c["command"]["resolution"]
        if res["safe_no_actuation"]:
            result["safe_no_actuation_steps"] += 1
            first.setdefault("safe_no_actuation", [tick, 120])
    samples = 0
    for k, (height, sq, contacts, effort) in enumerate(observe(m, views), 1):
        samples = k
        tilt = math.acos(max(-1.0, min(1.0, 1 - 2 * sq)))
        result["minimum_height_m"] = min(result["minimum_height_m"], height)
        result["maximum_tilt_rad"] = max(result["maximum_tilt_rad"], tilt)
        result["ground_contact_steps"] += int(bool(contacts))
        result["torso_contact_steps"] += int("torso" in contacts)
        for kind, bad in (
            ("height", height < threshold["minimum_height_m"]),
            ("tilt", tilt > threshold["maximum_tilt_rad"]),
            ("torso_contact", "torso" in contacts),
        ):
            if bad:
                first.setdefault(kind, [k, hz])
        if contacts:
            evidence.setdefault("ground", k)
        if motor_steps is not None:
            effort = k in motor_steps
        if effort:
            result["nonzero_force_steps"] += 1
            evidence.setdefault("effort", k)
    require(samples == hz * n // 120, "Incomplete screen")
    if "ground" not in evidence:
        first["no_ground_contact"] = [samples, hz]
    if "effort" not in evidence:
        if engine != "mujoco" and motor_steps is None:
            # Zero on only the last substep cannot exclude impulses earlier.
            partial.append("nonzero_force")
        else:
            first["no_actuator_force"] = [samples, hz]
    estimated = {}
    if not route:
        pos = [x["segments"]["torso"]["p"] for x in views]
        for key, at in (("full", 0), ("post_two_seconds", 240)):
            duration = (n - at) / 120
            vel = [(pos[-1][0] - pos[at][0]) / duration, (pos[at][2] - pos[-1][2]) / duration]
            estimated[key] = dict(
                velocity_m_s=vel, error_m_s=math.dist(vel, threshold["target_planar_velocity_m_s"])
            )
    return dict(
        disposition="miss" if first else "unknown" if partial else "route_only" if route else "eligible",
        observed_hz=hz,
        observed_samples=samples,
        metrics=result,
        failures=first,
        unknown=partial,
        first_witness=evidence,
        raw_tracking=estimated,
        first_clock="step and Hz, control starts at 0",
        effort="all_solved_forces"
        if engine == "mujoco"
        else "last_substep_impulse"
        if engine == "rapier_parry"
        else "solved_velocity_motor_impulse" if motor_steps is not None else "configured_only",
    )


def recorded(folder, p):
    """Read every request and its corresponding full transaction in order."""
    n = p["decisions"]
    logs = (folder / "control.jsonl").read_bytes()
    require(logs.endswith(b"\n") and len(logs.splitlines()) == n, "Feedback row count")
    audit_names([x.name for x in folder.iterdir()], lambda name: (folder / name).read_bytes(), n, p["host"])
    receipt = ""
    inputs = []
    controls = []
    for k, line in enumerate([*logs.splitlines(), None]):
        raw = (folder / f"ask_{k:04d}.json").read_bytes()
        s = read_request(raw, p, k)
        check_consumption(s, receipt)
        inputs.append(s)
        state, stab, kin = feedback(p, s)
        if k < n:
            record = json.loads(line)
            cmd, reply, output = [record[name] for name in ("command", "reply", "delivery")]
            require(
                encode(record) == line
                and encode(reply["limits"]) == encode(speed_envelope(p, output, k))
                and encode(cmd["request"]["state"]) == encode(state)
                and encode([cmd["stability"], cmd["kinematics"]]) == encode([stab, kin])
                and reply["tick"] == k
                and reply["attempt"] == p["attempt_id"]
                and reply["engine"] == p["host"]
                and reply["cell_id"] == p["cell_id"]
                and hashlib.sha256(raw).hexdigest() == reply["sha256"]
                and reply_bytes(p, reply) == (folder / f"reply_{k:04d}.json").read_bytes()
                and encode(cmd["resolution"]) == encode(output["resolution"])
                and match64(reply["canonical"], cmd["native_targets"])
                and match64(reply["targets"], output["targets"])
                and reply["words"] == list(map(bits, reply["targets"])),
                "Observed reply binding",
            )
            receipt = hashlib.sha256(reply_bytes(p, reply)).hexdigest()
            check_speeds(p, reply, k)
            controls.append(record)
    return inputs, controls


def check_copy(record, tick, request_sha, reply_sha, targets, earliest):
    require(list(record) == ["delivery"], "CPU delivery journal out of order")
    d = record["delivery"]
    require(
        set(d) == {"tick", "request_sha256", "reply_sha256", "started", "before", "after", "applied_f64le"}
        and type(d["tick"]) is int and d["tick"] == tick and d["request_sha256"] == request_sha
        and d["reply_sha256"] == reply_sha and d["applied_f64le"] == struct.pack("<8d", *targets).hex(),
        "Wrong CPU delivery evidence",
    )
    require(
        all(type(d[k]) is float and math.isfinite(d[k]) for k in ("started", "before", "after"))
        and 0 <= earliest <= d["started"] <= d["before"] <= d["after"] < d["started"] + 30.0,
        "Expired or reversed CPU delivery evidence",
    )
    return d["after"]


def capture(folder, p, metadata):
    frames, controls = recorded(folder, p)
    if p["host"] == "mujoco":
        decoded = (json.loads(x) for x in (folder / "samples.jsonl").read_bytes().splitlines())
        updates = []
        last = 0.0
        for tick, s in enumerate(frames):
            require(encode(next(decoded)) == encode(dict(snapshot=s)), "CPU boundary journal diverged")
            if tick < p["decisions"]:
                reply = controls[tick]["reply"]
                last = check_copy(
                    next(decoded), tick, reply["sha256"], frames[tick+1]["consumed_reply_sha256"],
                    reply["targets"], last,
                )
                for _ in range(5):
                    u = next(decoded)
                    require(list(u) == ["update"], "CPU update journal out of order")
                    updates.append(u["update"])
        require(next(decoded, None) is None, "Surplus CPU recording")
    elif p["host"] == "rapier_parry":
        require(frames[0]["previous_update"] is None, "Prior Rapier state")
        updates = [s["previous_update"] for s in frames[1:]]
    else:
        updates = []
    return dict(metadata, samples=frames, updates=updates), controls


def project(views, controls):
    signals = {
        key: []
        for key in (
            "height",
            "angle",
            "rate",
            "ground",
            "orientation",
            "baseline",
            "proposal",
            "applied",
            "canonical",
            "delivered",
            "host_words",
        )
    }
    for k, row in enumerate(views):
        signals["height"].append(row["segments"]["torso"]["p"][1])
        signals["orientation"].append(row["segments"]["torso"]["q"])
        for key in ("angle", "rate", "ground"):
            signals[key].append(row[key])
        if k < len(controls):
            rec = controls[k]
            for key, field in (
                ("baseline", "baseline_canonical_target_velocity_rad_s"),
                ("proposal", "proposed_correction_rad_s"),
                ("applied", "applied_correction_rad_s"),
            ):
                signals[key].append(
                    [cmd[field] for cmd in rec["command"]["resolution"]["ordered_commands"]]
                )
            signals["canonical"].append(rec["reply"]["canonical"])
            signals["delivered"].append(row["command"])
            signals["host_words"].append(rec["reply"]["words"])
    return signals


def reach_plan(plan, packet):
    """The second cycle observer reuses the exact reach commands and readback."""
    schema = plan.get("schema_version")
    observer = schema == "locolemotion_cycle_watch_design_v2"
    reach = schema == "locolemotion_reach_return_design_v1" or observer
    require(reach == (packet.get("schema_version") == "locolemotion_reach_return_input_v1"),
            "Crossed reach plan")
    if observer:
        from creature_reach_return_inputs import IMAGE
        require(plan.get("id") == "sdk2-cycle-watch-v2" and plan.get("route") == "sdk2-cycle-watch-route-v2"
                and plan.get("controller_sha256") == packet.get("controller_sha256") == IMAGE
                and packet.get("host") == "rapier_parry" and packet.get("validate_only") is False,
                "Changed observer walk")
    return reach


def case(folder, p, metadata, plan, route, *, stride_core=None):
    m, controls = capture(folder, p, metadata)
    # The legacy eight commands check construction. Only these just-recorded
    # replies are used for readback and all timing, angle and load predicates.
    n = plan["route_steps" if route else "steps"]
    require(p["decisions"] == n, "Role substitution")
    dynamic = dict(
        p,
        targets=[r["reply"]["targets"] for r in controls],
        target_bits=[r["reply"]["words"] for r in controls],
    )
    views, delivery = assess_one(m, dynamic, count=n)
    responses = [r["command"]["resolution"] for r in controls]
    path = "provider_absent" if p["arm"] == "baseline" else "none"
    require(
        all(q["fallback_reason"] in (path, "safe_no_actuation") for q in responses), "Wrong provider route"
    )
    lean = plan.get("schema_version") == "locolemotion_lean_return_design_v1"
    require(lean == (p.get("schema_version") == "locolemotion_lean_return_input_v1"), "Crossed warning plan")
    timed = plan.get("schema_version") == "locolemotion_timed_return_design_v1"
    require(timed == (p.get("schema_version") == "locolemotion_timed_return_input_v1"), "Crossed timing plan")
    plant = plan.get("schema_version") == "locolemotion_plant_return_design_v1"
    require(plant == (p.get("schema_version") == "locolemotion_plant_return_input_v1"), "Crossed contact plan")
    reach = reach_plan(plan, p)
    neutral = plan.get("schema_version") == "locolemotion_neutral_return_design_v4"
    require(neutral == (p.get("schema_version") == "locolemotion_neutral_return_input_v1"),
            "Crossed neutral plan")
    if neutral:
        from creature_neutral_return import IMAGE
        require(plan.get("id") == "sdk2-neutral-return-v4" and plan.get("route") == "sdk2-neutral-return-route-v4"
                and plan.get("controller_sha256") == p["controller_sha256"] == IMAGE and not p["validate_only"]
                and p["host"] == "rapier_parry", "Misbound neutral walk")
    tail = plan.get("schema_version") == "locolemotion_wave_tail_design_v1"
    require(tail == (p.get("schema_version") == "locolemotion_wave_tail_input_v1"), "Crossed tail plan")
    ramp = plan.get("schema_version") == "locolemotion_wave_ramp_design_v3"
    require(ramp == (p.get("schema_version") == "locolemotion_wave_ramp_input_v1"), "Crossed ramp plan")
    tail = tail or ramp
    if tail:
        from creature_wave_tail import IMAGE
        require(plan["id"] == ("sdk2-wave-ramp-v3" if ramp else "sdk2-wave-tail-v1")
                and plan["route"] == ("sdk2-wave-ramp-route-v3" if ramp else "sdk2-wave-tail-route-v1")
                and plan["controller_sha256"] == p["controller_sha256"] == IMAGE and not p["validate_only"]
                and p["host"] == "rapier_parry" and p["decisions"] == (1560 if route else 2160),
                "Wrong extended response")
    lean = lean or timed or plant or reach or neutral or tail
    early = plan.get("schema_version") == "locolemotion_jolt_lean_design_v1"
    require(early == (p.get("schema_version") == "locolemotion_jolt_lean_input_v1"), "Crossed Jolt response")
    if early:
        from creature_jolt_lean import previous, activation as early_measure
        previous(p)
        require(plan["id"] == "sdk2-jolt-lean-v1" and plan["route"] == "sdk2-jolt-lean-route-v1"
                and p["decisions"] == (300 if route else 1440) and not p["validate_only"]
                and p["controller_sha256"] == plan["controller_sha256"], "Unbound Jolt response")
    stride = early or lean or plan.get("schema_version") == "locolemotion_stride_transfer_design_v1"
    require(stride == ("continuation" in p) == (early or lean or p.get("schema_version") == "locolemotion_stride_transfer_input_v1")
            == (stride_core is not None), "Stride image mismatch")
    signed = stride or plan.get("schema_version") in ("locolemotion_signed_feedback_design_v2",
                                              "locolemotion_rapier_warning_design_v1")
    require(signed == (p["feedback_schema"] == "locolemotion_signed_feedback_session_v1"), "Feedback design")
    compare = (signed or plan.get("schema_version") == "locolemotion_jolt_effort_v1") and p["host"] == "godot_jolt"
    ledger = None
    if compare:
        import creature_jolt_measurement as meter
        ledger = meter.capture(p, m["samples"], controls)
        if ledger is not None:
            delivery["load"].update(
                channel="Solved velocity motor impulse", observed=ledger["observed"],
                peak_fraction=max(v["peak_fraction"] for v in ledger["motors"]), measured_impulse_available=True)
    require(ledger is not None or "jolt_meter" not in p, "Missing metered delivery")
    grade = screen(m, views, controls, plan["eligibility"], route,
                   None if ledger is None else ledger["nonzero_steps"], signed=signed, stride=stride, lean=lean, tail=tail, early=early)
    signals = project(views, controls)
    first = next((k for k, z in enumerate(signals["applied"]) if any(z)), None)
    witness = grade["first_witness"]
    failures = [
        k
        for k, v in (
            ("delivery", not delivery["eligible"]),
            ("contact", "ground" not in witness),
            ("effort", (p["host"] != "godot_jolt" or ledger is not None) and "effort" not in witness),
            ("provider", not any(q["fallback_reason"] == path for q in responses)),
            ("adaptation", p["arm"] != "baseline" and first is None),
        )
        if v
    ]
    require(p["arm"] != "baseline" or first is None, "Correction on absent provider")
    for k in ("ground_by_boundary", "height_by_boundary"):
        delivery.pop(k)
    valid = not failures
    report = dict(
        metadata=metadata,
        delivery=delivery,
        gate_failures=failures,
        delivery_eligible=valid,
        eligible=valid and grade["disposition"] == "eligible",
        screen=grade,
        first_nonzero_correction=first,
        adapted_count=sum(r["adaptation_applied"] for r in responses),
        observed=n + 1,
        profile=p["arm"],
    )
    if ledger is not None:
        report["solved_motors"] = ledger
    if compare:
        signals["timeline"] = meter.timeline(m["samples"], controls, report)
    if stride:
        from creature_stride_transfer_measurement import endpoints, activation, switch_signals
        report["stride"] = endpoints(p, m, views, controls, plan, report, route, ledger, lean=lean)
        if lean:
            from creature_lean_return_comparison import probes, snapshots
            if tail:
                if ramp:
                    from creature_wave_ramp import measure
                else:
                    from creature_wave_tail import measure
                report["activation"] = measure(folder, p, controls, stride_core, m["samples"])
            elif neutral:
                from creature_neutral_return import measure
                report["activation"] = measure(folder, p, controls, stride_core, m["samples"])
            elif plant or reach:
                from creature_plant_return_comparison import probes as contact_probes
                report["activation"] = contact_probes(p, controls, stride_core, m["samples"])
            else:
                report["activation"] = probes(p, controls, stride_core, views[:-1])
            signals["native_sample"] = snapshots(m["samples"])
        elif early:
            report["activation"] = early_measure(p, m["samples"], controls)
        else:
            report["activation"] = activation(p, controls, stride_core)
        signals.update(switch_signals(views, controls))
    elif signed and not route:
        from creature_signed_agreement import signed_row, ALL
        host = ALL[-1] if ledger is not None else p["host"]
        report["signed"] = signed_row(p, host, report, views)
    if plan.get("schema_version") == "locolemotion_rapier_warning_design_v1":
        from creature_rapier_warning import forecast
        signals["warnings"] = forecast(p, m["samples"], controls, delivery)
    return report, signals


def differences(left, right):
    # Compare signed zeros in commands as well as magnitudes.
    def changed(key, a, b):
        if key in ("baseline", "proposal", "applied", "canonical", "delivered"):
            return not match64(a, b)
        return a != b

    require(set(left) == set(right), "Crossed signals")
    return {
        k: next(
            (t for t, (x, y) in enumerate(zip(left[k], right[k], strict=True)) if changed(k, x, y)), None
        )
        for k in left
    }


def summarize(packets, cases, signals, route):
    index = {(p["name"], p["host"], p["arm"]): p["cell_id"] for p in packets}
    require(
        len(index) == len(packets) == 12 and set(index.values()) == set(cases) == set(signals),
        "Feedback denominator",
    )
    by_host = {k: [] for k in HOSTS}
    shared = []
    pairings = []

    def pair(a, b, kind):
        first = differences(signals[a], signals[b])
        together = cases[a]["eligible"] and cases[b]["eligible"]
        gain = None
        if kind == "profiles" and together:
            lhs = cases[a]["screen"]["raw_tracking"]
            rhs = cases[b]["screen"]["raw_tracking"]
            gain = {k: lhs[k]["error_m_s"] - rhs[k]["error_m_s"] for k in lhs}
        before = None
        if kind == "profiles":
            affected = first["applied"]
            before = any(
                first[k] is not None and (affected is None or first[k] <= affected)
                for k in ("height", "angle", "rate", "ground", "orientation", "baseline")
            )
        pairings.append(
            dict(
                left=a,
                right=b,
                comparison=kind,
                first=first,
                both_eligible=together,
                before_response=before,
                paired_error_reduction_m_s=gain,
            )
        )

    for body in sorted({v[0] for v in index}):
        for arm in ("baseline", "joint_population_27"):
            keys = [index[body, h, arm] for h in HOSTS]
            for left, right in combinations(keys, 2):
                pair(left, right, "hosts")
            for host, key in zip(HOSTS, keys, strict=True):
                if cases[key]["eligible"]:
                    by_host[host].append([body, arm])
            if all(cases[k]["eligible"] for k in keys):
                shared.append([body, arm])
        for host in HOSTS:
            pair(index[body, host, "baseline"], index[body, host, "joint_population_27"], "profiles")
    return dict(
        worlds=12,
        paired=pairings,
        measured_eligible=by_host,
        common=shared,
        route=route,
        all_delivered=all(x["delivery_eligible"] for x in cases.values()),
        observed_before_response=any(p["before_response"] for p in pairings),
        physical_acceptance_authority=False,
        training_data_authority=False,
        release_authority=False,
    )
