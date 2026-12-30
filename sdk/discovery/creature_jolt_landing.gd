extends "res://sdk/discovery/creature_jolt_effort.gd"
## Prepared-drop route only. Control advances once for each five measured solves.
## The isolated project disables contact reuse. Keep the plane and each moving solid.

const ENABLE := &"space_set_contact_frames_enabled"
const FRAMES := &"space_get_contact_frames"
const SOLVED := &"space_get_solved_contact_telemetry"
const ENERGY := &"space_get_solver_energy_exchange_telemetry"
const HZ := 600
const PERIOD := 1.0 / HZ
const DROP := "locolemotion_jolt_landing_input_v3"
const PROGRAMS := [null, 141, 135, 222, 1072, 1000, 1144]
const PAIR_CACHE := "physics/jolt_physics_3d/simulation/body_pair_contact_cache_enabled"
var cache_at_start := []
var refused_exchange := false
var solves := 0
var samples := []
var population := []
var stamps := {}
var assembly := {}


class LandingBody:
	extends RigidBody3D

	var callbacks := 0
	var last := {}

	func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
		# Jolt dispatches this callback after the solve. Copy the delivered
		# state only. Targets change at the subsequent control boundary.
		callbacks += 1
		var where := state.transform
		var axes := where.basis
		last = {"id":get_instance_id(), "count":callbacks, "dt":state.step,
			"kg":mass, "inverse":state.inverse_mass, "gravity":_vector(state.total_gravity),
			"p":_vector(where.origin), "v":_vector(state.linear_velocity),
			"omega":_vector(state.angular_velocity),
			"columns":[_vector(axes.x), _vector(axes.y), _vector(axes.z)]}

	static func _vector(v: Vector3) -> Array:
		return [v.x, v.y, v.z]


func _new_actor() -> RigidBody3D:
	return LandingBody.new()


func _attach_observers() -> void:
	# Every body was instrumented at creation, prior to tree insertion.
	# Attaching a separate foot script would replace its counter.
	pass


func _hinge_bindings() -> Array:
	# These are the connected scene nodes. The motor telemetry does not
	# expose the backend's local reference transform.
	var out := []
	for joint: HingeJoint3D in hinges:
		var a := joint.get_node_or_null(joint.node_a) as RigidBody3D
		var b := joint.get_node_or_null(joint.node_b) as RigidBody3D
		if a == null or b == null or not joint.get_rid().is_valid():
			return []
		var frame := joint.basis
		out.append({"id":joint.get_instance_id(), "parent":a.get_instance_id(), "child":b.get_instance_id(),
			"pivot":_arr(joint.position), "axes":[_arr(frame.x), _arr(frame.y), _arr(frame.z)],
			"limited":joint.get_flag(HingeJoint3D.FLAG_USE_LIMIT)})
	return out


func _assembly() -> Dictionary:
	var initial := []
	for model in packet["morphology"]["morphology_spec"]["bodies"]:
		var node: RigidBody3D = bodies[model["body_id"]]
		var axes := node.basis
		initial.append({"p":_arr(node.position), "basis":[_arr(axes.x), _arr(axes.y), _arr(axes.z)]})
	return {"nominal":initial, "before":_hinge_bindings()}


func _reset_status(space: RID) -> Dictionary:
	var counts := []
	var active := []
	var axes := []
	for body: LandingBody in population:
		counts.append(body.callbacks)
		axes.append([_arr(body.basis.x), _arr(body.basis.y), _arr(body.basis.z)])
	for joint in hinges:
		active.append(ClassDB.class_call_static(&"JoltPhysicsServer3D", API, joint.get_rid()) != null)
	return {"counts":counts, "motors":active, "basis":axes,
		"cache":[cache_at_start, _cache_state()],
		"assembly":assembly, "after":_hinge_bindings(),
		"solved":ClassDB.class_call_static(&"JoltPhysicsServer3D", SOLVED, space) != null,
		"frames":ClassDB.class_call_static(&"JoltPhysicsServer3D", FRAMES, space) != null,
		"solver":ClassDB.class_call_static(&"JoltPhysicsServer3D", ENERGY, space) != null}


