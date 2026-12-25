"""Prospectively balanced discovery grid with a full dual-recording pilot."""
import hashlib
import json
from pathlib import Path

from audit_gpu_batch_execution import same_bits
from creature_batch import require
import creature_capture as capture
import creature_gait_transfer as source
from creature_gait_schedule import HERE, population, read
import creature_opening_amplitude as original
from creature_support_sweep import same_pilot
import creature_stride_action as policy
from creature_stride_action import Batch, Cell, amplitude

STUDY = "stride_sweep_v1"
PLAN = "creature_stride_sweep_design_v1.json"
DESIGN_SHA = "930cd1299a16c571885a9110866a2e7e4c62d8e2e02ac2741a528c85797e248e"
ROUTE = "creature_stride_sweep_route_v1.json"
TARGETS = ((2, 0), (4, 1), (4, 0), (2, 1))
FILES = {f"creature_stride_sweep_b{b}_p{phase}_v1.json": (b, phase) for b, phase in TARGETS}
TESTS = [
    ("stride-action", "test_creature_stride_action", 23),
    ("stride-sweep", "test_creature_stride_sweep", 19),
    ("stride-rank", "test_creature_stride_rank", 20),
    ("stride-images", "test_creature_stride_images", 16),
]
# Native gates already include the capture and trajectory modules on both roles.
GATES = original.support.GATES + original.TESTS + TESTS
SEED = 1062259
COUNT = 216
CONTROL = dict(zip((0, 7, 14, 21, 28, 35), policy.REFERENCES, strict=True))
PILOT_INDICES = (0, 107, 125, 198, 17, 90, 108, 215)
WIDTH = 2
STEPS = 520


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def design():
    require(digest(HERE/PLAN) == DESIGN_SHA, "Changed stride design")
    return read(PLAN)


# These exact inherited protocols validate contracts sealed with the earlier images.
# The runtime gate, worker and reader always use the opt-in image.
BASELINE_TESTS = (
    ("measurement", "test_actuation_measurement", 7),
    ("quadruped", "test_gpu_quadruped_probe", 10),
    ("portable", "test_portable_search", 11),
)
FIXTURE_TESTS = (
    ("graph-execution", "test_gpu_batch_execution", 7),
    ("motor-task", "test_motor_effectiveness_task", 7),
    ("motor-route", "test_gpu_motor_effectiveness", 5),
    ("creature-native", "test_creature_native", 22),
    ("creature-readback", "test_creature_readback", 12),
    ("creature-capture", "test_creature_capture", 10),
    ("creature-trajectory", "test_creature_trajectory_search", 6),
)


def stride_study(c):
    if c.get("study") in ("stride_duration_v1", "stride_duration_v2"):
        if c["study"] == "stride_duration_v2":
            import creature_stride_clock as duration
        else:
            import creature_stride_duration as duration
        return (c.get("stride_duration") == dict(plan=duration.PLAN, sha256=duration.PLAN_SHA)
                and "stride_repeat" not in c and "stride_breadth" not in c
                and c["campaign_id"] + ".json" in (duration.ROUTE, *duration.FILES)
                and c["outer_steps"] == duration.STEPS and c["capture_mode"] == "full")
    if "stride_duration" in c:
        return False
    if c.get("study") == "stride_breadth_v1":
        import creature_stride_breadth as breadth
        return (c.get("stride_breadth") == dict(plan=breadth.PLAN, sha256=breadth.PLAN_SHA)
                and "stride_repeat" not in c and c["campaign_id"] + ".json" in (breadth.ROUTE, *breadth.FILES)
                and c["outer_steps"] == 1440 and c["capture_mode"] == "full")
    if c.get("study") == "stride_repeat_v1":
        import creature_stride_repeat as repeat
        return (c.get("stride_repeat") == dict(plan=repeat.PLAN, sha256=repeat.PLAN_SHA)
                and c["campaign_id"] + ".json" in (repeat.ROUTE, *repeat.FILES)
                and c["outer_steps"] == 1440 and c["capture_mode"] == "full")
    return c.get("study") == STUDY and "stride_repeat" not in c


