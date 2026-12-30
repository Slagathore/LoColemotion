//! The parent supplies the tested actor construction and input checks.
//! Its eight recorded frames never actuate this study. Only the newly
//! resolved velocity vector for the just-observed state can be applied.
use super::*;
use std::io::Write;
use std::time::{Duration, Instant};

fn spec(raw: &Value) -> u64 {
    assert_eq!(raw["feedback_schema"], "locolemotion_feedback_session_v3");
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

// Only this development host uses the inward policy. Preserve the stock
// builder word and check it again before installing any proposed word.
fn inward_cap(outer: f64) -> Option<[u32; 2]> {
    if !(1e-6..=1e4).contains(&outer) {
        return None;
    }
    let nominal = velocity_only_maximum_force_from_outer_impulse_v1(outer).ok()?;
    let word = nominal.to_bits();
    let fits = |x: f32| {
        x.is_normal()
            && x > 0.0
            && (x as f64) * (RAPIER_DT_S as f64) <= outer
            && 16.0 * (velocity_only_small_step_impulse_limit_v1(x) as f64) <= outer
    };
    if fits(nominal) {
        Some([word, word])
    } else if fits(f32::from_bits(word - 1)) {
        Some([word, word - 1])
    } else {
        None
    }
}

fn force_pairs(compiled: &CompiledQuadruped) -> Vec<[u32; 2]> {
    let motors = &compiled.morphology.morphology_spec.actuators;
    assert_eq!(motors.len(), 8);
    let pairs: Vec<_> = motors
        .iter()
        .enumerate()
        .map(|(i, motor)| {
            assert_eq!(motor.actuator_id, compiled.morphology.ordered_actuator_ids[i]);
            inward_cap(motor.maximum_impulse_nms).unwrap()
        })
        .collect();
    // These are checks of two frozen projections, never the source of a command.
    let expected: [[u32; 2]; 8] = match compiled.morphology_id.as_str() {
        "qsdk_r05_generated_s169" => [
            [1087237311, 1087237311],
            [1084783586, 1084783586],
            [1087237311, 1087237311],
            [1084783586, 1084783586],
            [1087928742, 1087928741],
            [1085349302, 1085349301],
            [1087928742, 1087928741],
            [1085349302, 1085349301],
        ],
        "route_shape_b" => [
            [1086198906, 1086198906],
            [1083933982, 1083933981],
            [1086198906, 1086198906],
            [1083933982, 1083933981],
            [1088967147, 1088967146],
            [1086198906, 1086198906],
            [1088967147, 1088967146],
            [1086198906, 1086198906],
        ],
        _ => panic!("Unexposed force projection"),
    };
    assert_eq!(pairs.as_slice(), expected.as_slice());
    pairs
}

fn install_inward(robot: &mut HostRobot, compiled: &CompiledQuadruped, pairs: &[[u32; 2]]) {
    assert_eq!(pairs.len(), 8);
    for (key, &[old, new]) in compiled.morphology.ordered_actuator_ids.iter().zip(pairs) {
        let joint = robot.joints[&robot.actuator_joints[key]];
        let link = robot.world.impulse_joints.get_mut(joint, true).unwrap();
        let hinge = link.data.as_revolute_mut().unwrap();
        let motor = hinge.motor().unwrap();
        assert_eq!(motor.max_force.to_bits(), old);
        assert_eq!(motor.target_vel.to_bits(), 0);
        assert_eq!(robot.actuator_maximum_force[key].to_bits(), old);
        let force = f32::from_bits(new);
        hinge.set_motor_max_force(force);
        assert_eq!(hinge.motor().unwrap().max_force.to_bits(), new);
        *robot.actuator_maximum_force.get_mut(key).unwrap() = force;
    }
}

fn retryable(error: i32, attempt: usize, spent: Duration) -> bool {
    matches!(error, 5 | 32 | 33)
        && attempt < 6
        && spent + Duration::from_millis(1 << attempt) < Duration::from_secs(30)
}

fn receive(
    path: &std::path::Path,
    start: Instant,
    mut open: impl FnMut(&std::path::Path) -> std::io::Result<std::fs::File>,
) -> (Vec<u8>, Vec<i32>) {
    use std::io::Read;
    let snapshot = || {
        let m = path.metadata().unwrap();
        (m.len(), m.modified().unwrap(), m.created().unwrap())
    };
    let stable = snapshot();
    assert!((1..=1_048_576).contains(&stable.0));
    let mut errors = vec![];
    loop {
        assert!(start.elapsed() < Duration::from_secs(30));
        assert!(!path.parent().unwrap().join("abort.txt").exists());
        let mut file = match open(path) {
            Ok(file) => file,
            Err(error) => {
                let code = error.raw_os_error().unwrap_or(-1);
                let index = errors.len();
                println!("LOCO_REPLY_OPEN {index} {code}");
                assert!(retryable(code, index, start.elapsed()));
                errors.push(code);
                std::thread::sleep(Duration::from_millis(1 << index));
                assert_eq!(snapshot(), stable);
                continue;
            }
        };
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes).unwrap();
        assert_eq!(bytes.len() as u64, stable.0);
        assert_eq!(stable, snapshot());
        assert!(start.elapsed() < Duration::from_secs(30));
        return (bytes, errors);
    }
}

