extends SceneTree
## Exercise the adapter's pure impulse resolver. Keep parser input, resolved
## bits, and the emitted number separate so a transport miss is attributable.

const Adapter := preload("res://scripts/lab/gait/sdk_godot_jolt_adapter.gd")
const Transport := preload("res://sdk/trace_analysis/godot_authoritative_json_transport.gd")
const KEY := "LOCO_GODOT_CAP_V1 "


static func _word(value: float) -> String:
	return PackedFloat64Array([value]).to_byte_array().hex_encode()


static func _controls() -> bool:
	var base := {
		"ordered_actuator_ids": ["a", "b"],
		"morphology_spec": {"actuators": [
			{"actuator_id": "a", "maximum_impulse_nms": 0.125},
			{"actuator_id": "b", "maximum_impulse_nms": 0.25},
		]},
	}
	var sample := Adapter.resolve_authorized_maximum_impulse_by_actuator_id(base)
	if not sample.get("ok", false) or sample["maximum_impulse_by_actuator_id"]["a"] != 0.125:
		return false
	for v in [0.0, -1.0, NAN, INF, "0.125", true]:
		var mutated := base.duplicate(true)
		mutated["morphology_spec"]["actuators"][0]["maximum_impulse_nms"] = v
		if Adapter.resolve_authorized_maximum_impulse_by_actuator_id(mutated)["ok"]:
			return false
	for ids in [["a"], ["a", "a"], ["a", "c"]]:
		var crossed := base.duplicate(true)
		crossed["ordered_actuator_ids"] = ids
		if Adapter.resolve_authorized_maximum_impulse_by_actuator_id(crossed)["ok"]:
			return false
	return not Adapter.resolve_authorized_maximum_impulse_by_actuator_id(base, {"a": 0.1})["ok"]


static func _project(item: Dictionary) -> Dictionary:
	var morphology: Dictionary = item["morphology"]
	var order: Array = morphology["ordered_actuator_ids"]
	var input_rows: Array = morphology["morphology_spec"]["actuators"]
	var result := Adapter.resolve_authorized_maximum_impulse_by_actuator_id(morphology)
	var rows: Array = []
	if result["ok"]:
		for i in range(order.size()):
			var key: String = order[i]
			var value: float = result["maximum_impulse_by_actuator_id"][key]
			rows.append({
				"actuator_id": key,
				"joint_id": input_rows[i]["joint_id"],
				"input_id": input_rows[i]["actuator_id"],
				"parsed_hex": _word(input_rows[i]["maximum_impulse_nms"]),
				"resolved_hex": _word(value),
				"emitted": value,
			})
	return {"body": item["body"], "result": result, "rows": rows}


func _initialize() -> void:
	if not _controls():
		push_error("Cap resolver control failure")
		quit(1)
		return
	var path := OS.get_environment("LOCO_CAP_INPUT")
	var entries: Array = JSON.parse_string(FileAccess.get_file_as_string(path))
	var results: Array = []
	for entry in entries:
		results.append(_project(entry))
	print(KEY, Transport.stringify({"results": results, "controls": 11}))
	quit(0)