def gate_images(c, suites):
    if c.get("study") == "stride_duration_v2":
        import creature_stride_clock as extended
        return extended.gate_images(c, suites)
    spec = design()
    require(stride_study(c) and c["design_sha256"] == DESIGN_SHA
            and spec["core_sha256"] == c["core_sha256"]
            and len({spec["ordinary_core_sha256"], spec["prior_core_sha256"],
                     c["core_sha256"], c["baseline_core_sha256"]}) == 4,
            "Stride image roles")
    require(len(suites) == len({name for name, _, _ in suites})
            and set(BASELINE_TESTS + FIXTURE_TESTS).issubset(suites)
            and c["safety_controls"] == [dict(name=n, module=m, count=k) for n, m, k in suites],
            "Stride test manifest")
    return {suite[0]: (c["baseline_core_sha256"] if suite in BASELINE_TESTS else
                       spec["prior_core_sha256"] if suite in FIXTURE_TESTS else c["core_sha256"])
            for suite in suites}


def fixture_path(c, path, archive):
    require(stride_study(c) and path is not None, "Missing stride fixture core")
    file = Path(path).resolve(strict=True)
    require(file.is_file() and file.is_relative_to(archive.resolve(strict=True))
            and digest(file) == design()["prior_core_sha256"], "Stride fixture binding")
    return file


def gate_launch(folder, name):
    return json.loads((folder / (name + "-gate") / "leaf.json").read_bytes())


def check_gate_images(folder, c, suites, baseline, fixture, core):
    """Verify the contained launch records before any claim, then on every recheck."""
    required = gate_images(c, suites)
    files = {digest(p): str(p) for p in (baseline, fixture, core)}
    legacy, plan = c["core_sha256"], None
    if c.get("study") == "stride_duration_v2":
        import creature_stride_clock as extended
        previous = extended.image("original")
        legacy, plan = digest(previous), extended.PLAN_SHA
        require(core == extended.image("duration") and legacy not in files, "Duration runtime role")
        files[legacy] = str(previous)
    require(c["gate_images"] == required and len(files) == (4 if plan else 3) and files[c["core_sha256"]] == str(core)
            and files[c["baseline_core_sha256"]] == str(baseline), "Stride gate image binding")
    observed = {}
    for name, module, _ in [*suites, ("runtime", None, 0)]:
        launch = gate_launch(folder, name)
        env, argv = launch["env"], launch["command"]
        sha = required[name] if module else c["core_sha256"]
        require(env["QUADRUPED_TEST_CORE"] == env["SPORESPORE_LOCOMOTION_LIBRARY"] == files[sha]
                and env["PORTABLE_BATCH_BASELINE_CORE"] == str(baseline)
                and env.get("LOCO_STRIDE_TEST_DESIGN") == (DESIGN_SHA if sha == legacy else None)
                and env.get("LOCO_DURATION_TEST_DESIGN") == (plan if sha == c["core_sha256"] else None)
                and env.get("LOCO_STRIDE_FIXTURE_CORE") == (str(fixture) if name == "stride-images" else None),
                "Stride child image")
        if module:
            require(argv[1:] == ["-B", "-m", "unittest", "-v", module], "Stride test child")
        else:
            require(argv[-3:] == ["--core", str(core), "--check-only"], "Stride runtime image")
        observed[name] = sha
    return observed


def dependencies():
    names = [ROUTE, *FILES, PLAN, "creature_stride_sweep.py", "creature_stride_action.py",
             "creature_stride_rank.py", "creature_stride_delivery.py", "check_creature_stride_sweep.py",
             "test_creature_gait_action.py", "test_creature_batch.py", "check_creature_support_sweep.py",
             *(m + ".py" for _, m, _ in TESTS)]
    basis = [HERE.parent.parent / row["path"] for row in design()["sources"]]
    return list(dict.fromkeys([*original.dependencies(), *basis, *(HERE/f for f in names)]))


