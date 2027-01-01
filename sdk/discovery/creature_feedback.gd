extends "res://sdk/discovery/creature_command_route.gd"
## Use the frozen constructor and native hinge budget. The eight archived
## mappings are setup checks only. Every live command has a fresh signed reply.

const Foot := preload("res://sdk/discovery/creature_feedback_foot.gd")
var observations := Adapter.new()
var exchange := ""
var tick_index := 0


var consumed_reply_sha256 := ""


func _open_reply(path: String, _index: int) -> Dictionary:
	var handle := FileAccess.open(path, FileAccess.READ)
	if handle == null:
		var reason := FileAccess.get_open_error()
		if reason == ERR_FILE_NO_PERMISSION:
			return {"retry":"file_no_permission"}
		if reason == ERR_FILE_ALREADY_IN_USE:
			return {"retry":"file_in_use"}
		if reason == ERR_FILE_CANT_OPEN or reason == ERR_CANT_OPEN:
			return {"retry":"open_refused"}
		return {"refused":int(reason)}
	var size := handle.get_length()
	if size <= 0 or size > 1048576:
		handle.close()
		return {}
	var data := handle.get_buffer(size)
	var clean := (data.size() == size and handle.get_length() == size and handle.get_error() == OK)
	handle.close()
	if not clean:
		return {}
	var text := data.get_string_from_utf8()
	if text.to_utf8_buffer() != data:
		return {}
	return {"text":text}


func _reply_frame(path: String, deadline: int, opener: Callable) -> Dictionary:
	var faults := []
	var start := FileAccess.get_modified_time(path)
	for attempt in range(7):
		if Time.get_ticks_msec() >= deadline or not FileAccess.file_exists(path):
			return {}
		if FileAccess.file_exists(path.get_base_dir().path_join("abort.txt")):
			return {}
		var frame: Dictionary = opener.call(path, attempt)
		if frame.has("retry"):
			print("LOCO_REPLY_OPEN ", attempt, " ", frame["retry"])
			faults.append({"attempt":attempt, "open_error":frame["retry"]})
			var delay := 1 << attempt
			if attempt == 6 or Time.get_ticks_msec() + delay >= deadline:
				return {}
			OS.delay_msec(delay)
			continue
		if not frame.has("text") or Time.get_ticks_msec() >= deadline:
			return {}
		if FileAccess.get_modified_time(path) != start or not FileAccess.file_exists(path):
			return {}
		# Parse exactly one complete, successfully opened frame. A bad payload
		# is a refusal, even if an otherwise valid file appears later.
		var parser := JSON.new()
		var raw: String = frame["text"]
		if parser.parse(raw) != OK:
			return {}
		var answer := Wire.decode(parser.data)
		if not answer["ok"] or not answer["value"] is Dictionary:
			return {}
		return {"digest":raw.sha256_text(), "message":answer["value"], "failures":faults}
	return {}


func _write_faults(response: String, failures: Array) -> bool:
	if failures.is_empty():
		return true
	var path := response.get_basename() + ".access.json"
	if FileAccess.file_exists(path):
		return false
	var stream := FileAccess.open(path, FileAccess.WRITE)
	if stream == null:
		return false
	var line := JSON.stringify({"file":response.get_file(), "failures":failures}) + "\n"
	stream.store_string(line)
	stream.flush()
	var complete := stream.get_error() == OK and stream.get_length() == line.to_utf8_buffer().size()
	stream.close()
	return complete