func _solver_flags(space: RID) -> Dictionary:
	var sample: Variant = ClassDB.class_call_static(&"JoltPhysicsServer3D", ENERGY, space)
	if not sample is Dictionary:
		return {}
	var out := {}
	# Keep the solver's own clock and activity flags. Mechanical work
	# attribution lies outside this prepared support comparison.
	for label in ["schema", "profile_id", "telemetry_sequence", "capture_space_step_sequence",
			"read_space_step_sequence", "captured_during_active_step", "snapshot_is_current_space_step",
			"collision_step_count", "ccd_active_body_count", "update_error_bits", "source_measurement",
			"complete"]:
		out[label] = sample.get(label)
	return out


func _signed_mode() -> bool:
	return true


static func _scaled(maximum: float) -> Array:
	for i in range(4):
		var bits := _bits(maximum / 5.0) - i
		var configured := _prior(bits)
		var torque := _single(configured / PERIOD)
		var capacity := _single(torque * _single(PERIOD))
		if capacity > 0.0 and 5.0 * maxf(configured, maxf(capacity, torque * _single(PERIOD))) <= maximum:
			return [bits, _bits(torque), _bits(capacity)]
	return []


func _setup_ok(doc: Dictionary) -> bool:
	if (not _metered(doc) or doc.get("schema_version") != DROP or doc.get("jolt_contacts") != "contact_frames_v7"
			or doc.get("feedback_schema") != "locolemotion_prepared_transfer_session_v1"
			or doc.get("seed") != 1062571 or doc.get("decisions") != 264 or doc.get("frequency") != 120
			or doc.get("solver_hz") != HZ or doc.get("lateral_velocity_m_s") != 0.0
			or doc.get("controller_sha256") != "f88cb47a720802ac95d3f4553bd238f5812a6e9b291b17f5e2717708aa3d5b99"
			or doc.get("physical_acceptance_authority") != false or doc.get("training_data_authority") != false
			or doc.get("release_authority") != false):
		return false
	var spec: Dictionary = doc["assignment"]
	var role: Dictionary = spec["declaration"]
	var pose := int(spec["pose"])
	var slot := int(role["slot"])
	if pose < 4 or pose > 7 or slot < 0 or slot > 13 or not role["role"] in ["route", "main"]:
		return false
	if role["role"] == "route" and (not pose in [4, 7] or slot > 7):
		return false
	var key := "landing_%s_%d_%02d" % [role["role"], pose, slot]
	if (role["cell_id"] != "cpu_" + key or doc["cell_id"] != "godot_jolt_metered_" + key
			or spec["pose"] != role["pose"] or spec["body"] != (19 if pose < 6 else 1)
			or spec["index"] != slot % 7 or spec["repeat"] != (slot >= 7) or spec["code"] != PROGRAMS[slot % 7]):
		return false
	var reset: Dictionary = doc["reset"]
	var q: Array = reset["qpos"]
	var v: Array = reset["qvel"]
	if (q.size() != 15 or v.size() != 14 or reset["qpos_words"].size() != 15
			or reset["qvel_words"].size() != 14 or reset["dt"] != _bits(PERIOD)
			or q[0] != 0.0 or q[1] != 0.0 or q[2] != doc["height"] or q[2] < 0.25 or q[2] > 0.29):
		return false
	for i in range(15):
		if _bits(q[i]) != int(reset["qpos_words"][i]):
			return false
		if i < 14 and (v[i] != 0.0 or _bits(v[i]) != int(reset["qvel_words"][i])):
			return false
		if i >= 7:
			var angle := -0.67 if pose < 6 else 0.67
			if q[i] != (angle if i == (7 if pose < 6 else 13) else 0.0):
				return false
	var tilt := Quaternion(q[4], q[6], -q[5], q[3])
	if absf(tilt.length_squared() - 1.0) > 2e-6:
		return false
	var model: Dictionary = doc["morphology"]
	var order: Array = model["ordered_actuator_ids"]
	var limits := Adapter.resolve_authorized_maximum_impulse_by_actuator_id(model)
	if (not limits["ok"] or order.size() != 8 or doc["godot_caps"].size() != 8 or reset["torque"].size() != 8
			or reset["impulse"].size() != 8 or doc["name"] != doc["descriptor"]["morphology_id"]):
		return false
	for i in range(8):
		var motor: Dictionary = model["morphology_spec"]["actuators"][i]
		var maximum := float(limits["maximum_impulse_by_actuator_id"][order[i]])
		var selected := _scaled(maximum)
		if (motor["maximum_target_speed_rad_s"] != 3.5 or maximum != motor["maximum_impulse_nms"]
				or selected != [int(doc["godot_caps"][i]), int(reset["torque"][i]), int(reset["impulse"][i])]):
			return false
	return true


