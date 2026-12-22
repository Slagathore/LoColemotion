//! Development command playback using the adapter's generic velocity-only
//! constructor and its ordinary actuator path. No controller or new public API.
use super::*;
use std::path::PathBuf;

fn check_frames(
    compiled: &CompiledQuadruped,
    frames: &[VelocityOnlyHostMappingReceiptV1],
) -> Result<(), String> {
    if frames.len() != 8 {
        return Err("eight clocks required".into());
    }
    for (tick, v) in frames.iter().enumerate() {
        if v.semantic_step != tick as u64
            || v.ordered_commands.len() != 8
            || v.host_profile_id != RAPIER_FORCE_BASED_VELOCITY_ONLY_PROFILE_ID
            || v.canonical_to_host_velocity_sign != 1.0
            || v.native_position_stiffness != 0.0
            || v.independent_native_position_feedback_applied
            || v.physics_state_modified
            || v.physical_acceptance_authority
            || !v.safe_no_actuation_preserved
            || v.world_build_count != 0
            || v.host_response_characterized_for_this_profile
        {
            return Err(format!("invalid motor mapping at {tick}"));
        }
        for (entry, command) in compiled
            .morphology
            .morphology_spec
            .actuators
            .iter()
            .zip(&v.ordered_commands)
        {
            let target = command.host_target_velocity_rad_s;
            if command.actuator_id != entry.actuator_id
                || !target.is_finite()
                || target.to_bits() != command.canonical_target_velocity_rad_s.to_bits()
                || command.native_target_position_rad.is_some()
                || command.host_clamped
                || command.valid_through_step < tick as u64
                || !(command.maximum_host_target_speed_rad_s > 0.0
                    && command.maximum_host_target_speed_rad_s <= 3.5)
                || target.abs() > command.maximum_host_target_speed_rad_s
            {
                return Err(format!("actuator order or bounds at {tick}"));
            }
        }
    }
    Ok(())
}

fn input() -> (
    Value,
    CompiledQuadruped,
    Vec<VelocityOnlyHostMappingReceiptV1>,
) {
    let (raw, compiled, frames) = verified_packet("locolemotion_motion_input_v1");
    assert_eq!(raw["lateral_velocity_m_s"], 0.001);
    (raw, compiled, frames)
}

fn verified_packet(schema: &str) -> (
    Value,
    CompiledQuadruped,
    Vec<VelocityOnlyHostMappingReceiptV1>,
) {
    let file = PathBuf::from(std::env::var_os("LOCO_ROUTE_INPUT").expect("missing route"));
    let data = std::fs::read(file).unwrap();
    assert_eq!(
        format!("{:x}", Sha256::digest(&data)),
        std::env::var("LOCO_ROUTE_SHA256").unwrap()
    );
    let raw: Value = serde_json::from_slice(&data).unwrap();
    assert_eq!(raw["host"], "rapier_parry");
    assert_eq!(raw["schema_version"], schema);
    let descriptor: BoundedQuadrupedDescriptor =
        serde_json::from_value(raw["descriptor"].clone()).unwrap();
    let compiled = compile_bounded_quadruped(descriptor).unwrap();
    assert_eq!(raw["descriptor_sha256"], compiled.descriptor_sha256);
    assert_eq!(
        raw["morphology_sha256"],
        compiled.morphology.morphology_spec_sha256
    );
    let frames: Vec<VelocityOnlyHostMappingReceiptV1> =
        serde_json::from_value(raw["frames"].clone()).unwrap();
    check_frames(&compiled, &frames).unwrap();
    assert_eq!(raw["name"], compiled.morphology_id);
    for (t, frame) in frames.iter().enumerate() {
        for (i, cmd) in frame.ordered_commands.iter().enumerate() {
            let projected = (cmd.host_target_velocity_rad_s as f32).to_bits();
            assert_eq!(raw["target_bits"][t][i], projected);
        }
    }
    (raw, compiled, frames)
}

#[test]
#[ignore = "requires the immutable command route"]
fn route_controls() {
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
    println!(
        "LOCO_ROUTE_CHECK {}",
        json!({"body":compiled.morphology_id,"controls":12,"worlds":0})
    );
}

fn snapshot(robot: &HostRobot, compiled: &CompiledQuadruped, origin: Vector) -> Value {
    let tick = robot.solver_step_count;
    let state = robot.state_frame(compiled, tick, origin).unwrap();
    let live = robot.live_explorer_frame_payload().unwrap();
    let mut motors = Vec::new();
    for actuator in &compiled.morphology.morphology_spec.actuators {
        let handle = robot.joints[&robot.actuator_joints[&actuator.actuator_id]];
        let motor = robot
            .world
            .impulse_joints
            .get(handle)
            .unwrap()
            .data
            .as_revolute()
            .unwrap()
            .motor()
            .unwrap();
        assert!(
            motor.impulse.is_finite()
                && motor.max_force.is_finite()
                && motor.target_vel.is_finite()
        );
        motors.push(
            json!({"id":actuator.actuator_id,"bits":motor.target_vel.to_bits(),
   "force_bits":motor.max_force.to_bits(),"impulse":motor.impulse as f64,
   "small_step_limit":velocity_only_small_step_impulse_limit_v1(motor.max_force) as f64}),
        );
    }
    json!({"tick":tick,"state":state,"snapshot":live,"motors":motors})
}

#[test]
#[ignore = "only after a successful route gate and an exclusive claim"]
fn command_route() {
    let (raw, compiled, frames) = input();
    assert_eq!(raw["validate_only"], false);
    let directory = PathBuf::from(std::env::var_os("LOCO_ROUTE_LEAF").unwrap());
    assert!(directory.join("contained.permit").is_file());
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
    let mut samples = vec![snapshot(&robot, &compiled, origin)];
    let mut totals = Vec::new();
    for mapping in &frames {
        let (applications, violations) = robot
            .apply_bw19v_velocity_only_v4_actuation(mapping)
            .unwrap();
        totals.push(json!({"applications":applications,"impulse_violations":violations}));
        samples.push(snapshot(&robot, &compiled, origin));
    }
    println!(
        "LOCO_ROUTE_RESULT {}",
        json!({
         "engine":"rapier_parry","name":compiled.morphology_id,"clock_bits":robot.world.integration_parameters.dt.to_bits(),
         "iterations":robot.world.integration_parameters.num_solver_iterations,
         "gravity":[robot.world.gravity.x,robot.world.gravity.y,robot.world.gravity.z],
         "descriptor_sha256":compiled.descriptor_sha256,"worlds":1,"updates":totals,"samples":samples,
         "cell_id":raw["cell_id"],"native_steps":robot.solver_step_count,"contact_stage":"active_pairs_after_pipeline"
        })
    );
}

#[path = "creature_feedback.rs"]
mod feedback;
