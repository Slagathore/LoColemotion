//! Four prepared placements on the unmodified bounded bodies. This is a
//! discovery clock. Production walking continues to use its 120 Hz step.
use super::*;
use rapier3d::prelude::{
    CoefficientCombineRule, Group, InteractionGroups, InteractionTestMode, Pose, Rotation,
    SharedShape,
};

const INPUT: &str = "locolemotion_rapier_landing_input_v2";
const DT: f32 = 1.0 / 600.0;
const STEPS: u64 = 264;
const SHAPES: [&str; 2] = [
    "sha256:7873e4f9cbc513b4b9dd45739f9bec730b86f587c45f8c548800ea8a43e62c45",
    "sha256:bdc8a1e1da33a33cb978598ae4423895b0faa5cace5dc55bd6b397c02e631854",
];
// Generalized coordinates in the source convention, position then wxyz
// then eight angles. Pin every word before converting to the host basis.
const Q: [[u32; 15]; 4] = [
    [
        0, 0, 1049045195, 1058195784, 3204582326, 1056331307, 1054490145, 3207300383, 0, 0, 0, 0,
        0, 0, 0,
    ],
    [
        0, 0, 1049010492, 1057663802, 3205147450, 1055438535, 1055438535, 3207300383, 0, 0, 0, 0,
        0, 0, 0,
    ],
    [
        0, 0, 1049560345, 1058195784, 1057098678, 3203814955, 1054490145, 0, 0, 0, 0, 0, 0,
        1059816735, 0,
    ],
    [
        0, 0, 1049533645, 1057663802, 1057663802, 3202922183, 1055438535, 0, 0, 0, 0, 0, 0,
        1059816735, 0,
    ],
];
const ARMS: [&str; 7] = ["brake", "141", "135", "222", "1072", "1000", "1144"];

fn input() -> (Value, CompiledQuadruped) {
    let file = PathBuf::from(std::env::var_os("LOCO_ROUTE_INPUT").unwrap());
    let data = std::fs::read(file).unwrap();
    assert_eq!(
        format!("{:x}", Sha256::digest(&data)),
        std::env::var("LOCO_ROUTE_SHA256").unwrap()
    );
    let raw: Value = serde_json::from_slice(&data).unwrap();
    let desc: BoundedQuadrupedDescriptor =
        serde_json::from_value(raw["descriptor"].clone()).unwrap();
    let compiled = compile_bounded_quadruped(desc).unwrap();
    assert_eq!(raw["descriptor_sha256"], compiled.descriptor_sha256);
    assert_eq!(
        raw["morphology_sha256"],
        compiled.morphology.morphology_spec_sha256
    );
    assert_eq!(raw["name"], compiled.morphology_id);
    assert_eq!(
        raw["morphology"]["ordered_actuator_ids"],
        json!(compiled.morphology.ordered_actuator_ids)
    );
    assert_eq!(
        raw["morphology"]["ordered_body_ids"],
        json!(compiled.morphology.ordered_body_ids)
    );
    assert_eq!(limits(&raw), vec![3.5; 8]);
    (raw, compiled)
}

