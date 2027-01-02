# Portable Balanced-Wave Successor Bootstrap

## Current SDK2 native evidence - 2026-12-19

The [current roadmap](SDK_PRODUCT_AND_ADAPTATION_ROADMAP.md) owns work order.
The [coupled contact response screen](../sdk/discovery/coupled_contact_response_result_v1.json)
passes 20 controls and its declared 20% per-body reduction in mean rotation
prediction error on 432 retained states. The observed reductions are 63%, 56%
and 36%; all 1,296 predictions converge. Sixty-six states worsen, with a third-body
maximum of 0.810 rad/s; joint-velocity errors remain substantial. That screen
opens no new worlds and adopts no native controller. Its positive mean-error
screen does not establish useful action ranking or recovery.
The [first native action probe](../sdk/discovery/creature_response_probe_native_failure_v1.json)
now completes all 84 worlds after 195 controls. Full replay verifies 10,164
decisions and 50,820 samples, with no joint violations. Its exact-prefix rule
then refuses the action comparison: all three initial groups match, but all
six later groups first differ at step four. Maximum prefix qpos/qvel component
differences are 1.19e-7/6.66e-6; prediction-score differences reach 1.94e-6 rad/s.
No ordering score is accepted. Its successor declares numerical matching
bounds and fresh repeated identical-action controls before physics.
The original refusal and all 2,646 retained artifacts remain immutable.
The [v2 native comparison](../sdk/discovery/creature_response_probe_native_result_v2.json)
now completes all 165 fresh worlds after 207 controls. Independent replay
verifies 19,965 decisions and 99,825 samples. Numerical matching passes; maximum
measured repeat spread is 4.17e-6 rad/s. Action ordering is correct for 33/87,
41/87 and 34/66 distinguishable pairs on seed 6119, corner 000 and seed 14172.
Every body fails the unchanged 70% accuracy and .01 rad/s maximum-regret limits.
The predicted choice loses to unchanged action in all nine body/time groups.
There is no upright dwell or joint violation; these short diagnostic worlds
do not increase the full-horizon recovery-cohort total.

Exposed diagnosis of all 54 contact-free initial samples isolates omitted
.01 kg m2 joint armature and implicit velocity-actuator feedback. Either
correction alone leaves residual error; both together reduce maximum joint-speed
error from 10.12 to 7.48e-8 rad/s without parameter fitting or new worlds.
The [actuator-aware successor](../sdk/discovery/coupled_contact_response_result_v2.json)
now binds both terms and passes 33 controls plus the complete 432-state retained
screen. Mean rotation error falls 50.21%/65.16%/57.72% against the original
whole-body model; mean joint-velocity errors fall from 4.191/5.374/2.920 to
0.0862/0.0880/0.0357 rad/s. Ninety-two states worsen, and the third body's
maximum rotation error remains 0.678 rad/s. All 1,296 original predictions
reproduce exactly. This exposed screen does not revise the native v2 negative.
The [native v3 comparison](../sdk/discovery/creature_response_probe_native_result_v3.json)
is complete at d9410dd7: all 223 controls, 165 fresh worlds, 19,965 controller
decisions and 99,825 native samples replay. Native/GPU armature and damping
bindings, numerical matching and repeat dispersion pass. Ordering accuracy is
66/87 (75.86%) on seed 6119, 62/87 (71.26%) on corner 000 and 44/66 (66.67%) on
seed 14172. The unchanged all-body 70% requirement therefore fails.
The predicted winner matches the best measured mean in all nine groups; eight
conservative gains against unchanged action exceed the fixed .0001 rad/s tie
margin. Maximum selected regret is 1.073e-6 rad/s. No joint violation, upright
dwell or recovery occurs in these short trials, which apply assigned actions
and never a predictor-selected sequence. The best-action matches are a useful
exposed lead, not a revised pass or evidence of closed-loop recovery.
The [closed-loop search](../sdk/discovery/creature_response_search_native_result_v1.json)
tests that exposed lead at e92c6c0b. Its [component](../sdk/discovery/creature_response_search_component_v1.json)
passes 216 applicable controls and 64 focused controls. The ten-world native
route passes recurring selection, held-action and upright-withdrawal coverage.
The same-freeze 240-world search spans 24 bodies and eight balanced settings:
168 model-selected episodes and 72 fresh timed, unchanged-action and brake
controls. All 345,600 controller rows and 1,728,000 native samples replay.

Every model-selected episode violates the unchanged joint-limit gate; every
fresh reference avoids joint violations. All 240 worlds fail recovery, with
zero upright dwell, qualifying progress leads or model convergence withdrawal.
Raw gains against both controls exceed five degrees in 164 of 168 model runs,
with at least one on every body. Maximum model rotation is 35.659 degrees,
versus 15.710 for references; these gains are disqualified and remain diagnostic.
The native worker takes 3,252.052 seconds with full capture. No real-time,
recovery, learning, held-out or adoption authority follows.

The [retained joint-limit diagnosis](../sdk/discovery/creature_response_joint_limit_result_v1.json)
now reads all 240 worlds after 22 controls, with an independent scalar recount
of all 345,600 decisions and 1,728,000 native samples. It opens no new worlds.
All 168 model runs first cross at 0.385-1.495 seconds. Their maximum overshoots
range from .005989 to .022174 rad; each episode spends 2.22-5.952 seconds with
at least one joint outside its limit. All 72 references remain within bounds.

The 168 first events involve 230 joints: all still receive an outward target,
229 have a reduced target from the guard, and 223 have opposing motor force,
including 148 braking at their force caps. No command points outward when
the observed joint is already at or beyond its bound. The boundary guard is
active, but limiting a requested speed by remaining travel does not establish
that measured motion can stop. Four first events coincide with a fresh model
step; all four selected velocity projections already cross the bound. The
other events are not at the exact step of the retained forecast and cannot
be assigned its one-step accuracy. Neither observation proves a remedy.

The [constraint-aware v2 component](../sdk/discovery/creature_response_search_component_v2.json)
now passes 47 focused controls and the complete 248-control synthetic gate.
Its preflight binds 288 cells across 24 bodies with zero worlds. It compares
a fixed 20 rad/s2 braking estimate against a bounded, quarter-scaled estimate
from the current coupled zero-target prediction, and interval-only against
interval-plus-stopping-reserve feasibility. The .04 rad margin, .75 rad/s
rotation target and six-interval scheduled cadence stay fixed.

Every held pattern is rebuilt, protected and checked from fresh state. An
infeasible held pattern immediately triggers reselection; no feasible action
or any model nonconvergence requests zero velocity and a next-interval retry.
Upright stance also receives protection. Coupled forecasts that cannot
decelerate nontrivial measured motion cannot authorize a rotating action
through the numerical acceleration floor. These remain heuristic projections,
not stopping guarantees. Original joint-limit and recovery criteria remain.

Each body receives five fresh references (brake, timed, unchanged and both
signed unprotected feedback controllers) plus seven of eight new combinations.
Each new combination covers 21 bodies. The shared envelope is extracted
without widening its legacy policy; all predictor component pins stay intact.
The retained per-stage timing profile reviews the synthetic owner's 25.6%
duration growth; it does not establish native performance.

The [constrained feedback result](../sdk/discovery/creature_response_search_native_result_v2.json)
now closes on the published `82bcac93` freeze. All 248 controls, ten route
worlds and 288 fresh twelve-second comparison worlds pass execution and full
independent replay: 414,720 controller rows and 2,073,600 native samples.
The retained verification rechecks 4,253 artifacts, 1,299 source bindings,
1,359 runtime bindings, 85 source snapshots and 26 cleanup reports.

The original screen selects thirteen body/profile leads across eleven bodies.
Each exceeds both fresh timed and unchanged references by 6.53-8.09 degrees
without joint-limit or model failures. Forty-six of 168 protected episodes
avoid joint violations; 122 do not. All 48 signed unprotected references
violate joint limits; all 72 brake, timed and unchanged references avoid them.
No world achieves upright dwell or recovery eligibility. The selected peaks
are only 18.45-22.20 degrees from an inverted start. Joint-clean behavior alone
is insufficient: the twelve joint-clean negative/coupled/stopping episodes
produce no five-degree lead. No stopping guarantee, controller adoption,
training, Tier 2, Tier 3 or release authority follows.

The [fixed-pair confirmation](../sdk/discovery/creature_response_confirmation_native_result_v1.json)
now closes on the published `4f897e16` freeze. Its
[component](../sdk/discovery/creature_response_confirmation_component_v1.json)
passes all 256 controls; the ten-world, two-interval route and all 92 fresh
twelve-second worlds pass execution and full replay. All thirteen selected
pairs keep their recipes at 0.05 rad either side of inversion, with fresh
brake, timed and unchanged references. The reader verifies 132,480 controller
rows and 662,400 native samples. Retained verification reopens 2,999 artifacts,
1,306 source bindings, 1,359 runtime bindings, 90 snapshots and 27 cleanups.

No pair passes both starts. Three of 26 candidate starts pass individually;
twenty violate joint limits, six avoid them, and all 66 fresh references
remain joint-clean. Nineteen candidate starts clear both raw five-degree gains,
but sixteen of those gains are disqualified by joint violations. There is no
model withdrawal, upright dwell or recovery. Maximum candidate rotation is
22.893 degrees from inversion. Original discovery leads remain recorded, but
none earns advancement through this confirmation; no controller is adopted.

The [confirmation joint-limit diagnosis](../sdk/discovery/creature_response_joint_limit_result_v2.json)
reuses the unchanged reader after 22 controls. Independent scalar recount
covers all 92 episodes, 132,480 decisions and 662,400 samples with no new worlds.
All twenty first crossings occur during zero-target braking withdrawal; the
affected joints are guarded, moving outward and receiving opposing motor
force, with none at its force cap. Maximum excursions per failing episode are
0.000551-0.001194 rad. First crossings occur at 1.913-11.813 seconds; the
original joint-limit refusals remain failures. All 66 references stay clean.

Two crossings coincide with the current forecast's exact next native step.
Both zero-target forecasts already project a joint outside a limit; their
maximum joint-speed errors are .03144 and .08693 rad/s. The other eighteen
crossings cannot be assigned that one-step timing. All twenty have torso and
distal contact, which does not isolate a cause. Zero velocity is damping, not
a position-restoring command; no remedy has been demonstrated.

The [paired trajectory component](../sdk/discovery/creature_restoring_trajectory_component_v1.json)
now passes all 291 controls and the 528-world zero-world preflight across
24 actual bodies. Its 48 staged recipes pair zero-velocity and bounded inward
withdrawal at both starts, with 144 fresh reference episodes. Withdrawal pauses
phase memory and retains the actual applied-command forecast. The compact
reader keeps response decisions and phase state alongside every native sample.

The first development attempt retains three synthetic fixture errors after
267 existing and 21 new controls passed. Correcting the fixture's canonical
quaternion conversion leaves the mechanics tolerance unchanged. All 24 new
controls now pass. Gate duration is 176.843 seconds against 129.016 for the
prior constrained search; the newly applicable existing sequence gate accounts
for 49.354 seconds, capture for 3.206 and new controls for 0.715.

The [selector component](../sdk/discovery/creature_restoring_selector_component_v1.json)
isolates the withdrawal target on the original fixed-stopping selector.
Its preflight cleared 290 controls after a scalar fixture correction.
The [native result](../sdk/discovery/creature_restoring_selector_native_result_v1.json)
replays all ten route and 80 study worlds on 753c064d. Six restore-only
bodies, one passing both arms and one passing neither meet the predeclared
progress screen. All eleven first crossings occur under zero braking.
The inward arm retained a minimum joint margin of 0.040156 radians.
Both arms have zero model failures and zero upright dwell. In every pair,
the first observed state difference preceded any effect of a changed
command. The following confirmation used new starts and paired placement.

The [fresh selector confirmation](../sdk/discovery/creature_selector_confirmation_component_v1.json)
keeps all seven prior leads. Its 300-control zero-world gate covers the
new release angles, predecessor, counterbalanced slot order and grade.
Both signs of both selectors share a four-world batch for each body.
Two fresh reference triplets complete the ten worlds per body.
The [native result](../sdk/discovery/creature_selector_confirmation_native_result_v1.json)
at bf88630e retains a preclaim network refusal and both completed owners.
All 100,800 confirmation decisions and 504,000 native samples replayed.
Five of seven paired progress leads repeated. Six of nine first joint
crossings occurred after six seconds, all nine with zero braking. No
crossing with restoration and no model failures. Every pair still differs
in state before changed targets can take effect. Zero upright dwell,
recovery or authority to adopt. Map terminal support independently.

At 85ec21f4, the [archived CPU replay](../sdk/discovery/creature_selector_cpu_result_v1.json)
retained a combined copy and vector lead after 40,320 full rows per arm.
A 35.49% median controller reduction in the eight timed blocks still needs
native comparison. The [withdrawal check](../sdk/discovery/creature_provider_boundary_result_v1.json)
retains 44 passes and four misses including two incorrectly formed resets.
The [M1 reservation](../sdk/discovery/creature_challenge_reservation_v1.json)
sealed 100 families. It supplied no trial, training or release authority.

The [provider successor](../sdk/discovery/creature_provider_boundary_result_v2.json)
at fbeb4cd0 preserved signed zero on the candidate with all reset controls
and exact matched-build comparisons. Each earlier image retains six
failures and the previous invalid reset test remains recorded. The
[comparison component](../sdk/discovery/creature_comparison_component_v1.json)
binds four independent development studies. Synthetic owners verified 152
controls for standing, 142 for limb mass, 143 for grouped readback and
318 for controller timing. Each requires a fresh route before its native
study. No policy, engine or package inherits the candidate build.

The [v1 route interruption](../sdk/discovery/creature_comparison_interruption_v1.json)
at 478efa44 followed all 152 controls. Four worlds opened. The model
replaced the transfer buffer reference before the first shared read.
All four data streams remained empty. An independent check verified 2,300
artifacts and the native job cleanup. The other thirteen contracts share
the same faulty path and were retired unlaunched.

The [v2 component](../sdk/discovery/creature_comparison_component_v2.json)
keeps the physics model and transfer buffers separate. The new controls
exercise standing, the transfer baseline and the grouped candidate through
the first observation journal with inert engine doubles. All three reproduced
the old error before the repair. The four new synthetic owners verified
155, 145, 146 and 321 controls respectively. The physical comparisons
retain the original populations, timings, controls and decision rules.