func _replay_checks() -> bool:
	# Zero-world read of the archived reply, including an injected sharing
	# refusal through the same bounded open path. No archived file is changed.
	var path := OS.get_environment("LOCO_REPLY_FIXTURE")
	var expected := "0f2e3e7affae420e672b8ee5bf045c6ddda9e88768fc90b0f8b768956818c185"
	var request := "437adc38708c0f30694df71dd6a364fc88dcc211279c2468b63d449fc2f1505d"
	if path.is_empty() or FileAccess.get_sha256(path) != expected:
		return false
	var deadline := Time.get_ticks_msec() + 30000
	var stored := _reply_frame(path, deadline, _open_reply)
	if stored.get("digest") != expected or not stored["failures"].is_empty():
		return false
	var recorded: Dictionary = stored["message"]
	if recorded.get("attempt") != "sdk2-feedback-walk-v2" or recorded.get("cell_id") != "godot_jolt_0_baseline":
		return false
	if recorded.get("sha256") != request or recorded.get("tick") != 692 or recorded.get("engine") != "godot_jolt":
		return false
	# Verify the exact legacy packet separately from the active request.
	if _reply_ok(recorded, 692, request):
		return false
	var mapped := recorded.duplicate(true)
	mapped["attempt"] = packet["attempt_id"]
	mapped["cell_id"] = packet["cell_id"]
	if not _reply_ok(mapped, 692, request):
		return false
	var transient := func(file: String, attempt: int) -> Dictionary:
		if attempt == 0:
			return {"retry":"file_in_use"}
		return _open_reply(file, attempt)
	var retried := _reply_frame(path, deadline, transient)
	if retried.get("digest") != expected or retried["failures"] != [{"attempt":0, "open_error":"file_in_use"}]:
		return false
	var persistent := func(_file: String, _attempt: int) -> Dictionary:
		return {"retry":"file_no_permission"}
	if not _reply_frame(path, deadline, persistent).is_empty():
		return false
	if not _reply_frame(path, Time.get_ticks_msec() - 1, _open_reply).is_empty():
		return false
	var counts := [0]
	var malformed := func(file: String, attempt: int) -> Dictionary:
		counts[0] += 1
		if attempt == 0:
			return {"text":"{"}
		return _open_reply(file, attempt)
	if not _reply_frame(path, deadline, malformed).is_empty() or counts[0] != 1:
		return false
	var fatal := func(_file: String, _attempt: int) -> Dictionary:
		return {"refused":ERR_FILE_NOT_FOUND}
	return _reply_frame(path, deadline, fatal).is_empty() and FileAccess.get_sha256(path) == expected


func _signed_mode() -> bool:
	return false


func _gated_input() -> bool:
	if not _tests(packet, _signed_mode()):
		return false
	if not _signed_mode():
		return true
	if _valid(packet) or not _valid(packet, true):
		return false
	for i in range(16):
		var bad := packet.duplicate(true)
		match i:
			0: bad["lateral_velocity_m_s"] = 0.001
			1: bad["envelope"]["speed"] *= -1.0
			2: bad["envelope"]["initial_z_bits"] = 0
			3: bad["envelope"]["index"] = 8
			4: bad["arm"] = "missing"
			5: bad["decisions"] = 33
			6: bad["assignment"]["motor_effectiveness"][0] = 1.0
			7: bad["envelope"]["motors"][1]["desired_impulse"] = 0.1
			8: bad["envelope"]["motors"][2]["jolt_impulse"] = 0
			9: bad["envelope"]["motors"][3]["jolt_gain"] = 10.0
			10: bad["envelope"]["motors"][4]["factor"] = 1.0
			11: bad["envelope"]["motors"][5]["id"] = "missing"
			12: bad["envelope"]["training_data_authority"] = true
			13: bad["cell_id"] = "unrelated"
			14: bad["seed"] = 0
			_: bad["descriptor_sha256"] = "other"
		if _valid(bad, true):
			return false
	if packet["schema_version"] in ["locolemotion_stride_transfer_input_v1", "locolemotion_jolt_lean_input_v1"]:
		for j in range(8):
			var changed := packet.duplicate(true)
			match j:
				0: changed["continuation"]["program"] = "v109"
				1: changed["continuation"]["first_tick"] = 180
				2: changed["continuation"]["family"] = "other"
				3: changed["continuation"]["repetition"] = 2.0
				4: changed["continuation"]["extra"] = false
				5: changed["controller_sha256"] = "other"
				6: changed["decisions"] = 145
				_: changed["schema_version"] = "locolemotion_signed_feedback_input_v1"
			if _valid(changed, true):
				return false
	if packet["schema_version"] == "locolemotion_jolt_lean_input_v1":
		for probe in range(6):
			var frozen := packet.duplicate(true)
			match probe:
				0: frozen["continuation"].erase("action")
				1: frozen["continuation"]["action"] = "v187"
				2: frozen["continuation"]["action"] = "plant" if packet["continuation"]["action"] == "keep" else "keep"
				3: frozen["decisions"] = 209
				4: frozen["cell_id"] = str(packet["cell_id"]) + "_other"
				_: frozen["schema_version"] = "locolemotion_stride_transfer_input_v1"
			if _valid(frozen, true):
				return false
	return true