fn prepare(raw: &Value, c: &CompiledQuadruped) -> Option<(usize, Vec<[u32; 2]>)> {
    let cell = &raw["assignment"]["declaration"];
    let pose = usize::try_from(cell["pose"].as_u64()?).ok()?;
    let pin = pose.checked_sub(4)?;
    let q = Q.get(pin)?;
    let slot = cell["slot"].as_u64()?;
    let arm = ARMS[(slot % 7) as usize];
    let role = cell["role"].as_str()?;
    if raw["schema_version"] != INPUT
        || raw["feedback_schema"] != "locolemotion_prepared_transfer_session_v1"
        || raw["controller_sha256"]
            != "f88cb47a720802ac95d3f4553bd238f5812a6e9b291b17f5e2717708aa3d5b99"
        || raw["floor"] != "fixed_halfspace_y0"
        || raw["host"] != "rapier_parry"
        || raw["frequency"] != 120
        || raw["solver_hz"] != 600
        || raw["decisions"] != STEPS
        || raw["seed"] != 1062571
        || raw["release_authority"] != false
        || raw["physical_acceptance_authority"] != false
        || raw["training_data_authority"] != false
        || raw.get("continuation").is_some()
        || raw["reset"]["qpos_words"] != json!(q)
        || raw["reset"]["qvel_words"] != json!(vec![0; 14])
        || raw["reset"]["dt"] != DT.to_bits()
        || c.descriptor_sha256 != SHAPES[pin / 2]
        || cell["descriptor"] != raw["descriptor"]
        || cell["motor_effectiveness"] != json!(vec![1; 8])
        || raw["assignment"]["arm"] != arm
        || raw["assignment"]["pose"] != pose
        || raw["assignment"]["index"] != slot % 7
        || raw["assignment"]["repeat"] != (slot >= 7)
        || raw["assignment"]["body"] != if pose < 6 { 19 } else { 1 }
        || !(role == "main" && slot < 14
            || role == "route" && (pose == 4 || pose == 7) && slot <= 7)
        || cell["cell_id"] != format!("cpu_landing_{role}_{pose}_{slot:02}")
        || raw["cell_id"] != format!("rapier_landing_{role}_{pose}_{slot:02}")
        || !(if arm == "brake" {
            cell["code"].is_null()
        } else {
            cell["code"].as_u64()?.to_string() == arm
        })
        || cell["code"] != raw["assignment"]["code"]
        || raw["reset"]["force"].as_array()?.len() != 8
        || c.morphology.morphology_spec.actuators.len() != 8
    {
        return None;
    }
    // The frozen outer impulse covers five integrations of sixteen small
    // steps each. Check both the real product and the rounded small-step cap.
    let mut pairs = Vec::new();
    for (i, motor) in c.morphology.morphology_spec.actuators.iter().enumerate() {
        let bound = motor.maximum_impulse_nms;
        let [stock, inward] = inward_cap(bound)?;
        let selected = (0..=3).map(|n| inward - n).find(|&word| {
            let f = f32::from_bits(word);
            (f as f64) * (DT as f64) * 5.0 <= bound && (f * DT / 16.0) as f64 * 80.0 <= bound
        })?;
        let pair = [stock, selected];
        if raw["reset"]["force"][i] != json!(pair)
            || motor.actuator_id != c.morphology.ordered_actuator_ids[i]
            || motor.maximum_target_speed_rad_s != 3.5
        {
            return None;
        }
        pairs.push(pair);
    }
    Some((pin, pairs))
}

fn poses(c: &CompiledQuadruped, pin: usize) -> Vec<(Vector, Rotation)> {
    let q = Q[pin].map(f32::from_bits);
    // MuJoCo X,-Z,Y becomes SDK X,Y,Z. Angles remain signed about local Z.
    let root = Rotation::from_xyzw(q[4], q[6], -q[5], q[3]);
    assert!((root.length_squared() - 1.0).abs() < 2e-7);
    let root = root.normalize();
    let mut nodes = vec![(Vector::new(q[0], q[2], -q[1]), root)];
    let ids = &c.morphology.ordered_body_ids;
    assert_eq!(ids.len(), 9);
    assert_eq!(ids[0], "torso");
    for (i, spec) in c.morphology.morphology_spec.joints.iter().enumerate() {
        let parent = if i % 2 == 0 { 0 } else { i };
        assert_eq!(ids[parent], spec.parent_body_id);
        assert_eq!(ids[i + 1], spec.child_body_id);
        assert_eq!(spec.joint_id, c.morphology.ordered_joint_ids[i]);
        assert_eq!(vector(spec.axis_parent_unit), Vector::Z);
        let (p, rot) = nodes[parent];
        let r = (rot * Rotation::from_rotation_z(q[7 + i])).normalize();
        let anchor = p + rot * vector(spec.anchor_parent_m);
        let point = anchor - r * vector(spec.anchor_child_m);
        assert!((point + r * vector(spec.anchor_child_m) - anchor).length() < 2e-7);
        nodes.push((point, r));
    }
    assert_eq!(nodes.len(), 9);
    nodes
}

// All positions, speeds, orientations, impulses and normal components below
// are losslessly promoted from f32 before decimal serialization.
fn values(p: Vector) -> [f64; 3] {
    assert!(p.is_finite());
    [p.x as f64, p.y as f64, p.z as f64]
}