All fourteen contracts on 521e6588 are consumed. The [standing map](../sdk/discovery/creature_stand_native_result_v2.json)
closed at 20/24, with the same ten eligible starts per arm and no crossed
joint limits. All four misses lost terminal support. The [mass attempt](../sdk/discovery/creature_mass_native_result_v2.json)
verified its eight-world route and stopped four cells at the 256 MiB
stream cap. It earned no estimate. The [transfer trial](../sdk/discovery/creature_packed_readback_native_result_v2.json)
saved 5.68% and 4.30% on owner time and failed exact agreement. The
[controller trial](../sdk/discovery/creature_controller_timing_native_result_v2.json)
retains both timing pairs and each differing channel. No new default.

The [synthetic schedule](../sdk/discovery/creature_gate_schedule_result_v1.json)
measured 31.06%/30.16% gate savings and 29.85%/28.80% owner savings.
Only these successor declarations opt into two at a time for the tested prefix.
The [v3 component](../sdk/discovery/creature_comparison_component_v3.json)
requires fresh routes and all 168 standing or 166 mass checks
per owner. Grade the two standing directions together within each arm.
Report the two mass cohorts separately. The new development families
are primary. Keep the challenge, training and acceptance gates closed.

The six native contracts at f0c833e3 are consumed. [Neutral](../sdk/discovery/creature_stand_entry_native_result_v1.json)
confirmed all five earlier paired holds through twelve seconds at both
rates. Braking lost rear support on all twenty starts at those pairs.
The [earlier approaches](../sdk/discovery/creature_stand_reach_result_v1.json)
remained over 156 degrees from upright. The [mass comparison](../sdk/discovery/creature_mass_native_result_v3.json)
retained two separate 64-world blocks. Under weakness, heavier fronts won 2 pairs and lost 1 in development, then won 0 and lost 1 on fresh geometries. Neither block qualified.

The [v4 component](../sdk/discovery/creature_comparison_component_v4.json)
requires the separate compile and target delivery checks, then a fresh
route for each physical study. Require all 180 support or 181
gait checks on every respective owner. Compare the support projection
under load and retain opposing reactions. Test gait timing at fixed
simulator cost. Preserve the challenge reservation and exclude every
exposed family. No provider or engine default changes.

All five native identities on 52197379 are consumed. The [prepared result](../sdk/discovery/creature_support_entry_native_result_v1.json)
has three paired delayed leads and zero acquisitions from a mild start.
The [gait result](../sdk/discovery/creature_gait_schedule_native_result_v1.json)
retains all 120 episodes. Both arms missed both unserved weakened pairs. The six passing weakened search pairs came from body 19, already served by both controls.

The [fifth component](../sdk/discovery/creature_comparison_component_v5.json)
ran on a single publication. Keep the [numeric input check](../sdk/discovery/creature_host_numbers_v1.json)
separate from motion. Require each route and all controls before
dependent work. The prepared repeat requires 196 controls,
selector timing 347 and wider starts 192.
Check the repeated profile 27 inputs before interpreting differences in tracking or support. No native success grants adoption or training.

All ten native identities on 6f25a44b are consumed. Delayed withdrawal
held from all twelve prepared starts at 0.925 rad. The shorter planning
interval missed all four five-degree gains over the longer reference.
At 1.20 rad the wider placement gained three delayed pairs and two
immediate pairs. First motion differences preceded applied velocity
differences within the wider active comparisons. Keep all first events,
the [runtime display failure](../sdk/discovery/creature_host_numbers_result_v1.json)
and the [gait transfer panel](../sdk/discovery/creature_gait_transfer_native_result_v1.json).

The [seventh component](../sdk/discovery/creature_comparison_component_v7.json)
closed 54 standing and 156 loading starts, including separate route
checks. Delayed extension held all twelve primary placements but missed
the two-body gain requirement. Delayed preparation gained clean loading on three bodies at 1.45 rad and a terminal pair on one body at 2.10 rad. No near-inverted start finished standing. [Earlier hip acceleration](../sdk/discovery/creature_wider_approach_result_v1.json)
preceded every repeated outward crossing. Keep actuator ceilings fixed.

The [eighth comparison](../sdk/discovery/creature_comparison_component_v8.json)
closed with no paired five-degree gain in the CPU search and no new
walking pair from a longer pulse. Full [feedback](../sdk/discovery/creature_feedback_result_v1.json)
stopped before scoring. Two hosts checked setup speed after it changed.
The cause of one request read failure remains unknown. Do not count
an unstarted or invalid case as a walking loss.

[Component 31](../sdk/discovery/creature_comparison_component_v31.json)
keeps the [warning response](../sdk/discovery/creature_lean_return_result_v3.json)
on 6deb7c9e. Both signs on bodies 2 and 4 missed. On all eight
returns the first tilt came 10 to 14 commands later. Lean was
lower at twelve commands relative to 187 and still rising. Both
body 4 sign 1 returns later crossed the joint 7 angle boundary.
Neither the delay nor the early distance gain establishes safe
walking for twelve seconds.

[Component 101](../sdk/discovery/creature_comparison_component_v101.json)
closes the [rear placement test](../sdk/discovery/creature_rear_start_result_v2.json).
Unchanged 1131 stood in all 48 scored starts at 77, 80
and 83 degrees of pitch, so the nearby finding holds. It
also stood in all 16 starts at 70 degrees. None of those
64 starts crossed a joint limit or switched late. The
steepest start took the longest to settle. The shallowest
switched at command 46, one before the last allowed. An
edge could lie on either side. Both hip variants stood as
well and stay descriptive. The brake and programs 141,
135 and 222 never stood. Copies at one placement are
dependent repeats and not separate samples. Small roll
changes and walking away from the stand remain untested.

[Component 100](../sdk/discovery/creature_comparison_component_v100.json)
registers the [rear placement test](../sdk/discovery/creature_rear_start_design_v2.json)
after the [second set of rear stands](../sdk/discovery/creature_front_response_result_v4.json).
Keep program 1131, the body, the roll and the standing
rule. Change only the starting pitch. Starts at 77, 80
and 83 degrees on both sides must all stand for the
nearby finding. Starts at 70 degrees look for an edge
and never change that finding. An ungraded pilot runs
first. Its two original sides must land and switch on
time. A late switch at a new pitch is recorded and does
not stop the test. No earlier start supplies a grade.

[Component 99](../sdk/discovery/creature_comparison_component_v99.json)
records a [second Jolt comparison](../sdk/discovery/creature_jolt_lean_result_v3.json).
The pause and gradual return met the rule on all
eight target pairs at 520 and 1,440 commands. Both
alternatives preserved the 24 other pairs. The extra
knee correction again lost four opening 7 starts at
boundary 1,214. The eight targets cover
two situations, each on two builds with two copies.
All 64 pair summaries matched the earlier study. Stock effort remains unknown. This
repeats the combined response on the same starts.

[Component 98](../sdk/discovery/creature_comparison_component_v98.json)
registers [fresh Jolt starts](../sdk/discovery/creature_jolt_lean_design_v3.json)
after the [pause protected forward travel](../sdk/discovery/creature_jolt_lean_result_v2.json)
on both negative body 2 cases. Require the original
warning, pause, rise, measured eligibility and forward
travel in both windows. Keep all 24 guard pairs for each
change. Only the pause without a knee change can repeat
the earlier lead. The earlier starts supply no grades.

[Component 97](../sdk/discovery/creature_comparison_component_v97.json)
records an [independent repeat](../sdk/discovery/creature_front_response_result_v4.json)
of the [earlier rear stands](../sdk/discovery/creature_front_response_result_v2.json).
Both unchanged copies of 1131 stood in all four turns on
each rear roll. Neither copy stood on any of the other
three placements. The two hip changes tied the stand
count. Their motor values differed from both copies
well before the intervention. Preserve the 160 grades
from this panel separately from the ungraded pilot and
the [earlier interruption](../sdk/discovery/creature_front_response_failure_v3.json).
This result covers the two prepared rear rolls only.

[Component 96](../sdk/discovery/creature_comparison_component_v96.json)
allows [longer recording and replay](../sdk/discovery/creature_front_response_design_v4.json)
after the [interrupted second group](../sdk/discovery/creature_front_response_failure_v3.json).
The new pilot must clear the original checks. Keep both
unchanged 1131 copies in their original slots, both
front hip changes and all other controls. Require all
sixteen rear stands across the two complete groups.
The interrupted comparison contributes no grades.

[Component 95](../sdk/discovery/creature_comparison_component_v95.json)
accounts for [two full Rapier cycles](../sdk/discovery/creature_wave_speed_result_v1.json)
after the opening. Slow forward travel cost the immediate
rise about 20.6 cm per cycle. Replacing reverse samples
with command speed still left all sixteen cycles short.
The last quarter accounted for the largest loss under
all three schedules. Keep the opening fixed and test
the continuing stride on fresh starts.

[Component 94](../sdk/discovery/creature_comparison_component_v94.json)
records the [pause and gradual return on Jolt](../sdk/discovery/creature_jolt_lean_result_v2.json).
On the negative offset of body 2, both programs
recovered on both copies and builds. All eight pairs
met the rule at 520 and 1,440 commands. The extra
knee correction lost four opening 7 starts at boundary
1,214. Each response preserved the other 24 pairs.
Keep the later body 4 hip crossing separate. This lead
needs fresh confirmation. Stock effort is unknown.

[Component 93](../sdk/discovery/creature_comparison_component_v93.json)
registers [two brief Jolt responses](../sdk/discovery/creature_jolt_lean_design_v2.json).
The earlier projection gave half a second of notice
on eight recorded losses. Compare a pause in the
wave with the same pause and a knee correction.
Check both against unchanged motion. Require the
correction to reach a knee first. The other starts
must remain identical on each build. Stock effort
remains unknown.

[Component 92](../sdk/discovery/creature_comparison_component_v92.json)
retains the [standing repeat](../sdk/discovery/creature_front_response_failure_v3.json)
through a timeout in the second group. Both readings
found 168 full captures including the forty ungraded
pilot starts. Four more have 767 commands each and
28 never opened. The missing final audit prevents a
decision on either group. Preserve the earlier observation
of sixteen stands. Any repeat needs new starts throughout.

[Component 91](../sdk/discovery/creature_comparison_component_v91.json)
requires [fresh starts on both rear rolls](../sdk/discovery/creature_front_response_design_v3.json)
after the [earlier standing observation](../sdk/discovery/creature_front_response_result_v2.json).
Program 1131 must stand on all sixteen unchanged starts
there. Keep all five placements, every slot, both hip
changes and the earlier directional test. A regression read
of an older pilot cannot admit a new scored start.

[Component 90](../sdk/discovery/creature_comparison_component_v90.json)
uses [12,496 archived observations](../sdk/discovery/creature_jolt_support_result_v1.json).
A 24-command tilt projection gave 60 commands of notice
before each early tilt on body 2. It stayed quiet on all
24 other starts in the early window. The angle and support
cue triggered on twelve of them. The two builds still give
separate measurements. Stock effort remains unknown.
This selects a warning for a new comparison. No intervention
or change of grade follows from the archive read.

[Component 89](../sdk/discovery/creature_comparison_component_v89.json)
closes the [fresh Rapier comparison](../sdk/discovery/creature_wave_ramp_result_v3.json).
Both gradual rises retained their gains in every exposed
condition. Starting at the warning won all eight pairs
again. The [two archive reads](../sdk/discovery/creature_wave_timing_result_v2.json)
found complete agreement on all 24 histories. The mean
advantage over waiting grew from 15.93 cm to 16.21 cm
between 12 and 18 seconds. Continuing speed is still open.

[Component 88](../sdk/discovery/creature_comparison_component_v88.json)
requires a [new Rapier pilot and panel](../sdk/discovery/creature_wave_ramp_v3.json)
on the same four exposed conditions as the
[first comparison](../sdk/discovery/creature_wave_ramp_result_v2.json).
Use the original scoring rule and compare every input,
command, monitor and measured state across the two panels.
A repeated preference and an exact trajectory match have
separate decisions. No physical result is added here.

[Component 87](../sdk/discovery/creature_comparison_component_v87.json)
records [32 terminal stands](../sdk/discovery/creature_front_response_result_v2.json)
on two prepared rear rolls. Both unchanged copies of 1131
stood in every turn. Each front hip direction also stood.
The first standing sample for 1131 came at solve 1,416
to 1,421, beyond the earlier 1,320-solve screen.
Each changed comparison already differed before the
trigger on those rolls. Keep the unchanged controller
for fresh confirmation. Three other placements missed.
There is no isolated gain or general recovery claim.

[Component 86](../sdk/discovery/creature_comparison_component_v86.json)
binds [three new roles](../sdk/discovery/creature_front_response_design_v2.json)
for front hip placement. The [earlier pilot](../sdk/discovery/creature_front_response_failure_v1.json)
remains ungraded. Its forty records agreed under the
repaired reader on this source. Preserve the original
five poses and all controls. Require both directions
to reach the motors in the new pilot before comparing
standing outcomes.

[Component 85](../sdk/discovery/creature_comparison_component_v85.json)
records [two unsuccessful Jolt responses](../sdk/discovery/creature_jolt_lean_result_v1.json).
The warning gave 39 or 42 commands of notice. Changing
the program then moved the first tilt by seven commands
earlier to eight later. All 16 affected comparisons still
failed. All 48 protected comparisons matched their
controls, including the body 4 failure that began with
the rear left hip. Keep the builds separate. The stock
build lacked measured effort.

[Component 84](../sdk/discovery/creature_comparison_component_v84.json)
binds a [new Jolt comparison](../sdk/discovery/creature_jolt_lean_v1.json) on the
[two earlier signed bodies](../sdk/discovery/creature_stride_transfer_result_v1.json). Check
whether changing the stride on a sustained lean can avert
the first loss on the negative offset of body 2. Keep both
builds, all three histories per starting program and the
original protection rules. The pilot and comparison remain
unopened here.

[Component 83](../sdk/discovery/creature_comparison_component_v83.json)
records [two successful gradual returns](../sdk/discovery/creature_wave_ramp_result_v2.json)
on four exposed Rapier conditions. Starting on the warning
beat waiting 32 commands on both copies of every condition.
The mean lead over opening 7 from the two-second boundary
was 36.1 cm at eighteen seconds for the earlier ramp and
19.9 cm for the delayed one. The [paired histories](../sdk/discovery/creature_wave_timing_result_v1.json)
place most of that difference in the return to walking.
The earlier [abrupt return](../sdk/discovery/creature_wave_tail_result_v1.json)
still failed. Require fresh confirmation and keep Jolt
response timing and front hip placement separate.

[Component 82](../sdk/discovery/creature_comparison_component_v82.json)
retains the [failed pilot](../sdk/discovery/creature_wave_ramp_failure_v1.json)
and binds [two new roles](../sdk/discovery/creature_wave_ramp_v2.json).
A contained diagnostic compared the six original recordings
in serial and in four partitions and rejected a changed grade.
The new comparison keeps both ramp schedules, all thresholds
and the eighteen-second duration. No fresh motion is reported
at this checkpoint.

