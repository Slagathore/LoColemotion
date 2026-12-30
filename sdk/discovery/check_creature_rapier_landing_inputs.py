"""Independent envelope for the four prepared Rapier starts."""

import struct

from check_creature_end_pitch import placements, check_reset
from creature_batch import bridge, compile_creature
from creature_cpu_landing_readback import roles
from creature_feedback_replay import identity


# Exact double-precision generalized positions read from the original
# placements. Rebuild the signed tilt, tucked side, separation and floor
# analytically before using a single word.
Q = [
    [0., 0., 0.2639831041794125, 0.5733838228749479, -0.5079912208875027, 0.4811261542973876, 0.42625524608799964, -0.67, 0., 0., 0., 0., 0., 0., 0.],
    [0., 0., 0.26294887172868275, 0.5416752204197018, -0.5416752204197018, 0.45451947767204365, 0.45451947767204365, -0.67, 0., 0., 0., 0., 0., 0., 0.],
    [0., 0., 0.279335754742222, 0.5733838228749479, 0.5079912208875027, -0.4811261542973876, 0.42625524608799964, 0., 0., 0., 0., 0., 0., 0.67, 0.],
    [0., 0., 0.2785400448407381, 0.5416752204197018, 0.5416752204197018, -0.45451947767204365, 0.45451947767204365, 0., 0., 0., 0., 0., 0., 0.67, 0.],
]