// Only the prepared comparison replaces the fixed cuboid. Keep its parent,
// groups, combine rule and material. A local floor point is now in world axes.
fn replace_ground(robot: &mut HostRobot) {
    assert_eq!(robot.solver_step_count, 0);
    let handle = robot.ground_collider;
    let ground = &robot.world.colliders[handle];
    let parent = ground.parent().unwrap();
    let body = &robot.world.bodies[parent];
    assert!(body.is_fixed());
    assert_eq!(body.colliders(), &[handle]);
    assert_eq!(body.translation(), Vector::new(0.0, -0.05, 0.0));
    assert_eq!(body.rotation(), &Rotation::IDENTITY);
    assert_eq!(ground.position_wrt_parent(), Some(&Pose::IDENTITY));
    assert_eq!(
        ground.shape().as_cuboid().unwrap().half_extents,
        Vector::new(10.0, 0.05, 10.0)
    );
    robot.world.colliders[handle].set_shape(SharedShape::halfspace(Vector::Y));
    robot.world.bodies[parent].set_translation(Vector::ZERO, true);
    robot
        .world
        .bodies
        .propagate_modified_body_positions_to_colliders(&mut robot.world.colliders);
}

fn floor_readback(robot: &HostRobot) -> Value {
    let ground = &robot.world.colliders[robot.ground_collider];
    let parent = &robot.world.bodies[ground.parent().unwrap()];
    let shape = ground.shape().as_halfspace().unwrap();
    assert!(parent.is_fixed() && parent.is_enabled() && ground.is_enabled());
    assert_eq!(parent.position(), &Pose::IDENTITY);
    assert_eq!(ground.position_wrt_parent(), Some(&Pose::IDENTITY));
    assert_eq!(ground.position(), &Pose::IDENTITY);
    assert_eq!(shape.normal, Vector::Y);
    assert_eq!(ground.contact_skin(), 0.0);
    assert!(!ground.is_sensor());
    assert_eq!(ground.friction(), BW19V_AUTHORED_FRICTION);
    assert_eq!(ground.friction_combine_rule(), CoefficientCombineRule::Min);
    assert_eq!(ground.restitution(), 0.0);
    assert_eq!(
        ground.collision_groups(),
        InteractionGroups::new(Group::GROUP_1, Group::GROUP_2, InteractionTestMode::And)
    );
    json!({
        "kind":"halfspace","origin":values(ground.translation()),
        "axis":values(shape.normal),"fixed":parent.is_fixed()
    })
}