#[test]
#[ignore = "requires the immutable command route"]
fn feedback_checks() {
    let (raw, compiled, frames) = input();
    let _ = spec(&raw);
    let _ = force_pairs(&compiled);
    check_delivery(raw, compiled, frames, 44);
}

fn check_delivery(
    raw: Value,
    compiled: CompiledQuadruped,
    frames: Vec<VelocityOnlyHostMappingReceiptV1>,
    controls: u64,
) {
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
    check_reply_transport(&raw);
    println!(
        "LOCO_ROUTE_CHECK {}",
        json!({"body":compiled.morphology_id,"controls":controls,"worlds":0})
    );
}

fn check_reply_transport(raw: &Value) {
    let caps = limits(raw);
    let test = json!({"attempt":raw["attempt_id"],"engine":"rapier_parry","cell_id":raw["cell_id"],
      "limits":{"step":1,"ids":raw["morphology"]["ordered_actuator_ids"],"resolved":caps,"mapped":caps},
      "sha256":"test","tick":1,"targets":vec![0.0;8],"canonical":vec![0.0;8],"words":vec![0;8]});
    assert!(approved(raw, &test, "test", 1, &caps).is_some());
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
        assert!(approved(raw, &bad, "test", 1, &caps).is_none());
    }
    let mut high = test.clone();
    high["targets"][5] = json!(3.5);
    high["canonical"][5] = json!(3.5);
    high["words"][5] = json!(3.5f32.to_bits());
    assert!(approved(raw, &high, "test", 1, &caps).is_some());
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
        assert!(approved(raw, &bad, "test", 1, &caps).is_none());
    }
    assert_eq!(inward_cap(RAPIER_DT_S as f64), Some([1.0f32.to_bits(); 2]));
    for cap in [0.0, -1.0, f64::INFINITY, f64::NAN, 1e-22, 1e11] {
        assert!(inward_cap(cap).is_none());
    }
    let first = Instant::now();
    for code in [5, 32, 33] {
        assert!(retryable(code, 0, first.elapsed()));
    }
    assert!(!retryable(2, 0, first.elapsed()));
    assert!(!retryable(5, 6, first.elapsed()));
    assert!(!retryable(32, 0, Duration::from_secs(30)));
    // Exercise the real read after an injected sharing refusal. No world is opened.
    let path = PathBuf::from(std::env::var("LOCO_ROUTE_INPUT").unwrap());
    let mut inject = true;
    let (payload, errors) = receive(&path, first, |p| {
        if std::mem::take(&mut inject) {
            Err(std::io::Error::from_raw_os_error(32))
        } else {
            std::fs::File::open(p)
        }
    });
    assert_eq!(errors, vec![32]);
    assert_eq!(format!("{:x}", Sha256::digest(payload)), std::env::var("LOCO_ROUTE_SHA256").unwrap());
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
    digest: &mut String,
) -> Option<[f32; 8]> {
    state["previous_update"] = last.clone();
    state["consumed_reply_sha256"] = json!(digest.as_str());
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
    let (bytes, errors) = receive(&reply, start, |path| std::fs::File::open(path));
    if !errors.is_empty() {
        let failures: Vec<_> = errors.iter().enumerate()
            .map(|(i, code)| json!({"attempt":i, "os_error":code})).collect();
        let info = json!({"failures":failures,"file":reply.file_name().unwrap().to_str().unwrap()});
        let mut trace = std::fs::File::create_new(reply.with_extension("access.json")).unwrap();
        writeln!(trace, "{info}").unwrap();
    }
    *digest = format!("{:x}", Sha256::digest(&bytes));
    let msg: Value = serde_json::from_slice(&bytes).unwrap();
    assert!(start.elapsed() < Duration::from_secs(30) && !folder.join("abort.txt").exists());
    Some(approved(raw, &msg, &stamp, tick, caps).expect("Rejected resolved velocity reply"))
}

