//! The parent supplies the tested actor construction and input checks.
//! Its eight recorded frames never actuate this study. Only the newly
//! resolved velocity vector for the just-observed state can be applied.
use super::*;
use std::io::Write;
use std::time::{Duration, Instant};

fn spec(raw: &Value) -> u64 {
    assert_eq!(raw["feedback_schema"], "locolemotion_feedback_session_v2");
    assert_eq!(raw["frequency"], 120);
    assert_eq!(raw["input_only_controls"], 8);
    assert!(matches!(
        raw["arm"].as_str(),
        Some("baseline" | "joint_population_27")
    ));
    let n = raw["decisions"].as_u64().unwrap();
    assert!(n == 33 || n == 1440);
    n
}

fn approved(raw: &Value, msg: &Value, stamp: &str, step: u64, caps: &[f64]) -> Option<[f32; 8]> {
    let active = &msg["limits"];
    if msg["attempt"] != raw["attempt_id"]
        || active.as_object()?.len() != 4
        || active["step"] != step
        || active["ids"] != raw["morphology"]["ordered_actuator_ids"]
        || active["resolved"].as_array()?.len() != 8
        || active["mapped"].as_array()?.len() != 8
        || msg["engine"] != "rapier_parry"
        || msg["cell_id"] != raw["cell_id"]
        || msg["tick"] != step
        || msg["sha256"] != stamp
        || caps.len() != 8
        || msg["targets"].as_array()?.len() != 8
        || msg["canonical"].as_array()?.len() != 8
        || msg["words"].as_array()?.len() != 8
    {
        return None;
    }
    let mut result = [0.0; 8];
    for (i, v) in result.iter_mut().enumerate() {
        let x = msg["targets"][i].as_f64()?;
        let limit = active["mapped"][i].as_f64()?;
        if !x.is_finite()
            || limit.to_bits() != active["resolved"][i].as_f64()?.to_bits()
            || !(limit > 0.0 && limit <= caps[i] && x.abs() <= limit)
            || x.to_bits() != msg["canonical"][i].as_f64()?.to_bits()
            || !(caps[i] > 0.0 && caps[i] <= 3.5 && x.abs() <= caps[i])
            || msg["words"][i] != (x as f32).to_bits()
        {
            return None;
        }
        *v = x as f32;
    }
    Some(result)
}

fn limits(raw: &Value) -> Vec<f64> {
    // The eight setup frames have step-specific ceilings. Only the compiled
    // actuator bound persists across steps.
    raw["morphology"]["morphology_spec"]["actuators"]
        .as_array()
        .unwrap()
        .iter()
        .map(|motor| motor["maximum_target_speed_rad_s"].as_f64().unwrap())
        .collect()
}

#[test]
#[ignore = "requires the immutable command route"]
fn feedback_checks() {
    let (raw, compiled, frames) = input();
    assert_eq!(raw["validate_only"], true);
    assert!(check_frames(&compiled, &frames[1..]).is_err());
    for i in 0..10 {
        let mut f = frames.clone();
        let m = &mut f[2];
        match i {
            0 => m.semantic_step = 3,
            1 => m.ordered_commands.swap(1, 2),
            2 => m.ordered_commands[0].valid_through_step = 0,
            3 => m.ordered_commands[1].host_target_velocity_rad_s = f64::NAN,
            4 => m.ordered_commands[2].host_clamped = true,
            5 => m.ordered_commands[3].native_target_position_rad = Some(0.0),
            6 => m.ordered_commands[4].maximum_host_target_speed_rad_s = 99.0,
            7 => m.canonical_to_host_velocity_sign = -1.0,
            8 => m.independent_native_position_feedback_applied = true,
            _ => m.physical_acceptance_authority = true,
        }
        assert!(check_frames(&compiled, &f).is_err());
    }
    let _ = spec(&raw);
    let caps = limits(&raw);
    let test = json!({"attempt":raw["attempt_id"],"engine":"rapier_parry","cell_id":raw["cell_id"],
      "limits":{"step":1,"ids":raw["morphology"]["ordered_actuator_ids"],"resolved":caps,"mapped":caps},
      "sha256":"test","tick":1,"targets":vec![0.0;8],"canonical":vec![0.0;8],"words":vec![0;8]});
    assert!(approved(&raw, &test, "test", 1, &caps).is_some());
    for i in 0..8 {
        let mut bad = test.clone();
        match i {
            0 => bad["tick"] = json!(0),
            1 => bad["attempt"] = json!("wrong"),
            2 => bad["targets"][2] = json!(-0.0),
            3 => bad["words"][0] = json!(1),
            4 => bad["cell_id"] = json!("crossed"),
            5 => bad["targets"] = json!([0.0]),
            6 => bad["sha256"] = json!("stale"),
            _ => bad["engine"] = json!("mujoco"),
        };
        assert!(approved(&raw, &bad, "test", 1, &caps).is_none());
    }
    let mut high = test.clone();
    high["targets"][5] = json!(3.5);
    high["canonical"][5] = json!(3.5);
    high["words"][5] = json!(3.5f32.to_bits());
    assert!(approved(&raw, &high, "test", 1, &caps).is_some());
    for i in 0..6 {
        let mut bad = high.clone();
        let limits = &mut bad["limits"];
        match i {
            0 => limits["step"] = json!(0),
            1 => limits["ids"][0] = json!("wrong"),
            2 => limits["mapped"] = json!([]),
            3 | 4 => {
                let v = if i == 3 { 3.0 } else { 4.0 };
                limits["resolved"][5] = json!(v);
                limits["mapped"][5] = json!(v);
            }
            _ => limits["resolved"][5] = json!(3.0),
        };
        assert!(approved(&raw, &bad, "test", 1, &caps).is_none());
    }
    println!(
        "LOCO_ROUTE_CHECK {}",
        json!({"body":compiled.morphology_id,"controls":28,"worlds":0})
    );
}

