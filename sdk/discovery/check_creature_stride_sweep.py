"""Reconstruct assignments, sampled command effects, every veto and the full ranking."""
from contextlib import ExitStack
import collections
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
from unittest.mock import patch
import xml.etree.ElementTree as ET

import mujoco
from audit_gpu_portable_search import validate_observation
from check_creature_support_sweep import (
    block, block_pair, complete, episode, exact, h, j, narrow, recompute, study_base, verify_bindings, verify_delivery,
)
from creature_batch import bridge
from creature_gait_action import GaitCell
import creature_native as native
import creature_stride_rank as primary
import creature_stride_sweep as trial

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
PILOT = "creature_stride_sweep_route_v1.json"
EXECUTIONS = ((2, 0), (4, 1), (4, 0), (2, 1))
READ = (180, 181, 193, 208, 224, 240, 271, 303, 351, 423, 519)
LONG_READ = (*READ, 520, 600, 720, 840, 960, 1080, 1200, 1320, 1439)
DURATION_READ = (*LONG_READ, 1440, 1500, 1560, 1620, 1679)
REFS = {0: "fixed27", 1: "repeat", 2: "baseline", 3: "scheduler", 5: "rise_low", 7: "rise_mid"}


def factors(index):
    assert type(index) is int and 0 <= index < 216
    return [5 + 2*(index//108), 180 + 20*((index//18) % 6), 300 + 60*((index//3) % 6), 8 + index % 3]


def assignment(file, pos):
    assert type(pos) is int and pos >= 0
    if file == PILOT:
        assert pos < 32
        b, point = divmod(pos, 16)
        body, group, sign = 2*b + 2, 0, point % 2
        if point < 12:
            opening, index = (0, 2, 1, 3, 5, 7)[point//2], None
        else:
            index = ((0, 107, 125, 198), (17, 90, 108, 215))[b][point-12]
            opening = factors(index)[0]
    else:
        m = re.fullmatch(r"creature_stride_sweep_b([24])_p([01])_v1\.json", file)
        assert m and pos < 252
        body, phase = map(int, m.groups())
        # Invert the owner-specific rotation. Count six programs after each
        # reference, independently of the producer's conditional placement.
        shift = {(2, 0): 0, (4, 1): 1, (4, 0): 2, (2, 1): 3}[body, phase]
        logical = 4*(pos//4) + (pos + shift) % 4
        raw, inside = divmod(logical, 42)
        group = raw if not phase else 4 - 2*(raw//2) + raw % 2
        sign = (raw + phase) % 2
        section, choice = divmod(inside, 7)
        if choice:
            index = (19 + 73*(36*group + 6*section + choice - 1)) % 216
            opening = factors(index)[0]
        else:
            opening, index = (0, 1, 2, 3, 5, 7)[section], None
    role = f"r{opening}" if index is None else f"v{index:03d}"
    name = f"stride_{body}_{sign}_{group}_{role}_{pos:03d}"
    return dict(cell_id=name, body=body, start=sign, group=group, opening=opening, index=index,
                arm="candidate" if index is not None else REFS[opening], condition=1, seed=1062259,
                profile_id={2: "baseline", 3: "wave_0"}.get(opening, "joint_population_27"))


SEGMENT_PILOT = "creature_stride_sweep_route_v2.json"
SEGMENTS = 3


def read_bounds(file):
    # Derive the logical grid and offsets without the partition writer's table.
    if file == SEGMENT_PILOT:
        return PILOT, 0, 32
    match = re.fullmatch(r"creature_stride_sweep_b([24])_p([01])_s([0-9])_v2\.json", file)
    assert match is not None
    body, phase, k = map(int, match.groups())
    assert (body, phase) in EXECUTIONS and k < SEGMENTS
    size = [4 * len(range(i, 63, SEGMENTS)) for i in range(SEGMENTS)]
    return f"creature_stride_sweep_b{body}_p{phase}_v1.json", sum(size[:k]), sum(size[:k+1])


def independent_groups(items):
    assert len(items) == len(EXECUTIONS) * SEGMENTS
    accepted = []
    for i, (b, phase) in enumerate(EXECUTIONS):
        logical = f"creature_stride_sweep_b{b}_p{phase}_v1.json"
        entries = [None] * 252
        for k in range(SEGMENTS):
            item = items[i*SEGMENTS + k]
            file = item["file"]
            assert file == f"creature_stride_sweep_b{b}_p{phase}_s{k}_v2.json"
            group, first, stop = read_bounds(file)
            assert group == logical and len(item["episodes"]) == stop-first
            for pos, row in zip(range(first, stop), item["episodes"], strict=True):
                assert entries[pos] is None
                assert row["cell_id"] == assignment(group, pos)["cell_id"]
                entries[pos] = row
        assert all(r is not None for r in entries)
        accepted.append(dict(file=logical, episodes=entries))
    return accepted


def verified_segments(pilot, items, commit):
    if not __debug__:
        raise RuntimeError("Active assertions required")
    import creature_stride_segments as protocol
    assert pilot["file"] == SEGMENT_PILOT and pilot["worlds"] == 32 and pilot["coverage"]["complete"]
    assert len(items) == SEGMENTS * 4
    seen = set()
    for item in [pilot, *items]:
        name = item["archive_relative_path"]
        assert item["source_commit"] == commit and item["validation_agreement"] is True
        assert re.fullmatch("sdk2-" + re.escape(item["file"][:-5].replace("_", "-")) + "-[0-9a-f]{32}", name)
        assert name not in seen and item["worlds"] == read_bounds(item["file"])[2] - read_bounds(item["file"])[1]
        seen.add(name)
        if item is not pilot:
            ref = item["route_prerequisite"]
            assert ref["archive_relative_path"] == pilot["archive_relative_path"]
            assert ref["receipt_sha256"] == pilot["owner_receipt"]["sha256"]
    ranked = primary.summarize(protocol.join(items))
    independent = outcome(independent_groups(items))
    assert exact(ranked, independent)
    return independent


def verify_grid(file, c):
    if file.endswith("_v2.json"):
        logical, first, stop = read_bounds(file)
        assert c["stride_segment"] == dict(
            parent_panel=logical, first_slot=first, past_slot=stop,
            plan="creature_stride_segments_design_v2.json",
            sha256=h(D/"creature_stride_segments_design_v2.json"),
            segments=1 if file == SEGMENT_PILOT else SEGMENTS)
    else:
        assert "stride_segment" not in c
        logical, first, stop = file, 0, 32 if file == PILOT else 252
    pool = j(D/"creature_breadth_v1.json")["population_spec"]
    coefficient, = [p for p in pool["profiles"] if p["id"] == "joint_population_27"]
    absent, = [p for p in pool["profiles"] if p["id"] == "baseline"]
    clock = dict(coefficient, id="wave_0", schedule=dict(period_steps=348, swing_steps=72,
                                                        front_lag_steps=90, knee_peak_mrad=1835))
    records = []
    for i, (cell, speed) in enumerate(zip(c["cells"], c["initial_lateral_velocities_m_s"], strict=True)):
        role = assignment(logical, first + i)
        expected = dict(cell_id=role["cell_id"], descriptor=pool["descriptors"][role["body"]],
                        profile={2: absent, 3: clock}.get(role["opening"], coefficient),
                        motor_effectiveness=pool["conditions"][1]["motor_effectiveness"])
        assert exact(expected, cell) and speed == (.0045 if role["start"] else -.0045)
        records.append(role)
    assert len(records) == stop - first
    data = [c["cells"], c["initial_lateral_velocities_m_s"], records]
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert c["stride_inputs"] == dict(cells=len(records), sha256=hashlib.sha256(raw).hexdigest())
    return records


def request(role, tick, *, repeat=False, duration=False):
    assert type(duration) is bool and type(repeat) is bool
    if duration:
        assert repeat and role["index"] in (187, None) and role["opening"] == 7
        assert role["cell_id"].startswith("duration_")
    assert type(tick) is int and 0 <= tick < (1680 if duration else 1440 if repeat else 520)
    if repeat:
        assert role["index"] in (None, 187, 2, 109) and role["opening"] in REFS
    index = role["index"]
    opening = role["opening"]
    cmd = bridge._motion_command(tick, "clocked")
    if opening in (5, 7):
        initial = .25 if opening == 5 else .625
        k = min(64, max(0, tick-72))
        cmd["gait_amplitude"] = initial + (1-initial)*((192-2*k)*k*k)/262144
    if index is not None and tick >= 181:
        release, period, reach, n = factors(index)
        assert opening == release
        cmd["gait_family_id"] = f"discovery_stride_{period}_{reach}_{n}"
    return cmd


class Replay(GaitCell):
    """Inject only the independently specified command into the unmodified scalar stack."""

    def check_observation(self, observation):
        data = super().check_observation(observation)
        data["command"] = self.cmd
        return data

    def evaluate(self, snapshot, cmd):
        packet = snapshot["request"]
        saved = snapshot["stride_prior"]
        self.cmd = cmd
        self.memory = copy.deepcopy(packet["memory"])
        self.composition_memory = bridge.CompositionMemory(**copy.deepcopy(saved["composition"]))
        self.provider_memory = copy.deepcopy(saved["provider"])
        self.previous = list(saved["previous"])
        return self.step(dict(cell_id=self.cell_id, state=packet["state"], stability=snapshot["stability"],
                              kinematics=snapshot["kinematics"], descriptor_sha256=self.binding["descriptor_sha256"],
                              model_xml_sha256=self.binding["model_xml_sha256"]))


def replay(cell, role, row, prior, inspect, metadata, maximum, public, *, repeat=False, duration=False):
    tick = row["outer_step"]
    probes = DURATION_READ if duration else LONG_READ if repeat else READ
    cmd = request(role, tick, repeat=repeat, duration=duration)
    stride = row["stride"]
    assert set(stride) == {"family", "amplitude", "inputs"}
    assert stride["family"] == cmd["gait_family_id"] and exact(stride["amplitude"], cmd["gait_amplitude"])
    if public is not None:
        assert exact(cmd, public["request"]["command"]) and ("stride_prior" in public) == (tick in probes)
    if tick not in probes:
        assert stride["inputs"] is None
        return False
    data = stride["inputs"]
    assert set(data) == {"request", "kinematics", "stability", "stride_prior", "native_observation"}
    if public is not None:
        assert exact(data, {k: public[k] for k in data})
    assert exact(data["stride_prior"]["previous"], prior) and exact(cmd, data["request"]["command"])
    n = data["native_observation"]
    for k in ("time_s", "qpos", "qvel"):
        assert exact(row["prepared_" + k], n[k])
    validate_observation(dict(data, outer_step=tick), metadata, inspect.creature["compiled"])
    actual = inspect.evaluate(data, cmd)
    assert exact(data["request"], actual["request"]) and exact(row["binding"], actual["binding"])
    assert row["safe_no_actuation"] is actual["resolution"]["safe_no_actuation"]
    assert exact([narrow(v) for v in actual["native_targets"]], row["native_targets"])
    assert verify_delivery(cell, row, prior, maximum, actual) == verify_delivery(cell, row, prior, maximum, public)
    if role["index"] is None:
        return False
    stock = inspect.evaluate(data, dict(cmd, gait_family_id="lateral_wave"))
    changed = [narrow(v) for v in stock["native_targets"]] != row["native_targets"]
    assert not changed or tick > 180
    return changed


def full_projection(trace, controls, rows, tick):
    for slot, (x, c) in enumerate(zip(rows, controls, strict=True)):
        assert c["cell"] == slot and c["outer_step"] == tick and c["binding"] == x["binding"]
        assert exact(x["native_targets"], [narrow(v) for v in c["native_targets"]])
        assert x["safe_no_actuation"] is c["resolution"]["safe_no_actuation"]
        for k in ("time_s", "qpos", "qvel"):
            assert exact(x["prepared_" + k], c["native_observation"][k])
    for sub in range(5):
        for slot, x in enumerate(rows):
            raw, reduced = next(trace), x["samples"][sub]
            assert raw["step"] == tick*5 + sub + 1 and raw["cell"] == slot
            assert exact(raw["ctrl"], x["native_targets"])
            assert all(exact(raw[k], v) for k, v in reduced.items() if k != "contacts")
            assert reduced["contacts"] == [dict(native_index=h["native_index"], geom=h["geom"]) for h in raw["contacts"]]


def observe(proof, row, bounds):
    tick = row["outer_step"]
    for j, s in enumerate(row["samples"]):
        assert set(s) == {"time_s", "qpos", "qvel", "actuator_force_nm", "joint_force_nm",
                          "batch_contacts", "nefc", "overflow", "warnings", "contacts"}
        step = 5*tick + j + 1
        q = s["qpos"]
        if step == 1200:
            proof["start"] = q[:2]
        elif step == 2600:
            proof["end"] = q[:2]
        violations = []
        for x, (a, b) in zip(q[7:], bounds, strict=True):
            if x < a:
                violations.append(a-x)
            if x > b:
                violations.append(x-b)
        if violations:
            proof["first_crossing"] = proof["first_crossing"] or step
            proof["crossed_samples"] += 1
            proof["peak_excess"] = max(proof["peak_excess"], *violations)


def read_batch(core, c, audit, arc, roles, pre, full, stack):
    duration = c.get("study") in ("stride_duration_v1", "stride_duration_v2")
    repeat = duration or c.get("study") in ("stride_repeat_v1", "stride_breadth_v1")
    length = 1680 if duration else 1440 if repeat else 520
    if repeat:
        assert full and c["outer_steps"] == length
    checks = DURATION_READ if duration else LONG_READ if repeat else READ
    base = "native/" + audit["batch_id"] + "/"
    ids = audit["cell_indices"]
    size = len(ids)
    assert size == (2 if full else 4)
    tracks, actors, metas, bounds, proofs = [], [], [], [], []
    for slot, i in enumerate(ids):
        prefix = base + f"cell_{slot}/"
        world = arc.document(prefix + "creature.json")
        m = arc.document(prefix + "native-model.json")
        cell = c["cells"][i]
        actor = Replay(core, cell, seed=1062259)
        stack.callback(actor.close)
        assert exact(world, actor.creature) and exact(actor.binding, pre[i])
        tracks.append(episode(pre[i], world, c["initial_lateral_velocities_m_s"][i]))
        actors.append(actor)
        metas.append(m)
        xml = ET.fromstring(world["model_xml"])
        limits = [list(map(float, a.attrib["range"].split())) for a in xml.findall(".//joint")]
        assert len(limits) == 8 and all(lo < hi for lo, hi in limits)
        assert limits == [[j["lower_limit_rad"], j["upper_limit_rad"]]
                          for j in world["compiled"]["morphology"]["morphology_spec"]["joints"]]
        bounds.append(limits)
        proofs.append(dict(cell_id=roles[i]["cell_id"], checked=[], changed=[], crossed_samples=0,
                           first_crossing=None, peak_excess=0.))
    stream = map(json.loads, arc.lines(base+"compact.jsonl"))
    ctl = map(json.loads, arc.lines(base+"controller.jsonl")) if full else None
    trace = map(json.loads, arc.lines(base+"trace.jsonl")) if full else None
    if not full:
        assert base+"controller.jsonl" not in arc.inventory and base+"trace.jsonl" not in arc.inventory
    values = [[0.] * 8 for _ in ids]
    applied, nonzero = [0]*size, [0]*size
    high = [[] for _ in ids]
    for tick in range(length):
        rows = [next(stream) for _ in ids]
        public = [next(ctl) for _ in ids] if full else [None]*size
        if full:
            full_projection(trace, public, rows, tick)
        (block_pair if full else block)(rows, tracks, tick, c["timestep_s"])
        for pos, (i, row) in enumerate(zip(ids, rows, strict=True)):
            assert set(row) == {"schema_version", "cell", "outer_step", "binding", "stride", "prepared_time_s",
                                "prepared_qpos", "prepared_qvel", "native_targets", "safe_no_actuation", "delivery", "samples"}
            cell = c["cells"][i]
            proof = proofs[pos]
            speed = tracks[pos]["speed"]
            if replay(cell, roles[i], row, values[pos], actors[pos], metas[pos], speed, public[pos],
                      repeat=repeat, duration=duration):
                proof["changed"].append(tick)
            if tick in checks:
                proof["checked"].append(tick)
            values[pos], stats = verify_delivery(cell, row, values[pos], speed, public[pos])
            applied[pos] += stats[1]
            nonzero[pos] += stats[2]
            observe(proof, row, bounds[pos])
            if repeat and tick == 519:
                tracks[pos]["screen"] = tracks[pos]["metrics"].copy()
                proof["screen_end"] = proof.pop("end")
            if duration:
                # Classify the measured angle directly by its cosine and find runs
                # independently of the incremental monitor in the native reader.
                x, y = row["prepared_qpos"][4:6]
                high[pos].append(tick >= 182 and 1.-2.*(x*x+y*y) < math.cos(.2))
                if tick == 1439:
                    tracks[pos]["reference"] = tracks[pos]["metrics"].copy()
                    proof["reference_end"] = row["samples"][-1]["qpos"][:2]
                if tick == 1679:
                    proof["events"] = tracks[pos]["diagnostics"].copy()
                    proof["warning"] = next((k for k in range(184, 1680) if all(high[pos][k-2:k+1])), None)
            if repeat and tick == length-1:
                proof["end"] = row["samples"][-1]["qpos"][:2]
    for handle in (stream, ctl, trace):
        assert handle is None or next(handle, None) is None
    assert exact(proofs, audit["audit"]["stride_delivery"])
    stats = [dict(applied=a, nonzero=b) for a, b in zip(applied, nonzero, strict=True)]
    return tracks, proofs, stats


def checked_window(row):
    p = row["proof"]
    assert p["checked"] == list(READ)
    assert p["cell_id"] == row["cell_id"] and (not p["changed"] or row["arm"] == "candidate")
    assert p["end"] == [row["metrics"][k+"_displacement_m"] for k in ("forward", "lateral")]
    dx, dy = [a-b for a, b in zip(p["end"], p["start"], strict=True)]
    valid = row["eligible"] and p["first_crossing"] is None
    dt = 280/120
    return dict(displacement=dx, lateral=dy, excess=max(0., dx - .2*dt), safe=valid,
                moving=dx > 0. and p["end"][0] > 0., delivered=len(p["changed"]) > 0,
                tracking=math.hypot(dx/dt-.2, dy/dt) if valid else None)


def verify_images(folder, receipt):
    """Read the recorded commands and environment independently of the launcher's dispatch."""
    c = receipt["contract"]
    prior = j(D/"creature_route_v2.json")["core_sha256"]
    discovery, baseline = c["core_sha256"], c["baseline_core_sha256"]
    assert prior == j(D/"gpu_batch_execution_v1.json")["core_sha256"]
    assert len({prior, discovery, baseline}) == 3
    runtimes = receipt["bindings"]["runtime"]
    resolvers = {}
    extra = c.get("study") == "stride_duration_v2"
    legacy, schedule = discovery, None
    if extra:
        plan = D/"creature_stride_duration_design_v2.json"
        schedule = h(plan)
        legacy = j(D/"creature_stride_sweep_design_v1.json")["core_sha256"]
        assert c["stride_duration"] == dict(plan=plan.name, sha256=schedule)
        assert c["design_sha256"] == h(D/"creature_stride_sweep_design_v1.json")
        assert j(plan)["core_sha256"] == discovery and len({baseline, prior, legacy, discovery}) == 4
    for digest in ((baseline, prior, legacy, discovery) if extra else (baseline, prior, discovery)):
        image, = [Path(k) for k, value in runtimes.items() if value == digest]
        assert image.resolve(strict=True) == image and image.is_relative_to(E.resolve()) and h(image) == digest
        resolvers[digest] = str(image)
    base = {"measurement", "quadruped", "portable"}
    archived = {"graph-execution", "motor-task", "motor-route", "creature-native", "creature-readback",
                "creature-capture", "creature-trajectory"}
    checks = {k["name"]: k["module"] for k in c["safety_controls"]}
    assert base | archived | {"stride-images"} <= checks.keys() and len(checks) == len(c["safety_controls"])
    old_tests = {"creature-controller", "gait-action", "support-feedback", "preventive-stroke",
                 "stride-action", "stride-images", "stride-repeat"} if extra else set()
    if extra:
        assert old_tests | {"stride-clock"} <= checks.keys()
        assert checks["stride-clock"] == "test_creature_stride_clock"
        for key, sha in (("original", legacy), ("duration", discovery)):
            pin = j(plan)["images"][key]
            path = E.resolve()/pin["path"]
            assert pin["sha256"] == sha and str(path) == resolvers[sha] and path.stat().st_size == pin["byte_length"]
    images = {key: baseline if key in base else prior if key in archived else
              legacy if key in old_tests else discovery for key in checks}
    assert c["gate_images"] == images and receipt["gate_images"] == dict(images, runtime=discovery)
    roles = ["runtime"] + ([] if receipt["synthetic"] else ["native", "reader"])
    for name in [*checks, *roles]:
        leaf = j(folder/(name if name in ("native", "reader") else name + "-gate")/"leaf.json")
        cmd, env = leaf["command"], leaf["env"]
        sha = images.get(name, discovery)
        assert env["QUADRUPED_TEST_CORE"] == env["SPORESPORE_LOCOMOTION_LIBRARY"] == resolvers[sha]
        assert env["PORTABLE_BATCH_BASELINE_CORE"] == resolvers[baseline]
        assert env.get("LOCO_STRIDE_FIXTURE_CORE") == (resolvers[prior] if name == "stride-images" else None)
        assert env.get("LOCO_STRIDE_TEST_DESIGN") == (c["design_sha256"] if sha == legacy else None)
        assert env.get("LOCO_DURATION_TEST_DESIGN") == (schedule if sha == discovery else None)
        if name in checks:
            assert cmd[1:] == ["-B", "-m", "unittest", "-v", checks[name]]
        else:
            assert cmd.count("--core") == 1 and cmd[cmd.index("--core")+1] == resolvers[discovery]
            assert Path(cmd[2]).name == "creature_native.py"
            assert {"runtime": "--check-only", "native": "--permit", "reader": "--audit"}[name] in cmd


def study(folder, file, commit):
    receipt, arc, out = study_base(folder, file, commit)
    verify_images(folder, receipt)
    c = receipt["contract"]
    roles = verify_grid(file, c)
    pre = receipt["preflight"]["bindings"]
    verify_bindings(pre, roles)
    full = file in (PILOT, SEGMENT_PILOT)
    assert c["study"] == "stride_sweep_v1" and c["outer_steps"] == 520 and c["timestep_s"] == 1/600
    assert c["seed"] == 1062259 and not any(receipt[k] for k in native.FLAGS)
    assert c["maximum_worlds_per_batch"] == (2 if full else 4)
    runtimes = receipt["bindings"]["runtime"]
    path, = [Path(k) for k, digest in runtimes.items() if digest == c["core_sha256"] and k.lower().endswith(".dll")]
    assert path.resolve(strict=True).is_relative_to(E.resolve()) and h(path) == c["core_sha256"]
    a = receipt["audit"]
    metrics, probes, delivery, events = [], [], [], []
    with ExitStack() as trap:
        for name in ("MjModel", "MjData", "mj_step", "mj_step1", "mj_step2", "mj_forward"):
            trap.enter_context(patch.object(mujoco, name, side_effect=AssertionError("Physics in stride review")))
        core = bridge.LocomotionCore(path)
        for index, batch in enumerate(a["batches"]):
            with ExitStack() as local:
                tracks, proof, counts = read_batch(core, c, batch, arc, roles, pre, full, local)
            m = [x["metrics"] for x in tracks]
            assert exact(m, batch["audit"]["metrics"])
            assert exact(m, receipt["worker"]["groups"][index]["result"]["metrics"])
            metrics.extend(m)
            probes.extend(proof)
            delivery.extend(counts)
            events.extend(x["diagnostics"] for x in tracks)
    complete(arc)
    assert len(metrics) == len(pre) == len(roles) == len(probes) == len(events)
    assert exact(metrics, a["metrics"]) and h(path) == c["core_sha256"]
    if full:
        coverage = out["coverage"]
        assert coverage["complete"] and coverage["worlds"] == coverage["identities_checked"] == 32
        assert coverage["reference_checked"] == coverage["compact_checked"] == 16640
        assert coverage["matched_repeats"] == 4
        assert coverage["stride_delivery"] == {str(i): p["changed"] for i, p in enumerate(probes)}
        assert all(bool(v["changed"]) == (r["index"] is not None) for r, v in zip(roles, probes, strict=True))
        out["pilot_probes"] = probes
    else:
        episodes = primary.measure(file, metrics, pre, probes)
        for i, row in enumerate(episodes):
            assert exact(roles[i], {k: row[k] for k in roles[i]})
            score = recompute(metrics[i], 520*5*c["timestep_s"])
            assert exact(score, {k: row[k] for k in score}) and exact(row["window"], checked_window(row))
            assert set(row["failure_codes"])-{"no_actuator_force", "no_ground_contact"} == set(events[i])
        out.update(episodes=episodes)
    for item, p in zip(events, probes, strict=True):
        if p["first_crossing"] is not None:
            item["joint"] = p["first_crossing"]
    assert h(folder/"receipt.json") == out["owner_receipt"]["sha256"]
    return dict(out, file=file, validation_agreement=True, source_commit=commit, confirmed_gain=False,
                delivery=delivery, first_breach=events, physical_acceptance_authority=False,
                release_authority=False, training_data_authority=False)


def outcome(items):
    assert len(items) == 4
    starts = {}
    for (b, phase), item in zip(EXECUTIONS, items, strict=True):
        file = item["file"]
        assert file == f"creature_stride_sweep_b{b}_p{phase}_v1.json" and len(item["episodes"]) == 252
        for i, row in enumerate(item["episodes"]):
            role = assignment(file, i)
            assert exact(role, {k: row[k] for k in role})
            score = recompute(row["metrics"], 2600*(1/600))
            assert exact(score, {k: row[k] for k in score}) and exact(checked_window(row), row["window"])
            name = (b, role["start"], role["arm"], role["group"] if role["index"] is None else role["index"])
            assert name not in starts
            starts[name] = row
    assert len(starts) == 1008
    agreement = []
    for body, sign in EXECUTIONS:
        disagree = sum(starts[body, sign, "fixed27", k]["eligible"] != starts[body, sign, "repeat", k]["eligible"]
                       for k in range(6))
        agreement.append(dict(body=body, start=sign, comparisons=6, matching_eligibility=6-disagree))
    variants, passed = [], []
    counts = collections.Counter()
    for i in range(216):
        which = "rise_mid" if i >= 108 else "rise_low"
        cases, failures, gains = [], set(), []
        for b, t in EXECUTIONS:
            item = starts[b, t, "candidate", i]
            proof = item["proof"]
            refs = [starts[b, t, which, group] for group in range(6)]
            reasons = item["failure_codes"].copy()
            if proof["first_crossing"] is not None:
                reasons.append("joint")
            if len(proof["changed"]) == 0:
                reasons.append("no_delivery")
            x = proof["end"][0] - proof["start"][0]
            if x <= 0 or proof["end"][0] <= 0:
                reasons.append("no_progress")
            safe = [p["proof"] for p in refs if not p["failure_codes"] and p["proof"]["first_crossing"] is None]
            margin = None
            if len(safe) != 6:
                reasons.append("reference_veto")
            elif item["eligible"] and proof["first_crossing"] is None:
                margin = min(x - (p["end"][0]-p["start"][0]) for p in safe)
                gains.append(margin)
                if not margin > 0.:
                    reasons.append("no_gain")
            failures.update(reasons)
            cases.append(dict(body=b, start=t, cell=item["cell_id"], reasons=reasons, margin=margin))
        counts.update(failures)
        score = None
        if not failures:
            assert len(gains) == 4
            score = [min(gains), math.fsum(gains)/4]
            passed.append(i)
        variants.append(dict(index=i, factors=factors(i), cases=cases, score=score, reasons=sorted(failures)))
    passed.sort(key=lambda key: variants[key]["score"], reverse=True)
    return dict(variants=variants, ranking=passed, leads=passed[:3], failure_counts=dict(counts),
                control_agreement=agreement, confirmed_gain=False, training_data_authority=False,
                automatic_adoption=False, release_authority=False)


def verified_role(name, contract, commit):
    if not __debug__:
        raise RuntimeError("Active assertions required")
    if contract.endswith("_v2.json"):
        read_bounds(contract)
    else:
        assert contract in (trial.ROUTE, *trial.FILES)
    assert re.fullmatch("sdk2-" + re.escape(contract[:-5].replace("_", "-")) + "-[0-9a-f]{32}", name)
    folder = E/name
    assert folder.resolve(strict=True) == E.resolve(strict=True)/name
    for branch in ("HEAD", "origin/main", "main"):
        assert subprocess.check_output(["git", "rev-parse", branch]).decode().strip() == commit
    assert not subprocess.check_output(["git", "status", "--short"])
    result = study(folder, contract, commit)
    assert not subprocess.check_output(["git", "status", "--short"])
    assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == commit
    return result


def verified_ranking(items):
    if not __debug__:
        raise RuntimeError("Active assertions required")
    original = primary.summarize({x["file"]: x["episodes"] for x in items})
    independent = outcome(items)
    assert exact(original, independent)
    return independent


if __name__ == "__main__":
    print(json.dumps(verified_role(os.environ["LOCO_STRIDE_ARCHIVE"], os.environ["LOCO_STRIDE_FILE"],
                                   os.environ["LOCO_STRIDE_COMMIT"]), allow_nan=False, separators=(",", ":")))
