//! Development-only clock and reference for the exposed stride comparison.
//! There is no selectable family in a normal library build. The discovery
//! binary still uses the selected controller's feedback, caps and provider.
use super::{
    BALANCED_WAVE_BW15F_B_POLICY_ID, CYCLE_STEPS, KNEE_FLEXION_SCALE, KNEE_SWING_FLEXION_RAD,
    MotionCommand, PhaseProgressionMode, SWING_STEPS, SpeedClass, lerp, smoothstep,
};
use crate::protocol::CommandAuthority;

const END_OF_STOCK: u64 = 180;
const RAMP: u64 = 60;

#[derive(Clone, Copy, Debug)]
pub(super) struct Stride {
    period: u64,
    stroke_mrad: u64,
    swing: u64,
}

pub(super) struct Reference {
    pub phase_bin: u64,
    pub hip: f64,
    pub knee: f64,
}

fn field(raw: &str, allowed: &[u64]) -> Option<u64> {
    let value = raw.parse::<u64>().ok()?;
    (allowed.contains(&value) && value.to_string() == raw).then_some(value)
}

impl Stride {
    fn parse(name: &str) -> Option<Self> {
        let mut parts = name.strip_prefix("discovery_stride_")?.split('_');
        let period = field(parts.next()?, &[180, 200, 220, 240, 260, 280])?;
        let stroke_mrad = field(parts.next()?, &[300, 360, 420, 480, 540, 600])?;
        let duty = field(parts.next()?, &[8, 9, 10])?;
        parts.next().is_none().then_some(Self {
            period,
            stroke_mrad,
            swing: period * duty / 40,
        })
    }

    pub(super) fn permits(
        policy: &str,
        command: &MotionCommand,
        tick: u64,
        held: bool,
    ) -> bool {
        let v = command.desired_planar_velocity_task_m_s;
        // Only the separately built duration comparison has a longer clock.
        // The ordinary library excludes this module. The original discovery
        // build keeps its twelve-second envelope for every family.
        let end = if option_env!("LOCO_STRIDE_187_END") == Some("1680")
            && command.gait_family_id == "discovery_stride_260_420_9"
        {
            1680
        } else {
            1440
        };
        !(held
            || policy != BALANCED_WAVE_BW15F_B_POLICY_ID
            || !(181..end).contains(&tick)
            || command.authority != CommandAuthority::TestFixture
            || command.phase_progression_mode != PhaseProgressionMode::Clocked
            || command.valid_from_step != tick
            || command.valid_through_step != tick
            || command.speed_class != SpeedClass::Walk
            || command.gait_amplitude != 1.0
            || command.desired_heading_rad != Some(0.0)
            || command.desired_yaw_rate_rad_s.is_some()
            || (v.x, v.y, v.z) != (0.2, 0.0, 0.0))
    }

    pub(super) fn select(
        policy: &str,
        command: &MotionCommand,
        tick: u64,
        held: bool,
    ) -> Option<Self> {
        if !Self::permits(policy, command, tick, held) {
            return None;
        }
        Self::parse(&command.gait_family_id)
    }

    pub(super) fn reference(self, tick: u64, offset: u64) -> Reference {
        // Integrate frequency continuously, starting at half of a stock cycle.
        // Keep transitions and limb offsets rational until the final ratios.
        // Keep the full clock through the optional tail. offset is 0..4.
        let dt = tick - END_OF_STOCK;
        let k = dt.min(RAMP);
        let den = 2 * RAMP * CYCLE_STEPS * self.period;
        let cycles = den / 2 + 2 * RAMP * self.period * k
            + (CYCLE_STEPS - self.period) * k * k
            + 2 * RAMP * CYCLE_STEPS * (dt - k);
        let phase = (cycles + (4 - offset) * (den / 4)) % den;
        let split = 2 * ((RAMP - k) * SWING_STEPS * self.period + k * CYCLE_STEPS * self.swing);
        let reach = lerp(0.30, self.stroke_mrad as f64 / 1000.0, k as f64 / RAMP as f64);

        // The stock support and steering logic uses discrete 72/288 phase
        // bins. Evaluate the reference itself at the continuous fraction.
        if phase < split {
            let x = phase as f64 / split as f64;
            Reference {
                phase_bin: phase * SWING_STEPS / split,
                hip: lerp(-reach, reach, smoothstep(x)),
                knee: KNEE_SWING_FLEXION_RAD * KNEE_FLEXION_SCALE
                    * (std::f64::consts::PI * x).sin(),
            }
        } else {
            let x = (phase - split) as f64 / (den - split) as f64;
            Reference {
                phase_bin: SWING_STEPS + (phase - split) * (CYCLE_STEPS - SWING_STEPS)
                    / (den - split),
                hip: lerp(reach, -reach, smoothstep(x)),
                knee: 0.0,
            }
        }
    }
}


