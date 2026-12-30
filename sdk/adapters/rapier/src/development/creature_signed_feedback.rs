//! Distinct feedback entry points for the signed impairment. No change to
//! the stock velocity-only motor. Check the actual damping on every reply.
use super::*;

const INPUT: &str = "locolemotion_signed_feedback_input_v1";
const STRIDE: &str = "locolemotion_stride_transfer_input_v1";
const LEAN: &str = "locolemotion_lean_return_input_v1";
const RAMP: &str = "locolemotion_wave_ramp_input_v1";
const TAIL: &str = "locolemotion_wave_tail_input_v1";
const NEUTRAL: &str = "locolemotion_neutral_return_input_v1";
const REACH: &str = "locolemotion_reach_return_input_v1";
const REACH_IMAGE: &str = "f01be8b18e046f0b0f9c841cac9c056e9071b7a2db3343f67b17ee9f0e0a2707";
const STRIDE_IMAGE: &str = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd";
const PLANT: &str = "locolemotion_plant_return_input_v1";
const TIMED: &str = "locolemotion_timed_return_input_v1";
const SESSION: &str = "locolemotion_signed_feedback_session_v1";
const LABELS: [&str; 8] = [
    "fixed27", "repeat", "baseline", "scheduler",
    "hold_low", "rise_low", "hold_mid", "rise_mid",
];

#[derive(PartialEq, Eq, Clone, Copy)]
enum Route {
    Signed,
    Stride,
    Lean,
    Timed,
    Plant,
    Reach,
    Neutral,
    Tail,
    Ramp,
}

impl Route {
    fn schema(self) -> &'static str {
        match self {
            Route::Signed => INPUT,
            Route::Stride => STRIDE,
            Route::Lean => LEAN,
            Route::Timed => TIMED,
            Route::Plant => PLANT,
            Route::Reach => REACH,
            Route::Neutral => NEUTRAL,
            Route::Tail => TAIL,
            Route::Ramp => RAMP,
        }
    }
}

struct Prepared {
    steps: u64,
    pairs: Vec<[u32; 2]>,
    start_z: f32,
}

