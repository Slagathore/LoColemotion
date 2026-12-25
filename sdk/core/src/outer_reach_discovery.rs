//! Development-only support reference on the exposed flat floor.
//! The host owns the twelve-command interval. No future frame or force
//! sample enters this target. All quantities use the canonical Y-up frame.
use super::{CompiledQuadruped, CoreError, MotionCommand, Result, StateFrame, Vec3, dot};
use crate::protocol::Quaternion;

const HZ: f64 = 120.0;
const TRACKING_PER_S: f64 = HZ / 4.0;
const HIP: &str = "rear_right_hip";
const KNEE: &str = "rear_right_knee";

#[derive(Clone, Copy)]
pub(super) struct Target {
    pub hip: f64,
    hip_rate: f64,
}

fn invalid() -> CoreError {
    CoreError::Frame("discovery_outer_reach".to_owned())
}

// World Y row of the torso rotation, now and one command ahead.
// Rdot = [omega] x R. Normalize the forward Euler row before projection.
fn rows(q: Quaternion, w: Vec3) -> Result<[Vec3; 2]> {
    q.validate("outer_reach")?;
    let Quaternion { x, y, z, w: s } = q;
    let now = Vec3 {
        x: 2.0 * (x * y + s * z),
        y: 1.0 - 2.0 * (x * x + z * z),
        z: 2.0 * (y * z - s * x),
    };
    let add = |v: f64, rx: f64, rz: f64| v + (w.z * rx - w.x * rz) / HZ;
    let next = Vec3 {
        x: add(now.x, 1.0 - 2.0 * (y * y + z * z), 2.0 * (x * z - s * y)),
        y: add(now.y, 2.0 * (x * y - s * z), 2.0 * (y * z + s * x)),
        z: add(now.z, 2.0 * (x * z + s * y), 1.0 - 2.0 * (x * x + y * y)),
    };
    let n = dot(next, next).sqrt();
    if !n.is_finite() || n < 1.0e-7 {
        return Err(invalid());
    }
    Ok([
        now,
        Vec3 {
            x: next.x / n,
            y: next.y / n,
            z: next.z / n,
        },
    ])
}

// With the knee straight the downward reach is
// L * (b cos(h) - a sin(h)). Retain the measured tangent side when
// possible. Beyond maximum extension, point straight down in the hinge
// plane. A bounded aim is no assurance that either motor can get there.
fn angle(row: Vec3, height: f64, length: f64, sign: f64, lo: f64, hi: f64) -> Result<f64> {
    let projected = row.x.hypot(row.y) * length;
    if !projected.is_finite() || projected < 1.0e-7 || !height.is_finite() {
        return Err(invalid());
    }
    let offset = row.x.atan2(row.y);
    let spread = sign * (height / projected).clamp(-1.0, 1.0).acos();
    let wrap = |a: f64| a.sin().atan2(a.cos());
    let preferred = wrap(spread - offset);
    let alternate = wrap(-spread - offset);
    if !(lo..=hi).contains(&preferred) && (lo..=hi).contains(&alternate) {
        return Ok(alternate);
    }
    Ok(preferred.clamp(lo, hi))
}

impl Target {
    pub(super) fn select(
        policy: &str,
        command: &MotionCommand,
        state: &StateFrame,
        compiled: &CompiledQuadruped,
        held: bool,
    ) -> Result<Option<Self>> {
        let tick = state.semantic_step;
        if option_env!("LOCO_STRIDE_REACH") != Some("outer_v1")
            || option_env!("LOCO_STRIDE_187_END").is_some()
            || command.gait_family_id != "discovery_outer_reach_v1"
            || tick < 185
            || !super::stride_discovery::Stride::permits(policy, command, tick, held)
        {
            return Ok(None);
        }

        let spec = &compiled.morphology.morphology_spec;
        let hip = spec
            .joints
            .iter()
            .find(|j| j.joint_id == HIP)
            .ok_or_else(invalid)?;
        let knee = spec
            .joints
            .iter()
            .find(|j| j.joint_id == KNEE)
            .ok_or_else(invalid)?;
        if !(knee.lower_limit_rad..=knee.upper_limit_rad).contains(&0.0) {
            return Err(invalid());
        }
        let observed = |id| {
            state
                .ordered_joint_observations
                .iter()
                .find(|j| j.joint_id == id)
                .and_then(|j| j.position_rad)
                .filter(|x| x.is_finite())
                .ok_or_else(invalid)
        };
        let h = observed(HIP)?;
        let k = observed(KNEE)?;
        let p = state.base_pose_world;
        let v = state.base_twist_world;
        let [now, next] = rows(p.orientation_xyzw, v.angular_velocity_rad_s)?;
        let g = &compiled.geometry;
        let tangent = |t: f64| now.y * t.sin() + now.x * t.cos();
        let side = g.upper_length_m * tangent(h) + g.lower_length_m * tangent(h + k);
        let sign = if side < 0.0 { -1.0 } else { 1.0 };
        let aim = |row, y| {
            angle(
                row,
                y + dot(row, hip.anchor_parent_m) - g.foot_radius_m,
                g.upper_length_m + g.lower_length_m,
                sign,
                hip.lower_limit_rad,
                hip.upper_limit_rad,
            )
        };
        let height = p.position_m.y;
        let target = aim(now, height)?;
        let future = aim(next, height + v.linear_velocity_m_s.y / HZ)?;
        Ok(Some(Self {
            hip: target,
            hip_rate: HZ * (future - target),
        }))
    }