func _gate_drop() -> bool:
	if not _setup_ok(packet) or not _feedback_tests() or not _replay_checks() or not _meter_checks():
		return false
	# One positive and 31 mutated setup inputs. Count this block and
	# the 28 response and drain cases. Nine floor checks are counted separately.
	for k in range(31):
		var changed := packet.duplicate(true)
		match k:
			0: changed["schema_version"] = ""
			1: changed["jolt_contacts"] = "predicted"
			2: changed["jolt_meter"] = "motor_v1"
			3: changed["host"] = "rapier_parry"
			4: changed["seed"] += 1
			5: changed["controller_sha256"] = ""
			6: changed["feedback_schema"] = ""
			7: changed["frequency"] = 600
			8: changed["solver_hz"] = 120
			9: changed["decisions"] = 1320
			10: changed["height"] += 0.001
			11: changed["lateral_velocity_m_s"] = 0.001
			12: changed["assignment"]["pose"] = 3
			13: changed["assignment"]["body"] = 23
			14: changed["assignment"]["declaration"]["slot"] = 14
			15: changed["assignment"]["code"] = 1001
			16: changed["cell_id"] += "x"
			17: changed["assignment"]["index"] = 8
			18: changed["assignment"]["repeat"] = not changed["assignment"]["repeat"]
			19: changed["reset"]["dt"] = _bits(DT)
			20: changed["reset"]["qpos"][4] = 0.0
			21: changed["reset"]["qpos_words"][0] = 1
			22: changed["reset"]["qvel"][0] = 0.1
			23: changed["reset"]["qvel_words"][13] = 1
			24: changed["godot_caps"][4] += 1
			25: changed["reset"]["torque"][0] -= 1
			26: changed["reset"]["impulse"][7] += 1
			27: changed["physical_acceptance_authority"] = true
			28: changed["training_data_authority"] = true
			29: changed["release_authority"] = true
			30: changed["name"] = ""
		if _setup_ok(changed):
			return false
	return true


func _cache_state() -> Array:
	# The isolated project must supply this before process startup. Read it
	# before creating the viewport and again from the assembled reset.
	return [ProjectSettings.has_setting(PAIR_CACHE), ProjectSettings.get_setting(PAIR_CACHE),
		ProjectSettings.get_setting_with_override(PAIR_CACHE)]


func _cache_off(state: Array) -> bool:
	return (state.size() == 3 and typeof(state[0]) == TYPE_BOOL and state[0]
		and typeof(state[1]) == TYPE_BOOL and not state[1]
		and typeof(state[2]) == TYPE_BOOL and not state[2])


func _drop_stopped(tick: int, step: int, refused: bool) -> bool:
	# Early shutdown may only drain an already stopped exchange. It can
	# never emit a complete result, even if the final exchange was refused.
	return tick >= 0 and tick <= 264 and step == tick * 5 and (refused or tick == 264)


