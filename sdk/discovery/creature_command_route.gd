extends SceneTree
## Development route. Create no robot until the owner has closed the
## zero-world gate and the job permit and single-use claim both agree.

const Wire := preload("res://sdk/discovery/creature_number_wire.gd")
const Transport := preload("res://sdk/trace_analysis/godot_authoritative_json_transport.gd")
const Adapter := preload("res://scripts/lab/gait/sdk_godot_jolt_adapter.gd")
const DT := 1.0 / 120.0
var packet: Dictionary
var identity := {}
var bodies := {}
var hinges: Array[HingeJoint3D] = []
var ground: StaticBody3D
var site: SubViewport
var readings: Array = []
var armed := false
var initial_tick := -1


static func _bits(x: float) -> int:
	return PackedFloat32Array([x]).to_byte_array().decode_u32(0)


static func _single(x: float) -> float:
	return PackedFloat32Array([x])[0]


static func _prior(w: int) -> float:
	var bytes := PackedByteArray()
	bytes.resize(4)
	bytes.encode_u32(0, w)
	return bytes.decode_float(0)


static func _limit(upper: bool, value: float) -> float:
	# Round the configured bounds inwards. The reported canonical angle is
	# independently checked against the original unrounded limits.
	var near := _single(value)
	if (upper and near > value) or (not upper and near < value):
		return _prior(_bits(near) + (-1 if upper == (near > 0.0) else 1))
	return near


static func _budget(x: float) -> float:
	# Reserve the floor in BOTH the configured impulse and the torque
	# converted back to a per-step impulse by the native binary32 clock.
	for offset in range(4):
		var v := _prior(_bits(x) - offset)
		if v > 0.0 and v <= x and _single(_single(v / DT) * _single(DT)) <= x:
			return v
	return NAN


static func _signed_role(doc: Dictionary) -> bool:
	var early: bool = doc.get("schema_version") == "locolemotion_jolt_lean_input_v1"
	var stride: bool = early or doc.get("schema_version") == "locolemotion_stride_transfer_input_v1"
	if not stride and (doc.get("schema_version") != "locolemotion_signed_feedback_input_v1" or doc.has("continuation")):
		return false
	if doc.get("host") != "godot_jolt":
		return false
	if doc.get("feedback_schema") != "locolemotion_signed_feedback_session_v1" or doc.get("seed") != 1062259:
		return false
	var shape := 0
	match doc.get("descriptor_sha256"):
		"sha256:9777213fe6fea78b07f88015373706fa9469e1020075cd48d2345976ebceb97b":
			shape = 2
			if doc.get("name") != "route_shape_b" or doc.get("morphology_sha256") != "sha256:8be939e379d1a3191968614223d5b072a71eaeba850b63fddb6a22a9877af354":
				return false
		"sha256:210cfd30c624e55dcd6c10726308948393bf736b8d03221e754478b9ce6cbb36":
			shape = 4
			if doc.get("name") != "explorer_seed_6101" or doc.get("morphology_sha256") != "sha256:94a3923da112054ba166ffbc8197ecde4733b8ac0a26c87bcfffc4dc402cb297":
				return false
		_: return false
	var env: Dictionary = doc["envelope"]
	var assignment: Dictionary = doc["assignment"]
	var labels := ["fixed27", "repeat", "baseline", "scheduler", "hold_low", "rise_low", "hold_mid", "rise_mid"]
	var role := int(env["index"])
	var side := int(env["start"])
	if role < 0 or role >= labels.size() or side not in [0, 1] or env["index"] != role or env["start"] != side:
		return false
	var suffix := "%d_1_%d_%d" % [shape, role, side]
	var velocity := 0.0045 if side == 1 else -0.0045
	var prefix := "godot_jolt_metered_" if doc.has("jolt_meter") else "godot_jolt_"
	var external := prefix + suffix
	var pilot := 145
	if stride:
		if role != 7 or doc.get("controller_sha256") != "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd":
			return false
		if not doc.get("continuation") is Dictionary:
			return false
		var spec: Dictionary = doc["continuation"]
		if spec.size() != (5 if early else 4) or spec.get("first_tick") != 181 or spec.get("repetition") not in [0.0, 1.0]:
			return false
		if spec.get("program") not in ["r7", "v187"]:
			return false
		var expected := "lateral_wave" if spec["program"] == "r7" else "discovery_stride_260_420_9"
		pilot = 300 if early else 209
		if spec.get("family") != expected or (doc["decisions"] == pilot and spec["repetition"] != 0):
			return false
		external += "_%s_%d" % [spec["program"], int(spec["repetition"])]
		if early:
			if spec.get("action") not in ["keep", "plant", "brace"]:
				return false
			external += "_" + str(spec["action"])
	var profile := "joint_population_27"
	if role == 2:
		profile = "baseline"
	if role == 3:
		profile = "wave_0"
	return (env["schema_version"] == "locolemotion_signed_envelope_v1" and env["body"] == shape
		and env["condition"] == 1 and env["cell_id"] == "amplitude_" + suffix and doc["cell_id"] == external
		and assignment["cell_id"] == env["cell_id"] and assignment["profile"]["id"] == profile
		and assignment["descriptor"] == doc["descriptor"] and doc["name"] == doc["descriptor"]["morphology_id"]
		and doc["morphology"]["morphology_spec_sha256"] == doc["morphology_sha256"]
		and assignment["motor_effectiveness"].size() == 8 and doc["godot_caps"].size() == 8 and env["motors"].size() == 8
		and doc["arm"] == labels[role] and doc["frequency"] == 120 and doc["input_only_controls"] == 8
		and (doc["decisions"] == 1440 or (shape == 2 and doc["decisions"] == pilot))
		and doc["lateral_velocity_m_s"] == velocity and env["speed"] == velocity and env["initial_z_bits"] == _bits(-velocity)
		and env["original_xml"] == doc["model_xml_sha256"] and not env["release_authority"]
		and not env["training_data_authority"] and not env["physical_acceptance_authority"]
		and not env["measured_impulse"] and not env["gain_equivalence"])