    // Replace the pre-limit speed only. The normal motor guards, sign
    // conversion and subsequent provider composition still apply.
    pub(super) fn velocity(self, id: &str, position: f64, original: f64) -> f64 {
        match id {
            HIP => self.hip_rate + TRACKING_PER_S * (self.hip - position),
            KNEE => -TRACKING_PER_S * position,
            _ => original,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_sides_touch_and_select_the_feasible_branch() {
        let t: f64 = 0.17;
        let r = Vec3 {
            x: t.sin(),
            y: t.cos(),
            z: 0.0,
        };
        let y = 0.4 * 0.31_f64.cos();
        for s in [-1.0, 1.0] {
            let h = angle(r, y, 0.4, s, -0.72, 0.72).unwrap();
            assert!((h + t - s * 0.31).abs() < 1e-12);
            assert!((y + 0.4 * (r.x * h.sin() - r.y * h.cos())).abs() < 1e-12);
        }
        let h = angle(r, y, 0.4, -1.0, -0.12, 0.72).unwrap();
        assert!((h - 0.14).abs() < 1e-12);
        assert_eq!(angle(r, y, 0.4, 1.0, -0.1, 0.1).unwrap(), 0.1);
        assert!((angle(r, 0.5, 0.4, 1.0, -0.72, 0.72).unwrap() + t).abs() < 1e-12);
    }

    #[test]
    fn twist_uses_world_axes_and_normalized_projection() {
        let w = Vec3 {
            x: 2.0,
            y: 7.0,
            z: -3.0,
        };
        let [a, b] = rows(Quaternion::IDENTITY, w).unwrap();
        assert_eq!((a.x, a.y, a.z), (0.0, 1.0, 0.0));
        assert!((dot(b, b) - 1.0).abs() < 1e-12);
        assert!((b.x / b.y + 3.0 / HZ).abs() < 1e-12);
        assert!((b.z / b.y + 2.0 / HZ).abs() < 1e-12);
        let q = Quaternion {
            y: 0.5_f64.sqrt(),
            w: 0.5_f64.sqrt(),
            x: 0.0,
            z: 0.0,
        };
        let [_, b] = rows(q, w).unwrap();
        assert!((b.x / b.y - 2.0 / HZ).abs() < 1e-12);
        assert!((b.z / b.y + 3.0 / HZ).abs() < 1e-12);
    }

    #[test]
    fn singular_and_nonfinite_geometry_cannot_actuate() {
        let r = Vec3 {
            x: 0.0,
            y: 0.0,
            z: 1.0,
        };
        assert!(angle(r, 0.3, 0.4, 1.0, -0.72, 0.72).is_err());
        let r = Vec3 {
            x: 0.0,
            y: 1.0,
            z: 0.0,
        };
        assert!(angle(r, f64::NAN, 0.4, 1.0, -0.72, 0.72).is_err());
        assert!(
            rows(
                Quaternion::IDENTITY,
                Vec3 {
                    x: f64::INFINITY,
                    ..r
                }
            )
            .is_err()
        );
        assert!(
            rows(
                Quaternion {
                    x: 0.2,
                    ..Quaternion::IDENTITY
                },
                r
            )
            .is_err()
        );
    }

    #[test]
    fn four_command_tracking_has_no_other_motor_path() {
        let aim = Target {
            hip: -0.1,
            hip_rate: 1.0,
        };
        assert_eq!(aim.velocity(HIP, 0.1, 0.5), -5.0);
        assert_eq!(aim.velocity(KNEE, 0.1, 0.5), -3.0);
        assert_eq!(aim.velocity("rear_left_knee", 0.1, 0.5), 0.5);
    }
}