[Component 81](../sdk/discovery/creature_comparison_component_v81.json)
retains [forty complete starts](../sdk/discovery/creature_front_response_failure_v1.json)
and the first failed review. The [repaired reader](../sdk/discovery/creature_front_response_clock_result_v1.json)
reconstructed the records exactly. The fault affected the
same alignment gain in three views of each start. All
160 scored starts were withheld. Neither direction has
a standing result. Use the old recordings as regression
cases and require fresh pilot agreement.

[Component 80](../sdk/discovery/creature_comparison_component_v80.json)
binds the [front hip test](../sdk/discovery/creature_front_response_design_v1.json)
on five placements. Each adjustment has two unchanged copies
of program 1131 for comparison. Separate the measured ending,
eligibility and attribution. A directional lead needs all eight
comparisons across the two exact rear sides and fresh
confirmation. No new motion was measured at registration.

[Component 79](../sdk/discovery/creature_comparison_component_v79.json)
checks [both directions on the recorded approach](../sdk/discovery/creature_front_approach_result_v1.json)
to the first four-foot load on program 1131. Both directions changed modeled effort on both front hips for eleven complete commands before touchdown.
Both signs merit a fresh comparison with two unchanged
copies and the four earlier controls. The impulses cannot tell us
which direction lands better. Check delivery on both sides
and keep every miss.
The [separate alarm check](../sdk/discovery/creature_transfer_warning_result_v3.json)
read the 64 earlier walks. The speed alarm preceded all eight Rapier tilts. The earliest Jolt losses came before it could fire.

[Component 78](../sdk/discovery/creature_comparison_component_v78.json)
keeps [six ungraded Rapier starts](../sdk/discovery/creature_wave_ramp_failure_v1.json).
All four workers needed a scoring function the reader failed
to expose. Two [separate readings](../sdk/discovery/creature_wave_ramp_replay_stop_result_v1.json)
matched the original requests, replies and consumption hashes.
Retain the failed audit. Require a new pilot after testing
both scoring durations on recorded inputs.

[Component 77](../sdk/discovery/creature_comparison_component_v77.json)
keeps the 64-command ramp and changes when it starts.
The [new schedules](../sdk/discovery/creature_wave_ramp_v1.json)
use the same warning, both signed starts and opening 7.
A six-start pilot must demonstrate delivery on both signs.
Keep the 24 scored starts separate. Compare both unchanged
controls with their earlier eighteen seconds and inspect
the first real response at the warning. No standing or
continuous propulsion claim follows from the design.

[Component 76](../sdk/discovery/creature_comparison_component_v76.json)
reconstructs the [rear hip and ground impulses](../sdk/discovery/creature_rear_catch_result_v1.json)
for program 1131. Pitch dominated all six loaded solves. The two rear hips were at the torque limit on all 40 solves with changed targets. The proposed correction added zero braking effort. This is one selected observation.
The measured trajectory supplies all commands and states.
The cue first appeared at command 169. Through command 176
the proposed velocities changed, but both rear hips were
already producing -5.94 N m on every affected solve from
846 through 885. From commands 177 through 182 both schedules
requested -3.5 rad/s on both hips. At command 183 the speed
was below the threshold. The one permitted activation ended.

By command 240 the hips were below the torque limit again.
Command 240 saw only rear feet. Command 241 saw all four.
Command 242 saw only fronts. At solve 1,205 the front feet
carried 216.30 N together and the rear feet 51.75 N. At solve
1,210 those totals were 172.96 N and 17.16 N. The next solve
lost both rear loads. Speed first passed the limit after that
loss at 1,214, with both front feet still loaded.

Skip this correction. Test how the legs take the front load.
An adjustment that waits for all four feet has just one
observed command opportunity on this path. A change in foot
placement during approach could act sooner. Test effective
delivery before crediting either idea.

[Component 75](../sdk/discovery/creature_comparison_component_v75.json)
records the [Jolt placements](../sdk/discovery/creature_jolt_landing_result_v3.json)
and the [matched histories](../sdk/discovery/creature_jolt_comparison_result_v3.json).
The three target engines repeated the same twelve prepared
landing gains selected on Warp. All 120 starts of the three
selected programs stayed within the joint limits. The torso
still carried load throughout the last 181 solves on body 19.
Neither body loaded all four feet together on any of those
solves. These drops leave the standing problem open.

Body 19 carried load on its torso in all 10,860 selected late
samples. On body 1 the torso carried none. At least one upper
leg carried load throughout that window on body 1 in Warp,
CPU MuJoCo and Rapier. In Jolt an upper leg carried load on
836 of 2,172 such solves, only distal links carried load on
1,316, and 20 had no load. Jolt reported torso contact on
every one of those solves. Counting contact alone would have
misidentified the support.

The shared gain is a change in orientation from a prepared
drop on two exposed bodies. The size of the gain depends on
the control. Two original strokes on body 1 at exact side
also disagreed on joint limits. Keep each implementation's
measurements and vetoes. The comparison establishes neither
solver equivalence nor recovery after a disturbance. Use the
separate six solves of four-foot support in program 1131 to
choose the next motion to test.

[Component 74](../sdk/discovery/creature_comparison_component_v74.json)
sets the [isolated Jolt project](../sdk/discovery/creature_jolt_landing_design_v3.json)
to request fresh contact detection. The level plane, every floor
limit, all 264 commands and the four placements stay fixed.
Retire both earlier pilots. An interrupted exchange must stop
the world and cannot issue a result. The [new roles](../sdk/discovery/creature_jolt_landing_v3.json)
require all 16 ungraded starts and independent replay before
any of the 56 scored starts. The preflight supplied no motion
or performance result.

[Component 73](../sdk/discovery/creature_comparison_component_v73.json)
records the [second invalid Jolt brake](../sdk/discovery/creature_jolt_floor_stop_result_v2.json).
On both floors the torso first carried load on solve 19. A point
on the upper front left leg failed the floor direction check one
solve later. The direction closely follows the rotation of that
leg. Neither recording shows whether Jolt reused the contact.
The plane run also logged an assertion in a destructor on shutdown.
Keep both results invalid. Change only contact reuse during the
drop, check shutdown separately and keep all scored starts sealed
until a complete pilot and independent replay agree.

[Component 72](../sdk/discovery/creature_comparison_component_v72.json)
fixes a [level plane](../sdk/discovery/creature_jolt_landing_design_v2.json)
at Y=0 for the new Jolt pilot. The [first pilot](../sdk/discovery/creature_jolt_floor_stop_result_v1.json)
remains invalid. Both readers check the equation and both transforms
at reset. They retain the original direction and height checks on
every measured point. Verify the same four placements, the signed
motor commands and the first load before comparing the twelve
program and placement pairs across hosts. The new
[plan](../sdk/discovery/creature_jolt_landing_v2.json) supplies
no physical result.

[Component 71](../sdk/discovery/creature_comparison_component_v71.json)
records one [invalid Jolt start](../sdk/discovery/creature_jolt_floor_stop_result_v1.json).
Two readers verified four brake commands and 160 measured motor
applications. The first positive impulse was on the torso at solve
19. A different contact, on the upper front left leg, failed the
direction check one step later. All 52 reported points count even
when their impulse is zero. Neither the pilot nor the scored panel
can be reused. Test an analytical plane under fresh identities and
keep the complete contact check.

[Component 70](../sdk/discovery/creature_comparison_component_v70.json)
freezes the [Jolt transfer](../sdk/discovery/creature_jolt_landing_v1.json)
of three leg movements on two exposed bodies.
The Jolt reader checks actual motor effort and records detection
frames alongside solved contacts. It checks the impulse acting on
the moving side once for each ground point.
Both schedules passed 2,711 checks each without a physical start.
A successful rehearsal is still required before scoring. The
[earlier result](../sdk/discovery/creature_rapier_landing_result_v2.json)
has its own measurements and remains unchanged.

[Component 69](../sdk/discovery/creature_comparison_component_v69.json)
records the [Rapier placements](../sdk/discovery/creature_rapier_landing_result_v2.json)
and the [matched histories](../sdk/discovery/creature_rapier_comparison_result_v2.json).
Rapier repeated all twelve improvements seen in CPU MuJoCo
and Warp. All three movements passed twice on each of four
starting positions. The smallest lead over the best control
was 0.02071 on body 1 near side. A minimum near 0.45 on a
scale where one means upright still leaves a large tilt.

The landing gain held across these three implementations.
The motions differed before impact and the control margins
varied by body. Measure the same cases on metered Jolt and
check whether any late improvement still relies on the torso
or upper links bearing weight. Keep standing and entry after
a disturbance separate.

[Component 68](../sdk/discovery/creature_comparison_component_v68.json)
fixes the [second Rapier pilot](../sdk/discovery/creature_rapier_landing_v2.json)
to a level half-space. Both schedules passed the static checks.
The first pilot stays invalid. Check every selected point
against the original limits through all 1,320 solves of each
new start. Require the full pilot and its independent read
before measuring the three programs on four placements.
No landing was scored in this step.

[Component 67](../sdk/discovery/creature_comparison_component_v67.json)
records one [invalid Rapier start](../sdk/discovery/creature_rapier_floor_stop_result_v1.json).
The native child completed 1,320 steps. Two reads traced the
first refusal to a floor normal on the front right lower leg
at solve 93. Of 5,812 points the solver selected, 83 failed
the direction check and none failed the height check. No grade
was possible. Retire both roles. Keep the CPU and Warp
observations separate and try an analytical floor with the
same measurement limits.

[Component 66](../sdk/discovery/creature_comparison_component_v66.json)
freezes the [Rapier transfer](../sdk/discovery/creature_rapier_landing_v1.json)
of three leg movements on two exposed bodies.
The Rapier reader distinguishes a tracked contact from a point
the solver used during this step. It records the incoming normal
multiplier and removes it once when estimating current impulse.
Both schedules passed 2,576 checks each without a physical start.
A successful rehearsal is still required before scoring. The
[earlier result](../sdk/discovery/creature_cpu_landing_result_v1.json)
has its own measurements and remains unchanged.

[Component 65](../sdk/discovery/creature_comparison_component_v65.json)
records the [CPU MuJoCo placements](../sdk/discovery/creature_cpu_landing_result_v1.json)
and the [matched histories](../sdk/discovery/creature_landing_transfer_result_v1.json).
All three selected movements repeated the late alignment gain
on each of the four starting positions. Both CPU copies passed
in every case. The smallest lead over the strongest control
was 0.19047 on a scale where one is upright.

The switch improved a short prepared landing on two exposed
bodies. A minimum near 0.48 still leaves considerable tilt.
Check Rapier and Jolt separately before making any wider
claim. Keep the longer standing test of movement 1131 separate.

[Component 64](../sdk/discovery/creature_comparison_component_v64.json)
freezes the [CPU MuJoCo comparison](../sdk/discovery/creature_cpu_landing_v1.json)
of the [three repeated placements](../sdk/discovery/creature_landing_repeat_result_v2.json).
The controller reproduced the original target velocities at every
archived input. Earlier CPU records exercised the motion checks down
to the final solve. These checks leave delivery in a new world and
transfer of the twelve measured gains open.

[Component 63](../sdk/discovery/creature_comparison_component_v63.json)
closes the [18-second Rapier panel](../sdk/discovery/creature_wave_tail_result_v1.json).
The pause and ramp advanced in both extra periods and beat opening 7
on four exposed body and sign cases. Mean leads at twelve, fifteen
and eighteen seconds were 0.19535, 0.19507 and 0.19855 m.
All immediate returns tipped and touched down on the torso.
Six later crossed a rear knee limit. Only 18 of 24 passed delivery.
The [ordering of events](../sdk/discovery/creature_wave_persistence_result_v1.json)
leaves the case gains intact. Neither arm passed the panel rule.
Keep the failed comparison and test ramp timing separately.

[Component 62](../sdk/discovery/creature_comparison_component_v62.json)
compares [two ways to leave the fast stride](../sdk/discovery/creature_wave_tail_v1.json).
At the same speed warning, return immediately to the ordinary wave
or use the 32-command pause and 64-command ramp. Test each against
both copies of opening 7 on the same two bodies and signed starts.
Require a lead and positive travel through each added period.
Recheck the first difference before assigning a preference. The
[earlier result](../sdk/discovery/creature_response_repetition_result_v1.json)
ends at twelve seconds. Carry no claim to another engine or body.

[Component 61](../sdk/discovery/creature_comparison_component_v61.json)
reports [four repeated gains](../sdk/discovery/creature_neutral_return_result_v4.json)
through twelve seconds on this Rapier build. Reordering the
starts preserved the [same 24 histories](../sdk/discovery/creature_response_repetition_result_v1.json).
The response averaged 1.38264 m in the last ten seconds against
1.18728 m for opening 7. All eight unchanged strides tipped.
The lead developed before the warning. After it the response
advanced only 0.07825 m against 0.34033 m for opening 7.
Keep the result scoped to two exposed bodies and both initial
velocity signs. Compare the amplitude schedule against an
immediate change and test two further wave periods before
considering any transfer. No automatic adoption or qualification.

[Component 60](../sdk/discovery/creature_comparison_component_v60.json)
keeps the [Rapier comparison](../sdk/discovery/creature_neutral_return_result_v3.json)
fixed while changing the order of fresh starts. The
[response](../sdk/discovery/creature_neutral_return_design_v4.json)
interrupts the lateral wave for 32 commands and restores
it over 64. Keep the same phase and observations, the
same exposure and the two unchanged controls. No scored
start can use an earlier pilot. Check all four cases
twice through the last observation before interpreting
any gain. The [standing review](../sdk/discovery/creature_landing_dwell_result_v1.json)
covers separate prepared starts. No new engine evidence
or release claim follows from these checks.

[Component 59](../sdk/discovery/creature_comparison_component_v59.json)
confirms [1072, 1000 and 1144](../sdk/discovery/creature_landing_repeat_result_v2.json)
on four prepared Warp poses. Each had 16 clean finishes
across the four batch positions. The lowest alignment
in the final window was at least 0.19046 above the best
control on the same pose. Every [first change](../sdk/discovery/creature_landing_repetition_drift_result_v1.json)
repeated at its earlier command. No selected start entered
stance. The [standing review](../sdk/discovery/creature_landing_dwell_result_v1.json)
found no fully successful sample across 1,152 histories.
One other program on one pose held four loaded feet for
six solves. Rotation was too fast throughout those six.
Keep that lead separate from the three repeated gains,
from the [invalid pilot](../sdk/discovery/creature_landing_repeat_result_v1.json)
and from any test of entry after a fall.