fn prepare(raw: &Value, compiled: &CompiledQuadruped, route: Route) -> Option<Prepared> {
    let meta = &raw["envelope"];
    let assignment = &raw["assignment"];
    let shape = match compiled.descriptor_sha256.as_str() {
        "sha256:9777213fe6fea78b07f88015373706fa9469e1020075cd48d2345976ebceb97b" => 2,
        "sha256:210cfd30c624e55dcd6c10726308948393bf736b8d03221e754478b9ce6cbb36" => 4,
        _ => return None,
    };
    let index = meta["index"].as_u64()?;
    let arm = LABELS.get(usize::try_from(index).ok()?)?;
    let side = meta["start"].as_u64()?;
    let speed = *[-0.0045_f64, 0.0045_f64].get(usize::try_from(side).ok()?)?;
    let start_z = -speed as f32;
    let steps = raw["decisions"].as_u64()?;
    let profile = match index {
        2 => "baseline",
        3 => "wave_0",
        _ => "joint_population_27",
    };
    let mut expected = format!("rapier_parry_{shape}_1_{index}_{side}");
    if route != Route::Signed {
        let spec = raw["continuation"].as_object()?;
        let group = spec.get("repetition")?.as_u64()?;
        let role = spec.get("program")?.as_str()?;
        let family = match role {
            "r7" => "lateral_wave",
            "v187" if !matches!(route, Route::Tail | Route::Ramp) => "discovery_stride_260_420_9",
            "direct" if route == Route::Tail => "discovery_stride_260_420_9",
            "ramp" if route == Route::Ramp => "discovery_stride_260_420_9",
            "return" if matches!(route, Route::Lean | Route::Timed | Route::Plant | Route::Reach) => "discovery_stride_260_420_9",
            "neutral" if matches!(route, Route::Neutral | Route::Tail | Route::Ramp) => "discovery_stride_260_420_9",
            "reach" if route == Route::Reach => "discovery_stride_260_420_9",
            "plant" if route == Route::Plant => "discovery_stride_260_420_9",
            "advance" if route == Route::Timed => "discovery_stride_260_420_9",
            _ => return None,
        };
        let (fields, pilot) = if matches!(route, Route::Neutral | Route::Tail | Route::Ramp) {
            let (pause, ramp, action) = if role == "neutral" {
                (32, 64, "neutral_then_wave")
            } else if role == "direct" {
                (0, 0, "immediate_wave")
            } else if role == "ramp" {
                (0, 64, "ramp_on_alarm")
            } else {
                (0, 0, "observe")
            };
            let lag = if role == "r7" { 360 } else { 260 };
            if spec.get("monitor_from")?.as_u64()? != 520
                || spec.get("lag")?.as_u64()? != lag
                || spec.get("run_length")?.as_u64()? != 3
                || spec.get("speed_loss_m_s")?.as_f64()?.to_bits() != 0.2_f64.to_bits()
                || spec.get("stop_tilt_rad")?.as_f64()?.to_bits() != 0.2_f64.to_bits()
                || spec.get("response")?.as_str()? != action
                || spec.get("neutral_steps")?.as_u64()? != pause
                || spec.get("ramp_steps")?.as_u64()? != ramp
                || raw.get("jolt_meter").is_some()
                || raw.get("engine_sha256").is_some()
            {
                return None;
            }
            if matches!(route, Route::Tail | Route::Ramp) {
                if spec.get("monitor_end")?.as_u64()? != 1440
                    || spec.get("end_family")?.as_str()? != "lateral_wave"
                {
                    return None;
                }
                (14, 1560)
            } else {
                (12, 1200)
            }
        } else if matches!(route, Route::Lean | Route::Timed | Route::Plant | Route::Reach) {
            let response = if matches!(role, "return" | "advance" | "plant" | "reach") { "lateral_wave" } else { "observe" };
            if spec.get("monitor_from")?.as_u64()? != 182
                || spec.get("angle_rad")?.as_f64()?.to_bits() != 0.2_f64.to_bits()
                || spec.get("run_length")?.as_u64()? != 3
                || spec.get("response")?.as_str()? != response
                || raw.get("jolt_meter").is_some()
                || raw.get("engine_sha256").is_some()
            {
                return None;
            }
            if matches!(route, Route::Plant | Route::Reach) {
                let reach = route == Route::Reach;
                let active = role == if reach { "reach" } else { "plant" };
                let observation = spec.get("observe")?;
                let next = spec.get(if reach { "reach_family" } else { "plant_family" })?;
                if active || role == "return" {
                    if observation.as_str()? != "first_03_to_023_from_alert" {
                        return None;
                    }
                } else if !observation.is_null() {
                    return None;
                }
                if active {
                    let aim = if reach { "discovery_outer_reach_v1" } else { "discovery_stride_200_300_10" };
                    if next.as_str()? != aim {
                        return None;
                    }
                } else if !next.is_null() {
                    return None;
                }
                if reach {
                    let expected = if active { 12 } else { 0 };
                    if spec.get("reach_commands")?.as_u64()? != expected {
                        return None;
                    }
                    (11, 1200)
                } else {
                    (10, 1200)
                }
            } else if route == Route::Timed {
                let fixed = spec.get("fixed_tick")?;
                if role == "advance" {
                    if fixed.as_u64()? != 1080 {
                        return None;
                    }
                } else if !fixed.is_null() {
                    return None;
                }
                (9, 1200)
            } else {
                (8, 1200)
            }
        } else {
            (4, 209)
        };
        let end = if matches!(route, Route::Tail | Route::Ramp) { 2160 } else { 1440 };
        let controller = if matches!(route, Route::Reach | Route::Neutral | Route::Tail | Route::Ramp) {
            REACH_IMAGE
        } else {
            STRIDE_IMAGE
        };
        if index != 7
            || spec.len() != fields
            || group > 1
            || spec.get("first_tick")?.as_u64()? != 181
            || spec.get("family")?.as_str()? != family
            || raw["controller_sha256"] != controller
            || !(steps == end || (steps == pilot && shape == 2 && group == 0))
        {
            return None;
        }
        expected.push_str(&format!("_{role}_{group}"));
    } else if raw.get("continuation").is_some() || !(steps == 1440 || (steps == 145 && shape == 2)) {
        return None;
    }
    if raw["schema_version"] != route.schema()
        || raw["feedback_schema"] != SESSION
        || raw["host"] != "rapier_parry"
        || raw["seed"] != 1062259
        || raw["frequency"] != 120
        || raw["input_only_controls"] != 8
        || raw["arm"] != *arm
        || raw["descriptor"] != assignment["descriptor"]
        || raw["cell_id"] != expected
        || assignment["profile"]["id"] != profile
        || assignment["cell_id"] != format!("amplitude_{shape}_1_{index}_{side}")
        || assignment["motor_effectiveness"].as_array()?.len() != 8
        || meta["schema_version"] != "locolemotion_signed_envelope_v1"
        || meta["body"] != shape
        || meta["condition"] != 1
        || meta["cell_id"] != assignment["cell_id"]
        || meta["original_xml"] != raw["model_xml_sha256"]
        || meta["speed"].as_f64()?.to_bits() != speed.to_bits()
        || meta["initial_z_bits"] != start_z.to_bits()
        || raw["lateral_velocity_m_s"].as_f64()?.to_bits() != speed.to_bits()
        || meta["release_authority"] != false
        || meta["physical_acceptance_authority"] != false
        || meta["training_data_authority"] != false
        || meta["gain_equivalence"] != false
        || meta["measured_impulse"] != false
        || meta["motors"].as_array()?.len() != 8
        || compiled.morphology.morphology_spec.actuators.len() != 8
    {
        return None;
    }
    let mut pairs = Vec::new();
    for (i, motor) in compiled.morphology.morphology_spec.actuators.iter().enumerate() {
        let ratio = if i % 4 < 2 { 0.75_f64 } else { 1.0 };
        let entry = &meta["motors"][i];
        let budget = motor.maximum_impulse_nms * ratio;
        let [stock, _] = inward_cap(motor.maximum_impulse_nms)?;
        let [nearest, selected] = inward_cap(budget)?;
        if motor.actuator_id != compiled.morphology.ordered_actuator_ids[i]
            || entry["id"] != motor.actuator_id
            || assignment["motor_effectiveness"][i].as_f64()? != ratio
            || entry["factor"].as_f64()? != ratio
            || entry["desired_impulse"].as_f64()?.to_bits() != budget.to_bits()
            || entry["rapier_stock"] != stock
            || entry["rapier_nearest"] != nearest
            || entry["rapier_force"] != selected
            || entry["rapier_damping"] != 10.0_f32.to_bits()
            || entry["proposed_rapier_damping"] != ((10.0 * ratio) as f32).to_bits()
        {
            return None;
        }
        pairs.push([stock, selected]);
    }
    Some(Prepared { steps, pairs, start_z })
}

