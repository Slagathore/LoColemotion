extends "res://sdk/discovery/creature_feedback.gd"
## Separate entry point for the optimized engine. The stock script is unchanged.
## Keep the callback, exchange, reply parser, command assignment and terminal path.

const FLOAT_FIELDS := ["solver_step_s", "target_angular_velocity_rad_s", "min_torque_limit_nm",
	"max_torque_limit_nm", "signed_motor_impulse_nms", "positive_motor_work_j",
	"absorbed_motor_work_j", "net_motor_work_j"]
const API := &"hinge_joint_get_motor_telemetry"


func _metered(doc: Dictionary) -> bool:
	return (doc.get("host") == "godot_jolt" and doc.get("cell_id", "").begins_with("godot_jolt_metered_")
		and doc.get("jolt_meter") == "motor_v2" and ClassDB.class_has_method(&"JoltPhysicsServer3D", API)
		and doc.get("engine_sha256") == "caf58a3c09a918be7328072a7c73b6d7b14642c01f643c5bc52a1dfbc9c39e97"
		and doc.get("engine_sha256") == FileAccess.get_sha256(OS.get_executable_path()))


func _words(raw: Variant) -> Array:
	var result := []
	if not raw is Dictionary:
		return result
	for field in FLOAT_FIELDS:
		var number: Variant = raw.get(field)
		if not number is float or not is_finite(number):
			return []
		result.append(_bits(number))
	return result


func _tagged(raw: Variant) -> Variant:
	# Transport each floating getter exactly, including the sign bit of zero.
	# Integers and booleans keep their native types. Preserve malformed value
	# types for an explicit refusal by the monitor.
	if not raw is Dictionary:
		return raw
	var value: Dictionary = raw.duplicate(true)
	for field in FLOAT_FIELDS:
		if value.get(field) is float:
			value[field] = {"_f64le":Wire.word(value[field])}
	return value


func _meter_checks() -> bool:
	var sample := {}
	for field in FLOAT_FIELDS:
		sample[field] = -0.0
	sample["signed_motor_impulse_nms"] = 0.125
	if _words(sample) != [2147483648, 2147483648, 2147483648, 2147483648, 1040187392, 2147483648, 2147483648, 2147483648]:
		return false
	var tagged: Dictionary = _tagged(sample)
	if tagged["target_angular_velocity_rad_s"] != {"_f64le":"0000000000000080"} or tagged["signed_motor_impulse_nms"] != {"_f64le":"000000000000c03f"}:
		return false
	for field in ["cell_id", "engine_sha256", "host", "jolt_meter"]:
		var bad := packet.duplicate(true)
		bad[field] = "wrong"
		if _metered(bad):
			return false
	sample.erase("net_motor_work_j")
	if not _words(sample).is_empty():
		return false
	sample["net_motor_work_j"] = NAN
	return _words(sample).is_empty()


func _capture(index: int, delta: float) -> Dictionary:
	var state := super._capture(index, delta)
	if state.is_empty() or index == 0:
		return state
	var results := []
	for k in range(8):
		var raw: Variant = ClassDB.class_call_static(&"JoltPhysicsServer3D", API, hinges[k].get_rid())
		results.append({"ordinal":k, "joint_id":state["hinges"][k]["id"], "telemetry":_tagged(raw), "words":_words(raw)})
	# No synthesized motor sample at reset. Include the final completed solve.
	state["solved_motors"] = {"controller_tick":index - 1, "step":index,
		"reply_sha256":consumed_reply_sha256, "rows":results}
	return state


func _clock_ok() -> bool:
	return (_valid(packet, _signed_mode()) and _setup_ok(packet) and Engine.physics_ticks_per_second == 120)


func _checks_passed() -> int:
	if not _gated_input() or not _feedback_tests() or not _replay_checks() or not _point_checks() or not _meter_checks():
		return 0
	if packet["schema_version"] == "locolemotion_jolt_lean_input_v1":
		return 107
	return 101 if packet["schema_version"] == "locolemotion_stride_transfer_input_v1" else (93 if _signed_mode() else 63)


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
	if identity != {"major":4,"minor":7,"patch":0,"hex":263936,"status":"stable","build":"custom_build","hash":"5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88","string":"4.7-stable (custom_build)"}:
		quit(12)
		return
	if ProjectSettings.get_setting("physics/3d/default_gravity") != 9.8 or ProjectSettings.get_setting("physics/3d/default_gravity_vector") != Vector3.DOWN:
		quit(13)
		return
	if not _metered(packet) or not _clock_ok() or ProjectSettings.get_setting("physics/3d/physics_engine") != "Jolt Physics":
		quit(3)
		return
	if packet["validate_only"]:
		var checks := _checks_passed()
		if checks <= 0:
			quit(4)
			return
		print("LOCO_ROUTE_CHECK ", Transport.stringify({"body":packet["name"],"controls":checks,"worlds":0}))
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