func _cache_and_stop_checks() -> bool:
	if not _cache_off(cache_at_start) or not _cache_off(_cache_state()):
		return false
	for bad in [[], [true,false], [true,false,false,false], [false,false,false],
			[true,true,false], [true,false,true], [true,0,false], [true,false,0],
			[1,false,false], [true,null,false], [true,false,"false"]]:
		if _cache_off(bad):
			return false
	for row in [[264,1320,false,true], [4,20,true,true], [0,0,true,true],
			[264,1320,true,true], [4,20,false,false], [264,1319,false,false],
			[4,21,true,false], [-1,-5,true,false], [265,1325,true,false]]:
		if _drop_stopped(row[0],row[1],row[2]) != row[3]:
			return false
	return true


func _clock_ok() -> bool:
	cache_at_start = _cache_state()
	if not _cache_off(cache_at_start):
		return false
	if Engine.physics_ticks_per_second != 120 or not _setup_ok(packet):
		return false
	for method in [ENABLE, FRAMES, SOLVED, API, ENERGY]:
		if not ClassDB.class_has_method(&"JoltPhysicsServer3D", method):
			return false
	# Stay inactive during the transition. No other world shares this process.
	Engine.physics_ticks_per_second = HZ
	return Engine.physics_ticks_per_second == HZ


func _checks_passed() -> int:
	# 69 inherited, 12 configuration checks and 9 exchange boundaries.
	return 90 if _gate_drop() and _plane_checks() and _cache_and_stop_checks() else 0


func _plane() -> WorldBoundaryShape3D:
	var boundary := WorldBoundaryShape3D.new()
	boundary.plane = Plane(Vector3.UP, 0.0)
	return boundary


func _place_ground(fixed_body: StaticBody3D) -> void:
	var entry := CollisionShape3D.new()
	entry.shape = _plane()
	fixed_body.add_child(entry)


func _plane_words(raw: Shape3D, world_pose: Transform3D, local_pose: Transform3D) -> Array:
	if not raw is WorldBoundaryShape3D:
		return []
	var surface: Plane = raw.plane
	if surface != Plane(Vector3.UP, 0.0) or world_pose != Transform3D.IDENTITY or local_pose != Transform3D.IDENTITY:
		return []
	# Preserve the measured equation, body in world coordinates and
	# shape in body coordinates for both readers, including unused axes.
	var n := surface.normal
	var row := ["plane", _bits(n.x), _bits(n.y), _bits(n.z), _bits(surface.d)]
	for pose: Transform3D in [world_pose, local_pose]:
		for column: Vector3 in [pose.origin, pose.basis.x, pose.basis.y, pose.basis.z]:
			row.append_array([_bits(column.x), _bits(column.y), _bits(column.z)])
	return row


func _plane_checks() -> bool:
	# Resources only. No viewport, body, space, time step or world claim.
	var id := Transform3D.IDENTITY
	var moved := Transform3D(Basis.IDENTITY, Vector3(0, -0.05, 0))
	var turned := Transform3D(Basis(Vector3.UP, 0.2), Vector3.ZERO)
	var raw := _plane()
	var unit := _bits(1.0)
	var identity_words := [0,0,0, unit,0,0, 0,unit,0, 0,0,unit]
	if _plane_words(raw, id, id) != ["plane",0,unit,0,0] + identity_words + identity_words:
		return false
	if not _plane_words(BoxShape3D.new(), id, id).is_empty():
		return false
	for pose: Transform3D in [moved, turned]:
		if not _plane_words(raw, pose, id).is_empty() or not _plane_words(raw, id, pose).is_empty():
			return false
	for wrong: Plane in [Plane(Vector3.DOWN, 0.0), Plane(Vector3.UP, 0.05), Plane(Vector3(0.6, 0.8, 0), 0.0)]:
		raw.plane = wrong
		if not _plane_words(raw, id, id).is_empty():
			return false
	return true


func _shape(spec: Dictionary) -> CollisionShape3D:
	var node := super._shape(spec)
	# This prepared study compares the analytic box corner. A rounded
	# support face is a different geometry at these landing angles.
	if spec.kind == "box":
		node.shape.margin = 0.0
	return node


