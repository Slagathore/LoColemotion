extends RefCounted
## Development input transport. The reserved numeric tag is meaningful only
## in a hash-bound packet whose producer explicitly selected this format.

const TAG := "_f64le"


static func word(value: float) -> String:
	var bytes := PackedByteArray()
	bytes.resize(8)
	bytes.encode_double(0, value)
	return bytes.hex_encode()


static func _failure() -> Dictionary:
	return {"ok":false}


static func decode(value: Variant) -> Dictionary:
	if value is Dictionary:
		if value.has(TAG):
			if value.size() != 1 or not value[TAG] is String:
				return _failure()
			var raw: String = value[TAG]
			if raw.length() != 16:
				return _failure()
			for i in range(16):
				if not "0123456789abcdef".contains(raw.substr(i,1)):
					return _failure()
			var bytes := raw.hex_decode()
			if bytes.size() != 8:
				return _failure()
			var x := bytes.decode_double(0)
			if not is_finite(x) or word(x) != raw:
				return _failure()
			return {"ok":true, "value":x}
		var target := {}
		for key in value:
			var field := decode(value[key])
			if not field["ok"] or not key is String:
				return _failure()
			target[key] = field["value"]
		return {"ok":true, "value":target}
	if value is Array:
		var items: Array = []
		for child in value:
			var record := decode(child)
			if not record["ok"]:
				return _failure()
			items.append(record["value"])
		return {"ok":true,"value":items}
	if value is String or value is bool or value == null:
		return {"ok":true,"value":value}
	return _failure()


static func image(value: Variant) -> Variant:
	# Return parsed numeric words so formatting cannot conceal a changed bit.
	if value is Dictionary:
		var target := {}
		for key in value:
			target[key] = image(value[key])
		return target
	if value is Array:
		var items: Array = []
		for child in value:
			items.append(image(child))
		return items
	if value is float or value is int:
		return {TAG:word(float(value))}
	return value


static func controls() -> bool:
	# Reject invalid lengths rather than interpreting a failed read as zero.
	for bad in [1, 0.0, {TAG:0}, {TAG:"0"}, {TAG:"00000000000000000"},
			{TAG:"00000000000000gg"}, {TAG:"000000000000F03F"},
			{TAG:"000000000000f07f"}, {TAG:"000000000000f0ff"}, {TAG:"000000000000f87f"},
			{TAG:"0000000000000000","side":false}, {"child":[false,1.0]}]:
		if decode(bad)["ok"]:
			return false
	var inputs := {"a":[{TAG:"000000000000f03f"},{TAG:"0000000000000080"},
		{TAG:"0100000000000000"},{TAG:"010000000000f03f"},true,"0",null]}
	var valid := decode(inputs)
	if not valid["ok"] or image(valid["value"]) != inputs:
		return false
	var row: Array = valid["value"]["a"]
	return row[0] == 1.0 and row[1] == 0.0 and row[3] > 1.0