fn sample(robot: &HostRobot, c: &CompiledQuadruped, targets: [f32; 8]) -> Value {
    let outer = robot.solver_step_count;
    let state = robot.state_frame(c, outer / 5, Vector::ZERO).unwrap();
    let mut bodies = Vec::new();
    let mut points = Vec::new();
    for (index, key) in c.morphology.ordered_body_ids.iter().enumerate() {
        let body = &robot.world.bodies[robot.bodies[key]];
        assert!(!body.is_sleeping());
        let r = body.rotation();
        assert!((r.length_squared() - 1.0).abs() < 2e-5);
        bodies.push(json!({
            "p":values(body.translation()),
            "xyzw":[r.x as f64,r.y as f64,r.z as f64,r.w as f64],
            "v":values(body.linvel()),"omega":values(body.angvel())
        }));
        let collider = robot.colliders[key];
        assert_eq!(robot.world.colliders[collider].contact_skin(), 0.0);
        if let Some(pair) = robot.world.contact_pair(collider, robot.ground_collider) {
            let first = pair.collider1 == collider;
            assert!(if first {
                pair.collider2 == robot.ground_collider
            } else {
                pair.collider1 == robot.ground_collider && pair.collider2 == collider
            });
            for (m, manifold) in pair.manifolds.iter().enumerate() {
                let selected = &manifold.data.solver_contacts;
                let enabled = manifold
                    .data
                    .solver_flags
                    .contains(rapier3d::prelude::SolverFlags::COMPUTE_IMPULSES);
                assert!(enabled || selected.is_empty());
                assert_eq!(manifold.subshape1, 0);
                assert_eq!(manifold.subshape2, 0);
                assert!(manifold.subshape_pos1.is_none() && manifold.subshape_pos2.is_none());
                let mut by_id = vec![None; manifold.points.len()];
                for (slot, sc) in selected.iter().enumerate() {
                    let j = sc.contact_id[0] as usize;
                    assert!(j <= u8::MAX as usize);
                    assert!(by_id[j].replace(slot).is_none());
                }
                for (j, pt) in manifold.points.iter().enumerate() {
                    // Tracked points are persistent. An impulse carried on a
                    // point omitted from the solver is not a current load.
                    let solver = by_id[j].map(|slot| {
                        let sc = &selected[slot];
                        assert_eq!(sc.dist, pt.dist);
                        assert!(sc.warmstart_impulse >= 0.0 && sc.warmstart_impulse.is_finite());
                        json!({
                            "slot":slot,"id":sc.contact_id[0],"mid":values(sc.point),
                            "dist":sc.dist as f64,"mu":sc.friction as f64,
                            "restitution":sc.restitution as f64,
                            "incoming":sc.warmstart_impulse as f64
                        })
                    });
                    let (ground, local) = if first {
                        (pt.local_p2, pt.local_p1)
                    } else {
                        (pt.local_p1, pt.local_p2)
                    };
                    // Give the floor-to-body normal in world axes and retain both
                    // witnesses. The ground has no horizontal shift or rotation.
                    let n = manifold.data.normal;
                    assert!(pt.data.impulse.is_finite() && pt.dist.is_finite());
                    assert!(pt.data.warmstart_impulse.is_finite());
                    points.push(json!({
                        "body":index+1,"manifold":m,"point":j,"body_first":first,
                        "ground":values(ground),"local":values(local),
                        "normal":values(if first { -n } else { n }),
                        "gap":pt.dist as f64,"impulse":pt.data.impulse as f64,
                        "last":pt.data.warmstart_impulse as f64,"solver":solver,
                        "enabled":enabled,"count":selected.len()
                    }));
                }
            }
        }
    }
    let mut motors = Vec::new();
    for (i, key) in c.morphology.ordered_actuator_ids.iter().enumerate() {
        let handle = robot.joints[&robot.actuator_joints[key]];
        let joint = robot.world.impulse_joints.get(handle).unwrap();
        let motor = joint.data.as_revolute().unwrap().motor().unwrap();
        assert_eq!(motor.damping, 10.0);
        assert_eq!(motor.stiffness, 0.0);
        assert_eq!(motor.max_force, robot.actuator_maximum_force[key]);
        assert_eq!(motor.target_vel.to_bits(), targets[i].to_bits());
        let cap = motor.max_force * DT / 16.0;
        assert!(motor.impulse.is_finite() && motor.impulse.abs() <= cap);
        motors.push(json!({
            "id":key,"target":motor.target_vel.to_bits(),"force":motor.max_force.to_bits(),
            "damping":motor.damping.to_bits(),"stiffness":motor.stiffness.to_bits(),
            "small_cap":cap.to_bits(),"impulse":motor.impulse as f64
        }));
    }
    let joints: Vec<[f64; 3]> = state
        .ordered_joint_observations
        .iter()
        .map(|j| {
            let row = [
                j.position_rad.unwrap(),
                j.velocity_rad_s.unwrap(),
                j.anchor_error_m.unwrap(),
            ];
            assert!(row.iter().all(|v| v.is_finite()));
            row
        })
        .collect();
    json!({"step":outer,"floor":floor_readback(robot),"bodies":bodies,"joints":joints,"points":points,"motors":motors})
}

// A fresh query has no persistent manifold, solver or world. Compare
// directions at identical poses without claiming dynamic equivalence.
fn floor_query(floor: &SharedShape, part: &SharedShape, pos: Pose, reversed: bool) -> Value {
    use rapier3d::parry::query::{
        ContactManifold, DefaultQueryDispatcher, PersistentQueryDispatcher,
    };

    let (relative, a, b) = if reversed {
        (pos.inverse(), part, floor)
    } else {
        (pos, floor, part)
    };
    let mut result: Vec<ContactManifold<(), ()>> = Vec::new();
    DefaultQueryDispatcher
        .contact_manifolds(
            &relative,
            a.as_ref(),
            b.as_ref(),
            0.005,
            &mut result,
            &mut None,
        )
        .unwrap();
    assert_eq!(result.len(), 1);
    let manifold = &result[0];
    assert!(!manifold.points.is_empty());
    let axis = if reversed {
        -(pos.rotation * manifold.local_n1)
    } else {
        manifold.local_n1
    };
    let level = floor.as_halfspace().is_some();
    let y = if level { 0.0 } else { 0.05 };
    let mut height = 0.0_f32;
    for pt in &manifold.points {
        let witness = if reversed { pt.local_p2 } else { pt.local_p1 };
        assert!(witness.is_finite() && pt.dist.is_finite());
        height = height.max((witness.y - y).abs());
    }
    assert!(axis.is_finite());
    if level {
        assert!(height <= 1e-5);
        assert!((axis - Vector::Y).abs().max_element() <= 1e-5);
    }
    json!({"normal":values(axis),"height":height as f64,"points":manifold.points.len()})
}

