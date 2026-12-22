extends "res://sdk/discovery/creature_feedback.gd"
## Only the signed input path can request the impaired limits.


func _signed_mode() -> bool:
	return true