[Component 58b](../sdk/discovery/creature_comparison_component_v58b.json)
keeps the [first repeat pilot](../sdk/discovery/creature_landing_repeat_result_v1.json)
invalid. All 32 starts ran. The owner called a missing
coverage function after the independent native audit and
before its final source check. None of 128 scored starts
ran. The [successor](../sdk/discovery/creature_landing_repeat_design_v2.json)
restores that entrypoint and gives both roles new claims.
On archived inputs the new dispatcher recovered the
recorded motion checks. It also rejected the old pilot
as a prerequisite. Keep all three selected codes and
their unchanged controls. Only fresh motion and a new
independent review can admit the scored comparison.

[Component 58](../sdk/discovery/creature_comparison_component_v58.json)
holds the [screening order](../sdk/discovery/creature_pitch_landing_result_v1.json)
fixed. The [repeat design](../sdk/discovery/creature_landing_repeat_design_v1.json)
tests 1072, 1000 and 1144 on the same two bodies and four poses. The
pilot exercises both signs of pitch and both roll choices.
An independent check must verify all 16 early changes and
all four brakes. A separate comparison assigns each program
to all four positions. It compares every start with fresh
controls. A single missed finish blocks confirmation. Keep
each earlier refusal and every new result. A prepared drop
cannot show how the body reaches the starting pose.

[Component 57](../sdk/discovery/creature_comparison_component_v57.json)
records [1,024 scored starts](../sdk/discovery/creature_pitch_landing_result_v1.json)
after 32 ungraded starts. All 864 switches reached the motors.
Of 216 programs, 27 finished all four poses. All 27 used a
near hip target of -0.7 and a near knee target of zero in
normalized units. The original strokes, switch levels and
opposite hip targets varied. The first three finished with
a worst vertical alignment of about 0.428, where 1 is fully
upright. Repeat 1072, 1000 and 1144 against fresh controls
in all positions. The [event reconstruction](../sdk/discovery/creature_landing_divergence_result_v1.json)
keeps departures before delivery separate from later changes.
Of 20 starts that reached stance, 18 crossed a hip limit
later. Two clean starts on a single prepared pose do not
establish standing, entry or transfer.

[Component 56](../sdk/discovery/creature_comparison_component_v56.json)
prepares a [single change in approach](../sdk/discovery/creature_pitch_landing_design_v1.json)
during the ascent from an 80 degree drop. Two calculations check
the original and alternative commands against 48 recorded starts.
That comparison never advances the solver. Keep the same source and
runtime through the pilot, independent read and all four panels.
Compare the new programs with fresh brakes and unchanged strokes.
Require a separate repeated study before any confirmation. Entry
from an external push remains a separate question.

[Component 55](../sdk/discovery/creature_comparison_component_v55.json)
records the [neutral response](../sdk/discovery/creature_neutral_return_result_v3.json)
on Rapier bodies 2 and 4. The six ungraded starts and independent
review passed the scoring prerequisite. The 24 fresh starts
retained both signs and both orders. Both controls reproduced
all earlier grades. Every signed input reached the host.
All eight interrupted starts remained eligible, regained
forward displacement after the ramp and finished ahead of both
matching opening controls. Every uninterrupted stride tipped.

The [two event readings](../sdk/discovery/creature_response_sequence_result_v1.json)
agree on 34,584 boundaries. The feet first differed four to
six steps after the alert. Rear left contact remained present
on every responding start. The mean gain over opening 7 was
0.195 m over the scored interval. After the alert the response
lost relative distance to that opening. Require fresh twelve-second
confirmation, then measure persistence and isolate the change
before considering transfer. Both repetitions use the same
four exposed pairs. Keep the recovery and entry claims separate.

[Component 54](../sdk/discovery/creature_comparison_component_v54.json)
traces a [second interruption](../sdk/discovery/creature_neutral_return_result_v2.json)
to the check between a verified pilot and the scored comparison.
All six fresh starts passed. The two responses began at command
1,098. The serial and partitioned readings matched the old
archive diagnostic. The shared verifier requested the pilot
roster without a role. The study required an explicit role.
All 24 scored starts remain withheld.

The [corrected handoff](../sdk/discovery/creature_neutral_return_design_v3.json)
uses the six pilot starts by default. The original files passed
a separate archival check. Neither earlier receipt can authorize
fresh scoring. Require the [new pilot](../sdk/discovery/creature_neutral_return_v3.json),
replay and handoff on the same publication. The signed controller,
response and scoring rules remain unchanged.

[Component 53](../sdk/discovery/creature_comparison_component_v53.json)
keeps the [first pilot](../sdk/discovery/creature_neutral_return_result_v1.json)
invalid. All six starts finished. The partitioned reader expected
145 commands for a pilot with 1,200. All four partitions stopped.
The same error affected the serial path. The repaired paths
agree on the 7,200 commands and 7,206 recorded states, including
the terminal boundaries. The original 24 slots remain withheld.
Keep the [same physical comparison](../sdk/discovery/creature_neutral_return_design_v2.json)
and the same controller. Require the [fresh pilot](../sdk/discovery/creature_neutral_return_v2.json)
and both independent readings on one publication before scoring.

[Component 52](../sdk/discovery/creature_comparison_component_v52.json)
opens a [Rapier response](../sdk/discovery/creature_neutral_return_design_v1.json)
to the [measured speed loss](../sdk/discovery/creature_cycle_watch_result_v2.json).
Two historical pilot strides and eight scored strides
provided 13,920 recorded inputs. Replaying 97 alternative
commands per stride changed a motor word at every alarm.
The recorded states and controller memories stay fixed for
that comparison. Both synthetic roles passed their gates.
Keep the controller image, feedback, global clocks and
limits. Interrupt the stride once, set the original wave
amplitude to zero for 32 commands and restore it over 64.
Require the [six fresh pilot starts](../sdk/discovery/creature_neutral_return_v1.json)
and independent review before the 24 scored starts. Keep
the [eligibility warnings on other images](../sdk/discovery/creature_cycle_transfer_result_v1.json)
and the [prepared drop results](../sdk/discovery/creature_pitch_duration_result_v1.json)
separate. No new physical or transfer claim follows.

[Component 51](../sdk/discovery/creature_comparison_component_v51.json)
follows the [prepared rise](../sdk/discovery/creature_pitch_duration_result_v1.json)
for six more cycles. Both physical roles and their independent
readers agreed. All 48 steep active starts gained more alignment
after 0.4 seconds, peaked between 0.488 and 0.844 seconds
and fell. The [pitch loss](../sdk/discovery/creature_peak_support_result_v1.json)
began before the next change in load-bearing parts. The
[first warning read](../sdk/discovery/creature_duration_margin_result_v1.json)
stopped before writing its first forecast. The
[corrected comparison](../sdk/discovery/creature_duration_margin_result_v2.json)
found 52 first hip crossings in 128 scored starts. Projecting
the delivered velocity missed them all. Projecting measured
velocity over one command got 48 first alerts in time and
four early. No measured alert occurred on a clean start.
The [optimistic bound](../sdk/discovery/creature_upright_moment_result_v1.json)
and the [friction calculation](../sdk/discovery/creature_friction_reserve_result_v1.json)
leave actual command delivery open. Preserve the preparation
and entry distinction. Next test the separate [Rapier speed cue](../sdk/discovery/creature_cycle_watch_result_v2.json)
with a change in stance and swing. No release decision.

[Component 50](../sdk/discovery/creature_comparison_component_v50.json)
preserves the [two starting pitches](../sdk/discovery/creature_end_pitch_result_v1.json),
the brake and all three active programs. The [new design](../sdk/discovery/creature_pitch_duration_design_v1.json)
runs to solve 1320. It keeps the original solves 120 to 240
separate from 240 to 1320 and checks the final cycle against
each start at solve 240. A later joint violation vetoes the
long result and leaves the short record intact. Both synthetic
roles passed 747 checks each and independent review. Verify
the pilot and its full replay before scoring. A prepared rise
cannot establish recovery from a push or return to walking.

[Component 49](../sdk/discovery/creature_comparison_component_v49.json)
closes the [second Rapier observer](../sdk/discovery/creature_cycle_watch_result_v2.json).
The eight ungraded starts passed full replay. The 32 scored
starts reproduced every earlier motion decision and all
four late knee vetoes. The [paired records](../sdk/discovery/creature_passive_comparison_result_v2.json)
agreed on all 55,720 requests and 55,680 replies after checking
each digest chain and accounting for the run identities.
Speed gave 49 to 55 commands of notice on every stride and
stayed quiet on every control. Angle alone and both cues
together were late. The combined delivery rule remains false.
The [backward motion](../sdk/discovery/creature_warning_window_result_v1.json)
had already begun. Neither [mass projection](../sdk/discovery/creature_cue_footprint_result_v1.json)
remained inside the reported contacts for twelve commands
after the alert. Test a distinct response after verifying
its actual motor effect. On [earlier signed records](../sdk/discovery/creature_cycle_transfer_result_v1.json)
the cue also fired on four of eight clean CPU MuJoCo
continuations and all ten eligible instrumented Jolt
walks. Each Jolt build had four tilt losses before the
sensor could warn. Keep the response on Rapier. Keep
the duration of the
[prepared rise](../sdk/discovery/creature_end_pitch_result_v1.json)
as the next separate question.

[Component 48](../sdk/discovery/creature_comparison_component_v48.json)
retains the [interruption](../sdk/discovery/creature_cycle_watch_interruption_result_v1.json).
One of eight pilot walks supplied all 1,201 requests and
1,200 motor replies. The completed walk grader rejected the
first plan with its reach packet. Seven starts remained unused
and the 32 scored walks were withheld. There was no grade.
The [new plan](../sdk/discovery/creature_cycle_watch_v2.json)
keeps the original motor image, thresholds and signed inputs.
Both synthetic rosters passed 1,209 checks. The new grader
reopened the rejected stream and recovered every observation
and decision on all 40 earlier walks. The four earlier knee
vetoes still stand. Require the fresh eight before 32 sequence
and independent review at both stops.

[Component 47](../sdk/discovery/creature_comparison_component_v47.json)
adds a [passive warning](../sdk/discovery/creature_cycle_watch_v1.json)
to the [Rapier comparison](../sdk/discovery/creature_reach_return_result_v1.json).
The four motor programs stay fixed. Both synthetic rosters
passed 1,193 checks and 103 adapter controls per packet.
The new observer and its independent reader agreed across
all 55,680 historical commands and 40 terminal boundaries.
A first long replay stopped when it expected the timing result
to override four later delivery vetoes. The next reproduced all
32 journals and preserved the combined failure. Run eight
ungraded starts from the clean publication. Require
the complete route and matching serial and partitioned reads
before the 32 scored starts. A useful alert leaves the original
walk grades unchanged.

[Component 46](../sdk/discovery/creature_comparison_component_v46.json)
records [160 fresh Warp starts](../sdk/discovery/creature_end_pitch_result_v1.json).
The 32 pilot starts stayed outside the score. All 96 scored
active starts passed the joint and contact checks and beat
the strongest same-pitch brake. Eight shallow brakes crossed a
joint limit. All 48 steep active starts sustained a positive
gain and exceeded the best corresponding shallow floor.
Only 24 cleared the initial reference throughout solves 120
to 240. The [turn](../sdk/discovery/creature_pitch_turn_result_v1.json)
continued after favorable leverage ended. [All crossed](../sdk/discovery/creature_pitch_crossing_result_v1.json)
by solve 168. Keep the original miss and test the duration
of this gain separately. Check the Rapier warning on new walks.

[Component 45](../sdk/discovery/creature_comparison_component_v45.json)
keeps the original motions and tests the [new starting pitch](../sdk/discovery/creature_end_pitch_design_v1.json).
Both synthetic roles passed 666 checks and a separate schedule
review. Require the first brake load on the torso on two
steeper front drops and on the upper leg on the other six
drops. After all 32 pilot starts and their separate review,
compare all 128 fresh starts. Require joint safety, a sustained
gain above every same-pitch brake and an absolute advantage over
both the initial and late reference values. No physical claim
follows from a projected lever.

[Component 44](../sdk/discovery/creature_comparison_component_v44.json)
closes the [repeated comparison](../sdk/discovery/creature_tuck_repeat_result_v1.json)
on two Warp bodies. The complete replay covers 3,840 commands
and 19,200 solver samples across the ungraded pilot and scored
starts. All three programs stayed joint clean and lost less
vertical alignment than the best matching brake. At 1.45 rad
all eight brakes crossed the selected hip limit again. All 64
late minima occurred at the last solve. No program sustained
an upward gain.

The [geometric study](../sdk/discovery/creature_end_support_result_v1.json)
suggests testing 80 degrees of pitch against 20. The [fixed
lag speed rule](../sdk/discovery/creature_cycle_loss_result_v1.json)
flagged every stable opening on Rapier. The [matched lag](../sdk/discovery/creature_own_period_result_v1.json)
removed those alerts and kept all eight early warnings on
unchanged stride 187. These studies revisit recorded paths.
Require new motion and preserve the separate engine claims.

[Component 43](../sdk/discovery/creature_comparison_component_v43.json)
freezes [fresh starts for the selected programs](../sdk/discovery/creature_tuck_repeat_design_v1.json).
Both roles passed 586 controls and the independent schedule
reconstruction. Require all 16 pilot starts before 64 scored
starts. Rotate the brake and three fixed programs through the
four positions in each batch. Keep every raw brake, including
joint vetoes, and the original positive minimum and margin
tests. Report repeated safety, smaller losses and sustained
gain separately. The earlier search remains a miss.

[Component 42](../sdk/discovery/creature_comparison_component_v42.json)
closes all five [prepared motion roles](../sdk/discovery/creature_tuck_motion_result_v1.json)
on one Warp publication. Two readers agree on 49,920 commands,
249,600 solver samples and the complete order of 243 programs.
The sixteen route starts are ungraded. All 972 active scored starts
stayed within the joint limits. At 1.45 rad all 26 scored brakes
crossed a hip limit. The first crossings occurred at solve 163 on
body 19 and 152 on body 1. Every late minimum occurred at solve 240.
No start sustained an upward gain. Repeat 141, 135 and 222 against
fresh brakes before carrying any relative effect forward.

In the [rotation study](../sdk/discovery/creature_tuck_axes_result_v1.json)
the first inward rate loss usually followed the shift in load.
On a separate set of [eight Rapier approaches](../sdk/discovery/creature_approach_speed_result_v1.json)
a common forward change within 0.20 m/s could not bring the
projected mass into support across the full window, even with
optimistic rear left placement. Both calculations use retained
streams. No acquisition, transfer or release claim changes.