#[test]
#[ignore = "only after a successful route gate and an exclusive claim"]
fn feedback_walk() {
    let (raw, compiled, _frames) = input();
    let steps = spec(&raw);
    let pairs = force_pairs(&compiled);
    walk(raw, compiled, steps, pairs, -0.001, false);
}

fn claim_route(raw: &Value, compiled: &CompiledQuadruped) -> PathBuf {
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
    directory
}

fn walk(
    raw: Value,
    compiled: CompiledQuadruped,
    steps: u64,
    pairs: Vec<[u32; 2]>,
    start_z: f32,
    signed_input: bool,
) {
    let directory = claim_route(&raw, &compiled);
    let mut robot = build_bw19v_velocity_only_v4_robot(&compiled).unwrap();
    install_inward(&mut robot, &compiled, &pairs);
    let mut digest = String::new();
    let origin = robot.torso_position();
    for &handle in robot.bodies.values() {
        robot.world.bodies[handle].set_linvel(Vector::new(0.0, 0.0, start_z), true);
    }
    let limits = limits(&raw);
    let mut previous = Value::Null;
    for step in 0..=steps {
        assert_eq!(step, robot.solver_step_count);
        let mut state = snapshot(&robot, &compiled, origin);
        if signed_input {
            state["damping_words"] = signed::damping_words(&robot, &compiled);
        }
        let stability = robot.bw19v_stability_state(&compiled, step).unwrap();
        let kine = robot
            .bw19v_endpoint_kinematics(&compiled, &stability)
            .unwrap();
        state["stability"] = json!(stability);
        state["kinematics"] = json!(kine);
        if let Some(ctrl) = exchange(&directory, &raw, step, state, &previous, &limits, steps, &mut digest) {
            previous = advance(&mut robot, &compiled, ctrl);
        }
    }
    println!(
        "LOCO_ROUTE_RESULT {}",
        json!({
         "engine":"rapier_parry","name":compiled.morphology_id,"clock_bits":robot.world.integration_parameters.dt.to_bits(),
         "iterations":robot.world.integration_parameters.num_solver_iterations,
         "gravity":[robot.world.gravity.x,robot.world.gravity.y,robot.world.gravity.z],
         "force_projection":pairs,"descriptor_sha256":compiled.descriptor_sha256,"worlds":1,"native_steps":robot.solver_step_count,
         "cell_id":raw["cell_id"],"contact_stage":"active_pairs_after_pipeline"
        })
    );
}

#[path = "creature_signed_feedback.rs"]
mod signed;

#[path = "creature_prepared_drop.rs"]
mod prepared;
