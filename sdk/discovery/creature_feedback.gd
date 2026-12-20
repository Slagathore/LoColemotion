extends "res://sdk/discovery/creature_command_route.gd"
## Use the frozen constructor and native hinge budget. The eight archived
## mappings are setup checks only. Every live command has a fresh signed reply.

const Foot := preload("res://sdk/discovery/creature_feedback_foot.gd")
var observations := Adapter.new()
var exchange := ""
var tick_index := 0


func _setup_ok(doc: Dictionary) -> bool:
	return (doc["feedback_schema"] == "locolemotion_feedback_session_v2"
		and (doc["decisions"] == 33 or doc["decisions"] == 1440) and doc["arm"] in ["baseline", "joint_population_27"]
		and doc["frequency"] == 120 and doc["input_only_controls"] == 8)


func _reply_ok(answer: Dictionary, index: int, fingerprint: String) -> bool:
	if (answer.get("tick") != index or answer.get("cell_id") != packet["cell_id"]
			or answer.get("attempt") != packet["attempt_id"] or answer.get("sha256") != fingerprint
			or answer.get("engine") != "godot_jolt" or not answer.get("targets") is Array
			or answer["targets"].size() != 8 or not answer.get("canonical") is Array
			or answer["canonical"].size() != 8 or not answer.get("words") is Array
			or answer["words"].size() != 8):
		return false
	if not answer.get("limits") is Dictionary:
		return false
	var live: Dictionary = answer["limits"]
	if (live.size() != 4 or live.get("step") != index
			or live.get("ids") != packet["morphology"]["ordered_actuator_ids"]
			or not live.get("resolved") is Array or live["resolved"].size() != 8
			or not live.get("mapped") is Array or live["mapped"].size() != 8):
		return false
	for i in range(8):
		if not live["mapped"][i] is float or not live["resolved"][i] is float:
			return false
		if not answer["targets"][i] is float or not answer["canonical"][i] is float:
			return false
		var target: float = answer["targets"][i]
		var cap: float = live["mapped"][i]
		var maximum: float = packet["morphology"]["morphology_spec"]["actuators"][i]["maximum_target_speed_rad_s"]
		if not is_finite(cap) or cap <= 0.0 or cap != live["resolved"][i] or cap > maximum or maximum > 3.5:
			return false
		if (not is_finite(target) or absf(target) > cap or absf(target) > 3.5
				or _bits(target) != answer["words"][i] or Wire.word(-target) != Wire.word(answer["canonical"][i])):
			return false
	return true


func _feedback_tests() -> bool:
	var ok := {"tick":2, "cell_id":packet["cell_id"], "attempt":packet["attempt_id"],
		"engine":"godot_jolt", "sha256":"x", "canonical":[], "targets":[], "words":[],
		"limits":{"step":2, "ids":packet["morphology"]["ordered_actuator_ids"], "mapped":[], "resolved":[]}}
	for i in range(8):
		# Construct the two zero words explicitly. Equal literals can share a constant.
		ok["targets"].append(_prior(2147483648) if i == 0 else 0.1)
		ok["words"].append(_bits(ok["targets"][i]))
		ok["limits"]["mapped"].append(3.5)
		ok["limits"]["resolved"].append(3.5)
		ok["canonical"].append(-float(ok["targets"][i]))
	if not _setup_ok(packet) or not _reply_ok(ok, 2, "x"):
		return false
	for k in range(8):
		var bad := ok.duplicate(true)
		match k:
			0: bad["tick"] += 1
			1: bad["attempt"] = ""
			2: bad["targets"][0] = _prior(0)
			3: bad["targets"][3] = 9.0
			4: bad["cell_id"] = "other"
			5: bad["canonical"].pop_back()
			6: bad["sha256"] = "other"
			7: bad["words"][1] = 0
		if _reply_ok(bad, 2, "x"):
			return false
	var high := ok.duplicate(true)
	high["targets"][5] = -3.5
	high["canonical"][5] = 3.5
	high["words"][5] = _bits(-3.5)
	if not _reply_ok(high, 2, "x"):
		return false
	for idx in range(6):
		var changed := high.duplicate(true)
		var env: Dictionary = changed["limits"]
		match idx:
			0: env["step"] = 0
			1: env["ids"][0] = "wrong"
			2: env["mapped"] = []
			3, 4:
				env["resolved"][5] = 3.0 if idx == 3 else 4.0
				env["mapped"][5] = env["resolved"][5]
			5: env["resolved"][5] = 3.0
		if _reply_ok(changed, 2, "x"):
			return false
	return true


func _construct() -> void:
	await super._construct()
	ground.set_meta("feedback_floor", true)
	for contact in packet["morphology"]["morphology_spec"]["contact_sites"]:
		var foot: RigidBody3D = bodies[contact["body_id"]]
		foot.set_script(Foot)