[Component 41](../sdk/discovery/creature_comparison_component_v41.json)
binds four ordinary prepared poses for a [coordinated stroke search](../sdk/discovery/creature_tuck_motion_design_v1.json).
Keep the original model and braking policy. Across the 243 active
programs, vary the signs of three free hips, the knee bends
and the stroke period. A stronger initial reaction alone cannot
pass. Compare the lowest upward gain from solve 120 through
240 with thirteen fresh brakes for each pose. Keep every
joint limit, delivery and contact check.

All five declarations passed their complete 518 checks
and an independent read of the schedule. The 16-start pilot
must also reproduce every applied command, measured force and
host readback. One pilot receipt binds all four 256-start
panels. Rank only the complete set. Any lead needs fresh repeats.

[Component 40](../sdk/discovery/creature_comparison_component_v40.json)
closes [eight ungraded and 32 scored starts](../sdk/discovery/creature_reach_return_result_v1.json)
on the same Rapier publication. The serial pilot check and four
partitions agreed. The first changed rear right motor commands
and readbacks occur at the third footfall. The first changed
native state follows one command later.

| Body and side index | Return contact | Reach contact | Three feet with reach | Return tilt | Reach tilt |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2, 0 | 6 | 49 | 25 | 1174 | 1173 |
| 2, 1 | 5 | 48 | 24 | 1175 | 1174 |
| 4, 0 | 5 | 62 | 24 | 1186 | 1186 |
| 4, 1 | 4 | 65 | 25 | 1189 | 1191 |

Both starts in each row agree. Contact columns count continuous
intervals from acquisition. Tilt columns give the first veto at
120 Hz. Both copies on body 4 with reach at side index 0 and
with return at side index 1 later crossed the rear right knee
limit at command 1307. The global delivery check failed. All
eight reach starts led both fresh opening controls at command
520. They trailed by 0.256 to 0.480 m at 1440 on raw distance.

The [lateral estimate](../sdk/discovery/creature_lateral_bound_result_v1.json)
kept the projected point inside the side limits at acquisition.
The [two dimensional estimate](../sdk/discovery/creature_support_hull_result_v1.json)
placed it outside the triangle of reported contacts on all
eight reaches. Moving the legs instantly at the same torso pose
still left a gap on body 2. Neither estimate measures pressure.
The next walking comparison needs to change the approach.

[Component 39](../sdk/discovery/creature_comparison_component_v39.json)
binds the [new reference](../sdk/discovery/creature_reach_return_v1.json)
on Rapier. After the measured warning both return arms restore
the opening gait. On the first matching support addition, one
arm forecasts a floor point and drives the rear right hip and
knee toward it for twelve commands. It withdraws the command
even if the foot leaves early. A later touchdown cannot repair a
gap in continuous support.

The first rehearsal exposed a missing format in the independent
window reader. A later gate caught stale working-copy assumptions
in the older stride checks. The checks now require the published
originals, both clock versions and the exact reach replacements.
The duration image passed its 24 checks. Both complete gates
passed 1,126 tests plus 103 adapter checks per input. Replaying
9,600 short and 11,520 long commands with recorded observations
rejected the four stale responses at the next boundary. Fresh
delivery, support and travel are separate questions.

[Component 38](../sdk/discovery/creature_comparison_component_v38.json)
closes 16 ungraded starts and [128 scored drops](../sdk/discovery/creature_cpu_impact_result_v1.json)
on CPU MuJoCo. The exact-side tuck improved the first 100 ms
of turning in all 32 pairs. All 32 tucks at 1.45 radians later
crossed a hip limit. In all 64 the [knee end](../sdk/discovery/creature_distal_transfer_result_v1.json)
took load three to thirteen solver steps before the inward
rate lost its sign. The prepared start leaves entry untested.

[Recorded Rapier poses](../sdk/discovery/creature_outer_reach_result_v1.json)
admit a floor target with a horizontal shift. A separate discovery
build tracks that target from the torso pose and twist. The earlier
commands replayed exactly on 16 histories. Both rear right target
speeds changed at all twelve additions on identical inputs after
mapping to single precision. Each one-step comparison resets to
the recorded memory. The first requested downward speed fell
on body 2 at side index 0 and increased on the other three
assignments. All later requests increased it. These recorded
observations establish only the change in commands.

[Component 37](../sdk/discovery/creature_comparison_component_v37.json)
closes the [contact comparison](../sdk/discovery/creature_plant_return_result_v1.json)
at the eight-start Rapier pilot. Both changes to 128 reached six
target slots. The first measured response came one command later.
The rear right foot stayed in contact for six commands each, against
six and five. Both changed walks crossed the rear left hip limit
after tilt. The 32 scored starts were withheld. The first offline
review stopped at job ownership. The retained follow-up matched
the serial reconstruction across all four parts.

On twelve recorded walks the rear right cap center rose just 0.63
to 1.36 mm at loss. The reported height changed by over 45 mm
because the reported point changed. The [next geometry test](../sdk/discovery/creature_hip_cap_result_v1.json)
addresses a separate recovery question. One hip angle gives a
shared first-contact opportunity on the eight ordinary walking
models at three sampled pitch magnitudes. The [CPU comparison](../sdk/discovery/creature_cpu_impact_v1.json)
used the same velocity brake on both arms. The placements
started from rest. The measured outcomes are above.

[Component 36](../sdk/discovery/creature_comparison_component_v36.json)
closes the [new duration test](../sdk/discovery/creature_stride_duration_result_v2.json).
Independent reconstruction covers 134,400 commands and 672,000
Warp steps. Eight starts served only as a pilot. On bodies 0, 12
and 23, all 18 weakened starts of 187 beat every matching opening
at 520, 1440 and 1680 decisions. Mean forward speed after the first
two seconds was 0.18380 m/s against 0.11612 on those three.
The smallest final distance advantage was 0.785 m.

Body 1 won all six early comparisons and lost all six by fourteen
seconds. All six crossed the rear left hip bound. Tilt came first
in three. The fresh warning at decision 1408 preceded the later
tilt by 212 solves. No extra warning recurred on body 0. Keep the
two earlier extras on their own histories. The two-body exposure
test remains incomplete.

Across the [60 impaired histories](../sdk/discovery/creature_alert_support_result_v1.json),
the rear right foot left one command after the rear left joined
the diagonal in all 16 alerted runs. Four of fourteen losses took
thirteen commands to reach that addition. On Rapier the new
[contact comparison](../sdk/discovery/creature_plant_return_design_v1.json)
required an observed addition. The pilot above used the original
discovery image and kept contact, delivery and walking separate.

[Component 35](../sdk/discovery/creature_comparison_component_v35.json)
records an [interrupted development pilot](../sdk/discovery/creature_stride_duration_refusal_v1.json)
on 746d0296. The schedule asked for a fourteen-second trial.
The discovery image limited all strides to twelve seconds.
The original batch and scalar calls both reproduced the cutoff.
Four opening runs completed, two candidate prefixes stopped
and two pilot roles never started. All 72 scored roles stayed
withheld. No result from that pilot can enter a comparison.

A separate build permits only 187 to continue through decision
1679. The full 9,600 earlier controller records matched bit for
bit. Both failed observations passed. On those two inputs and
478 further held-pose inputs the scalar and batch controllers
agreed. Each sign refused the first out-of-range stride.
The ordinary core excludes the extension. The existing discovery
image remains bound to its own studies.

The [successor](../sdk/discovery/creature_stride_duration_design_v2.json)
keeps the same panels and evaluation. Two synthetic gates with
551 checks each covered the pilot and scored configuration.
The full fresh comparison appears above.

[Component 34](../sdk/discovery/creature_comparison_component_v34.json)
binds five archive questions on 8940aee3. The [held motor test](../sdk/discovery/creature_rocking_hinges_result_v1.json)
rules out the proposed load improvement on the last 60 solves
of every counterstroke. The [wide recovery models](../sdk/discovery/creature_side_levers_result_v2.json)
have favorable prepared leverage that the walking axes lack in
the declared pure roll. Keep the radius exception on body 1.

The [fixed warning screen](../sdk/discovery/creature_bearing_stride_result_v1.json)
nominated no gait. The [measured third contact](../sdk/discovery/creature_support_geometry_result_v4.json)
coincided with a reduction in projected distance that diminished
when a different foot left. On the newly acquired contact only
[128 and 180](../sdk/discovery/creature_third_contact_result_v1.json)
met both command tests across the eight inputs. Only 128 leads.
No controller has taken that action in a new world.

The [first duration comparison](../sdk/discovery/creature_stride_duration_design_v1.json) set the original plan.
Keep a single publication across the pilot, independent read and
four impaired Warp panels. Preserve the original cutoff inside
each extended capture and the separate grades on older histories.
The new monitor only reads the saved inputs.

[Component 33](../sdk/discovery/creature_comparison_component_v33.json)
closes the [six-body comparison](../sdk/discovery/creature_stride_breadth_result_v1.json)
on 0b532479. Thirteen native jobs and thirteen separate replays
account for 394,560 commands and 1,972,800 solves. Opening 7 walked
on all 144 starts. Fixed 27 walked on 16 of 24 impaired and all
24 nominal starts. Program 187 gained on 28 of 36 impaired and 34
of 36 nominal starts. Only 0, 12 and 23 met the two-condition rule.
Keep the ten losses and the two extra warnings at the original cutoff.

Read the saved [hinge loads](../sdk/discovery/creature_rocking_hinges_design_v1.json)
and [Rapier input pairs](../sdk/discovery/creature_bearing_stride_design_v1.json)
independently. The first checks the compatibility of a held command.
The second checks projections from actual binary32 motor changes.
Neither observes a new state transition or authorizes changes to the SDK.

[Component 32](../sdk/discovery/creature_comparison_component_v32.json)
closes the [four-arm timing comparison](../sdk/discovery/creature_timed_return_result_v1.json)
on 3f71e75e. The eight pilot and 32 main starts account for 55,680
decisions. Advancing the return made tilt earlier on all eight
starts. Four earlier returns and two warning returns later crossed
the joint 7 limit. The [separate replay studies](../sdk/discovery/creature_return_diagnostics_result_v1.json)
point to motion across the initial lean and to load redistribution
beyond the torso. Neither observation establishes a recovery.

Keep program 187 unchanged for the [breadth test](../sdk/discovery/creature_stride_breadth_design_v1.json).
Check ten full ungraded pilot starts, then 264 distinct starts in
twelve roles on the same publication. Replay all commands and solved
samples. Keep weakened gains and nominal losses visible for each
exposed body. No challenge access, training or adoption follows.

[Component thirty](../sdk/discovery/creature_comparison_component_v30.json)
retains the [stopped Rapier pilot](../sdk/discovery/creature_lean_return_result_v2.json)
on 3395f7ce. The old motor check refused 1,200 commands on all four
reader jobs. Count six invalid starts, no graded comparison and 24
withheld starts. The [offline correction](../sdk/discovery/creature_lean_reader_check_result_v1.json)
reproduced the original refusal and matched a separate decoder.
The staged serial replay then matched all four contained workers.
None of these checks grants the previous owner another attempt.

[Component twenty-nine](../sdk/discovery/creature_comparison_component_v29.json)
closes the [four-image comparison](../sdk/discovery/creature_stride_transfer_result_v1.json)
on 973517a8. Program 187 gained on all four signed CPU MuJoCo cases.
All four Rapier cases gained at 520 commands and then missed on tilt.
Instrumented Jolt had two gains, one miss and one unknown. Stock
Jolt had one miss and three unknowns. No shared gain was established.
Keep all timing and activation probes separate from qualification.

[Component twenty-eight](../sdk/discovery/creature_comparison_component_v28.json)
closes the four runs on 6685e8d2. The [two reversal strokes](../sdk/discovery/creature_reversal_pitch_result_v2.json)
produced zero qualifying stands and zero five-degree gains over all
controls. All [observed peaks](../sdk/discovery/creature_reversal_momentum_result_v2.json)
fell beyond the decomposition window. Preserve the failed extraction
and the earlier refused pilot. The [combined warning](../sdk/discovery/creature_rapier_warning_result_v1.json)
caught seven first crossings against five for either input alone.
The [target check](../sdk/discovery/creature_rapier_mask_result_v1.json)
and [braking comparison](../sdk/discovery/creature_rapier_braking_result_v1.json)
leave two saturated histories unresolved. No intervention ran.

The [twenty-seventh component](../sdk/discovery/creature_comparison_component_v27.json)
closes the [full repetitions](../sdk/discovery/creature_stride_repeat_result_v1.json)
on 9ecca5ad. Program 187 cleared both distance comparisons and all
vetoes in every one of its twelve starts. Programs 2 and 109 each
missed once in round two. Their exclusions stand. The [history review](../sdk/discovery/creature_stride_repeat_miss_result_v1.json)
found early differences in successful and failed repeats alike.
Retain the gain on four exposed signed Warp cases only. Transfer and
speed tracking remain open. Use fresh controls for each new trial.

The [twenty-sixth component](../sdk/discovery/creature_comparison_component_v26.json)
closes the [freshly segmented sweep](../sdk/discovery/creature_stride_sweep_result_v2.json) on 8aeb76ca.
Every one of the 1,040 starts has independent readback. Of 216
programs, 57 advanced to the short ranking and 159 missed. Joint
crossings affected 128 programs. Other vetoes overlap.
The three strongest minimum gains were 20.99, 19.79 and 19.24 cm
over the best of six matched controls.

The [original active opening](../sdk/discovery/creature_reversal_pitch_design_v1.json)
added two strokes to six earlier references. Keep the consumed pilot
and the new reset comparison separate.

The [twenty-fifth component](../sdk/discovery/creature_comparison_component_v25.json)
accounts for [74 CPU starts](../sdk/discovery/creature_leverage_pitch_result_v1.json) on 7ae5d23e.
The combined placement moved load on all sixteen comparisons.
Every turn fell short of five degrees. Neither end gave a consistent
explanation for the [lost degree](../sdk/discovery/creature_lever_rotation_result_v1.json).
In [all 32 directed starts](../sdk/discovery/creature_lever_event_order_result_v1.json) the opposing limb term
was present from solve one through that loss. Distal support continued
through the loss. Keep the order indeterminate. Test a different
opening stroke from the same preparations.

In the [first stride attempt](../sdk/discovery/creature_stride_sweep_result_v1.json) the 32-start pilot
reproduced. The compact timeout left 236 invalid starts and 772
withheld. The [accounting](../sdk/discovery/creature_stride_interruption_result_v1.json) gives no ranking.
The [segmented successor](../sdk/discovery/creature_stride_segments_design_v2.json)
ran on 8aeb76ca. Keep the first attempt and the fresh readbacks separate.