pub(super) fn damping_words(robot: &HostRobot, compiled: &CompiledQuadruped) -> Value {
    let mut words = Vec::with_capacity(8);
    for key in &compiled.morphology.ordered_actuator_ids {
        let handle = robot.joints[&robot.actuator_joints[key]];
        let joint = robot.world.impulse_joints.get(handle).unwrap();
        let motor = joint.data.as_revolute().unwrap().motor().unwrap();
        assert_eq!(motor.damping.to_bits(), 10.0_f32.to_bits());
        words.push(motor.damping.to_bits());
    }
    json!(words)
}

#[test]
#[ignore = "requires the signed feedback preparation"]
fn checks() {
    validate_signed(Route::Signed);
}

#[test]
#[ignore = "requires the reviewed stride continuation packet"]
fn stride_checks() {
    validate_signed(Route::Stride);
}

#[test]
#[ignore = "requires the signed Rapier lean-return packet"]
fn lean_checks() {
    validate_signed(Route::Lean);
}

#[test]
#[ignore = "requires a signed return timing packet"]
fn timed_checks() {
    validate_signed(Route::Timed);
}

#[test]
#[ignore = "requires a signed contact return packet"]
fn plant_checks() {
    validate_signed(Route::Plant);
}

#[test]
#[ignore = "requires a signed reach comparison packet"]
fn reach_checks() {
    validate_signed(Route::Reach);
}

#[test]
#[ignore = "requires a signed neutral response packet"]
fn neutral_checks() {
    validate_signed(Route::Neutral);
}

#[test]
#[ignore = "requires a signed two-period wave packet"]
fn tail_checks() {
    validate_signed(Route::Tail);
}

#[test]
#[ignore = "requires a signed paired restoration packet"]
fn ramp_checks() {
    validate_signed(Route::Ramp);
}