#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::MOTION_COMMAND_VERSION;
    use crate::schema::Vec3;

    fn command(step: u64) -> MotionCommand {
        MotionCommand {
            schema_version: MOTION_COMMAND_VERSION.to_owned(),
            command_id: "runtime_walk".to_owned(),
            desired_planar_velocity_task_m_s: Vec3 {
                x: 0.2,
                y: 0.0,
                z: 0.0,
            },
            desired_heading_rad: Some(0.0),
            desired_yaw_rate_rad_s: None,
            gait_family_id: "discovery_stride_200_420_9".to_owned(),
            speed_class: SpeedClass::Walk,
            gait_amplitude: 1.0,
            phase_progression_mode: PhaseProgressionMode::Clocked,
            valid_from_step: step,
            valid_through_step: step,
            authority: CommandAuthority::TestFixture,
        }
    }

    fn grid() -> impl Iterator<Item = Stride> {
        [180, 200, 220, 240, 260, 280].into_iter().flat_map(|p| {
            [300, 360, 420, 480, 540, 600].into_iter().flat_map(move |a| {
                [8, 9, 10].into_iter().map(move |s| {
                    Stride::parse(&format!("discovery_stride_{p}_{a}_{s}")).unwrap()
                })
            })
        })
    }

    #[test]
    fn canonical_grid_only() {
        assert_eq!(grid().count(), 108);
        for suffix in [
            "0180_360_8", "180_0360_8", "200_420_09", "200_420", "200_420_9_",
            "200_420_9_0", "200_420_9 ", "200_420_7", "200_420_11", "180_450_8",
            "0_300_8", "360_300_8", "181_300_8", "200_420_+9", "200_420_",
        ] {
            assert!(Stride::parse(&format!("discovery_stride_{suffix}")).is_none());
        }
        assert!(Stride::parse("lateral_wave").is_none());
    }

    #[test]
    fn reject_other_authority_clock_or_request() {
        let policy = BALANCED_WAVE_BW15F_B_POLICY_ID;
        let accepts = |c: &MotionCommand| Stride::select(policy, c, 181, false).is_some();
        assert!(accepts(&command(181)));
        for t in [0, 180, 1440, u64::MAX] {
            assert!(Stride::select(policy, &command(t), t, false).is_none());
        }
        assert!(Stride::select(policy, &command(1439), 1439, false).is_some());
        assert!(Stride::select("other", &command(181), 181, false).is_none());
        assert!(Stride::select(policy, &command(181), 181, true).is_none());
        assert!(!accepts(&command(182)));
        for i in 0..12 {
            let mut c = command(181);
            match i {
                0 => c.authority = CommandAuthority::User,
                1 => c.authority = CommandAuthority::Autonomy,
                2 => c.phase_progression_mode = PhaseProgressionMode::ContactGated,
                3 => c.speed_class = SpeedClass::Run,
                4 => c.desired_heading_rad = None,
                5 => c.desired_yaw_rate_rad_s = Some(0.0),
                6 => c.gait_amplitude = 0.625,
                7 => c.desired_planar_velocity_task_m_s.x = 0.21,
                8 => c.desired_planar_velocity_task_m_s.y = 0.01,
                9 => c.desired_planar_velocity_task_m_s.z = 0.01,
                10 => c.valid_from_step -= 1,
                _ => c.valid_through_step += 1,
            }
            assert!(!accepts(&c));
        }
    }

    #[test]
    fn duration_is_compiled_only_for_the_single_eligible_family() {
        let policy = BALANCED_WAVE_BW15F_B_POLICY_ID;
        let extended = option_env!("LOCO_STRIDE_187_END") == Some("1680");
        let mut accepted = 0;
        for period in [180, 200, 220, 240, 260, 280] {
            for reach in [300, 360, 420, 480, 540, 600] {
                for duty in [8, 9, 10] {
                    let tail = extended && (period, reach, duty) == (260, 420, 9);
                    for tick in 1439..=1680 {
                        let mut c = command(tick);
                        c.gait_family_id = format!("discovery_stride_{period}_{reach}_{duty}");
                        let admitted = Stride::select(policy, &c, tick, false).is_some();
                        assert_eq!(admitted, tick == 1439 || (tail && tick < 1680));
                        if admitted && tick >= 1440 {
                            accepted += 1;
                        }
                    }
                }
            }
        }
        assert_eq!(accepted, if extended { 240 } else { 0 });
    }

    #[test]
    fn duration_does_not_broaden_authority_or_phase_modes() {
        let policy = BALANCED_WAVE_BW15F_B_POLICY_ID;
        for t in [1440, 1560, 1679] {
            let mut c = command(t);
            c.gait_family_id = "discovery_stride_260_420_9".to_owned();
            assert!(Stride::select(policy, &c, t, true).is_none());
            assert!(Stride::select("other", &c, t, false).is_none());
            assert!(Stride::select(policy, &c, t - 1, false).is_none());
            for authority in [CommandAuthority::User, CommandAuthority::Autonomy] {
                c.authority = authority;
                assert!(Stride::select(policy, &c, t, false).is_none());
            }
            c.authority = CommandAuthority::TestFixture;
            c.phase_progression_mode = PhaseProgressionMode::ContactGated;
            assert!(Stride::select(policy, &c, t, false).is_none());
            c.phase_progression_mode = PhaseProgressionMode::Clocked;
            c.gait_amplitude = 0.99;
            assert!(Stride::select(policy, &c, t, false).is_none());
        }
    }

    #[test]
    fn stock_endpoint_before_acceleration() {
        for wave in grid() {
            for limb in 0..4 {
                let reference = wave.reference(180, limb);
                let bin = (540 - limb * 90) % 360;
                let target = super::super::gait_joint_targets(bin, 1.0, KNEE_FLEXION_SCALE);
                assert_eq!(reference.phase_bin, bin);
                assert_eq!(reference.hip.to_bits(), target.0.to_bits());
                assert_eq!(reference.knee.to_bits(), target.1.to_bits());
            }
        }
    }

    #[test]
    fn compare_every_tick_with_integrated_frequency() {
        for wave in grid() {
            let p = wave.period as f64;
            let mut turns = 0.5;
            for t in 181..1680 {
                let u = ((t - 180) as f64 / 60.0).min(1.0);
                let mid = ((t as f64 - 180.5) / 60.0).min(1.0);
                turns += (1.0 - mid) / 360.0 + mid / p;
                let split = (1.0 - u) * 0.2 + u * (wave.swing as f64 / p);
                for i in 0..4 {
                    let r = wave.reference(t, i);
                    let phase = (turns - i as f64 * 0.25).rem_euclid(1.0);
                    let (x, sign) = if phase < split {
                        (phase / split, 1.0)
                    } else {
                        ((phase - split) / (1.0 - split), -1.0)
                    };
                    let a = 0.30 * (1.0 - u) + wave.stroke_mrad as f64 * u * 0.001;
                    let hip = sign * a * (6.0 * x * x - 4.0 * x.powi(3) - 1.0);
                    let knee = if phase < split {
                        1.435 * (std::f64::consts::PI * x).sin()
                    } else {
                        0.0
                    };
                    assert!(r.phase_bin < 360);
                    assert!((r.hip - hip).abs() < 1e-10);
                    assert!((r.knee - knee).abs() < 1e-10);
                }
            }
        }
    }

    #[test]
    fn repeat_after_ramp_and_count_swing_frames() {
        for wave in grid() {
            for limb in 0..4 {
                let mut swings = 0;
                for t in 240..240 + wave.period {
                    let a = wave.reference(t, limb);
                    let b = wave.reference(t + wave.period, limb);
                    assert_eq!(a.phase_bin, b.phase_bin);
                    assert_eq!(a.hip.to_bits(), b.hip.to_bits());
                    assert_eq!(a.knee.to_bits(), b.knee.to_bits());
                    swings += u64::from(a.phase_bin < SWING_STEPS);
                }
                assert_eq!(swings, wave.swing);
            }
        }
    }
}
