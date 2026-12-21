extends SceneTree
## Isolated startup only. Report the running image and API before any scene or joint exists.

func _initialize() -> void:
	PhysicsServer3D.set_active(false)
	var version := Engine.get_version_info()
	var exact := {}
	for part in ["major", "minor", "patch", "hex", "status", "build", "hash", "string"]:
		exact[part] = version[part]
	var has_api := ClassDB.class_has_method(&"JoltPhysicsServer3D", &"hinge_joint_get_motor_telemetry")
	var result := {
		"version":exact,
		"motor_api":has_api,
		"runtime_sha256":FileAccess.get_sha256(OS.get_executable_path()),
		"backend":ProjectSettings.get_setting("physics/3d/physics_engine"),
		"frequency":Engine.physics_ticks_per_second,
		"worlds":0
	}
	print("LOCO_MOTOR_IDENTITY ", JSON.stringify(result, "", true, true))
	quit(0)