fn advance(robot: &mut HostRobot, compiled: &CompiledQuadruped, values: [f32; 8]) -> Value {
    assert!(robot.motor_profile == HostMotorProfile::CanonicalVelocityOnlyV4);
    assert_eq!(robot.actuator_joints.len(), 8);
    for (motor, x) in compiled.morphology.ordered_actuator_ids.iter().zip(values) {
        let joint = &robot.actuator_joints[motor];
        let maximum = robot.actuator_maximum_force[motor];
        let link = robot
            .world
            .impulse_joints
            .get_mut(robot.joints[joint], true)
            .unwrap();
        let revolute = link.data.as_revolute_mut().unwrap();
        update_velocity_only_motor_v1(revolute, x, maximum).unwrap();
    }
    robot.world.step();
    robot.solver_step_count += 1;
    let violations = compiled
        .morphology
        .ordered_actuator_ids
        .iter()
        .filter(|key| {
            let cap = velocity_only_small_step_impulse_limit_v1(robot.actuator_maximum_force[*key]);
            robot.actuator_motor_impulse(key).unwrap().abs() > cap as f64
        })
        .count();
    json!({"applications":8,"impulse_violations":violations})
}

fn exchange(
    folder: &PathBuf,
    raw: &Value,
    tick: u64,
    mut state: Value,
    last: &Value,
    caps: &[f64],
    steps: u64,
) -> Option<[f32; 8]> {
    state["previous_update"] = last.clone();
    let offer = json!({"attempt":raw["attempt_id"],"cell_id":raw["cell_id"],"snapshot":state});
    let bytes = serde_json::to_vec(&offer).unwrap();
    let stamp = format!("{:x}", Sha256::digest(&bytes));
    let path = folder.join(format!("ask_{tick:04}.json"));
    let stage = folder.join(format!("ask_{tick:04}.json.writing"));
    assert!(!path.exists());
    let mut f = std::fs::File::create_new(&stage).unwrap();
    f.write_all(&bytes).unwrap();
    f.flush().unwrap();
    drop(f);
    std::fs::rename(stage, path).unwrap();
    if tick == steps {
        return None;
    }
    let reply = folder.join(format!("reply_{tick:04}.json"));
    let start = Instant::now();
    while !reply.is_file() {
        assert!(start.elapsed() < Duration::from_secs(30) && !folder.join("abort.txt").exists());
        std::thread::sleep(Duration::from_micros(500));
    }
    let msg: Value = serde_json::from_slice(&std::fs::read(reply).unwrap()).unwrap();
    Some(approved(raw, &msg, &stamp, tick, caps).expect("Rejected resolved velocity reply"))
}

#[test]
#[ignore = "only after a successful route gate and an exclusive claim"]
fn feedback_walk() {
    let (raw, compiled, _frames) = input();
    let steps = spec(&raw);
    assert_eq!(raw["validate_only"], false);
    let directory = PathBuf::from(std::env::var_os("LOCO_ROUTE_LEAF").unwrap());
    assert!(directory.join("contained.permit").is_file());
    let ticket = std::fs::read(directory.parent().unwrap().join("consumed.json")).unwrap();
    assert_eq!(
        format!("{:x}", Sha256::digest(&ticket)),
        std::env::var("LOCO_FEEDBACK_CLAIM").unwrap()
    );
    let claim: Value = serde_json::from_slice(
        &std::fs::read(directory.parent().unwrap().join("consumed.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(claim["attempt_id"], raw["attempt_id"]);
    assert_eq!(claim["source_commit"], raw["source_commit"]);
    assert_eq!(
        claim["packets"][raw["cell_id"].as_str().unwrap()],
        std::env::var("LOCO_ROUTE_SHA256").unwrap()
    );
    assert_eq!(claim["gate_complete"], true);
    let mut marker = std::fs::File::create_new(directory.join("world-claimed.txt")).unwrap();
    std::io::Write::write_all(&mut marker, compiled.morphology_id.as_bytes()).unwrap();
    let mut robot = build_bw19v_velocity_only_v4_robot(&compiled).unwrap();
    let origin = robot.torso_position();
    for &handle in robot.bodies.values() {
        robot.world.bodies[handle].set_linvel(Vector::new(0.0, 0.0, -0.001), true);
    }
    let limits = limits(&raw);
    let mut previous = Value::Null;
    for step in 0..=steps {
        assert_eq!(step, robot.solver_step_count);
        let mut state = snapshot(&robot, &compiled, origin);
        let stability = robot.bw19v_stability_state(&compiled, step).unwrap();
        let kine = robot
            .bw19v_endpoint_kinematics(&compiled, &stability)
            .unwrap();
        state["stability"] = json!(stability);
        state["kinematics"] = json!(kine);
        if let Some(ctrl) = exchange(&directory, &raw, step, state, &previous, &limits, steps) {
            previous = advance(&mut robot, &compiled, ctrl);
        }
    }
    println!(
        "LOCO_ROUTE_RESULT {}",
        json!({
         "engine":"rapier_parry","name":compiled.morphology_id,"clock_bits":robot.world.integration_parameters.dt.to_bits(),
         "iterations":robot.world.integration_parameters.num_solver_iterations,
         "gravity":[robot.world.gravity.x,robot.world.gravity.y,robot.world.gravity.z],
         "descriptor_sha256":compiled.descriptor_sha256,"worlds":1,"native_steps":robot.solver_step_count,
         "cell_id":raw["cell_id"],"contact_stage":"active_pairs_after_pipeline"
        })
    );
}
