"""Read solved contact frames from the metered Jolt build, including empty steps."""

import math
from creature_batch import require


ENGINE = "godot_4_7_jolt_sporespore_"
COUNTS = ("missing_manifold_count", "ccd_only_manifold_count", "point_count_mismatch_count",
          "nonfinite_impulse_count")
GAPS = ("missing_frame_count", "duplicate_callback_count", "invalid_frame_count")


def finite(data, n=3):
    require(type(data) is list and len(data) == n and all(
            type(v) in (int, float) and math.isfinite(v) for v in data), "Nonfinite Jolt vector")


def fixed(frame, label, stamp):
    require(frame["schema"] == "sporespore.godot_jolt_"+label+".v1"
            and frame["profile_id"] == ENGINE + label + ("_v7" if label == "contact_frames" else "_v1")
            and all(frame[k] is True for k in ("complete", "captured_during_active_step",
                                               "snapshot_is_current_space_step"))
            and all(type(frame[k]) is int and frame[k] == stamp for k in
                    ("capture_space_step_sequence", "read_space_step_sequence"))
            and all(type(frame[k]) is int and frame[k] == 0 for k in COUNTS),
            "Missing, stale or incomplete Jolt contacts")


def frame_point(item, side):
    tag = str(side)
    origin, *axes = item["body"+tag+"_transform_at_detection"]
    world = item["point"+tag+"_world_m"]
    local = item["point"+tag+"_body_local_m"]
    normal = item["normal"+tag+"_world_unit"]
    impulse = item["impulse"+tag+"_world_ns"]
    for vector in (origin, *axes, world, local, normal, impulse):
        finite(vector)
    require(len(axes) == 3 and all(abs(math.hypot(*v)-1.) < 1e-5 for v in axes), "Invalid frame basis")
    # A witness on a coordinate plane cannot constrain every axis. Check the
    # full rotation, including handedness, even when that coordinate is zero.
    u, v, w = axes
    for a, b in ((u, v), (v, w), (w, u)):
        require(abs(math.fsum(x*y for x, y in zip(a, b, strict=True))) < 1.e-5, "Nonorthogonal contact frame")
    cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    require(math.fsum(x*y for x, y in zip(cross, w, strict=True)) > 0., "Reflected contact frame")
    recovered = [origin[i]+sum(axis[i]*q for axis,q in zip(axes, local, strict=True)) for i in range(3)]
    require(math.dist(recovered, world) <= 1.e-6, "Mismatched contact witness")
    return origin, axes, world, normal, impulse


def solved(doc, stamp, population, ids):
    require(set(doc) == {"audit","frames"} and type(stamp) is int and stamp > 0, "Missing support evidence")
    audit, frames = doc["audit"], doc["frames"]
    fixed(audit, "solved_contact_telemetry", stamp)
    fixed(frames, "contact_frames", stamp)
    rows = frames["points"]
    require(frames["point_limit_exceeded"] is False and frames["discrete_sampling_qualified"] is True
            and frames["sampling_stage"] == "contact_detection_before_integration"
            and all(type(frames[k]) is int and frames[k] == 0 for k in GAPS)
            and len(rows) == frames["reported_point_count"] == audit["reported_contact_point_count"]
            == audit["exact_contact_point_count"], "Unqualified or incomplete contact frame")
    require(all(type(d[k]) is int and d[k] >= 0 for d,fields in ((frames, ("reported_point_count",)),
                (audit, ("exact_contact_point_count", "reported_contact_point_count",
                         "reported_manifold_count","exact_manifold_count"))) for k in fields), "Contact counts")
    groups = {}
    vertical, points, touches = {}, [], set()
    for row in rows:
        pair = []
        for side in ("1","2"):
            body = row["body"+side+"_instance_id"]
            ident = row["body"+side+"_jolt_id"]
            require(type(body) is int and type(ident) is int and ident >= 0 and body in population
                    and ids.setdefault(ident, body) == body and type(row["shape"+side+"_index"]) is int
                    and row["shape"+side+"_index"] == 0 and type(row["subshape"+side+"_id"]) is int
                    and row["subshape"+side+"_id"] >= 0,
                    "Unknown contact participant")
            pair.append(population[body])
        require(len(set(ids.values())) == len(ids) and pair.count(0) == 1, "Crossed Jolt identities")
        group = tuple(row[k] for k in ("body1_jolt_id","body2_jolt_id","subshape1_id","subshape2_id"))
        k = row["manifold_point_index"]
        require(type(k) is int and k == groups.get(group,0), "Missing or repeated manifold point")
        groups[group] = k+1
        floor = pair.index(0)+1
        body = max(pair)
        touches.add(body)
        origin, axes, ground, down, opposite = frame_point(row, floor)
        _, _, other, normal, impulse = frame_point(row, 3-floor)
        require(math.dist(origin,[0.,-.05,0.]) <= 1.e-6 and abs(ground[1]) <= 1.e-5
                and all(math.dist(v,e) <= 1.e-6 for v,e in zip(axes,[[1,0,0],[0,1,0],[0,0,1]],strict=True))
                and max(abs(x+y) for x,y in zip(normal, down, strict=True)) <= 1.e-6
                and all(x == -y for x,y in zip(impulse, opposite, strict=True)), "Invalid floor pair")
        require(math.dist(normal,[0.,1.,0.]) <= 1.e-5, "Unresolved floor normal")
        vertical.setdefault(body, []).append(impulse[1])
        if impulse[1] > 0.:
            points.append(([ground[0], -ground[2], ground[1]], impulse[1]))
    require(audit["reported_manifold_count"] == audit["exact_manifold_count"] == len(groups),
            "Incomplete manifold accounting")
    # As on CPU, load uses signed totals per body. The first positive
    # footprint uses the positive point weights and retains both witnesses.
    loaded = sorted(body for body, items in vertical.items() if math.fsum(items) > 0.)
    return loaded, points, sorted(touches)
