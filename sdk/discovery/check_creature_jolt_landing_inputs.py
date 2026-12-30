"""Build the signed Jolt starts independently from the four double precision placements."""

from pathlib import Path

from check_creature_rapier_landing_inputs import Q, pack, scalar
from check_creature_end_pitch import placements, check_reset
from creature_batch import bridge, compile_creature
from creature_cpu_landing_readback import roles
from creature_feedback_replay import identity
from creature_jolt_reconstruction import ENGINE


def inward(x):
    return scalar(pack(x))


def maximum(actuator):
    assert actuator["maximum_target_speed_rad_s"] == 3.5
    full = actuator["maximum_impulse_nms"]
    assert 1e-6 <= full <= 1e4
    low, high = 0, pack(full/5)
    duration = inward(1/600)
    while low < high:
        test = (high+low+1)//2
        impulse = scalar(test)
        torque = inward(impulse/(1./600))
        capacity = torque * duration
        if impulse*5 <= full and capacity*5 <= full and inward(capacity)*5 <= full:
            low = test
        else:
            high = test-1
    assert low > 0 and pack(full/5)-low in range(4)
    torque = inward(scalar(low)/(1./600))
    return low, pack(torque), pack(torque*duration)


def rebuild(c, spec, rev, attempt):
    i = spec["pose"]
    angles, motion = Q[i-4][:], [0.]*14
    cfg, body = c["compiled"]["morphology"], c["binding"]
    assert identity(body) == identity(spec["binding"]) and spec["declaration"]["descriptor"] == c["descriptor"]
    checked = check_reset(c, placements()[i], angles, motion)
    assert checked["geometry"] == (1 if i < 6 else 8) and abs(checked["clearance"]-.005) < 1e-12
    caps, forces, small = zip(*(maximum(a) for a in cfg["morphology_spec"]["actuators"]), strict=True)
    reset = dict(qpos=angles, qvel=motion, qpos_words=[pack(x) for x in angles], qvel_words=[0]*14,
                 torque=list(forces), impulse=list(small), dt=pack(1/600))
    raw = spec["declaration"]
    label = "godot_jolt_metered_landing_%s_%d_%02d" % (raw["role"], i, raw["slot"])
    return dict(host="godot_jolt", schema_version="locolemotion_jolt_landing_input_v2",
                feedback_schema="locolemotion_prepared_transfer_session_v1", source_commit=rev,
                engine_sha256=ENGINE, jolt_meter="motor_v2", jolt_contacts="contact_frames_v7",
                controller_sha256="f88cb47a720802ac95d3f4553bd238f5812a6e9b291b17f5e2717708aa3d5b99",
                attempt_id=attempt, cell_id=label, descriptor=c["descriptor"], name=c["descriptor"]["morphology_id"],
                morphology=cfg, descriptor_sha256=body["descriptor_sha256"], morphology_sha256=body["morphology_spec_sha256"],
                model_xml_sha256=body["model_xml_sha256"], assignment=spec, reset=reset, seed=1062571, frequency=120,
                solver_hz=600, decisions=264, validate_only=False, training_data_authority=False,
                height=angles[2], lateral_velocity_m_s=0., godot_caps=list(caps),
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
    raw = folder/"creature_jolt_landing_design_v2.json"
    assert h(raw) == "b2af8c7cee4ed0534f2524594839a6ce47faf0ed04de93754fc3350ec0aa3b49"
    spec = j(raw)
    refs = {k:j(verified(root, v)) for k, v in spec["predecessors"].items()}
    cfg = refs["protocol"]
    assert (spec["seed"], spec["route_worlds"], spec["main_worlds"], spec["steps"],
            spec["route_steps"], spec["frequency"], spec["solver_hz"]) == (1062571,16,56,264,264,120,600)
    assert spec["ledger_scope"]["engine_scope"] == "godot_jolt" and spec["hosts"] == ["godot_jolt_metered"]
    assert spec["arms"] == [None,141,135,222,1072,1000,1144]
    assert spec["selected"] == refs["selected"]["confirmed"] == spec["arms"][4:]
    assert cfg["arms"] == refs["cpu_protocol"]["experiment"]["arms"] == spec["arms"]
    assert spec["gate_only_controls"] == {"godot_jolt_metered":69}
    assert refs["rapier"]["component"] == spec["predecessors"]["contracts"]
    stop = refs["interruption"]
    assert refs["checkpoint"]["closed_comparisons"] == {"jolt_floor_stop":spec["predecessors"]["interruption"]}
    assert refs["checkpoint"]["previous_component"] == stop["component"] == spec["predecessors"]["first_jolt"]
    assert refs["first_jolt"]["previous_component"] == spec["predecessors"]["prior_comparison"]
    assert stop["plan"] == refs["first_jolt"]["jolt_landing"] == spec["predecessors"]["old_plan"]
    assert stop["status"] == "invalid_prepared_jolt_pilot" and stop["attempt"]["grade"] is None
    assert stop["attempt"]["invalid"] == 1 and stop["withheld"]["started"] == 0
    assert not stop["withheld"]["authorization"] and stop["withheld"]["worlds"] == 56
    assert identity(spec["floor"]) == identity(dict(shape="plane",normal=[0,1,0],distance_m=0,body="identity",local="identity"))
    for field in ("arms","openings","selected","rolls_rad","pitch_degrees","tuck_rad","clearance_m","body_order","panel",
                  "roles","clock","motors","measure","contact_rule","delivery","vetoes","rule","route_rule","evaluator","stop"):
        assert spec[field] == refs["old_plan"][field]
    assert refs["prior_comparison"]["closed_comparisons"] == {
        "rapier_landing":spec["predecessors"]["rapier"], "rapier_comparison":spec["predecessors"]["history"]}
    assert cfg["controller_sha256"] == refs["cpu_protocol"]["core_sha256"]
    suites = list(cfg["gates"])
    assert len(suites) == 99 and suites[-1] == ["rapier-landing","test_creature_rapier_landing",80]
    suites.append(["jolt-landing","test_creature_jolt_landing",142])
    assert len(suites) == 100 and sum(v[2] for v in suites) == TOTAL
    base = refs["base"]
    names = "executables runtime experiment worker_limit_s reply_policy godot_version instrumented_version"
    inherited = {k:base[k] for k in (names+" godot_dependencies reconstruction_limit_s").split()}
    expected = dict(inherited, **spec)
    expected["godot_dependencies"] = base["godot_dependencies"] + ["sdk/discovery/creature_jolt_landing.gd"]
    expected.update(id="sdk2-jolt-landing-v2", route="sdk2-jolt-landing-route-v2", gates=suites,
                    independent_reader="sdk/discovery/check_creature_jolt_landing.py",
                    controller_sha256=cfg["controller_sha256"], reader_schedule=dict(base["reader_schedule"],
                                                                             question=spec["question"]))
    assert identity(expected) == identity({k:v for k,v in plan.items() if k not in ("source_pins","binding_digest")})
    assert plan["controller_sha256"] == base["runtime"]["core"]
    before = {x["path"]:x["sha256"] for x in refs["checkpoint"]["source_pins"]}
    after = {x["path"]:x["sha256"] for x in plan["source_pins"]}
    assert len(after) == len(plan["source_pins"])
    extra = {raw.as_posix(),"sdk/discovery/creature_jolt_landing.gd"} | {v["path"] for v in spec["predecessors"].values()}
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


TOTAL = 2579 + 142