def order(body, phase):
    # Two groups make 84 starts, a multiple of four. Reverse the group pairs
    # but keep the parity within each pair. A given variant sees each device
    # slot once across the four owners, and both signs on each body.
    shift = TARGETS.index((body, phase))
    for base in ((0, 2, 4) if phase == 0 else (4, 2, 0)):
        for j in range(84):
            slot = (j//4)*4 + (j+shift)%4
            group, local = base + slot//42, slot%42
            sign = (phase + group) % 2
            if local in CONTROL:
                yield sign, group, CONTROL[local], None
            else:
                n = local - sum(i < local for i in CONTROL)
                index = (73*(36*group + n) + 19) % COUNT
                yield sign, group, policy.FACTORS[index][0], index


def panel(file):
    require(file in FILES or file == ROUTE, "Unrecognized stride owner")
    spec = read(source.source.SOURCE)["population_spec"]
    choices = source.proposals(spec, source.donors(read(source.PREVIOUS)))
    cells, speeds, names = [], [], []

    def append(body, start, group, arm, index):
        profile = choices[{0: 0, 1: 1, 2: 2, 3: 4, 5: 0, 7: 0}[arm]][1]
        require(profile["id"] == amplitude.PROFILES[arm], "Unrecognized stride provider")
        target = f"v{index:03d}" if index is not None else f"r{arm}"
        cell_id = f"stride_{body}_{start}_{group}_{target}_{len(names):03d}"
        require(policy.parse(cell_id) == (arm, index), "Crossed stride role")
        cells.append(dict(cell_id=cell_id, profile=profile, descriptor=spec["descriptors"][body],
                          motor_effectiveness=spec["conditions"][1]["motor_effectiveness"]))
        speeds.append((-.0045, .0045)[start])
        names.append(dict(cell_id=cell_id, body=body, condition=1, start=start, group=group,
                          arm=amplitude.ARMS[arm] if index is None else "candidate", opening=arm, index=index,
                          profile_id=profile["id"], seed=SEED))

    if file == ROUTE:
        for j, body in enumerate((2, 4)):
            for arm in (0, 2, 1, 3, 5, 7):
                for sign in (0, 1):
                    append(body, sign, 0, arm, None)
            for t in range(4):
                index = PILOT_INDICES[4*j+t]
                append(body, t % 2, 0, policy.FACTORS[index][0], index)
        require(len(cells) == 32, "Incomplete stride pilot")
    else:
        body, phase = FILES[file]
        for role in order(body, phase):
            append(body, *role)
        require(len(cells) == 252 and sorted(x["index"] for x in names if x["arm"] == "candidate")
                == list(range(COUNT)), "Incomplete stride panel")
    require(len({v["cell_id"] for v in cells}) == len(cells), "Duplicate stride identity")
    return cells, speeds, names


def population_pin(file):
    items = panel(file)
    raw = json.dumps(items, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf8")
    return dict(cells=len(items[0]), sha256=hashlib.sha256(raw).hexdigest())


def declaration(file):
    from creature_native import gates
    plan = design()
    pilot = file == ROUTE
    c = read(source.ROUTE)
    for k in ("cells", "initial_lateral_velocities_m_s", "gait_transfer"):
        del c[k]
    mode = "route_ghost" if pilot else "development_discovery"
    c["ledger_scope"]["authority_mode"] = "development_route_ghost" if pilot else mode
    c["production_entrypoints"].extend("sdk/discovery/" + k for k in (
        "creature_capture.py", "creature_support_delivery.py", "creature_stride_action.py",
        "creature_stride_sweep.py", "creature_stride_delivery.py", "creature_stride_rank.py"))
    c.update(
        study=STUDY, mode=mode, campaign_id=file[:-5], purpose=plan["question"],
        core_sha256=plan["core_sha256"], seed=SEED, predecessor=plan["predecessor"],
        stride_inputs=population_pin(file), design_sha256=DESIGN_SHA,
        readback=dict(mode="shared_snapshot", reference_check=pilot),
        maximum_worlds_per_batch=WIDTH if pilot else 4, outer_steps=STEPS,
        maximum_reader_wall_seconds=3600, maximum_worker_wall_seconds=3600, minimum_free_storage_bytes=48 * 2**30,
        compact_capture=capture.POLICY, capture_mode="full" if pilot else "compact_v1",
        decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
        coverage=plan["pilot" if pilot else "discovery"],
        covered_code_path_risks=plan["risks"], not_covered=plan["excluded"],
    )
    if not pilot:
        c["capture_reference"] = dict(path="sdk/discovery/" + ROUTE, sha256=digest(HERE/ROUTE))
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    c["gate_images"] = gate_images(c, gates(c))
    return c


def validate(c):
    file = c["campaign_id"] + ".json"
    require(file == ROUTE or file in FILES, "Unbound stride owner")
    spec = design()
    require(same_bits(c, declaration(file)) and same_bits(c["selection"], population.DEFAULT_SELECTION)
            and len(policy.FACTORS) == len(set(policy.FACTORS)) == COUNT
            and spec["axes"] == [list(row) for row in policy.AXES] and spec["seed"] == SEED
            and spec["pilot_indices"] == list(PILOT_INDICES) and spec["probes"] == list(policy.PROBES)
            and spec["files"] == [ROUTE, *FILES] and spec["controls"] == [amplitude.ARMS[k] for k in policy.REFERENCES]
            and spec["prior_core_sha256"] != c["core_sha256"], "Stride grid, controls, build or budget changed")
    for basis in spec["sources"]:
        path = HERE.parent.parent / basis["path"]
        if basis["path"] == "sdk/core/src/stride_discovery.rs":
            validate_clock_source(path, basis)
        elif basis["path"] == "sdk/core/src/runtime.rs":
            validate_pre_reach(path, basis)
        else:
            require(path.stat().st_size == basis["byte_length"] and digest(path) == basis["sha256"],
                    "Changed stride basis")


# Pin both sides of the opt-in reach change. The old sweep and the
# fourteen-second controls keep their own declarations and libraries.
BEFORE_REACH = "d4aa1366ce8014978110a23b65e5eeaae4048a33"
AFTER_REACH = "069748ebfb13e49f8d02f84d87ef213013bf4491"
REACH_SOURCES = {
    "sdk/core/src/runtime.rs": (
        (183804, "9ff01c67823486c1d5d7cc5822eb877200c53f54a7dc7ef0e45298b1ae3a5208"),
        (189087, "5eaffdc0c1877473a7fb41014c032d3fd6d04fa59afd3b683cdc1139afbc051a")),
    "sdk/core/src/stride_discovery.rs": (
        (12576, "ef408df65fac30e4663f78f1b98dbdb3084cf680050edb1d29bd90f16032da05"),
        (12767, "c537edade90e86516b6afef3f0939f5fe35ee3e987b34dce951fca58026d4e2c")),
}


def validate_pre_reach(path, basis):
    import subprocess
    relative = basis["path"]
    root = HERE.parent.parent
    require(relative in REACH_SOURCES and path == root / relative and path.resolve(strict=True) == path,
            "Stride source path")
    previous, current = REACH_SOURCES[relative]
    require((basis["byte_length"], basis["sha256"]) == previous
            and (path.stat().st_size, digest(path)) == current, "Changed reach source")
    for version, pin in ((BEFORE_REACH, previous), (AFTER_REACH, current)):
        raw = subprocess.check_output(["git", "show", version + ":" + relative], cwd=root)
        require((len(raw), hashlib.sha256(raw).hexdigest()) == pin, "Changed published stride source")


def validate_clock_source(path, basis):
    # The legacy comparison and its controls still bind their original source.
    # Also require the reviewed successor bytes in this checkout. No other
    # revision or path may stand in for either side of this transition.
    import subprocess
    previous = "746d02963e071e1b079c7914d7f1762c32a23e46"
    relative = "sdk/core/src/stride_discovery.rs"
    root = HERE.parent.parent
    require(path == root / relative and path.resolve(strict=True) == path
            and basis["path"] == relative and basis["byte_length"] == 9950
            and basis["sha256"] == "490f9e77dc39b1f4f96d5e9f65319306f57b6fcc3f253d118ce8590acdc93337",
            "Stride source identity")
    raw = subprocess.check_output(["git", "show", previous + ":" + relative], cwd=root)
    require(len(raw) == basis["byte_length"] and hashlib.sha256(raw).hexdigest() == basis["sha256"],
            "Changed stride clock source")
    length, clock = REACH_SOURCES[relative][0]
    validate_pre_reach(path, dict(path=relative, byte_length=length, sha256=clock))


def expand(c):
    validate(c)
    cells, starts, _ = panel(c["campaign_id"] + ".json")
    c.update(cells=cells, initial_lateral_velocities_m_s=starts)


def expanded(file):
    c = declaration(file)
    expand(c)
    c["naconmax"] = len(c["cells"]) * c["naconmax_per_world"]
    return c


def check_projection(c, full, declared):
    file = c["campaign_id"] + ".json"
    require(file in FILES and declared == HERE/ROUTE and same_bits(c, expanded(file))
            and same_bits(full["contract"], expanded(ROUTE)), "Sweep projection contracts")
    from creature_comparison import ready
    from creature_native import gates
    ready(full, full["source_commit"], full["bindings"], expanded(ROUTE), {n: v for n, _, v in gates(c)})
    require(full["comparison_route_coverage"]["complete"] is True, "Missing sweep pilot coverage")


def coverage(folder, c, audit):
    return verify_full(folder, c, audit, panel(ROUTE), policy, STEPS, [(i, i+4) for i in (0, 1, 16, 17)], 8)


def verify_full(folder, c, audit, declared, engine, length, pairs, programs):
    cells, speeds, names = declared
    n = len(names)
    total = n * length
    from creature_comparison import lane
    protocol = lane(c)
    require(protocol is not None and same_bits(c, protocol.expanded(protocol.ROUTE)) and audit["ok"] and not audit["synthetic"]
            and audit["gpu_worlds"] == n and audit["controller_rows_replayed"] == total
            and audit["native_rows_verified"] == 5*total and audit["reader_world_build_count"] == 0
            and audit["readback"]["reference_observations_checked"] == total
            and audit["capture"] == capture.report(total, True)
            and len(audit["metrics"]) == n and [b["cell_indices"] for b in audit["batches"]]
            == [list(range(i, i+WIDTH)) for i in range(0, n, WIDTH)], "Incomplete full sweep pilot")
    from creature_stride_rank import validate_bindings
    first = [None] * n
    active, limited, absent = set(), set(), set()
    counts, previous, initial = [0]*n, [[0.]*8 for _ in cells], {}
    masks, step_count = set(), 0
    probes = {}
    providers = {"fixed27": policy.wave.base.PROVIDER_ID, "repeat": policy.wave.base.PROVIDER_ID,
                 "scheduler": policy.wave.PROVIDER, "candidate": policy.wave.base.PROVIDER_ID,
                 "rise_low": policy.wave.base.PROVIDER_ID, "rise_mid": policy.wave.base.PROVIDER_ID}
    for batch in audit["batches"]:
        path = folder/"native"/batch["batch_id"]
        for i, proof in zip(batch["cell_indices"], batch["audit"]["stride_delivery"], strict=True):
            require(i not in probes and proof["cell_id"] == names[i]["cell_id"] and proof["checked"] == list(engine.PROBES)
                    and sorted(set(proof["changed"])) == proof["changed"]
                    and all(t in engine.PROBES[1:] for t in proof["changed"])
                    and bool(proof["changed"]) == (names[i]["arm"] == "candidate"), "Pilot stride delivery")
            if length in (1440, 1680) and names[i]["arm"] == "candidate":
                require(any(t < 520 for t in proof["changed"]) and any(t >= 520 for t in proof["changed"]),
                        "Missing early or late pilot delivery")
            probes[i] = proof["changed"]
        with (path/"controller.jsonl").open("rb") as stream:
            for j, line in enumerate(stream):
                row = json.loads(line)
                require(row["cell"] == j % WIDTH and row["outer_step"] == j // WIDTH,
                        "Unexpected pilot row order")
                i = batch["cell_indices"][row["cell"]]
                arm = names[i]["arm"]
                require(row["outer_step"] == counts[i] < length
                        and row["binding"]["cell_id"] == cells[i]["cell_id"]
                        and row["binding"]["candidate_id"] == names[i]["profile_id"], "Pilot binding or clock")
                if counts[i] == 0:
                    first[i] = row["binding"]
                    require(abs(row["native_observation"]["qvel"][1] - speeds[i]) < 1e-8,
                            "Unmatched pilot start")
                counts[i] += 1
                reply = row["resolution_request"]["provider_response"]
                resolved = row["resolution"]
                if arm == "baseline":
                    require(reply is None, "Unexpected pilot provider")
                    if resolved["fallback_reason"] == "provider_absent":
                        absent.add(i)
                else:
                    require(reply["provenance"]["provider_id"] == providers[arm]
                            and reply["provenance"]["model_id"] == names[i]["profile_id"],
                            "Pilot response identity")
                request = row["request"]
                expected = engine.command(names[i]["opening"], names[i]["index"], row["outer_step"])
                require((request["command"]["gait_family_id"], request["command"]["gait_amplitude"]) == expected,
                        "Unexpected stride pilot command")
                if arm == "candidate":
                    state = request["state"]
                    masks.add(tuple(k["presence"] for k in state["ordered_contact_observations"]))
                applied = [v["applied_correction_rad_s"] for v in resolved["ordered_commands"]]
                require(len(applied) == 8 and all(abs(v) <= .25 for v in applied), "Pilot magnitude")
                if resolved["fallback_reason"] == "none":
                    for cur, old in zip(applied, previous[i], strict=True):
                        require(abs(cur-old) <= .02000000000001, "Pilot slew")
                        if abs(cur-old) >= .01999999999999:
                            limited.add(i)
                    if any(applied):
                        active.add(i)
                else:
                    require(not any(applied), "Nonzero pilot fallback")
                previous[i] = applied
        with (path/"trace.jsonl").open("rb") as stream:
            for line in stream:
                sample = json.loads(line)
                i = batch["cell_indices"][sample["cell"]]
                if sample["step"] == 1:
                    require(i not in initial, "Repeated first solve")
                    initial[i] = sample
                step_count += 1
    if c.get("study") in ("stride_breadth_v1", "stride_duration_v1", "stride_duration_v2"):
        protocol.validate_bindings(first, names)
    else:
        validate_bindings(first, names)
    baseline = {i for i, r in enumerate(names) if r["arm"] == "baseline"}
    candidates = {i for i, r in enumerate(names) if r["arm"] == "candidate"}
    for i, repeat in pairs:
        require(initial[i]["cell"] == initial[repeat]["cell"], "Pilot repeat slot mismatch")
        source.same_inputs(initial[i], initial[repeat])
    require(counts == [length]*n and set(initial) == set(range(n)) and step_count == 5*total
            and absent == baseline and active == set(range(n))-baseline and candidates & limited
            and any(any(m) for m in masks) and any(not all(m) for m in masks), "Pilot coverage")
    require(len(probes) == n and len(candidates) == programs, "Incomplete stride pilot")
    return dict(complete=True, stride_delivery={str(i): probes[i] for i in range(n)},
                worlds=n, controller_rows=total, matched_repeats=len(pairs), identities_checked=n,
                active=sorted(active), limited=sorted(limited), absent=sorted(absent), contact_masks=len(masks),
                compact_checked=total, reference_checked=total, physical_acceptance_authority=False,
                training_data_authority=False, selection_benefit_established=False)
