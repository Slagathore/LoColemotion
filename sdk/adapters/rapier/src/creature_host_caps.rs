//! Generic development paths only. This probe lives under cfg(test) so it
//! can use the constructor's private force plan without exporting a new API.
use super::*;

fn single(descriptor: BoundedQuadrupedDescriptor) -> Result<Value, String> {
    let compiled = compile_bounded_quadruped(descriptor).map_err(|err| err.to_string())?;
    let plan =
        compile_actuator_force_plan_v1(&compiled, HostMotorProfile::CanonicalVelocityOnlyV4, None)?;
    if plan.public_profile_bound || plan.ordered_entries.len() != 8 {
        return Err("unexpected actuator plan".into());
    }
    let mut rows = Vec::new();
    for (i, entry) in plan.ordered_entries.iter().enumerate() {
        let axis = compiled
            .morphology
            .morphology_spec
            .joints
            .iter()
            .find(|j| j.joint_id == entry.joint_id)
            .ok_or("unbound joint")?;
        let builder = RevoluteJointBuilder::new(Vector::Z)
            .local_anchor1(vector(axis.anchor_parent_m))
            .local_anchor2(vector(axis.anchor_child_m))
            .limits([axis.lower_limit_rad as f32, axis.upper_limit_rad as f32]);
        let limit = entry.maximum_force_nm;
        let mut joint = build_velocity_only_joint_v1(builder, 0.0, limit)?;
        let target = if i % 2 == 0 { 0.125 } else { -0.125 };
        let r = update_velocity_only_motor_v1(&mut joint, target, limit)?;
        rows.push(json!({
            "actuator_id": entry.actuator_id,
            "joint_id": entry.joint_id,
            "outer_impulse_bits": entry.portable_maximum_outer_step_impulse_nms.to_bits().to_string(),
            "force_bits": limit.to_bits(),
            "readback_bits": r.maximum_force_nm.to_bits(),
            "velocity_bits": r.target_velocity_rad_s.to_bits(),
            "damping": r.damping_nm_s_per_rad,
            "stiffness": r.stiffness_nm_per_rad,
            "force_based": r.model == MotorModel::ForceBased,
            "valid": r.validates(target, limit)
        }));
    }
    Ok(json!({
        "body": compiled.morphology_id,
        "descriptor_sha256": compiled.descriptor_sha256,
        "morphology_sha256": compiled.morphology.morphology_spec_sha256,
        "clock_bits": RAPIER_DT_S.to_bits(),
        "world_build_count": 0,
        "rows": rows,
    }))
}

#[test]
fn rejects_bad_outer_caps_and_targets() {
    for impulse in [0.0, -1.0, f64::NAN, f64::INFINITY, f64::MAX] {
        assert!(velocity_only_maximum_force_from_outer_impulse_v1(impulse).is_err());
    }
    for (target, limit) in [(f32::NAN, 1.0), (0.0, 0.0), (0.0, -1.0)] {
        assert!(
            build_velocity_only_joint_v1(RevoluteJointBuilder::new(Vector::Z), target, limit)
                .is_err()
        );
    }
    let mut joint =
        build_velocity_only_joint_v1(RevoluteJointBuilder::new(Vector::Z), 0.0, 1.0).unwrap();
    assert!(update_velocity_only_motor_v1(&mut joint, f32::INFINITY, 1.0).is_err());
    assert!(update_velocity_only_motor_v1(&mut joint, 0.0, -1.0).is_err());
}

#[test]
#[ignore = "run only in the bound development comparison"]
fn project_exposed_hosts() {
    let population: Value =
        serde_json::from_str(include_str!("../../../discovery/creature_breadth_v1.json")).unwrap();
    let descriptions = population["population_spec"]["descriptors"]
        .as_array()
        .unwrap();
    let receipts: Vec<_> = [0usize, 2]
        .into_iter()
        .map(|i| {
            let value = serde_json::from_value(descriptions[i].clone()).unwrap();
            single(value).unwrap()
        })
        .collect();
    println!("LOCO_RAPIER_CAP_V1 {}", json!({"results": receipts}));
}