func _setup_ok(doc: Dictionary) -> bool:
	if _signed_mode():
		return _signed_role(doc)
	return (doc["feedback_schema"] == "locolemotion_feedback_session_v3"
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


# The walking adapter emits one ID per sample. Stability emits one per
# shape pair. Retain both forms and verify every sample before projection.
func _point_projection(body: String, raw: Array, point_ids: Array, shape_ids: Array,
		callback: Variant, index: int) -> Dictionary:
	if (body.is_empty() or typeof(callback) != TYPE_INT or callback != index or index < 0
			or raw.size() >= 64 or point_ids.size() != raw.size()):
		return {}
	var expected := body + "_local_shape_0_floor_shape_0"
	var canonical: Array[String] = []
	for i in range(raw.size()):
		var sample: Dictionary = raw[i]
		if (typeof(sample.get("local")) != TYPE_INT or typeof(sample.get("floor")) != TYPE_INT
				or sample["local"] != 0 or sample["floor"] != 0 or point_ids[i] != expected):
			return {}
		if i == 0:
			canonical.append(expected)
	if canonical != shape_ids:
		return {}
	return {"point_ids":point_ids.duplicate(), "canonical":canonical}


func _point_checks() -> bool:
	var body := "rear_right_distal"
	var word := body + "_local_shape_0_floor_shape_0"
	for count in [0, 1, 2, 63]:
		var raw := []
		var points := []
		var ids := [] if count == 0 else [word]
		for i in range(count):
			raw.append({"local":0, "floor":0})
			points.append(word)
		var projected := _point_projection(body, raw, points, ids, 3, 3)
		if projected.is_empty() or projected["point_ids"] != points or projected["canonical"] != ids:
			return false
	for fault in range(12):
		var raw := [{"local":0,"floor":0},{"local":0,"floor":0}]
		var points := [word,word]
		var ids := [word]
		var stamp: Variant = 3
		match fault:
			0: raw[1]["local"] = 1
			1: raw[0]["floor"] = 1
			2: raw[1]["local"] = 0.0
			3: raw[0].erase("floor")
			4: points[0] = "different"
			5: points.pop_back()
			6: ids.append(word)
			7: ids.clear()
			8: ids[0] = "different"
			9: stamp = 2
			10: stamp = 3.0
			11:
				for i in range(62):
					raw.append({"local":0, "floor":0})
					points.append(word)
		if not _point_projection(body, raw, points, ids, stamp, 3).is_empty():
			return false
	return true


# Signed roles only. The last observation already covers the last body step.
# Keep the original space until two further intervals have elapsed empty.
const WAIT_FOR_REMOVAL := 0
const ENABLE_EMPTY := 1
const KEEP_EMPTY := 2
const DRAIN_DONE := 3
var shutdown_nodes: Array[int] = []
var shutdown_frame := -1
var last_callback := -1
var empty_frame := -1
var viewport_id := -1


func _drain_state(start: int, previous: int, frame: int, empty: int, gone: bool,
		same_site: bool, same_tick: bool) -> int:
	if not same_site or not same_tick or frame != previous + 1 or previous < start:
		return -1
	if empty == -1:
		if frame - start > 8 or (frame - start == 8 and not gone):
			return -1
		return ENABLE_EMPTY if gone else WAIT_FOR_REMOVAL
	if not gone or empty <= start or empty - start > 8:
		return -1
	match frame - empty:
		1: return KEEP_EMPTY
		2: return DRAIN_DONE
	return -1


func _drain_checks() -> bool:
	# No nodes, server changes or callbacks during validation.
	var cases := [
		[10,10,11,-1,false,true,true,WAIT_FOR_REMOVAL],
		[10,17,18,-1,true,true,true,ENABLE_EMPTY],
		[10,11,12,11,true,true,true,KEEP_EMPTY],
		[10,12,13,11,true,true,true,DRAIN_DONE],
		[10,10,12,-1,true,true,true,-1],
		[10,18,19,-1,true,true,true,-1],
		[10,10,11,-1,true,false,true,-1],
		[10,11,12,11,false,true,true,-1],
		[10,12,13,11,true,true,false,-1],
		[10,13,14,11,true,true,true,-1],
		[10,10,11,10,true,true,true,-1],
		[10,19,20,19,true,true,true,-1]]
	for row in cases:
		if _drain_state(row[0],row[1],row[2],row[3],row[4],row[5],row[6]) != row[7]:
			return false
	return true


func _remember_subtree(node: Node) -> void:
	shutdown_nodes.append(node.get_instance_id())
	for child in node.get_children(true):
		_remember_subtree(child)


func _begin_drain() -> bool:
	if not site.own_world_3d or site.get_child_count(true) != 1:
		return false
	viewport_id = site.get_instance_id()
	var world := site.get_child(0, true)
	_remember_subtree(world)
	# World root, ground and its shape, nine bodies with shapes, eight hinges.
	if shutdown_nodes.size() != 29 or bodies.size() != 9 or hinges.size() != 8:
		return false
	if not ground.get_instance_id() in shutdown_nodes:
		return false
	for body in bodies.values():
		if not body.get_instance_id() in shutdown_nodes:
			return false
	for hinge in hinges:
		if not hinge.get_instance_id() in shutdown_nodes:
			return false
	shutdown_frame = Engine.get_physics_frames()
	last_callback = shutdown_frame
	world.queue_free()
	bodies.clear()
	hinges.clear()
	ground = null
	return true


func _at_terminal(delta: float) -> bool:
	return not armed and tick_index == int(packet["decisions"]) \
		and shutdown_frame == initial_tick + tick_index and absf(delta - DT) <= 1.0e-10


func _finish_drain(delta: float) -> bool:
	var frame := Engine.get_physics_frames()
	var same := is_instance_valid(site) and site.get_instance_id() == viewport_id \
		and site.own_world_3d and site.is_inside_tree() and not site.is_queued_for_deletion()
	var gone := same and site.get_child_count(true) == 0
	for id in shutdown_nodes:
		if is_instance_id_valid(id):
			gone = false
	var stopped := _at_terminal(delta)
	var state := _drain_state(shutdown_frame, last_callback, frame, empty_frame, gone, same, stopped)
	last_callback = frame
	match state:
		WAIT_FOR_REMOVAL, KEEP_EMPTY:
			return true
		ENABLE_EMPTY:
			empty_frame = frame
			PhysicsServer3D.set_active(true)
			return true
		DRAIN_DONE:
			PhysicsServer3D.set_active(false)
			print("LOCO_ROUTE_SHUTDOWN ", Transport.stringify({"cell":packet["cell_id"],
				"tick":tick_index,"initial":initial_tick,"terminal":shutdown_frame,
				"empty":empty_frame,"finish":frame,"nodes":shutdown_nodes.size(),"remaining":0}))
			shutdown_frame = -1
			_report_terminal()
			return true
	return false


func _refuse_shutdown() -> void:
	PhysicsServer3D.set_active(false)
	shutdown_frame = -1
	printerr("Signed Jolt shutdown refused at ", tick_index)
	quit(20)


func _report_terminal() -> void:
	print("LOCO_ROUTE_RESULT ", Transport.stringify({"engine":"godot_jolt","name":packet["name"],
		"cell_id":packet["cell_id"],"version":identity,"gravity":ProjectSettings.get_setting("physics/3d/default_gravity"),
		"native_steps":tick_index,"worlds":1,
		"contact_stage":"monitor_at_next_physics_callback","backend":PhysicsServer3D.get_class()}))
	site.queue_free()
	quit(0)


func _feedback_tests() -> bool:
	if _signed_mode() and not _drain_checks():
		return false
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
	_attach_observers()


func _attach_observers() -> void:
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
		var projected := _point_projection(by_id[key]["body_id"], raw,
				controller["provenance"]["engine_contact_ids"], hit["contact"]["engine_contact_ids"],
				foot.get("semantic_contact_callback_count"), index)
		if projected.is_empty():
			return {}
		controller["provenance"]["engine_contact_ids"] = projected["canonical"]
		result.append({"samples":raw, "point_ids":projected["point_ids"],
			"contact":hit["contact"], "controller":controller,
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
	snapshot["consumed_reply_sha256"] = consumed_reply_sha256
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
	var frame := _reply_frame(response, stop, _open_reply)
	if frame.is_empty() or not _write_faults(response, frame["failures"]):
		return {}
	if not _reply_ok(frame["message"], tick_index, FileAccess.get_sha256(file)):
		return {}
	if Time.get_ticks_msec() >= stop or FileAccess.file_exists(exchange.path_join("abort.txt")):
		return {}
	consumed_reply_sha256 = frame["digest"]
	return frame["message"]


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
	if not _valid(packet, _signed_mode()) or not _setup_ok(packet) or Engine.physics_ticks_per_second != 120 or ProjectSettings.get_setting("physics/3d/physics_engine") != "Jolt Physics":
		quit(3)
		return
	if packet["validate_only"]:
		if not _gated_input() or not _feedback_tests() or not _replay_checks() or not _point_checks():
			quit(4)
			return
		print("LOCO_ROUTE_CHECK ", Transport.stringify({"body":packet["name"],"controls":(99 if packet["schema_version"] == "locolemotion_jolt_lean_input_v1" else 93 if packet["schema_version"] == "locolemotion_stride_transfer_input_v1" else (85 if _signed_mode() else 55)),"worlds":0}))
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
	if shutdown_frame >= 0:
		if not _finish_drain(delta):
			_refuse_shutdown()
		return false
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
		if _signed_mode():
			if not _begin_drain():
				_refuse_shutdown()
		else:
			_report_terminal()
		return false
	for i in range(8):
		hinges[i].set_param(HingeJoint3D.PARAM_MOTOR_TARGET_VELOCITY, answer["targets"][i])
	if tick_index == 0:
		PhysicsServer3D.set_active(true)
	tick_index += 1
	return false