static func _valid(doc: Dictionary, signed_mode: bool = false) -> bool:
	if signed_mode:
		if not _signed_role(doc):
			return false
	else:
		if doc.get("schema_version") != "locolemotion_motion_input_v1" or doc.get("host") != "godot_jolt":
			return false
		if doc.get("lateral_velocity_m_s") != 0.001 or doc["name"] != doc["descriptor"]["morphology_id"]:
			return false
	var m: Dictionary = doc["morphology"]
	var order: Array = m["ordered_actuator_ids"]
	var caps := Adapter.resolve_authorized_maximum_impulse_by_actuator_id(m)
	if not caps["ok"] or order.size() != 8 or doc["frames"].size() != 8:
		return false
	for i in range(8):
		var cap := float(caps["maximum_impulse_by_actuator_id"][order[i]])
		if signed_mode:
			var ratio := 0.75 if i % 4 < 2 else 1.0
			var entry: Dictionary = doc["envelope"]["motors"][i]
			cap *= ratio
			if entry["id"] != order[i] or entry["factor"] != ratio or doc["assignment"]["motor_effectiveness"][i] != ratio:
				return false
			if entry["desired_impulse"] != cap or entry["jolt_impulse"] != doc["godot_caps"][i] or entry["jolt_gain"] != null:
				return false
		if not is_finite(_budget(cap)) or _bits(_budget(cap)) != int(doc["godot_caps"][i]):
			return false
	for tick in range(8):
		var value: Dictionary = doc["frames"][tick]
		if int(value["semantic_step"]) != tick or value["ordered_commands"].size() != 8:
			return false
		if value["host_profile_id"] != "godot_jolt_velocity_only_equivalence_v1" or value["canonical_to_host_velocity_sign"] != -1.0:
			return false
		if value["independent_native_position_feedback_applied"] or value["native_position_stiffness"] != 0.0:
			return false
		if value["physical_acceptance_authority"] or value["physics_state_modified"] or value["world_build_count"] != 0:
			return false
		for i in range(8):
			var row: Dictionary = value["ordered_commands"][i]
			if row["actuator_id"] != order[i] or int(row["valid_through_step"]) < tick:
				return false
			if row["native_target_position_rad"] != null or row["host_clamped"]:
				return false
			var target := float(row["host_target_velocity_rad_s"])
			if not is_finite(target) or target != -float(row["canonical_target_velocity_rad_s"]):
				return false
			if absf(target) > float(row["maximum_host_target_speed_rad_s"]) or absf(target) > 3.5:
				return false
			if _bits(target) != int(doc["target_bits"][tick][i]):
				return false
	return true


static func _tests(doc: Dictionary, signed_mode: bool = false) -> bool:
	if not _valid(doc, signed_mode):
		return false
	for i in range(10):
		var bad := doc.duplicate(true)
		var m: Dictionary = bad["frames"][2]
		var c: Dictionary = m["ordered_commands"][0]
		match i:
			0: m["semantic_step"] = 1
			1: c["valid_through_step"] = 1
			2: c["host_target_velocity_rad_s"] = NAN
			3: c["host_clamped"] = true
			4: m["ordered_commands"].pop_back()
			5: c["actuator_id"] = "unknown"
			6: c["native_target_position_rad"] = 0.0
			7: m["canonical_to_host_velocity_sign"] = 1
			8: bad["godot_caps"][0] = 0
			9: m["physical_acceptance_authority"] = true
		if _valid(bad, signed_mode):
			return false
	return _limit(false, -0.72) >= -0.72 and _limit(true, 1.1) <= 1.1