The [twenty-fourth component](../sdk/discovery/creature_comparison_component_v24.json)
closes the [signed comparison](../sdk/discovery/creature_signed_feedback_result_v2.json)
at c8f9e0e6. Verify the four host images and 193,600 decisions against
their paired independent receipts.
With amplitude held at 0.25, body 4 passed both signed cases on all
three measured hosts and in all three prior Warp repeats. Every matched
control missed that pair. The full panel failed the delivery rule.
Across all programs, 33 of 128 main starts crossed a joint limit despite
exact agreement on the checked motor targets.
In each of the three Warp repeats, eligibility agreed with CPU MuJoCo on
32 of 32 signed cases, Rapier on 26 and instrumented Jolt on 16. Of the
same 32 cases, nine were eligible on all three measured hosts, four
missed on all three and 19 were mixed. All 96 Jolt starts met the
shutdown rule. The Jolt images differed on motion and command records in
all 32 matched main cases. Motion first differed at tick 3 and commands
at tick 21. The contact and motor parameter records agreed. The terminal
results differed on 20 starts. Stock Jolt left 18 eligibility decisions
unresolved. Its effort remained unobserved on all 32.
Keep the 0.25 program for diagnosis only. Its 12 measured starts covered
0.202 to 0.445 m in twelve seconds against a 2.40 m request.

The [first reader](../sdk/discovery/creature_signed_approach_result_v1.json)
refused a Jolt count encoded as a floating-point word. A
[second reader](../sdk/discovery/creature_signed_approach_result_v2.json)
checked all headers and reconstructed the approach. Every first
crossing had outward motion. The velocity command pointed outward
in 0 of 4 CPU MuJoCo cases, 5 of 7 Rapier cases and 8 of 11 on
each Jolt image. The two images share cases.
The [first inventory](../sdk/discovery/creature_signed_warning_result_v1.json) counted 43 access logs
as messages and stopped. Keep both refusals. Check the logs separately.
The [full warning comparison](../sdk/discovery/creature_signed_warning_result_v2.json) includes both
signs and the starts without a violation.
In the order CPU MuJoCo, Rapier, instrumented Jolt and stock Jolt,
measured rate warned on 4, 5, 11 and 11 first crossings. Requested rate
warned on 0, 5, 7 and 7. The immediate false signal counts were 3, 2, 4
and 4 versus 0, 2, 0 and 0. Neither forecast dominated.
The [Rapier overlap](../sdk/discovery/creature_signed_paired_warnings_result_v1.json) includes every paired start.
On Rapier, both warnings fired at three first crossings. Each warning
alone caught two more. Inspect the delivered commands and measured
motion through those four disagreements. Test any combined warning for
false alarms on fresh starts.

The [archived process comparison](../sdk/discovery/creature_exchange_process_result_v1.json)
cut exchange time from 34.3462 to 2.5293 seconds over sixteen pairs.
Keep the append and notification changes together for attribution.
The [restricted clients](../sdk/discovery/creature_receiver_endpoint_result_v1.json)
blocked direct calls through their own interface. Access to the
receiver could still bypass cancellation. Keep native integration
and resumption blocked pending an independently counted entry test.

The [twenty-third component](../sdk/discovery/creature_comparison_component_v23.json)
closes the [first pilot](../sdk/discovery/creature_signed_feedback_result_v1.json)
at a369c331. The instrumented Jolt assertion invalidated start 61.
Retain all 60 reconstructed starts, the fault and 131 withheld starts.
The [exchange audit](../sdk/discovery/creature_jolt_exit_sequence_result_v1.json)
accounts for all 4,205 replies. The [second plan](../sdk/discovery/creature_signed_feedback_v2.json)
changes only how both Jolt images finish after the final observation
and how that finish is checked. The second comparison above records the outcome.

The [travel audit](../sdk/discovery/creature_continuing_travel_result_v1.json)
and [ideal geometry](../sdk/discovery/creature_stride_envelope_result_v1.json)
support a separate sweep of cadence, stroke and swing fraction. The
[moment audit](../sdk/discovery/creature_turn_moment_reversal_result_v2.json)
points to torso opposition during the first loss of turn. Neither
analysis added a start or changed an earlier grade.

The [twenty-second component](../sdk/discovery/creature_comparison_component_v22.json)
retains 50 [CPU starts](../sdk/discovery/creature_braced_pitch_result_v1.json)
and 96 [Warp starts](../sdk/discovery/creature_pair_clock_result_v1.json)
at 41f459df. Signed pitch stayed below five degrees on every one-end
start throughout four seconds despite the intended early loading.
Four slots saved 15.38% and 13.64% including verification. All 96 signed comparisons agreed on eligibility. None matched exactly, including the 32 same-width comparisons.
The [original signed plan](../sdk/discovery/creature_signed_feedback_v1.json)
was consumed by the incomplete pilot above. Its main role stays closed.

The [twenty-first component](../sdk/discovery/creature_comparison_component_v21.json)
retains the [new walking panels](../sdk/discovery/creature_amplitude_repeat_result_v2.json)
at f82c327a. Independent reconstruction covered 304 starts including
the pilot. **All four openings lasted twelve seconds.** Each served all twelve
signed starts on each of three fresh Warp panels. Both copies of fixed
27 and the scheduler served eight each. The absent provider served six.
The four openings retained all control pairs and added impaired 2 and 4
on both signs, with positive forward displacement over both windows.
Each increased full-window tracking error on all eight starts shared
with fixed 27 in every panel.

Preserve unknown stock Jolt effort and the
[measured input projections](../sdk/discovery/creature_signed_host_budgets_result_v2.json).

The [twentieth component](../sdk/discovery/creature_comparison_component_v20.json)
retains the [pilot refusal](../sdk/discovery/creature_amplitude_repeat_result_v1.json)
at 0291c827. All 16 starts reached the native audit. Reconstruction
stopped when the four-slot check received a signed pair. No full panel
ran. The new gate replays the captured batches through both
width checks, with the original path required to refuse. This checks
the repair only. The [fresh pilot](../sdk/discovery/creature_amplitude_repeat_route_v2.json)
was required on the new revision before starting the three panels.

The [support warning](../sdk/discovery/creature_early_warning_result_v2.json)
gave no primary fall time to deploy. The [load calculation](../sdk/discovery/creature_torso_load_result_v1.json)
indicates front leverage on the recorded paths. Neither measures recovery.
[Process exits](../sdk/discovery/creature_receiver_exit_result_v1.json)
left some never-attempted intervals unavailable. The
[timing check](../sdk/discovery/creature_gate_latency_result_v1.json)
preserves the serial default. No support or release claim changes.

The [nineteenth component](../sdk/discovery/creature_comparison_component_v19.json)
closes six native roles at 33f7e8b9. Independent reads cover 395 starts,
199,370 controller decisions and 996,850 solves. The
[prepared bend](../sdk/discovery/creature_cpu_side_result_v1.json)
added ten exact-side starts. Both remaining misses were inward on
body 1. [Axial drive](../sdk/discovery/creature_axial_drive_result_v1.json)
gave no paired lead. The next recovery questions are timely entry and
torso loading.

All four [opening programs](../sdk/discovery/creature_opening_amplitude_result_v1.json)
served twelve short starts each, including both impaired pairs missed
by all four controls. [Repeat every program](../sdk/discovery/creature_amplitude_repeat_design_v2.json)
with the same speed request, starts and limits. Run one pilot and three
full panels with fresh controls. Keep both signed starts of each arm
together in a full-capture batch. Require a new progressing impaired
pair and no loss of served pairs in every panel. Keep the per-repeat
and common additions distinct. Carry survivors to targeted CPU MuJoCo,
Rapier and Jolt trials under their own prospective gates. No protected
access, automatic resumption, training or qualification follows.

The [eighteenth component](../sdk/discovery/creature_comparison_component_v18.json)
closes nine roles at a1a8929f. All 1,275 starts have independent reads.
[Long placement with bent knees](../sdk/discovery/creature_cpu_fold_result_v1.json)
gained two outward starts over the original ten stands in twelve.
The shorter pose lost four of those ten. No [rocking start](../sdk/discovery/creature_rocking_drive_result_v1.json)
finished standing. The next comparison tested the longer bend at two
inclinations and separate coordinated strokes.

All 864 [new stroke starts](../sdk/discovery/creature_support_sweep_result_v3.json)
and 144 controls failed tilt first. The next comparison kept 27,
a fresh copy, the absent provider and the clock fixed and changed the
[opening amplitude](../sdk/discovery/creature_opening_amplitude_design_v1.json)
under the same speed request.

The [seventeenth component](../sdk/discovery/creature_comparison_component_v17.json)
closes nine runs at ac50fff2. Among 1,251 starts, the two CPU main
comparisons accounted for 176. [Stopping](../sdk/discovery/creature_cpu_stopping_result_v1.json)
acquired the pose sooner and [pushing](../sdk/discovery/creature_compressed_gather_result_v1.json)
improved early motion against withdrawal. Neither produced an eligible
stand. Keep the [prepared placement](../sdk/discovery/creature_cpu_fold_design_v1.json)
and [new stroke](../sdk/discovery/creature_rocking_drive_design_v1.json)
questions separate.

All 1,008 [screened Warp starts](../sdk/discovery/creature_support_sweep_result_v2.json)
failed tilt first. No profile advanced. The [new program](../sdk/discovery/creature_support_sweep_design_v3.json)
acts from the first command, when more motors could still change torque.
The ranker required its full pilot and every compact group.
Three fresh full repeats with controls and targeted engine measurements
remain necessary for any lead. The development evidence grants no
qualification, training, automatic deployment or release.

The [sixteenth component](../sdk/discovery/creature_comparison_component_v16.json)
follows the [stopped screen](../sdk/discovery/creature_support_sweep_result_v1.json)
at fb47775c. All 276 attempted identities matched. The reader expected
bare digests and refused the native tags. Three owners remain unstarted.
The [new screen](../sdk/discovery/creature_support_sweep_design_v2.json)
requires both ranking readers to handle compiler identities before
physics. Alternate signed starts across blocks. Use only new pilots,
fresh streams and contemporaneous controls. A lead needs three full
repeat comparisons before any targeted engine carryover tests.

The [CPU stopping comparison](../sdk/discovery/creature_cpu_stopping_design_v1.json)
requires changed motor targets at the original boundary. The
[geometry study](../sdk/discovery/creature_compressed_support_geometry_result_v1.json)
selects a shallower gather for a [separate CPU trial](../sdk/discovery/creature_compressed_gather_design_v1.json).
It predicts greater clearance at a higher energy cost. Check measured
load and standing separately. Neither study establishes recovery.

The [fifteenth component](../sdk/discovery/creature_comparison_component_v15.json)
follows 265 starts at 62b6e7c5. Of those, 253 verified and twelve belonged
to the refused pilot. Sixty further starts stayed closed. [Gathering](../sdk/discovery/creature_inverted_gather_result_v1.json)
made four loaded contacts in all eight signed cases. [Selective withdrawal](../sdk/discovery/creature_gather_contact_result_v1.json)
produced positive directed impulse over sixty solves and negative over the
next sixty. None of the 80 main gathering starts ended standing. [Prepared release](../sdk/discovery/creature_cpu_prepared_release_result_v1.json)
preserved ten stands. A [separate read](../sdk/discovery/creature_prepared_gap_result_v1.json)
classified the longest intervals without foot contact.
[Rate limiting](../sdk/discovery/creature_seek_duration_delivery_result_v1.json)
delayed both numerical changes after the intended boundary. The
[ideal joint calculation](../sdk/discovery/creature_seek_stopping_envelope_result_v1.json)
supports a new CPU study only.

[CPU rear transfer](../sdk/discovery/creature_cpu_arrival_result_v2.json)
gained no impaired pair. [Both hosts](../sdk/discovery/creature_cpu_warp_arrival_result_v1.json)
agreed on eligibility across the 84 starts, with one different height
veto. The first [coordinated support](../sdk/discovery/creature_support_sweep_design_v1.json)
comparison stopped at the ranking interface. Confirmation needs fresh
full streams and unchanged controls. Keep nominal [forward travel](../sdk/discovery/creature_foot_center_motion_result_v1.json)
and [caller retirement](../sdk/discovery/creature_caller_retirement_race_result_v1.json)
separate. The [sequence profile](../sdk/discovery/creature_sequence_clock_result_v1.json)
identified costs. The [timing trial](../sdk/discovery/creature_sequence_copy_cross_result_v1.json)
timed out before the reverse order finished. Keep the original code.

The [fourteenth component](../sdk/discovery/creature_comparison_component_v14.json)
follows 175 starts at baf61d06. All 96 signed command comparisons
showed the intended change in the [catch study](../sdk/discovery/creature_drive_easing_result_v1.json).
No primary pair preserved support and rotation through the first
sixty solves. The [support reconstruction](../sdk/discovery/creature_drive_balance_result_v1.json)
and [static contacts](../sdk/discovery/creature_inverted_support_result_v1.json)
motivate gathering the feet before selective withdrawal. A static
placement cannot establish dynamic support.

The [rear transfer pilot](../sdk/discovery/creature_cpu_arrival_result_v1.json)
ran fourteen starts. Both readers rejected the assignment. The
[separate check](../sdk/discovery/creature_cpu_split_roles_result_v1.json)
replayed all 1,512 commands and 7,560 solves but cannot supply a missing
final attestation. Keep the [approach](../sdk/discovery/creature_cpu_seek_duration_result_v1.json)
closed under its original identity too. The [prepared Warp pilot](../sdk/discovery/creature_prepared_turn_native_result_v1.json)
failed after eight starts. Both positive release contrasts had different
contact and motion by solve 21. The requested posture changed at 331.
The next CPU comparison used fresh owners and the complete checks.

[Jolt motor effort](../sdk/discovery/creature_jolt_effort_result_v1.json) was available
on the instrumented build only. Three of four cases were eligible on
each of CPU MuJoCo, Rapier and instrumented Jolt. Two cases met the measured
conditions on all three, both using profile 27. Both Jolt builds lost
one baseline at the knee. [Seven-command warnings](../sdk/discovery/creature_jolt_advance_warning_result_v1.json)
also fired on protected histories. Retain the veto.

The [guarded caller](../sdk/discovery/creature_caller_retirement_result_v1.json)
withheld all six scripted pending replies after retirement or expiry.
The original caller released all six. Keep deployment and automatic
resumption closed.

The [thirteenth component](../sdk/discovery/creature_comparison_component_v13.json)
follows 311 fresh starts at a77abb43. [Delaying release](../sdk/discovery/creature_drive_stagger_result_v1.json)
preserved support and rotation together for one interval in up to
six of seven programs. None sustained both. Test smaller opening
commands at the hips and knees under unchanged limits.