func _solids() -> Array:
	var shapes := []
	var order := [ground]
	order.append_array(population)
	for i in range(order.size()):
		var body: PhysicsBody3D = order[i]
		var entry: CollisionShape3D = body.get_child(0)
		if entry == null or entry.disabled or body.get_child_count() != 1 or not entry.transform.is_equal_approx(Transform3D.IDENTITY):
			return []
		var raw: Shape3D = entry.shape
		if i == 0:
			var floor_words := _plane_words(raw, body.global_transform, entry.transform)
			if floor_words.is_empty():
				return []
			shapes.append(floor_words)
		elif raw is BoxShape3D:
			shapes.append(["box", _bits(raw.margin), _bits(raw.size.x), _bits(raw.size.y), _bits(raw.size.z)])
		elif raw is CapsuleShape3D:
			shapes.append(["capsule", _bits(raw.margin), _bits(raw.radius), _bits(raw.height)])
		else:
			return []
	return shapes


func _construct() -> void:
	await super._construct()
	armed = false
	assembly = _assembly()
	var q: Array = packet["reset"]["qpos"]
	var spec: Dictionary = packet["morphology"]["morphology_spec"]
	# Set the prepared pose only after connecting all hinges at their
	# nominal origin. Never treat a tucked joint as its own zero angle.
	var torso: RigidBody3D = bodies["torso"]
	var rotation := Basis(Quaternion(q[4], q[6], -q[5], q[3]).normalized())
	torso.transform = Transform3D(rotation, Vector3(q[0], q[2], -q[1]))
	for i in range(8):
		var joint: Dictionary = spec["joints"][i]
		var parent: RigidBody3D = bodies[joint["parent_body_id"]]
		var child: RigidBody3D = bodies[joint["child_body_id"]]
		var local := Basis(Vector3.BACK, float(q[7 + i]))
		var axes := parent.basis * local
		var pivot := parent.transform * _vec(joint["anchor_parent_m"])
		child.transform = Transform3D(axes, pivot - axes * _vec(joint["anchor_child_m"]))
	for model in spec["bodies"]:
		var node: RigidBody3D = bodies[model["body_id"]]
		population.append(node)
		stamps[model["body_id"]] = node.get_instance_id()
	stamps["floor"] = ground.get_instance_id()
	if ClassDB.class_call_static(&"JoltPhysicsServer3D", ENABLE, torso.get_world_3d().space, true) != true:
		quit(21)
		return
	await process_frame
	armed = true


static func _contact_value(field: Variant) -> Variant:
	if field is Vector3:
		return _arr(field)
	if field is Transform3D:
		return [_arr(field.origin), _arr(field.basis.x), _arr(field.basis.y), _arr(field.basis.z)]
	if field is int or field is bool or field is String:
		return field
	return null


func _contacts(space: RID) -> Dictionary:
	var raw: Variant = ClassDB.class_call_static(&"JoltPhysicsServer3D", FRAMES, space)
	var audit: Variant = ClassDB.class_call_static(&"JoltPhysicsServer3D", SOLVED, space)
	if not raw is Dictionary or not audit is Dictionary:
		return {}
	var frames: Dictionary = raw.duplicate(true)
	for item in frames["points"]:
		for key in item.keys():
			item[key] = _contact_value(item[key])
	return {"frames":frames, "audit":audit}