fn validate_signed(route: Route) {
    let (raw, compiled, frames) = verified_packet(route.schema());
    assert_eq!(raw["validate_only"], true);
    assert!(prepare(&raw, &compiled, route).is_some());
    for i in 0..20 {
        let mut bad = raw.clone();
        match i {
            0 => bad["schema_version"] = json!("locolemotion_motion_input_v1"),
            1 => bad["feedback_schema"] = json!("locolemotion_feedback_session_v3"),
            2 => bad["decisions"] = json!(33),
            3 => bad["arm"] = json!("unknown"),
            4 => bad["cell_id"] = json!("other"),
            5 => bad["envelope"]["index"] = json!(8),
            6 => bad["envelope"]["condition"] = json!(0),
            7 => bad["envelope"]["initial_z_bits"] = json!(0),
            8 => bad["lateral_velocity_m_s"] = json!(0.001),
            9 => bad["envelope"]["motors"][0]["factor"] = json!(1.0),
            10 => bad["envelope"]["motors"][1]["rapier_stock"] = json!(0),
            11 => bad["envelope"]["motors"][2]["rapier_force"] = json!(0),
            12 => bad["envelope"]["motors"][3]["rapier_nearest"] = json!(0),
            13 => bad["envelope"]["motors"][4]["rapier_damping"] = json!(7.5_f32.to_bits()),
            14 => bad["envelope"]["motors"][5]["desired_impulse"] = json!(0),
            15 => bad["envelope"]["motors"][6]["id"] = json!("unknown"),
            16 => bad["assignment"]["motor_effectiveness"][7] = json!(0.75),
            17 => bad["envelope"]["gain_equivalence"] = json!(true),
            18 => bad["envelope"]["motors"][0]["proposed_rapier_damping"] = json!(10.0_f32.to_bits()),
            _ => bad["seed"] = json!(0),
        }
        assert!(prepare(&bad, &compiled, route).is_none());
    }
    if route != Route::Signed {
        assert!(prepare(&raw, &compiled, Route::Signed).is_none());
        for i in 0..7 {
            let mut bad = raw.clone();
            match i {
                0 => bad["continuation"]["program"] = json!("v109"),
                1 => bad["continuation"]["first_tick"] = json!(180),
                2 => bad["continuation"]["family"] = json!("other"),
                3 => bad["continuation"]["repetition"] = json!(2),
                4 => bad["continuation"]["extra"] = json!(false),
                5 => bad["controller_sha256"] = json!("wrong"),
                _ => bad["decisions"] = json!(145),
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if matches!(route, Route::Lean | Route::Timed | Route::Plant | Route::Reach) {
        assert!(prepare(&raw, &compiled, Route::Stride).is_none());
        for i in 0..9 {
            let mut bad = raw.clone();
            match i {
                0 => bad["schema_version"] = json!(STRIDE),
                1 => bad["continuation"]["monitor_from"] = json!(181),
                2 => bad["continuation"]["angle_rad"] = json!(0.2001),
                3 => bad["continuation"]["run_length"] = json!(2),
                4 => bad["continuation"]["response"] = if raw["continuation"]["response"] == "lateral_wave" {
                    json!("observe")
                } else {
                    json!("lateral_wave")
                },
                5 => bad["decisions"] = json!(209),
                6 => bad["jolt_meter"] = json!(true),
                7 => bad["engine_sha256"] = json!("extra"),
                _ => bad["continuation"]["run_length"] = json!(3.0),
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if route == Route::Timed {
        assert!(prepare(&raw, &compiled, Route::Lean).is_none());
        for i in 0..6 {
            let mut bad = raw.clone();
            match i {
                0 => bad["schema_version"] = json!(LEAN),
                1 => bad["continuation"]["fixed_tick"] = json!(1079),
                2 => bad["continuation"]["fixed_tick"] = json!(1081),
                3 => bad["continuation"]["fixed_tick"] = json!(1080.0),
                4 => {
                    bad["continuation"].as_object_mut().unwrap().remove("fixed_tick");
                }
                _ => bad["continuation"]["fixed_tick"] = if raw["continuation"]["program"] == "advance" {
                    json!(null)
                } else {
                    json!(1080)
                },
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if matches!(route, Route::Plant | Route::Reach) {
        let aim = if route == Route::Reach { "reach_family" } else { "plant_family" };
        assert!(prepare(&raw, &compiled, Route::Lean).is_none());
        assert!(prepare(&raw, &compiled, Route::Timed).is_none());
        for i in 0..11 {
            let mut bad = raw.clone();
            match i {
                0 => bad["schema_version"] = json!(TIMED),
                1 => bad["continuation"]["fixed_tick"] = json!(1080),
                2 => bad["continuation"]["program"] = json!("advance"),
                3 => bad["continuation"]["observe"] = json!("any_023"),
                4 => bad["continuation"][aim] = json!("discovery_stride_260_420_9"),
                5 => bad["continuation"][aim] = json!(128),
                6 => bad["continuation"]["observe"] = json!(true),
                7 => {
                    bad["continuation"].as_object_mut().unwrap().remove("observe");
                }
                8 => {
                    bad["continuation"].as_object_mut().unwrap().remove(aim);
                }
                9 => bad["continuation"]["observe"] = if raw["continuation"]["observe"].is_null() {
                    json!("first_03_to_023_from_alert")
                } else {
                    json!(null)
                },
                _ => bad["continuation"][aim] = if raw["continuation"][aim].is_string() {
                    json!(null)
                } else {
                    json!("discovery_stride_200_300_10")
                },
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if route == Route::Reach {
        assert!(prepare(&raw, &compiled, Route::Plant).is_none());
        for i in 0..6 {
            let mut bad = raw.clone();
            match i {
                0 => bad["controller_sha256"] = json!(STRIDE_IMAGE),
                1 => bad["continuation"]["reach_commands"] = json!(13),
                2 => bad["continuation"]["reach_commands"] = json!(false),
                3 => bad["continuation"]["reach_family"] = json!("discovery_stride_200_300_10"),
                4 => bad["continuation"]["program"] = json!("plant"),
                _ => {
                    bad["continuation"].as_object_mut().unwrap().remove("reach_commands");
                }
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if matches!(route, Route::Neutral | Route::Tail | Route::Ramp) {
        for other in [Route::Stride, Route::Lean, Route::Timed, Route::Plant, Route::Reach] {
            assert!(prepare(&raw, &compiled, other).is_none());
        }
        for i in 0..25 {
            let mut bad = raw.clone();
            match i {
                0 => bad["schema_version"] = json!(REACH),
                1 => bad["controller_sha256"] = json!(STRIDE_IMAGE),
                2 => bad["continuation"]["lag"] = json!(259),
                3 => bad["continuation"]["lag"] = json!(false),
                4 => bad["continuation"]["run_length"] = json!(2),
                5 => bad["continuation"]["run_length"] = json!(3.0),
                6 => bad["continuation"]["monitor_from"] = json!(519),
                7 => bad["continuation"]["monitor_from"] = json!(520.0),
                8 => bad["continuation"]["stop_tilt_rad"] = json!(0.21),
                9 => bad["continuation"]["stop_tilt_rad"] = json!("0.2"),
                10 => bad["continuation"]["speed_loss_m_s"] = json!(0.19),
                11 => bad["continuation"]["speed_loss_m_s"] = json!("0.2"),
                12 => bad["continuation"]["neutral_steps"] = json!(31),
                13 => bad["continuation"]["neutral_steps"] = json!(false),
                14 => bad["continuation"]["ramp_steps"] = json!(65),
                15 => bad["continuation"]["ramp_steps"] = json!(false),
                16 => bad["continuation"]["response"] = json!("lateral_wave"),
                17 => bad["continuation"]["program"] = json!("reach"),
                18 => bad["continuation"]["program"] = json!("return"),
                19 => bad["continuation"]["program"] = json!("plant"),
                20 => bad["continuation"]["response"] = json!(null),
                21 => bad["jolt_meter"] = json!(false),
                22 => bad["engine_sha256"] = json!(null),
                23 => bad["decisions"] = json!(209),
                _ => {
                    bad["continuation"].as_object_mut().unwrap().remove("response");
                }
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if matches!(route, Route::Tail | Route::Ramp) {
        assert!(prepare(&raw, &compiled, Route::Neutral).is_none());
        for i in 0..12 {
            let mut bad = raw.clone();
            match i {
                0 => bad["schema_version"] = json!(NEUTRAL),
                1 => bad["continuation"]["program"] = json!("v187"),
                2 => bad["continuation"]["monitor_end"] = json!(1439),
                3 => bad["continuation"]["monitor_end"] = json!(1440.0),
                4 => bad["continuation"]["end_family"] = json!("discovery_stride_260_420_9"),
                5 => bad["decisions"] = json!(1440),
                6 => bad["decisions"] = json!(1200),
                7 => bad["decisions"] = json!(2159),
                8 => bad["decisions"] = json!(2161),
                9 => bad["decisions"] = json!(1560.0),
                10 => bad["continuation"]["response"] = json!("direct"),
                _ => {
                    bad["continuation"].as_object_mut().unwrap().remove("end_family");
                }
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    if route == Route::Ramp {
        // The older route would restore at full amplitude without a ramp.
        assert!(prepare(&raw, &compiled, Route::Tail).is_none());
        for index in 0..11 {
            let mut bad = raw.clone();
            match index {
                0 => bad["schema_version"] = json!(TAIL),
                1 => bad["continuation"]["program"] = json!("direct"),
                2 => bad["continuation"]["response"] = json!("immediate_wave"),
                3 => bad["continuation"]["ramp_steps"] = json!(64.0),
                4 => bad["continuation"]["neutral_steps"] = json!(0.0),
                5 => bad["continuation"]["ramp_steps"] = json!(63),
                6 => bad["continuation"]["neutral_steps"] = json!(1),
                7 => bad["continuation"]["lag"] = json!(260.0),
                8 => bad["continuation"]["neutral_steps"] = if raw["continuation"]["program"] == "neutral" {
                    json!(0)
                } else {
                    json!(32)
                },
                9 => bad["continuation"]["ramp_steps"] = if raw["continuation"]["program"] == "r7" {
                    json!(64)
                } else {
                    json!(0)
                },
                _ => bad["continuation"]["response"] = if raw["continuation"]["program"] == "ramp" {
                    json!("neutral_then_wave")
                } else {
                    json!("ramp_on_alarm")
                },
            }
            assert!(prepare(&bad, &compiled, route).is_none());
        }
    }
    let count = match route {
        Route::Signed => 65,
        Route::Stride => 73,
        Route::Lean => 83,
        Route::Timed => 90,
        Route::Plant => 96,
        Route::Reach => 103,
        Route::Neutral => 103,
        Route::Tail => 116,
        Route::Ramp => 128,
    };
    check_delivery(raw, compiled, frames, count);
}

#[test]
#[ignore = "requires a clean checked publication, complete gate and exclusive claim"]
fn run() {
    let (raw, compiled, _) = verified_packet(INPUT);
    let setup = prepare(&raw, &compiled, Route::Signed).expect("invalid signed settings");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh stride transfer claim on a verified publication"]
fn stride_run() {
    let (raw, compiled, _) = verified_packet(STRIDE);
    let setup = prepare(&raw, &compiled, Route::Stride).expect("invalid stride transfer");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh lean-return claim on a verified publication"]
fn lean_run() {
    let (raw, compiled, _) = verified_packet(LEAN);
    let setup = prepare(&raw, &compiled, Route::Lean).expect("invalid warning program");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}


#[test]
#[ignore = "requires a fresh signed restoration ramp claim and complete gate"]
fn ramp_run() {
    let (raw, compiled, _) = verified_packet(RAMP);
    let setup = prepare(&raw, &compiled, Route::Ramp).expect("invalid restoration ramp");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh signed wave continuation claim and full gate"]
fn tail_run() {
    let (raw, compiled, _) = verified_packet(TAIL);
    let setup = prepare(&raw, &compiled, Route::Tail).expect("invalid wave continuation");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh neutral response claim on a verified publication"]
fn neutral_run() {
    let (raw, compiled, _) = verified_packet(NEUTRAL);
    let setup = prepare(&raw, &compiled, Route::Neutral).expect("invalid neutral interval");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh reach-return claim on a verified publication"]
fn reach_run() {
    let (raw, compiled, _) = verified_packet(REACH);
    let setup = prepare(&raw, &compiled, Route::Reach).expect("invalid reach interval");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh plant-return claim on a verified publication"]
fn plant_run() {
    let (raw, compiled, _) = verified_packet(PLANT);
    let setup = prepare(&raw, &compiled, Route::Plant).expect("invalid contact return");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}

#[test]
#[ignore = "requires a fresh timed-return claim on a verified publication"]
fn timed_run() {
    let (raw, compiled, _) = verified_packet(TIMED);
    let setup = prepare(&raw, &compiled, Route::Timed).expect("invalid return timing");
    walk(raw, compiled, setup.steps, setup.pairs, setup.start_z, true);
}
