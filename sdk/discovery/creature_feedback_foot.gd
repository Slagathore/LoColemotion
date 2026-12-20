extends RigidBody3D
## Store contact geometry at the engine callback. No impulses, state edits or added forces.
var latest_semantic_contact_samples: Array[Dictionary] = []
var semantic_contact_callback_count := 0
var complete := true


func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	semantic_contact_callback_count += 1
	latest_semantic_contact_samples.clear()
	var n := state.get_contact_count()
	if n >= max_contacts_reported:
		complete = false
	for i in range(n):
		var other := state.get_contact_collider_object(i)
		if not is_instance_valid(other) or other.get_meta("feedback_floor", false) != true:
			complete = false
			continue
		var rel := state.get_contact_local_velocity_at_position(i) - state.get_contact_collider_velocity_at_position(i)
		latest_semantic_contact_samples.append({
			"local_shape_id":"foot", "local_shape_index":state.get_contact_local_shape(i),
			"counterparty_id":"floor", "collider_shape_index":state.get_contact_collider_shape(i),
			"local_position_world_m":state.get_contact_local_position(i),
			"local_normal_world_unit":state.get_contact_local_normal(i), "relative_velocity_world_m_s":rel})