static func _vec(v: Dictionary) -> Vector3:
	return Vector3(v.x, v.y, v.z)


static func _arr(v: Vector3) -> Array:
	return [v.x, v.y, v.z]


static func _material() -> PhysicsMaterial:
	var result := PhysicsMaterial.new()
	result.friction = 0.95
	result.bounce = 0.0
	return result


func _shape(spec: Dictionary) -> CollisionShape3D:
	var node := CollisionShape3D.new()
	if spec.kind == "box":
		var box := BoxShape3D.new()
		box.size = _vec(spec.size_m)
		node.shape = box
	else:
		var capsule := CapsuleShape3D.new()
		capsule.radius = spec.radius_m
		capsule.height = spec.length_m + 2.0 * spec.radius_m
		node.shape = capsule
	node.shape.margin = 0.002
	return node


func _new_actor() -> RigidBody3D:
	return RigidBody3D.new()


func _place_ground(fixed_body: StaticBody3D) -> void:
	fixed_body.position = Vector3(0.0, -0.05, 0.0)
	fixed_body.add_child(_shape({"kind":"box", "size_m":{"x":20.0,"y":0.1,"z":20.0}}))


func _construct() -> void:
	site = SubViewport.new()
	site.size = Vector2i(1, 1)
	site.own_world_3d = true
	site.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(site)
	var world := Node3D.new()
	site.add_child(world)
	ground = StaticBody3D.new()
	ground.collision_layer = 1
	ground.collision_mask = 2
	ground.physics_material_override = _material()
	_place_ground(ground)
	world.add_child(ground)
	var spec: Dictionary = packet["morphology"]["morphology_spec"]
	var locations := {"torso": Vector3(0, packet["height"], 0)}
	for j in spec.joints:
		locations[j.child_body_id] = locations[j.parent_body_id] + _vec(j.anchor_parent_m) - _vec(j.anchor_child_m)
	for v in spec.bodies:
		var body := _new_actor()
		body.name = v.body_id
		body.mass = v.mass_kg
		body.inertia = _vec(v.inertia_diagonal_kg_m2)
		body.position = locations[v.body_id]
		body.can_sleep = false
		body.continuous_cd = true
		body.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
		body.angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
		body.linear_damp = 0.0
		body.angular_damp = 0.0
		body.contact_monitor = true
		body.max_contacts_reported = 64
		body.collision_layer = 2
		body.collision_mask = 1
		body.physics_material_override = _material()
		body.add_child(_shape(v.collision))
		body.linear_velocity = Vector3(0.0, 0.0, -float(packet["lateral_velocity_m_s"]))
		world.add_child(body)
		bodies[v.body_id] = body
	for i in range(spec.joints.size()):
		var row: Dictionary = spec.joints[i]
		var a: RigidBody3D = bodies[row.parent_body_id]
		var b: RigidBody3D = bodies[row.child_body_id]
		var joint := HingeJoint3D.new()
		joint.name = row.joint_id
		joint.position = a.position + _vec(row.anchor_parent_m)
		joint.basis = Basis(Vector3.DOWN, Vector3.RIGHT, Vector3.BACK)
		joint.set_flag(HingeJoint3D.FLAG_USE_LIMIT, true)
		joint.set_param(HingeJoint3D.PARAM_LIMIT_LOWER, _limit(false, -row.upper_limit_rad))
		joint.set_param(HingeJoint3D.PARAM_LIMIT_UPPER, _limit(true, -row.lower_limit_rad))
		joint.set_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY, 0.0)
		joint.set_param(HingeJoint3D.PARAM_MOTOR_MAX_IMPULSE, _prior(int(packet["godot_caps"][i])))
		joint.set_flag(HingeJoint3D.FLAG_ENABLE_MOTOR, true)
		world.add_child(joint)
		joint.node_a = joint.get_path_to(a)
		joint.node_b = joint.get_path_to(b)
		hinges.append(joint)
	await process_frame
	armed = true