func _capture(index: int, delta: float) -> Dictionary:
	var parts := []
	var angles := []
	var motors := []
	for part in population:
		var body: RigidBody3D = part
		var r := body.basis.get_rotation_quaternion()
		parts.append({"p":_arr(body.position), "xyzw":[r.x,r.y,r.z,r.w],
			"v":_arr(body.linear_velocity), "omega":_arr(body.angular_velocity)})
	for k in range(8):
		var joint := hinges[k]
		var row: Dictionary = packet["morphology"]["morphology_spec"]["joints"][k]
		var a: RigidBody3D = bodies[row["parent_body_id"]]
		var b: RigidBody3D = bodies[row["child_body_id"]]
		var rel := a.basis.inverse() * b.basis
		var gap := (a.transform * _vec(row["anchor_parent_m"])).distance_to(b.transform * _vec(row["anchor_child_m"]))
		angles.append([atan2(rel.x.y, rel.x.x), (b.angular_velocity - a.angular_velocity).dot(a.basis.z), gap])
		var motor := {"id":row["joint_id"], "enabled":joint.get_flag(HingeJoint3D.FLAG_ENABLE_MOTOR),
			"velocity":_bits(joint.get_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY)),
			"cap":_bits(joint.get_param(HingeJoint3D.PARAM_MOTOR_MAX_IMPULSE)),
			"limits":[joint.get_param(HingeJoint3D.PARAM_LIMIT_LOWER),joint.get_param(HingeJoint3D.PARAM_LIMIT_UPPER)]}
		if index > 0:
			var sample: Variant = ClassDB.class_call_static(&"JoltPhysicsServer3D", API, joint.get_rid())
			motor["solver"] = {"ordinal":k, "joint_id":row["joint_id"], "telemetry":_tagged(sample), "words":_words(sample)}
		motors.append(motor)
	var data := {"step":index, "space":ground.get_world_3d().space.get_id(),
		"frame":Engine.get_physics_frames(), "delta":delta, "bodies":parts,
		"joints":angles, "motors":motors, "consumed":consumed_reply_sha256}
	if index == 0:
		data["population"] = stamps
		data["solids"] = _solids()
		data["reset"] = _reset_status(ground.get_world_3d().space)
	else:
		var space := ground.get_world_3d().space
		var direct := []
		for node: LandingBody in population:
			direct.append(node.last)
		data["direct"] = direct
		data["solver"] = _solver_flags(space)
		data["contacts"] = _contacts(space)
	return data


func _at_terminal(delta: float) -> bool:
	return (not armed and _drop_stopped(tick_index, solves, refused_exchange) and samples.is_empty()
		and shutdown_frame == initial_tick + solves and absf(delta - PERIOD) <= 1.0e-10)


func _report_terminal() -> void:
	if refused_exchange:
		site.queue_free()
		quit(19)
		return
	print("LOCO_ROUTE_RESULT ", Transport.stringify({"engine":"godot_jolt","name":packet["name"],
		"cell_id":packet["cell_id"], "version":identity,"gravity":ProjectSettings.get_setting("physics/3d/default_gravity"),
		"native_steps":solves,"worlds":1,"commands":tick_index,"contact_stage":"contact_detection_before_integration",
		"backend":PhysicsServer3D.get_class()}))
	site.queue_free()
	quit(0)


func _physics_process(delta: float) -> bool:
	if shutdown_frame >= 0:
		if not _finish_drain(delta):
			_refuse_shutdown()
		return false
	if not armed:
		return false
	if solves == 0:
		initial_tick = Engine.get_physics_frames()
	if (solves + initial_tick != Engine.get_physics_frames() or absf(delta - PERIOD) > 1e-10
			or Engine.physics_ticks_per_second != HZ or solves > 1320):
		PhysicsServer3D.set_active(false)
		armed = false
		quit(18)
		return false
	samples.append(_capture(solves, delta))
	if solves % 5 == 0:
		var answer := _exchange({"tick":tick_index, "samples":samples})
		samples.clear()
		refused_exchange = answer.is_empty()
		if refused_exchange or tick_index == int(packet["decisions"]):
			# Stop solving before draining. A refused exchange has no next command.
			PhysicsServer3D.set_active(false)
			armed = false
			population.clear()
			if not _begin_drain():
				_refuse_shutdown()
			return false
		for i in range(8):
			hinges[i].set_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY, answer["targets"][i])
		if tick_index == 0:
			PhysicsServer3D.set_active(true)
		tick_index += 1
	solves += 1
	return false