The [longer approach](../sdk/discovery/creature_seek_window_native_result_v1.json)
reached the pose on twelve unprepared starts. None stood at the end.
The [walking comparison](../sdk/discovery/creature_rear_arrival_native_result_v1.json)
added no pair. Both comparisons had unequal states before the intended
contrast. Preserve all results and test the same interventions on CPU
MuJoCo. In a separate Warp study, check whether the measured end of
a prepared rise helps the two outward misses without losing any of
the other ten stands.

The [feedback study](../sdk/discovery/creature_feedback_result_v5.json)
completed on all hosts. One Jolt baseline crossed a joint limit. No
stock Jolt start had measured motor effort. Check the instrumented
build separately. Keep serial feedback replay and the full gate.
The [publication check](../sdk/discovery/creature_issuer_publication_result_v1.json)
withheld four stale replies under lock. Cold resume remains disabled.

The [twelfth component](../sdk/discovery/creature_comparison_component_v12.json)
keeps two recovery decisions separate. In the
[prepared comparison](../sdk/discovery/creature_loaded_reach_native_result_v1.json) a
twelve-command brake increased terminal stands from four to ten of
twelve at 1.45 rad. No unprepared start reached the corresponding joint
pose in time. Test a longer approach and preserve both outward failures.
The [release study](../sdk/discovery/creature_drive_release_result_v1.json) lost
all seven combined effects by catch. Vary the timing of one foot at catch.

The [rear knee comparison](../sdk/discovery/creature_knee_transfer_native_result_v1.json)
left the walking choice unchanged. Verify the response to a hip change
before rear contact. [Host delivery](../sdk/discovery/creature_feedback_contacts_result_v1.json)
stopped during the first full Jolt start when one shape pair had two
contact points. Recheck individual witnesses before scoring another
comparison. A [timing trial](../sdk/discovery/creature_reaction_timing_native_result_v1.json) failed
exact replay in every comparison. Retain the original calculation.

The [eleventh component](../sdk/discovery/creature_comparison_component_v11.json)
follows [assigned-side retention](../sdk/discovery/creature_drive_support_result_v1.json)
and [full loading trials](../sdk/discovery/creature_loaded_hold_native_result_v1.json).
Rotation and contact lasted through sixty solves in seven paired
programs but failed after release. Neither primary terminal contrast
confirmed. Two lower-angle joint crossings and the prior 2.10 rad
standing losses remain vetoes. Check brief braking against delayed
extension as a new prepared comparison at 1.45 rad. Test the
unprepared approach independently.

[Rear knee timing](../sdk/discovery/creature_knee_phase_native_result_v1.json)
added no walking pair. Measure actual foot loads. The [third host pilot](../sdk/discovery/creature_feedback_result_v3.json)
stopped on a verifier error after one CPU solve. Require fresh pilot
delivery before scoring full starts. [Restart trials](../sdk/discovery/creature_context_restart_result_v1.json)
support refusing uncertain restores in isolation on saved inputs.
Automatic resume, learning and product transfer remain open.

The [tenth component](../sdk/discovery/creature_comparison_component_v10.json)
follows the [drive timing result](../sdk/discovery/creature_drive_delay_result_v1.json)
and [onset comparison](../sdk/discovery/creature_drive_onset_result_v1.json).
All seven timing gains disappeared when measured from actual drive.
No single-joint pulse added a walking pair. The negative rear right
knee delayed tilt failure on the targeted starts. Keep the weakened
body 19 regression. The [second feedback trial](../sdk/discovery/creature_feedback_result_v2.json)
lost three starts to transport or validation, missed a motor limit in
one and left eight unstarted.

[Prepared loading](../sdk/discovery/creature_loaded_repeat_native_result_v1.json)
gained short windows at 1.45 rad. Braking gained clean windows near
inversion but lost two outward stands at 2.10 rad. Preserve this veto.
Use side-specific support, host delivery, rear knee timing and fresh
twelve-second loading tests next. The [context check](../sdk/discovery/creature_provider_continuity_result_v1.json)
covers saved requests and responses only. No learned selection,
memory benefit or interchangeability claim follows.

The [ninth component](../sdk/discovery/creature_comparison_component_v9.json)
keeps the equal-cost search evidence and the earlier route failures.
Shift the drive onset on eight exposed programs. Test actual delivery
with a live speed envelope, then isolate one loaded motor at a time in
Warp. Test both loading perturbations on fresh starts. Require each
pilot and its independent replay before that study advances. No
cross-engine equivalence, provider adoption or release follows.

The [sixth component](../sdk/discovery/creature_comparison_component_v6.json)
retained the [failed wider route](../sdk/discovery/creature_batch_scope_interruption_v1.json)
with all 272 controls and no model construction. Its first reaction
batch failed the parent-only replay check. The [new freeze](../sdk/discovery/creature_comparison_component_v7.json)
retains the same scientific designs under fresh campaign names.
Its routes require 292 and 263 checks respectively, strict input
projection and identical serial and disjoint audit output. Never use
a batch as the launch declaration. Keep the 48 long standing episodes
separate from the 144 short loading episodes and the two short routes.

[Walking](../sdk/discovery/creature_first_stance_native_result_v1.json)
used both fixed controls, both signs and six exposed body and power
combinations. No early pulse added a paired walking lead. The [numeric check](../sdk/discovery/creature_host_numbers_result_v2.json)
preserved the tagged values on both shapes. Require a fresh start and
eight command updates per host and body in the [motion route](../sdk/discovery/creature_command_route_v1.json).
No route, numeric result or preparation test demonstrates recovery,
portability, trained adaptation or release readiness.

The [paired result](../sdk/discovery/creature_restoring_trajectory_native_result_v1.json)
closes this comparison at a1ab73c4. The 15-world route passed full replay,
phase continuity and compact projection. Its exact receipt authorized both
prerequisites for 528 six-second worlds. The compact reader checked 380,160
decisions and reconstructed 1,900,800 samples. Reopening both inventories
reproduced all assessment and phase records. No staged variant passed even
one start. All 96 pairs were neither, all 528 worlds failed recovery and
none reached upright dwell. There is no confirmation shortlist.

All 384 staged worlds stayed joint-clean. Restoration applied a nonzero
target on only 12 intervals. All 20 violating worlds and 21,183 violation
samples came from the original fixed-stopping reference. Isolate withdrawal
on that reference with matched starts and retain the late safety window.
Broad compact readback grants no full controller replay or adoption.

The [paired torso-target result](../sdk/discovery/creature_torso_target_native_result_v1.json)
is complete at source cbf4a77e: 224 fresh twelve-second worlds across sixteen
exposed shapes. Sixteen unchanged anchor/sweep profiles each run on four
bodies beside root-pivot and torso-edge-pivot variants; both comparators run
fresh on every body. The 64 matched groups preserve all exposed assignments,
braking, joint and force bounds, eligibility and the five-degree progress screen.

All 128 new-target worlds and all 64 unchanged-base worlds acquire distal
contact, with zero joint violations. Every world fails recovery; there are
zero invalid worlds, upright dwell or progress leads. Peak new rotation is
14.272 degrees, versus 14.235 for unchanged bases and 14.371
for fresh timed comparators. Mean peak-rotation changes from each paired base
are +2.711 degrees for root targets and +2.952 for torso-edge targets.
Each variant improves peak rotation in 54 of 64 matched groups and worsens
it in ten; neither beats its own fresh timed comparator. The result retains
all fifty profiles and per-base matched comparisons.
This finite comparison does not fit or qualify an adaptive selector.

Both the fourteen-world three-second full route and broad compact run pass
182 controls. The full route replays 5,040 decisions and 25,200 samples with
exact compact projection, measured contact, bounded pushes, new cycles,
retained/swept anchors and both pivot-projection paths. Broad reading
reconstructs 322,560 records and 1,612,800 samples without full controller
replay. All 5,931 native artifacts, 44 cleanup reports and
all eight directly read declarations verify. The
[component](../sdk/discovery/creature_torso_target_component_v1.json)
retains source pins and 4,800 exact legacy-plan comparisons. The native root
is never directly actuated or positioned by the virtual torso goal.

The [contact-moment diagnostic](../sdk/discovery/creature_contact_moment_result_v1.json)
now screens the same 334 descriptors at 7,585 joint poses, 37 orientations
and four turning axes: 374,941,720 pose/orientation cases. It reuses the
[reach diagnostic](../sdk/discovery/creature_contact_envelope_result_v1.json)
and all retained compiled bodies. Twenty controls pass, as do 125,716 scalar
world-frame witnesses and 205,404 comparisons with continuous reach exclusions.
All 371 artifacts, two cleanups and 49,432 groups' contact/sign counts verify.
The 466.5-second owner opens no worlds and adds no native performance evidence.

The nonadjacent-overlap screen passes 483,751 of 2,533,390 body/pose combinations.
Retained native XML disables robot self-collision; this plausibility filter
does not alter that policy or reinterpret past eligibility. Every body has
some clear distal contact at every sampled angle, but no sampled clear pose
on any body supplies a positive normal-foot-force moment at side-roll samples
from 20 through 45 degrees. Other contacts restore positive normal moments on
all bodies by the 55-degree sample.

Inward pitch supplies positive normal moments on 42 bodies at 10 degrees and
ten at 30; no body has one at pitch samples from 35 through 70 degrees.
Using the retained sliding coefficient 0.95, optimistic friction bounds remain
positive on all bodies at every side-roll sample and on 31 bodies at every
pitch sample in both directions. These are disconnected single-contact
possibilities; joint effort, force allocation and dynamic paths remain unproved.
Exact body groups and all rejected pose outcomes are retained.

The [body-moment native result](../sdk/discovery/creature_body_moment_native_result_v1.json)
at source 23f48892 follows all 230 passing controls. It completes ten six-second
full-route worlds and 240 fresh twelve-second search worlds. Full replay verifies 7,200 decisions
and 36,000 samples; compact reading reconstructs all 345,600 records and
1,728,000 native samples. All 3,607 search artifacts and 25 stage cleanups verify.

Twenty-four profiles vary signed axis, drive/rock strategy and three configured
normal/friction/load settings. Each runs on four inside-group and four
outside-group bodies; every body has eight proposals and two fresh comparators.
The frozen progress rule selects 29 partial-rotation leads in 22 groups, with
eleven groups in each geometric stratum. Peak new rotation
is 24.485 degrees, and the largest gain over a fresh timed comparator is 9.817.
All 240 worlds fail recovery with zero joint violations; 183 of 192 new-profile
worlds acquire contact. Ten performance cohorts retain 2,272 valid recovery
failures. Partial-rotation selection does not make any recovery episode pass.

The [retained geometry diagnosis](../sdk/discovery/creature_body_moment_geometry_result_v1.json)
reads 367,200 native samples plus 51 initial states. Twenty-six leads across
21 bodies remain clear at every retained sample, as do all 22 timed
comparators. Three leads overlap; one has a useful peak before the overlap.
The 24.485-degree best rotation remains sampled-clear. A 10.5-micrometre
minimum margin on another lead and disabled robot self-collision prevent
continuous-path or collision-response claims.

Batched geometry is 9.503 times faster on paired retained inputs, with 5,760
exact geometry outputs, 68 passing controls and a byte-identical full replay
of 7,200 decisions and 36,000 samples. No worlds or reduced capture accompany
this change. Native throughput and Studio speed remain unmeasured.
The [moment handoff native result](../sdk/discovery/creature_moment_handoff_native_result_v1.json)
at source 96b3e9cb completes all 248 controls, twelve full six-second route
worlds and 216 compact twelve-second search worlds. Full replay checks 8,640
decisions and 43,200 samples with all required handoff branches; compact
reading reconstructs 311,040 records and 1,555,200 samples. All 3,525 search
artifacts and 26 contained stage cleanups verify.

Thirty-six variants each run on four bodies, two per geometric stratum,
alongside fresh brake, timed and selected prior-profile comparators. All
216 worlds fail recovery without joint violations. Five new-controller worlds
beat their selected reference, all continuous steering; the best gain is
3.300 degrees, below five, and there are zero progress leads. Best new rotation
is 23.940 degrees. Clock-release and stall-release never beat their reference
in this finite assignment. These factored comparisons are descriptive.
The declared path-screen population is empty, so it grants no clearance
conclusion. Eleven cohorts retain 2,488 valid performance failures.
The [retained command diagnosis](../sdk/discovery/creature_moment_handoff_diagnosis_v1.json)
passes 28 controls and checks 7,200 decisions plus 36,000 native samples.
On its one exposed route body, 19 of 24 completed neutral releases lose rotation;
six lose about ten degrees in 0.2 seconds. Continuous variants plateau near
11.5 degrees and their active-joint torque error increases after protection.
Recorded actuator forces are distinct from contact reactions. This descriptive
diagnosis opens no worlds and does not isolate all controller factors.
The [support-exchange native result](../sdk/discovery/creature_support_exchange_native_result_v1.json)
at source 167eb646 completes 254 controls before each run, twelve full route
worlds and 216 fresh twelve-second search worlds on 24 bodies. Full replay
checks 8,640 decisions and 43,200 samples with seek, measured acquisition,
transfer and fallback. Each of four transfers loses replacement-foot contact
after 5-14 intervals and loses rotation. Contact presence does not measure load;
this one-body observation leaves the cause unisolated.