def pack(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def scalar(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def maximum(m):
    limit = m["maximum_impulse_nms"]
    assert m["maximum_target_speed_rad_s"] == 3.5
    period, dt = scalar(pack(1/120)), scalar(pack(1/600))
    nearest = pack(limit/period)
    # Start with the stock projection. Take the first word safe at both
    # frequencies, checking rounded inner limits separately.
    for word in range(nearest, nearest-5, -1):
        f = scalar(word)
        coarse = f*period
        if coarse <= limit and scalar(pack(coarse/16))*16 <= limit:
            if f*dt*5 <= limit and scalar(pack(f*dt/16))*80 <= limit:
                return [nearest, word]
    raise AssertionError("Unrepresentable drop motor")


def rebuild(c, spec, rev, attempt):
    i = spec["pose"]
    angles = Q[i-4][:]
    motion = [0.]*14
    body = c["binding"]
    cfg = c["compiled"]["morphology"]
    assert identity(body) == identity(spec["binding"]) and spec["declaration"]["descriptor"] == c["descriptor"]
    checked = check_reset(c, placements()[i], angles, motion)
    assert checked["geometry"] == (1 if i < 6 else 8) and abs(checked["clearance"]-.005) < 1e-12
    reset = dict(qpos=angles, qvel=motion, qpos_words=[pack(x) for x in angles], qvel_words=[0]*14,
                 force=[maximum(m) for m in cfg["morphology_spec"]["actuators"]], dt=pack(1/600))
    raw = spec["declaration"]
    label = "rapier_landing_%s_%d_%02d" % (raw["role"], i, raw["slot"])
    return dict(host="rapier_parry", schema_version="locolemotion_rapier_landing_input_v1",
                feedback_schema="locolemotion_prepared_transfer_session_v1", source_commit=rev,
                controller_sha256="f88cb47a720802ac95d3f4553bd238f5812a6e9b291b17f5e2717708aa3d5b99",
                attempt_id=attempt, cell_id=label, descriptor=c["descriptor"], name=c["descriptor"]["morphology_id"],
                morphology=cfg, descriptor_sha256=body["descriptor_sha256"], morphology_sha256=body["morphology_spec_sha256"],
                model_xml_sha256=body["model_xml_sha256"], assignment=spec, reset=reset, seed=1062571, frequency=120,
                solver_hz=600, decisions=264, validate_only=False, training_data_authority=False,
                physical_acceptance_authority=False, release_authority=False)


def reconstruct(core, rev, route, attempt):
    compiled, packets = {}, {}
    for spec in roles(route):
        key = spec["body"]
        if key not in compiled:
            compiled[key] = compile_creature(core, spec["declaration"]["descriptor"], [1]*8)
        p = rebuild(compiled[key], spec, rev, attempt)
        packets[p["cell_id"]] = p
    assert len(packets) == (16 if route else 56) and set(compiled) == {19, 1}
    return packets, compiled


def design(plan):
    from pathlib import Path
    from check_creature_feedback import h, j, verified
    root = Path(".")
    folder = root / "sdk/discovery"
    raw = folder/"creature_rapier_landing_design_v1.json"
    assert h(raw) == "e2235df502825c881d19d23c3ab425f8d5e30994b2c4b785bf8fac728b47db84"
    spec = j(raw)
    refs = {k:j(verified(root, v)) for k, v in spec["predecessors"].items()}
    cfg = refs["protocol"]
    assert (spec["seed"], spec["route_worlds"], spec["main_worlds"], spec["steps"],
            spec["route_steps"], spec["frequency"], spec["solver_hz"]) == (1062571,16,56,264,264,120,600)
    assert spec["ledger_scope"]["engine_scope"] == "rapier" and spec["hosts"] == ["rapier_parry"]
    assert spec["arms"] == [None,141,135,222,1072,1000,1144]
    assert spec["selected"] == refs["selected"]["confirmed"] == spec["arms"][4:]
    assert cfg["experiment"]["arms"] == spec["arms"]
    assert spec["gate_only_controls"] == {"rapier_parry":62}
    assert refs["cpu"]["component"] == spec["predecessors"]["contracts"]
    assert refs["checkpoint"]["closed_comparisons"] == {
        "cpu_landing":spec["predecessors"]["cpu"], "landing_transfer":spec["predecessors"]["history"]}
    suites = list(refs["signed"]["gates"])
    by_module = {v[1]:v[2] for v in suites}
    assert len(suites) == 46 and len(cfg["gates"]) == 78
    for item in cfg["gates"]:
        if item[1] in by_module:
            assert by_module[item[1]] == item[2]
        else:
            suites.append(item)
    suites.append(["rapier-landing","test_creature_rapier_landing",77])
    assert len(suites) == 99 and sum(v[2] for v in suites) == TOTAL
    base = refs["base"]
    names = "executables runtime experiment worker_limit_s reply_policy godot_version instrumented_version"
    inherited = {k:base[k] for k in (names+" godot_dependencies reconstruction_limit_s").split()}
    expected = dict(inherited, **spec)
    expected.update(id="sdk2-rapier-landing-v1", route="sdk2-rapier-landing-route-v1", gates=suites,
                    independent_reader="sdk/discovery/check_creature_rapier_landing.py",
                    controller_sha256=cfg["core_sha256"], reader_schedule=dict(base["reader_schedule"],
                                                                             question=spec["question"]))
    assert identity(expected) == identity({k:v for k,v in plan.items() if k not in ("source_pins","binding_digest")})
    assert plan["controller_sha256"] == base["runtime"]["core"]
    before = {x["path"]:x["sha256"] for x in refs["checkpoint"]["source_pins"]}
    after = {x["path"]:x["sha256"] for x in plan["source_pins"]}
    assert len(after) == len(plan["source_pins"])
    extra = {raw.as_posix(),"sdk/adapters/rapier/src/development/creature_prepared_drop.rs"} | {v["path"] for v in spec["predecessors"].values()}
    assert set(after) == set(before) | extra | {q.as_posix() for q in folder.glob("*.py")}
    assert sorted(k for k in before if before[k] != after[k]) == spec["revised_sources"]
    return base


def inputs(plan, rev, route, attempt):
    import os
    from pathlib import Path
    from check_creature_feedback import h
    image = Path(os.environ["QUADRUPED_TEST_CORE"]).resolve(strict=True)
    assert h(image) == plan["runtime"]["core"] == plan["controller_sha256"]
    packets, models = reconstruct(bridge.LocomotionCore(image), rev, route, attempt)
    return packets, models, image


TOTAL = 2499 + 77