func _capture(index: int, delta: float) -> Dictionary:
	var data := _snapshot(index, delta)
	var result := []
	var by_id := {}
	for record in packet["morphology"]["morphology_spec"]["contact_sites"]:
		by_id[record["contact_site_id"]] = record
	for key in packet["morphology"]["ordered_contact_site_ids"]:
		var foot: RigidBody3D = bodies[by_id[key]["body_id"]]
		if not foot.get("complete"):
			return {}
		var limb := {"foot":foot, "contact_shape_id":"foot"}
		var hit := observations._stability_contact_state(key, limb, ground)
		var controller := Adapter._walking_contact_observation(key, limb, ground)
		if (not hit["ok"] or hit["contact"]["presence"] != controller["presence"]
				or hit["contact"]["bears_support"] != controller["bears_support"]):
			return {}
		var raw := []
		for c in foot.get("latest_semantic_contact_samples"):
			raw.append({"p":_arr(c["local_position_world_m"]), "n":_arr(c["local_normal_world_unit"]),
				"v":_arr(c["relative_velocity_world_m_s"]), "local":c["local_shape_index"], "floor":c["collider_shape_index"]})
		result.append({"samples":raw, "contact":hit["contact"], "controller":controller,
			"callback_count":foot.get("semantic_contact_callback_count")})
	data["feedback"] = result
	return data


func _exchange(snapshot: Dictionary) -> Dictionary:
	if snapshot.is_empty():
		return {}
	var file := exchange.path_join("ask_%04d.json" % tick_index)
	if FileAccess.file_exists(file) or FileAccess.file_exists(file + ".writing"):
		return {}
	var output := FileAccess.open(file + ".writing", FileAccess.WRITE)
	if output == null:
		return {}
	var item := {"attempt":packet["attempt_id"], "cell_id":packet["cell_id"], "snapshot":snapshot}
	output.store_string(Transport.stringify(item))
	output.close()
	if DirAccess.rename_absolute(file + ".writing", file) != OK:
		return {}
	if tick_index == int(packet["decisions"]):
		return {"finished":true}
	var response := exchange.path_join("reply_%04d.json" % tick_index)
	var stop := Time.get_ticks_msec() + 30000
	while not FileAccess.file_exists(response):
		if Time.get_ticks_msec() > stop or FileAccess.file_exists(exchange.path_join("abort.txt")):
			return {}
		OS.delay_usec(500)
	var parsed := Wire.decode(JSON.parse_string(FileAccess.get_file_as_string(response)))
	if not parsed["ok"] or not parsed["value"] is Dictionary:
		return {}
	if not _reply_ok(parsed["value"], tick_index, FileAccess.get_sha256(file)):
		return {}
	return parsed["value"]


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
	if not _valid(packet) or not _setup_ok(packet) or Engine.physics_ticks_per_second != 120 or ProjectSettings.get_setting("physics/3d/physics_engine") != "Jolt Physics":
		quit(3)
		return
	if packet["validate_only"]:
		if not _tests(packet) or not _feedback_tests():
			quit(4)
			return
		print("LOCO_ROUTE_CHECK ", Transport.stringify({"body":packet["name"],"controls":29,"worlds":0}))
		quit(0)
		return
	var leaf := OS.get_environment("LOCO_ROUTE_LEAF")
	exchange = leaf
	var claim: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(leaf.get_base_dir().path_join("consumed.json")))
	if FileAccess.get_sha256(leaf.get_base_dir().path_join("consumed.json")) != OS.get_environment("LOCO_FEEDBACK_CLAIM") or not FileAccess.file_exists(leaf.path_join("contained.permit")) or not claim["gate_complete"]:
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
	if tick_index == 0:
		initial_tick = Engine.get_physics_frames()
	if tick_index + initial_tick != Engine.get_physics_frames() or absf(delta - DT) > 1.0e-10:
		PhysicsServer3D.set_active(false)
		armed = false
		quit(18)
		return false
	var answer := _exchange(_capture(tick_index, delta))
	if answer.is_empty():
		PhysicsServer3D.set_active(false)
		armed = false
		printerr("Feedback observation or acknowledgement refused at ", tick_index)
		quit(19)
		return false
	if tick_index == int(packet["decisions"]):
		PhysicsServer3D.set_active(false)
		armed = false
		print("LOCO_ROUTE_RESULT ", Transport.stringify({"engine":"godot_jolt","name":packet["name"],
			"cell_id":packet["cell_id"],"version":identity,"gravity":ProjectSettings.get_setting("physics/3d/default_gravity"),
			"native_steps":tick_index,"worlds":1,
			"contact_stage":"monitor_at_next_physics_callback","backend":PhysicsServer3D.get_class()}))
		site.queue_free()
		quit(0)
		return false
	for i in range(8):
		hinges[i].set_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY, answer["targets"][i])
	if tick_index == 0:
		PhysicsServer3D.set_active(true)
	tick_index += 1
	return false