func _snapshot(i: int, dt: float) -> Dictionary:
	var segments: Array = []
	var rates: Array = []
	for key in bodies:
		var node: RigidBody3D = bodies[key]
		var q := node.basis.get_rotation_quaternion()
		segments.append({"id":key, "p":_arr(node.position), "q":[q.x,q.y,q.z,q.w],
			"v":_arr(node.linear_velocity), "w":_arr(node.angular_velocity),
			"ground":ground in node.get_colliding_bodies(), "count":node.get_contact_count()})
	for k in range(8):
		var joint := hinges[k]
		var row: Dictionary = packet["morphology"]["morphology_spec"]["joints"][k]
		var a: RigidBody3D = bodies[row.parent_body_id]
		var b: RigidBody3D = bodies[row.child_body_id]
		var rel := a.basis.inverse() * b.basis
		rates.append({"id":row.joint_id, "angle":atan2(rel.x.y,rel.x.x),
			"rate":(b.angular_velocity - a.angular_velocity).dot(a.basis.z),
			"enabled":joint.get_flag(HingeJoint3D.FLAG_ENABLE_MOTOR),
			"velocity":_bits(joint.get_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY)),
			"cap":_bits(joint.get_param(HingeJoint3D.PARAM_MOTOR_MAX_IMPULSE)),
			"limits":[joint.get_param(HingeJoint3D.PARAM_LIMIT_LOWER),joint.get_param(HingeJoint3D.PARAM_LIMIT_UPPER)]})
	return {"tick":i,"frame":Engine.get_physics_frames(),"delta":dt,"segments":segments,"hinges":rates}


func _initialize() -> void:
	PhysicsServer3D.set_active(false)
	var path := OS.get_environment("LOCO_ROUTE_INPUT")
	if FileAccess.get_sha256(path) != OS.get_environment("LOCO_ROUTE_SHA256"):
		quit(2)
		return
	var parsed := Wire.decode(JSON.parse_string(FileAccess.get_file_as_string(path)))
	if not parsed["ok"] or not parsed["value"] is Dictionary or not Wire.controls():
		quit(9)
		return
	packet = parsed["value"]
	var runtime := Engine.get_version_info()
	for part in ["major", "minor", "patch", "hex", "status", "build", "hash", "string"]:
		identity[part] = runtime[part]
	if identity != {"major":4,"minor":7,"patch":0,"hex":263936,"status":"stable","build":"official","hash":"5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88","string":"4.7-stable (official)"}:
		quit(12)
		return
	if ProjectSettings.get_setting("physics/3d/default_gravity") != 9.8 or ProjectSettings.get_setting("physics/3d/default_gravity_vector") != Vector3.DOWN:
		quit(13)
		return
	if not _valid(packet) or Engine.physics_ticks_per_second != 120 or ProjectSettings.get_setting("physics/3d/physics_engine") != "Jolt Physics":
		quit(3)
		return
	if packet["validate_only"]:
		if not _tests(packet):
			quit(4)
			return
		print("LOCO_ROUTE_CHECK ", Transport.stringify({"body":packet["name"],"controls":13,"worlds":0}))
		quit(0)
		return
	var leaf := OS.get_environment("LOCO_ROUTE_LEAF")
	var claim: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(leaf.get_base_dir().path_join("consumed.json")))
	if not FileAccess.file_exists(leaf.path_join("contained.permit")) or not claim["gate_complete"]:
		quit(5)
		return
	if claim["attempt_id"] != packet["attempt_id"] or claim["source_commit"] != packet["source_commit"] or claim["packets"][packet["cell_id"]] != FileAccess.get_sha256(path):
		quit(6)
		return
	var ticket := leaf.path_join("world-claimed.txt")
	if FileAccess.file_exists(ticket):
		quit(7)
		return
	var log_file := FileAccess.open(ticket, FileAccess.WRITE)
	if log_file == null:
		quit(10)
		return
	log_file.store_string(packet["name"])
	log_file.close()
	if FileAccess.get_file_as_string(ticket) != packet["name"]:
		quit(11)
		return
	_construct()


func _physics_process(delta: float) -> bool:
	if not armed:
		return false
	var tick := readings.size()
	if tick == 0:
		initial_tick = Engine.get_physics_frames()
	if tick + initial_tick != Engine.get_physics_frames() or absf(delta - DT) > 1.0e-10:
		PhysicsServer3D.set_active(false)
		armed = false
		quit(8)
		return false
	readings.append(_snapshot(tick, delta))
	if tick == 8:
		PhysicsServer3D.set_active(false)
		armed = false
		print("LOCO_ROUTE_RESULT ", Transport.stringify({"engine":"godot_jolt","name":packet["name"],
			"cell_id":packet["cell_id"],"version":identity,"gravity":ProjectSettings.get_setting("physics/3d/default_gravity"),
			"native_steps":8,"worlds":1,"samples":readings,
			"contact_stage":"monitor_at_next_physics_callback","backend":PhysicsServer3D.get_class()}))
		site.queue_free()
		quit(0)
		return false
	for i in range(8):
		var row: Dictionary = packet["frames"][tick]["ordered_commands"][i]
		hinges[i].set_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY, row["host_target_velocity_rad_s"])
	if tick == 0:
		PhysicsServer3D.set_active(true)
	return false