fn check_floor_queries() {
    let plane = SharedShape::halfspace(Vector::Y);
    let slab = SharedShape::cuboid(10.0, 0.05, 10.0);
    let box_shape = SharedShape::cuboid(0.3, 0.12, 0.2);
    let capsule = SharedShape::capsule_y(0.08, 0.04);
    for part in [&box_shape, &capsule] {
        for reversed in [false, true] {
            floor_query(&plane, part, Pose::translation(0.1, 0.1199, 0.2), reversed);
        }
    }

    // Body 19's front right distal capsule just before the three recorded
    // solves. The adapter gate binds these bit patterns to the failed pilot.
    let leg = SharedShape::capsule_y(f32::from_bits(1034588890), f32::from_bits(1026642480));
    let mut rows = Vec::new();
    for (step, words) in [
        (
            93,
            [
                1043325632, 1027528868, 1051571408, 3203482450, 1055669394, 3204572340, 1057881150,
            ],
        ),
        (
            102,
            [
                1043430042, 1026875155, 1051558820, 3203483091, 1055709629, 3204781848, 1057667645,
            ],
        ),
        (
            241,
            [
                1043566942, 1028058383, 1051476615, 3203662709, 1055562442, 3205133291, 1057300253,
            ],
        ),
    ] {
        let [x, y, z, a, b, c, d] = words.map(f32::from_bits);
        let mut pose = Pose::translation(x, y, z);
        pose.rotation = Rotation::from_xyzw(a, b, c, d);
        let mut offset = Pose::translation(x, y + 0.05, z);
        offset.rotation = pose.rotation;
        for flip in [false, true] {
            rows.push(json!({
                "solve":step,"pose":words,"body_first":flip,
                "slab":floor_query(&slab,&leg,offset,flip),
                "halfspace":floor_query(&plane,&leg,pose,flip)
            }));
        }
    }
    println!("LOCO_FLOOR_QUERIES {}", json!(rows));
}

#[test]
#[ignore = "requires a prepared-drop packet and no world"]
fn checks() {
    let (raw, compiled) = input();
    assert_eq!(raw["validate_only"], true);
    let (pin, pairs) = prepare(&raw, &compiled).expect("unregistered drop");
    assert_eq!(pairs.len(), 8);
    poses(&compiled, pin);
    for k in 0..32 {
        let mut bad = raw.clone();
        match k {
            0 => bad["schema_version"] = json!("walk"),
            1 => bad["feedback_schema"] = json!("signed"),
            2 => bad["host"] = json!("mujoco"),
            3 => bad["controller_sha256"] = json!("other"),
            4 => bad["seed"] = json!(1062572),
            5 => bad["decisions"] = json!(263),
            6 => bad["frequency"] = json!(600),
            7 => bad["solver_hz"] = json!(120),
            8 => bad["reset"]["qpos_words"][2] = json!(0),
            9 => bad["reset"]["qpos_words"][4] = json!(0),
            10 => bad["reset"]["qvel_words"][13] = json!(1),
            11 => bad["reset"]["dt"] = json!(RAPIER_DT_S.to_bits()),
            12 => bad["reset"]["force"][3][1] = json!(0),
            13 => bad["assignment"]["body"] = json!(2),
            14 => bad["assignment"]["arm"] = json!("step"),
            15 => bad["assignment"]["declaration"]["role"] = json!("pilot"),
            16 => bad["assignment"]["declaration"]["slot"] = json!(14),
            17 => bad["assignment"]["declaration"]["code"] = json!(187),
            18 => bad["assignment"]["declaration"]["pose"] = json!(2),
            19 => bad["assignment"]["declaration"]["cell_id"] = json!("alias"),
            20 => bad["assignment"]["declaration"]["motor_effectiveness"][3] = json!(0.75),
            21 => bad["assignment"]["declaration"]["descriptor"] = Value::Null,
            22 => bad["assignment"]["index"] = json!(9),
            23 => bad["assignment"]["repeat"] = Value::Null,
            24 => bad["cell_id"] = json!("other"),
            25 => bad["training_data_authority"] = json!(true),
            26 => bad["release_authority"] = json!(true),
            27 => bad["physical_acceptance_authority"] = json!(true),
            28 => bad["continuation"] = Value::Null,
            29 => bad["floor"] = json!("cuboid"),
            30 => bad["schema_version"] = json!("locolemotion_rapier_landing_input_v1"),
            _ => bad["reset"]["force"] = json!([]),
        }
        assert!(prepare(&bad, &compiled).is_none(), "accepted mutation {k}");
    }
    // Two preparation checks, 32 refusals, 30 exchanges and ten shape queries
    // (four simple contacts and six paired comparisons in both shape orders).
    check_floor_queries();
    check_reply_transport(&raw);
    println!(
        "LOCO_ROUTE_CHECK {}",
        json!({
            "body":compiled.morphology_id,"controls":74,"worlds":0
        })
    );
}