Of 144 new-controller worlds, 62 beat their fresh selected reference, but the
largest gain is 3.303 degrees, below five. All 216 fail recovery without joint
violations; zero progress leads mean zero newly screened paths. All 3,532
artifacts and 26 cleanups verify. Compact reading reconstructs 311,040 records
and 1,555,200 samples, without full controller replay. Twelve cohorts retain
2,704 valid recovery failures.
The [exchange diagnosis](../sdk/discovery/creature_support_exchange_diagnosis_v1.json)
adds no worlds. Its 43 controls and retained reading cover 6,480 exchange
decisions and 32,400 native samples on one body. All 68 replacement-joint
transfer requests exceed force caps; only 18-32% of the static request fits
the instantaneous command envelope at entry. Protection is inactive at entry
and later affects 29 joint commands; no native transfer joint sample reaches
a force cap. The old force request is removed immediately in all four events.
Earlier command-diagnosis bytes remain exact.
The [support-sharing native result](../sdk/discovery/creature_support_sharing_native_result_v1.json)
closes twelve full route worlds and 192 broad worlds on 24 bodies at source
1950653d after 278 controls per run. All broad worlds fail recovery; best
selected-reference gain is 2.962 degrees, with no progress leads or joint
violations. The [sharing diagnosis](../sdk/discovery/creature_support_sharing_diagnosis_v1.json)
passes 52 controls and leaves three earlier diagnoses byte-identical. Eight
sharing profiles contribute 5,760 decisions and 28,800 native samples on one
exposed route body. The completed transfer retains replacement contact in
180/180 native samples and old-foot contact in 5/180; torso and another foot
remain in contact throughout. Mean active-joint request error is 0.040 Nm,
but rotation falls 0.534 degrees. The 8.858 Nm mean proposed moment includes
6.588 Nm from force invisible to the joint-torque map. Actual ground reaction
and causal attribution remain unmeasured.
The [torque-map component](../sdk/discovery/creature_torque_map_component_v1.json)
passes 304 controls, including 26 new controls, and leaves the complete
sharing-route replay byte-identical. Eight recipes cross two pose scores,
two load normalizations and primary-versus-all eligible contacts. The checks
prove changes in selected poses and guarded commands. Each of 24 bodies
receives six recipes plus four fresh comparators; each recipe covers nine
bodies in each geometric stratum. The [native route](../sdk/discovery/creature_torque_map_native_failure_v1.json)
at source 8b224a91 passes 304 controls and opens 24 worlds. Twelve complete;
twelve stop at interval 203 on numerical force-cone construction. All 6,756
recorded decisions and 33,780 samples replay, with no complete route verdict.
Six derived scalar cases reproduce cancellation; the failed prepared input
is unavailable. The [v2 numerical component](../sdk/discovery/creature_torque_map_component_v2.json)
passes all 312 controls, including eight new stable-basis and retention controls.
It fixes the six scalar cases while preserving the unchanged constraints and
byte-identical v1 replay. The [v2 native closeout](../sdk/discovery/creature_torque_map_native_failure_v2.json)
at source 17682a15 passes the complete 24-world route after 312 controls. Broad
search completes 210 worlds, interrupts ten at interval one on zero-friction
cone classification and leaves twenty unopened. All 126 completed new-controller
worlds lose to their fresh selected references; there are zero recoveries or
progress leads and five joint-violation worlds. The complete compact results
and interrupted prefix reconstruct, but no full cohort verdict is claimed.
Retained failed observations reproduce the numerical refusal with fresh memory;
original planning memory is unavailable. The
[v3 component](../sdk/discovery/creature_torque_map_component_v3.json) passes
330 controls: ten new numerical/memory controls and eight solved-reaction
controls. Legacy arithmetic and the entire v2 route audit remain exact.
The [v3 native route](../sdk/discovery/creature_torque_map_route_native_v3.json)
at source 94b2067b now completes all 36 three-second worlds after 330 controls.
All 12,960 decisions and 64,800 samples replay, including every solved reaction.
Free-root balance and independent force decoding pass; maximum absolute force
and moment residuals are 1.9074e-5 N and 8.4768e-6 Nm, within declared
float32-scaled tolerances. All eight new body-21 profiles exercise empty-cone
fallback. Zero worlds recover; this route is outside the full-horizon cohort
rollup. The [retained reaction comparison](../sdk/discovery/creature_contact_reactions_result_v1.json)
now passes 16 controls and reads every decision and solved sample. Its 8,640
new-profile intervals are independently aggregated. In positive-request
intervals on bodies 0/16, requested feet average 8.190/2.052 Nm and torso
reaction -8.309/-2.066 Nm; total contact moment is 0.013/0.012 Nm about
the same prepared COM along the chosen axis. Upper-link contribution is
zero; body 21 makes no positive request. The scalar moment reconstruction
error is at most 5.33e-15 Nm and prepared COM difference 3.14e-8 m.
This identifies an omitted reaction in the score, not a proven replacement.
The next recovery search must model coupled whole-body contact and rank
observed trajectory progress. Do not repeat the unchanged foot-only grid.
The bounded Studio startup work is now closed. Earlier
[cache](../sdk/explorer/studio/walking_performance_cache_result_v1.json) and
[scalar-validator](../sdk/explorer/studio/startup_packet_profile_result_v1.json)
changes missed their criteria. The [compiled pure validator](../sdk/explorer/studio/startup_native_validation_result_v1.json)
preserves 1,280 retained CPU outputs and improves median warm route time 12.45%.
Its [fresh native comparison](../sdk/explorer/studio/startup_native_runtime_result_v1.json)
completes four seed-74 worlds from the frozen f00d95f6 source. Original startup
takes 18.440/18.452 seconds, compiled 17.634/17.620. All 360 body/contact/clock
frames and 118 full controller rows match; each world executes 960 calls only
through its selected validator. The 4.37%/4.51% reductions average 4.44%, below
the declared 5% minimum. The original default remains active. Return to broad
coupled-contact recovery search; no further cache or scalar-validator grid.
Thirteen cohorts retain 2,896 valid recovery failures. No recovery, learned
selection, real-time or Godot handoff is qualified.

The preceding [body-aware contact result](../sdk/discovery/creature_contact_reach_native_result_v1.json)
retains 128 twelve-second worlds at source 5d1264c6 after 172 controls.
All 96 new-profile worlds acquire contact without joint violations, but none
recovers or qualifies as a progress lead. Best gain is 1.467 degrees.
Its eight-world full route and 184,320-record compact reconstruction remain
immutable; the torso-target population reuses only the declared profiles,
with fresh worlds and comparators.

The preceding [paired braking result](../sdk/discovery/creature_joint_braking_native_result_v1.json)
retains 224 twelve-second worlds at source 8c81cf2e after 175 controls.
Braking removes all sixteen observed unbraked crossing failures and 4,488
violating samples, but leaves zero recovery or progress leads. All 2,580,480
commands match in the retained-motion diagnostic. The original direct test-input
inventory omission, exact-byte supplement and complete
[inventory successor](../sdk/discovery/creature_joint_braking_component_v2.json)
remain explicit; original receipts and component records are unchanged.

The preceding [paired retiming result](../sdk/discovery/creature_trajectory_retiming_native_result_v1.json)
retains 224 twelve-second negatives at source b8f369f2. Longer schedules improve
pose completion and contact but leave 32 joint-breach worlds and no recovery.
The [onset diagnosis](../sdk/discovery/creature_contact_onset_diagnosis_result_v1.json)
finds outward commands at all 32 first crossings despite inward position
targets; 24 precede any distal contact. Those immutable observations motivated
the braking intervention.

The preceding [trajectory cohort](../sdk/discovery/creature_trajectory_native_result_v1.json)
retains 224 six-second negatives and sixteen joint-breach worlds; its
[read-only diagnosis](../sdk/discovery/creature_trajectory_diagnosis_result_v1.json)
motivated the timing intervention. Those original results remain immutable.

The earlier [four-phase result](../sdk/discovery/creature_righting_sequence_native_result_v1.json)
retains 256 valid negatives at source `217d591b`, with 184,320 decisions and
921,600 native samples independently replayed. All sequence worlds reach wind-up,
but later transitions use timeout rather than measured rotation/contact gates.
The static [geometry proposal](../sdk/discovery/creature_righting_geometry_result_v1.json)
did not yield useful dynamic transfer. Together with the 752 earlier
[timed and feedback failures](../sdk/discovery/creature_righting_feedback_native_result_v1.json),
the seven cohorts now retain 1,680 valid negative performance worlds. All original
records and route discrepancies remain preserved; this does not prove impossibility.

The [compact recording canaries](../sdk/discovery/creature_capture_native_result_v1.json)
at source `670cffc2` retain exact same-run projection and 75.7% smaller fresh
streams. Full-plus-projection outer-loop time is 14.5752 seconds versus 13.8561
for compact; one ordered pair per body does not establish ordinary full-capture
speedup or real time. The broad search reuses the same-freeze full interface
check without duplicating its entire population. Native reads, solver inputs
and every substep remain captured. Compact outcomes confer no full-replay,
recovery, training or release authority.

The native route now constructs and steps actual bounded quadruped variants.
Four fresh GPU worlds across three shapes passed the 0.2-second route check,
including full model transport and independent replay. Different body shapes
use separate batches because the engine has shared geometry-dependent constants.
The first refused attempt remains retained. The 24-body, 240-world breadth
cohort is now complete after its 117-control gate: 171 eligible episodes,
69 performance failures and zero invalid. All 57,600 controller decisions and
288,000 native samples passed independent replay. The
[confirmation cohort](../sdk/discovery/creature_confirmation_native_result_v1.json)
now completes after 139 fresh zero-world controls: 284 twelve-second worlds,
all 24 bodies, both conditions and two new starts. Its 221 eligible and 63
failed worlds are valid; 408,960 decisions and 2,044,800 native samples pass
independent replay. The
[shared-readback route](../sdk/discovery/creature_readback_native_result_v1.json)
now passes after 122 fresh controls: six worlds in four bounded chunks,
144 exact original-path observation matches and 720 independently verified
native samples. Those completed cohorts used full capture; no snapshot survives
its prepared step.

| Record | Status and scope |
| --- | --- |
| [Population v1 failure](../sdk/discovery/population_discovery_native_failure_v1.json) | Consumed canary failure; 16 canary worlds, zero population worlds |
| [Population v2](../sdk/discovery/population_discovery_native_result_v2.json) | 16 canaries and 256 two-second discovery worlds; 64 controller profiles on S169; shortlist 08/18 nominal and 55/27 weak-left |
| [Shortlist component](../sdk/discovery/population_shortlist_component_result_v1.json) | Complete 128-control zero-world gate for the declared route |
| [Shortlist native result](../sdk/discovery/population_shortlist_native_result_v1.json) | 20 fresh twelve-second worlds, full capture and independent replay; 14 eligible, six performance failures, zero invalid |
| [Mixed-creature component](../sdk/discovery/creature_batch_component_v1.json) | 21 controls pass; 64 cells across 32 compiled shapes match scalar execution; zero worlds and no native launch authorization |
| [Native route v1 refusal](../sdk/discovery/creature_route_native_failure_v1.json) | Four CPU models constructed; shared model fields differed; zero GPU worlds and zero steps |
| [Grouped native route gate](../sdk/discovery/creature_native_component_v3.json) | 110 controls pass; four fresh worlds in three body-shape batches declared for a 0.2-second route check |
| [Grouped native route result](../sdk/discovery/creature_route_native_result_v2.json) | All four worlds complete; 96 controller decisions and 480 native samples independently replayed; route proof only |
| [Actual-creature breadth gate](../sdk/discovery/creature_breadth_component_v1.json) | 117 controls pass; zero-world prerequisite for the native cohort |
| [Actual-creature breadth result](../sdk/discovery/creature_breadth_native_result_v1.json) | 24 bodies, five profiles, two actuator conditions, one exposed start and two seconds: 171 eligible, 69 failed; useful shortlists in 37 of 48 groups |
| [Diverse confirmation result](../sdk/discovery/creature_confirmation_native_result_v1.json) | Both-start eligible groups: baseline 30/48, frozen choice 33/48, fixed profile 27 36/48; the frozen choice fails its predeclared criterion against both comparators |

The native shortlist came from prospective source freeze ca57f6bb.
Both 55 and 27 remained eligible under 75% left-side actuation at the two
exposed initial lateral velocities, 0.001 and 0.003 m/s. Baseline, 08 and 18
failed there. All nominal episodes passed, with lower nominal tracking error
for 08/18 and higher error for 55/27 than baseline. Its separately assessed
two-second prefix retains the same eligibility split.

Across the later creature breadth cohort, weak-left eligibility was baseline
9/24, 08 8/24, 18 10/24, 55 12/24 and 27 14/24. All nominal bodies passed with
18/55/27; baseline and 08 each failed on `route_shape_b`. Nine weakened bodies
failed with every profile. `explorer_seed_6119` under weak-left actuation passed
only with baseline. Every body/condition remains in the result, including empty
shortlists. The whole-episode average velocity error ranks only eligible
candidates within their own body and condition.

Confirmation retains every discovery shortlist and empty group. Four groups
have a passing tested alternative to the failed frozen choice; eleven weakened
groups have no tested candidate passing both starts. Do not refit or adopt that
choice using its confirmation outcomes. S169 profile 55 fails one new weak-left
start, while 27 passes both; the earlier finite positive remains valid at its
original starts. Next work separates selection misses from controller gaps,
declares learning and held-out data prospectively, and completes the Studio
recovery handoff. Its [fresh observation boundary](../sdk/explorer/studio/live_recovery_epoch_native_result_v1.json)
now passes a 360-step native route: three measured boundaries, the same nine
body instances and two independently reconstructed staging pairs. The
[measured energy route](../sdk/explorer/studio/live_recovery_energy_native_result_v1.json)
also passes one 360-step world after 35 adapter checks and 19 reader controls:
two fresh increments, 16 motor observations, five reconstructed work channels
and two replayed compiled evaluations. The combined
[handoff v1 native attempt](../sdk/explorer/studio/live_handoff_native_failure_v1.json)
detected a fall at 552 and independently verified passive interval 553, then
refused the observation projection before recovery control. Its comparison
mixed portable binary64 and native binary32 timesteps. The
[v2 component](../sdk/explorer/studio/live_handoff_component_v2.json) checks the
exact mapping and retains rejected sources. Its zero-world gate passes 32
adapter checks, 486 exact compiled-call replays and eight reader corruption
controls. The [v2 native attempt](../sdk/explorer/studio/live_handoff_native_failure_v2.json)
verifies that correction and all 240 passive entry intervals: 240 entry calls,
240 energy evaluations and 1,920 motor observations independently replayed.
It times out at 792 with an almost inverted torso and joint-limit and entry
checks false. No active recovery command or walking restart occurs. Next
search a declared recovery-entry/self-righting cohort, retain unsafe and
inverted failures, and rigorously check diverse useful candidates through the
full handoff. Recovery benefit, installed interaction and real time remain open.

Every failed episode has null quality. No numeric gain is computed against
a failed weak baseline. The result does not demonstrate general creature
coverage, a learned selector, online memory, recovery success, robust control,
real-time behavior, cross-engine equivalence or release readiness.

Use the existing public descriptor/compiler, policy-session and composition
interfaces when extending the development route. Keep per-creature controller
and provider memory isolated. Preserve exact-S169 routes and all consumed
declarations. Different model dimensions or geometry require a newly checked
native construction/observation boundary; a renamed descriptor is not coverage.

The [dated portable ledger](SDK_PORTABLE_BALANCED_WAVE_SUCCESSOR_BOOTSTRAP_HISTORY_2026-11-01.md)
retains earlier policy, engine, recovery and failure checkpoints. Its dated
"next" instructions are historical. The
[master ledger](ENGINE_NEUTRAL_LOCOMOTION_SDK_BOOTSTRAP.md),
[research evidence contract](LOCOMOTION_GROUND_UP_RESEARCH_PROGRAM.md),
[architecture](LOCOMOTION_ARCHITECTURE.md) and
[support matrix](../sdk/release/quadruped_support_matrix.json)
retain their respective authority. Full raw evidence remains in the durable
archive identified by each closure.
