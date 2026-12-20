extends SceneTree
## Compare input representations at the same isolated resolver boundary.
const Wire := preload("res://sdk/discovery/creature_number_wire.gd")
const Adapter := preload("res://scripts/lab/gait/sdk_godot_jolt_adapter.gd")
const Transport := preload("res://sdk/trace_analysis/godot_authoritative_json_transport.gd")


func _initialize() -> void:
	if not Wire.controls():
		quit(2)
		return
	var role := OS.get_environment("LOCO_NUMBERS")
	var file := OS.get_environment("LOCO_NUMBERS_INPUT")
	var report := OS.get_environment("LOCO_NUMBERS_OUTPUT")
	if role not in ["decimal","exact"] or FileAccess.get_sha256(file) != OS.get_environment("LOCO_NUMBERS_SHA256") or FileAccess.file_exists(report):
		quit(3)
		return
	var packet: Variant = JSON.parse_string(FileAccess.get_file_as_string(file))
	if role == "exact":
		var received := Wire.decode(packet)
		if not received["ok"]:
			quit(4)
			return
		packet = received["value"]
	if not packet is Array or packet.size() != 2:
		quit(5)
		return
	var rows: Array = []
	for doc in packet:
		var response := Adapter.resolve_authorized_maximum_impulse_by_actuator_id(doc["morphology"])
		var targets: Array = []
		for frame in doc["frames"]:
			var bits: Array = []
			for motor in frame["ordered_commands"]:
				var v: float = motor["host_target_velocity_rad_s"]
				bits.append(PackedFloat32Array([v]).to_byte_array().decode_u32(0))
			targets.append(bits)
		rows.append({"name":doc["name"],"imported":Wire.image(doc),
			"resolver":Wire.image(response),"target_bits":targets})
	var stream := FileAccess.open(report,FileAccess.WRITE)
	if stream == null:
		quit(6)
		return
	var runtime: Dictionary = Engine.get_version_info()
	var identity := {}
	for key in ["major", "minor", "patch", "hex", "status", "build", "hash", "string"]:
		identity[key] = runtime[key]
	stream.store_string(Transport.stringify({"arm":role,"rows":rows,"worlds":0,"steps":0,
		"refusals":12,"positive_words":4,"engine":runtime["string"],"version":identity}))
	stream.close()
	print("LOCO_NUMBER_CHECK ",FileAccess.get_sha256(report))
	quit(0)