#[test]
#[ignore = "requires a fresh prepared-drop claim on the verified publication"]
fn run() {
    let (raw, c) = input();
    let (pin, pairs) = prepare(&raw, &c).unwrap();
    let nodes = poses(&c, pin);
    let directory = claim_route(&raw, &c);
    let mut robot = build_bw19v_velocity_only_v4_robot(&c).unwrap();
    assert_eq!(robot.world.integration_parameters.dt, RAPIER_DT_S);
    assert_eq!(robot.world.integration_parameters.num_solver_iterations, 16);
    assert_eq!(robot.world.integration_parameters.max_ccd_substeps, 1);
    assert_eq!(
        robot.world.colliders[robot.ground_collider].contact_skin(),
        0.0
    );
    assert_eq!(
        robot.world.integration_parameters.warmstart_coefficient,
        1.0
    );
    replace_ground(&mut robot);
    robot.world.integration_parameters.dt = DT;
    install_inward(&mut robot, &c, &pairs);
    // Establish the hinges at zero first. Tucking a hip must not shift its
    // reference angle or change either stop. This is the sole pose write.
    for (key, (p, r)) in c.morphology.ordered_body_ids.iter().zip(nodes) {
        let body = &mut robot.world.bodies[robot.bodies[key]];
        body.set_translation(p, true);
        body.set_rotation(r, true);
        assert_eq!(body.linvel(), Vector::ZERO);
        assert_eq!(body.angvel(), Vector::ZERO);
        assert!(body.is_dynamic() && body.is_ccd_enabled());
        assert_eq!(body.additional_solver_iterations(), 0);
        assert_eq!(body.linear_damping(), 0.);
        assert_eq!(body.angular_damping(), 0.);
        assert_eq!(body.gravity_scale(), 1.);
    }
    let limits = limits(&raw);
    let mut digest = String::new();
    let mut block = vec![sample(&robot, &c, [0.0; 8])];
    let mut previous = Value::Null;
    for tick in 0..=STEPS {
        assert_eq!(robot.solver_step_count, tick * 5);
        let ask = json!({"tick":tick, "samples":block});
        if let Some(values) = exchange(
            &directory,
            &raw,
            tick,
            ask,
            &previous,
            &limits,
            STEPS,
            &mut digest,
        ) {
            block.clear();
            for _ in 0..5 {
                let ack = advance(&mut robot, &c, values);
                assert_eq!(ack["impulse_violations"], 0);
                block.push(sample(&robot, &c, values));
            }
            previous = json!({"tick":tick, "applications":40,"integrations":5});
        }
    }
    assert_eq!(robot.world.integration_parameters.dt, DT);
    let masses: Vec<f64> = c
        .morphology
        .ordered_body_ids
        .iter()
        .map(|key| {
            let part = &robot.world.bodies[robot.bodies[key]];
            assert_eq!(part.local_center_of_mass(), Vector::ZERO);
            assert!(part.mass() > 0.0 && part.mass().is_finite());
            part.mass() as f64
        })
        .collect();
    println!(
        "LOCO_ROUTE_RESULT {}",
        json!({
            "engine":"rapier_parry","name":c.morphology_id,"clock_bits":DT.to_bits(),
            "iterations":robot.world.integration_parameters.num_solver_iterations,
            "pgs":robot.world.integration_parameters.num_internal_pgs_iterations,
            "stabilization":robot.world.integration_parameters.num_internal_stabilization_iterations,
            "gravity":values(robot.world.gravity),"friction":BW19V_AUTHORED_FRICTION as f64,
            "force_projection":pairs,"descriptor_sha256":c.descriptor_sha256,"worlds":1,
            "body_ids":c.morphology.ordered_body_ids,"mass_kg":masses,
            "native_steps":robot.solver_step_count,"cell_id":raw["cell_id"],"contact_stage":"post_pipeline"
        })
    );
}
