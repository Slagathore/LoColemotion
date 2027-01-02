# Locomotion Research Sources and Adoption Ledger

- **Status:** active source ledger; architecture input, not accepted LoColemotion
  evidence
- **Recorded:** 2026-07-27
- **Scope:** the original three-paper BR14A source set plus Cole's later
  controller, gait, recovery, and morphology research inputs
- **SDK destination:** [Engine-Neutral Locomotion SDK Bootstrap](../ENGINE_NEUTRAL_LOCOMOTION_SDK_BOOTSTRAP.md)
- **Active experiment:** [BR14A Quadruped Generalization Bootstrap](../BR14A_QUADRUPED_GENERALIZATION_BOOTSTRAP.md)

## Why this ledger exists

The paper files remain local, untracked research inputs. A paper path mentioned
only in chat would be easy to lose during cleanup. This file records each exact
local source, its SHA-256 identity, a portable publication URL, the ideas we
are using, and the evidence boundaries we must not silently erase.

The PDFs are not copied into Git by this change. DReCon is an ACM publication
and the morphology papers are large versioned preprints; source control policy,
redistribution rights, and repository-size cost should be decided before paper
binaries become tracked assets. A byte-identical recovery copy of each of the
three original papers is retained outside the repository under
`<evidence-root>\base-dirty-recovery-2026-07-28`.
If both local copies move, reacquire the declared version from the canonical
URL and verify the recorded SHA-256.

## Exact source inventory

| Short name | Exact local PDF | SHA-256 | Portable source |
| --- | --- | --- | --- |
| DReCon | `<repo>\DReCon.pdf` | `aee8a67b3532ca3cd3cc80b51248b2db94dfb175fcae0d653f90c9b3c70c2a54` | [ACM DOI 10.1145/3355089.3356536](https://doi.org/10.1145/3355089.3356536) |
| QWM | `<repo>\2604.08780v1.pdf` | `ae0ecb7fa7b16659b6a9ae5561176fa5c4d76788528b2ba8fc4bc533792824ae` | [arXiv:2604.08780v1](https://arxiv.org/abs/2604.08780v1) |
| UniLegs | `<repo>\2507.22653v2.pdf` | `6734394082dac95355277f477f01ea9e0ee90cb03e28cc20508632f7d11ddb31` | [arXiv:2507.22653v2](https://arxiv.org/abs/2507.22653v2) |
| Coros quadruped skills | `<repo>\paper.pdf` | `981d0e755a6eacfac68c327a8b8585afd375b38d96dbc93fb9a9c4a0b4cc8b36` | [UBC paper PDF](https://www.cs.ubc.ca/~van/papers/2011-TOG-quadruped/paper.pdf) |
| Coros supplementary material | `<repo>\supp.pdf` | `b3dc5432f7a37083860f7fab7a9254a2297f846ca0f04523f3857fc457cd6a87` | [UBC supplement PDF](https://www.cs.ubc.ca/~van/papers/2011-TOG-quadruped/supp.pdf) |

The three original local files inspected on 2026-07-27 were respectively
`3,687,182`, `50,493,393`, and `1,029,038` bytes. Hash identity, rather than
filename or size alone, decides whether a later file is the same source.

The durable recovery paths use the same filenames beneath
`<evidence-root>\base-dirty-recovery-2026-07-28`.
Their SHA-256 values were rechecked on 2026-07-28 and match the table exactly.

The later Coros paper and supplement were inspected on 2026-08-05 at
`2,197,519` and `384,761` bytes respectively. They remain untracked and are not
claimed to exist in the older recovery bundle.

## Source 1: DReCon

**Citation:** Kevin Bergamin, Simon Clavet, Daniel Holden, and James Richard
Forbes. 2019. "DReCon: Data-Driven Responsive Control of Physics-Based
Characters." *ACM Transactions on Graphics* 38(6), Article 206, 11 pages.

### What the paper actually demonstrates

- The controller composes a kinematic motion-matching reference, open-loop
  joint-level PD targets, and learned corrective offsets before sending the
  filtered targets to a physics engine. See PDF pages 2-3 and Figure 3.
- The feedback policy changes only a declared subset of joints rather than
  replacing every open-loop target. See PDF pages 2 and 4-6.
- The policy state includes target and simulated motion, direct tracking
  errors, desired velocity, velocity error, and the previous filtered action.
  See PDF page 5, Section 6.3.
- The corrective action is held across multiple simulation steps and passed
  through a recursive exponentially weighted moving average. Their experiment
  uses a 60 Hz simulation, a 30 Hz policy query rate, `k = 2`, and
  `beta = 0.2`. See PDF pages 6-7, Section 6.4 and Table 2.
- The state is resolved in heading-and-gravity-aligned frames anchored at the
  kinematic and simulated centers of mass. See PDF page 5, Section 6.3.

### What LoColemotion adopts now

1. Keep a deterministic reference controller as the authority-bearing base.
2. Define any future learned component as a bounded residual, not a hidden
   replacement controller.
3. Make raw residual, filtered residual, previous filtered residual, saturation,
   slew, update cadence, and affected actuator IDs observable receipts.
4. Keep a filter state in the canonical controller state if filtered residuals
   are enabled.
5. Express motion-state errors in an explicitly declared travel, gravity, and
   body frame instead of leaking a host engine's coordinate convention.

### What LoColemotion does not copy

- `beta = 0.2`, `k = 2`, 30 Hz, the network dimensions, and the controlled
  joint subset are results for DReCon's humanoid, simulator, and motion data.
  They are not portable quadruped constants.
- DReCon's reward is not a substitute for BR14A's strict structural, contact,
  motion, and no-cheat gates.
- Motion matching is a possible future reference generator. It is not required
  for extracting the current deterministic quadruped controller.

### Preregistered future experiment shape

If a new fresh population again exposes a lateral-correction versus
contact-progression tradeoff, development may compare:

1. the current 90-tick held correction;
2. a higher-rate unfiltered bounded correction; and
3. the same higher-rate correction with a cycle-normalized low-pass filter.

The filter must be parameterized by a time constant or a declared fraction of
the gait cycle, then compiled to the engine step rate. It must not inherit
DReCon's numeric `beta`. Each arm must record raw and filtered correction,
per-step slew, peak correction, lateral-error integral and overshoot, contact
timeouts, limb relocation, phase, and terminal support.

This prospective shape is now instantiated by the frozen BW5R-A/B/C
development family in
[`../../sdk/balanced_wave_bw5r_preregistration.json`](../../sdk/balanced_wave_bw5r_preregistration.json).
The three arms use time constants of `1/32`, `1/16`, and `1/8` of the fixed
gait cycle. Those constants, the complete `174`-world comparison, filter
diagnostics, selection rule, and disjoint future reservations were frozen
before the first BW5R physics world. This is use of DReCon's experiment and
composition pattern, not a transfer of its learned policy, query rate, numeric
filter coefficient, humanoid constants, or empirical claims.

## Source 2: QWM morphology conditioning

**Citation:** Mohamad H. Danesh, Chenhao Li, Amin Abyaneh, Anas Houssaini,
Kirsty Ellis, Glen Berseth, Marco Hutter, and Hsiu-Chin Lin. 2026. "Toward
Hardware-Agnostic Quadrupedal World Models via Morphology Conditioning."
arXiv:2604.08780v1.

### What the paper actually demonstrates

- Static physical structure is supplied explicitly rather than inferred only
  from motion history. The morphology vector contains hip offset, thigh and
  shank length, knee-configuration style, stance length and width, stance
  aspect ratio, logarithmic total mass, trunk-mass ratio, and actuator torque
  density. See PDF pages 4-5, Section IV-A, and page 22, Table III.
- Static morphology and dynamic proprioception use separate encoder towers
  before fusion, and morphology is injected into the recurrent transition at
  every time step. See PDF page 5, Section IV-B.
- Per-robot adaptive reward normalization prevents one hardware family's
  reward scale from dominating pooled model training. The authors explicitly
  call it a practical stabilizer, not a guarantee of equivalent reward meaning.
  See PDF page 5, Section IV-C.
- Held-out morphologies near the training cohort transfer substantially better
  than the Unitree B2 extrapolation outlier. The authors describe the result as
  distribution-bounded interpolation, not a universal physics engine. See PDF
  pages 1 and 8-9, Section V-D and the conclusion.
- Their coverage analysis uses standardized morphology features and Euclidean
  distance. Interpolation examples are within `d < 1.15`; B2 is approximately
  `d = 5.3` from its nearest training exemplar and performs poorly. See PDF
  page 8.

### What LoColemotion adopts now

The next newly preregistered generated-family campaign should add two
output-only, no-world-reconstructable receipts:

```text
sporespore_morphology_feature_receipt_v1
sporespore_morphology_coverage_receipt_v1
```

The feature receipt should preserve both generator intent and compiled physical
reality:

- signed generator coordinates and normalized scale values;
- topology family and ordered limb count;
- hip/support longitudinal and lateral extents;
- support aspect ratio;
- upper, lower, and total leg reach;
- foot radius relative to leg reach;
- total mass, trunk-mass ratio, and front/rear mass imbalance;
- projected center of mass and nominal support margin;
- normalized yaw inertia;
- motor impulse or torque authority relative to body weight and lever arm; and
- the fixture, controller, clock, solver, and feature-schema digests.

The coverage receipt should include:

- reference cohort ID and digest;
- feature ordering, units, and normalization constants;
- raw and standardized feature vectors;
- nearest validated morphology ID and distance;
- maximum single-axis excursion;
- declared coverage shell;
- `SUPPORTED`, `EDGE`, or `OUT_OF_DISTRIBUTION` status; and
- the policy governing that status.

Initially those statuses are diagnostic. A distance threshold becomes an
acceptance or controller-selection input only in a later preregistration that
freezes its reference cohort, normalization, metric, threshold, and response
before new bodies are generated or observed.

### Read-only GQ diagnostic already learned

After GQ12 was rejected, the 20 already-opened GQ11 bodies were used as a
development reference cohort. The six signed generator axes were standardized
on that cohort and ordinary Euclidean nearest-neighbor distance was calculated
for the 12 opened GQ12 selection bodies.

- `gq12_generated_s126`, the sole GQ12 lateral failure, was nearest to
  `gq11_generated_s1005` at distance `1.546`.
- `s1005` was itself GQ11's R2 lateral-drift failure.
- `s126` ranked only seventh-farthest among the 12 GQ12 bodies.
- `s132` was farthest at distance `3.122` and passed.

This indicates a recurring lateral-control neighborhood, but it also shows
that simple unsigned distance does not predict failure. The current scalar
morphology-interaction score sums products of absolute normalized deviations
and therefore discards the signs and semantic combinations that the later
piecewise controller branches recover manually.

This calculation is a post-result development diagnostic, not GQ12 evidence,
not an accepted coverage model, and not permission to classify future bodies
after observing their outcomes. The future no-world receipt must reconstruct
the calculation before it can become durable machine-verifiable data.

### GQ13 receipt result and ordering lesson

GQ13 implemented the signed feature receipt and cohort-distance coverage
receipt described above. In the exact one-shot selection, eleven queries were
`SUPPORTED` and one was `EDGE`; physical outcomes nevertheless included four
failures spanning lateral drift, anchor error, and foot relocation. This
confirms the earlier warning: coverage status describes proximity to a frozen
cohort, not guaranteed controller success.

The new dynamic-support trace produced zero samples because four active contact
points were passed in semantic receipt order rather than support-polygon
perimeter order. A no-world rectangle reproduced the exact failure as
`SPATIAL_DYNAMIC_SUPPORT_POLYGON_DEGENERATE`. Future topology schemas must
therefore keep at least two explicit order contracts:

1. canonical semantic token order for identity, masks, receipts, and JSON; and
2. geometric perimeter or hull order for polygon algorithms.

Conflating these is not merely a quadruped bug: any variable-topology SDK that
lets token enumeration imply geometry can produce self-intersections,
solver-dependent results, or silent cross-engine disagreement. The GQ13
negative report and exact evidence path are retained in
[`BR14A_QUADRUPED_GENERALIZATION_BOOTSTRAP.md`](../BR14A_QUADRUPED_GENERALIZATION_BOOTSTRAP.md).

### What LoColemotion defers

- A learned world model is optional and comes after deterministic semantics,
  cross-engine conformance, and a sufficiently broad morphology corpus.
- Adaptive reward normalization is relevant only when learning from pooled
  heterogeneous reward streams. It must never normalize away strict safety,
  contact, or structural failures.
- A fixed quadruped feature vector is an interim representation. Variable
  kinematic trees require ordered body/limb tokens or a graph representation.

## Source 3: UniLegs

**Citation:** Weijie Xi, Zhanxiang Cao, Chenlin Ming, Jianying Zheng, and Guyue
Zhou. 2025. "UniLegs: Universal Multi-Legged Robot Control through
Morphology-Agnostic Policy Distillation." arXiv:2507.22653v2, IROS 2025.

### What the paper actually demonstrates

- The method first trains a specialist PPO teacher for each morphology, then
  distills those teachers into one Transformer student. See PDF pages 1 and
  3-4.
- Training covers three quadrupeds plus six-legged and eight-legged variants.
  The held-out zero-shot evaluation uses one similar quadruped, Unitree Go2.
  See PDF page 4, Section IV-A.
- The Transformer student reaches `94.47%` of normalized teacher reward over
  training morphologies and `72.64%` on the unseen Go2. The comparable MLP
  reaches `90.45%` and `69.29%`. See PDF page 5, Table III.
- The deployed student uses normalized joint-position targets tracked by a PD
  controller. See PDF page 3, Section III-B.

### What LoColemotion adopts now

1. Replace quadruped-only runtime dictionaries with an ordered topology schema:
   body tokens, joint tokens, limb tokens, contact tokens, and actuator tokens.
2. Give every token a stable semantic ID and declared parent/child or attachment
   relationship; array position alone must not define anatomy.
3. Define masks and deterministic ordering for absent, passive, or
   non-contacting limbs before introducing a variable-topology policy.
4. Preserve specialist deterministic controllers and their evidence as
   teachers or reference oracles if later policy distillation is attempted.
5. Score any distilled policy against the exact specialist gates per
   morphology, not only aggregate normalized reward.

### What LoColemotion does not claim

- One held-out quadruped does not establish arbitrary unseen topology.
- Normalized reward is not equivalent to passing every LoColemotion locomotion,
  contact, structure, safety, and evidence gate.
- Attention is a promising variable-relationship mechanism, not a reason to
  choose a Transformer before the engine-neutral token contract and baseline
  corpus exist.

## Source 4: Coros quadruped skill controllers

**Citation:** Stelian Coros, Andrej Karpathy, Ben Jones, Lionel Reveret, and
Michiel van de Panne. 2011. "Locomotion Skills for Simulated Quadrupeds."
*ACM Transactions on Graphics* / SIGGRAPH 2011.

### What the paper actually demonstrates

- One dynamically simulated dog performs six named gaits—walk, trot, pace,
  canter, transverse gallop, and rotary gallop—plus declared transitions,
  turning, sitting, lying down, standing up, manually designed get-up from a
  fall, and parameterized leaps over gaps and obstacles and onto or off low
  platforms.
- The controller is genuine forward-dynamics control, not rendered
  visualization. It combines gait graphs, per-leg stance/swing trajectories,
  front and rear leg frames connected by a flexible spine, joint PD torque,
  and leg- and phase-specific internal virtual forces mapped through a
  Jacobian transpose. Offline optimization tunes many gait and leap
  parameters.
- Robustness is tested against fixed-time pushes in eight front/rear and
  cardinal-direction combinations and against a series of low terrain steps.
  The terrain height is queried at the beginning of swing; this is useful
  reactive traversal evidence, not arbitrary rough-terrain coverage.
- The supplement retains experimental gait graphs, parameterized leap
  capability plots, and representative leg-torque traces.

### The exact generalization boundary

This is a broad **skill-repertoire result** and a strong controller-design
reference. It is not an arbitrary-morphology or cross-engine result:

- the only physical model is an approximately `34 kg` female German shepherd
  with `30` links and `67` internal degrees of freedom;
- the only reported engine is ODE with its iterative solver at `1000 Hz`;
- the ground coefficient is fixed at `1.0`, self-collision is disabled, and
  hip and shoulder joint limits are omitted because they destabilized that ODE
  setup;
- pushes use a finite fixed schedule, the terrain consists of low steps, and
  the authors explicitly present broader animal transfer as future work; and
- the get-up controller is manually authored, acknowledged as difficult, and
  shown for that dog. It does not prove recovery from arbitrary orientations,
  impulses, morphologies, contacts, or engines.

Accordingly, LoColemotion may say that the paper establishes these capabilities
for its declared single-dog ODE system. It may not import them as evidence that
our SDK already turns, self-rights, runs, traverses arbitrary terrain, or
generalizes across morphology or engines.

### What LoColemotion adopts

1. Treat gait families and transitions as explicit versioned controller-graph
   records, not hidden conditionals inside one walking controller.
2. Keep stance and swing phase schedules explicit and receipt-bearing. Our
   scheduler already supplies the right semantic home for this idea.
3. Retain leg- and phase-specific virtual-force control as a serious successor
   branch. The portable core already has centroidal support commands and
   endpoint-force-to-joint `J^T` mapping, so the paper validates the direction
   of that architecture without supplying LoColemotion's gains or acceptance.
4. Separate front and rear support-frame intent where fast-gait or flexible-
   spine work eventually requires it, while keeping the public topology
   contract body-plan-neutral.
5. Model get-up, stand, sit, lie, jump, and gait transition as separately
   versioned skills with explicit entry conditions, exit conditions, failure
   states, and prospective physical campaigns. A successful walking policy is
   not presumed to possess any of them.

### What LoColemotion does not copy

- No ODE timestep, friction coefficient, torque limit, push magnitude, gait
  period, virtual-force curve, PD gain, foot trajectory, or optimized parameter
  transfers without a new dimensional derivation and prospective campaign.
- Disabling self-collision or joint limits is not an acceptable hidden route to
  passing LoColemotion morphology, recovery, or release gates.
- The current Explorer kick is a real-physics development interaction, but the
  paper cannot turn that button into recovery evidence. Get-up and kick
  recovery remain distinct prospective skill campaigns.

## Adoption map

| Paper-derived idea | Immediate bootstrap effect | First allowed implementation stage |
| --- | --- | --- |
| Explicit signed morphology features | Add output-only feature and coverage receipts to the next fresh generated-family preregistration | GQ follow-on |
| Distribution support boundary | Report diagnostic coverage state; fail closed for unsupported production use | GQ follow-on and SDK core |
| Reference plus bounded correction | Preserve deterministic controller and define a residual interface | SDK semantics v1 |
| Filtered residual action | Preregister only after a new opened-body failure motivates it | GQ development or later learned residual |
| Static/dynamic separation | Separate morphology spec from runtime state in the SDK ABI | SDK semantics v1 |
| Variable limb relationships | Use ordered semantic topology tokens, not four hardcoded limbs | Multi-leg SDK phase |
| Specialist-to-student distillation | Retain deterministic specialists as teachers and conformance oracles | Learned policy phase |
| Morphology-conditioned world model | Optional predictive layer after coverage and adapter conformance | World-model phase |
| Heterogeneous reward normalization | Training-only equalizer; never a safety-gate normalizer | Pooled ML training phase |
| Explicit gait and skill graphs | Version controller families, transitions, entry/exit states, and receipts | Turning/running/recovery successors |
| Phase-specific internal virtual forces through `J^T` | Build on portable centroidal and endpoint-force mapping without importing paper gains | Balance and fast-gait successors |
| Dual front/rear support frames and flexible spine | Preserve as an optional topology-aware abstraction | Flexible-spine quadruped phase |

### Post-C6 incorporation

The retained C6/C6R negative results and
[post-C6 live-code audit](../SDK_POST_C6_AUDIT_2026-07-28.md) now make three
paper-derived boundaries concrete in
[ADR-016](../adr/ADR-016_PORTABLE_STABILITY_AND_MULTI_ENGINE_ORDER.md):

1. DReCon's composition pattern supports retaining Candidate 35 as a
   deterministic oracle while a new, separately identified, bounded and
   receipted stability contribution is commissioned in shadow before
   authority. DReCon does not supply the stability gains.
2. QWM's static/dynamic separation supports keeping immutable morphology in
   `MorphologySpec` while Locomotion Semantics v2 adds ordered runtime body and
   support-contact state. QWM's learned embedding and distance results do not
   certify the six-axis physical domain.
3. UniLegs' variable-relationship lesson supports keeping semantic token order
   separate from geometric support-hull order and retaining deterministic
   specialists before any cross-topology distillation.

None of the three sources validates LoColemotion's `1.8` material, supplies a
portable friction interval, proves rough-terrain/push/latency robustness, or
establishes cross-engine trajectory tolerances. Those values and claims remain
prospective LoColemotion experiments.

## Primary MuJoCo semantics used by the VH2/VH3 host experiments

The prospective `C6-MJC-HC-VH2` design also relies on narrower engine semantics
from MuJoCo's primary documentation and source. These references explain the
design; the experiment separately pins and hashes the exact installed `3.11.0`
wheel files that can affect its result.

- [MuJoCo XML actuator reference](https://github.com/google-deepmind/mujoco/blob/main/doc/XMLreference.rst)
  defines the native `velocity` shortcut as a stateless SISO velocity servo:
  fixed gain `kv` plus an affine velocity bias of `-kv`. It explicitly says a
  position actuator must be combined with it to form a PD controller and
  recommends the `implicit` or `implicitfast` integrators for velocity
  actuators. VH2 therefore declares no native position target or independent
  position feedback and uses `implicitfast`.
- [MuJoCo simulation pipeline](https://github.com/google-deepmind/mujoco/blob/main/doc/programming/simulation.rst)
  documents that `mj_step` advances one model timestep and that actuation,
  acceleration, constraints, and integration are distinct pipeline stages. In
  the documented split, `mj_step2` computes actuation and acceleration before
  invoking the implicit integrator. Five `1/600 s` calls per unchanged
  `1/120 s` portable-controller command are consequently a declared host
  integration schedule, not five controller decisions. It also means that a
  later `mj_forward` on a copied post-integration state computes a new force for
  that resulting state; it does not recover the actuation used during the
  already completed step.
- [MuJoCo API function reference](https://github.com/google-deepmind/mujoco/blob/main/doc/APIreference/functions.rst)
  documents `mj_fwdActuation` as the stage that computes generalized actuator
  force `qfrc_actuator`, and `mj_fullM` as the sparse-to-dense conversion for
  the joint-space inertia matrix. The exact pinned MuJoCo `3.11.0` Python
  binding exposes sparse inertia as `MjData.M` and wraps the dense conversion
  as `mj_fullM(model, data, writable_dense_destination)`; it does not expose
  `MjData.qM`. VH2 incorrectly used the older/internal `qM` name and closed
  implementation-invalid before its first `mj_step`. The distinct VH3
  successor uses dense `mj_fullM` readback and freezes three zero-world
  binding-surface canaries—`M` presence, `qM` absence, and the exact wrapper
  signature—before model construction.
- The same primary XML/API references distinguish scalar actuator-space force
  (`actuator_force`, also exposed by an `actuatorfrc` sensor) from generalized
  joint-space force (`qfrc_actuator`). VH2 retains both on every internal trace
  row and requires their unit-gear mapping to agree; it does not silently use
  one as a substitute for the other.

These sources make the intended actuator interpretation and measurement
boundary auditable. VH2 produced no interpretable physical grid: one model was
constructed, zero steps and zero cells completed, and no report was serialized.
VH3 corrected the binding and completed all 24 worlds, but then exposed a
second implementation defect. Its trace called `mj_step`, copied the resulting
state to another `MjData`, called `mj_forward`, and recorded the recomputed
post-state `actuator_force` and `qfrc_actuator`; it multiplied that value by
`dt` as though it were completed-step impulse. The frozen `22/24` output is
therefore neither a scientific positive nor negative. A zero-world momentum
diagnostic reconstructs capped steps in all 24 cells and guides a new temporal-
instrumentation successor, but cannot retroactively promote VH3. These sources
do not prove that the successor will pass, that MuJoCo can carry BW19V, or that
MuJoCo walks. Those questions remain behind a corrected host gate and later
selected-policy evidence gates.

VH4 implements the allowed distinct correction using the same primary source
semantics. The split `mj_step1`/`mj_step2` pipeline exposes the force retained
by the completed integration before a separate copied-state `mj_forward`
recomputes actuator force for the post-state. Under the exact scalar
`implicitfast` fixture, this yields two deliberately different checks:
saturated pre-step force times `dt` equals momentum-inferred motor impulse;
unsaturated pre-step force times `dt` is only a conservative budget, while
post-state force times `dt` equals the momentum-inferred impulse. The
prospective gate pins both relations and a temporal-distinction witness. This
source grounding justifies the experiment design; it does not supply a VH4
physical result or prove MuJoCo locomotion.

The subsequently executed VH4 grid passed `24/24` with all 43,200 temporal
trace rows and both source-grounded momentum relations intact. This makes the
exact pinned five-substep host profile a positive LoColemotion finite
characterization; it does not turn the MuJoCo documentation into locomotion
evidence, nor does it establish BW19V walking, cross-engine trajectory
equivalence, or any continuous actuator domain. Those remain separate physical
questions.

## 2026-08-05 MuJoCo, MJWarp, and Coros local source inventory

Cole supplied the following local research inputs at the repository root. They
remain intentionally ignored source material rather than committed project
authority. The hashes make the reviewed versions identifiable without treating
the files as LoColemotion evidence:

| Local file | Bytes | SHA-256 |
| --- | ---: | --- |
| `mujoco_mjx.pdf` | 65,674 | `88c619021588fc64591f3dffd15f04381cbfa478482b857ecce364c3b3e10eb4` |
| `mujoco.readthedocs.io_en_stable__sources_computation_index.rst.txt.pdf` | 102,375 | `1b7e6798557ea853dcdf57910a6a41ec21475b25ba0f0bb5235961a8a7e021ac` |
| `mujoco.readthedocs.io_en_stable__sources_mjwarp_index.rst.txt.pdf` | 50,868 | `4629646b721ee078c80b69262569c4feef3672b8cc3e128266c45077f9126a05` |
| `mujoco.readthedocs.io_en_stable__sources_modeling.rst.txt.pdf` | 90,778 | `f8279e8a0f9afb863519e437ca94618db90c3f8115becb80542e9045532d722e` |
| `mujoco.readthedocs.io_en_stable__sources_programming_index.rst.txt.pdf` | 29,570 | `0b7e9d94788f1ce3eb5e9aef21d217cdb63fd9dfc91d10bb6bec4d49b0f05b9e` |
| `mujoco.readthedocs.io_en_stable__sources_python.rst.txt.pdf` | 53,858 | `13676b3d6d7c4210ef993ded1aa3b3ab8432b196d5b290ba6bb2a0f3b1cfac2b` |
| `paper.pdf` — *Locomotion Skills for Simulated Quadrupeds* | 2,197,519 | `981d0e755a6eacfac68c327a8b8585afd375b38d96dbc93fb9a9c4a0b4cc8b36` |
| `supp.pdf` — Coros supplemental material | 384,761 | `b3dc5432f7a37083860f7fab7a9254a2297f846ca0f04523f3857fc457cd6a87` |
| `binary.zip` — corresponding Coros demonstration binary/assets | 3,244,640 | `9f4dbe52731559b6583dc617d4bc86f8ce3350d6f6e8ead4b47c1f94fdbe36b3` |

Current primary online authorities are the
[MuJoCo repository](https://github.com/google-deepmind/mujoco),
[MuJoCo documentation](https://mujoco.readthedocs.io/en/stable/overview.html),
[MuJoCo Warp repository](https://github.com/google-deepmind/mujoco_warp), and
[MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie).
The reviewed MJWarp documentation exposes batched `nworld` models/data, CUDA
graph capture, supported per-world model fields for domain randomization, and
examples at thousands of worlds. It is designed for NVIDIA GPU throughput,
not guaranteed low latency, and does not implement every MuJoCo feature or
automatic differentiation.

Engineering consequence: MJWarp is the preferred Tier 2 discovery/training
plane, not a qualification authority. Start with topology-compatible buckets,
retain every descriptor/seed/model/outcome, train one canonical provider, and
then validate it independently in ordinary CPU MuJoCo, Rapier/Parry, and
Godot/Jolt. A 5,000-world target remains a benchmark-dependent campaign design,
not an assumed local capacity.

## Source 5: generalist and multi-morphology locomotion programs

The following work prevents an incorrect novelty claim that generalized robot
control has never been attempted:

- [Shared Modular Policies](https://proceedings.mlr.press/v119/huang20d.html)
  learns structure-aware modular policies and evaluates transfer across robot
  designs;
- [MetaMorph](https://arxiv.org/abs/2203.11931) conditions a Transformer policy
  on robot morphology across a procedurally generated design distribution;
- [Universal Morphology Control](https://proceedings.mlr.press/v202/xiong23a.html)
  is explicitly aimed at one controller across morphology;
- [URMA](https://proceedings.mlr.press/v270/bohlinger25a.html) studies one policy
  across distinct quadruped robots and tasks; and
- [LocoFormer](https://proceedings.mlr.press/v305/liu25a.html) uses long-context
  adaptation and a very large procedurally generated robot population to
  evaluate a single policy on unseen legged and wheeled robots.

These are meaningful generalization results. Their typical unit of delivery is
a research policy, generator, benchmark, or training codebase inside a chosen
simulation stack. They do not collectively supply LoColemotion's public ABI,
three unrelated native engine adapters, host characterization, deterministic
fallback, OOD/refusal contract, real-physics editor, immutable evidence chain,
clean-room package, or long-term support matrix.

LoColemotion therefore does not claim to have invented universal morphology
control. Its prospective contribution is the integration: a developer-facing,
procedurally conditioned, multi-engine locomotion SDK whose provider, fallback,
support limits, evidence, and provenance are executable. Training reward and a
finite held-out robot set cannot be substituted for the release contract's
physical or continuous-domain gates.

## Primary Godot JSON semantics used by the R23D57 transport gate

- [Godot 4.7 `JSON.stringify` reference](https://docs.godotengine.org/en/4.7/classes/class_json.html#class-json-method-stringify)
  defines `String stringify(data, indent = "", sort_keys = true,
  full_precision = false)` and documents that enabling `full_precision`
  includes additional float digits to guarantee exact decoding. R23D57 uses
  the explicit four-argument call `JSON.stringify(data, "", true, true)`.
- This primary API contract justifies the transport mechanism, not a locomotion
  claim. LoColemotion separately proves the concrete Godot 4.7 writer and
  CPython reader over 35 production-shaped records, negative controls, and the
  unchanged evaluator boundary.
- The documentation does not justify changing the physical `2.5e-7`
  configured-readback tolerance, loosening the `1e-15` evidence predicate,
  promoting R23D56 raw rows, or inferring behavior for another Godot version,
  JSON implementation, engine, morphology, or physical population.
- LoColemotion's immutable R23D57 zero-world closure separately binds the exact
  Godot 4.7 and CPython 3.11.9 runtimes, clean-pushed source commit
  `95f6acf3d52bcaffda84833dc59d39a38f8c7f42`, 35-record cohort, boundary
  controls, and replay result. That executable evidence closes only the cited
  transport mechanism; it supplies no physical or turning authority.

## R24D6 observed Godot JSON parse and Variant-type boundary

- The R24D6 result uses the same pinned Godot `JSON.stringify` source boundary
  but distinguishes decimal fidelity from Variant-type preservation.
  Full-precision serialization preserved exact binary32-derived float values;
  it did not restore integer types lost when the synthetic JSON template was
  parsed into runtime Variants.
- The exact clean-pushed source
  `55032839756cc8a9089a2a4eb4e06db71ab99ca4` and retained custom Godot/Jolt
  runtime produced `313` integer-to-double projections across `21` normalized
  path families. `234` values across `9` families were subject to the frozen
  evaluator's strict integer predicates, with the first failure at
  `$.fixture.collision_layer`.
- This is repository-owned finite runtime evidence, not a claim that every JSON
  implementation or Godot version has identical behavior. Its immutable
  authority is
  [`../../sdk/recovery/r24d6_godot_jolt_one_hinge_telemetry_zero_world_failure_closure_v1.json`](../../sdk/recovery/r24d6_godot_jolt_one_hinge_telemetry_zero_world_failure_closure_v1.json).
  The attempt opened zero worlds and grants no recovery, prone-to-standing,
  turning, equivalence, physical-acceptance, or release authority.

## R24D7 prospective integral-Variant restoration boundary

- R24D7 treats R24D6's 313 observed integer-to-double projections as a finite
  repository-owned design input, not as a population estimate or permission to
  rewrite R24D6. The immutable R24D6 closure and audit remain exact predecessor
  bindings.
- The prospective schema enumerates 21 normalized path families and all 313
  intended integral occurrences. Restoration is permitted only for declared,
  finite, exactly integral parsed floats and must preserve their numerical
  values. No heuristic inference from a field name or observed outcome is
  allowed.
- The evaluator requires integer Variants at all 313 locations and rejects one
  type-loss mutation from every family, alongside 29 inherited controls. This
  is an executable adequacy argument for the bounded serialized-envelope
  oracle, not evidence about native motor behavior.
- Exact clean-pushed source
  `ab6e763e466db86ea1d6fea6b72a23a68ff63587` subsequently passed the complete
  official zero-world qualification with all 313 intended integers restored and
  actual `0/0/0` execution. This is bounded repository transport evidence, not
  native telemetry characterization.
- The sole physical development attempt exposed a distinct timing-control
  defect. Pinned Godot/Jolt source shows `_integrate_forces` is delivered from
  `flush_queries` after `JoltSpace3D::step` cleared `stepping`, so the probe did
  not test the native binding's active-step refusal. The immutable closure is
  [`../../sdk/recovery/r24d7_godot_jolt_one_hinge_telemetry_physical_failure_closure_v1.json`](../../sdk/recovery/r24d7_godot_jolt_one_hinge_telemetry_physical_failure_closure_v1.json).
  It grants no telemetry, recovery, prone-to-standing, turning, equivalence,
  physical-acceptance, or release authority.

## R24D8 pinned Godot/Jolt step-order boundary

- The R24D8 timing design is grounded in exact source at Godot `4.7-stable`
  commit `5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88`, not in a generic callback
  assumption. `SceneTree::physics_process` emits `physics_frame` before the
  main loop later calls `PhysicsServer3D::step`.
- In the pinned Jolt integration, `JoltSpace3D::step` sets its stepping flag,
  calls `PhysicsSystem::Update`, then performs the prospective telemetry
  capture before `_post_step` and before clearing the flag. The public telemetry
  method explicitly refuses reads while that flag is true.
- Bundled Jolt's `ConstraintManager` calls `SetupVelocityConstraint` only for
  active constraints, and `TwoBodyConstraint::IsActive` requires at least one
  connected active body. This supplies the exact source basis for the declared
  sleeping stale-snapshot negative control; it is not a claim about another
  Jolt revision or another engine.
- The combined patch is retained at
  [`../../sdk/adapters/godot/engine_patches/godot_4_7_jolt_motor_telemetry_active_step_snapshot_v2.patch`](../../sdk/adapters/godot/engine_patches/godot_4_7_jolt_motor_telemetry_active_step_snapshot_v2.patch)
  with raw SHA-256
  `9629982deb74da1d3e16ea8eaff7cefef7c37a33f407c4cd777e332f05ff376c`.
  Its local compile and mutation checks are development evidence only. The
  official cold zero-world qualification and physical timing question remain
  unexecuted at this boundary.

## R24D9 source-derived numerical bound

- The R24D9 numerical characterization retains the exact Godot `4.7-stable`
  source identity `5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88` and the exact combined
  Godot/Jolt v2 patch SHA-256
  `9629982deb74da1d3e16ea8eaff7cefef7c37a33f407c4cd777e332f05ff376c`.
- Its sole hard numerical comparison comes from the frozen native motor clamp:
  `max(abs(min_torque_limit_nm), abs(max_torque_limit_nm)) * solver_step_s`.
  This is a source/configuration identity check, not an empirical threshold and
  not a value selected from R24D7 or R24D8 observations.
- Exact declaration authority is
  [`../../sdk/recovery/r24d9_godot_jolt_one_hinge_numerical_telemetry_characterization_preregistration_v1.json`](../../sdk/recovery/r24d9_godot_jolt_one_hinge_numerical_telemetry_characterization_preregistration_v1.json).
- The implemented evaluator uses the source-derived clamp only as a descriptive
  recomputation and explicitly accepts adverse finite cap outcomes. Its
  implementation identity and `46` negative controls are bound by
  [`../../sdk/recovery/r24d9_godot_jolt_one_hinge_numerical_telemetry_validation_manifest.json`](../../sdk/recovery/r24d9_godot_jolt_one_hinge_numerical_telemetry_validation_manifest.json).
  Four failed serialization diagnostics and one local compatibility pass are
  retained in
  [`../../sdk/recovery/r24d9_precommit_zero_world_diagnostics_v1.json`](../../sdk/recovery/r24d9_precommit_zero_world_diagnostics_v1.json);
  they contain no native numerical observation. Numerical residuals, sign,
  work, and cap behavior remain unobserved under R24D9 until its own complete
  cold zero-world gate and prospective physical freeze pass.

## R24D24 primary MuJoCo contact-geometry semantics

- The [MuJoCo `mjContact` API reference](https://mujoco.readthedocs.io/en/stable/APIreference/APItypes.html#mjcontact)
  defines `pos` as the midpoint between the two nearest geom points, `dist` as
  their signed distance with penetration negative, and the first `frame`
  vector as the normal from geom 0 to geom 1.
- R24D24 therefore reconstructs the two nearest surface points exactly as
  `geom0 = pos - dist * normal / 2` and
  `geom1 = pos + dist * normal / 2`, then selects the point belonging to the
  named torso geom. This source-derived algebra adds no empirical penetration
  threshold or margin.
- The documentation justifies the observer definition, not its physical
  outcome. The separately frozen native R24D24 decision supplies the bounded
  evidence that the observer preserves ventral-prone classification through
  the two declared MuJoCo settling steps.

## R24D31/R24D32 MuJoCo native-work source boundary

- The official [MuJoCo simulation pipeline](https://github.com/google-deepmind/mujoco/blob/main/doc/programming/simulation.rst)
  separates `mj_step1`, control assignment, `mj_step2`, and integration. R24D31
  therefore copies generalized velocity at the split-step pre-integration
  boundary instead of inferring it from a later mechanical-energy residual.
- The official [`mjData` API reference](https://mujoco.readthedocs.io/en/stable/APIreference/APItypes.html#mjdata)
  exposes actuator, constraint, damper, fluid, and adhesion generalized-force
  fields as distinct native sources. R24D31 retains their signed work terms
  separately; R24D32 checks their step and cumulative sums on every retained
  physical observation.
- This documentation supports source semantics, not physical adequacy. The
  two-step R24D32 integration smoke proved only that the exact source/runtime
  path instantiated and satisfied its declared invariants. The later qualified
  finite decision completed `1,520` outer steps and independently confirmed all
  component identities, but retained a `0.7256340038771327 J` minimum raised
  residual against the unchanged `0.25 J` limit. The cited APIs justify the
  source fields and split-step measurement boundary; they do not identify the
  remaining residual as numerical integration, force staging, missing work, or
  threshold error. That distinction requires retained-trace and frozen-source
  diagnosis before another physical successor.

## R24D32 implicit-step diagnosis source refinement

- MuJoCo's official [computation documentation](https://mujoco.readthedocs.io/en/stable/computation/)
  describes `implicit` and `implicitfast` as velocity-implicit methods whose
  effective solve uses derivatives of smooth generalized forces with respect
  to velocity. Those derivatives include actuation; this matters for the exact
  direct velocity servos used by R24D32.
- Combining that primary-source fact with the frozen route establishes a source
  mismatch: R24D32 retained reported force times pre-integration velocity,
  while its integrator's discrete velocity update contains a velocity-dependent
  actuator term not represented by that product.
- The retained endpoint-centered projection is LoColemotion evidence, not an
  external claim and not an accepted replacement formula. It materially lowers
  the discrepancy but still misses the frozen gate. Per-native-substep
  measurement and independent zero-world algebra are required before a v3
  ledger can be qualified.

## Research-use rules

1. Paper claims are external observations. They do not enter accepted
   LoColemotion knowledge merely because this ledger cites them.
2. A paper-derived behavior change must be separately developed on already
   opened bodies, removed, preregistered, implemented, frozen, and tested on a
   fresh population before it can support a LoColemotion claim.
3. Source hashes identify the reviewed PDF versions. A later paper revision
   must receive a new row or explicit supersession note.
4. Strict physics and safety gates remain unnormalized booleans. Reward or
   score improvements cannot cancel a contact, structure, no-cheat, timeout, or
   containment failure.
5. Engine-neutral semantics must never erase engine-specific observation
   quality. Contact points, normals, impulses, solver settings, and actuator
   behavior retain provenance and capability labels.
6. The SDK must expose out-of-distribution status and bounded fallback behavior
   rather than silently pretending that a morphology or adapter is certified.
7. Campaign dependencies that require raw checkout-to-Git-blob identity must
   declare a platform-stable line ending instead of relying on host defaults.

## R24D33 MuJoCo 3.11 implicit-step source binding

- The tagged MuJoCo 3.11
  [`mj_implicitSkip` source](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
  constructs the `implicitfast` solve from `qfrc_smooth + qfrc_constraint`
  and `M - timestep * qDeriv`, then advances velocity with the solved
  acceleration. The reviewed raw source digest is
  `sha256:f44d0de9a2f81faf58812c70b97bf0e64070561134e4c7f6a46e3a176e8fd862`.
- The tagged
  [`mjd_actuator_vel` source](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c)
  maps actuator velocity derivatives through `actuator_moment` and skips an
  actuator's derivative when its reported scalar force is at either force
  limit. The reviewed raw source digest is
  `sha256:1bd041b6ccc61e51d771d7f07bc707d10496d60db07d81755c972f4c56310c35`.
- Those source branches justify R24D33's algebra for the exact direct scalar
  velocity-servo subset. They do not establish that the later full trajectory
  meets LoColemotion's unchanged energy gate; physical adequacy remains a
  distinct prospective native result.
- The one official R24D33 qualification at clean-pushed source
  `4e7a94daebec600621cfeb6a1eaee54f43c8a196` retained its complete source and
  toolchain manifest and passed all declared source-derived controls without
  constructing or stepping a model. This qualifies the cited source mapping;
  it adds no empirical or physical claim.

## R24D34 MuJoCo split-step route binding

- The tagged MuJoCo 3.11
  [`mj_step1` and `mj_step2` source](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
  fixes the public split-step order used by R24D34. After `mj_step1` and control
  assignment, `mj_step2` evaluates actuation, acceleration, constraints,
  acceleration sensors, and acceleration validity before dispatching the
  selected integrator. The reviewed file is the same R24D33-bound source with
  digest
  `sha256:f44d0de9a2f81faf58812c70b97bf0e64070561134e4c7f6a46e3a176e8fd862`.
- R24D34 reproduces those public force and constraint stages in their tagged
  order only to expose a serialized preintegration snapshot, then calls the
  genuine `mj_implicit` entry point exactly once. It does not call `mj_step2`
  on that route and does not perform a second solve or integration. The
  historical v2 ledger remains beside the v3 ledger for every retained native
  substep.
- This source binding supports the route's staging and interpretation, not its
  physical adequacy. The prospective bounded smoke may establish only that the
  qualified production path instantiates, steps, and satisfies its declared
  in-run invariants. It cannot answer recovery behavior, threshold adequacy,
  population coverage, cross-engine equivalence, or SDK release readiness.

## R24D34/R24D35 MuJoCo sparse actuator-moment representation

- The tagged MuJoCo 3.11 public
  [`mjData` definition](https://github.com/google-deepmind/mujoco/blob/3.11.0/include/mujoco/mjdata.h)
  declares `moment_rownnz` and `moment_rowadr` per actuator-output row,
  `moment_colind` per nonzero, and `actuator_moment` as `nJmom` stored values.
  The pinned local 3.11.0 header reviewed after the R24D34 invalid smoke has
  byte length `26294` and digest
  `sha256:e5c1f0bfc1d9338849e05728e94186ff33c66bfc173c853459e5e0f8aa86131c`.
- The tagged
  [`mjModel` definition](https://github.com/google-deepmind/mujoco/blob/3.11.0/include/mujoco/mjmodel.h)
  defines `nJmom` as the number of nonzeros in the sparse actuator-moment
  matrix. The reviewed pinned header has byte length `66202` and digest
  `sha256:2f25d9f7c340acaf018c6502ae01aaac8f2d7487dd6a8f9a605256bfc6c9db67`.
- MuJoCo's public
  [`mju_sparse2dense` API](https://mujoco.readthedocs.io/en/stable/APIreference/APIfunctions.html#mju-sparse2dense)
  is the R24D35 expansion authority. R24D34 instead treated the raw sparse
  value buffer as dense and failed its own shape guard before `mj_implicit`.
  These sources establish the representation defect and successor design; they
  do not establish any recovery behavior, energy-threshold result, or standing
  claim.

## R24D70 Godot/Jolt contact-impulse source adequacy

- Godot 4.7's official
  [Jolt contact-impulse documentation](https://docs.godotengine.org/en/4.7/tutorials/physics/using_jolt_physics.html)
  says the Jolt backend estimates contact impulses ahead of time from the
  manifold and body velocities. It limits accuracy to a colliding pair whose
  two bodies are not simultaneously colliding with other bodies. That
  documented condition is false for R70's shared floor and articulated
  multi-contact creature.
- At pinned Godot source
  [`5b4e0cb0`](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/spaces/jolt_contact_listener_3d.cpp#L180-L250),
  `JoltContactListener3D::_try_add_contacts` calls
  `EstimateCollisionResponse` during the contact callback and places that
  estimate in the public body-contact report. The reviewed local file is
  23,117 bytes with SHA-256
  `18db805f8551807d02ff988383d3fbb4e3b38df036235a3b923aa3e09664221b`.
- The same pinned tree's vendored
  [`ContactConstraintManager`](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/Constraints/ContactConstraintManager.cpp#L1713-L1727)
  copies each solved point's total nonpenetration and two friction lambdas into
  the write manifold cache. Finalization then makes that exact cache the read
  cache before `PhysicsSystem::Update` returns. The reviewed local `.cpp` is
  73,085 bytes with SHA-256
  `4af02c429fc50581ff3a9e0937713ea6c047597691ba514ac5bfc01d627f5d75`.
- These primary sources justify a post-solve observation route, not its
  implementation or adequacy. R70's retained whole-system momentum mismatch is
  the project evidence rejecting the public estimate for this exact world.
  R71 now implements the observation route and its complete source, step,
  population, ambiguity, invalid-RID, and pure-data mutation controls. Exact
  clean-pushed source `09fcdf58` passed the sole official zero-world
  qualification with four current workers, 18 mutation rejections, zero
  historical-audit replay, and zero physical steps. A separately declared and
  qualified minimal native calibration remains required before physical source
  accuracy is claimed. A distinct prospective behavior result is still
  required before solved contact values can support standing.

## R24D93 Godot/Jolt angular-velocity safety boundary

- Godot 4.7's official
  [`physics/jolt_physics_3d/limits/max_angular_velocity` setting](https://docs.godotengine.org/en/4.7/classes/class_projectsettings.html#class-projectsettings-property-physics-jolt-physics-3d-limits-max-angular-velocity)
  documents the Jolt angular-velocity cap as a fail-safe against simulation
  explosion and gives a default of approximately `47.12389 rad/s`. R93 reads
  the effective value from the selected runtime at execution instead of
  assuming the documented default.
- In the exact Godot source lineage used by the selected runtime, vendored
  Jolt's
  [`MotionProperties::SetAngularVelocity`](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/Body/MotionProperties.h)
  asserts that the requested angular-velocity magnitude does not exceed that
  body's configured maximum. This supports treating the R92 assertion as an
  engine-health validity signal; it does not identify its physical cause.
- A development-only zero-world observation from the exact selected runtime
  serialized the effective setting as `47.1238899230957 rad/s`. That
  observation is not the official R93 qualification and establishes no
  behavioral threshold, safety margin, recovery result, or engine-general
  conclusion. R93's comparison uses exact less-than-or-equal with zero invented
  margin, retains all nine source-measured body vectors and norms per native
  step, and refuses incomplete or unhealthy populations before interpretation.
- The later sole official R93 zero-world qualification observed the same exact
  selected-runtime value and passed the complete deterministic validity gate:
  four positives, 13 forced failures, one production-worker parse, and zero
  models, worlds, or solver steps. Its content-addressed closure qualifies the
  implementation of this source-derived boundary only. It does not establish
  a safe physical operating margin, diagnose R92's cause, authorize raising the
  engine limit, or provide recovery evidence.

## R24D152 provenance change has no new empirical source or margin

- R152 introduces no literature-derived or empirical threshold, safety factor,
  equivalence margin, non-inferiority margin, or population assumption. Its
  acceptance predicates are exact identity and schema conjunctions.
- The outer R148 route and mapping, R144 solver-coupled partition, and R151
  complete-energy authority are already versioned repository evidence. R152
  names their producer/consumer relationship explicitly rather than modifying
  any observed physical value or historical interpretation.
- The two-step ceiling is justified only by code-path coverage: one native
  sample consumes bootstrap application and the next consumes active
  application. It is not a locomotion threshold and cannot support recovery,
  standing, robustness, morphology, or cross-engine inference.

## R24D106 source-derived joint-target monotonicity

- R106 introduces no external empirical source, threshold, safety factor, or
  acceptance margin. For each retained R105 actuator source it uses the
  controller's already-declared canonical target velocity and the exact
  relative-velocity delta induced by the complete nine-body aggregate impulse
  population.
- The proposed bound follows directly from the affine prewrite projection
  `qdot_predicted = qdot_source + scale * delta_qdot`: when the delta points
  toward the target, the first nonovershooting scale is
  `abs((target - source) / delta_qdot)`; when a nonzero delta points away from
  the target, the population scale is zero. The minimum across all eight
  joints is binary32-floored and composed with the existing engine-derived body
  guard. This is a source-derived numerical bound, not a statistical margin.
- Applying that calculation to the immutable R105 sources is explicitly a
  nonpredictive zero-world sensitivity. It establishes that 238 positive
  common scales and two population holds exist on those retained states and
  that their affine predictions do not cross a joint target. It does not
  establish the subsequent solver trajectory, distal support, recovery,
  standing, repeatability, population behavior, or cross-engine validity.

## R24D94 source-derived representation headroom

- R94 retains R93's exact selected-runtime limit and does not alter the Godot
  project setting. Its guard is derived prospectively from IEEE-754 binary32
  machine epsilon (`2^-23`) times a fixed `1024` error multiplier. Applying
  that relative headroom and projecting once into binary32 gives
  `47.11813735961914 rad/s`, or `0.0057525634765625 rad/s` below the observed
  runtime limit.
- This headroom covers representation and sequential application error in the
  guarded host calculation. It is not inferred from the 191 R92 assertions,
  not a recovery threshold, not a population margin, and not evidence that the
  resulting physical controller stands. The complete pure-data mutation
  population and a separately qualified production-route ghost are required
  before the mapping can become input to another behavior question.
- R94's sole official zero-world qualification passed the complete guard
  population under the selected runtime. Its later authorization limit is a
  live-publication predicate defect, not a negative observation about the
  guard mathematics or native physics; no physical world was opened.

## R24D155 source-derived rotational staging boundary

- R155 introduces no external empirical source, threshold, margin, or
  population assumption. It uses the frozen R17 `0.25 J` predicate unchanged
  and binds the exact R146/R154 retained traces and Godot/Jolt source blobs.
- The patched native mechanical-energy snapshot explicitly computes rotational
  kinetic energy from angular velocity and the inertia transformed by current
  body rotation. The R148 staging observer's declared inputs are linear
  velocity, gravity, body translation, and position-constraint displacement;
  it contains no pre/post rotation, angular-velocity, or inertia boundary.
- The R148 authority also freezes gyroscopic forces as disabled for this exact
  engine profile. Therefore orientation integration can change the rotational
  term represented by the mechanical-energy snapshot without a corresponding
  R148 staging observation. This is a structural coverage finding, not evidence
  for the sign or magnitude of that exchange and not proof that it fully
  explains R154.
- R156 must derive its measurement equation from the exact native integration
  stage and validate analytic zero-rotation, principal-axis, and off-principal-
  axis controls before the term can enter a future ledger. Outcome residual,
  acceptance threshold, and behavior result remain forbidden observer inputs.

## R24D156 source-derived rotation-integration design

- R156 adds no external empirical source, physical threshold, margin, or
  population assumption. It binds pinned Godot `4.7-stable`, the exact v4/v5
  source chain, R148's observer, R155's retained diagnosis, and the additive v6
  patch.
- Jolt's source orders velocity constraints, `JobIntegrateVelocity`, CCD, then
  position constraints. Inside the integration job it left-multiplies body
  orientation by the axis-angle rotation formed from current world angular
  velocity and `dt`, before translating the body.
- The derived identity is `R_post = Q(omega dt) R_pre` and
  `Q(omega dt)^T omega = omega`. Therefore
  `R_post^T omega = R_pre^T omega`, so the ideal anisotropic rotational kinetic
  energy is unchanged even when body-frame angular velocity is off a principal
  axis. Three analytic cases confirm this within a deterministic binary64 ULP
  implementation bound; that bound is not physical acceptance authority.
- The exact native float32 implementation includes axis-angle construction and
  quaternion normalization, so its finite accumulated roundoff is not assigned
  from the analytic result. The v6 measurement must be compiled, bound, and
  exercised prospectively before any magnitude statement. Whole-step residual,
  the existing `0.25 J` predicate, controller outcome, and behavior result remain
  forbidden inputs.

## R24D157 implementation evidence adds no empirical threshold

- R157 adds no literature-derived or empirical threshold, margin, or population
  assumption. It binds a full clean build of the exact R156 source, the resulting
  binary pair, build transcripts, and an exact source/patch/blob chain.
- The zero-world observations are categorical: method registered, invalid RID
  refused, complete synthetic schema accepted, and 17 malformed or incomplete
  consumer inputs rejected. Synthetic numeric component values exercise
  arithmetic only and are not physical measurements or calibration data.
- Native rotation-exchange field population and magnitude remain unobserved
  because they require a real solver step. R158's maximum two-step development
  smoke is justified only by route coverage, not as a sample-size or behavior
  adequacy claim.

## R24D158 route adequacy adds no empirical threshold

- R158 introduces no external source, empirical threshold, margin, or cohort.
  It binds the exact R157 implementation evidence and uses one deterministic
  non-held-out seed only to name its finite development identity.
- One off-principal-axis anisotropic body reaches the instrumented native
  rotation call, while its center pin creates a constrained island without
  prescribing angular motion. Two steps are required only to distinguish a
  current first read from a consecutive second read.
- The accepted value may have any finite sign or be exactly zero. The smoke
  records native float32 observations but supplies no effect-size adequacy,
  population inference, causal attribution to R154, recovery claim, or
  behavioral acceptance authority.
- The sole official zero-world qualification passed at exact freeze
  `07172a2d` and authorizes that finite observation once. This publication
  change adds no numerical criterion and no physical measurement; the world
  remains unattempted.

## R24D159 launcher correction adds no evidence assumption

- R159 is derived entirely from the frozen R158 contract and supervisor. The
  missing evidence-directory name and empty-string path resolution are exact
  source facts; no physical result, literature value, or empirical tuning is
  involved.
- Requiring one nonempty ASCII-safe child name is a storage-integrity rule, not
  a physical threshold or population margin. The R158 runtime, fixture, seed,
  horizon, read count, and admissible finite values remain unchanged.
- The distinct qualification-gate and worker-gate binding preserves provenance
  for the source correction. It supplies no effect-size, recovery, standing,
  robustness, or cross-engine evidence.
- The repeatable development gate passes entirely at zero worlds and adds no
  measurement to this ledger. The sole official clean-source qualification at
  `0b3ec11c` also adds no measurement; it only authorizes the preserved finite
  observation once.
- The sole authorized invocation at `9f4a61ac` emitted no raw or report receipt
  after a null `viewport.world_3d.space` access and timeout. Its Jolt job-
  capacity warning is retained as a diagnostic, not interpreted as a native
  measurement, physical negative, effect estimate, or population datum.
- R160's effective-world correction is justified by the exact frozen failure
  site and Godot object-lifecycle semantics. It introduces no empirical
  threshold, equivalence margin, additional seed, cohort, or claim about the
  missing native value.
- Godot 4.7's official
  [Viewport reference](https://docs.godotengine.org/en/4.7/classes/class_viewport.html)
  defines `world_3d` as the explicitly assigned custom world and
  `find_world_3d()` as the effective-world lookup; the official
  [Node3D reference](https://docs.godotengine.org/en/4.7/classes/class_node3d.html)
  defines `get_world_3d()` as the world to which the inserted node is actually
  registered. Those API contracts motivate R160's lookup correction but do
  not substitute for its prospective native observation.

## R24D160 route correction adds no empirical evidence assumption

- R160 preserves R158's deterministic seed, one-world/two-step ceiling,
  fixture, runtime, admissible finite values, and no-population claim. It adds
  no physical threshold, equivalence margin, cohort, or behavior predicate.
- The new child-in-tree, effective-world-stability, valid-RID, and RID-binding
  checks are categorical lifecycle invariants. The exact two-step and one-
  deactivation counts are route-completion facts, not success criteria fitted
  to an outcome.
- The repeatable source/route gate remains zero-world work: two positives, five
  targeted failures, and one missing-switch refusal. Its reusable declarative
  text controls verify the changed source shape but provide no observation of
  physics or the v6 field.
- A sole official clean-source qualification is required before the finite
  physical observation can open. Until then, no native magnitude, recovery,
  prone-to-standing, robustness, equivalence, or release claim exists.
- That sole qualification passed at clean, pushed, live-equal freeze
  `a383f088`. It adds categorical implementation authority only: the exact
  one-world/two-step observation is now authorized once but remains physically
  unattempted, so no empirical datum or claim is added to this research ledger.

## R24D160 finite native observation adds two exact fixture values

- The single authorized one-world/two-step observation completed validly from
  live-equal `f79dec82`. Current consecutive read sequences `2` and `3` passed
  all `30/30` in-run invariants and both 38-check v2 consumptions with empty
  stderr and valid supervised termination.
- The exact signed rotation-integration kinetic exchanges are
  `+1.4901161193847656e-8 J` and `-1.4901161193847656e-8 J`. Their finite values
  establish native field population for this fixture; their signed two-sample
  sum of zero is retained but is not a physical threshold or a population
  estimate.
- No literature value, empirical margin, or outcome criterion is introduced.
  R160 does not establish that the channel explains or fails to explain R154,
  and does not authorize recovery-ledger adoption, controller change, standing,
  robustness, equivalence, or release claims.
- R161 may compare immutable evidence at zero worlds using source-derived
  arithmetic, but it must keep R154's `0.25 J` predicate unchanged and state
  explicitly why this finite fixture does or does not justify a distinct
  prospective integration question.

## R24D161 uses exact observations without inventing a scale law

- R161 binds R154, R155, R157, and R160 by exact bytes and SHA-256 while
  re-executing zero historical closure audits. The two source bindings show the
  current production recovery call to the legacy v1 consumer and the qualified
  v2 consumer's explicit addition of `rotation_integration_kinetic_exchange_j`.
- The R160 pair, `+1.4901161193847656e-8 J` and
  `-1.4901161193847656e-8 J`, remains a two-observation fixture result. Its
  signed cancellation is not generalized, and its maximum absolute value is
  not promoted into a physical omission margin.
- R154's two-world, 905-step recovery result is a different population. No
  source, retained authority, or external reference supplies a scale transform
  from R160 to R154, so R161 does not estimate a missing residual fraction or
  alter the frozen `0.25 J` threshold.
- R162 is selected on measurement-completeness grounds only: a qualified,
  independently measured channel exists but is not yet consumed by the
  production recovery route. Integrating it does not assert that it is large,
  causal, behavior-improving, or sufficient for prone-to-standing.

## R24D162 integrates qualified measurement without adding empirical claims

- R162 introduces no new external literature or physical observations. It
  binds R161, the retained v6 runtime, the already-qualified v2 consumer, and
  the current recovery source through a clean 22-entry manifest.
- The production selectors now admit the rotation-aware consumer only for the
  exact R162 context and retain the legacy v1/13-term path otherwise. The new
  14-term partition includes rotation once and subtracts native motor work once;
  ten mutations demonstrate fail-closed behavior for incomplete, stale, or
  crossed authority.
- The official result is entirely zero-world: no R160 value is replayed, no
  R154 trajectory is resampled, and no scale law, causal estimate, threshold,
  behavior improvement, standing claim, or release authority is introduced.
- R163 may define a separate prospective production-path ghost only after its
  cell set and horizon are justified. R162 itself authorizes no physical work.

## R24D163 qualifies route coverage without adding empirical evidence

- R163 adds no external literature, physical observation, threshold, margin,
  or recovery outcome. Its sole official qualification binds the R162 closure,
  exact native-v6 pair, 69 frozen source entries, four source controls, and a
  fresh host build at zero worlds.
- Six positive cases establish that the exact rotation-aware identity reaches
  production construction, collection, planning, and mapping. Seven targeted
  refusals plus the missing-switch process refusal reject incomplete, stale,
  crossed, wrong-gate, and legacy identities.
- The smallest adequate physical question is one development seed, one world,
  and two outer steps because that traverses both sampling boundaries, two
  collections and plans, one application, and terminal receipt publication.
  No behavior evaluator, matched-zero arm, extra seed, or full horizon is part
  of the question.
- The closure grants executable authority only for that one route ghost. It
  does not make an energy magnitude causal, generalize R160 to R154, claim
  recovery success or standing, or change readiness.

## QSDK-R10F adds no external empirical assumption

- R10F introduces no new paper, external benchmark, physical observation,
  threshold, learned parameter, or causal model. It binds already-retained
  R10E-L3, R172/R173, R05E, selected-policy, actuator-profile, turning-scope,
  SDK1-mapping, and implementation-source authorities.
- The native lateral challenge remains exactly `0.25 N s`; its size and
  direction are not selected from an R10F result. The BW5R-B policy, S169
  descriptor, actuator caps, V6 recovery policy, materials, and acceptance
  limits likewise remain prospective inputs rather than fitted outputs.
- The new `G`/`E`/`L` epoch is measurement bookkeeping for one continuous body.
  Initializing the recovery ledger from complete live energy at `E` does not
  assert that any energy term explains the fall or recovery, and it changes no
  allowed residual.
- Development seed `40200` and held-out seeds `40201`-`40203` identify finite
  populations; they do not imply a robustness rate, general self-righting,
  force-aware response, cross-engine equivalence, or arbitrary-body support.
- The design audit is entirely zero-world. A positive route, finite M07
  decision, support claim, and any later Explorer presentation each require
  their own prospective authority and evidence.

## Recovery posture/contact coordination review, 2026-09-29

The publisher/repository abstracts were checked for two primary sources:

- Di Carlo et al., 2018, [Dynamic Locomotion in the MIT Cheetah 3 Through Convex
  Model-Predictive Control](https://dspace.mit.edu/entities/publication/bc8c7e1e-5830-443f-a879-787947111fcf).
  The work optimizes ground reaction forces using simplified three-dimensional
  dynamics for a torque-controlled quadruped.
- Fahmi et al., 2019 revision, [Passive Whole-body Control for Quadruped Robots](https://arxiv.org/abs/1811.00884v2).
  Its formulation includes rigid-body dynamics, contact interaction, joint limits
  and actuation limits while tracking trunk motion.

Our inference is that contact support and torso attitude should be planned
jointly. R10AL is only a bounded kinematic feasibility study informed by that
principle; it implements neither paper's MPC/QP controller, force optimization,
passivity proof, nor demonstrated robustness. Abstract-level review is not a
full derivation review. No paper binary was downloaded or redistributed here.
The direct project evidence is the immutable R10AJ posture diagnosis and R10AL's
retained geometry results. Physical contact acquisition, friction and force
tracking remain questions for a distinct prospective native successor.

## R10AR stationary multi-contact modeling references, 2026-09-30

- [Russ Tedrake, Underactuated Robotics: Multi-Body Dynamics](https://underactuated.mit.edu/multibody.html): generalized manipulator equations and the contact Jacobian-transpose mapping. R10AR uses the stationary restriction; acceleration and Coriolis terms are explicitly excluded.
- [Russ Tedrake, Robotic Manipulation: Bin Picking](https://manipulation.mit.edu/clutter.html): static equilibrium, unilateral contact and Coulomb friction. R10AR declares an inner linear friction pyramid using the existing authored coefficient; this does not validate native dynamic friction.
- [SciPy 1.16.0 linprog highs-ds documentation](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.linprog-highs-ds.html): installed-version linear-program interface, bounds and marginal sign conventions. The study binds the local solver files and checks primal/dual residuals independently of the success flag.

These references support the [R10AR model declaration](../../sdk/recovery/r10ar_multicontact_statics_study_v1.json), not a physical recovery or release claim. The retained 601-pose population remains exposed development evidence; a stationary model allocation is not a measured native force or a realizable control trajectory.

## R10AS contact-preserving differential motion, 2026-09-30

- [MIT Robotic Manipulation: Basic Pick and Place](https://manipulation.mit.edu/pick.html): spatial transforms, point Jacobians and constrained differential inverse kinematics. R10AS uses a measured-frame retraction and checks analytic contact Jacobians independently by finite differences.
- [MIT Underactuated Robotics: Multi-Body Dynamics](https://underactuated.mit.edu/multibody.html): generalized constraints and contact forces. R10AS retains R10AR stationary-force assumptions; contact-preserving geometric increments are not dynamically realizable motor commands by implication.
- The [R10AS declaration](../../sdk/recovery/r10as_contact_motion_study_v1.json) binds one exposed entry input, one support mode, exact numerical bounds and all limitations before evaluation. Its result proves only admission of five sampled model poses, not a recovery trajectory or a physical claim.

## R10AT/R10AU contact-mode limits, 2026-09-30

- R10AT retains a 32-step admitted fixed-contact model path and the finite-progress refusal at step33. R10AU enumerates all128 source-contact subsets and records63 stationary-feasible sets and252 motion problems. These are distinct retained-input model studies, not native or held-out attempts.
- [MIT Robotic Manipulation: frictional contact](https://manipulation.mit.edu/clutter.html) distinguishes stationary force balance, collision geometry, point-contact approximations and friction. [MIT Underactuated Robotics: multibody contact](https://underactuated.mit.edu/multibody.html) supplies the generalized contact constraints and frictional mechanics background. Contact velocity and allowed force must remain consistent when a successor permits sliding or rolling; simply unpinning coordinates is insufficient evidence.
- The current zero torso-motion results apply only to the declared measured-point sticking/non-descent model. The retained sampling/callback-stage mismatch and existing penetration may make that model too restrictive. No physical impossibility or dynamic equivalence is asserted.

## R10AV/R10AW sliding-force consistency and geometric diagnosis, 2026-09-30

- [MIT Underactuated Robotics: Coulomb friction and maximum dissipation](https://underactuated.mit.edu/multibody.html) describes sticking versus sliding and polyhedral friction models. R10AV uses the exact opposing extreme vertex for the existing inner diamond and its matching signed dominant-velocity sector; it does not apply the circular-cone direction rule to a diamond.
- R10AV's128-subset model refuses all entry slides. R10AW's102 diagnostic LPs identify tangential anchoring of selected foot/leg contacts as an active model restriction. Relaxed diagnostics are not admissible physical steps; a successor must enforce contact-specific velocity/force consistency.
- Existing native shape-source inspection confirms capsule segment length plus two radii in Godot and capsule_y(segment/2,radius) in Rapier. The reported contact points remain close to authored surfaces in callback coordinates, while original penetration and moving-state limitations remain explicit.

## R10AX/R10AY/R10AZ coupled mode search and work units, 2026-09-30

- [SciPy 1.16.0 milp reference](https://docs.scipy.org/doc/scipy-1.16.0/reference/generated/scipy.optimize.milp.html) specifies integrality, finite variable bounds, linear constraints, solver limits and reported MIP bounds. R10AY/R10AZ bind the installed solver and derive conditional bounds from declared coordinate, force and torque boxes. Selected fixed modes receive independent continuous-LP certificates; the global mixed-integer bound is solver-reported only.
- R10AX retains 729 prescribed-sector modes with no admitted entry motion. R10AY's original attempt is invalid after a work-check assertion: a displacement error inside the geometry tolerance can exceed the separate energy tolerance when multiplied by a force. The exact failed source and candidate remain immutable.
- The distinct R10AZ work-refusal successor keeps both tolerances and admits only a 1.378532-micrometer torso step at 1/256 scale. A linear step followed by contact-height projection does not automatically preserve the nonlinear friction sector. The next motion law must enforce those constraints jointly; this result does not justify relaxing them.
- The four sliding sectors choose extreme forces of the existing inner friction diamond. They do not cover every convex combination of adjacent extreme forces at tied sector boundaries. No global physical-impossibility, native-friction, sustained-path or recovery claim follows from the finite search.

## R10BA joint nonlinear geometry, 2026-09-30

- [SciPy 1.16.0 SLSQP reference](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.minimize-slsqp.html) describes nonlinear constraint optimization, tolerances and local QP multipliers. R10BA pins the installed backend and explicitly differentiates normalized constraints. Solver success is only a proposal; raw-unit geometry, stationary-load certificates and maximum-dissipation work are independent admission checks. No global nonlinear optimality is asserted.
- The full four-node step advances the torso 0.351286 mm under unchanged guards, resolving the R10AZ projection limitation for this initial fixed contact mode. The remaining 95.217771 mm foot-hull gap and required nonfoot support keep sustained transfer and native realization open. A successor must retain global constraints during propagation and explicitly declare any contact-mode transition.

## R10BB/R10BC path limits and contact eligibility, 2026-09-30

- R10BB propagates five admitted R10BA-law steps with global anchor/floor/headroom checks; step six hits the unchanged nonlinear iteration bound at effectively zero torso progress. The terminal rear-left hip is at its headroom boundary. This is retained finite model evidence, not a new physical trial or a regrade of R10AP.
- R10BC excludes original markers that lifted above their original contact heights from every active mode. Its terminal fixed-mode LP certifies zero forward tangent progress; the bounded eligible-contact mixed-integer search also selects a zero-progress mode. Independent fixed-mode certificates do not certify the global mixed-integer bound or nonlinear physical impossibility.
- These results motivate direct support-transfer planning and preparatory posture motion. The forward torso-motion objective is a development proxy, not the recovery acceptance requirement. Any successor must prospectively state its objective and contact-transition rules while retaining physical safety and claim thresholds.

## R10BI incomplete execution and R10BJ numerical successor, 2026-09-30

- R10BI logged93 admitted increments before a secondary LP reported
  infeasibility during an integration probe. An unhandled assertion prevented
  full trajectory/result publication. The exact failure is retained and closed;
  progress logs cannot replace per-node artifacts or an independently replayed
  path. No physical impossibility or successful recovery follows from it.
- R10BJ keeps the motion objective and physical bounds, scales the secondary
  near-optimum row by a positive norm without changing the represented bound,
  and uses analytic shape-floor Jacobians verified against finite differences.
  The combined numerical successor does not isolate a single causal change.
- Each R10BJ completed/refused step is durably journaled before continuing.
  Numerical LP failures retain exact matrices, bounds, probe and primary
  feasibility witness when available. Creation and cold replay are separate;
  the replay must reproduce both the complete result and journal content hash.
  Its 119 controls and complete cold replay pass. The 97 admitted increments
  advance the body 32.061034 mm but leave89.950825 mm of foot-hull gap and
  55.042232% nonfoot support; the torso is not unloaded or raised.
- R10BK compares all four declared dual-simplex/interior-point and presolve
  on/off variants on the exact retained step 98 LP. Both presolve-enabled
  variants reproduce the 1.457720726e-6 stationarity residual; both disabled
  variants pass the unchanged 1e-6 certificate check. This localizes this saved
  numerical failure without claiming a general solver defect. R10BJ's refusal
  remains immutable. R10BK's129 controls and complete cold replay pass.
- [SciPy 1.16 dual simplex reference](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.linprog-highs-ds.html)
  documents presolve, statuses and marginal signs; the
  [interior-point reference](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.linprog-highs-ipm.html)
  documents the alternate method and crossover. Solver success alone is not
  admission; independently recomputed primal/dual checks remain mandatory.

## R10BI material-velocity rolling-contact model, 2026-09-30

- [MIT Underactuated Robotics: Multi-Body Dynamics](https://underactuated.mit.edu/multibody.html)
  describes contact velocity through a Jacobian, generalized contact force
  through its transpose, zero tangential velocity for sticking, and opposing
  maximum-dissipation forces for sliding. These distinguish movement of a
  geometric contact location from velocity of the material at that location.
- R10BI updates classified foot sites to current spherical-cap bottoms and
  constrains the material velocity evaluated there. A moving lowest point is
  not itself evidence of sliding. Manufactured sphere tests verify nonzero
  center motion with zero material contact velocity under pure rolling.
- Bounded numerical kinematic integration replaces repeated fixed-marker
  displacement constraints. Independent loads and material-work checks remain
  sampled at four nodes per increment; they do not certify continuous force
  feasibility, contact acquisition or inertial dynamics. No controller or
  release claim follows. The incomplete execution closure is described above;
  there is no complete R10BI result available for path replay.

## R10BG/R10BH rear placement and material-anchor mobility, 2026-09-30

- R10BG keeps the body/front joints fixed and moves unloaded rear spherical-cap
  sites at fixed modeled height. Its one admitted step reaches the rear-left hip
  headroom bound; subsequent optimizer refusal and feet-only force infeasibility
  remain in the immutable result.
- R10BH permits coordinated body and limb variables and rear-cap lift, while
  preserving the same three material anchors. The retained anchor Jacobian is
  rank eight on its eight body/front-left columns; its admitted body update is
  effectively zero. Merely exposing body variables does not produce mobility.
  This is a model-local diagnosis, not a native impossibility theorem.
- The source sign check compares `Model.poses` in
  `sdk/conformance/r10as_contact_motion_study.py` with
  `_signed_relative_angle_z`, `_signed_basis_angle_z` and
  `_joint_rate_from_snapshots` in
  `sdk/adapters/godot/gdscript/recovery_native_world_v1.gd`. Positive rotations
  agree about parent +Z. `sdk/core/src/recovery_morphology.rs` retains hip1.60
  and knee1.10 rad bounds. No sign or limit change is supported by this check.
- A sphere's changing lowest geometric point is not one fixed material point.
  R10BG/R10BH avoid claiming loaded rolling by assigning zero force to the
  moving rear sites. Any successor with loaded rolling must explicitly model
  material contact velocity and work. A native controller or a continuous path
  cannot be inferred from sampled geometry and stationary force certificates.
- Full fresh-process replay and controls pass for both studies (98 and103,
  inherited coverage shared). Their separate declarations and refusals remain
  unchanged; no additional physics or release authority is obtained.

## R10BD/R10BF direct load transfer and finite solver admission, 2026-09-30

- [MIT Underactuated Robotics: Planning and Control through Contact](https://underactuated.mit.edu/contact.html) distinguishes contact modes, transition guards and planning with fixed versus searched mode sequences. R10BD/R10BF use a finite quasistatic model; they do not implement impact dynamics or prove native contact acquisition.
- [SciPy 1.16.0 SLSQP reference](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.minimize-slsqp.html) describes local constrained optimization. Solver success is a proposal status, not recovery admission. R10BF's step31 reports success but fails independently checked load progress at its half-node.
- R10BD couples a first-order force-balance model to contact-mode search and then optimizes nonlinear pose and force together. R10BE prospectively removes exactly zero-force active labels, retaining original and canonical certificates. R10BF initializes force variables from a certified load allocation at each actual fractional pose. All predecessors and refusals remain immutable.
- R10BF retains30 admitted steps and120 sampled poses, reaching nonfoot weight fraction0.222249303 and85.231546 mm foot-hull gap. The unchanged torso and rear joints show that this path redistributes front-limb mass; a declared rear-foot support sequence remains necessary to investigate further transfer. Greedy load descent can reject a useful sequence that temporarily increases body support; this limitation is not a physical impossibility claim.

## R10BL/R10BM forward limit and entry raising directions, 2026-09-30

- R10BL prospectively disables presolve only in velocity LPs, following the
  retained R10BK comparison. The underlying dual-simplex objective, physical
  bounds and 1e-6 independent certificate limit remain unchanged; no status-only
  fallback is admitted. It retains106 admitted increments / 424 sampled nodes,
  followed by the unchanged finite-progress refusal on step 107. Its 135 controls
  and complete cold replay pass, including the exact109-line journal hash.
- Body advance32.073399 mm, remaining foot-hull gap 89.942477 mm, torso drop45.092348 mm
  and 55.048328% required nonfoot support show that this fixed forward objective
  has not achieved unloading. The result is not a proof of global or physical
  impossibility and does not regrade any earlier numerical refusal.
- R10BM tests only three prospectively named world-Y objectives at original
  entry: torso origin and either authored rear hip anchor. It reuses the joint
  six-mode contact search, then rebuilds and independently certifies the selected
  continuous force/velocity problem without binary conditional bounds. Objective
  gradients are checked against finite differences; force balance, linear
  geometry, caps, friction and instantaneous material work are checked separately.
- All three have positive verified instantaneous directions. The torso-raise
  direction raises torso 0.481125 mm and rear-left hip0.742834 mm per model interval.
  Rear-right-hip maximization lowers the torso, so these directions are not
  interchangeable. The142 controls and full cold replay pass. No finite pose or
  controller is adopted by this diagnostic.
- [Installed-version dual-simplex documentation](https://docs.scipy.org/doc/scipy-1.16.0/reference/optimize.linprog-highs-ds.html)
  supports the declared backend and presolve switch; an independent certificate
  remains required. [Multibody contact mechanics](https://underactuated.mit.edu/multibody.html)
  motivates using the same material Jacobian for velocity and generalized force,
  without turning a quasistatic direction into dynamic or native evidence.
- R10BN separately declares a bounded 120-increment torso-raise path from the
  original entry and selected R10BM mode, with unchanged integration and sampled
  admission. It retains 64 admitted increments / 256 nodes, torso rise 30.717001 mm
  and rear-left-hip rise 47.820663 mm. Required nonfoot support increases slightly
  from 47.353622% to 47.794209%; this is preparatory clearance without full unloading.
  Step 65 reaches the 2048-RHS integration-work budget and is not propagated. Its
  exact probe and 67-line journal survive; the full cold replay reproduces both
  result and journal hash. Release authority remains false.

## R10BO/R10BP local lift-field diagnosis and R10BQ transition, 2026-09-30

- R10BO reconstructs the 64 admitted R10BN deltas and evaluates the exact refused
  step 65 probe plus 56 fixed nearby probes. All 57 velocity solves certify, while
  the front-right knee exhibits strong local sensitivity with almost unchanged
  primary lift objective. Of28 secondary L1-face bounds, 27 certify;13 complete
  coordinate ranges are narrow under the declared allowance. The missing bound
  retains a HiGHS Unknown status. No global uniqueness or physical impossibility
  is inferred. Its 148 controls and complete cold replay pass.
- The retained front-right normal/active-sector block has a minimum singular
  value4.61019e-8 against maximum 1.58574 in normalized coordinates. This is a
  local conditioning diagnostic, not a complete causal account of integrator
  behavior or native dynamics.
- R10BP tests the 3.128052 nm difference between binary64 floor endpoints and
  binary32 configured cap centers. Aligning the front-right endpoints or all
  distal endpoints removes the mismatch without reducing the observed velocity
  sensitivity. All 171 probes and 152 controls pass, as does complete cold replay.
  The counterfactual geometry variants are not selected for production.
- The exact compiler and adapter sources are bound for the endpoint intent:
  `sdk/core/src/quadruped.rs` declares capsule segment length and cap center,
  while `sdk/adapters/godot/gdscript/recovery_native_world_v1.gd` creates the
  collision capsule and converts the configured site to Vector3. This source
  comparison does not inspect actual collision-resource rounding.
- R10BQ prospectively reselects one contact mode at the last admitted pose.
  Original sites 0,3,4,5 alone are height-eligible for force; the three elevated
  sites must remain inactive. Original height/floor/headroom references survive
  the new horizontal sticking anchors. At most 60 additional increments retain
  all previous integration and physical admission limits. It admits 16 additional
  increments, with 7.698002 mm more torso rise and 43.319823% required nonfoot support.
  The next secondary LP returns Unknown status; exact inputs, primary certificate,
  witness and probe survive. Its 146 controls and full cold replay pass.
- R10BR compares the original secondary progress requirement with 99%, 95%, 90%
  of certified maximum rise on 57 local problems and the exact saved R10BQ failure.
  All three reserve variants certify those inputs. The 99% variant reduces the
  larger-scale maximum normalized velocity change from 0.185753273 to 3.681194e-7.
  This changes a prospective development rate objective, not physical admission
  limits or old results. All 232 declared secondary solves, including the original
  failed variant, are retained. Its 152 controls and complete cold replay pass.
  A fresh finite lifting path must test the smallest sampled reserve before any
  controller or physical interpretation. No native world or acceptance population
  is consumed.

## R10BS reserved lift and R10BT-R10BV solver regression, 2026-09-30

- R10BS propagates a fresh original-entry model path at 99% of maximum
  instantaneous torso-rise rate. It admits 69 increments /276 sampled nodes,
  raises the torso 32.264894 mm, and retains 47.777790% required nonfoot support.
  Step 70 refuses the secondary LP despite a certified primary solution and a
  constructed secondary witness with 1.110223e-16 row residual. The 155 controls,
  full cold replay and 72-line journal replay pass. No native recovery follows.
- R10BT compares the existing four backend/presolve configurations on five exact
  retained LPs without changing their original objectives or bounds. They certify
  2/5,2/5,3/5,4/5 respectively; none certifies the entire bank. All 20 outcomes,
  163 controls and complete cold replay survive. The original R10BQ secondary
  near-maximum requirement is different from the 99%-reserve runtime objective.
- R10BU uses equality-null-space coordinates and reconstructs original duals;
  the complete unchanged original-matrix certificate remains required. Only 1/5
  cases certifies. Four solver infeasibility statuses are not independent
  infeasibility certificates. Its 170 controls and full cold replay pass.
- R10BV retains original row scale for projected coefficients at roundoff scale,
  avoiding amplification of cancellation-sized equality-redundant rows. No row
  is deleted or relaxed. It certifies 3/5; the auxiliary face query still refuses,
  while R10BQ solver success fails the 1e-6 stationarity threshold at 1.192093e-6.
  Its 173 controls and full cold replay pass. Neither formulation is selected
  for production. All control counts share inherited coverage.
- These are finite numerical studies using the previously bound SciPy backend
  and marginal conventions, not new external research claims or physical proof.
  The next declared comparison must distinguish the actual reserved-rate
  runtime LPs from the unchanged historical diagnostic queries. A fresh finite
  path and then an explicit placement/contact-acquisition/load-transfer sequence
  remain necessary. Zero native worlds and zero acceptance populations consumed.

## R10BW-R10CB runtime coverage and sequential rear placement, 2026-09-30

- R10BW certifies four complete runtime LP pairs using a fixed interior-point
  backend and 99% of each fresh primary optimum. R10BX's fresh path immediately
  exposes an entry secondary iteration-limit refusal absent from that bank.
  It admits no pose. Both complete results and cold replays survive.
- R10BY prospectively orders at most two backend calls: dual simplex, then
  interior point on refusal, both presolve disabled. Only an unchanged full
  original-matrix certificate authorizes a direction. All five runtime pairs,
  including entry, certify; every failed attempt is retained. R10BZ's fresh path
  recovers one LP refusal but reaches the unchanged integration-work budget,
  admitting the same 69 poses as R10BS. Its full journal/cold replay passes.
- R10CA's both-rear-unloaded mode search returns infeasible status without an
  independent infeasibility certificate. No additional pose is admitted.
  R10CB instead permits left-rear support and targets only the right-rear
  placement deficit relative to COM with the existing 20 mm margin. Analytic
  gradients include COM motion and are checked against finite differences.
- R10CB admits five increments / 20 sampled nodes. Right-rear deficit drops
  6.024812 mm, geometric hull gap drops 4.873046 mm, and nonfoot support in the
  selected mode ends at 38.569557%. The target and landing remain unproved.
  Step six reaches the 2048-RHS limit; its 2049th request is refused before
  evaluation. Maximum retained velocity-certificate residual is 7.354e-13.
  The 180 controls and full result/nine-line-journal replay pass.
- All six cold replays and complete bindings are retained. These are finite
  model/numerical results, not native recovery or release evidence. A strictly
  convex motion selector is a prospective integration hypothesis, not a proven
  explanation. Single-foot placement, explicit contact acquisition, transfer
  and raising remain necessary before native controller implementation and
  acceptance. Zero native worlds or held-out populations were consumed.

## R10CC-R10CG quadratic motion selection and fresh placement path, 2026-09-30

- The finite 59-pose diagnostic uses the original phase entry, admitted R10CB
  endpoint, refused integration probe and 56 nearby poses. Original L1 selector
  certificates pass throughout. The proposed half-squared normalized velocity
  secondary retains 99% of each freshly certified primary optimum.
- R10CC full-coordinate SLSQP admits 4/59; R10CD equality-coordinate SLSQP 39/59.
  Independent full-matrix KKT checks reject solver-success outputs when needed.
  SciPy's documented SLSQP multipliers omit ordinary bound multipliers, so the
  implementation includes finite bounds as explicit rows and audits their duals:
  https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html
- R10CE binds isolated Clarabel 0.11.1 and follows its quadratic cone and dual
  conventions: https://clarabel.org/stable/python/getting_started_py/ . The exact
  wheel is checked against retained version-specific PyPI metadata and installed
  without changing the global environment. Every one of 59 independent proofs
  passes but AlmostSolved remains ineligible under R10CE's strict declaration.
- R10CF prospectively admits Solved or AlmostSolved only with the unchanged full
  independent certificate. All 59 pass. Maximum normalized velocity change at
  perturbation scale 1e-6 falls from 0.434108165 to 7.2420394e-8. These are finite
  diagnostic samples, not a global regularity theorem. R10CE is not regraded.
- R10CG uses the qualified selector on a fresh path from the 69-increment lift
  endpoint. Same fixed modes, physical constraints, integrator and work budget.
  It admits 11 increments / 44 nodes, reducing right-rear deficit 27.253570 mm.
  Increment 12 retains a Solved output whose complementarity residual 2.313e-4
  fails the unchanged 1e-6 independent threshold. That increment is not advanced.
- All five original results and full cold replays pass their retention audits.
  R10CG has 202 inherited controls and exact 15-line journal replay. Controls
  overlap across studies. Zero native worlds; no controller or release claim.
  Diagnose the retained QP through a distinct successor before another path;
  placement, contact acquisition, support transfer and native recovery remain.

## R10CH-R10CN conic conditioning and retained integration barrier, 2026-09-30

- R10CG's saved failure has large dual multipliers on nearly coincident floor
  and contact constraints. R10CH's equality-coordinate diagnostic publication
  fails on nonfinite certificate values; original bytes and incomplete output
  remain bound. R10CI explicitly tags nonfinite diagnostics, forces refusal and
  completes all60 cases, certifying51. Its full cold replay passes.
- R10CJ declares at most two QP formulations, full coordinates then equality
  coordinates after refusal, with unchanged original certificates. All60 cases
  certify, but its fresh R10CK path still ends at11 admitted increments. Four
  refusals are recovered before both formulations fail a later runtime probe.
  The exact two failed results and complete journal/cold replay are retained.
- R10CL's known-answer preflight wrongly omits fixed-coordinate bounds from its
  expected redundant-row list. It refuses before regression exposure. R10CM
  corrects that control and runs the unchanged declared preprocessing: remove
  only roundoff-sized projected rows with nonnegative shifted RHS from the
  backend, restore zero duals, then audit every original row and full QP KKT.
  All61 saved problems certify, with three omitted backend rows in each.
- This uses the already bound Clarabel cone/dual conventions and SVD coordinate
  mapping. It is explicit numerical preprocessing, not relaxed physical limits.
  Maximum original stationarity residual across61 cases is1.863e-8 versus1e-6.
- R10CN's fresh path certifies all5430 evaluated RHS solves but reaches the2048
  per-increment budget on increment12. The2049th request is refused before
  evaluation. It admits11 increments/44 nodes, retaining101.554782 mm of
  right-rear placement deficit. Maximum retained velocity-certificate residual
  is3.725291e-8. Full cold result/15-line journal replay and220 controls pass.
- Five complete studies, one incomplete publication and one refused preflight
  remain distinct. No native world, held-out population, controller adoption or
  release claim. Next investigate local motion-field sensitivity around the
  retained budget probe; numerical certification has not proved bounded
  integration, landing, support transfer or native recovery.

## R10CO-R10CQ reserved objective and completed horizontal placement, 2026-09-30

- R10CO evaluates59 exposed poses under six predeclared geometry/progress
  combinations. All354 directions certify. Original geometry at95% requested
  primary progress reduces maximum normalized velocity change at1e-6-scale
  perturbations from1.946e-7 to1.095e-8. Counterfactual distal-cap alignment
  barely changes that larger-scale result and is not adopted as native geometry.
  The228 controls and full cold replay pass; no global smoothness claim follows.
- R10CP's fresh95% path retains23 logged increments, then aborts on zero primary
  optimum divided into an informational achieved-progress ratio. No complete
  result is published. The source/declaration and original25-line journal remain
  immutable with an explicit incomplete-execution closure.
- R10CQ reports null for that undefined ratio while retaining the exact QP and
  all physical/path admission checks. It reproduces the first23 logged increment
  records exactly, then completes24 increments/96 nodes and reaches zero right-
  rear horizontal placement deficit. The231 controls, full cold replay and
  27-line journal replay pass. The9420 evaluated velocities certify;1937 primary
  LP backend recoveries retain their complete failed/successful attempts.
- This is horizontal placement only. The right rear remains248.342572 mm above
  ground, nonfoot support39.174223%, and geometric hull gap24.151392 mm. The old
  all-contact non-descent rule must change explicitly in a distinct landing
  phase, with ground-contact evidence required before assigning new support.
  No native world, held-out population, controller adoption or release authority.

## R10CR-R10CT partial ground approach and knee-headroom diagnosis, 2026-09-30

- R10CR tests three unloaded-contact descent permissions at the R10CQ endpoint.
  All certify; releasing only the right-rear normal restriction permits
  4.242673 mm/interval at95% progress, equal to releasing all inactive contacts.
  Its236 controls and independent full numerical replay pass. The original
  path-only presenter fails after complete result write; that invocation remains
  failed and the post-exposure auditor explicitly does not regrade it.
- R10CS admits eight descent increments/32 samples, lowering the unloaded foot
  23.444875 mm while preserving horizontal placement. The final cap is224.897697
  mm above ground; knee angle1.079580931 rad approaches its1.08-rad bound.
  Its239 controls, full cold replay and12-line journal pass. Increment9 refuses
  an AlmostSolved QP after200 iterations: complementarity7.8518223e-6 and gap
  7.9322779e-6 exceed unchanged1e-6. The failed increment is not propagated.
- R10CT compares original bounds and a fixed right-rear knee at entry, final
  admitted pose and the exact unadmitted solver probe. All six primary LPs
  certify with independent fixed-mode load/material-work checks. Fixed-knee
  descent at the final admitted pose is0.695970 mm/interval, versus0.752292
  under original bounds. Its243 controls and cold replay pass. This disproves
  immediate knee-only tangent blockage at these poses; no finite landing route
  or replacement secondary selector is established.
- R10CS losslessly compresses full recovery diagnostics when needed, with raw
  canonical and compressed hashes and exact replay. Prior1937 recovery records
  measure13,670,654 raw versus2,986,523 gzip bytes. Current path needed zero
  recovery artifacts. No official/native capture change. Its predeclaration
  builtin-zlib discovery failure has a separate retained no-execution closure.
- These use the already bound analytic geometry, primary LP and conic certificate
  sources. No new native world, contact acquisition, force transfer, controller
  adoption, held-out population or release authority. Next address the exact
  secondary-QP certificate without relaxing physical limits, then qualify a
  fresh descent/contact path and native observation/actuation before acceptance.

## R10CU-R10CY numerical correction and extended partial descent, 2026-09-30

- R10CU solves a certified dual LP at the unchanged candidate primal. It retains
  the R10CS refusal:64/65 regression cases pass, failed QP gap remains7.911103e-6.
  The250 controls and full cold replay pass. A certified dual subproblem alone
  does not certify the original QP.
- R10CV proposes one minimum-norm active-face candidate from dual support,
  then requires every original row and complete KKT/duality certificate at1e-6.
  All65 cases pass; the saved failure gap becomes1.776357e-14. Its256 controls
  and cold replay pass. The fresh R10CW path still admits eight increments,
  exhausting the per-increment integration budget after321 retained corrections.
  Its258 controls, full result,12-line journal and compressed artifacts replay.
- R10CX applies the correction consistently, qualifying65/65 regression cases
  and57/57 local poses. Maximum normalized velocity variation at1e-8 perturbations
  falls from3.493190e-4 to1.357089e-6; at1e-6 it falls from4.091740e-4 to1.357097e-4.
  The259 controls and full replay pass; this establishes finite local evidence,
  not global smoothness or permission to propagate the unadmitted budget probe.
- R10CY admits17 increments/68 nodes under unchanged physical/integration limits,
  lowering the unloaded foot29.090807 mm to219.251765 mm. Its261 controls, full
  cold result,21-line journal and3511 complete solver records replay. Increment18
  refuses a mandatory correction even though the original answer passes with
  gap1.299849e-12; the proposed correction has gap2.992989e-5 and is not propagated.
- R10CY's full records occupy183,023,669 canonical bytes /32,197,076 gzip bytes;
  original inputs and attempts are preserved losslessly. This uses existing
  bound linear algebra/LP/QP conventions without new library or native capture
  changes. No contact, native controller, physical world, held-out population
  or release claim. Next qualify accurate-seed preservation with finite field
  checks before another path; native observation/actuation remains unproved.

## R10DD native finite-reference composition and interfaces, 2026-09-30

- Distinct V29 composition retains original selection, supervision and energy,
  preserves setup command targets/caps, binds the step-513 physical entry and
  checks the previous issued command against each next native observation.
  All 236 reference commands and the final post-step observation are covered;
  finite exhaustion is explicitly not recovery completion.
- All 524 release core tests pass, with seven composition tests. C/Python tests
  cover 10 new successes, 18 refusals, 14 historical compatibility calls and two
  old-runtime unavailable API refusals. Actual Godot calls add five successes
  and five crossed-schema refusals. A distinct pinned DLL is retained.
- The original optional-command-hash compile failure and host argument failure
  remain archived. The first interface publication prematurely bound its parent
  stdout and remains invalid. A distinct successor repeats the same native calls
  with completed child-artifact bindings; the post-exit closure passes and the
  native-call bytes/Godot results reproduce. No old publication is regraded.
- This qualifies interfaces only. Original numeric inputs become explicitly
  synthetic source-rebound test copies, never revised physical evidence. The
  production worker/reader and applicable smoke gate are still required before
  any fresh native tracking world; no recovery or release claim is obtained.

## R10DC compiled finite diagnostic reference scheduler, 2026-09-30

- The portable core preserves all 119 R10DB native endpoint vectors, with one
  arithmetic midpoint per interval. Tick zero is entry; 236 command ticks follow.
  No implicit hold/repeat or recovery-completion claim is supplied.
- All 517 release core tests pass, including seven new tests. All 237 compiled
  reference points equal independent reconstruction exactly. Maximum reference
  rate is 2.000050843 rad/s; no rate or hard-limit violation occurs.
- Finite entry-joint admission, malformed identity/data, skipped/repeated ticks,
  exact endpoints, midpoint bounds and exhaustion are checked. The component
  retains full logs, a compiled test image and a 161-file exact source snapshot.
- This is a finite reference kernel, not a native controller or general feedback
  policy. A distinct native composition still needs complete fresh-entry, source,
  clock, ownership, energy and supervisor admission and the applicable smoke gate.
  Slower timing/interpolation does not inherit model contact or force admission.
  No physical world, tracking, recovery or release claim is obtained.

## R10DB native joint-reference semantics, 2026-09-30

- The actual production Godot signed full-quaternion helper was called on the
  119 admitted measured-transform endpoint poses: entry plus 69 lift, 24 placement
  and 25 descent increments. Every saved snapshot matches; refused increments
  remain excluded. This is a zero-world semantic audit, not native tracking.
- The entry agrees exactly with retained native joint readback. Maximum
  native/additive difference is 0.0004395382 rad, at the front-right knee. All
  endpoints stay within hard limits, with minimum clearance 0.02000258 rad.
- Fifteen one-tick reference changes exceed the unchanged 4 rad/s limit; maximum
  4.000101686 rad/s. These negatives remain intact. A distinct slower timing
  schedule requires its own validation before a diagnostic actuator test.
- Eleven Python and eight native manufactured controls pass; fresh original and
  cold native processes reproduce complete result and exact transport bytes.
  Retained logs/source/runtime/lock bindings are in the support-matrix closure,
  audited by `sdk/conformance/r10db_native_reference_closure.py`. No new physical
  world, controller adoption, recovery or release evidence is obtained.

## R10CZ-R10DA strict seed preservation and extended descent, 2026-09-30

- R10CZ retains every passing consistent correction. Only after correction
  refusal does it preserve an unchanged original seed with all six certificate
  errors <=1e-9 and a passing original full certificate. All179 cases certify;
  57 use preservation. Its270 controls and cold replay pass. The old57-pose
  field is exactly unchanged; the new57-pose field changes at most1.239955e-6
  and1.236213e-4 under1e-8 and1e-6 perturbations. No global continuity claim.
- R10DA reproduces all17 earlier records, including compressed/canonical hashes,
  changing only the artifact storage path. It then admits25 increments/100 nodes,
  lowering the unloaded foot33.953343 mm to214.389229 mm. Its274 controls, full
  cold replay,29-line journal and4661 complete solver records pass.
- Increment26 stops on the prospectively declared extra quality threshold:
  original complementarity1.007543461e-9 exceeds1e-9 although its full original
  certificate passes with objective gap7.833734e-13. The attempted face correction
  has gap2.143518e-4 and a near-dependent singular value2.632413e-9. Neither the
  failed increment nor its threshold is altered after exposure.
- All records remain lossless:244,166,474 canonical bytes /42,925,903 gzip bytes
  in26 artifacts, plus the inline terminal refusal. No new library conventions,
  native capture changes, physics worlds, held-out populations or release claims.
- Next scope an independently gated native joint-tracking diagnostic for admitted
  lift/placement references; confirm entry/joint semantics and available production
  observations before launch. Also diagnose the numerical constraint set rather
  than chasing the extra threshold. Static model progress is not native motor,
  contact-acquisition, complete recovery or SDK acceptance evidence.

## R10DE finite native reference source and packet session, 2026-09-30

The [component closure](../../sdk/recovery/r10de_reference_session_component_v1.json)
qualifies the V29 request/source bridge and command-or-stop packet session with
1,217 checks in the real Godot extension. All 238 saved packets round-trip and
replay; all 236 reference commands and the final post-step observation are
covered. Native entry rejection, early supervisor transition and finite
exhaustion retain distinct outcomes. Neither exhaustion nor a validated source
binding is evidence of physical recovery.

The original numeric inputs are used only as explicitly synthetic copies with
new owner/command/memory/source binding. Original physical reports and the
retained test parse failure remain immutable. Physical worker integration,
complete-report physical-source links and the launch safety gate remain open;
no physical population or acceptance claim was added. SDK1 remains 14/20.

## R10DF finite-reference worker and motor component, 2026-09-30

The [closure](../../sdk/recovery/r10df_worker_component_v1.json) qualifies the
V29 production worker partial-step and scheduler hooks with 745 checks,
238 supplied observations, 237 actual motor applications and 1,896 configuration
writes to uninserted hinges. R10DE's 1,217 session checks and 849 V28 compatibility
checks pass on the changed dependency key. Original RaiseBody memory and the
terminal observation survive diagnostic exhaustion; walking remains unopened.

Three shared ownership/stance/source-dispatch files changed prospectively.
The earlier R10DE source archive remains the historical qualification; it is not
regraded or claimed reusable under the new key. Both failed R10DF test attempts
remain retained. Synthetic packet injection does not prove native source/energy
collection or physical setup. Complete-report links, entry-refusal disposition,
launcher binding and full applicable smoke safety remain open. No world,
held-out population or recovery acceptance was added; SDK1 remains 14/20.

## 2026-10-22 upstream discussion follow-through

[Rapier discussion 1032](https://github.com/dimforge/rapier/discussions/1032)
contains a community reply supporting the final-substep interpretation. For the
pinned profile, the per-substep cap is B/N. A final readback cannot reconstruct
an outer-step sum under varying loads. The existing R24D46 application observer
already supplies a stronger exact measurement for its qualified non-SIMD scope;
use that surface rather than scaling a last readback. Changing N changes the
experiment. This reply is advice, not upstream certification of this SDK.
Source cross-check: [Rapier 0.34 JointMotor](https://github.com/dimforge/rapier/blob/v0.34.0/src/dynamics/joint/generic_joint.rs),
and the [existing observer patch](../../sdk/adapters/rapier/engine_patches/README.md).

[MuJoCo discussion 3652](https://github.com/google-deepmind/mujoco/discussions/3652)
recommends named actuatorfrc/jointactuatorfrc sensors and distinct sampling stages.
The owner's follow-up identifies the crucial clamp exception: the implicitfast
velocity derivative is omitted at the force limit. Post-state force-time predicts
the unsaturated unloaded scalar result; the clamped step instead uses the
completed-step force. Contacts and other forces invalidate motor-only attribution
from a raw momentum change. Named sensors prevent mapping mistakes but do not
change sampling semantics or measure effective impulse automatically.
Source cross-check: [MuJoCo 3.11 derivative](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c#L2020)
and [integration](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c).

The new [measurement helpers](../../sdk/discovery/actuation_measurement.py)
encode the scalar clamp distinction, explicit sensor-object binding and refusal
to invent Rapier outer totals. Their archived-trace test checks all 1,800 rows
of the published VH4 cell; it does not rescore VH4. Contact-rich accounting needs
its own full generalized-force/integrator treatment, including bias, passive,
applied and constraint channels. No scalar residual is promoted to that claim.

The distinct [GPU probe closure](../../sdk/discovery/gpu_measurement_probe_closure_v1.json)
subsequently retained a concrete clamp-boundary counterexample: two of eight
scalar cells use different CPU/GPU derivative branches at the same step after
command reversal. The observed equations remain locally consistent while the
trajectories differ materially. Preserve both branch identity and the original
result when designing training labels and fresh native transfer challenges.

## 2026-10-23 adaptation proposal review

Reviewed the complete [research proposal at f2a6d088](https://github.com/Slagathore/LoColemotion/blob/f2a6d088b68ba16577f31ad834b3ddfe5f09576a/docs/SDK2_ADAPTATION_RESEARCH_BOOTSTRAP.md)
against the current provider implementation and the valid portable search v2.
This is a research/sequencing decision, not a behavioral adoption or campaign
result. The [existing roadmap](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#research-informed-acceleration---2026-10-23)
carries the next work. No external code or model was imported.

Adopt the ordering of host batching, diverse candidate search and deterministic
retrieval before neural residual learning. Retain memory-off and shuffled-key
controls, and match trigger/influence opportunities so another generic correction
cannot masquerade as a retrieval benefit. The small, fixed-topology body family
makes a bounded provider a useful first target without waiting for general
morphology support or formal engine equivalence. Tier 3 can then test bounded,
reversible episode memory over that frozen retrieval provider; residual neural
learning and a history encoder are optional improvements, not prerequisites.

Corrections and implementation boundaries:

1. **Update the source baseline.** The proposal read `5062134`; portable search
   v2 at `dd009d99` subsequently completed the actual controller/provider route
   and fresh CPU transfer audit. It already holds each command for five internal
   steps. Optimize measured host control, readback and capture costs rather than
   restarting commissioning or claiming that control still runs every substep.
2. **Separate the archive from the experiment log.** The default
   [MAP-Elites algorithm, v1](https://arxiv.org/html/1504.04909v1#S3)
   retains the best occupant per feature cell and can replace earlier occupants.
   It does not preserve every evaluation by construction. Keep an append-only
   trial ledger containing failures and replaced elites alongside the archive.
3. **Qualify the v1 compatibility claim.** The current provider already accepts
   refusal/uncertainty and diagnostics. A monitor using those responses can
   preserve v1. The proposal's new fallback enum and receipt authority field are
   schema changes: current structs deny unknown fields. A profile-difference
   bridge also needs an implemented profile execution path and bounded memory;
   it is not supplied merely by declaring a parameterized profile struct.
4. **Treat recoverability as an empirical prediction.** Fit on declared data,
   with unsupported-state refusal and hysteresis, then evaluate fresh. Command
   bounds and bit-exact fallback preserve interface behavior; they do not prove
   future recoverability or universal non-inferiority. Changing influence after
   a slew clamp can change temporal constraints and needs explicit semantics.
5. **Distinguish two statistical questions.**
   [TOST](https://pmc.ncbi.nlm.nih.gov/articles/PMC5502906/) tests both sides of
   an equivalence interval. Non-inferiority tests one unacceptable direction.
   For a fall-rate difference defined as provider minus baseline, the declared
   upper confidence bound must lie below the allowed increase. Freeze the
   estimand, practical margin, error level, cohort/pairing, power and any interim
   looks before evaluation. Dependent simulation frames are not independent
   episodes; a nonsignificant difference does not establish either claim.
6. **Do not promote marginal calibration to conditional safety.**
   [Conformal prediction, v6](https://arxiv.org/html/2107.07511v6)
   supplies marginal coverage under its assumptions, not an automatic bound on
   fall risk among accepted proposals, out-of-domain states or a changing closed
   loop. Split by episode/task groups, state the prediction target and check
   calibration separately. A selective-risk claim needs an appropriate method
   and validation; [conformal risk control, v4](https://arxiv.org/abs/2208.02814v4)
   is an additional reference, not a drop-in proof for arbitrary thresholds.
7. **Separate GPU replay, repeatability and native transfer.** The
   [current MuJoCo Warp documentation](https://mujoco.readthedocs.io/en/stable/mjwarp/index.html#frequently-asked-questions)
   warns that GPU runs can differ numerically and describes a CPU device mode.
   That does not forbid reproducible methods or statistical replication. Keep
   original observed traces, seeds, configuration and outcomes; measure repeat
   variability under a pinned runtime. A fresh native CPU MuJoCo challenge is a
   different backend experiment, not exact regeneration of a GPU trajectory.
   The project remains on its pinned 3.11.0 runtime; no upgrade is implied.
8. **Reduce capture only after qualifying its replacement checks.** Full capture
   found the first search's 3,952 incorrect GPU contact observations. A faster
   lane must retain on-device or boundary checks, complete candidate accounting
   and prospectively selected full-trace canaries. Shortlist and acceptance work
   rerun fresh at their stronger evidence level. Invalid trials remain invalid.

Primary-source spot checks support narrower prior-art statements:

- [Wu et al., PLOS ONE, 2026](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0356505)
  describes a CPG with bounded residuals, gait-parameter proposals and position/
  command-rate projection on an eight-actuator robot. This is relevant prior
  art, but it is not the same velocity-delta ABI or engine-transfer evidence.
- [Wang et al., RTPC, v1](https://arxiv.org/abs/2610.24573v1) reports a retrieval
  correction result that did not replicate and was not distinguishable from
  random corrections in the tested family. Its task is VLA manipulation, not
  quadruped locomotion. Use the control lesson without treating it as a result
  about this provider or about retrieval generally.

These checks used the linked primary HTML/abstract versions and repository
source, not newly archived PDF bytes. They do not certify all sources or license
entries in the proposal. Imported code remains subject to the repository's
normal provenance/license review. Possible novelty of an integration is a
research hypothesis, not established by this literature selection.

## 2026-10-23 context-indexed episode feedback

The retained native comparison supports frozen retrieval in its finite domain
but gives episode memory a 0/3 benefit result. Its global per-action offsets
reuse feedback across contexts: the diagnostic records 34/35 changed choices
without matching phase/contact/nearby-state feedback for the decisive offsets.
This observation motivates a distinct component; it does not prove its benefit.

[Pritzel et al., Neural Episodic Control, ICML 2017](https://proceedings.mlr.press/v70/pritzel17a/pritzel17a.pdf),
sections 3.1-3.3, indexes per-action memories by state representations and uses
normalized kernel weights over nearby keys. The key represents the action-time
state; insertion waits for the outcome estimate. Adopt context-indexed lookup
and delayed credit, using the existing canonical cue and frozen casebook. The
new component is not an NEC replication: it has no learned visual embedding,
Q-value bootstrapping, gradient updates or Atari performance claim.

[Blundell et al., Model-Free Episodic Control, v1](https://arxiv.org/html/1606.04460v1#S2)
explains that retaining only the highest observed return can produce risk-seeking
behavior in stochastic settings. This component retains negative residuals and
uses weighted averaging rather than best-return selection. Its 64-record bound,
oldest-first eviction and explicit checkpoint/rollback/reset are project choices,
not results established by either paper. Neither source establishes locomotion
safety or transfer across this project's engines.

These are primary-paper idea adoptions. No external implementation, model or
third-party code was imported. The native successor must earn its own result
with memory-off, shuffled-proposal and shuffled-feedback controls, unchanged
command bounds and measured influence exposure. Empirical withdrawal monitoring,
unopened evaluation and qualification remain separate work.

The [native contextual comparison](../../sdk/discovery/gpu_contextual_influence_closure_v1.json)
subsequently verifies 176 feedback updates and 84 selections using matching
context, but memory benefit remains 0/3. Correct implementation of a borrowed
memory mechanism is therefore insufficient evidence of useful adaptation here.
The result motivates investigation of action credit, prediction error and a
declared task that actually requires adaptation; it does not refute either
paper's distinct algorithm or domain. Both the global and contextual negative
results remain retained, and evaluation groups remain unopened.

## 2026-10-23 action credit and physical context

The [retained action-credit diagnostic](../../sdk/discovery/contextual_action_credit_diagnostic.py)
finds one-sided feedback in 20/22 ordinary-memory choice changes. Observed
prediction error is often larger than the leading action-score gap. This
motivates learning physical context and reporting uncertainty; it does not
identify which unexecuted action would have performed better.

[Kumar et al., RMA, v1](https://arxiv.org/html/2107.04034v1)
estimates a latent physical context from recent state/action history. Section
III-B also explains why expert trajectories alone are inadequate and trains
the estimator on trajectories affected by its own prediction errors. Borrow
the separation between persistent physical context and fast state, and the
need to cover those deviations. A 64-entry ABI allowance is not an implemented
estimator: the current host supplied empty history. The new causal-history
host closes that input gap but has no learned encoder or RMA performance claim.

[Cully et al., 2014 preprint v2](https://arxiv.org/html/1407.3501v2)
models performance residuals over a repertoire with a Gaussian process and
chooses experiments using prediction uncertainty. It is a useful alternative
to treating unobserved action offsets as equally known. Its repeated physical
trials and behavior-space assumptions differ from this continuous controller;
an eight-second windowed comparison is not a replication of that method.

For the next implementation, history-conditioned physical context offers a
diagnosable target and an oracle-condition control, at the cost of new varied
training data and estimator validation. Repertoire-based Bayesian search offers
explicit exploration and uncertainty, but consumes additional trials and needs
a declared exploration budget. Further offset tuning is inexpensive but leaves
the action-identification problem unresolved. Start with a bounded motor-
effectiveness family, establish that an oracle has useful control authority,
then train and test context inference with history-off and shuffled-history
controls. Unsupported dynamics and withdrawal monitoring remain separate.

These are primary-paper idea adoptions. No external code or model is imported.
No new result establishes recoverability, safety probability, cross-engine
transfer, statistical superiority or release authority.

## 2026-10-23 motor-effectiveness oracle pilot

The [MuJoCo velocity-actuator reference](https://mujoco.readthedocs.io/en/stable/XMLreference.html#actuator-velocity)
defines a fixed gain `kv` and an affine velocity bias `-kv`. The
[force-limit documentation](https://mujoco.readthedocs.io/en/stable/modeling.html#force-limits)
distinguishes output-force clamping from input-control clamping. These semantics
motivate scaling both gain and symmetric force caps while retaining velocity
targets and the existing transmission. The pinned 3.11.0 native and Warp arrays
are checked against the declared profile; current documentation is not a runtime
upgrade or a substitute for those checks.

The [new task](../../sdk/discovery/gpu_motor_effectiveness_v1.json) first asks
whether a condition-known selector over nine constant bounded profiles is useful
on fresh confirmation starts. Discovery alone chooses per-condition and shared
profiles. This makes the control-authority question observable before spending
trials fitting the RMA-inspired history estimator discussed above. Scaling gains
and caps together is a declared model of motor effectiveness, not a calibrated
model of damaged hardware. Five settings and two start families per phase do not
establish continuous coverage, broad robustness or engine transfer.

No external implementation or model was copied. This pilot fits no history
encoder, does not reproduce RMA or Intelligent Trial and Error, and cannot bound
all residual policies with its nine-profile oracle. Its finite comparison has
no population-inference or non-inferiority authority. Only complete independently
verified discovery episodes may be reused for later development fitting;
confirmation is excluded and unopened evaluation groups remain sealed.

The [completed pilot](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-motor-pilot---2026-10-23)
is a valid negative: 75/90 discovery episodes were eligible, but all three roles
failed both left-75 confirmation starts, leaving 24/30 eligible. The fixed
conditioning-value criterion is false. Profile 6 survived both discovery starts
and failed both confirmation starts; this is a concrete reason to diagnose and
strengthen control before fitting an RMA-inspired estimator. Discovery and
confirmation also differ in batch width, so the result does not isolate the
cause as initial-state sensitivity. It does not prove that all nine profiles, or
all bounded residual controllers, lack useful control authority.

The measured discovery readback cost was 357.754 seconds, versus 35.742 seconds
for integration and device history. The official
[MuJoCo Warp tutorial](https://github.com/google-deepmind/mujoco_warp/blob/main/notebooks/tutorial.ipynb)
uses `get_data_into` for host readback. Inspection of the pinned 3.11.0
`mujoco_warp/_src/io.py` (SHA-256
`6fe550047ed4b82c307741f84a8a4800587469c52e5ce292a3073824f3451fa6`)
shows repeated `.numpy()` transfers in each per-world call. Caching immutable
host arrays for one prepared command boundary is a proposed local optimization,
not an existing qualified batching API. It needs complete field, contact,
clock, aliasing and controller-output conformance plus fresh native measurement.
No library code was copied and no capture reduction was made in the pilot.

The matched diagnostic separates batch width and neighboring controller
composition from initial lateral velocity while preserving the same focus
slot. The official [Warp collision implementation](https://github.com/google-deepmind/mujoco_warp/blob/main/mujoco_warp/_src/collision_core.py)
uses a shared atomic contact counter and stores each contact's world identity.
This motivates inspecting attributed native traces; it does not establish
cross-world physical coupling. The installed solver's per-world convergence
flags also do not promise bitwise trajectory equality across batch sizes.
The new finite diagnostic retains numerical differences and every failed
episode without changing tolerances or the original pilot result. No upstream
source or pretrained model was copied and no runtime was upgraded.

The [completed matched diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-matched-motor-diagnostic---2026-10-23)
retains 12/48 eligible episodes. Profile 6 passes every tested 0.002 m/s instance
and fails every 0.0035 m/s instance, across batch widths, neighbor compositions
and fresh repeats. Eligibility does not flip in any same-start comparison,
although native trajectories and commands differ. This supports developing a
phase/state-dependent controller family before fitting a history estimator; it
does not prove numerical determinism or identify a particular GPU kernel as
the cause. All nine constant profiles fail at the second start in one fresh
mixed batch. Their time-varying combinations remain an untested possibility.

The subsequent CPU challenge follows MuJoCo's documented
[split simulation loop](https://mujoco.readthedocs.io/en/stable/programming/simulation.html):
prepare position/velocity observations with `mj_step1`, set motor targets,
then advance dynamics with `mj_step2`. The documented split supports the pinned
implicitfast integrator. Named actuator and joint force sensors are retained
immediately after each completed step, before the next preparation recomputes
the state-dependent quantities. The native model, sensor identities and full
stream joins remain executable checks; current documentation does not upgrade
the pinned runtime or establish CPU/GPU equivalence. No external code was copied.

The [completed CPU challenge](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-native-cpu-motor-challenge---2026-10-23)
retains four valid negative episodes: baseline and profile 6 fail at both exposed
starts. The earlier GPU positive did not transfer under this finite native CPU
challenge, despite equalized initial values. That observation does not identify
the backend mechanism or justify changing the earlier result. It strengthens
the reason to establish a useful phase/state-dependent control family before
fitting an RMA-inspired history estimator: inference cannot supply control
authority that the tested action family has not demonstrated. The diagnostic
has no fitting or selection authority; fresh development discovery is required.

## 2026-10-23 support-conditioned body feedback

[Iscen et al., PMTG, CoRL 2018](https://proceedings.mlr.press/v87/iscen18a.html)
demonstrates that compact observation-conditioned policies can complement a
trajectory generator. Its learned controller also modulates generator parameters.
The [stance-feedback component](../../sdk/adaptation_provider/stance_feedback_v1.py)
uses that architectural motivation while keeping this project's generator fixed:
current attitude/rate feedback and optional speed error request small planted-foot
motions through the existing velocity-residual interface. No PMTG implementation,
weights or performance claim is imported.

The inverse-kinematics calculation uses the damped least-squares expression
`J^T (J J^T + lambda^2 I)^-1 v`, described in
[Buss's author-hosted IK survey](https://mathweb.ucsd.edu/~sbuss/ResearchWeb/ikmethods/iksurvey.pdf).
This local implementation specializes the calculation to the exact planar
two-joint S169 leg and verifies its forward kinematics and Jacobians against
retained native body poses and axes. Fixed damping makes the solve finite at a
straight leg; it does not create a missing degree of freedom or enforce actuator
limits. The existing resolver separately enforces correction, slew and speed
bounds. No external source code or runtime dependency was copied. The family is
untrained, and fresh declared physics must establish whether the feedback helps.

The subsequent [closed native discovery](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-cpu-stance-discovery---2026-10-23)
retained **0/24 eligible episodes** and an empty shortlist. Complete independent
replay validates execution, not this control design's usefulness. A separately
labeled post-hoc diagnostic finds correction clipping in 1,597/2,551 pre-failure
feedback decisions and near-straight posture in 4,229/5,105 supported-knee
observations under its explicit trigonometric rule. These local counts support
separating correction authority and posture bias in a successor; they do not
prove either is causal or import a result from PMTG or the IK survey. No policy
was trained and no Tier 2/Tier 3 benefit was established by this family.

## 2026-10-23 posture preference and explicit correction authority

The [posture successor](../../sdk/adaptation_provider/posture_feedback_v1.py)
uses the damped least-squares objective described in
[Buss's survey, section 5](https://mathweb.ucsd.edu/~sbuss/ResearchWeb/ikmethods/iksurvey.pdf)
as its starting point. The local extension centres its regularizer on a supported
joint-posture velocity preference. Its normal equation becomes
`(J^T J + lambda^2 I) delta = J^T v + lambda^2 u`; this extension and the chosen
reference/gains are project design decisions, not a locomotion result supplied
by the survey. Independent tests check that equation and the objective minimum.
Damping means `(I - J# J)` is not an exact nullspace map, and physical execution
must determine attained posture and usefulness.

The [declared factorial](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#posture-and-envelope-factorial-prepared---2026-10-23)
separates correction magnitude, slew and posture preference while preserving
native force limits and final speed limits. This follows the retained clipping
and posture observations; it does not turn them into causal proof. The model is
untrained, all 123 zero-world controls pass, and native benefit remains open at
this preparation checkpoint. No external source code or dependency was imported.

The subsequent [complete native factorial](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-posture-and-envelope-factorial---2026-10-23)
retains **1/18 eligible and 17/18 negative** episodes. The all-high corner walked
0.3804 m forward through four seconds at one start and failed the other, leaving
no complete eligible pair. All 24 predeclared contrasts and the original
failures remain in the closure. This is one finite local walking observation;
it does not import a locomotion guarantee from the inverse-kinematics source or
establish useful adaptation. Start sensitivity remains the next control question.

## 2026-10-23 body-attitude and rate factorial

The [body-gain successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#body-gain-factorial-prepared---2026-10-23)
reuses the already reviewed damped inverse and the project's existing
body-attitude/rate feedback. It adds no external algorithm, code or dependency.
The two gain levels are local prospective design choices within the original
declared gain domain, motivated by the retained one-start walking result and
failure at the other start. Eight analytic/ABI controls and ten route controls
join the inherited gate for 141 passing zero-world controls. The native test
must establish usefulness; source compatibility and literature do not supply it.

The [completed native comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-body-gain-factorial---2026-10-23)
retains four eligible and six negative episodes. Every feedback corner passes
only the 0.005 m/s start, so the tested attitude/rate gains do not resolve the
start split. All eight planned contrasts remain intact. A separately labeled
post-hoc common prefix describes different front-right support return, without
causal or selection authority. The next design question is contact/kinematic
support transfer; a further gain sweep is not promoted from single-start scores.

## 2026-10-23 fixed-torso ground-reach diagnosis

The [retained native diagnosis](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#fixed-pose-ground-reach-diagnosis---2026-10-23)
adds an elementary geometric bound derived from the exact local two-link
morphology. Each rotated planar segment has vertical contribution at least
`-L*hypot(R_yx,R_yy)`; the straight-leg witness attains the sum within the
compiled joint limits. Independent numerical grid and native endpoint checks
validate this calculation. No external algorithm, source code or dependency
was imported. This is a local post-hoc observation, not a literature result.

Both outcome groups initially include unreachable front-right poses, while
only the successful group regains support within the chosen prefix. A bounded
body-height/vertical-rate successor is the next design hypothesis. Geometry
does not establish achievable motion or controller benefit; no measured foot
forces are available in these traces. Prospective fresh-world tests remain
necessary, with original negative outcomes and the empty shortlist preserved.

## 2026-10-23 bounded stance-height successor

The [height successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#body-height-successor-prepared---2026-10-23)
reuses the previously reviewed damped inverse from
[Buss's survey](https://mathweb.ucsd.edu/~sbuss/ResearchWeb/ikmethods/iksurvey.pdf).
It adds a local bounded height/vertical-rate request and a geometric height cap
from the retained two-link reach diagnosis. The chosen height, margin, gains
and bounds are project hypotheses. The survey does not supply these settings
or a locomotion guarantee; planar inverse kinematics does not guarantee the
requested torso translation under contact and force limits. No external code
or dependency was imported. Independent normal-equation and real-ABI controls
pass; fresh native physics must establish usefulness.

The subsequent [closed native comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-body-height-discovery---2026-10-23)
retains three eligible and three negative episodes. The height role passes
both starts, while the unchanged reference passes one and baseline neither.
At the already successful start, the height role has worse tracking quality
by 0.0275593 m/s. This local finite result selects a candidate for confirmation;
it establishes no general robustness, learned adaptation or literature-derived
performance guarantee. Fresh longer-horizon and healthy-body comparisons are
required before using the candidate in another adaptation comparison.

The [fixed-candidate follow-up](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#body-height-duration-and-nominal-confirmation-prepared---2026-10-23)
extends duration to twelve seconds and adds the nominal actuator profile, with
fresh baseline and reference worlds. It changes no control equation or bound.
Full-horizon eligibility and censored quality differences remain distinct; an
exact finite comparison is not a statistical non-inferiority result. The new
controls pass, but physical confirmation remains unopened.

The [completed duration/nominal comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-body-height-duration-and-nominal-confirmation---2026-10-23)
retains nine eligible and three negative trials. The fixed height role passes
all four twelve-second trials, but its nominal tracking score is below baseline
at both starts; the declared nominal quality guard is false. This motivates a
new discovery question about causal-history/context-dependent selection. It
supplies no training data, replacement selection, learned benefit or statistical
non-inferiority result. Future fitting must use separately authorized discovery;
all three failures and the healthy-body costs remain part of the record.

## 2026-10-23 causal-prefix repertoire preparation

The [declared training successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#causal-prefix-repertoire-discovery-prepared---2026-10-23)
uses the earlier reviewed idea of inferring dynamics from recent states and
issued actions. It introduces a local 16-value joint-response feature vector,
not an implementation or reproduction of a published adaptation model. The
64-command baseline prefix is a prospective design choice using the existing
history capacity. It must leave enough physical opportunity for the fixed
controller to work; immediate-feedback confirmation cannot establish that.
No external source code or dependency was imported.

Eight real-ABI host controls and ten route controls pass; the complete gate
contains 192 passing controls. Training, calibration and evaluation starts are
declared before collection. The reader joins repeated fresh prefixes into one
training group and preserves every fixed-role outcome. Only complete verified
training data may support fitting. The earlier confirmation is excluded, and
no native result, learned benefit or broad generalization follows yet.

## 2026-10-23 completed causal-prefix repertoire and history coverage

The [closed training repertoire](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-causal-prefix-repertoire---2026-10-23)
retains twelve eligible nominal trials and twelve failed degraded-body trials.
All eight shared prefixes are verified training groups, but no degraded
candidate survives the unchanged four-start selection rule. Nominal baseline
ranks first. The sixty-four-command baseline observation design therefore has
no useful degraded action mapping in this finite training population. The
previous confirmation used different starts and immediate height feedback;
this comparison does not isolate an activation-delay effect.

Re-read [Kumar et al., RMA, sections III-B and III-C](https://arxiv.org/html/2107.04034v1)
on 2026-10-23. Its estimator uses recent states and actions; training includes
trajectories generated using imperfect estimated context, rather than only
expert behavior. A controller that changes its own input distribution needs
that training coverage. Its history window does not prescribe an initial
period of baseline-only control. Our common baseline prefix and one-time fixed
choice are local experimental restrictions, not a reproduction of the paper.

The result motivates earlier causal observation and/or stronger initial
control under a new declaration. Authorized training histories can test
context feasibility, while fresh native worlds must establish whether the
chosen control can help at the declared activation time. Do not reinterpret
this failed delayed repertoire as a positive selector, fit from the earlier
confirmation, or expose reserved calibration/evaluation to tuning. No external
code or dependency was imported; no published performance claim transfers here.

## 2026-10-23 early causal context feasibility

The [16-command diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-early-context-feasibility---2026-10-23)
implements a small local label estimator over the already authorized training
prefixes. In four blocked folds it classifies 8/8 condition/start groups; the
constant-nominal and synthetic association-reversal controls score 4/8 and 0/8.
Each fold holds both conditions at one initial velocity out together, and the
three repeated role prefixes count once. The complete source population retains
all twelve negative trials. Seven component and three final closure controls
pass, with a deterministic regeneration from the original native records.

This is an observability result for the two exposed profiles at the specified
training starts, not a reproduction of RMA or a physical adaptation result.
The fixed 16-command window was chosen before this analysis; no feature/window
search, confidence calibration or reserved evaluation was performed. The fitted
centroids have no action mapping or control authority. A matched native timing
comparison must establish usable feedback before the inferred context can be
credited with useful control. Continuously updated adaptation still needs
coverage of the histories its own choices produce, as discussed above.

## 2026-10-23 matched activation preparation

The [matched activation declaration](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#matched-height-activation-prepared---2026-10-23)
turns early context observability into a separate control question. Fresh
baseline, immediate-height and sixteen-command-delayed-height worlds use the
same four exposed degraded-body starts. It preserves the earlier local height
controller and all eligibility limits, while isolating the declared onset
between the height roles. The 64-command negative changed both onset and
starts; this new comparison is needed before attributing a timing effect.

All 217 zero-world controls pass; native execution remains unopened at this
checkpoint. No published research performance transfers to this local controller,
and an 8/8 internal condition classifier does not establish physical benefit.
The campaign imports no external code or new dependency. Reserved groups and
prior confirmation remain excluded from development fitting.

## 2026-10-23 matched activation outcome

The [completed comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-matched-height-activation---2026-10-23)
retains one eligible and eleven negative native CPU episodes after all 217
controls. Immediate height passes only the 0.001 m/s start; baseline and delayed
height pass none. All seven closure controls pass. The four-start shortlist is
empty, while all twelve paired quality contrasts preserve censoring. The shared
sixteen-command baseline histories are verified separately from immediate
feedback histories, so the latter never supply mislabeled baseline features.

This narrows the local design question: earlier context is observable, but
immediate use of the existing controller still fails three training starts.
The observation delay cannot by itself explain that coverage deficit. Retained
support geometry, requested corrections, resolver clamps and observed response
need mechanical diagnosis before another controller is proposed. The prior
RMA discussion motivates context-dependent control; it does not make this
available action reliable. No external code or dependency was imported and no
published result or earlier confirmation is used as fresh training evidence.

## 2026-10-23 retained command composition

The [height-composition diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-height-composition-diagnosis---2026-10-23)
verifies a post-hoc common prefix from all four immediate-height training
trials. It finds opposing baseline vertical motion in 744/994 supported-leg
observations, including the positive trial. Seven controls pass, with a separate
finite-difference projection oracle and full original-closure verification.
The body-motion request excludes the gait objective; its fixed-state discrepancy
is neither the declared quality metric nor evidence of a causal failure.

The primary [MIT record for Di Carlo et al. (2018)](https://dspace.mit.edu/entities/publication/bc8c7e1e-5830-443f-a879-787947111fcf)
describes convex predictive planning of ground reaction forces for a
torque-controlled quadruped using simplified three-dimensional dynamics. Only
the primary abstract was accessible in this review; the full accepted manuscript
was not retrieved. This motivates examining combined body requests and contact
constraints, but supplies no implementation or performance evidence here.
The current provider emits velocity residuals, so force-control results cannot
be transferred without a separately verified actuation mapping. No external
code or dependency was imported.

The next local hypothesis instead reuses the already reviewed damped inverse
to compensate opposing baseline vertical motion during observed support. Its
formula and fresh comparison roles are recorded in the roadmap. This proposal
must still pass analytic, ABI and physical checks; an improved fixed-state
projection alone cannot establish a useful controller or a learned selector.

## 2026-10-23 support-vertical composition preparation

The [local successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-support-vertical-comparison---2026-10-23)
implements the previously declared opposing-vertical hypothesis through the
existing damped inverse and bounded velocity-residual ABI. Eight component
controls include an independent damped normal equation and two-core agreement;
eight host and ten synthetic route controls also pass. The complete applicable
gate passes all 250 controls without new worlds. Sixteen fresh native trials
remain prospective. This does not implement the cited predictive force planner
or establish physical benefit. No third-party code or dependency was imported.

## 2026-10-23 support-vertical outcome and coordination question

The [complete comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-support-vertical-comparison---2026-10-23)
retains 2/16 eligible trials and an empty four-start shortlist. One positive
paired tracking score improves; eligibility coverage does not. All seven
closure controls pass. The current hypothesis has not produced a usable
condition-dependent controller family.

Re-read [Wu et al., primary HTML](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0356505),
sections 2.2-2.4 and 2.7. Their feedback uses contact mismatch and body attitude
to adjust phase; leg residuals observe phase/contact context, while shared
frequency and clearance proposals preserve coordination. This motivates a
retained-data diagnosis, not a causal conclusion about the present failures.
Their position-servo and gait-parameter interface does not implement this
project's velocity-residual ABI. No code, weights or numerical gains were
imported. The next controller still requires its own prospective comparison.

## 2026-10-23 phase/contact and command-response diagnosis

The [retained-data reader](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-phasecontact-and-command-response-diagnosis---2026-10-23)
now covers all sixteen trials over the same 96-command prefix. Eight controls
pass with zero new worlds. Actual phase memory is already exposed through the
v1 provider context. Scheduled stance lacks observed support in 1,868/4,896
leg observations, and the fixed-torso reach bound excludes floor contact in
1,442 of those. Both positive trials share this pattern, preventing a causal
or success-predictor interpretation.

The primary [Wu et al. method](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0356505),
sections 2.2-2.4, motivates using actual phase/contact context to coordinate
residuals. The local next hypothesis is bounded release before scheduled
liftoff, with the existing slew resolver retained. This is a development
inference from the local measurements, not a replication of their learned
position controller. It may remove useful support as well as conflicting
corrections; fresh full-horizon and healthy-body comparisons remain necessary.
No third-party code, weights or gains were imported, and no claim gate changed.

## 2026-10-23 phase-aware residual-release preparation

The [local successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-phase-release-comparison---2026-10-23)
now implements bounded release using actual v1 phase context. It derives the
44-command interval from this project's existing correction and slew limits;
it does not copy paper gains, policies or code. All 287 zero-world controls
pass, including complete-cycle real-ABI agreement on both frozen cores and an
independent taper calculation. The prospective comparison includes all four
training starts and healthy/degraded motors, with a finite zero-observed-loss
healthy-body screen. Physical usefulness and experience-dependent adaptation
remain unproved until fresh execution and closure.

## 2026-10-23 phase-release physical comparison

The [completed comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-phase-release-comparison---2026-10-23)
retains all 32 CPU trials after the full 287-control gate and independent
replay: 19 eligible and 13 negative. Immediate phase release succeeds at two
weakened starts where the vertical reference fails, but fails at the reference's
successful start. Delayed release succeeds at none of the four weakened starts.
All nominal trials survive, while every corrected role loses nominal tracking
quality at every start. Eight closure controls pass; the declared fixed-role
shortlist remains empty.

These finite observations support investigating a repertoire of complementary
behaviors and earlier causal selection. They do not establish that the local
rule reproduces Wu et al.'s learned position controller, explains a cause, or
provides useful adaptation. A future successor must retain the uncovered
weakened start, delayed-control failure and healthy baseline in its question.
No third-party code, weights or gains were imported; no claim gate changed.

## 2026-10-23 first-response context and feedback repertoire

The [completed fit](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-first-response-repertoire-fit---2026-10-23)
reuses all 32 closed training outcomes and constructs zero worlds. The earliest
causal response classifies 8/8 groups in paired-start internal validation; 24
immediate episodes retain nine failures and yield 720 eligible cases. Ten
component and four closure controls pass. The healthy baseline remains an
explicit fitted option, and the uncovered weakened start is not removed.
Runtime selection and useful adaptation remain unproved.

Re-read the primary sources for [Cully et al., Robots that can adapt like
animals](https://arxiv.org/abs/1407.3501v4) and [Kumar et al., RMA](https://www.roboticsproceedings.org/rss17/p011.html).
The first constructs a behavior map before deployment and uses it to guide
trial-and-error adaptation after damage without requiring self-diagnosis. RMA
combines a base policy with a simulation-trained adaptation module. These
motivate maintaining complementary behaviors and estimating hidden conditions
from experience. Our one-command window, centroid classifier, velocity-feedback
experts and selection rules are local hypotheses; they are not reproductions
of either method or imported paper constants. No third-party code, weights or
dependencies were copied. Internal context accuracy and repertoire coverage
remain separate from physical control benefit and reserved evaluation.

## 2026-10-23 conditioned runtime selection preparation

The [conditioned successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-conditioned-selection-comparison---2026-10-23)
connects the local context estimator and feedback repertoire to the production
host. The first sparse-case refusal remains retained. A distinct dense fit
uses overlapping thirty-command windows from the same fifteen eligible
episodes, retaining nine failed fitted episodes and the full source ledger.
It adds examples, not independent trials, and changes neither the context
estimator nor support limits. Forty-eight focused controls pass without new
worlds, including actual-history, frozen-model and independent action checks.

The prospective forty-world comparison retains baseline, disabled, frozen,
shuffled and unchanged reference roles in healthy and weakened conditions.
It tests the local behavior-selection hypothesis motivated by Cully et al.
and RMA; it does not reproduce either method. Supported correction opportunity
and actual influence remain separate measurements. No third-party source,
weights, numerical gains or dependency was imported. Useful physical selection
and outcome-memory adaptation remain unproved until their own comparisons.

## 2026-10-23 conditioned selection native comparison

The [completed comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-conditioned-selection-comparison---2026-10-23)
retains all forty fresh CPU trials: 26 eligible and fourteen negative after
complete independent replay. Frozen selection passes two weakened starts,
while baseline and disabled control pass none. Shuffled selection also passes
two, with a different success set. Healthy selection preserves baseline quality
at all four starts, but no role passes the complete declared screen. Nine
closure controls verify the exact retained population and reject altered
sequences, censored-quality changes and expanded authority.

This result supports the local implementation of causal context and bounded
retrieval, while leaving learned-association benefit unproved. The shuffled
successes constrain the next hypothesis: inspect action choice and its
full-episode consequences before introducing an outcome-memory successor.
These finite observations do not replicate Cully et al. or RMA and do not
establish useful Tier 3 adaptation. No external code, weights, gains or new
dependency was imported. Reserved evaluation and promotion remain unopened.

## 2026-10-24 selection windows and policy-induced state coverage

The [complete selection diagnosis](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-selection-window-and-case-support-diagnosis---2026-10-24)
retains all forty trials and independently regenerates them with eight passing
controls and zero worlds. Most scored thirty-command windows change or withdraw
their proposed expert. The hardest start also has optimistic constant-expert
windows and early support loss; a low-switch failure prevents attributing all
failures to switching. Original failures and null official qualities remain.

Sutton, Precup and Singh's [Between MDPs and semi-MDPs](https://www.sciencedirect.com/science/article/pii/S0004370299000521)
(1999; primary abstract consulted) motivates considering policies that persist
for multiple steps. The local prospective hypothesis uses thirty commands
because that is this repository's label horizon, not a constant from the paper.
It would retain immediate support refusal. No options-learning algorithm or
performance guarantee has been reproduced.

Ross, Gordon and Bagnell's [A Reduction of Imitation Learning and Structured
Prediction to No-Regret Online Learning](https://proceedings.mlr.press/v15/ross11a.html)
(2011; primary abstract consulted) explains why sequential actions change the
states subsequently observed. That motivates checking coverage under the
selected policy rather than treating fixed-expert trajectories as complete
runtime coverage. This project has neither run DAgger nor supplied its expert
labels or guarantees. No external source code, weights, gains or dependency
was imported. Temporal commitment, additional state and coverage are local
hypotheses; useful physical selection and Tier 3 adaptation remain unproved.

The separately implemented [commitment component](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#implemented-committed-selection-component---2026-10-24)
now passes sixteen controls with zero worlds, including expiry and support
withdrawal through both actual core DLLs. It adds temporal selection state
without refitting the repertoire or updating outcome memory. The original
invalid command-lease fixture and its successful successor remain distinct.
Host integration and a fresh matched native comparison are still required;
this component result does not demonstrate an options-learning algorithm,
coverage improvement, physical benefit or Tier 3 learning.

The [prospective commitment comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-committed-selection-comparison---2026-10-24)
now has nine passing host controls and fourteen passing route controls, alongside
the sixteen provider controls. It preserves the actual missed memory corruption
and the successful independent-reader successor. Forty-eight fresh CPU worlds
will compare current and committed frozen/shuffled selectors with baseline and
disabled controls across the full exposed population. All 388 safety controls
remain required before physics. This tests the local temporal-abstraction
hypothesis; no native result or paper-method replication is claimed here.

## 2026-10-24 committed selection result and control coverage

The [completed comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-committed-selection-comparison---2026-10-24)
retains 29/48 eligible and 19/48 negative native CPU episodes after all 388
controls and full independent replay. Committed frozen passes 1/4 weakened
starts against current frozen at 2/4; committed shuffled passes 0/4 against
current shuffled at 2/4. All 24 healthy episodes preserve baseline quality.
The shortlist is empty. This specific timing rule is not promoted, and the
result does not isolate switching as the general cause or repair missing
state/control coverage.

Read [Ross et al., section 3 and Algorithm 3.1](https://proceedings.mlr.press/v15/ross11a/ross11a.pdf).
DAgger labels states visited by the current policy with expert actions and
aggregates those labeled examples. Our dynamic outcomes are not those expert
queries or counterfactual labels. The [RMA method, sections III-B/C](https://arxiv.org/html/2107.04034v1),
already recorded above, likewise trains its estimator on trajectories driven
by imperfect estimated context. These methods motivate covering induced
states; neither has been reproduced by this comparison.

Read [Johannink et al., Residual Reinforcement Learning for Robot Control,
v2, section III and Algorithm 1](https://arxiv.org/pdf/1812.03201v2). It adds a
learned correction to a fixed feedback controller and learns from the
combined policy's transitions; its experiments concern block assembly. A
separately declared bounded residual-training successor is an option for
broadening our control coverage through the existing proposal interface.
Preserve zero-residual baseline identity, current clamps, complete failures
and prospective eligibility. No external code, weights, trainer, constants or
performance claim transfers here; adding a residual does not establish
empirical recovery or Tier 3 benefit.


## 2026-10-24 state/action coverage and bounded residual optimizer

The [complete diagnosis](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-full-state-and-action-coverage-diagnosis---2026-10-24)
passes ten controls over 48 retained trials and 21,165 fitted cases. Accepted
cues can pair very different joints and previous commands, including startup
command 6 with command 389. Similar differences occur in positives; this is
neither causation nor a support threshold. Commands reconstructed after step
one were not present in the tested provider's history.

Re-read [RMA, section III-A](https://arxiv.org/html/2107.04034v1): its base policy
uses current state, previous action and estimated context. Re-read
[Residual RL, section III / Algorithm 1](https://arxiv.org/pdf/1812.03201v2):
corrections learn from transitions under the combined controller. These motivate
local inputs/training; neither implementation or demonstrated benefit transfers.

Read [Mania, Guy and Recht, Simple random search provides a competitive
approach to reinforcement learning, v1, section 3 / Algorithm 2](https://arxiv.org/pdf/1803.07055).
ARS uses antithetic Gaussian directions, reward-deviation scaling, optional
top-direction selection and training-state normalization; its experiments also
document substantial run variability. The local pure component adds bounded
outputs, complete condition/start group averaging, immutable identities,
reserved-partition refusal, all-direction training moments and an explicit
zero-reward-variance rule. No external code, weights or numerical defaults
were imported.

Ten numerical controls pass, including an analytical update and analytical
plant optimization, with zero native worlds. This is not a trained locomotion
policy, full benchmark replication or calibrated support estimator. Production
history, morphology/task binding, support refusal, a prospective reward/budget,
retained failures and complete independent update replay remain necessary.
Fresh physical comparison and all Tier 2/Tier 3 promotion gates stay open.

### Residual runtime integration follow-through - 2026-10-24

The [runtime component](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#implemented-residual-provider-and-continuous-history---2026-10-24)
applies the already recorded RMA previous-action input and residual-control
design motivations through our public ABI. Its 88 inputs include full joint
state, exact phase, actual per-actuator limits and continuously supplied latest
resolved actions. This is a local bounded linear development family, not a
reproduction of RMA, its learned latent estimator or the Residual RL algorithm.

Twenty-two combined controls verify the optimizer and real production
composition/resolver on retained inputs through both core DLLs. Exact model
bytes and changing actuator limits are now explicitly tested. Reusing original
states while proposing different actions does not create induced trajectories:
there is still no native residual training, learned confidence calibration or
new locomotion benefit. The next evidence must come from the prospectively
bounded native training route and independent complete reward/update replay.

### Prepared native residual route follow-through - 2026-10-24

The [three-world route declaration](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-residual-native-execution-route---2026-10-24)
turns the existing residual-control motivation into a bounded native interface
check. Thirteen controls pass without constructing physics; the full launch
requires 85 controls and clean published source. Absent, zero and untrained
probe roles retain complete native transitions and independently replay the
production resolver. Synthetic test states are explicitly ineligible as
changed-controller training transitions.

This is preparation for collecting induced states, not training or replication
of the referenced methods. Actual native route closure, prospectively defined
group-balanced failure rewards and complete optimizer update replay still
precede a training campaign. No new research claim or external code is imported.

The first launch then stopped before tests or worlds on a source-path key
mismatch. The [prospective manifest correction](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#corrected-residual-native-launch-manifest---2026-10-24)
adds a real snapshot-manifest control: fourteen focused controls pass and the
required launch gate is 86. The physical plan is unchanged. This retained
infrastructure failure adds no physical observations or research authority.

### Completed native residual route follow-through - 2026-10-24

The [native route closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-residual-native-execution-route---2026-10-24)
now verifies actual combined-controller transitions in three one-second CPU
worlds, with all 86 launch controls and six closure controls. Zero residual
preserves the complete baseline trace; the untrained probe changes actual
inputs and positions. This closes the interface question and supplies no
training-data, policy-improvement or method-replication authority.

Portable control consumed 4.738 s of the measured 6.179 s loop total, while
native integration consumed 0.062 s. This small descriptive observation
motivates production-path profiling before a larger training budget; it is
not a GPU scaling result. Group-balanced failure rewards, prospective
conditions/seeds/budget and complete reward/update replay still precede
learning. The original research motivations and all promotion gates remain.

### Native residual training contract follow-through - 2026-10-24

The [native training preparation](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-native-residual-training---2026-10-24)
uses the antithetic directions, reward-standard-deviation scaling and running
observation moments described in [ARS Algorithm 2](https://arxiv.org/pdf/1803.07055).
Its 0.01 step size and 0.02 perturbation scale lie within that paper's reported
search grids; they are local pilot choices, not a transferred locomotion result.
The paper also discusses deterministic policies exploiting survival bonuses by
standing still. Our separately declared tracking reward therefore has no
positive survival bonus and pads every sample from first failure to the fixed
horizon with -1. The existing official quality and failure eligibility remain
separate. This is a local bounded residual variant, not benchmark replication.

[Residual Reinforcement Learning](https://arxiv.org/pdf/1812.03201v2) motivates
optimizing the combined fixed-controller and residual dynamics. Here every
training observation comes from the actual combined controller's native
trajectory; retained states with changed counterfactual commands are never
promoted to training transitions. The local optimizer is ARS, not that paper's
TD3 procedure. All 104 zero-world controls pass, but the three-world execution
fixture and 88-world pilot have not run at this preparation boundary. No new
locomotion benefit, calibrated confidence or Tier 3 memory result is claimed.

### Completed native residual training follow-through - 2026-10-24

The [completed training closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-native-residual-training---2026-10-24)
now supplies actual induced native trajectories and independently reconstructed
updates: three execution-fixture worlds, 64 full-horizon training worlds and
24 fresh comparison worlds, all after complete 104-control launch gates.
The two-update checkpoint improves the healthy quality score at all four
starts but fails every weakened start. It therefore fails its prospective
finite screen. Eight zero-world closure controls recheck all retained files,
raw rewards, observation moments and updates without opening physics.

The first random search perturbation is eligible on all eight training groups.
That exposed-data observation motivates a distinct candidate-selection and
fresh-comparison successor; it is not a substitute final checkpoint, held-out
result, or evidence that either optimizer update improved recovery. Weight
and normalization changes are coupled here, so the result does not identify
the cause of the loss. All valid negative training episodes remain in the
updates, and comparison data never fits the model.

This establishes a functioning local native residual training procedure,
not reproduction of the ARS or residual-RL papers' benchmarks. The retained
research motivations remain useful, while calibrated support, empirical
withdrawal, unopened evaluation, useful Tier 3 memory and three-engine
qualification still require their own prospective evidence.

### Frozen search-candidate comparison follow-through - 2026-10-24

The [training-selected successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prepared-frozen-residual-selection-comparison---2026-10-24)
preserves the exact initial random candidate that was eligible across all eight
exposed training groups. This is a separately declared retrospective selection
over the complete 64-episode training population, followed by a prospective
fresh comparison. It does not change the pilot's failed fixed-final checkpoint
or establish that an optimizer update improved recovery.

The [ARS paper](https://arxiv.org/abs/1803.07055) motivates simple parameter-space
search while reporting substantial variation across seeds and settings.
[Agarwal et al.](https://arxiv.org/abs/2108.13264) explain why few-run point
estimates can support unreliable comparisons and advocate uncertainty-aware
evaluation. These findings support keeping this deterministic eight-group
development comparison finite: fresh re-execution is not independent random
sampling, held-out evidence or a statistical superiority claim. Those require
separate prospective populations and estimands.

All 138 launch controls pass without worlds. The selected model retains its
original weights and normalization; this experiment therefore does not isolate
the separate question of why later weight and moment updates lost recovery.
No external code or model weights are imported, and no ARS benchmark result or
qualified adaptation capability is claimed.

### Frozen search-candidate native result - 2026-10-24

The [completed selected-artifact comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-frozen-residual-selection-comparison---2026-10-24)
now verifies 24 fresh CPU worlds and complete independent replay after all
138 launch controls. The fixed initial perturbation is eligible in 4/4
weakened and 4/4 healthy groups, preserving healthy quality at
4/4 starts. The full finite development screen passes; all eight
disabled trajectories match baseline. Eight closure controls reopen all raw
evidence and reconstruct scores with zero worlds.

The useful research distinction remains selection versus optimizer update:
this selected artifact retains its original weights and identity normalization.
Its outcome does not establish why the fixed final checkpoint failed the
weakened condition. Fresh deterministic execution on exposed groups
does not become held-out evidence or independent random sampling. The next
calibration, withdrawal and reserved-evaluation contracts must preserve those
separations before any broader adaptation claim.

### Causal failure warnings and the unsafe-backup boundary - 2026-10-24

[Geifman and El-Yaniv, Selective Classification for Deep Neural Networks](https://proceedings.neurips.cc/paper/7073-selective-classification-for-deep-neural-networks.pdf)
separate a prediction score from a rejection rule and study the tradeoff between
risk and coverage. Their statistical setting assumes independently sampled
labelled data. The local warning component adopts separate reporting of missed
failures and unnecessary withdrawal requests. It does not reproduce their
neural classifier or inherit their probability guarantees: our deterministic,
correlated training trajectories, exposed starts and tuned threshold do not
supply that sampling basis.

[Chen et al., Runtime Safety Assurance for Learning-enabled Control of Autonomous Driving Vehicles](https://arxiv.org/abs/2109.13446)
combine an advanced controller, a baseline controller with a safety argument,
and verified mode management. Here the deterministic baseline fails the
weakened condition while the selected residual succeeds on the exposed groups.
It therefore cannot be described as a proved-safe backup. A failure warning
and a physically effective intervention are separate engineering questions.

The [completed shadow-warning component](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-residual-failure-warning-component---2026-10-24)
uses a local regularized linear fit, complete retained training episodes and
four start-grouped folds. Both the threshold-tuning diagnostics and full-data
model warn on all 49 failures with no warnings on 15 successful episodes.
All first failures are tilt violations, and the shortest crossfit warning is
only 3.33 ms before failure. These facts motivate measuring the real withdrawal
path and its required lead time; they do not establish recoverability,
independent calibration or a safety guarantee. The threshold was fitted to
the crossfit scores, so alarm rates at that threshold remain tuning diagnostics.
No external code or weights are imported. All reserved groups remain unopened.


### Native withdrawal as an intervention question - 2026-10-24

The [prospective diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-residual-withdrawal-diagnostic---2026-10-24)
turns the preceding rejection-rule and runtime-assurance distinction into three
separate checks: preserving control when the monitor is silent, delivering an
actual baseline handoff and hysteresis reentry, and observing whether a natural
warning changes a known failure. The explicit route request does not change the
warning's prediction or manufacture a positive label.

Both original actors, the full-data warning and all thresholds remain immutable.
The failing actor is an exposed training challenge, not independent evaluation.
Ten fresh CPU worlds are declared prospectively; none has run at this freeze.
A successful handoff will establish execution only. The baseline has no safety
proof and already fails the weakened condition. Finite intervention outcomes
cannot inherit the cited methods' statistical or formal safety guarantees.
No external code or weights are imported, and all reserved starts stay unopened.

### Observed native withdrawal result - 2026-10-24

The [completed diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-residual-withdrawal-diagnostic---2026-10-24)
preserves the silent selected-controller trajectory in both exposed conditions
and executes immediate-zero withdrawal plus natural hysteresis reentry in both
explicit route controls. Automatic withdrawal rescues **0/2 challenge groups**:
the first tilt violation moves 1.67 ms later in the weakened condition and
15 ms earlier in the healthy condition. These are paired finite development
outcomes, not an estimate of robustness or a proof that earlier withdrawal or
another recovery controller could never work. The result motivates separating
warning lead from the fallback controller's actual recovery capability.
All ten outcomes, including four negative trials, remain in the closure.

### Recovery capacity and action provenance - 2026-10-24

[Thananjeyan et al., Recovery RL](https://arxiv.org/abs/2010.15920) separate task
performance from recovery and use offline failure experience to learn the
recovery region. Their Algorithm 1 uses different action semantics in two
buffers: task learning can retain the proposed action under a composite
environment interpretation, while recovery learning uses the executed action.
The transferable design idea is explicit separation of objectives and data
views. Our retained physical history continues to record the command actually
issued. Any future relabelled training view needs its own declared derivation;
it cannot replace physical history or prove an unexecuted action's effect.

[Yang et al., Safe Reinforcement Learning for Legged Locomotion](https://arxiv.org/abs/2203.02638)
tie switching to a recovery controller's capabilities and use predicted future
states when deciding when to return control. Their experiments also expose the
cost of planning: the hardware configuration uses a fixed recovery duration,
and the paper reports remaining failures from controller and trigger-set
imperfections. Neither their trigger values nor formal assumptions transfer
automatically to this morphology and velocity-actuation path.

The local next-step inference is to measure the recovery controller's effective
region before treating a warning threshold or clear-command count as a safety
boundary. Earlier warnings, capable recovery actions and justified reentry are
separate variables. Use prospective fresh paired interventions to distinguish
them, preserve failed transfers, and keep reserved evaluation data out of this
design loop. These sources inform the successor design; no code or weights are
imported and no published performance number is adopted as a local claim.

### Separating recovery timing from controller choice - 2026-10-24

The [prospective paired handoff diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-paired-recovery-handoff-diagnostic---2026-10-24)
implements the preceding research inference as a fixed development comparison.
It crosses a scheduled command-60 handoff and the unchanged warning trigger
with baseline and selected-actor destinations. Three fresh pure-controller
roles provide context. Each intervention must match its fresh challenge-only
native prefix and handoff observation before a paired outcome is interpreted.

The destination remains latched to separate recovery capability from return-to-
task timing. Actual command history and slew limiting continue across actor
handoff; unsupported observations still refuse to baseline. The selected actor
is an unchanged exposed discovery artifact, not a recovery policy trained using
either cited method. Its initial-state successes do not prove capability from
challenge-generated states. No external code or weights are imported. Reserved
starts remain unopened, and all fourteen outcomes must be retained.

### Observed paired recovery handoffs - 2026-10-24

The [completed comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-paired-recovery-handoff-diagnostic---2026-10-24)
finds **0/8 successful interventions** on two exposed groups with exact fresh
pre-handoff prefixes. The selected actor succeeds from both initial states but
fails after all four challenge-to-selected transfers. Earlier handoff delays
healthy failure by 0.790 seconds with baseline and 0.955 seconds with the
selected actor, while moving weakened failure earlier. Timing has a
condition-dependent effect within this finite comparison; neither an initial-
state success nor a warning establishes a recoverable region.

The local next-step inference is to develop a distinct bounded recovery
objective from exposed challenge prefixes, keeping proposed actions, actual
issued commands and any derived training view explicit. Reproduce the prefix
from fresh setup before handoff rather than assuming that partial native-state
restoration is valid. Freeze new training and comparison rules before
execution, and evaluate recovery capability before retuning the trigger or
adding reentry. This applies the cited separation of task and recovery
objectives; it does not reproduce either paper's training method or inherit a
safety guarantee. All fourteen outcomes remain retained, no external code or
weights are imported, and reserved starts stay unopened.

### Recovery-specific objective and fixed scaling - 2026-10-24

[Recovery RL](https://arxiv.org/abs/2010.15920) separates task optimization
from a recovery policy trained to avoid constraint violations.
[Safe Reinforcement Learning for Legged Locomotion](https://arxiv.org/abs/2203.02638)
similarly separates a learner and a recovery controller. These methods
motivate the local decision to test recovery capability from the actual
challenge-generated state before altering warning timing or permitting
return to the task. The new bounded experiment does not reproduce their
learning algorithms or inherit their safety guarantees.

[Augmented Random Search](https://arxiv.org/abs/1803.07055) distinguishes
reward-standard-deviation scaling from its additional online state-whitening
variant. The local successor retains the complete paired weight update but
freezes the warm-start normalizer. This isolates weight changes from changes
to the input coordinate system. All observed moments remain in the update
diagnostic. This is a prospective design choice, not evidence that
normalization caused the earlier failed checkpoint.

The [declared recovery experiment](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-bounded-recovery-training---2026-10-24)
scores post-handoff tilt and full-horizon failure padding, keeping walking
quality separate. Fresh challenge prefixes, actual resolved-action history,
fixed comparison roles and a training-only selector preserve the evidence
boundary. The small exposed pilot cannot establish broad robustness; the
ARS paper's reported seed and parameter variability is a further reason to
keep this result finite. No external code or weights are imported.

### Bounded recovery-training outcome - 2026-10-24

The [completed recovery pilot](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-bounded-recovery-training---2026-10-24)
implements the preceding local experiment motivated by Recovery RL,
Safe Reinforcement Learning for Legged Locomotion and ARS. It does not
reproduce those algorithms. All 64 exposed search trials, two fixed-scaling
updates and eight candidate families were retained. Search yielded 18 eligible
healthy trials and zero eligible weakened trials. In fresh comparisons the
selected and final checkpoints each survive three of four healthy starts and
zero of four weakened starts; initial recovery survives two healthy starts.
The declared eight-group screen fails, and no walking-quality improvement or
safety guarantee is established.

This finite result supports continuing to separate task and recovery
capability. It does not identify whether the remaining failures arise from
the objective, limited search, policy representation, available actuator
authority or the handoff state. The next local step is a complete retained
state/action and support/loading diagnosis, followed by a distinct prospective
successor. No comparison-based reselection, external code or weights, reserved
evaluation, or Tier 3 memory promotion is introduced.

### Portable recovery mechanics and causal inputs - 2026-10-24

The [local component validation](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-recovery-mechanics-component---2026-10-24)
implements point-Jacobian transpose force mapping from the canonical revolute
body tree. The [MuJoCo Jacobian documentation](https://mujoco.readthedocs.io/en/3.11.0/APIreference/APIfunctions.html#mj-jac)
provides the reference meaning of point translation and rotation Jacobians.
The local calculation uses no native Jacobian API: canonical body poses,
anchors and axes match retained native prepared-state data, while independent
finite differences of attached-point motion and gravitational potential check
the generalized force mapping. Contact torque stays about its contact point.

The [actuation model](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#actuation-model)
separates actuator force from contact and other generalized forces. The local
unit-gear velocity profile additionally requires real correction, slew and
final-speed limits before its motor-force clip. The resulting torque interval
is instantaneous at the prepared velocity; it does not guarantee force over
the held command interval. Gravity compensation is not full inverse dynamics.

The finite static-feasibility motivation from Orsolino et al. remains useful,
but this component does not establish their equilibrium conditions or dynamic
recovery. Replaying current-solve measured forces into a projected command is
explicitly retrospective. A causal controller must choose its desired forces
from information available before control, and distinguish declared motor
capabilities from learned estimates. Original unsupported learned-policy
responses remain unsupported; a separate synthetic identity tests the resolver.

### Contact-force observer conventions - 2026-10-24

The [prospective local fixture](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-contact-force-observer-fixture---2026-10-24)
uses MuJoCo 3.11.0's implementation to resolve conventions that the short API
description leaves implicit. In
[`mj_rnePostConstraint`](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_core_smooth.c),
the contact basis is transposed for local-to-world conversion; the resulting
wrench is subtracted from the first geometry's body and added to the second.
Torque is located at the contact point before any origin shift. The proper
native-to-canonical rotation is applied to force and torque alike.

[`mj_contactForce`](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_core_util.c)
clears all six output components, reads active contact constraints using the
declared cone, and subtracts adhesive pull from the normal component.
The observer therefore keeps signed force and inactive zero values. Its
independent reconstruction retains constraint addresses, identities, dimension,
friction, adhesion and the complete constraint-force vector. The exact local
body XML uses an elliptic cone; synthetic pyramidal cases establish algebraic
coverage only.

The [split-step implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
prepares geometry before control, solves constraints in the second phase,
then integrates. Immediate capture after that phase joins solved contact force
to the prepared geometry, while position and velocity have advanced. Another
preparation or forward call can change derived data without advancing time.
The bound host therefore owns both phases and captures synchronously; a
timestamp by itself is not a generic stage certificate.

These are measurement conventions, not evidence of an actuation-feasible
recovery controller. Capsule-contact attribution remains distinct from an
anatomical foot endpoint. The fixture preserves original controller observations
and compares fresh off/on worlds before any controller consumes the new loads.
No external source implementation, model weights or performance claims are
imported.

The [completed local fixture](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-contact-force-observer-fixture---2026-10-24)
now verifies 1,200 captured steps and 2,349 active distal-ground contacts in
four fresh CPU worlds. Off/on native motion is bitwise identical in both
exposed groups; the original weakened failure remains unchanged. Inactive
and other-body branches retain synthetic coverage only. No controller yet
consumes these loads.

The next local inference is to join measured loads and reachable actuation
through an explicit mechanical model. MuJoCo's
[point Jacobian](https://mujoco.readthedocs.io/en/3.11.0/APIreference/APIfunctions.html#mj-jac)
maps generalized velocity to velocity at an actual body-attached contact
point; force mapping uses its transpose. Its geometry must correspond to
the same prepared state. The
[actuation model](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#actuation-model)
separates actuator output, transmission and generalized force. A successor
must preserve these distinctions, actual velocity-command bounds and the
age of the previous-solve contact measurement. Declared model knowledge must
also remain distinguishable from learned motor-capability estimates. These
are requirements for the next component, not a dynamic feasibility proof.

### Recovery action delivery and force-measurement boundaries - 2026-10-24

The [complete recovery diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-recovery-action-and-support-diagnosis---2026-10-24)
separates the actor proposal, the rate-limited correction, the final native
velocity target and retained motor torque. The original outcomes and training
selection remain unchanged. Its contact geometry does not supply normal foot
loads or a force-feasibility certificate.

[MuJoCo 3.11's actuation model](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#actuation-model)
distinguishes actuator output and transmission from constraint forces. The
local affine force check uses the retained velocity before integration, with
the recorded gain, bias and force range. It does not multiply a post-state
velocity error into a replacement measurement. The
[contact-force API](https://mujoco.readthedocs.io/en/3.11.0/APIreference/APIfunctions.html#mj-contactforce)
provides a six-dimensional force/torque in the contact frame. A future capture
must retain the associated contact identity, frame, solver stage and units;
calling the API at a different pipeline stage cannot retroactively recover
the missing historical load record.

[Orsolino et al., Feasible Region: an Actuation-Aware Extension of the Support Region](https://arxiv.org/abs/1903.07999)
show why a geometrically supported configuration can still violate joint
torque limits. Their region includes friction and actuation constraints and
is local to the modeled configuration under a static assumption. That supports
separating geometric support from feasible force allocation. Their static
result does not establish dynamic recovery for this eight-joint velocity-
actuated body, and neither their numerical limits nor performance transfers.

The local next-step inference is an observer-only solver-contact-force
measurement successor, with explicit completed-step timing and fresh
noninterference comparisons before feeding any new measurement to control.
Only then develop an actuation-aware recovery component with a declared
mechanical model and capability boundary. Keep the existing actor, warning,
handoff, limits and reserved starts unchanged in the measurement comparison.
No external code or weights are imported, no contact loads are invented for
old trials, and no safe region or Tier 2/Tier 3 qualification is established.

### Causal configured-force recovery reference - 2026-10-25

The [implemented route and negative weak-case result](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-causal-force-recovery-route---2026-10-25)
combine the existing centroidal-wrench target pattern with verified rigid-tree
virtual work and the declared velocity-actuator model. The new allocation is a
bounded projected-gradient least-squares reference, not an implementation of a
published MPC algorithm. Capped friction-cone projection has analytical and
variational-inequality controls. Torque infeasibility is a penalized residual,
not a hard realizability or dynamic-stability guarantee. A fixed iteration
budget retains its projected-gradient residual without claiming optimality.

This implementation uses configured actuator capabilities and current canonical
geometry; it neither estimates capability nor consumes current-solve measured
forces. The four native trajectories validate the production path and preserve
the weakened-case failures. The prior static-feasibility and actuation references
support the mechanics interpretation only; they do not establish recovery,
cross-engine equivalence, long-horizon behavior or Tier 2/Tier 3 qualification.

### Recovery command-authority diagnosis - 2026-10-25

The [retained constraint diagnosis](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-force-recovery-constraint-diagnosis---2026-10-25)
uses nested instantaneous torque intervals to distinguish force-cap, target-speed,
absolute-residual and residual-slew contributions to requested-torque error.
The absolute errors telescope because each interval is contained in its predecessor.
Analytical controls cover both torque signs, singleton intervals, infeasible
nesting, contact-side signs and moment-origin changes. Relaxed intervals are
post-hoc algebra only; they do not produce alternative physics or establish
causal rescue. Measured contact-force discrepancies remain separate from command
projection error, and static joint-balance residuals omit dynamic terms.

The next implementation can reuse the existing zero-amplitude `hold` motion
protocol and gait-target handling in `sdk/core/src/protocol.rs` and
`sdk/core/src/runtime.rs`, with a distinct host and prospective evidence contract.
Motion-command and support-composition consistency must be tested together;
merely changing a displayed mode or resetting residual history is insufficient.
This is an implementation question prompted by finite evidence, not a published
algorithm's recovery guarantee or an already observed outcome.

### Native hold comparison and endpoint limit - 2026-10-25

The [completed native comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-native-recovery-hold-comparison---2026-10-25)
keeps the configured force reference and safety bounds fixed while aligning
motion and support composition with hold. The weakened hold trial stays within
the original one-second limits, while force-walk crosses the tilt limit at
0.915 s. This improves the observed short-horizon outcome, but weak hold tilt
continues rising at the endpoint and front-right support remains absent.
The posthoc pose trend is retained without changing thresholds or extrapolating
future motion. The next evidence question is settling versus delayed failure
on a longer fresh trajectory, informed by retained support/reach geometry.
No learned adaptation, safe backup, long-horizon or release claim follows.

### Twelve-second hold continuation scope - 2026-10-25

The [prospective continuation](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-twelve-second-recovery-hold-continuation---2026-10-25)
uses unchanged controller dynamics on two fresh exposed worlds. Retained exact
capsule geometry explains the observed front-right clearance but does not prove
reachability or recovery. Fourteen zero-world controls include a full two-core
synthetic clock; the failed clock-fixture attempt is retained. Physical launch
requires the clean pushed freeze and all 479 controls. Twelve-second stability,
safe backup, learning and qualification remain unproven.

### Completed twelve-second hold and next support-restoration question - 2026-10-25

The [full continuation closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-twelve-second-recovery-hold-continuation---2026-10-25)
retains two fresh native trajectories, exact original one-second prefixes,
479 launch controls and two complete readers. Weak hold fails tilt at 1.111667 s;
healthy hold stays within the original limits through 12 s. Healthy front-right
support first appears at command 128; weak front-right support remains absent.
Posthoc geometry/support diagnostics do not establish a causal rescue. Next
investigate reachable touchdown and delivered actuation before a distinct
controller successor. No held-out, safe-backup, Tier 2/Tier 3 or release claim.

### Reach constraints before coordinated support recovery - 2026-10-25

- Clemente, Villarreal, Bratta, Focchi, Barasuol, Muscolo and Semini,
  [Foothold Evaluation Criterion for Dynamic Transition Feasibility for Quadruped Robots](https://arxiv.org/abs/2203.04434v1),
  ICRA 2022, version 1, consulted 2026-10-25. Their work distinguishes kinematic
  reach from linear/angular dynamic transition feasibility and connects body
  motion with contact selection. Adopted: coordinate body and leg references
  and preserve the distinction between geometric bounds and dynamic proof.
  Their C-CROC-based optimizer and dynamic certificates are not implemented.
- Belter, Bednarek, Lin, Xin and Mistry,
  [Single-shot Foothold Selection and Constraint Evaluation for Quadruped Locomotion](https://www.research.ed.ac.uk/en/publications/single-shot-foothold-selection-and-constraint-evaluation-for-quad/),
  ICRA 2019, DOI 10.1109/ICRA.2019.8793801, consulted 2026-10-25. Adopted:
  evaluate kinematic constraints before treating a foothold as a candidate.
  Their learned terrain evaluator and collision checking are not implemented.

The [retained diagnosis and successor](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#support-reach-diagnosis-and-coordinated-lowering-component---2026-10-25)
finds positive fixed-base front-right clearance at every weak pre-failure
post-handoff observation. Eighteen controls and two complete two-core synthetic
readers pass without new physics. Native benefit remains untested.

### Prospective causal support-reach comparison - 2026-10-25

The [native comparison contract](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-paired-support-reach-native-comparison---2026-10-25)
binds four fresh twelve-second worlds, identical paired prefixes, full unchanged
baseline reproduction and original failure/actuation limits. Fourteen route
controls and runtime preflight pass without physics. The clean pushed freeze
and 511-control gate precede launch. This tests the coordinated-reference
hypothesis suggested by the retained reach bounds; it grants no recovery,
held-out, learning or release authority before actual outcomes.

### Support-reach native evidence boundary - 2026-10-25

The [paired native closure](../../sdk/discovery/support_reach_native_closure_v1.json)
tests the previously documented coupled body/contact-reference idea with four
fresh twelve-second worlds. The weakened case still crosses the tilt limit:
unchanged hold at 1.111667 s and reach hold at 1.158333 s. Neither restores
front-right support after handoff. Both healthy runs remain within the fixed
limits for twelve seconds.
The retained 0.046667 s delay does not establish recovery, dynamic feasibility,
or a benefit of either cited research method. The implementation remains a
bounded reference heuristic, not either paper's optimizer or certificate.
Next diagnose actual pre-failure reference tracking, geometry and actuator
projection; the failed outcome alone does not identify a causal remedy.

### Contact-constrained posture design lead - 2026-10-25

Primary source: Kim, Di Carlo, Katz, Bledt and Kim,
[Highly Dynamic Quadruped Locomotion via Whole-Body Impulse Control and Model Predictive Control](https://arxiv.org/abs/1909.06586v1)
(2019), Sections II and IV and the actuator configuration, consulted 2026-10-25;
[paper](https://arxiv.org/pdf/1909.06586).

The paper coordinates reaction-force planning with whole-body joint position,
velocity and torque commands, using prioritized inverse kinematics and
floating-base dynamics. This supplies a design lead for coherent posture and
contact tasks. The present controller instead retains zero joint-position
references on supporting legs while lowering its body reference. The
[retained tracking diagnosis](../../sdk/discovery/reach_tracking_diagnostic_result_v1.json)
shows orientation-dependent reach loss and unrealized height tracking, but does
not prove that the supporting-leg reference causes either failure.

Next investigate a bounded contact-constrained posture-reference component,
retaining rank, task errors and joint/actuator constraints. This is an inference
for a new component, not an implementation or reproduction of WBIC or MPC.
Mini-Cheetah has twelve actuators and torque-command hardware; this fixture has
eight sagittal actuators with bounded velocity/residual control. The paper's
small-angle MPC assumptions, hardware results and dynamic-feasibility machinery
cannot be imported as claims for this fixture.

### Bounded contact-posture implementation boundary - 2026-10-25

The [component result](../../sdk/discovery/contact_posture_component_result_v1.json)
implements the contact-nullspace and prioritized joint-reference design lead
from Kim et al., Section IV-A, equations 16-24
([paper](https://arxiv.org/pdf/1909.06586), consulted 2026-10-25).
This adaptation uses bounded linear least squares, freezes achieved task images,
and checks supporting-point displacement after nonlinear retraction. It exposes
rank loss and unreachable task residuals for the eight-actuator fixture.
It does not implement the paper's complete WBIC, MPC or dynamics-constrained
force/acceleration optimization, and imports no hardware performance claim.

Forty-six controls and two complete retained-data reconstructions pass.
Both numerical rank refusals and their corrections remain recorded; a complete
retained-input sweep now precedes the full synthetic integration.
A virtual reference satisfying contact geometry is not an actuated floating
base or a dynamic-feasibility certificate. A fresh prospective native comparison
must establish the controller's actual behavior before any recovery claim.

### Prospective contact-posture native test - 2026-10-25

The [paired native route](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#prospective-paired-contact-posture-native-comparison---2026-10-25)
tests the bounded contact-nullspace reference derived from the documented
whole-body-control design lead. Existing reach hold remains the unchanged
reference, with complete fresh baseline reproduction and identical paired
handoff states. Seventeen route controls and two-core runtime preflight pass
without physics; the clean pushed freeze and 556-control gate precede launch.
The new readers check geometry, posture/contact witnesses and actuation
limits on actual causal observations. This is an exposed-start development
comparison, not a reproduction of WBIC/MPC or a general recovery certificate.

### Contact-posture native transfer result - 2026-10-25

The [incomplete native comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#closed-incomplete-contact-posture-native-comparison---2026-10-25)
tested the bounded kinematic hierarchy inspired by Kim et al. (2019), Section IV-A,
on the exposed eight-actuator fixture. It did not implement the paper's full
floating-base dynamics/force optimization or MPC. The candidate first violated
tilt at 1.055 s versus 1.158 s for fresh reach hold, then encountered a separate
rank refusal at 10.25 s; both nominal worlds remained unopened. The closure
reconstructs all retained commands/contact samples and the isolated refusal.
This finite negative result does not disprove the paper's method. It shows
that this bounded reference integration has not transferred to recovery.
The next diagnostic must inspect the common safe interval and actual actuation,
while distinguishing kinematic witnesses from physical feasibility.

### Dynamics coupling after posture-only transfer - 2026-10-25

Rechecked [Kim et al. (2019), Section IV-B, equations 25-26](https://arxiv.org/html/1909.06586v1).
Their optimization relates task acceleration and contact forces through the
floating-base dynamics, then derives joint torque from inertia, velocity bias,
gravity and contact terms. Their kinematic reference stage alone is not the
complete controller. Our eight-actuator fixture and bounded velocity resolver
also differ from the paper's twelve-actuator platform and joint torque/PD interface.

The [safe-window diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-pre-failure-posture-and-force-diagnosis---2026-10-25)
verifies the native motor map but finds a large allocated-to-measured body-moment
gap. This supports investigating a full dynamics component; it does not prove a
causal remedy or justify copying gains. The next implementation should preserve
the actual resolver envelope and test unactuated-base equations explicitly.

### Floating-base inertia inputs and velocity coordinates - 2026-10-25

The [portable dynamics component](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-floating-base-dynamics-component---2026-10-25)
implements an inertia/bias foundation motivated by
[Kim et al. (2019), Section IV-B](https://arxiv.org/html/1909.06586v1).
It remains separate from the paper's optimization and from native recovery claims.

The [official MuJoCo joint reference](https://mujoco.readthedocs.io/en/latest/XMLreference.html#body-joint)
defines additional joint armature inertia. The retained fixture declares
0.01 kg m^2 on each hinge; the portable morphology alone does not encode it.
The component therefore requires the coefficient explicitly and verifies its
native XML binding instead of silently dropping or estimating it.

The [official native velocity implementation](https://github.com/google-deepmind/mujoco/blob/main/src/engine/engine_core_util.c)
shifts body spatial velocity from its root subtree COM to the requested object
position. Our retained body-COM velocity reconstruction applies that shift
before coordinate conversion, and all 1,188 body observations pass. The source
reference explains the convention; the retained runtime bindings and numeric
joins provide local evidence. Native mass-matrix and bias-force agreement
remain a distinct pending oracle.

### Native inertia and bias readback route - 2026-10-25

The [official free-joint description](https://mujoco.readthedocs.io/en/stable/overview.html#floating-objects)
places linear velocity in the world frame and rotational velocity in the body
frame, with acceleration in the corresponding velocity space. The new oracle
uses that distinction explicitly when transforming the native inertia matrix
and bias forces to the portable world-coordinate convention.

The [official function reference](https://mujoco.readthedocs.io/en/stable/APIreference/APIfunctions.html)
and [forward pipeline source](https://github.com/google-deepmind/mujoco/blob/main/src/engine/engine_forward.c)
identify position/velocity evaluations and dense inertia extraction. Installed
3.11.0 binding signatures confirm the model/data/destination form of mj_fullM.
The installed model header also distinguishes linear and higher-order joint
damping; this fixture requires both to be zero. These references define the
comparison route, not a successful native result.

### Native dynamics agreement and metadata authority - 2026-10-25

The [completed readback closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-native-dynamics-readback-closure---2026-10-25)
verifies the portable inertia and bias against all 132 installed MuJoCo 3.11.0
readbacks. The original reader's hardcoded 9.81 m/s^2 gravity was inconsistent
with the exact 9.8 m/s^2 fixture. A separate successor derives that expectation
from the bound XML and every state, while preserving the failed owner and
all original numerical tolerances. This clears the finite dynamics-readback
gate for a controller successor; contact accuracy and recovery remain unproved.

### Constrained configured dynamics and OSQP - 2026-10-25

[Kim et al. (2019), Section IV-B](https://arxiv.org/html/1909.06586v1)
motivates solving floating-body acceleration and reaction forces together with
unactuated-base equations. The implemented eight-actuator development controller
does not import the paper's MPC, twelve-actuator platform or torque/PD interface.
It uses the existing bounded velocity resolver and explicitly keeps contact
acceleration as a soft objective; contact maintenance is unproved.

The [OSQP solver description](https://osqp.org/docs/solver/index.html),
[Python interface](https://osqp.org/docs/interfaces/python.html),
[settings](https://osqp.org/docs/interfaces/solver_settings.html) and
[status values](https://osqp.org/docs/interfaces/status_values.html) support
the CPU quadratic-program route, sparse matrices and explicit solver settings.
Installed OSQP 1.1.3 is pinned by wheel digest. Only solved status plus independently
recomputed original-coordinate primal, dual and complementarity checks can
produce a command. No inaccurate-status result is accepted. Warm starts are
disabled and the adaptive-rho interval is fixed, avoiding timing-derived updates.

The [completed retained component](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-constrained-dynamic-controller-component---2026-10-25)
preserves an initial complementarity refusal and verifies a separate tighter
convergence successor across the entire retained population. Numerical solver
success is not evidence of maintained native contact, recovery or learning.

### Retained contact-force and integration accounting - 2026-10-25

The [MuJoCo equations of motion](https://mujoco.readthedocs.io/en/stable/computation/index.html#general-framework)
separate bias, applied forces and constraint forces. The version-pinned
[3.11.0 forward pipeline](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
dispatches the split-step route to implicitfast and forms its effective inertia
using the smooth-force velocity derivative. The
[3.11.0 derivative implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c)
omits motors at their force caps. The
[3.11.0 constraint implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_core_constraint.c)
defines lower/upper scalar hinge-limit Jacobian signs. These details motivate
independent algebraic accounting for this exact fixture; no upstream source is
vendored. The diagnostic refuses unsupported model features or constraint kinds.

The [completed retained diagnosis](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#completed-pre-failure-dynamic-response-diagnosis---2026-10-25)
verifies those equations against every selected native increment. It does not
infer future contact forces, simulate alternative actions, or grant a controller
access to retained solver measurements. Positive contact force with outward
acceleration is compatible with compliant contact and is not itself an error.

[Kim et al. (2019), Sections IV-A and IV-B](https://arxiv.org/html/1909.06586v1)
couple prioritized kinematic tasks with reaction-force optimization and explicit
floating-base relaxation. This motivates checking contact/limit feasibility
before another soft-task controller comparison. Their twelve-actuator,
torque-plus-feedback platform and MPC force references differ from this
eight-actuator bounded-velocity fixture. The measured local failure does not
invalidate their method, and their results do not establish success here.

## Contact priority and finite joint bounds - 2026-10-25

[Kim et al. (2019), Whole-Body Impulse Control](https://arxiv.org/html/1909.06586v1)
uses prioritized kinematic tasks alongside a force-constrained whole-body
optimization. [OCRA (2018)](https://www.frontiersin.org/journals/robotics-and-ai/articles/10.3389/frobt.2018.00024/full)
distinguishes weighted tasks, hard contact/dynamics constraints and hierarchical
task resolution. These motivate explicit support priority instead of merely
increasing a support-task weight. No upstream implementation was copied, and
the Mini-Cheetah torque/PD stack is not this project's eight velocity motors.

[Zanolli and Del Prete (2023), robust joint bounds](https://iris.unitn.it/retrieve/handle/11572/402854/744191/2023_IROS___Robust_joint_bounds.pdf)
distinguishes finite next-state restrictions from a robust viability kernel
under bounded disturbances. The
[contact-priority component](../../sdk/discovery/contact_priority_component_result_v1.json)
implements only declared finite predictions and bounds. Its frozen dynamics,
constant contact force and fixed saturation regimes do not meet that paper's
robust viability assumptions. The initial handoff is refused, so this component
has no physical launch, recovery, Tier 2 or Tier 3 authority.

The result directs the next implementation toward within-hold motor saturation
transitions and explicit handling of unresolved strict support tasks, followed
by a full controller-route verification. It does not justify loosening motor
limits, accepting inaccurate optimizations, or substituting retained measured
contact forces for a prospective controller input.

## Contact-first hierarchy and numerical refusal - 2026-10-25

[Escande, Mansard and Wieber (2014), Sections 1.4-1.5](https://gepettoweb.laas.fr/uploads/Publications/2014_escande_ijrr.pdf)
describe strict task priorities by preserving higher-level optimal slack when
optimizing subsequent levels. The local two-stage hierarchy applies that
principle to supporting-point acceleration, followed by body/posture tracking.
It uses independent QP solves, not their full hierarchical active-set algorithm;
no upstream implementation or performance claim is copied.

The [completed component and refusal](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#contact-first-hierarchy-and-retained-nullspace-refusal---2026-10-25)
preserves hard motor, joint and force bounds while explicitly permitting
nonzero optimal support error. It verifies a public handoff but retains many
later secondary numerical refusals. A distinct nullspace formulation preserves
the higher-level vector to floating-point precision yet regresses the initial
handoff at the fixed iteration cap. Its measured reduced Hessian condition
number motivates a prospective invertible conditioning change, not weaker
acceptance or a claim that the physical support task is solved.

The [MuJoCo 3.11.0 actuator derivative](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c)
continues to motivate explicit saturated/unsaturated motor transitions inside
the hold interval. Frozen inertia, contact Jacobians and predicted force still
limit the local model. Neither these equations nor the cited hierarchy paper
establish contact persistence, native recovery or learned adaptation here.

## Proximal QP backend and finite exact replay - 2026-10-25

[Bambade et al., ProxQP (RSS 2022)](https://www.roboticsproceedings.org/rss18/p040.pdf)
motivates testing a proximal quadratic-programming solver for this constrained
secondary task. Its robotics benchmarks do not establish performance on our
bounded velocity motors. The local successor keeps the support optimum,
secondary objective and original acceptance checks; proximal iteration is not
a new objective regularization term.

The [version 0.7.2 API](https://simple-robotics.github.io/proxsuite/md_doc_22-ProxQP__api.html)
and [pinned settings header](https://raw.githubusercontent.com/Simple-Robotics/proxsuite/v0.7.2/include/proxsuite/proxqp/settings.hpp)
motivate explicitly enabling the duality-gap check and refusing the optional
closest-feasible path. The [pinned Windows wheel](https://pypi.org/project/proxsuite/0.7.2/)
is hash-locked with cmeel; the original runtime bytes remain verified.
No upstream implementation was copied into project source and no upstream
benchmark is claimed as local evidence.

The [active-set initialization fix](https://github.com/Simple-Robotics/proxsuite/pull/476)
is a relevant upstream lead, not an established cause of our replay differences.
The [Windows AVX512 binding fix](https://github.com/Simple-Robotics/proxsuite/pull/485)
concerns a different selected backend from this host's automatic AVX2 extension.
Neither patch has been applied to the consumed local wheel.

The [completed local checkpoint](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#generic-proximal-hierarchy-and-exact-replay---2026-10-25)
retains the unsuccessful conditioning attempt and automatic-backend replay.
Selecting the wheel's generic extension then passes the unchanged finite
replay requirements: 287 controls, two identical complete readers, 102 accepted
states out of 118, and four public handoff ghosts per reader. These conditional
results justify preparing a native comparison, not claiming native recovery
or learned adaptation. Generic selection must precede automatic imports;
loading both extensions in one process is refused.

## Exact feasibility and primary active-constraint refinement - 2026-10-25

The [MOSEK linear-optimization certificate formulation](https://docs.mosek.com/latest/pythonapi/prob-def-linear.html#primal-infeasible-problems)
and [OSQP infeasibility equations](https://osqp.org/docs/solver/index.html#primal-infeasibility)
motivate an independently checkable contradiction for saved constraints. The
local checker requires exact zero coefficient sum and strictly negative bound
sum using rational arithmetic on the decoded binary64 values. A floating
solver status or small residual is not substituted for this certificate.

[SciPy's HiGHS dual-simplex interface](https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs-ds.html)
is used only to propose a certificate's constraint support. The installed
SciPy 1.17.1 documentation was checked for the actual interface and feasibility
options; the rolling web manual is not a claim that the installed version was
upgraded. The exact verifier then reconstructs and checks every multiplier
against the original saved coefficients. A failed support search cannot
establish primal feasibility.

[OSQP polishing](https://osqp.org/docs/solver/index.html#polishing)
motivates estimating active constraints and solving an additional system.
The local successor uses unregularized constrained least squares, then original
reduced/full certificates and a stricter primary feasibility guard. Its first
mandatory-refinement attempt repairs the terminal state but regresses other
states. The bounded successor therefore preserves already-certified original
solutions and refines only explicit numerical refusals.

The [completed local evidence](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#exact-secondary-contradiction-and-bounded-primary-refinement---2026-10-25)
retains exact secondary contradictions, the refinement regression, an auditor
failure and the successful 140/148-state component. No upstream implementation
was copied. These finite calculations do not establish causal native recovery,
public-controller integration, arbitrary model feasibility or learned adaptation.

## Public integration of bounded refinement - 2026-10-25

The [public recovery checkpoint](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#public-recovery-integration-and-prospective-native-successor---2026-10-25)
extends the previously cited active-constraint refinement and proximal hierarchy
through the actual public host and resolver. It preserves accepted original
commands and independently reconstructs both numerical routes, including the
recovered command and five held motor steps. Two core builds and two complete
readers agree. This advances integration evidence, not causal native recovery
or learned adaptation. No new upstream algorithm or implementation was added.

The next prospective comparison keeps physical limits and measured endpoints
unchanged. A failed authority negative control is retained and addressed in a
distinct route successor; numerical success cannot grant release authority.

## Primary proximal-solver lead after native extension - 2026-10-25

The [ProxQP 0.7.2 API](https://simple-robotics.github.io/proxsuite/md_doc_22-ProxQP__api.html)
explicitly permits symmetric positive-semidefinite Hessians. That supports
testing the existing generic backend on the primary task's unregularized
least-squares Gram matrix, whose rank deficiency rules out assuming positive
definiteness. The same API describes the separate duality-gap stopping check;
the [pinned settings header](https://raw.githubusercontent.com/Simple-Robotics/proxsuite/v0.7.2/include/proxsuite/proxqp/settings.hpp)
also exposes the infeasibility-relaxation option. Preserve the current enabled
duality-gap check and disabled closest-feasible path.

This is a prospective local solver lead. The
[native extension closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#native-refinement-extension-and-primary-refusal---2026-10-25)
verifies two additional applied commands and a later primary refusal, not a
successful primary-backend replacement. No upstream implementation was copied
or package upgraded. Local original-coordinate certificates, finite retained
regressions and exact replay must decide whether any successor is usable.

## Local semidefinite primary result and refinement selection - 2026-10-25

The [ProxQP 0.7.2 API](https://simple-robotics.github.io/proxsuite/md_doc_22-ProxQP__api.html)
supports the semidefinite least-squares primary tested in the
[retained component checkpoint](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#semidefinite-primary-solver-and-strict-seed-preservation---2026-10-25).
The implementation constructs the exact Gram matrix, adds no objective
regularization, retains the existing duality-gap and refusal settings, and
checks the original reduced and full certificates. No package was upgraded
and no upstream implementation was copied.

Local evidence, rather than an upstream performance claim, determines the next
selection rule: the primary seed is already strictly feasible, while mandatory
refinement can cross another bound. Preserve an accepted seed satisfying both
unchanged strict feasibility checks; refine only when needed. This recovers
three retained cases and preserves 171 accepted results. Public integration,
causal native recovery and learned adaptation remain separate evidence gates.

## Scaled QP correction for strict primary feasibility - 2026-10-25

Weber, Sager and Gleixner's
[Solving Quadratic Programs to High Precision using Scaled Iterative Refinement](https://arxiv.org/abs/1803.07178)
uses scaled auxiliary QPs to improve a numerical solution. Its high-precision
analysis relies on rational computations around a floating-point QP solver.
This motivates a bounded local correction experiment; it does not prove that
a float64 implementation reaches arbitrary precision.

The [local retained checkpoint](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#scaled-primary-correction-retained-checkpoint---2026-10-25)
uses the affine variable change z = scale * (x - origin), recomputes the
original reduced/full primal-dual certificates, and retains the unchanged
strict bound guard. It tries at most three declared powers of two, preserves
all previously accepted routes, and adds no objective regularization.
Two retained refusals recover and 212 accepted outputs remain exact. No
upstream implementation was copied or runtime upgraded. Public integration,
causal continuation, robustness and learned adaptation remain unproved.

## Scaled correction public and native-route verification - 2026-10-25

The [public integration](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#scaled-primary-public-integration---2026-10-25)
now verifies the bounded affine correction through both core builds and the
public resolver. Its reader rebuilds correction problems and original duals
without a QP solve or producer correction helper. The earlier objective,
constraints and strict guard remain unchanged. The prospective native route
also verifies the correction against the retained native prepared state.
No upstream code or package change was added. These checks advance integration;
causal native continuation and adaptation benefit still require fresh evidence.

## Active solver applicability and preserved negative evidence - 2026-10-25

The [active-backend gate closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#active-backend-gate-closure-and-native-successor---2026-10-25)
retains a new automatic-backend exact-equality failure and joins the earlier
repeatability diagnosis. It does not attribute the new failure to a particular
instruction set or infer its magnitude from a truncated log. Whole-module
comparisons preserve 51 historical controls in the 53-control active generic
suite, whose fresh run passes. No package upgrade, upstream algorithm change,
controller change or acceptance relaxation was made. Causal recovery and
learned adaptation remain separate prospective evidence requirements.

## Native held-model mismatch and contact consistency - 2026-10-25

The [latest native closure](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#scaled-primary-native-tilt-negative-and-joint-domain-closure---2026-10-25)
now supplies a physical counterexample despite independently certified model
solutions: earlier tilt, followed by joint-limit violation and pre-solver
refusal. Future work must diagnose the actual prediction mismatch.

[Righetti and Schaal's contact-force control summary](https://www.ihmc.us/dwc2012files/Righetti.pdf)
relates force optimization to contact-consistent desired motion and actuation
redundancy. It motivates checking the realizability of the selected force and
motion together; it does not validate our frozen-contact, held-input model.

[Zanolli and Del Prete's robust joint-bound work](https://andreadelprete.github.io/publication/zanolli-2023/)
assumes fully actuated dynamics, bounded additive input disturbances and fixed
state/input bounds. Those assumptions are not established for this floating
base with changing contacts. The local inference is to measure and separate
prediction-error mechanisms before adopting a new bound or braking constraint.
A finite observed maximum does not establish a robust disturbance set. No
upstream code, controller change or widened acceptance was introduced here.

## Implicit-step force accounting and contact realization - 2026-10-25

The [retained held-dynamics diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#held-dynamics-contact-wrench-accounting---2026-10-25)
uses the pinned [MuJoCo 3.11 computation reference](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#numerical-integration)
and versioned source to interpret prepared force snapshots and velocity updates.
The [integration implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
uses the modified inertia for implicitfast. The
[actuator derivative implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c)
omits the velocity derivative when a direct servo is force-clamped, while the
[constraint implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_core_constraint.c)
fixes scalar hinge-limit signs. The retained rigid model has zero passive
damping and no standalone free body; no unsupported derivative term is assumed.

The local reader reconstructs these balances without constructing native
models or stepping a solver. Contact-wrench mismatch is the largest RMS
contribution to joint prediction error across the declared finite population.
This motivates coupling planned force to contact realization, consistent with
the contact-consistent control research above. It does not establish a causal
fix, robust disturbance set, portable contact law or learned adaptation.
No upstream source was copied and no runtime or controller was changed.

## Configured causal soft-contact prediction - 2026-10-25

The [new component measurement](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#causal-single-step-contact-prediction---2026-10-25)
implements the [MuJoCo dual contact model](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#dual-problem):
a strictly convex quadratic objective in contact force, constrained by circular
Coulomb cones. An independent cold-start projected optimizer supplies a
primal/dual cone and complementary-slackness certificate. It uses no measured
force or post-step state as an input.

The pinned [constraint implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_core_constraint.c)
specifies impedance regularization, contact reference acceleration and scalar
limit signs. The [constant setup](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_setconst.c)
defines reference-pose inverse weights, while the
[forward integration implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c)
separates contact optimization from the implicitfast motor update. The local
implementation is independently written; no upstream code or package upgrade
was introduced.

Finite one-step agreement supports continuing to contact geometry and
held-command prediction. Reinitializing every prediction from an observed
state does not establish a multi-step rollout, controller benefit, universal
contact equivalence or learned adaptation. The original physical tilt and
joint-domain failures remain the current causal controller evidence.

## Configured contact geometry and full causal holds - 2026-10-25

The [full held-command measurement](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#causal-full-held-command-prediction---2026-10-25)
extends the configured contact solver with independently written geometry and
pose integration. The pinned MuJoCo 3.11
[primitive collision implementation](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_collision_primitive.c)
defines plane/capsule endpoint contacts and the plane/box corner population and
midpoint positions. The
[collision driver](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_collision_driver.c)
distinguishes generated zero-distance geometry from active force constraints.

The [spatial utilities](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_util_spatial.c)
and [position integration](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_support.c)
specify input-quaternion normalization, right multiplication by a body-local
angular increment, and translation/hinge integration using updated velocity.
A fixed orthonormal tangent basis is checked for covariance under the configured
isotropic circular friction cone. No upstream code was copied and no dependency
was upgraded.

All 59 independent five-step forecasts converge from their command-boundary
states without intermediate observations. Finite contact identity and physical
violation classifications match the retained trajectory, including its tilt
and joint-limit failures. This supports candidate-command evaluation next;
it establishes neither a beneficial controller nor long-horizon stability,
cross-engine equivalence, learned adaptation or real-time performance.

## Predictive sampling and bounded command selection - 2026-10-25

Howell et al., [Predictive Sampling: Real-time Behaviour Synthesis with MuJoCo,
v2](https://arxiv.org/html/2212.00541v2), describes evaluating the nominal and
bounded perturbed action plans from a common starting state, then retaining the
best objective. Its implementation uses C++ and parallel rollouts; its reported
timings are not performance evidence for this SDK. The paper also discusses
short-horizon limitations and combining planning with learned approximations.

The [configured local selector](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#bounded-predictive-command-selection-and-runtime-limit---2026-10-25)
uses this nominal-preserving candidate-evaluation pattern, with coordinate
endpoints and Gaussian proposals over one held command. It adds the existing
public correction/slew limits, per-actuator target caps and hard forecast
eligibility checks. Its quadratic pose, velocity and effort ranking reuses
existing local task gains/weights; it is not a replication of the paper's
quadruped objective, spline horizon or performance result. No upstream code,
package installation, native world or training was introduced.

Both full readers retain all 2,006 candidate outcomes and separate wall timings.
The approximately 1.43-s mean command-selection cost exceeds this SDK's
0.008333-s period. This makes profiling and acceleration necessary before
real-time adoption. Predicted objective improvements are not observed recovery,
learning labels, global optimality or Tier 2/Tier 3 qualification.

## Profile-guided compiled numerical backend - 2026-10-25

The [Python 3.11 profiler documentation](https://docs.python.org/3.11/library/profile.html)
distinguishes execution attribution from benchmarking because instrumentation
adds overhead. The retained diagnosis therefore keeps raw cProfile data separate
from unprofiled, alternating-order reference/compiled timing measurements.
Complete profiled results are checked against the existing retained selector.

The [Rust compiler options](https://doc.rust-lang.org/rustc/codegen-options/index.html)
and [FFI guidance](https://doc.rust-lang.org/nomicon/ffi.html) informed a fixed-size
C-compatible boundary with owned buffers, explicit lengths, return codes and
exact executable binding. The local library independently implements the
existing rigid-body and contact-optimization formulas; it adds no native world,
upstream source copy, Python dependency upgrade or change to acceptance rules.

The [full finite comparison](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#compiled-predictive-numerical-kernels---2026-10-25)
preserves every candidate decision and iteration count across 2,006 forecasts,
with differences near floating-point roundoff. Mean selection costs fall by
measured ratios of 7.67 and 8.09 in the two readers. The remaining 188-219 ms
means are still above the 8.33-ms period. Further acceleration must be guided
by profiling of the remaining path, not by treating this gain as real-time,
native-recovery or learned-adaptation qualification.

## Predictive implementation boundary follow-up - 2026-10-25

The [prepared-model comparison](../../sdk/discovery/prepared_predictive_model_result_v1.json)
adds implementation evidence for the current bounded predictive controller:
canonical observations and explicit model parameters preserve all finite candidate
decisions across two independent readers. Adapter XML parsing is separated from
runtime prediction. This is local implementation evidence, not a new published
research result or a claim that absence of simulator calls establishes portability.
The public resolver's engine-specific provenance refusal is verified on both core
builds. A truthful new provider identity, resolved-command history and native
recovery evidence remain necessary before this can support learned adaptation.

## Predictive controller public-route evidence - 2026-10-25

The [bounded public-route result](../../sdk/discovery/predictive_public_result_v1.json)
extends the prepared-model implementation into actual public resolution and
applied-command history. Nominal hierarchical predictions and selected causal
forecasts retain distinct meanings. Two core builds agree bitwise; complete
reference comparisons preserve decisions within existing numerical tolerances.
One optimizer iteration-count difference is retained explicitly.

This is local integration evidence using old observations, not a new research
result or evidence of physical recovery under selected commands. Full host cost
also exceeds forecast-only cost substantially. The next physical comparison must
budget and retain that whole path before these choices can support learned
adaptation or any recovery claim.

## Predictive native planning limit - 2026-10-25

The [fresh native comparison](../../sdk/discovery/predictive_native_result_v1.json)
adds local physical evidence to the predictive implementation lineage. Two
readers reconstruct 54 applied selected forecasts and the complete observed
native trajectory. Selected five-step forecasts closely match the new native
steps, but all 34 candidates at command 114 violate the rear-left hip speed
guard. The candidate world is censored at 0.95 s with the original guard intact.

The next research question is earlier action-sequence planning and sufficient
lead time for support/braking. This is an inference from the finite local
failure, not evidence that a longer horizon will work, a new published research
result, or permission to convert predicted states into training observations.
The original full-horizon physical criteria and frozen-reader discipline remain.

## Earlier sequence planning and bounded predictive sampling - 2026-10-25

[Predictive Sampling, version 2](https://arxiv.org/html/2212.00541v2),
sections 2 and 3.3-3.4, describes repeated sampling around a nominal control
sequence, low-dimensional spline parameters and reuse of previous plans.
It also identifies limited planning foresight and local minima as concerns.
The [MJPC overview](https://github.com/google-deepmind/mujoco_mpc/blob/main/docs/OVERVIEW.md)
formulates the objective over a state/action trajectory.

The local [sequence experiment](../../sdk/discovery/predictive_sequence_result_v1.json)
uses an independent implementation of four linear control points, projected
correction bounds and deterministic repeated sampling. It copies no upstream
code. Two early exposed states admit predicted sequences to the common endpoint;
four later states do not within the declared search. This motivates earlier
public sequence planning, not a claim that horizon length alone caused the
difference. Recorded-action calibration, candidate forecasts and actual native
recovery retain separate evidentiary meanings. Warm starts and limited
replanning work are next implementation questions; the current combined audit
timings do not qualify production latency.

## Sequence planning and the nominal-proposal dependency - 2026-10-25

The [public sequence route](../../sdk/discovery/predictive_sequence_public_result_v2.json)
implements receding-horizon warm starts and bounded predictive sampling using
the previously recorded primary research. Its weak-state replay stops in the
nominal force solver before sequence search can run.

The [seed diagnosis](../../sdk/discovery/sequence_seed_diagnostic_result_v3.json)
reconstructs the same refusal, then accepts a shifted prior sequence for all
66 intervals using a projected actual-history seed. This finite model result
motivates separating proposal availability from sequence admission in a new
public provider. It does not establish equivalence between the different
force-allocation and forecast checks, or native recovery. Original physical
criteria and the native-evidence requirement remain unchanged.

## Actual-history proposal in the public sequence route - 2026-10-26

The [v3 public closure](../../sdk/discovery/predictive_sequence_public_result_v3.json)
implements the finite proposal-availability change motivated by the prior
seed diagnosis and the previously cited predictive-control research.
It retains each bound nominal allocation refusal and uses a projected actual
correction history as the alternative proposal. Admission still requires the
original full-horizon guards and exact first-command public resolution.

Both retained weak routes complete their declared horizon, including
scheduled replanning and return to successful nominal allocation. This
demonstrates public composition and memory continuation; it does not prove
force-allocation/forecast equivalence or physical recovery. Fresh native
observations under selected actions remain the next empirical test.

## Native test of receding sequence selection - 2026-10-26

The [prospective native route](../../sdk/discovery/predictive_sequence_native_component_result_v3.json)
carries the previously cited predictive-control approach into a fresh-world
comparison. It retains complete forecasts, exact public-command transfer and
the original physical criteria. Each selected first interval will be compared
with newly generated native observations; later planned intervals remain
forecasts. The original Python predictor provides independent full-sequence
reconstruction using the established numerical tolerances. No new physical
or learned-adaptation result exists at this component checkpoint.

## Native sequence search boundary - 2026-10-26

The [native v3 closure](../../sdk/discovery/predictive_sequence_native_result_v3.json)
records a terminal finite search failure despite an available nominal proposal.
The best of 103 sequences passes 65 of 66 required intervals before a predicted
rear-left hip position-margin violation. Original Python reconstructs the
best sequence, and independent readers verify all candidate guards and costs.
This does not show that every admissible control sequence is infeasible.

[Predictive Sampling, version 2](https://arxiv.org/html/2212.00541v2),
sections 2 and 5.1, motivates reuse of prior plans and incremental improvement
under changing observations; its discussion also identifies local minima.
The local next-step inference is to test search coverage and warm-plan
representation at the exact retained refusal state while preserving the
horizon and guards. The paper does not establish that this successor will
recover this morphology or justify changing an observed result. Native
evidence remains necessary before the planner can supply qualified training
data, as distinct from the paper's general expert-policy use case.

## Finite refinement of the native sequence refusal - 2026-10-26

The [retained-state refinement](../../sdk/discovery/sequence_local_search_result_v1.json)
tests the previous search-coverage inference. A bounded four-scale search
finds complete admissible forecasts at the exact native state where the
consumed search found none. Individual control-point perturbations refine
the existing spline representation; the horizon, projection and guards stay
unchanged. All candidates and both independent reconstructions are retained.

This applies the existing predictive-control practice of improving a nominal
plan, recorded in [Predictive Sampling](https://arxiv.org/html/2212.00541v2),
without copying upstream implementation. The local experiment changes both
candidate structure and search effort, so it does not attribute the result
to either factor alone. Public integration and new native observations must
precede any recovery or expert-policy training claim.

## Bounded refinement reaches the public action path - 2026-10-26

The [public refinement closure](../../sdk/discovery/predictive_sequence_public_result_v4.json)
integrates the published finite local search after explicit original-search
refusal. Independent readers verify both core builds, unchanged accepted
commands, exact selected first-action resolution and actual-history binding.
All original and refinement candidates remain available.

The retained native observations precede this integration. The command-82
protocol fixture also uses a separately recorded observation, so neither
establishes the physical effect of applying the refined command. Fresh native
continuation remains the next test; no learning or recovery benefit is claimed.

## Constraint handling after the native refinement boundary - 2026-10-26

The [native v4 closure](../../sdk/discovery/predictive_sequence_native_result_v4.json)
extends the exact preceding physical prefix by five transferred commands, then
retains a 65/66-interval refusal. Four refinement rounds reduce the task cost
while leaving a predicted hip-margin and tilt violation. This diagnoses a
finite search boundary; it does not establish global infeasibility or recovery.

The [pymoo feasibility-first documentation](https://pymoo.org/constraints/feas_first.html)
describes preferring feasible solutions and comparing infeasible solutions by
constraint violation. Read on 2026-10-26. This is a method reference, without
adding that package or copying its implementation.

The local proposal is to preserve eligible-first and admissible-prefix priority,
then compare explicitly normalized violations before task cost for equally long
rejected prefixes. This prefix-preserving ordering is an adaptation proposed
here, not a result established by the cited documentation. Declare normalization
and numerical-refusal handling prospectively, keep the original horizon and
acceptance predicates, and test the exposed refusal plus prior successful
refinements with the same candidate budget. No physical or learning benefit is
inferred from the method reference.

## Constraint ordering result and adaptive search scale - 2026-10-26

The [constraint-ranking experiment](../../sdk/discovery/sequence_constraint_repair_result_v1.json)
preserves four prior positive refinements and reduces violation across its new
search rounds, but the terminal forecast still passes only 65/66 intervals.
Thus feasibility-first ordering alone does not resolve this exposed refusal
under the declared budget. The last three winners continue one coordinate
direction while the exploration scale is reduced unconditionally.

The official [pymoo Pattern Search documentation](https://pymoo.org/algorithms/soo/pattern.html)
describes contraction after unsuccessful moves and directional pattern moves.
The [Ansys Hooke-Jeeves description](https://ansyshelp.ansys.com/public/Views/Secured/ModelCenter/v251/en/ModelCenter_User_Guide/ModelCenter_UG/Features/OptimizationTool/Algorithms/Hooke-Jeeves.html)
likewise describes coordinate exploration with step reduction when no better
design is found. Both were read on 2026-10-26; they supply method context,
without importing a package or copying implementation.

The local next-step inference is to hold the scale after an improving rejected
round, shrink it after a stalled round, and retain the prior schedule once a
feasible plan is available. Declare this bounded adaptation separately, keep
the four-round budget and guard predicates, and recheck the exposed successes.
It is not a canonical Hooke-Jeeves implementation or a convergence guarantee.

## Adaptive scale result and structural diagnosis - 2026-10-26

The [adaptive-scale experiment](../../sdk/discovery/sequence_adaptive_scale_result_v1.json)
tests the bounded local inference from the preceding pattern-search references:
hold the exploration scale after feasibility improvement, contract after a stall,
and preserve the inherited schedule once feasible. All four command-86 rounds
improve and keep scale 0.4. The final normalized violation falls below the
fixed-scale result, while every candidate remains inadmissible at 65/66 intervals.
Both independent readers preserve all prior successful round winners.

This is a negative finite result under the declared budget, not a convergence
test or an infeasibility certificate. Inspect the existing forecast evidence for
projection and torque saturation, support contacts and the held future baseline
before choosing further search changes. That examination must separate observed
arithmetic and local limits from hypotheses about recovery and model accuracy;
it supplies no alternative-action native observations.

## Retained saturation and contact participation hypothesis - 2026-10-26

The [retained authority diagnostic](../../sdk/discovery/sequence_authority_result_v1.json)
reconstructs motor torque exactly across eight overlapping forecasts. Every
retained step has saturated rear-left hip braking with positive joint velocity.
Seven forecasts have no front-foot contact; the eighth has contact for 10/330
steps. These finite predictor observations motivate earlier contact engagement,
without establishing a unique cause of native failure.

[Kim et al., Contact-Implicit Model Predictive Control](https://arxiv.org/html/2312.08961v2),
sections 5.1.3, 5.1.4 and 7.2.3, reports that general regulating costs can leave a
leg unused in walking. An air-time term encourages participation, while foot
slip/clearance terms shape contact-related motion. Read on 2026-10-26. The local
inference is to test a stance-contact objective or contact-directed proposals;
their walking thresholds and weights are not adopted as recovery criteria.

[Zhang et al., Whole-Body Model-Predictive Control of Legged Robots with MuJoCo](https://arxiv.org/html/2503.04613v2),
section IV-B, includes the low-level joint-space PD controller inside the
dynamics and optimizes joint-angle references. Read on 2026-10-26. Our
velocity-motor correction interface differs: keep the causal actuator mapping
and held future-baseline approximation explicit when evaluating this direction.
Neither paper establishes transfer or qualification for this SDK.

## Configured stance-clearance implementation - 2026-10-26

The [contact-priority component](../../sdk/discovery/contact_sequence_result_v1.json)
tests the earlier contact-participation hypothesis using mean squared positive
distal-capsule clearance after unchanged feasibility checks. It introduces no
borrowed walking weight or threshold. Independent scalar geometry and original
Python forecast reconstruction pass over four exposed native states.

This is a geometric proxy, not a load-bearing support criterion. The closure
reports positive predicted normal forces separately and retains the original
decisions, all new candidates and the command-86 stress result. New public
history and native continuation remain necessary before a recovery claim.

## 2026-10-26 retained process handles for stage cleanup

The [prelaunch failure and diagnostic](../SDK_PRODUCT_AND_ADAPTATION_ROADMAP_HISTORY_2026-11-01.md#contact-native-prelaunch-failure-and-retained-handle-cleanup---2026-10-26)
motivate a versioned execution-infrastructure correction, with no physics or
learning claim. Microsoft documents that process handles remain valid until
closed, including after the represented process exits; PID validity has a
shorter lifetime. [Process Handles and Identifiers](https://learn.microsoft.com/en-us/windows/win32/procthread/process-handles-and-identifiers).

Membership must be checked against the owned job, rather than any job.
The API accepts a process handle and a specific job handle for this purpose.
[IsProcessInJob](https://learn.microsoft.com/en-us/windows/win32/api/jobapi/nf-jobapi-isprocessinjob).

Termination initiation is not completion evidence. The documented process
completion witness is a wait on its process handle.
[TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess).

Inference and verified scope: a stale job-list PID can be reopened as an
unrelated running process before the old algorithm captures its identity.
The synthetic fixture reproduces the resulting false refusal. This does not
establish that mechanism as the original incident's cause. The new helper
holds verified member handles through cleanup, preserves the timeout failure,
and retains membership and wait observations. Its 42-control diagnostic is
finite infrastructure evidence; native integration remains a separate gate.

## Righting coordination and fixed-pose geometry - 2026-11-13

[Xuan and Li, Coordinated appendages accumulate more energy to self-right on the ground](https://arxiv.org/abs/2008.08981v2)
models a winged robot's discontinuous contacts and actuation. Phase changes the
balance between energy added by appendages and lost in collisions, affecting
self-righting. Read on 2026-11-13. This motivates examining momentum and phase
coordination after our two-pose timed and feedback motions failed. It does not
transfer the winged robot's dynamics or outcomes to this quadruped.

[Lee, Hwangbo and Hutter, Robust Recovery Controller for a Quadrupedal Robot using Deep Reinforcement Learning](https://arxiv.org/abs/1901.07517)
uses three simulated learned behaviors and a selector on the 12-DOF ANYmal.
Read on 2026-11-13. Separate righting/standing behaviors and their coordination
are relevant architecture input; the published robot and training evidence do
not qualify this eight-joint SDK or replace its held-out learning contract.

The [local geometry diagnostic](../../sdk/discovery/creature_righting_geometry_result_v1.json)
retains 22,945 poses, all sixteen feedback-cohort morphologies and all sampled
height tables outside Git. Every one of 128 body/direction groups contains a
five-degree interval with positive centre-of-mass rise for every sampled pose
held fixed. Their first intervals begin 10-35 degrees from inverted; retained
native boundary rotations peak at 11.4-14.4 degrees per body. The scalar checks
verify the box/capsule support calculation, not a realizable trajectory.

Local inference: test non-complementary wind-up, drive and catch poses with
independent limb timing and measured momentum/work accounting. Free vertical
placement at the lowest collision point and fixed-pose interval comparisons
omit inter-pose work, dynamic contacts and collision loss. They neither bound
a real trajectory's energy barrier nor prove the cause of the native failures
or righting impossibility. No new worlds, training or recovery claim is made.

## Coupled contact response - 2026-11-14

[MuJoCo computation](https://mujoco.readthedocs.io/en/stable/computation/index.html)
describes whole-system inertia, velocity-dependent bias, actuation and contact
forces in one constrained dynamics problem. Its soft-contact formulation and
implicit integration differ from a rigid inelastic impulse projection. Read
on 2026-11-14. This motivates including torso and limb contacts together after
the retained native force diagnosis found opposing torso moments.

The [portable response screen](../../sdk/discovery/coupled_contact_response_result_v1.json)
uses a floating-body mass matrix, velocity bias and a unilateral friction
pyramid. It passes the prospective per-body mean rotation-error screen on saved
states, while retaining 66 worsened samples and substantial joint-velocity
error. The single-interval model holds the supplied contact manifold and omits
native softness, future contact generation and implicit actuator derivatives.
Inference: it warrants testing alternative-action ordering, not assuming that
ordering, rollout accuracy, recovery benefit or native solver equivalence.

## M1 recovery, gait diversity and adaptation hypotheses - 2026-12-20

These sources motivate development comparisons. The SHA-256 digests below
identify the versioned PDFs. The license entries follow each linked arXiv
record. This review imports no paper text, figures, implementations,
weights, datasets or assets. Any such reuse requires a separate review.
Existing entries on hierarchical recovery and predictive sampling still
apply. Keep every new method subject to the research-use rules above.

- [Reverse Curriculum Generation for Reinforcement Learning](https://arxiv.org/abs/1707.05300v3), Florensa et al.
  ([1707.05300v3 PDF](https://arxiv.org/pdf/1707.05300v3), [arXiv distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/)).
  SHA-256 `a2fdd75141791f415204f6086ac7095c90d0c1ff090c0e8a3670a7e2e409fb64`.
  Start selection can move outward as a skill improves. First measure whether a stand can finish from partial tilt. A useful handoff still needs native arrival without a pose reset.

- [Walk These Ways](https://arxiv.org/abs/2212.03238v1), Margolis and Agrawal
  ([2212.03238v1 PDF](https://arxiv.org/pdf/2212.03238v1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
  SHA-256 `bd8bff5a3b27611bd9170964c1d14fa8ff0e227eb9faec2054cc1991ede4c149`.
  Different gaits expose different strengths. Compare bounded timing and clearance changes with coefficient-only correction under the same simulator budget.

- [Quality Diversity for Multi-task Optimization](https://arxiv.org/abs/2003.04407v2), Mouret and Maguire
  ([2003.04407v2 PDF](https://arxiv.org/pdf/2003.04407v2), [arXiv distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/)).
  SHA-256 `80a06fa05066fb6e7b1f71f6d2d7fe8c8d936fef491006392ab4b337b47b3f3a`.
  Solutions for related tasks can inform proposals. Use measured support bins and remeasure a neighbor’s proposal on the receiving body before crediting it.

- [PolySim](https://arxiv.org/abs/2510.01708v3), Lei et al.
  ([2510.01708v3 PDF](https://arxiv.org/pdf/2510.01708v3), [arXiv distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/)).
  SHA-256 `f56b0b3f3741cd8e5178651d0fe6979b11305cab426b64f31dd4b6a5e1606be3`.
  A simulator can favor behavior that does not transfer. Use an early matched shortlist across native engines and retain the first divergence in each.

- [Rapid Motor Adaptation for Legged Robots](https://arxiv.org/abs/2107.04034v1), Kumar et al.
  ([2107.04034v1 PDF](https://arxiv.org/pdf/2107.04034v1), [arXiv distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/)).
  SHA-256 `d8660da881851756287efab24d85f5c629ba97878f70297eb429a8e8a9a57846`.
  Separate base control from adaptation. Compare a teacher with a causal estimator and a shuffled history control while keeping impairment labels outside deployment.

- [LocoFormer](https://arxiv.org/abs/2509.23745v1), Liu, Pathak and Agarwal
  ([2509.23745v1 PDF](https://arxiv.org/pdf/2509.23745v1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
  SHA-256 `248ba53b1feb2ede28fa1b50deee0c75d4e8e76e548097a2d37e042f418b07ca`.
  Long histories motivate a bounded memory test with frozen weights. Isolate bodies, test resets and rollback, and measure any benefit against memory off.

## Contact repeatability and compiler compatibility - 2026-12-20

The [Warp 1.16.0 deterministic execution guide](https://github.com/NVIDIA/warp/blob/v1.16.0/docs/user_guide/execution_and_performance/deterministic_execution.rst)
describes the scope of deterministic reductions and graph capture restrictions.
The [MuJoCo Warp discussion on determinism](https://github.com/google-deepmind/mujoco_warp/issues/562)
reports a sensor compilation error with the same three package versions.
Treat this as a hypothesis for a local compile-only experiment. It does
not establish the cause of any recorded difference. The installed
[warp-lang 1.16.0](https://pypi.org/project/warp-lang/1.16.0/) and
[mujoco-warp 3.11.0](https://pypi.org/project/mujoco-warp/3.11.0/)
metadata identify Apache-2.0 and include package notices. Keep any bundled
component terms separate. No vendor code, issue text or artifacts are
copied into the repository. The [compiler plan](../../sdk/discovery/creature_warp_compile_v1.json)
pins the local inputs. No compilation result implies trajectory identity.

## Compiler process verification - 2026-12-20

After the [interrupted probe](../../sdk/discovery/creature_warp_compile_result_v1.json),
the [successor](../../sdk/discovery/creature_warp_compile_v2.json) requires
a live wrapper-to-leaf witness before any sensor import. The owner checks
membership in its specific job with
[IsProcessInJob](https://learn.microsoft.com/en-us/windows/win32/api/jobapi/nf-jobapi-isprocessinjob).
It reads parent identifiers for job members from the
[process snapshot](https://learn.microsoft.com/en-us/windows/win32/api/tlhelp32/nf-tlhelp32-createtoolhelp32snapshot)
using the [Windows entry layout](https://learn.microsoft.com/en-us/windows/win32/api/tlhelp32/ns-tlhelp32-processentry32w).
Hold the process handles during the check and verify creation identities
against the live job. A parent identifier alone cannot authorize a launch.
These are local orchestration checks. No external example code or binaries
are incorporated.

## Godot command precision - 2026-12-20

The [Godot 4.7 packed byte API](https://docs.godotengine.org/en/4.7/classes/class_packedbytearray.html#class-packedbytearray-method-decode-double)
describes conversion between stored bytes and a double. The
[numeric input experiment](../../sdk/discovery/creature_host_numbers_v1.json)
uses a reserved finite representation on an isolated development path.
Require explicit length, byte order, type, finite value and signed-zero
round trips. Passing these checks would establish an input property
only. Preserve the decimal comparison and every previous mismatch.
No external implementation or asset was imported.

## Runtime identity and contact reporting - 2026-12-20

The [Godot version fields](https://docs.godotengine.org/en/4.7/classes/class_engine.html#class-engine-method-get-version-info)
and the [release revision](https://github.com/godotengine/godot/commit/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88)
separate release identity from display punctuation. The first ingestion
owner rejected a display string after both children finished. Its successor
checks the observed banner and structured fields in addition to binary
hashes. It retains the same numerical comparison.

The [RigidBody3D contact monitor](https://docs.godotengine.org/en/4.7/classes/class_rigidbody3d.html#class-rigidbody3d-method-get-colliding-bodies)
updates its collision list before the physics step. A later response trial
must identify the sample boundary separately for each engine and leave
unmeasured loads unknown. These are documentation references. No outside
source code or data was incorporated.

## Command response boundaries - 2026-12-20

Use the [Godot packed binary64 reader](https://docs.godotengine.org/en/4.7/classes/class_packedbytearray.html#class-packedbytearray-method-decode-double)
only after verifying packet identity. Keep the [original input rejection](../../sdk/discovery/creature_host_numbers_result_v1.json)
and the [separate successful check](../../sdk/discovery/creature_host_numbers_result_v2.json).
[MuJoCo's split-step sequence](https://mujoco.readthedocs.io/en/stable/programming/simulation.html)
places prepared contacts and the completed solve on different sides of
command submission. Capture that distinction. The [comparison](../../sdk/discovery/creature_command_route_v1.json)
keeps the native clocks and measurement limits of the Rapier and Jolt paths.
Report an unobserved motor load explicitly, even if the configured command
matches. These references inform the instrumentation. No external assets
or training inputs enter the comparison.

## Sampling and feedback observations - 2026-12-20

Algorithm 4 in [MuJoCo MPC](https://arxiv.org/abs/2212.00541)
motivates the [control point trial](../../sdk/discovery/creature_control_points_v1.json).
Here the comparison isolates one update of the sampling center.
Both arms start with the same paired programs and use independent
fresh trajectories. This is an offline experiment. No upstream
implementation, models or controller weights enter the build.

Keep [split steps](https://mujoco.readthedocs.io/en/stable/programming/simulation.html)
and [contact force](https://mujoco.readthedocs.io/en/stable/APIreference/APIfunctions.html#mj-contactforce)
aligned with the solve that produced each reaction. On the other
hosts, retain the distinction between [Rapier rigid body observations](https://rapier.rs/docs/user_guides/rust/rigid_bodies/),
[Godot body contact callbacks](https://docs.godotengine.org/en/4.7/classes/class_physicsdirectbodystate3d.html)
and [hinge settings](https://docs.godotengine.org/en/4.7/classes/class_hingejoint3d.html).
A configured ceiling cannot establish delivered effort.
The [feedback comparison](../../sdk/discovery/creature_feedback_v1.json)
binds each adapter and preserves unknown fields explicitly.

## 2026-12-20 - Locate the first changed command

When attributing a loss to a switch time, compare the trajectory
before the switch and repeat the unchanged control. In the
[pulse comparison](../../sdk/discovery/creature_pulse_clock_result_v1.json)
all 48 contrasts had already separated by the time the two schedules
could differ. The [force measurement](../../sdk/discovery/creature_hip_demand_result_v1.json)
also distinguishes a changed target from additional delivered torque.
Preserve both signs and both controls in the single-joint trial.

In the [feedback reconstruction](../../sdk/discovery/creature_feedback_result_v1.json)
the first invalid host checks used a stale speed even though motor
authority had a valid current limit. Verify each command against the
same tick's measured envelope and keep a missing request separate
from a locomotion miss. Require native delivery before evaluating a
policy. See [the next comparison](../../sdk/discovery/creature_comparison_component_v9.json)
for the individual gates and their evidence limits.

## Matched timing and host measurements

The [onset comparison](../../sdk/discovery/creature_drive_onset_result_v1.json)
shows why a fixed clock and an action-relative clock answer different
questions. The two clocks agree on the interval definition. Only the
old clock gave seven gains. Compare each newly changed target on both
clocks and check sign, support and torque separately.

The [rear knee measurement](../../sdk/discovery/creature_ground_diagonal_result_v1.json)
uses a measured contact line and projected body mass. The displacement
decreased on four starts that still failed. Treat it as a possible
mechanism and require new paired success independently.

[Host feedback](../../sdk/discovery/creature_feedback_result_v2.json)
also distinguishes a complete trace from admissible commands. Keep the
authored impulse ceiling at full precision, check solver conversion and
verify the exact packet read by the consumer. A later readable file
alone cannot identify what an earlier process read.

The [first interruption after standing](../../sdk/discovery/creature_loaded_dwell_exit_result_v1.json)
followed positive load at the departing foot in eight starts.
Distinguish contact presence from load and both from the duration of
the final uninterrupted stand. The earlier contact result is
insufficient to choose a corrective torque.

The [memory check](../../sdk/discovery/creature_context_continuity_result_v1.json)
substituted histories before a fresh reply. Keep an independent
episode record when testing sequences, fallback and reset. A correct
reply to the altered request cannot establish that the caller supplied
the intended history.

## Release, transfer and continuity checks

In the [drive release reconstruction](../../sdk/discovery/creature_drive_support_exit_result_v1.json)
holding either joint could preserve geometric overlap. In the
[walking transfer reconstruction](../../sdk/discovery/creature_knee_contact_geometry_result_v1.json)
overlap already preceded the loss. In both cases measure actual
contact reaction before attributing a change to sustained support.

[Controller-time warnings](../../sdk/discovery/creature_loaded_hold_warning_result_v1.json)
can be scored at first issuance without granting the controller
access to future signals. Keep true dwell as the independent target
and retain controls that become ready without standing. In a separate
[restart trial](../../sdk/discovery/creature_context_restart_result_v1.json)
a trusted record and the saved episode agreed after both rolled back.
Test that mismatch in time separately from corruption or loss of data.

The [ordered moment comparison](../../sdk/discovery/creature_capture_reader_result_v1.json)
preserved all captured words on six recorded batches. A verifier
speedup still needs native timing including acquisition, retention,
cleanup and independent replay.

## Directed rotation, foot arrival and exact dwell

The [release traces](../../sdk/discovery/creature_drive_release_exit_result_v1.json)
separate unloading at catch from an earlier loss of directed rotation
with both assigned feet still supporting weight. An earlier cue alone
does not identify the cause. In [walking transfer](../../sdk/discovery/creature_rear_unload_result_v1.json)
a rear foot remained close enough to touch in three of four observed
losses of load. Retain measured impulses in the new approach comparison.

The [standing histories](../../sdk/discovery/creature_loaded_reach_warning_result_v1.json)
show why sampling all conditions at command boundaries can overstate
dwell. Eighteen first readiness times stayed early. Compare a bounded
summary of intervening solves with the complete clock before allowing
any use in a controller. The [copy timing study](../../sdk/discovery/creature_delivery_deadline_result_v1.json)
also found a gap between checking a deadline and acting. Keep the
clock for each exchange separate from the total run duration.

The [native timing comparison](../../sdk/discovery/creature_reaction_timing_native_result_v1.json)
found inconsistent costs across orders and unequal words even on
same-code repeats. Preserve both repeat controls and the first unequal
solver inputs and outputs when testing future changes.

## Delivery, native precision and attribution

The [unprepared approach](../../sdk/discovery/creature_seek_contact_order_result_v1.json)
and [rear transfer](../../sdk/discovery/creature_rear_cue_delivery_result_v1.json)
both produced different solver histories before the scheduled
intervention. A commanded change on one history cannot establish
its effect on another history. The CPU comparisons retain all native
samples, including warm starts, contact rows and solver diagnostics.
Use the [MuJoCo 3.11.0 data definitions](https://mujoco.readthedocs.io/en/3.11.0/APIreference/APItypes.html)
and [solver source](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_solver.c)
to distinguish solve inputs from completed acceleration and constraint
work. Preserve the exact numeric precision of each engine.

The [Godot hinge interface](https://docs.godotengine.org/en/4.7/classes/class_hingejoint3d.html)
and [Jolt hinge implementation](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/joints/jolt_hinge_joint_3d.cpp#L366-L409)
describe motor targets and limits. The [instrument review](../../sdk/discovery/creature_jolt_measurement_result_v1.json)
found a separate build with a motor reading. Require per-step evidence
of sign, units, capture sequence and consumption before testing its
eligibility. A reading belongs only to the engine that emitted it.
These references guide measurement. The comparisons use existing
pinned runtimes and import no upstream source or data.

## 2026-12-21 - Test the order of contact, command and failure

On [two prepared release comparisons](../../sdk/discovery/creature_prepared_turn_handoff_result_v1.json)
contact and constraint histories already differed before the intended
action. A matching nominal launch and a later difference in motor words
are insufficient for attribution. The next CPU comparison checks a
second identical reference, both signs and both release clocks. Keep
terminal standing and delivery as separate decisions.

Across [the two Jolt builds](../../sdk/discovery/creature_jolt_command_order_result_v1.json),
identifiers differed at the start. Measured motion later separated on
five of eight paired histories. The supplied binary32 targets and motor
parameters matched throughout. The independent effort measure belongs
to the instrumented build alone. The [one-frame forecast](../../sdk/discovery/creature_jolt_knee_forecast_result_v1.json)
could warn too late for the slew limit. The [longer forecast](../../sdk/discovery/creature_jolt_advance_warning_result_v1.json)
also flagged protected histories. Neither demonstrates prevention.
These checks use retained development streams and introduce no new
external implementation, data or license dependency.

## 2026-12-21 - Separate commanded motion, delivered motion and load

The [delivery reconstruction](../../sdk/discovery/creature_seek_duration_delivery_result_v1.json)
found matching numerical targets after the two approach commands had
already diverged. The [stopping calculation](../../sdk/discovery/creature_seek_stopping_envelope_result_v1.json)
uses the sum of future rate-limited speeds to test whether room remains
to brake. Both a direct inversion and a sum of the individual terms are
retained. Ideal angular travel cannot establish the measured dwell.

The [walking reconstruction](../../sdk/discovery/creature_foot_center_motion_result_v1.json)
counts each shared site once per interval, regardless of its number of
contact points. The [prepared contact study](../../sdk/discovery/creature_prepared_gap_result_v1.json)
separates missing foot contacts from missing ground reaction. Preserve
the [opposing angular impulses](../../sdk/discovery/creature_gather_contact_result_v1.json)
when interpreting motor work or retained contact. All three use prior
development streams. No external controller, data or licensing change.

The [fifteenth component](../../sdk/discovery/creature_comparison_component_v15.json)
uses [matched CPU and Warp starts](../../sdk/discovery/creature_cpu_warp_arrival_result_v1.json)
to identify the same two exposed bodies for a support sweep. A single
height veto differed even though the final decisions agreed. Preserve
the vetoes and count agreement again on any new trials. This overlap
cannot establish general agreement between engines.

## 2026-12-21 - Check the compiler identities before ranking

The [sixteenth comparison](../../sdk/discovery/creature_comparison_component_v16.json)
uses the existing public compiler, two exposed descriptors and the
original six-factor grid. The [identity reconstruction](../../sdk/discovery/creature_support_binding_result_v1.json)
compares the archived documents with a fresh zero-world compilation and
an independent projection of the six scales on each body. Sorting raw
JSON alone failed for one body. Retain that refusal. The public
[canonical representation](../../sdk/core/src/canonical.rs) uses fourteen
significant digits and includes the algorithm in each digest. Check the
descriptor and shape independently. A well-formed tag from the wrong
body must still fail.

The [support calculation](../../sdk/discovery/creature_compressed_support_geometry_result_v1.json)
uses prescribed poses and sampled segments for the two-sided gather and
withdrawal. A possible extension can increase clearance while requiring
more gravitational potential energy. Test the complete comparison under
the original speed, slew and joint guards. This calculation establishes
no dynamical or continuous clearance result.

## 2026-12-22 - Intervene before the late force limit

The [seventeenth comparison](../../sdk/discovery/creature_comparison_component_v17.json)
uses local measurements at ac50fff2. Keep a distinction between available
motion, observed motion and the cases that met every terminal requirement.

- **Approach.** [Earlier acquisition](../../sdk/discovery/creature_stopping_dwell_accounting_result_v1.json)
  left the torso loaded. The [prepared comparison](../../sdk/discovery/creature_acquired_posture_bridge_result_v1.json)
  shows why the same joint coordinates alone do not identify a useful
  state. Test a shorter bent placement with the previous controller.
- **Unloading.** The [push](../../sdk/discovery/creature_support_impulse_contrast_result_v1.json)
  lost directed progress before losing support. The
  [hinge calculation](../../sdk/discovery/creature_roll_hinge_envelope_result_v1.json)
  places a gap in the sampled pure roll moments. Keep the single-contact
  and normal-force assumptions explicit. Compare an opposite-side or
  end stroke before the original push.
- **Walking.** The [first tilt](../../sdk/discovery/creature_support_axis_result_v1.json)
  favored different axes on the two bodies. The [force interval](../../sdk/discovery/creature_motor_headroom_result_v1.json)
  uses a fixed rate and both allowed command extremes while ignoring
  slew. Late corrections leave little room on the left rear hip under
  those assumptions. Test all hip and knee patterns from the start
  under the actual resolver. Maintain the original screens.
- **Transfer.** [Buffer restoration](../../sdk/discovery/creature_receiver_compensation_result_v1.json)
  addresses writes before integration. It leaves a later cancellation
  window. No engine stepped in that diagnostic.

## 2026-12-22 - Account for the velocity update and test earlier changes

The [eighteenth comparison](../../sdk/discovery/creature_comparison_component_v18.json)
separates three questions raised by results at a1a8929f.

- **Preparation.** [Distal contact forces](../../sdk/discovery/creature_fold_support_return_result_v1.json)
  distinguished the two original outward misses at solves 720 and 721.
  Repeat the contrast without changing the brake. Reaching that state
  without preparation is a further question.
- **Numerical work.** The [first energy account](../../sdk/discovery/creature_rocking_power_result_v1.json)
  left 0.396 to 0.409 J unexplained on the eight primary cases.
  The [second reading](../../sdk/discovery/creature_rocking_implicit_result_v1.json)
  included the unclamped velocity servo derivative. Each absolute residual
  fell below 0.005 J and met the original bound. This is a discrete
  update on CPU MuJoCo. The term cannot be treated as a supply of
  mechanical energy or carried to another engine without measurement.
- **Walking.** The [recorded contact clocks](../../sdk/discovery/creature_contact_clock_opportunity_result_v1.json)
  waited beyond the first tilt veto. The [opening replay](../../sdk/discovery/creature_gait_amplitude_delivery_result_v1.json)
  separated both held amplitudes at decision zero and both restorations
  at decision 73. Only new physical histories can test the consequences.

For the numerical interpretation, consult MuJoCo 3.11.0
[numerical integration](https://mujoco.readthedocs.io/en/3.11.0/computation/index.html#numerical-integration),
[velocity update](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_forward.c#L1430-L1503)
and [velocity derivatives and force clipping](https://github.com/google-deepmind/mujoco/blob/3.11.0/src/engine/engine_derivative.c#L1878-L1966).
We used the [Apache 2.0 source](https://github.com/google-deepmind/mujoco/blob/3.11.0/LICENSE)
to check timing, derivative and clipping conventions. No engine code
was imported. The local readings bind the compiled runtime, original
motion and balance checks.

### 2026-12-22. Placement timing, ground impulse and longer walking repeats

The [nineteenth comparison](../../sdk/discovery/creature_comparison_component_v19.json)
records new local evidence only. The two independent readers use
retained model, state and contact data for the
[external impulse comparison](../../sdk/discovery/creature_pitch_impulse_result_v1.json).
They account for pitch about the moving mass center and distinguish
torso support from the foot contributions. The
[entry clock](../../sdk/discovery/creature_gait_fall_time_result_v1.json)
uses exposed histories. Neither calculation supplies a physical
recovery. The [walking comparison](../../sdk/discovery/creature_opening_amplitude_result_v1.json)
contains new physical development starts. Its four short leads are the
complete input to the [duration test](../../sdk/discovery/creature_amplitude_repeat_design_v1.json).

### 2026-12-22. Signed batches and receiver exits

The [twentieth comparison](../../sdk/discovery/creature_comparison_component_v20.json)
retains the rejected two-slot pilot as a reader regression. The earlier
four-slot reader must reject that input. The new pair reader must rebuild
the same deliveries and final metrics under the original physical identity.
Neither operation replaces a fresh pilot.

The [early warning study](../../sdk/discovery/creature_early_warning_result_v2.json)
reconstructs observed velocity from the recorded spatial quantities and
compares the generalized inputs separately. The
[load study](../../sdk/discovery/creature_torso_load_result_v1.json)
integrates measured moment changes forward and independently sums the
remaining inverse-inertia projections backward. Both are calculations
on existing histories. Neither changes the original outcomes.

The [exit study](../../sdk/discovery/creature_receiver_exit_result_v1.json)
uses separate contained callers and a sentinel before integration.
The [schedule accounting](../../sdk/discovery/creature_gate_latency_result_v1.json)
uses both event boundaries and pairwise intersections on the same
eight retained schedules. No new external data or release evidence.

### 2026-12-22. Signed walking, initial support and full recording

The [twenty-first comparison](../../sdk/discovery/creature_comparison_component_v21.json)
keeps the [four fresh roles](../../sdk/discovery/creature_amplitude_repeat_result_v2.json)
separate from the older rejected pilot. All four openings added both impaired pairs in all three panels, with a tracking cost on the shared starts.
The [pose screen](../../sdk/discovery/creature_inverted_placement_result_v2.json)
uses two geometry descriptions. The [load reconstruction](../../sdk/discovery/creature_braced_readback_result_v2.json)
checks force and energy accounting before a fresh CPU trial. Neither
static geometry nor prior motion establishes recovery from a new pose.

The [archive audit](../../sdk/discovery/creature_full_batch_reassembly_result_v1.json)
and [paired layout](../../sdk/discovery/creature_paired_controller_result_v1.json)
test exact reconstruction and estimate stream sizes. They give no
timing result. The [actuator comparison](../../sdk/discovery/creature_signed_host_budgets_result_v2.json)
uses the published host mappings and historical compiler outputs.
The [target check](../../sdk/discovery/creature_host_target_words_result_v1.json)
projects the recorded canonical velocities using ideal host mappings.
The [two-image replay](../../sdk/discovery/creature_host_mapping_replay_result_v1.json)
uses the original signed pilot inputs. All three checks leave host
physics and delivered motor effort open. No new external
sources, private populations or execution rights were used.

### 2026-12-22. Prepared support, recording cost and signed transfer

The [twenty-second comparison](../../sdk/discovery/creature_comparison_component_v22.json)
links the [32 main CPU starts](../../sdk/discovery/creature_braced_pitch_result_v1.json)
to the [full turn history check](../../sdk/discovery/creature_braced_turn_windows_result_v3.json).
Two readers recovered elevation from the recorded quaternions. Keep
the input refusals and separate prepared loading from entry and recovery.
The [recording trial](../../sdk/discovery/creature_pair_clock_result_v1.json)
keeps speed and per-start agreement separate. Four slots saved 15.38% and 13.64% including verification. All 96 signed comparisons agreed on eligibility. None matched exactly, including the 32 same-width comparisons.

The [gate readback](../../sdk/discovery/creature_gate_lifetime_result_v1.json)
uses the recorded test intervals and job lifetimes. The
[tracking windows](../../sdk/discovery/creature_signed_tracking_windows_result_v1.json)
and [first differences](../../sdk/discovery/creature_amplitude_first_change_result_v2.json)
reuse exposed Warp histories. A common verdict can survive differences
in the first solved states. The [signed trial](../../sdk/discovery/creature_signed_feedback_design_v1.json)
carries all four openings forward. Retain the earlier motor projection
sources, licensing limits and distinction between Jolt images.
These comparisons add no outside data, training authority or release claim.

### 2027-01-02. The rear stand held at every pitch we tried

**Did tilting the start break the stand?**

No. In the [scored panel](../../sdk/discovery/creature_rear_start_result_v2.json)
unchanged program 1131 stood in all 48 starts at 77, 80
and 83 degrees of pitch. The rule asked for all 48, so
the nearby finding holds. It also stood in all 16 starts
at 70 degrees, so the test found no edge.

Program 1131 is the unchanged standing controller. A
stand means upright and nearly still on all four feet,
with the torso high enough and clear of the floor for the last 300
solves, and no joint past its limit at any time. Each run
lasts 7,200 solves, or twelve seconds.

| Starting pitch | Stands of 1131 | First 300 solve hold ended at solve | Final hold lasted, in solves |
| --- | ---: | ---: | ---: |
| 70 degrees | 16 of 16 | 1,678 | 5,822 |
| 77 degrees | 16 of 16 | 1,642 | 5,858 |
| 80 degrees | 16 of 16 | 1,804 to 1,812 | 5,688 to 5,696 |
| 83 degrees | 16 of 16 | 2,512 to 2,518 | 4,982 to 4,988 |

Once a start of 1131 had held for 300 solves it never
lost the stand. No joint crossed a limit in those 64
starts.

**Where an edge could be**

On either side. For a start to count, the controller must
change its motors for the landing by command 47. That switch came at command 41
from 83 degrees, 43 from 80, 45 from 77 and 46 from 70.
The shallowest start had one command to spare. The start
at 83 degrees settled last instead. Its final hold began
about 3.7 seconds in, against 2.2 to 2.5 seconds at the
other three angles. This test tried nothing steeper than
83 degrees or shallower than 70.

**How much the copies add**

Little. All starts used one seed and the four turns are
dependent at every angle. All sixteen copies at 77
degrees gave the same timings and so did all sixteen at
70. At 80 and 83 degrees they differed by at most eight
solves. The copies show that the run repeats. The plan
judged eight prepared placements, which are four angles
on two mirrored sides of one body.

**What the other programs did**

| Scored program | 70 degrees | 77, 80 and 83 degrees |
| --- | ---: | ---: |
| Hip change 3001 | 8 of 8 | 24 of 24 |
| Hip change 3002 | 8 of 8 | 24 of 24 |
| Brake, 141, 135 and 222 | 0 of 16 | 0 of 48 |

Both hip changes stood wherever 1131 stood. The plan
draws no gain from them. The brake keeps its motors
still. All 48 joint vetoes in the scored starts belong
to the brake, 141 and 222. Program 135 kept its joints
inside their limits and never stood.

**What counted**

The pilot ran 64 ungraded starts. All eight of its brake
starts hit the intended hip and all 32 landing switches
came in time. Two scored groups of 96 then used that
same pilot and revision. Each role passed 1,053 controls
in 41 suites. An independent reconstruction agreed on
all 256 starts over 368,640 commands and 1,843,200
solves. No capture was invalid and no start was left out.

This covers one nominal body in prepared starts on one
engine. It does not show recovery from a fall or a push,
standing on another body or a step away from the stand.
Small changes of roll also remain untested.

### 2027-01-02. Tilting the rear start a few degrees

**Why this comes before walking away from a stand**

Unchanged 1131 stood in all sixteen rear starts of the
[first comparison](../../sdk/discovery/creature_front_response_result_v2.json)
and all sixteen of the [repeat](../../sdk/discovery/creature_front_response_result_v4.json).
Every one of those starts used the same pitch of 80
degrees. It never stood from the other placements. A
stand that needs one exact angle is a poor base for a
first step. The [new plan](../../sdk/discovery/creature_rear_start_design_v2.json)
tilts the start and asks whether it still stands.

**What changes**

Only the starting pitch. The body, the 90 degree roll to
either side, the rear hip tuck, the zero velocity and the
5 mm gap under the lowest solid stay fixed. So do the
controller and every standing rule.

| Starting pitch | Scored starts of 1131 | What it decides |
| --- | ---: | --- |
| 80 degrees | 16 | The original controls. All must stand |
| 77 and 83 degrees | 32 | The nearby starts. All must stand |
| 70 degrees | 16 | Looks for an edge. Always reported |

Each angle runs on both sides. Every group with 1131
keeps the neighbors it had last time because a change of
neighbors on Warp can change a path. The brake, programs
141, 135 and 222 and the two hip variants fill the other
128 scored starts and stay descriptive.

**How it counts**

One miss in the 48 starts at 77, 80 and 83 degrees
defeats the nearby finding. A late switch, a joint
violation or a lost stand is a miss with its cause kept.
A damaged or missing record is an invalid capture and
not a miss. A result at 70 degrees cannot repair or
defeat the nearby finding.

Sixty-four ungraded pilot starts run first. Every one
needs a complete and consistent record. The two original
sides must also land on the intended hip and switch in
time, which shows that the test itself works. If they do
not, every scored start stays closed. A late switch at a
new pitch is a result, so the pilot records it with its
reason and the scored starts still open.

The [first version of this plan](../../sdk/discovery/creature_rear_start_design_v1.json)
asked all eight placements to switch in time. One late
switch at 70 degrees would have closed the whole test
without an answer. We replaced that rule before
publication and before any world opened. The scored rule
did not change. Both versions are kept.

**What was checked before any new start**

At 80 degrees the new placement code gives the same
stored starting values as the earlier code. At the other
angles the same upper leg is lowest and the next solid
clears it by at least 20 mm. Both extended readers
rebuilt the 80 starts that the repeat kept from the two
original rear placements without changing a published
record. The 136 focused checks passed. Each schedule then
passed 1,053 controls in 41 suites. A separate reading checked all
three schedules. None of this opened a world.

This covers one nominal body in prepared starts. It
cannot show recovery from a fall or a push or a return
to walking.

### 2027-01-02. A second test of the pause at the projected tilt warning

**The pause repeated through twelve seconds**

The [second comparison](../../sdk/discovery/creature_jolt_lean_result_v3.json)
used fresh starts on the same cases as the [first](../../sdk/discovery/creature_jolt_lean_result_v2.json).
At the negative offset on body 2, both programs
changed the motors on the warning command. Opening 7
received the cue at 224 and stride 187 at 217. The
wave stopped for 48 commands and rose over 64 while
the original clock continued.

| Response | Met the rule at 520 commands | At 1,440 | Other pairs preserved |
| --- | ---: | ---: | ---: |
| Pause and gradual return | 8 of 8 | 8 of 8 | 24 of 24 |
| With the extra knee action | 8 of 8 | 4 of 8 | 24 of 24 |

| Twelve-second travel on the target | Unchanged | Pause and return | With the knee action |
| --- | ---: | ---: | ---: |
| Opening 7 | -0.246 m | +1.128 m | +0.536 m with a tilt failure |
| Stride 187 | -0.164 m | +1.905 m | +1.912 m |

The short test missed a repeatable failure. All four
opening 7 targets with the extra knee action crossed
the tilt limit at boundary 1,214 despite positive
net travel. Unchanged opening 7 crossed at 284 and
unchanged stride 187 at 277. Twelve other starts
first crossed the rear left hip limit on body 4 at
876. Preserving a comparison also preserves its
existing failures.

**What matched**

The eight targets cover two situations at the same
offset. Each program ran twice on each of two builds.
All 64 pair summaries matched the earlier study.
A separate check of the two reader outputs found the
same metrics and stride outcomes on all 96 starts.
The 48 measured motor summaries also matched after
excluding the trace digest. All 48 digests differed.
They include replies bound to each attempt. These
checks cannot establish identical raw trajectories.

The four targeted pauses on the instrumented build
were eligible. The four on stock Jolt had positive
travel and no observed veto. Their overall grades
remain unknown because stock lacks effort readings.
Both builds use Jolt. Keep the copies separate.

The 24 ungraded starts agreed under serial and
four-part checks. The independent reader retained
all 96 long starts, including 36 eligible, 36 unknown
and 24 misses. Together the two groups covered
145,440 commands and 581,760 motor readings.

The [declared repeat](../../sdk/discovery/creature_jolt_lean_design_v3.json)
supports the combined response on these exposed cases.
Test nearby signed offsets with the response held
fixed and the originals as controls. This result
grants no transfer or release authority.

### 2027-01-01. Repeating the Jolt pause through twelve seconds

**The question left by the first comparison**

On the negative offset of body 2, the [pause](../../sdk/discovery/creature_jolt_lean_result_v2.json)
kept both opening 7 and stride 187 moving forward for
twelve seconds. All eight target pairs met the rule.
Adding a signed knee correction also passed the
520-command screen, then lost all four opening 7
starts at boundary 1,214. A shorter trial would have
missed the difference.

The [new design](../../sdk/discovery/creature_jolt_lean_design_v3.json)
tests the pause at the same starts. It keeps the
projected tilt warning, continuous clock, 48 commands
at zero amplitude on the lateral wave and 64 commands
of gradual return. Compare with uninterrupted motion
and the same pause with the signed knee action. Both
responses must still change the motor on the warning
for credit. The knee action must also separate from
the simple pause on the knees during those first 48
commands.

**What would count as a repeat**

Keep both copies of each program on both builds. The
two builds are views of one engine. For the simple
pause require the following in each of the eight
target pairs.

- Match the control before the cue and on its current
  observation. The original must reach a tilt veto
  after the warning by step 300.
- Require positive net forward travel measured both
  from the start and from step 240, at 520 and 1,440
  commands. Keep the first veto with all ties.
- Require eligibility on instrumented Jolt. Accept
  stock as a guard only when effort is the sole unknown
  and no veto appears.

Keep all 24 other pairs unchanged for each response.
The rear left hip crossing on body 4 remains a loss.
The knee response cannot substitute for a missed
pause. Even a full repeat would concern only these
starts and the complete intervention. The warning,
duration and return have yet to be tested separately.

**Before the comparison**

Reopen both prior owners and independent decisions.
Recount the 64 scored comparisons from the recorded
outcomes. Check the earlier 40-history regression
receipt and the eleven unchanged source files. Keep
that regression separate from any new motion.

All 75 focused checks passed. Each new schedule
passed 1,014 controls in 56 suites and 99 stock or
107 instrumented checks per input. The [new pilot](../../sdk/discovery/creature_jolt_lean_v3.json)
requires 24 complete ungraded starts and identical
serial and four-part readings. Use its independently
approved receipt to open 96 full starts on one revision.
Keep all 145,440 controller intervals across both roles.

### 2027-01-01. Fresh standing under the revised recording budget

**Did the rear stands repeat?**

Yes. In the [fresh panel](../../sdk/discovery/creature_front_response_result_v4.json),
unchanged program 1131 stood on both rear rolls in all
four turns with both copies. This repeated the count
in the [earlier panel](../../sdk/discovery/creature_front_response_result_v2.json).
The comparison used the original seed, placements and
four-slot order. Turns in this design are dependent.

| Scored program | Rear roll 7 | Rear roll 8 | Other three placements |
| --- | ---: | ---: | ---: |
| Unchanged 1131, two copies | 8/8 | 8/8 | 0/24 |
| Hip change 3001 | 4/4 | 4/4 | 0/12 |
| Hip change 3002 | 4/4 | 4/4 | 0/12 |
| Brake, 141, 135 and 222 | 0/16 | 0/16 | 0/48 |

On the sixteen unchanged rear starts, the first sample
meeting every standing condition occurred at solves
1,416 to 1,421. The first uninterrupted run of 300
samples ended at solves 1,804 to 1,812. The terminal
run lasted 5,688 to 5,696 solves. Twelve of sixteen
terminal durations matched the earlier slot. The
count repeated even where the timing differed.

**Can the hip changes explain earlier settlement?**

Neither direction won a stand. Program 3001 first
completed its hold at solve 1,710 and 3002 at 1,952
or 1,953. Both adjustments reached the rear motors at
command 229. In all 32 comparisons with unchanged rear
starts the first numerical motor difference came at
commands 52 to 58. Even the two unchanged copies first
differed at commands 52 or 53. The design cannot
attribute the timing differences to either adjustment.

**What counted**

Each role passed 991 controls in 40 suites. The new
40-start pilot covered both directions. Both groups
of 80 used that same pilot and revision. Independent
reconstruction agreed across all three roles over
288,000 commands and 1,440,000 solves. The pilot and
the [interrupted attempt](../../sdk/discovery/creature_front_response_failure_v3.json)
contributed no grades. Among the 160 scored starts,
64 drew joint vetoes and 24 lacked the required
response. Every start remained in the accounting.

Test nearby exposed placements before linking a stand
to walking. Neither recovery after a disturbance nor
transfer to a new body follows from these results.

### 2027-01-01. Reopening the standing repeat under a longer wall limit

**Why the earlier runs cannot answer the question**

Both unchanged copies of program 1131 stood in all
four turns on each rear roll in the [original comparison](../../sdk/discovery/creature_front_response_result_v2.json).
The [attempt to repeat that observation](../../sdk/discovery/creature_front_response_failure_v3.json)
reached the one-hour limit during the second scored
group. It left four starts incomplete and 28 unopened.
All 160 grades remain withheld. The acquisition failure
says nothing about whether the standing result repeats.

**What changes**

The [new plan](../../sdk/discovery/creature_front_response_design_v4.json)
allows three hours per worker or reader and four hours
per independent reconstruction. These are whole-stage
limits. A change to either required limit or a missing
value prevents launch. Keep the complete motor, state,
reaction and timing records. Each simulation still
covers 1,440 commands and 7,200 solves in twelve seconds.

In an initial local check two tests used a sample
recording without the new time limits. Correct the
sample and check rejection of each omission. All 74
focused checks then passed. A separate reading of the
[early ungraded pilot](../../sdk/discovery/creature_front_response_failure_v1.json)
recovered its corrected clock over 57,600 commands
and 288,000 solves. Each fresh schedule passed 991
controls across 40 suites. Independent review checked
all three schedules without opening any world.

**How the new starts count**

Require all 40 ungraded pilot starts and independent
coverage before the two groups of 80. Use the same
pilot and revision throughout. The seed, four-slot
order and neighboring programs stay fixed. A change
of neighbors on Warp could change a history.

| Scored starts | Count | Question |
| --- | ---: | --- |
| Unchanged 1131 on each rear roll | 8 per roll | Do both copies stand in every turn? |
| Unchanged 1131 on the other three placements | 24 | Which other placements stand? |
| Both front hip changes | 40 | Does either direction win under the original paired rule? |
| Brake and programs 141, 135 and 222 | 80 | Does any earlier control earn a stand? |

Preserve height, alignment, angular speed, joint limits,
four-foot contact and torso clearance over the final
300 solves. A joint violation anywhere in the recording
still vetoes a start. Require eligible motion on every
credited active start. A single miss on either rear
roll defeats the repeat. Report both copies, first
holds, lost holds and terminal runs separately. These
dependent starts concern exposed placements only.
They cannot establish recovery after a push or a
return to walking.

### 2027-01-01. Accounting for speed over the last two Rapier cycles

**Why the early advantage levels off**

In the [second timing comparison](../../sdk/discovery/creature_wave_ramp_result_v3.json)
the immediate rise gained 15.93 cm over waiting by
twelve seconds. After eighteen seconds the gain was
16.21 cm. The [cycle analysis](../../sdk/discovery/creature_wave_speed_result_v1.json)
asks how much of the remaining shortfall comes from
travel in reverse.

Reopen the two three-second cycles beginning at command
1,440 and 1,800 on all 24 recorded walks. Integrate
the forward velocity of the center of mass at 120 Hz.
Keep torso displacement separate. For each interval
compare its velocity with the 0.20 m/s request.
Preserve the two copies of each signed start. The
copies are dependent.

**Mean velocity over sixteen cycles per program**

| Opening or restoration | Recorded | Set negative samples to zero | Give them 0.20 m/s |
| --- | ---: | ---: | ---: |
| Opening 7 | 0.11989 m/s | 0.12088 m/s | 0.13400 m/s |
| Immediate rise | 0.12084 m/s | 0.12177 m/s | 0.13323 m/s |
| Wait 32 commands | 0.12036 m/s | 0.12153 m/s | 0.13528 m/s |

No single cycle reached the request under either
substitution. The arithmetic keeps every other velocity
fixed. A physical intervention could change those
other intervals too.

**Distance lost with the immediate rise**

The average three-second cycle fell 23.75 cm short
of the requested 60 cm. Moving forward below the
request, including any stationary intervals, cost
20.59 cm. The reverse intervals cost another 3.72 cm
including 0.28 cm of actual backward travel. Faster
intervals recovered 0.56 cm.

| Quarter | Mean speed | Mean distance short | Reverse samples across 16 cycles |
| --- | ---: | ---: | ---: |
| First | 0.1520 m/s | 3.60 cm | 0 |
| Second | 0.1140 m/s | 6.45 cm | 6 |
| Third | 0.1536 m/s | 3.48 cm | 0 |
| Fourth | 0.0638 m/s | 10.21 cm | 324 |

The last quarter lost the most distance in all 48
cycles across the three programs. Even the second
quarter, with few reversals, fell well short. In the
next physical comparison keep the first 1,440 commands
and test a continuing stride change against the same
immediate rise. Preserve the terminal vetoes, measured
effort and complete cycles.

Two readings agreed on 17,280 commands and 17,304
states after 258 constructed checks. They opened no
world and changed no grade. These observations concern
the two exposed bodies and the original signed starts.

### 2027-01-01. Foot support after the projected Jolt warning

**A pause kept both programs moving**

At the negative lateral offset on body 2 the unchanged
opening 7 exceeded the tilt limit at boundary 284.
Stride 187 reached it at 277. The [projected warning](../../sdk/discovery/creature_jolt_support_result_v1.json)
came sixty commands earlier in each case. In the
[fresh Jolt comparison](../../sdk/discovery/creature_jolt_lean_result_v2.json)
the controller set the standard wave amplitude to zero
for 48 commands, raised it over 64 and returned to the
original program on its continuing clock.

| Response on body 2 | Met the travel and motion rule at 520 | At 1,440 | Other pairs unchanged |
| --- | ---: | ---: | ---: |
| Pause and rise | 8 of 8 | 8 of 8 | 24 of 24 |
| Same response plus knee correction | 8 of 8 | 4 of 8 | 24 of 24 |

The extra request reached knees on the warning command.
All four opening 7 starts with that correction then
failed on tilt at boundary 1,214, just over ten seconds
in. They had already passed the short window. Stride
187 retained forward travel on all four knee trials.

**Net forward travel after twelve seconds**

| Program | Unchanged | Pause and rise | With the knee correction |
| --- | ---: | ---: | ---: |
| Opening 7 | -0.246 m | +1.128 m | +0.536 m with a tilt failure |
| Stride 187 | -0.164 m | +1.905 m | +1.912 m |

These distances matched across both copies and both
builds for each program on the target offset. The two
builds differed in raw motion on all 48 paired histories.
Treat them as two views of Jolt. Only the instrumented
build measured effort. The four stock successes for
the pause lack that reading and retain an unknown
overall grade. The four measured starts were eligible.

**The first half second after the cue**

On opening 7 the rear right foot first reported contact
four observations after the cue, down from 29. It had
contact in 57 of 60 observations, up from 32. Tilt at
the end of the window fell from 0.609 to 0.080 rad.
On stride 187 that foot stayed in contact for all 60,
up from 33. All four feet reported contact together
in 30 observations, up from zero. End tilt fell from
0.609 to 0.001 rad. The records establish timing and
contact. They cannot measure how much load each foot
carried or isolate the cause of recovery.

**What remains open**

The 24 ungraded starts passed the delivery check and
matched serial and partitioned readings. The 96 new
long starts produced 36 eligible histories, 36 with
unknown effort and 24 misses. Twelve missed first on
tilt. The other twelve repeated the rear left hip
crossing on body 4 at boundary 876. All remain in the
record. The two groups together covered 145,440
commands and 581,760 measured motor readings.

Repeat the [declared comparison](../../sdk/discovery/creature_jolt_lean_design_v2.json)
on fresh starts. Keep the extra knee variant as a
check on late failures. Only a repeat can justify
isolating the trigger, pause or rise. This observation
grants no broader transfer or release claim.

### 2027-01-01. Testing a brief return toward neutral on Jolt

**Change support before the early loss**

Changing gait after the [original tilt warning](../../sdk/discovery/creature_jolt_lean_result_v1.json)
delayed the first loss by at most eight commands.
The [earlier projection](../../sdk/discovery/creature_jolt_support_result_v1.json)
gave sixty commands of notice on all eight affected
controls. None of the other 24 controls triggered it.
That gives the feet time to move before the tilt veto.
Changing the opening would also disturb the starts
that have no early problem.

The [new comparison](../../sdk/discovery/creature_jolt_lean_design_v2.json)
keeps both programs, both lateral offsets and both Jolt
builds. Check the current tilt and its change over the
last twelve commands. Add twice that change to the
current tilt. On commands 182 through 299, require
tilt above 0.05 rad and projected tilt above 0.20 rad
on three consecutive observations. Act on the third.
Keep the clock running. Never trigger twice.

| Response | First 48 commands after the warning, including the cue | Next 64 commands |
| --- | --- | --- |
| Keep | Continue the same program | Keep going |
| Plant | Set the standard lateral wave amplitude to zero | Raise amplitude smoothly to one |
| Brace | Use the same zero wave and request opposite knee corrections | Remove the extra request and use the same rise |

Stride 187 accepts only unit amplitude. Both changes
therefore use the standard wave during the intervention.
For the rise use three times the squared fraction minus
twice the cubed fraction, with fractions from 1/64 to one.
Restore the original program at its current tick.
The knee requests are +0.25 rad/s on the left and
-0.25 on the right. Keep the normal hip proposals,
the absolute bound of 0.25 and the change limit of
0.02 rad/s per command. Verify numerical changes in the
delivered velocities, including a knee difference between
the two responses during the initial 48 commands.

**Check delivery separately from motion**

The first offline replay reached its 1,800 second
limit. It opened no world and gave no decision.
A fresh identity used the same staged source and
program under a 7,200 second ceiling. The complete
check covered the 32 unchanged recordings and eight
short prefixes. In 48,480 recorded command intervals
the two readers agreed on every original history.
On each of the eight affected histories both changes
reached the command path and the knee change separated
on the intended joints. These are calculations using
earlier observations. Only new motion can show what
follows a changed command.

Both new schedules passed 1,009 checks across 56
suites. Each stock input passed 99 adapter controls
and each measured input passed 107. The 24 ungraded
starts last 300 commands. They cover the early change
on body 2. Require agreement between the serial reader
and four partitions before the 96 longer starts.
The longer reader partitions have 5,400 seconds to
allow for variable recording costs. Keep 900 seconds
for each physical child and the pilot partitions.

**What would count as a rescue**

For each change require all eight pairs at the negative
offset of body 2 to preserve the history through the
cue observation, change the command there, and finish
both windows without a motion veto. Check forward travel
from the start and from step 240 through the ends of
the 520 and 1,440 command windows. Require eligibility
on the measured build. The stock build must lack only
the effort reading. Keep every other pair identical,
including any late hip crossing on body 4.

Record contact at each foot for the next sixty samples
and retain tilt and veto timing. Contact alone does
not measure load. Credit any improvement only to the
combination tested. These exposed starts cannot support
claims about new bodies, engines or release readiness.

### 2027-01-01. Fresh starts with the original standing controller

**A valid pilot and an interrupted comparison**

The [standing repeat](../../sdk/discovery/creature_front_response_failure_v3.json)
used the [published design](../../sdk/discovery/creature_front_response_design_v3.json).
Each role passed 987 checks. The pilot review agreed
on all forty starts, 57,600 commands and 288,000
solves. Both hip changes reached their intended sides.
All twenty deliveries were present. Both comparison
groups used that pilot and its independent review.

| Group | Complete captures | Partial | Unopened | Logged commands | Logged solves |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | 40 | 0 | 0 | 57,600 | 288,000 |
| First | 80 | 0 | 0 | 115,200 | 576,000 |
| Second | 48 | 4 | 28 | 72,188 | 360,940 |
| Total | 168 | 4 | 28 | 244,988 | 1,224,940 |

The second worker reached its 3,600 second limit.
It left no combined result, final runtime comparison
or reader. Its start field stayed empty. Model records
and synchronized streams establish four starts in
group 012 through command index 766 and solve 3,835.
The totals count only recorded intervals. Further
execution before shutdown is unknown. Containment
cleanup passed.

**Where the time went**

| Second role | Worker time | Capture and validation | Observation readback | Integration |
| --- | ---: | ---: | ---: | ---: |
| Group 005 | 571.3 s | 306.7 s | 154.6 s | 7.2 s |
| Group 006 | 570.5 s | 287.4 s | 164.9 s | 6.6 s |

These were the two slowest completed groups in that
role. Recording, validation and readback together took
80.9 percent of the measured command time in those
two groups. The median of the twelve closed groups was
169.8 seconds. Twenty groups at their mean would
take about 4,693 seconds before setup. The calculation
shows why the original wall limit was tight. It cannot
identify the cause or predict a new run.

**Checking the interruption**

The first archive reader compared a compact plan with
its expanded copy and stopped. Preserve that refusal.
The corrected check expands the plan through production
code and compares both versions with their recorded
fields. It passed 387 constructed cases. Two readings
verified all 14,281 inventoried files and rechecked the
source and runtime pins. The second aligned all six
streams for every observed interval. The independent
counts agreed.

The pilot has no grade. Withhold all 160 comparison
grades including the completed first group. The earlier
sixteen stands still need a fresh repeat. Change only
the time allowance and recording identities in that
repeat. Preserve the original simulation period,
movement and decision rule.

### 2026-12-31. Confirming unchanged standing on the two rear rolls

**Repeat the original motion**

In the [first complete comparison](../../sdk/discovery/creature_front_response_result_v2.json)
both unchanged copies of 1131 stood on each rear roll
in all four turns. Neither change to the front hip
velocity earned a gain. No placement stood at the
earlier 2.20 second screen. The new question is whether
the unchanged program will repeat the sustained hold
across sixteen fresh rear starts.

The [new declaration](../../sdk/discovery/creature_front_response_design_v3.json)
keeps all five placements, both nominal bodies, the
seed, four-slot width and order. Changing neighboring
programs could change a Warp history. Keep both hip
directions and the earlier controls in the same slots.
Each turn has eight starts per placement. The two
copies are dependent. No single best copy can decide
a turn.

**Conditions for a repeat**

| Scored group | Starts | Decision |
| --- | ---: | --- |
| Original 1131 on pose 7 | 8 | Require all eight valid terminal stands |
| Original 1131 on pose 8 | 8 | Require all eight valid terminal stands |
| Original 1131 on the other three placements | 24 | Keep every outcome separate by placement |
| Both front hip changes | 40 | Preserve the paired directional test and every missed trigger |
| Brake and programs 141, 135 and 222 | 80 | Retain all earlier comparisons and vetoes |

Every terminal stand requires 300 consecutive solves at
the end of twelve seconds. Check height, alignment, angular
speed, all joint limits, contact at every foot and a clear
torso. Keep any joint violation over the whole history as
a veto. Count the original copies once from each group of
eight and independently from the reconstructed holds and
vetoes. Preserve the timing of first support, any lost
hold and the final run. Timing changes have no vote on
the repeat.

**Before the fresh starts**

Seventy focused checks covered the measurement and
decision paths. The two counts agreed on the published
result. A missing role, duplicate winner and repeated
turn were rejected. A single joint veto or a hold of
299 solves defeated a repeat in the constructed cases.
The [earlier invalid pilot](../../sdk/discovery/creature_front_response_failure_v1.json)
still has no grade. Its 40 records, 57,600 commands
and 288,000 solves reproduced the recorded digest
under the corrected reader.

Each of the three new roles passed 987 controls across
40 suites without opening a physical world. Require a
new 40-start pilot and its independent review before
either scored role. The 160 scored starts require one
publication, matching runtime, full acquisition and
independent reconstruction. A repeat would cover these
prepared starts only. It could not establish recovery
after a push, resumed walking or another engine.

### 2026-12-31. Foot support before the Jolt angle warning

**An earlier cue on the same eight losses**

In the [earlier trial](../../sdk/discovery/creature_jolt_lean_result_v1.json)
changing the stride family on the angle warning bought
at most eight commands before the first tilt veto.
The [archive study](../../sdk/discovery/creature_jolt_support_result_v1.json)
checked when the unchanged motion would have allowed a
different response. It used two bodies, two lateral
starts, two programs and two copies on each of the
stock and instrumented builds. Both builds run Jolt.

All candidates examined commands 182 through 299 at
120 Hz. Each required three consecutive observations.
Selection required at least twelve extra commands of
notice on every early loss and no alert on the other
24 starts. Among qualifying signals the largest minimum
gain won. The declared order resolves a tie.

| Cue | Early losses detected | Other alerts | Extra commands before the tilt |
| --- | ---: | ---: | ---: |
| Original angle above 0.20 rad | 8/8 | 0/24 | 0 |
| Angle above 0.10 rad | 8/8 | 0/24 | 15 to 16 |
| Project current tilt forward | 8/8 | 0/24 | 18 to 21 |
| Lower angle and limited foot support | 8/8 | 12/24 | 13 to 19 |

The selected rule takes the change in tilt over the last
twelve commands, doubles it and adds it to current tilt.
Current tilt must exceed 0.05 rad and the projection
must exceed 0.20 rad. This uses only observations
available when deciding the command. The projection
looks 24 commands ahead. The measured veto followed
the alert 60 commands later on both programs.

| Negative start of body 2 | Projected alert | Original alert | Tilt veto | Extra time |
| --- | ---: | ---: | ---: | ---: |
| Opening 7 | 224 | 242 | 284 | 150 ms |
| Stride 187 | 217 | 238 | 277 | 175 ms |

**What the feet were doing**

In the 24 observations immediately before the original
cue, front right and rear left reported support at every
boundary. Front left reported none. Rear right reported
support three times on opening 7 and nine times on
stride 187. The remaining 21 and 15 observations had
just the diagonal pair. Both copies on each build
showed those counts. At the new alert, rear right
was absent on opening 7 and present on stride 187.

The support test used the larger horizontal component
of the torso up vector to pick a direction. It required
fewer than two supporting distal centers ahead of the
torso in that direction, with tilt above 0.05 rad.
The twelve unwanted alerts came on stride 187, on
positive body 2 and both starts of body 4. The flags
and geometry describe support. They cannot establish
the magnitude of the force on a foot.

Body 4 needs a separate diagnosis. On its negative
opening 7 start the rear left hip crossed its limit
at boundary 876, before the tilt veto at 879. The
earlier cue stayed quiet on this start. The test
window ends at 299 and cannot address the later loss.

**Evidence boundary**

After 182 synthetic checks, two readers checked the
same 12,496 observation files. They covered boundaries
0 through 299 on all 32 unchanged starts and 720 through
900 on the 16 body 4 starts. They agreed on event times,
support and selection, with absolute tolerance of
0.0000001 on calculated measurements. The stored trace
preserves all observed support masks and motion values.
No new command was sent. This identifies time to test
a foot response. It gives no rescue, equivalence or
generalization result. Stock effort stays unknown.

### 2026-12-31. The earlier ramp and its fresh comparison over eighteen seconds

**What repeated**

All 24 [new Rapier walks](../../sdk/discovery/creature_wave_ramp_result_v3.json)
completed eighteen seconds and passed the motion and
delivery checks. Opening 7 was eligible throughout.
Both gradual responses stayed ahead of it through the
final six seconds on every paired start. Starting the
rise at the warning beat holding zero amplitude for
32 commands and then making the same rise. This was the
[registered comparison](../../sdk/discovery/creature_wave_ramp_design_v3.json).

Each row covers two fresh repetitions of three programs.
The advantage columns give the earlier rise minus the
delayed rise in centimeters. The final column compares
the earlier rise with opening 7 using displacement from
the registered two-second boundary. The two copies
gave the same measurements.

| Body | Signed start in m/s | Cue command | Advantage at 12 s | At 15 s | At 18 s | Lead over opening at 18 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | -0.0045 | 1,098 | 15.99 | 16.34 | 15.81 | 30.80 |
| 2 | +0.0045 | 1,098 | 16.12 | 17.27 | 17.48 | 33.02 |
| 4 | -0.0045 | 1,096 | 15.25 | 14.87 | 15.17 | 38.43 |
| 4 | +0.0045 | 1,096 | 16.36 | 15.82 | 16.38 | 42.00 |

**Where the distance came from**

The mean advantage over the delayed rise was already
15.93 cm at twelve seconds. It grew by another 0.28 cm
in the last six seconds, ending at 16.21 cm. The gap
shrank slightly on both negative starts and grew on
both positive starts. All programs briefly moved
backward during the final six seconds. Every response
made positive net progress in each three-second interval.

Mean mass center speed along world X over the last
six seconds was 0.12084 m/s for the earlier rise,
0.12036 m/s for the delayed rise and 0.11989 m/s for
opening 7. The timing result gives a repeatable distance
advantage on these cases. Higher sustained speed needs
its own comparison.

**How exact was the repeat**

The [two archive analyses](../../sdk/discovery/creature_wave_timing_result_v2.json)
checked the original and fresh panels after 1,207
controls. The comparison covered all 48 journals,
103,728 measured boundaries and 103,680 command
replies. The first motor difference between schedules
came on the warning command, with the first measured
motion change one boundary later. All 24 corresponding
histories matched the [previous panel](../../sdk/discovery/creature_wave_ramp_result_v2.json)
on every compared channel, including warning times.
The two publications and their attempt identities remain
distinct.

The six new pilot starts supplied 9,360 commands. Serial
and four-worker replay agreed. Both roles passed 1,589
checks in 63 suites and all adapter checks. The pilot
did not contribute to the score. The main role supplied
51,840 commands. There were no invalid or withheld starts.
Four exposed body and sign conditions remain four. This
result gives no evidence on a new body or another engine
and grants no automatic adoption, training or release.

### 2026-12-31. Checking the earlier restoration lead on fresh starts

**A fresh comparison on the same cases**

In the [earlier Rapier panel](../../sdk/discovery/creature_wave_ramp_result_v2.json)
the immediate rise gained 15.2 to 17.5 cm over the delayed
rise at eighteen seconds. Both schedules stayed ahead of
opening 7. Those observations informed the choice of lead.
The [confirmation design](../../sdk/discovery/creature_wave_ramp_design_v3.json)
keeps the same two exposed bodies and two signed starts.
Use two fresh copies of each program per condition.

Both responses use the same 64-command rise. One starts
on the measured warning. The other waits at zero amplitude
for 32 commands first. This changes both the start time
and the wave phase at onset. Keep opening 7 as a third
program. Retain every miss, late loss, reversal and veto.

**Reconcile the historical reader**

Preparing the declaration stopped before any new launch.
The [older reader check](../../sdk/discovery/creature_lean_reader_check_result_v1.json)
certifies the file used in that study. A later
[Jolt declaration](../../sdk/discovery/creature_comparison_component_v84.json)
added a branch for its 300-command pilot. The current
file has 16,187 bytes. Removing just those five lines
reproduces all 15,961 bytes of the earlier file.

The owner verifies the current digest and removes the
specific branch in memory to check the earlier digest.
The independent reader checks the current file, projects
the original line ranges and checks the earlier digest.
Tests reject changes inside and outside the added branch,
a missing branch and substitution of the live digest for
the historical one. No old declaration or receipt changed.
No new simulation had started at this stop.

**What must agree**

Each role passed 1,589 checks in 63 suites and 128
adapter checks per assignment. The contained fixture
checked the six previously refused pilot histories in
serial and in four partitions. The earlier pilot stays
ungraded. Only a [new pilot](../../sdk/discovery/creature_wave_ramp_v3.json)
with all 9,360 commands, independent replay and both
signed responses can admit the 24 scored starts.

At 520, 1,440, 1,800 and 2,160 commands use the same
joint, delivery and distance rules. Both responses must
retain the earlier gains. The earlier rise must win on
every corresponding pair for the decision to repeat.
A second question concerns exact agreement with the
[earlier trajectories](../../sdk/discovery/creature_wave_timing_result_v1.json).
After the new panel, reconstruct 103,728 measured
boundaries, 103,680 replies and 48 journals across
both panels. Report the first difference on each
channel. Exact repetition requires all 24 matched
histories. Neither result can establish transfer,
general walking ability or release readiness.

### 2026-12-31. Front hip motion after the clock repair

**Standing lasted beyond the old observation window**

The [new comparison](../../sdk/discovery/creature_front_response_result_v2.json)
found a sustained stand on both prepared rear rolls.
Program 1131 stood on all sixteen unchanged starts there.
It kept all standing conditions for at least the last
9.48 seconds of every one. The other three placements
produced no stands in 96 scored starts across all programs.

The earlier screen ended at solve 1,320, or 2.20 seconds.
On those sixteen starts all four feet carried positive
reaction for a run of six solves inside that window.
The angular speed condition still failed during that
brief load. The first solve meeting all standing conditions
came 96 to 101 solves after the screen ended. Extending
the observation through twelve seconds exposed the later
hold. No earlier grade changes.

| Program on poses 7 and 8 | Valid stands | First complete standing sample | First completed 300-solve hold | Final continuous hold in solves |
| --- | ---: | ---: | ---: | ---: |
| Unchanged 1131 | 16/16 | 1,416 to 1,421 | 1,804 to 1,812 | 5,688 to 5,696 |
| Add 1.2 rad/s at both front hips | 8/8 | 1,363 | 1,710 | 5,790 |
| Subtract 1.2 rad/s at both front hips | 8/8 | 1,482 | 1,953 | 5,547 |
| Four earlier controls together | 0/32 | None | None | 0 |

At 600 solves per second the required terminal hold lasts
half a second. It checks alignment, height, angular speed,
joint limits, four distal contacts and a clear torso on
every solve from 6,901 through 7,200. All 32 holds also
retained positive reaction at each foot throughout their
final run. No joint crossed a limit anywhere on these starts.

**Why neither direction earns credit**

The [rule](../../sdk/discovery/creature_front_response_design_v2.json)
required both unchanged copies to miss for a paired win.
Both copies stood every time on the two rear rolls. The
changed programs each delivered on all eight opportunities
at command 229. On the other three placements the cue
never fired. Those 24 missing responses stay in the counts.

Across the 32 comparisons of a changed rear approach with
an unchanged copy, the first numerical motor differences
came at commands 52 to 57. The first state differences
came at solves 256 to 276. Even the two unchanged copies
had their first motor difference at command 52 in all
eight rear comparisons. The histories had already diverged
before the intended change. The apparent difference in
settling time cannot identify a benefit of foot placement.

**Scope and checks**

The forty new pilot starts covered five brakes and 35 active
programs. Independent replay verified 57,600 commands and
288,000 solves. None entered the score. Both groups of
eighty used the same pilot receipt. Their independent reader
reconstructed 230,400 commands and 1,152,000 solves.
All 160 starts reached the intended target. The 64 joint
vetoes comprised twenty each on the brake, 141 and 222,
and four on 135. The brake reached a 300-solve four-foot
load on eight starts. Loading alone did not satisfy the
stand. The 24 missing responses and 64 joint vetoes left
72 eligible starts, of which 32 met the terminal rule.

The five placements cover two nominal bodies. Four turns
rotate the slots and order. These are dependent repetitions
on exposed starts. The result warrants fresh confirmation of
unchanged 1131. It establishes no recovery from a disturbance,
resumed walk, transfer to another engine, training, adoption,
qualification or release.

### 2026-12-30. Rechecking the front hips on new starts

**Restore the comparison**

The [first pilot](../../sdk/discovery/creature_front_response_failure_v1.json)
recorded forty starts. Its reader took the alignment gain
at solve 82 for the gain at solve 79. That three-solve
difference amounts to five milliseconds. The
[diagnosis](../../sdk/discovery/creature_front_response_clock_result_v1.json)
found 120 differences, one per history in each of three
views. The corrected reader matched all forty recordings.
The [regression case](../../sdk/discovery/check_creature_front_response_fixture.py)
checks the previous starts and the changing-pose case
before any fresh simulation. None can enter the score.

The first archive check also counted 101 compiler cache
files that the original recorder excluded. It stopped
with all 4,626 listed artifacts present. Its receipt
did not attest to unchanged inputs after that failure.
A separate check verified all five input receipts.
Preserve the stopped attempt and its source. The new
check requires every listed file, counts only known
compiler outputs under the original cache directory
separately and rejects all six inventory mutations.
That repair changes only the archive reader.

**The physical question**

The [earlier approach](../../sdk/discovery/creature_front_approach_result_v1.json)
left a short interval for changing the feet before contact.
The [new declaration](../../sdk/discovery/creature_front_response_design_v2.json)
keeps the two responses and all original controls. At the
first qualifying stance command with both rear feet present
and both front feet absent, program 3001 adds 1.2 rad/s to
each front hip velocity proposal. Program 3002 subtracts
the same amount. Stop the change when the cue is lost.
Keep speed, slew, position and force limits in place.
The effect can involve both placement and approach speed.

At 120 commands per second, each command covers five
solves. Count a change only if a different numerical
velocity reaches all five. Preserve a missed trigger
and any adjustment masked by a limit. A terminal stand
requires all 300 final solves to meet the original
alignment, height, angular speed, joint, foot and torso
conditions. A joint violation anywhere vetoes credit.
A hold that ends before solve 7,200 remains visible.

**How to decide**

All three schedules passed 983 checks in 40 suites each.
Use one contained MuJoCo Warp batch of four at a time.
The forty ungraded pilot starts must cover the five quiet
brakes, 35 timely active programs, twenty timely landing
switches and a delivered change in each direction on the
exact rear pair. Only one new pilot and its independent
review can admit both groups of eighty.

Evaluate the five poses separately on two nominal bodies.
The four turns rotate the slots and order. To earn a lead,
one direction must beat both unchanged copies in all
eight comparisons on poses 7 and 8. The other direction
must deliver a change but miss each hold. Require matched
histories through the relevant decisions and check all
twenty groups for a lost stand. No direction can receive
credit for an ineligible control. A lead needs fresh
confirmation before further use.

### 2026-12-30. Two command changes at the Jolt angle cue

**The warning worked. Both responses missed.**

In the [two-build comparison](../../sdk/discovery/creature_jolt_lean_result_v1.json)
the first different motor target reached Jolt on the
warning command in all 16 affected comparisons. The first
change in motion followed one boundary later. The native
contact record changed two boundaries after the cue.
Every altered walk crossed the tilt limit. Both responses
ended with negative travel from launch and from boundary
240 at both 520 and 1,440 commands.

The table covers body 2 with a lateral start of -0.0045 m/s.
Each row represents both copies on each build. The event
clocks matched across those four starts. Command zero
sees the initial observation. Tilt and torso contact give
the number of completed commands at 120 Hz. The change
column measures the shift in the first tilt compared with
keeping that row's starting program.

| Start | Response | Cue | Tilt | Change | Torso contact | First joint violation |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Opening 7 | Keep | 242 | 284 | 0 | 310 | 412, rear left knee |
| Opening 7 | Switch to 187 | 242 | 277 | -7 | 301 | None |
| Opening 7 | Switch to 109 | 242 | 286 | +2 | 320 | None |
| Stride 187 | Keep | 238 | 277 | 0 | 301 | None |
| Stride 187 | Switch to 7 | 238 | 282 | +5 | 308 | 410, rear left knee |
| Stride 187 | Switch to 109 | 238 | 285 | +8 | 307 | None |

The original [angle cue](../../sdk/discovery/creature_jolt_following_result_v2.json)
gave 42 commands of notice on opening 7 and 39 on stride
187. Even the longest extension was only eight commands,
or 67 ms. Changing the stride family after the cue
left the torso on a failing path. Examine the earlier
support history before choosing another intervention.

**What stayed the same**

The [design](../../sdk/discovery/creature_jolt_lean_design_v1.json)
required each change to preserve six other combinations
of body, sign and program on two copies of both builds.
All 24 comparisons per response had no cue and matched
the corresponding control. This preserved a later failure
as well. On the negative sign of body 4, opening 7 crossed
the rear left hip limit at boundary 876, then tilted at
879 and touched the torso at 925. All twelve histories
of that combination showed the same order. The unchanged
stride 187 on the same signed body avoided that loss.

The two failure orders matter. Eight body 2 histories
showed a joint violation only after torso contact. Twelve
body 4 histories crossed a joint limit before the first
tilt veto. The other sixteen misses had no joint violation.
The 1,488 flagged joint samples comprised 336 at the rear
left hip, 464 at the rear left knee and 688 at the rear
right knee. The sample count gives the number of flagged
measurements across all starts. It cannot establish which
force caused the initial loss.

| Endpoint | Miss | Measured and eligible | Effort unknown only | Total |
| --- | ---: | ---: | ---: | ---: |
| 520 commands | 24 | 36 | 36 | 96 |
| 1,440 commands | 36 | 30 | 30 | 96 |

The two builds differed in recorded motion on all 48
matched starts, beginning between boundaries 3 and 202.
Contact and parameter records agreed across builds.
The shifts in tilt therefore repeat across these builds
without establishing identical physics. Both builds run
Jolt. The stock build cannot certify effort.

**Coverage and cost**

The 24 ungraded starts on body 2 covered both signs,
both programs and all three assignments. Serial and
four-worker replay agreed on 7,200 commands. Each role
passed 991 checks in 56 suites. The complete comparison
retained 138,240 commands and 96 terminal boundaries.
Independent replay agreed on all 64 within-build
comparisons. All 120 starts recorded one shutdown wait
and two empty callbacks. The instrumented starts supplied
581,760 motor readbacks across both roles.

| Role | Files | Acquisition, s | Inventory, s | Independent read, s | Four workers within read, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | 18,139 | 1,629.39 | 13.70 | 241.78 | 73.29 |
| Full | 281,566 | 8,693.86 | 3,565.64 | 1,934.70 | 1,430.56 |

The inventory alone took almost an hour on this host.
Its timer starts after acquisition and precedes independent
replay. Keep all measured stages when estimating cost.
The times do not isolate the effects of storage, load or
the controller. This comparison adds no training, adoption,
qualification or release authority.

### 2026-12-30. Changing the Jolt command at the first sustained lean

**Why test the angle cue**

The [speed warning](../../sdk/discovery/creature_transfer_warning_result_v3.json)
could first fire on command 522. Both early Jolt losses
were already visible by step 284. On the negative offset
of body 2, the [angle cue](../../sdk/discovery/creature_jolt_following_result_v2.json) arrived on
command 242 for opening 7 and 238 for stride 187.
This gives the controller a chance to change the next
motor request on that same observation.

A preparation change would affect both signs before the
body leans. The [new comparison](../../sdk/discovery/creature_jolt_lean_design_v1.json)
keeps preparation fixed. Starting at command 182, watch
for three successive observations strictly above 0.20
radians. A cue through command 299 can change the family
once. Either exchange the two starting programs or select
program 109. Keep the running clock and all prior state.
The alternatives differ in timing and reach. Credit any
gain to the entire response.

**Recorded checks**

The [earlier signed starts](../../sdk/discovery/creature_stride_transfer_result_v1.json) supplied
eight short histories and ten full histories, including
two full views of the same body 4 guard. The test uses
in-memory labels and 16,800 recorded command intervals.
Both readings agreed on the unchanged histories. On each
of the four short histories with a cue, both alternatives
changed a numerical velocity target on that command.
This calculation cannot establish what a new start will do.
The archive check took 1,742 of its 1,800 seconds. It
includes rebuilding messages, generating control replies
and checking recorded behavior on the same worker. Record
the separate four-worker and serial pilot costs before
starting the longer comparison. The four-worker limits
are 900 seconds on the pilot and 2,400 seconds on the
longer comparison. A timeout leaves the result ungraded.

Each schedule passed 991 checks in 56 suites. Each stock
input passed 99 adapter checks and each instrumented input
passed 107. The new [pilot](../../sdk/discovery/creature_jolt_lean_v1.json)
uses both offsets, both starting programs, both Jolt builds
and all three assignments. Require the 24 starts to agree
in serial and four-part reconstruction, including each
unaffected history.

**How to decide**

Keep the same pilot receipt and source for 96 new starts.
Check each change against its own control on two copies
of both builds and both programs. Count a new lead only
if all eight affected comparisons reproduce the original
early tilt, deliver the change and clear the motion and
progress tests at both 520 and 1,440 commands. All 24
other comparisons for that change must preserve the
originals, including any later failures. A later fall alone
cannot qualify. Stock can reveal a failure but cannot
supply the missing effort measurement. Both builds use
one physics engine. Any lead would need fresh confirmation.

### 2026-12-30. Two start times for the same restoration ramp

**The timing decision**

Start the 64-command rise on the warning for the next
Rapier comparison. It moved the torso 15.2 to 17.5 cm
farther than waiting 32 commands before the same rise.
Both passed the [registered rule](../../sdk/discovery/creature_wave_ramp_design_v2.json)
on both copies of each of four conditions. Starting the
rise immediately differs from restoring full amplitude
in a single command. The [earlier abrupt return](../../sdk/discovery/creature_wave_tail_result_v1.json)
tipped in all eight starts.

The [new pilot and scored panel](../../sdk/discovery/creature_wave_ramp_result_v2.json)
used separate starts on one publication. Both roles
passed 1,579 controls in 63 suites and each start passed
128 adapter checks. The serial and four-worker reads of
the six ungraded pilot starts agreed on 9,360 commands.
The independent reader then reconstructed all 51,840
commands of the 24 scored walks at 120 Hz. All 24 had
complete delivery, passed every window and avoided tilt
and joint vetoes. The [first pilot](../../sdk/discovery/creature_wave_ramp_failure_v1.json)
retains its failed read and has no grade.

**Where the extra distance came from**

Each row averages eight starts. Leads use the difference
in forward torso travel from two seconds against the
matched opening 7. Interval columns give travel within
the interval. Distances are in meters. Speed is the mean
world X velocity of the mass center in m/s over the last
six seconds.

| Response | Eligible at 18 s | Lead at 12 s | 12 to 15 s | 15 to 18 s | Lead at 18 s | Late mean speed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Opening 7 | 8 of 8 | 0.00000 | 0.35982 | 0.35818 | 0.00000 | 0.11989 |
| Ramp | 8 of 8 | 0.35465 | 0.36100 | 0.36298 | 0.36062 | 0.12084 |
| Wait and ramp | 8 of 8 | 0.19535 | 0.35954 | 0.36165 | 0.19855 | 0.12036 |

In the first 32 commands after the alarm the early ramp
went 1.17 cm farther backward. It made up 9.85 cm on the
delayed ramp over the next 64 commands. That put it
8.68 cm ahead after 0.8 seconds. By twelve seconds its
mean advantage was 15.93 cm. Only another 0.28 cm
separated the means over the next six seconds. Every
walk had some backward velocity in that final interval.

The first two columns below start at the matched warning
and split the following 96 commands. The third runs from
that point to twelve seconds. The last 720 commands cover
twelve through eighteen seconds. The opening uses the
cue of its paired responses. Its lead over itself is zero.

| Response | First 32 | Next 64 | Then to 12 s | Last 720 | Positive lead throughout last 720 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening 7 | 0.04584 | 0.07125 | 0.22323 | 0.71800 | 0 of 8 |
| Ramp | -0.02904 | 0.05181 | 0.21477 | 0.72398 | 8 of 8 |
| Wait and ramp | -0.01733 | -0.04673 | 0.14230 | 0.72119 | 8 of 8 |

**The four comparisons**

The signs specify lateral speed at launch in m/s.
Both copies matched, so each pair appears once. Entries
at twelve, fifteen and eighteen seconds are leads in
meters over the opening. The lowest lead covers every
boundary from 1,440 through 2,160 inclusive. The final
columns give the first tilt or joint veto if one occurred.

| Body | Start | Cue | Response | 12 s | 15 s | 18 s | Lowest late lead | Boundary | Tipped | Joint |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | -0.0045 | 1098 | Wait and ramp | 0.14661 | 0.14403 | 0.15000 | 0.12302 | 1905 | none | none |
| 2 | -0.0045 | 1098 | Ramp | 0.30648 | 0.30746 | 0.30805 | 0.30530 | 1536 | none | none |
| 2 | +0.0045 | 1098 | Wait and ramp | 0.15188 | 0.14956 | 0.15539 | 0.13081 | 1904 | none | none |
| 2 | +0.0045 | 1098 | Ramp | 0.31310 | 0.32226 | 0.33018 | 0.30412 | 1549 | none | none |
| 4 | -0.0045 | 1096 | Wait and ramp | 0.23091 | 0.23198 | 0.23260 | 0.22199 | 1897 | none | none |
| 4 | -0.0045 | 1096 | Ramp | 0.38342 | 0.38064 | 0.38429 | 0.36038 | 1897 | none | none |
| 4 | +0.0045 | 1096 | Wait and ramp | 0.25202 | 0.25473 | 0.25621 | 0.25202 | 1440 | none | none |
| 4 | +0.0045 | 1096 | Ramp | 0.41559 | 0.41293 | 0.41998 | 0.38602 | 1898 | none | none |

**What changed first**

Two archive reads compared the [earlier histories](../../sdk/discovery/creature_wave_persistence_result_v1.json)
and the [new histories](../../sdk/discovery/creature_wave_timing_result_v1.json)
after 1,207 controls. Each read covered 103,728 states,
103,680 signed replies and 48 journals. Both unchanged
arms matched the earlier commands and measurements for
all eighteen seconds on all sixteen starts. The other
eight prefixes matched the abrupt return through the
pre-command warning state and every preceding command.
All warnings matched. The two calculations agreed on
the clocks exactly and the measurements within 1e-7.

The warning is indexed from command zero. On all eight
starts the first differing target word was issued on
that command. The table counts completed commands from
that instant to the first different observed value.
Motor refers to the following motor feedback. Speed
is measured at the mass center. Feet and ground record
contact presence.

| Body | Start | Motor | Speed | Torso X | Tilt | Hinges | Feet | Ground |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | -0.0045 | 1 | 1 | 1 | 2 | 1 | 38 | 38 |
| 2 | +0.0045 | 1 | 1 | 1 | 1 | 1 | 38 | 38 |
| 4 | -0.0045 | 1 | 1 | 2 | 1 | 1 | 3 | 3 |
| 4 | +0.0045 | 1 | 1 | 2 | 1 | 1 | 41 | 41 |

The final table follows the two responses from the same
state. X gives mean torso travel from the cue in meters,
speed is in m/s and tilt in radians. The final column
counts pairs with different four-foot presence masks.

| Offset | Ramp X | Wait X | Ramp speed | Wait speed | Ramp tilt | Wait tilt | Foot masks differ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0.000000 | 0.000000 | -0.043398 | -0.043398 | 0.091703 | 0.091703 | 0 of 8 |
| 1 | -0.000433 | -0.000433 | -0.057114 | -0.057066 | 0.087563 | 0.087564 | 0 of 8 |
| 12 | -0.007029 | -0.006620 | -0.090253 | -0.078244 | 0.036585 | 0.036908 | 0 of 8 |
| 32 | -0.029039 | -0.017327 | -0.071914 | -0.042230 | 0.013394 | 0.011738 | 0 of 8 |
| 64 | -0.021692 | -0.029211 | 0.016511 | -0.066088 | 0.128556 | 0.002294 | 8 of 8 |
| 96 | 0.022769 | -0.064057 | 0.194775 | -0.098298 | 0.054499 | 0.007645 | 8 of 8 |

The rise reaches full amplitude on relative command
63 or 95. The foot flags do not measure vertical load.
Moving the rise also changes its phase on the running
wave clock. These histories leave the effect of phase
versus waiting unresolved. The small late speed gap
offers little support for a faster sustained gait.
Repeat the same comparison on fresh starts before using
it to study the next mechanism. These four conditions
establish no transfer, recovery or release claim.

### 2026-12-30. Repeating the timing comparison after a replay failure

The [original reader](../../sdk/discovery/creature_wave_ramp_replay_stop_result_v1.json)
stopped when the first partition reached the window score.
Both callers now use the same exported function that scored
the earlier eighteen-second comparison. The [new design](../../sdk/discovery/creature_wave_ramp_design_v2.json)
changes the replay path and the attempt identities. The
host packet format, controller image, clocks, starting
conditions, intervention, comparisons and vetoes remain
fixed. The six original pilot starts have no grade.

**Testing the repair on recorded inputs**

A contained diagnostic read all six recordings in four
partitions and again in serial. The partition test used
the production reader inside this diagnostic. Each pass
reconstructed 9,360 commands. The grades, measured signals
and their order agreed. Removing a grade caused rejection.
The check reached the final journal comparison, including
the last consumed reply.

The test used three [older scored walks](../../sdk/discovery/creature_wave_tail_result_v1.json)
on the positive start of body 2. Opening 7, wait and ramp,
and the immediate return include two eligible controls and
an earlier fall. Their original packets and controllers
replayed under the earlier rules. Only the in-memory
window call used the new packet type to test selection
of the 520, 1,440, 1,800 and 2,160 command boundaries.
Reducing the recorded duration by one in turn at each
window gave twelve refusals. Changing the pilot window
gave six more. Neither earlier pilot can open scoring.

The control check also matched 17,280 earlier command
replies. The two ramp proposals differed numerically
on the four recorded warning inputs. Each role passed
1,579 checks across 63 suites and 128 adapter checks per
start. These checks establish readiness for a new pilot.

**Decision on the fresh starts**

Keep the [warning, two responses and earlier control](../../sdk/discovery/creature_wave_ramp_design_v1.json).
At the same warning either begin the 64-command ramp or
hold zero amplitude for 32 commands before starting it.
Opening 7 stays unchanged. Require equality until the
declared change and actual delivery of different commands.
Keep both repetitions, both signs and both exposed bodies.
A shorter wait also changes the wave phase at ramp onset.

Use the [fresh pilot](../../sdk/discovery/creature_wave_ramp_v2.json) first.
Require serial agreement with four workers after the native
owner exits. Only that independently verified receipt from
the unchanged publication can admit the scored panel.
Compare the two unchanged arms over all eighteen seconds
and the old immediate returns through the common cue.
Keep twelve-second travel, both further cycles, late speed,
signed progress, joint limits and the full delivery test.
Each comparison remains limited to these development starts.

The [warning replay](../../sdk/discovery/creature_transfer_warning_result_v3.json)
found time to intervene on these Rapier histories. Jolt
showed much earlier losses. Measure the response to its
earlier cue under a separate design. The new Rapier test
cannot decide that question or reopen the
[front hip pilot](../../sdk/discovery/creature_front_response_failure_v1.json).

### 2026-12-30. The front hip pilot and the five-millisecond replay error

The [pilot](../../sdk/discovery/creature_front_response_failure_v1.json)
finished ten groups of four. Its independent reader rejected
the first group during record comparison. The owner had
verified 57,600 commands, 288,000 solves and the matching
contact reactions. A completed recording alone cannot admit
either scored role.

**Which sample changed**

A fresh archive check reopened all ten groups and compared
both record builders field by field. The only disagreement
was the change in vertical alignment at solve 79. Each
start reports that gain in three views. The 120 differences
are repeated entries for forty measurements.

| View through solve | Starts checked | Different at solve 79 | Other differences |
| ---: | ---: | ---: | ---: |
| 240 | 40 | 40 | 0 |
| 1,320 | 40 | 40 | 0 |
| 7,200 | 40 | 40 | 0 |

The gain list starts after the first solve. Its entry at
position 78 is solve 79. During renumbering the reader index
changed to 81, which selects solve 82. At 600 Hz that is
five milliseconds late. The synthetic motion held the same
pose across those solves, so the earlier tests agreed.

**Checks against the original states**

The [clock check](../../sdk/discovery/creature_front_response_clock_result_v1.json)
hashed all ten trace files and read the first 120 states
of every start. It used the solve labels and the stored
quaternions independently of the two record builders. The
largest absolute difference in alignment gain was 0.0027893.
Replacing only the misidentified gain in diagnostic copies
made the complete records agree exactly. The check also
refused twelve malformed or out-of-range samples.

The [reader](../../sdk/discovery/check_creature_catch_motion.py)
now converts a numbered solve to a list position explicitly.
A [moving test pose](../../sdk/discovery/test_creature_catch_motion.py)
distinguishes the neighboring solves. The old reader rejected
that stream. The successor passed the three stream tests
and reproduced every retained record from the original
motion and command streams. The earlier failed receipt
still records its incomplete post-run verification.

All five brakes hit their targets, all 35 active starts
moved and all 20 landing switches reached the motors.
Both adjustments changed a target on each exact rear
side. These are delivery observations from ungraded starts.
Both groups of eighty stayed closed. There is no comparison
of standing or direction and no scientific miss.
[Component 81](../../sdk/discovery/creature_comparison_component_v81.json)
requires a new pilot on a fresh declaration.

### 2026-12-30. A twelve-second test of front foot placement on both rolls

On the original path only one command saw all four feet
together. The [approach calculation](../../sdk/discovery/creature_front_approach_result_v1.json)
found room to change both front hip efforts before that
contact. A knee adjustment after touchdown would have
less time to act. The [new design](../../sdk/discovery/creature_front_response_design_v1.json)
changes the front hip proposals before touchdown. This
can change foot placement, approach velocity and the
lever through which the floor force acts. Credit the
combination until a separate test isolates those effects.

**Intervention**

After the original switch, start at the first upright stance
command with both rear feet present and both fronts absent,
alignment at least 0.985, pitch speed below -0.5 rad/s and
pitch contributing positively to the rate of alignment.
Stop at the first loss of the cue. Never re-enter. The
controller sees only the observation available before
the command. Ground reactions stay out of the decision.

| Program | Front hip proposal before speed, slew and joint limits |
| --- | --- |
| 1131 twice | Original velocity |
| 3001 | Add 1.2 rad/s at each front hip |
| 3002 | Subtract 1.2 rad/s at each front hip |

Keep the brake and strokes 141, 135 and 222 in a separate
group at each placement. Rotate the four slots and alternate
the order of the groups over the four scored repetitions.
Keep the original two bodies and four poses. Add the
opposite exact roll on body 1, reflecting the tuck and anchor.
The arrangement can affect the result on Warp. The two
unchanged copies check how much they disagree on fresh starts.

**What opens the scored comparison**

All three schedules passed 979 checks each in 40 suites.
The 62 focused checks and an independent read of all three
schedules also passed. This opened zero worlds.

| Role | Groups of four | Starts | Use |
| --- | ---: | ---: | --- |
| [Pilot](../../sdk/discovery/creature_front_response_route_v1.json) | 10 | 40 | Coverage and delivery |
| [First](../../sdk/discovery/creature_front_response_first_v1.json) | 20 | 80 | Two turns on each placement |
| [Second](../../sdk/discovery/creature_front_response_second_v1.json) | 20 | 80 | Two remaining turns |

The five brakes must stay quiet and hit their targets.
All 35 active starts must move and all 20 landing switches
must take effect before command 48. Each sign must change a
delivered velocity on at least one exact rear side. Require
independent pilot verification and use that same receipt for
both scored roles without changing source. Retain all
recordings, including invalid starts and every missed cue.

**Decision**

Run 1,440 commands and 7,200 solves per start, counting the
approach in the twelve seconds. From solve 6,901 to 7,200
require alignment of at least 0.95, at least three quarters
of reference height, spin at most 0.5 rad/s, all joints in
bounds, four distal contacts and no torso contact on every
solve. A joint crossing anywhere in the start vetoes credit.
Measure positive loads separately from contact presence.
Keep the first hold, longest hold, any loss and the terminal
hold. Separate an ending from an eligible win.

For attribution require exact inputs, state and motor words
up to the declared boundary, the prescribed load and geometry
checks and the first numerical motor difference at delivery.
Compare each sign with both unchanged copies and the signs
with each other. One sign needs eight identified wins over
the two exact rear sides, with eligible misses by both
copies and the opposite sign every time. The earlier controls
must hit the target and supply no eligible stand there. Any
loss of a valid stand against a copy or an earlier control
anywhere in the twenty groups vetoes a directional lead.
A vetoed control cannot establish superiority.

[Component 80](../../sdk/discovery/creature_comparison_component_v80.json) fixes the stop rules.
A lead still needs fresh confirmation. Prepared poses give
no evidence of entry after a disturbance or resumed walking.

### 2026-12-30. Checking front hip effort before the first four-foot load

Can a different foot placement reach the motors in time to
change the approach? Keep the recorded motion fixed first.
If either direction cannot change the effort, another physical
comparison on this cue would be hard to justify.

The [earlier correction](../../sdk/discovery/creature_rear_catch_result_v1.json)
had no effect on rear hip effort. Only one command saw four
feet. Flexing the knees at contact would have little time to
act. The [approach plan](../../sdk/discovery/creature_comparison_component_v78.json)
uses both front hips before contact. At the first upright
stance command with only the rear feet present, alignment
at least 0.985, pitch rate below -0.5 rad/s and pitch helping
alignment, add or subtract 1.2 rad/s on both front hip
proposals. Stop at the first missing condition. Use the
original slew, position, speed and effort limits throughout.

At a gain of 12 per second this changes the nominal target
angle by 0.1 rad. On a straight 350 mm leg this would move
the end by 34.94 mm forward or back and shorten vertical reach
by 1.75 mm. Those are geometric targets. The recorded
positions and reactions stay fixed throughout the calculation.

**Effect before solve 1,205**

After 5,447 checks, each reader tested 48 prescribed streams.
Both readers independently reconstructed 1,056 commands and
5,280 solves in the [original four-slot batch](../../sdk/discovery/creature_pitch_landing_result_v1.json).
Only program 1131 on body 1 in slot 244 supplied the
[measurements](../../sdk/discovery/creature_front_approach_result_v1.json) below. The active commands were
229 through 240. Each cell gives left and right values.

| Forefeet | First target change | First effort change | Changed targets | Effective changes | Effort impulse (N m s) |
| --- | --- | --- | --- | --- | --- |
| Forward | 1146 / 1146 | 1146 / 1146 | 59 / 59 | 59 / 59 | 0.631089 / 0.631075 |
| Backward | 1146 / 1146 | 1146 / 1146 | 59 / 59 | 59 / 59 | -0.633711 / -0.633725 |

The first two numeric columns are solve indices. Counts cover
solves 1 through 1,204. An effective change must exceed the
sum of both effort error bounds in the requested direction
after clipping. Impulses integrate the change in modeled
joint torque at the original velocities. Both directions
must move both hips for all five solves of the same active
command. Only the original command reached the simulator.

The first change came almost a tenth of a second before
contact, with both front feet still about 69 mm clear.
Commands 229 through 239 each had five effective solves
on both hips in both directions. Command 240 added four
before the first common load. Limiting the change per
command left different targets after the cue ended. The
forward difference lasted through command 244 and the
backward difference through 249. A physical trial would
therefore test the approach and some of the landing together.

**Original contact geometry**

| Solve | Left gap (mm) | Right gap (mm) | Loaded solids | Command pitch (rad/s) |
| ---: | ---: | ---: | --- | ---: |
| 1146 | 68.6647 | 68.7283 | 7, 9 | -1.25784 |
| 1200 | 6.0668 | 6.0707 | 7, 9 | -2.04064 |
| 1201 | 4.5713 | 4.5746 | 7, 9 | -2.11979 |
| 1204 | 0.0115 | 0.0132 | 7, 9 | -2.11979 |
| 1205 | -1.5325 | -1.5312 | 3, 5, 7, 9 | -2.11979 |
| 1206 | -2.8284 | -2.8276 | 3, 5, 7, 9 | -1.86177 |
| 1211 | -6.5538 | -6.5555 | 3, 5 | -0.87360 |
| 1214 | -7.2648 | -7.2678 | 3, 5 | -0.87360 |
| 1225 | -6.0380 | -6.0428 | 3, 5 | -0.24386 |

The gap uses the lower end of each front distal capsule
less its radius before the solve. Negative values indicate
overlap. Pitch is the local angular speed at the preceding
command boundary. Numbers in the load column identify solids
with positive vertical force in that solve. The front feet
are 3 and 5. The rear feet are 7 and 9.

Both signs merit a fresh comparison with two unchanged
copies and the four earlier controls. The impulses cannot tell us
which direction lands better. Check delivery on both sides
and keep every miss.

[Component 79](../../sdk/discovery/creature_comparison_component_v79.json) retains the two reconstructions.
The check gives no new movement, standing, recovery or
transfer result.

**When a speed warning can reach the controller**

The [warning times](../../sdk/discovery/creature_transfer_warning_result_v3.json)
come from the [same 64 transfer walks](../../sdk/discovery/creature_stride_transfer_result_v1.json).
Every row below contains two exposed bodies, both lateral
signs and two starts per combination. The sixteen pilot walks
stay outside this count. Use one Jolt build at a time for a
three-engine comparison.

Compare speed along the torso heading with its value 260
commands earlier on stride 187 and 360 earlier on opening 7.
Begin at command 520. Three consecutive losses above 0.20 m/s
give the first possible alarm at 522. Stop before the first
native tilt over 0.6 rad or after command 1,439. On stride
187 also stop after the third consecutive tilt above 0.20 rad,
counting from command 182. Report that angle on opening 7
without using it to stop the search. Read CPU MuJoCo vetoes
at 600 Hz and the other builds at 120 Hz.

| Build | Program | Before tilt | Tilt by 522 | Later tilt, silent | Alarm, no tilt | Quiet, no tilt |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| CPU MuJoCo | Opening 7 | 0 | 0 | 0 | 0 | 8 |
| CPU MuJoCo | Stride 187 | 0 | 0 | 0 | 4 | 4 |
| Rapier | Opening 7 | 0 | 0 | 0 | 0 | 8 |
| Rapier | Stride 187 | 8 | 0 | 0 | 0 | 0 |
| Stock Jolt | Opening 7 | 2 | 2 | 0 | 4 | 0 |
| Stock Jolt | Stride 187 | 0 | 2 | 0 | 6 | 0 |
| Instrumented Jolt | Opening 7 | 2 | 2 | 0 | 4 | 0 |
| Instrumented Jolt | Stride 187 | 0 | 2 | 0 | 6 | 0 |

**Timing by case**

Both copies agreed on the clocks and categories. Quiet
cases are omitted here. The Jolt rows apply separately to
both builds, whose timing and speed measurements agreed.
The tilt column gives the first veto at 120 Hz in these
cases. Time left runs from the warning to that veto.

| Build | Program | Body | Sign | Third angle | Last tested | Alarm | Tilt | Time left (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPU MuJoCo | Stride 187 | 2 | Negative | none | 1439 | 952 | none | none |
| CPU MuJoCo | Stride 187 | 2 | Positive | none | 1439 | 1213 | none | none |
| Rapier | Stride 187 | 2 | Negative | 1143 | 1143 | 1098 | 1163 | 0.5417 |
| Rapier | Stride 187 | 2 | Positive | 1144 | 1144 | 1098 | 1165 | 0.5583 |
| Rapier | Stride 187 | 4 | Negative | 1145 | 1145 | 1096 | 1172 | 0.6333 |
| Rapier | Stride 187 | 4 | Positive | 1146 | 1146 | 1096 | 1175 | 0.6583 |
| Each Jolt build | Opening 7 | 2 | Negative | 242 | 283 | none | 284 | none |
| Each Jolt build | Opening 7 | 2 | Positive | none | 1439 | 950 | none | none |
| Each Jolt build | Opening 7 | 4 | Negative | 784 | 878 | 588 | 879 | 2.4250 |
| Each Jolt build | Opening 7 | 4 | Positive | none | 1439 | 1137 | none | none |
| Each Jolt build | Stride 187 | 2 | Negative | 238 | 238 | none | 277 | none |
| Each Jolt build | Stride 187 | 2 | Positive | none | 1439 | 1280 | none | none |
| Each Jolt build | Stride 187 | 4 | Negative | none | 1439 | 1014 | none | none |
| Each Jolt build | Stride 187 | 4 | Positive | none | 1439 | 762 | none | none |

On Rapier, the speed alarm preceded tilt by 65 to 79
commands on all eight stride starts. On Jolt, body 2 with
the negative offset tipped before any speed comparison
on both programs. Its third angle reading left 39 commands
on stride 187 and 42 on opening 7. A timing margin
alone cannot show that the response would help.

On CPU MuJoCo all sixteen starts remained eligible, including
four with a warning. Rapier kept eight eligible openings and
eight missed strides. Instrumented Jolt kept four eligible
openings and six eligible strides. Stock Jolt retained four
and six unknown grades respectively, with effort unmeasured.
Both builds retained the same six misses. No body, sign and
program combination shared a category across all three
engines. Only stride 187 on body 2 with the positive offset
raised an alarm on all three. Each engine warned at a
different time.

**What this adds to the earlier warning check**

All 64 first speed alarms and third-angle times, including
absences, agree with the [earlier comparison](../../sdk/discovery/creature_cycle_transfer_result_v1.json).
That comparison measured time to the first veto. This one
uses excessive tilt as the deadline and compares matched
cases across builds. The two clocks differ on opening 7
with the negative offset on body 4. On both Jolt builds,
the alarm came at 588. A joint crossed its limit at 876,
three commands before excessive tilt at 879. The extra time
cannot count toward preventing the first failure.

The [early angle study](../../sdk/discovery/creature_jolt_following_result_v2.json)
already separated the eight early losses from 24 other starts
on the two Jolt builds through command 300. Two alternatives
[changed the motor targets](../../sdk/discovery/creature_return_diagnostics_result_v1.json)
on all eight warning inputs. One switches between the two
programs. The other chooses 109. Both need fresh motion tests
with the original program and the unaffected histories as
controls. Keep the earlier long Warp miss for 109.

**Verification history**

The first verifier stopped when the saved model identifiers
were text and its keys were integers. It wrote no comparison.
The next launch stopped at the command length check before
the first control. Keep the original receipts and the empty
attempt directory. Both new readers construct text keys.
The synthetic program omits an unused archive function.
Both reconstructions retain it.

After 936 checks, each reader verified 92,224 observations
and 92,160 replies. The first reproduced the original saved
table exactly. The second agreed independently under the
original tolerances. The test changed no command and leaves
all grades in force.

### 2026-12-30. Why the first restoration replay stopped

[Component 78](../../sdk/discovery/creature_comparison_component_v78.json) closes the
[first pilot](../../sdk/discovery/creature_wave_ramp_failure_v1.json) without a walking grade.
All six starts ran on body 2. Each supplied 1,560 commands
and 1,561 observations. No scored start ran.

The safety gate passed 1,571 checks across 63 suites and 768
adapter checks. The controller replay had reached the warning
on earlier inputs. The merge test used empty grades. Neither
exercised the first window score through the new reader.

**The missing call**

Four workers took the six starts in order, with every fourth
start going to the same worker. On each worker the first
window score called `windows` through the ramp replay module.
The module loaded the earlier reader but did not expose that
function. Each worker logged the same missing attribute and
returned zero bytes of scores. The serial path needs the same
function. The failure prevented the serial comparison.

| Retained work | Count | What the check established |
| --- | ---: | --- |
| Native starts | 6 | Every start reached the terminal observation |
| Files in the original inventory | 22,178 | All lengths and digests matched |
| Requests and journal entries | 9,366 each | Every clock and consumed reply matched |
| Command replies | 9,360 | Each named the correct request |
| Worker assignments | 2, 2, 1, 1 | Four first assignments failed and two remained queued |
| Scored starts | 0 of 24 | The failed reader blocked admission |

The [refusal review](../../sdk/discovery/creature_wave_ramp_replay_stop_result_v1.json) passed
1,047 controls. A forward and a backward reading agreed.
The original failed reader never completed its final binding
check. The separate diagnosis verified 1,667 source files
and 1,359 runtime files against the owner. The owner, four
workers and their coordinator retained their cleanup records.

**What to exercise before another start**

Use the public replay function on recorded input through
the actual caller. Check the 1,560-command pilot window
and the 520, 1,440, 1,800 and 2,160-command scores, including
a deliberately changed grade. Require agreement on the
reconstructed controls and reject crossed identities.
The existing six histories may test a repair. A fresh
declaration, safety gate and pilot still precede scoring.
Keep the original responses, order, thresholds and treatment
of every veto. This interruption gives no reason to change
either walking program.

**Next recovery comparison**

The [earlier rear hip calculation](../../sdk/discovery/creature_rear_catch_result_v1.json)
found no extra effort. Waiting to bend the legs until all four
feet touched would leave one command on that approach. Check
a different action before front contact. At the first upright
stance command with only both rear feet present, alignment
at least 0.985, pitch rate below -0.5 rad/s and pitch helping
alignment, add or subtract 1.2 rad/s on both front hip proposals.
Stop on first loss of the cue. Use the original slew and joint
guards. Require at least one common command with a numerical
target change and a change in modeled effort exceeding both
error bounds together on all five solves before 1,205, for
each direction on both hips. Recompute both proposals at
the recorded states on program 1131. The comparison can
motivate a fresh motion test. It cannot measure a new landing.

**Does the warning reach other engines in time?**

Apply the same speed comparison to the [earlier transfer](../../sdk/discovery/creature_stride_transfer_result_v1.json).
Keep both copies of each body, start and program on each
build. Recheck every request and reply link. Count the first
third consecutive loss over 0.20 m/s from command 520, with
a lag of 260 on stride 187 and 360 on opening 7. Use the
mass center velocity in the horizontal heading of the torso.

End the stride comparison on the original three-command
angle warning, including that command. On both programs
stop before the first recorded tilt veto or after command
1439. Separate tilts too early for any warning, later tilts
with and without a warning, and warnings without a tilt.
Distinguish same-case agreement from alarms at the same
time. Count Jolt once in each comparison across engines.
Stock Jolt still lacks an effort measurement. The check
cannot show how any of those walks would have changed.

### 2026-12-30. Does the 32-command wait protect the walk?

A walk that restores full amplitude at the warning can tip.
In the [earlier comparison](../../sdk/discovery/creature_wave_tail_result_v1.json)
all eight such returns tipped and six later crossed a knee
limit. A pause followed by a gradual return stayed eligible
on all eight and kept a lead over opening 7 through eighteen
seconds. That change combined two choices. The [new design](../../sdk/discovery/creature_wave_ramp_design_v1.json)
removes only the wait. Changing the warning or ramp length
as well would leave its contribution unclear.

**Same commands until the warning**

Use exposed bodies 2 and 4 and both signed starts in
condition 1. Acquire both signs for each program and
reverse program order for the second copy. Keep identical
observations up to each intended change. Opening 7 stays
on its original clock. Both other arms switch to stride
187 at command 181. From command 520, compare speed with
one stride earlier. The warning needs three consecutive
losses strictly above 0.2 m/s. Require the same warning
on the two stride arms between 522 and 1,343 inclusive.

| Program | At the warning | First full wave amplitude |
| --- | --- | --- |
| Opening 7 | Keep the original wave | Already active |
| Ramp | Begin the 64-command ramp | Offset 63 |
| Wait and ramp | Zero amplitude for 32 commands, then the same ramp | Offset 95 |

The wave phase keeps running. For ramp commands 1 through
64, divide the command number by 64 to obtain x. Multiply
wave amplitude by x squared times (3 minus 2x). Preserve the
previous velocities, stance, feedback, slew and joint limits.
Deliver at least one numerically different motor target on
the warning command. A difference in the sign of zero is
insufficient. Reconstruct both schedules from each original
input at the prescribed probes. If the warning never arrives,
restore the ordinary wave at command 1,440 and deny credit.
Never extend stride 187 beyond its defined interval.

**Delivery and scoring**

Each role passed 1,571 checks across 63 suites and 128
adapter checks per input. The separate replay reproduced
17,280 earlier commands and checked the two responses on four
warning inputs. The earlier and later ramp schedules gave
different numerical targets on motors 0, 2, 4, 5 and 6 for
all four inputs. That first difference came on command 1,098
on body 2 and 1,096 on body 4. The check refused the earlier
pilot as an input to the new scored run. These checks opened
no world.

| Role | Fresh starts | Commands per start | Use |
| --- | ---: | ---: | --- |
| Pilot on body 2 | 6 | 1,560 | Delivery and the first extra second |
| Scored on both bodies | 24 | 2,160 | Two copies per body, sign and arm |

Require the complete pilot, serial and partitioned agreement,
independent verification and a clean publication before
scoring. Use the [registered roles](../../sdk/discovery/creature_wave_ramp_v1.json)
and retain technical refusals separately from completed walks
with a tilt, a joint crossing or a loss of progress.

Keep the grades at 520 and 1,440 commands and score again at
1,800 and 2,160. For each endpoint require eligibility and
positive travel from the start and boundary 240. Forward
travel from 240 must beat both eligible copies of opening 7.
Also require progress from 96 commands after the warning to
1,440 and in each additional 360-command cycle. Require both
copies and full repeat agreement in all four units.

Only compare responses with matched progress at 520 and a
common eligible prefix. A preference requires delivery on
all 24 starts, persistence in every unit and a win on every
paired start. Either the other response has a motion veto
or both are eligible and the preferred walk goes strictly
farther at 2,160. Never assign a distance advantage to a
veto. A tie, mixed result or loss by both gives no preference.

**Independent historical comparison**

[Component 77](../../sdk/discovery/creature_comparison_component_v77.json)
binds the independent checks of both publications. For each
unchanged arm compare every command and all 2,161 boundary
states with the earlier walk. For the immediate full return
compare commands before the warning and observations through
the warning. Report the first different applied target,
motion and contact separately. Record the smallest lead and
any loss or regain after twelve seconds. A cue or historical
mismatch blocks attribution. A timing lead needs fresh
confirmation. These starts cannot settle sustained propulsion,
transfer to another engine or performance on new bodies.

### 2026-12-30. Rear hip effort when all four feet carried weight

The [original batch](../../sdk/discovery/creature_pitch_landing_result_v1.json)
included body 1, position 7, program 1131 at slot 244. In the
[earlier review](../../sdk/discovery/creature_landing_dwell_result_v1.json)
this was the only joint-clean near miss among 864 candidate
starts. The speed test failed on all six solves where all four
feet carried load. It passed at solve 1,214 after the rear
feet had lost support.

The proposed correction adds one fifth of signed body pitch
speed to the two rear hip velocity proposals, with the added
term limited to plus or minus 0.2 rad/s. Use the first upright
stance command with both rear feet present, both fronts
absent, alignment of at least 0.95, speed above 0.5 rad/s and
pitch helping alignment. Stop at the first loss of that cue.
Carry the proposed velocity history forward under the original
slew, velocity and joint limits. Evaluate both efforts using
the same measured joint velocities. This checks whether the
motors have room to apply the change.

The [analysis plan](../../sdk/discovery/creature_comparison_component_v75.json)
fixed the slot and the decision rule before this reading.
After 2,647 checks, each of two readers checked 40 prescribed
streams. Each reconstructed the same four original starts,
including 1,056 controller commands and 5,280 solver steps.
Only one start supplied the [measurements](../../sdk/discovery/creature_rear_catch_result_v1.json) below.

The speed limit was 0.5 rad/s. The other axes column combines
roll and yaw by their Euclidean norm. All rate columns use rad/s.
The last column gives the minimum reduction in pitch speed for
that solve, holding the other axes fixed. If their combined speed
exceeds the limit, stopping pitch alone is insufficient. At exactly
0.5 rad/s, only zero pitch can meet the limit. The decision also
requires a strict margin on the combined speed of those axes.

| Solve | Pitch | Other axes combined | Total speed | Required pitch reduction |
| ---: | ---: | ---: | ---: | ---: |
| 1205 | -1.861768 | 0.004232 | 1.861773 | 1.361786 |
| 1206 | -1.579704 | 0.003588 | 1.579708 | 1.079717 |
| 1207 | -1.333683 | 0.003046 | 1.333686 | 0.833692 |
| 1208 | -1.138128 | 0.002590 | 1.138131 | 0.638135 |
| 1209 | -0.988162 | 0.002202 | 0.988164 | 0.488166 |
| 1210 | -0.873598 | 0.001871 | 0.873600 | 0.373601 |

Pitch kept its sign and exceeded the combined speed on the
other axes at all six solves.

The following columns show the first solve with a different
target and the first with modeled effort opposing the original
pitch direction before solve 1,205. Both use the measured
state. Positive angular impulse means braking in that direction.

| Rear hip | First changed target | First opposing effort | Signed braking impulse (N m s) |
| --- | ---: | ---: | ---: |
| 4 | 846 | none | 0 |
| 6 | 846 | none | 0 |

The two changes sum to 0 N m s through solve 1,204.
The isolated torso estimate for solve 1,205 was 0.073843 N m s.
The full rule for a rear hip trial did not pass. Retain this check
and examine how to keep support through the load change.

The two original torque sensors differed by at most
0 N m. The largest difference
from the reconstructed torque was 1.9073e-6 N m.
It reached at most 1.141 percent
of the allowed error when each sample used its own bound.
Internal joint effort and measured external ground moment
remain separate. The calculation holds the observed motion
fixed and cannot predict new ground impulses.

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

[Component 76](../../sdk/discovery/creature_comparison_component_v76.json)
keeps the original movement, all six standing requirements
and the opposite roll for the next physical comparison.
No new world ran here. The calculation gives no standing,
recovery or transfer credit.

### 2026-12-30. Agreement on prepared landings across the three target engines

The three target engines repeated the same twelve prepared
landing gains selected on Warp. All 120 starts of the three
selected programs stayed within the joint limits. The torso
still carried load throughout the last 181 solves on body 19.
Neither body loaded all four feet together on any of those
solves. These drops leave the standing problem open.

The [design](../../sdk/discovery/creature_jolt_landing_design_v3.json)
kept two bodies, four starting positions and three variants.
The three variants use the same held leg targets after the
switch. Count these as three versions of one strategy. The [comparison](../../sdk/discovery/creature_jolt_landing_result_v3.json)
retains both fresh starts for every movement, including the
brake and each of the three unchanged strokes.

**Delivery before scoring**

Both roles ran the 2,737 checks on the
[same source](../../sdk/discovery/creature_comparison_component_v74.json) before simulation. Each role also tested every native packet with 90 checks before simulation.
All 16 pilot starts completed. The four brakes first loaded the
intended target, both repeated pairs matched, and all twelve
active starts moved their targets on time. The partitioned and
serial reconstructions agreed. Independent verification of the
pilot admitted the 56 scored starts. All completed.

| Pilot pose | Program | Switch command | First changed target | First differing solve | Matched |
| --- | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | 13 | 13 | 66 | Yes |
| 19 near | 1000 | 15 | 15 | 76 | Yes |
| 19 near | 1144 | 17 | 17 | 86 | Yes |
| 1 side | 1072 | 20 | 20 | 101 | Yes |
| 1 side | 1000 | 17 | 17 | 86 | Yes |
| 1 side | 1144 | 20 | 24 | 121 | Yes |

Commands start at zero. The first changed target is the first
different numerical velocity at float32 precision on the same
input. A signed zero alone does not count. The solve column
compares applied controls with the separately started original
stroke. Command k first applies on solve 5k + 1. These pilot
measurements check delivery and receive no score.

**The point that stopped the earlier pilots**

On the [previous plane](../../sdk/discovery/creature_jolt_floor_stop_result_v2.json),
the upper front left leg had an unloaded point on solve 20.
The distance of its normal from vertical was 0.00043417.
With body-pair contact reuse disabled the point was still
present and still unloaded. The distance fell to 0.000000028.
All 52 points in the new prefix met the same 0.00001 direction
limit. Both runs passed the floor height check.

The starting state and four brake commands matched. The ordered
point records first differed on solve 2. The moving bodies, hinges
and motor observations first differed on solve 19. Both runs
loaded only the torso on solves 19 and 20. No body had earlier
positive load. Both setting reads confirmed that the isolated
project requested fresh detection. Neither run identified which
internal collision branch produced the earlier error. The new
brake completed all 1,320 solves. Successful completion leaves
the separate shutdown path on refusal untested in a live start.

The table below compares delivery on the two ungraded positions.
The number in parentheses after a brake's first loaded solve
identifies the loaded body. Solid 1 is the torso and 8 is the
upper rear right leg. A response row gives the switch command
and first changed target. The three other responses matched
on both command indices across all three implementations.

| Input | CPU MuJoCo | Rapier | Jolt |
| --- | ---: | ---: | ---: |
| 19 near brake | 20 (1) | 20 (1) | 19 (1) |
| 19 near response 1144 | 18 / 18 | 18 / 18 | 17 / 17 |
| 1 side brake | 20 (8) | 20 (8) | 19 (8) |
| 1 side response 1072 | 21 / 21 | 21 / 21 | 20 / 20 |
| 1 side response 1000 | 18 / 18 | 18 / 18 | 17 / 17 |

**Late alignment**

The brake gave the highest control score on every placement
in every implementation. All 28 Jolt pairs repeated exactly.
Jolt's selected starts beat the strongest control by at least
0.35137 and improved by at least 0.15982 from solve 240.

The larger lead on body 1 came from the brake finishing much
lower. Jolt actually finished lower on every matched selected
start, by 0.02632 to 0.06352 compared with Rapier and 0.01453
to 0.03960 compared with CPU MuJoCo or Warp.

The table gives the range of final minima across selected
starts. For the same program and placement it also shows
the lowest repeat, the strongest brake and their difference.
Differences use the unrounded values. This descriptive check
leaves the rules and grades fixed.

| Implementation | Selected range | 1072 on body 1 near | Best brake there | Lead there |
| --- | ---: | ---: | ---: | ---: |
| Warp | 0.42825 to 0.47557 | 0.42825 | 0.23779 | 0.19046 |
| CPU MuJoCo | 0.42825 to 0.47557 | 0.42825 | 0.23778 | 0.19047 |
| Rapier | 0.44831 to 0.48754 | 0.45147 | 0.43076 | 0.02071 |
| Jolt | 0.38865 to 0.46104 | 0.39065 | 0.03728 | 0.35337 |

The next table covers all twelve Jolt decisions.

| Pose | Program | CPU credit | Rapier credit | Jolt minimum | Best control | Lead | Change from solve 240 | Clear | Pass | Credited |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | Yes | Yes | 0.46103 | 0.03658 | 0.42445 | 0.23564 | 2 | 2 | Yes |
| 19 near | 1000 | Yes | Yes | 0.46102 | 0.03658 | 0.42443 | 0.24044 | 2 | 2 | Yes |
| 19 near | 1144 | Yes | Yes | 0.46103 | 0.03658 | 0.42444 | 0.23309 | 2 | 2 | Yes |
| 19 side | 1072 | Yes | Yes | 0.46104 | 0.03558 | 0.42546 | 0.28959 | 2 | 2 | Yes |
| 19 side | 1000 | Yes | Yes | 0.46102 | 0.03558 | 0.42544 | 0.30190 | 2 | 2 | Yes |
| 19 side | 1144 | Yes | Yes | 0.46102 | 0.03558 | 0.42544 | 0.24520 | 2 | 2 | Yes |
| 1 near | 1072 | Yes | Yes | 0.39065 | 0.03728 | 0.35337 | 0.16497 | 2 | 2 | Yes |
| 1 near | 1000 | Yes | Yes | 0.38865 | 0.03728 | 0.35137 | 0.16472 | 2 | 2 | Yes |
| 1 near | 1144 | Yes | Yes | 0.38905 | 0.03728 | 0.35177 | 0.15982 | 2 | 2 | Yes |
| 1 side | 1072 | Yes | Yes | 0.39055 | 0.01645 | 0.37410 | 0.21632 | 2 | 2 | Yes |
| 1 side | 1000 | Yes | Yes | 0.39092 | 0.01645 | 0.37447 | 0.21396 | 2 | 2 | Yes |
| 1 side | 1144 | Yes | Yes | 0.39074 | 0.01645 | 0.37429 | 0.19606 | 2 | 2 | Yes |

The final minimum is the lowest vertical component of the torso
up axis on solves 1140 through 1320. One means upright.
The first two credit columns are the earlier decisions for the same placement and movement.
The remaining columns describe Jolt. Lead and change show the smaller value on two starts.
Lead uses the highest final minimum of the eight same-pose
controls, including those with vetoes. Change compares each
start's final minimum with its alignment at solve 240.

Clear counts starts without a veto. For Pass, the minimum gain
from the starting orientation must be positive and beat the
better brake on each of two windows, solves 120 to 240 and
240 to 1320 inclusive. Lead and change must both be positive.
A credited case needs both starts to pass, matching repeats
on all seven arms at that pose and both interventions
identified. The unrounded margin must exceed 0.00001.
Near and side denote the 1.45 radian and exact side starts on
the indicated body. The number in the Pose column identifies the body.

**When the histories separated**

The [Jolt, Rapier, CPU and Warp comparison](../../sdk/discovery/creature_jolt_comparison_result_v3.json)
passed 6,205 checks. Two readings reconstructed
78,144 commands and 390,720 solves each. The pilots are excluded.

Each reading matched 368 pairs from 296 scored histories.
Jolt reported contacts from solve 1 in all 56 starts. The first
positive vertical load arrived on solve 19 in 40 and on solve
20 in 16. In every active pair the motor targets first differed
by over 0.001 rad/s on solve 6, before that first load.

The earlier implementations agreed on the command indices of
the switch and response in all twelve cases. Jolt switched
one command sooner on seven. The target changed one command
sooner on six. In the seventh case, program 1144 on body 19 at
exact side, Jolt switched at 22 and the others at 23. All four
first changed their target at 24. The table below compares
the full command histories, including the original strokes.

| First disagreement | Warp (256) | CPU MuJoCo (56) | Rapier (56) |
| --- | ---: | ---: | ---: |
| Motor target value | 192 (1 to 6) | 48 (1 to 6) | 48 (1 to 6) |
| Motor target over 0.001 rad/s | 192 (6) | 48 (6) | 48 (6) |
| Floor contact set | 256 (1) | 56 (1) | 56 (1) |
| Bodies with positive vertical load | 256 (19 to 20) | 56 (19 to 20) | 56 (19 to 320) |
| Joint angle over 0.001 rad | 256 (10 to 20) | 56 (10 to 20) | 56 (14 to 22) |
| Torso up component over 0.00001 | 256 (1 to 19) | 56 (1 to 19) | 56 (2 to 20) |
| Joints beyond their limits | 72 (277 to 607) | 16 (277 to 461) | 18 (277 to 699) |

Each column compares Jolt with the named host on matching
inputs. Each entry gives the number of pairs that differed
and, in parentheses, the earliest and latest first disagreement.
A single step means every first disagreement fell on that
step. Each step lasts 1/600 second. The two target rows use
binary32 values and ignore the sign of zero. The thresholds
use strict absolute differences. The load row compares which
solids carried positive vertical load in each host's own reading.
Impulse and force magnitudes stay separate.

Each earlier Warp repetition contributes a pair for each matching
new start. For each target engine, pair the same copy of each
assignment. Reusing histories in these comparisons leaves the
decision at twelve cases.

Each pair of implementations uses the same twelve cases. For each target engine, credit requires both fresh starts
to pass, identified changes to the targets and agreement
between repeats on every arm. Warp's count uses the four earlier
finishes for each selected movement.
All twelve were selected for that result.

| Left | Right | Both | Left only | Right only | Neither |
| --- | --- | ---: | ---: | ---: | ---: |
| Warp | CPU MuJoCo | 12 | 0 | 0 | 0 |
| Warp | Rapier | 12 | 0 | 0 | 0 |
| Warp | Jolt | 12 | 0 | 0 | 0 |
| CPU MuJoCo | Rapier | 12 | 0 | 0 | 0 |
| CPU MuJoCo | Jolt | 12 | 0 | 0 | 0 |
| Rapier | Jolt | 12 | 0 | 0 | 0 |

**Joint limits on the scored starts**

| Host | Controls with a crossing | Selected starts with a crossing |
| --- | ---: | ---: |
| Warp | 36/80 | 0/48 |
| CPU MuJoCo | 16/32 | 0/24 |
| Rapier | 18/32 | 0/24 |
| Jolt | 14/32 | 0/24 |

The table below lists every placement and program where the
hosts differed on whether a joint crossed a limit, or repeats
split. The number after each fraction is the first offending
solve. Different first solves are shown together. Earlier
and later crossings count once per start in these fractions.

| Placement | Program | Warp | CPU MuJoCo | Rapier | Jolt |
| --- | --- | --- | --- | --- | --- |
| 1 side | 141 | 4/4 at 461 | 2/2 at 461 | 2/2 at 699 | 0/2 |
| 1 side | 222 | 4/4 at 607 | 0/2 | 2/2 at 661 | 0/2 |

**Vertical impulse check in Jolt**

Subtract gravity from the change in vertical momentum, then
subtract the recorded ground impulse. A signed sum can hide
opposing errors. The peak column shows the largest absolute
difference in one solve. All three measurements use N s.
They have no performance cutoff.

| Starts | Solves | Ground impulse | Signed difference | Peak | Solve |
| --- | ---: | ---: | ---: | ---: | ---: |
| 16 pilot | 21,120 | 1625.67 | -1.122e-4 | 1.653e-6 | 1082 |
| 56 scored | 73,920 | 5689.63 | -3.989e-4 | 1.781e-6 | 1240 |

Of 444,942 recorded points in the panel, 82
had a negative vertical component on the moving side.
All 73,920 solves had recorded points. The mean absolute
difference was 4.243e-8 N s. The largest
offset between a later detection frame and the preceding
body reading was 0 m at the origin and 0 in
a basis entry. Continuous collision detection was active on
0 solves. The energy record was incomplete on
0 solves. These counts can overlap.

**What carried the load late in the drop**

| Host | Programs | Starts | Solves | Torso seen | Torso loaded | Any upper | Four distal | Distal only | Exactly four | No load |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Warp | selected | 48 | 8688 | 4344 | 4344 | 4344 | 0 | 0 | 0 | 0 |
| Warp | controls | 80 | 14480 | 11420 | 11420 | 2896 | 0 | 0 | 0 | 164 |
| CPU MuJoCo | selected | 24 | 4344 | 2172 | 2172 | 2172 | 0 | 0 | 0 | 0 |
| CPU MuJoCo | controls | 32 | 5792 | 4990 | 4990 | 724 | 0 | 0 | 0 | 78 |
| Rapier | selected | 24 | 4344 | 2172 | 2172 | 2172 | 0 | 0 | 0 | 0 |
| Rapier | controls | 32 | 5792 | 5068 | 5068 | 654 | 0 | 70 | 0 | 0 |
| Jolt | selected | 24 | 4344 | 4344 | 2172 | 836 | 0 | 1316 | 0 | 20 |
| Jolt | controls | 32 | 5792 | 5792 | 5068 | 724 | 0 | 0 | 0 | 0 |

Each start contributes 181 solves. The selected group includes
every start of programs 1072, 1000 and 1144. Controls include
the brake and all three unchanged strokes, including vetoes.
Torso seen counts contact reports. A load requires a positive
vertical reaction on that solid. Four distal allows additional
loads. Distal only allows one to four distal links with no
other load. Exactly four requires all four distal links with no
other load. Counts can overlap. Repeated samples within a start
describe its motion. They give no extra votes or standing credit.

**Interpretation**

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

### 2026-12-30. A prepared Jolt drop with fresh contact detection

The [two earlier brakes](../../sdk/discovery/creature_jolt_floor_stop_result_v2.json)
stopped on a point whose measured direction followed the leg's
rotation. The [new test](../../sdk/discovery/creature_jolt_landing_design_v3.json)
keeps the plane at Y=0. The isolated project requests fresh
contact detection by disabling the body-pair contact cache at
startup. This setting can change contact timing, forces, cost
and motion. Speculative contacts and warm starting remain
available. Results apply only to this configuration.

Pin the exact project bytes and check the declared and effective
values before viewport creation and at reset. Both reads must
show a present setting with two Boolean false values. A change
in the working project or another experiment is outside this
test. Neither read can establish the engine's internal history.

Both readers keep every reported contact. The floor height
and the direction error must each stay within 0.00001, even
at a point with no impulse. A refused exchange stops solving
before another command. It follows the same bounded removal
and empty-space shutdown path as completion, exits with failure
and cannot emit a result. The synthetic checks exercise this
distinction. They cannot demonstrate a successful native exit.

| Check before freezing the source | Observed |
| --- | --- |
| Independent input comparison | 16 pilot and 56 scored probes match the earlier plane inputs after restoring identifiers and schema |
| Earlier admissions | Both invalid Jolt pilots and the earlier host approvals refused |
| Decisions reconstructed on retained states | 33,792 on Warp and 19,008 each on CPU MuJoCo and Rapier |
| Software checks per schedule | 2,737 across 100 suites, including 158 for the prepared Jolt route |
| Adapter checks per input | 90 including 12 on settings and 9 on exchange boundaries |
| Adapter totals | 1,440 for the pilot and 5,040 for the scored schedule |

For the ungraded brake on body 19, compare the first 20 solves
with the earlier plane attempt. Check the four commands and
record the first differences in contact, load, body, joint
and motor observations. Report the upper front left leg's
direction error and impulse on solve 20 or its absence.

[Component 74](../../sdk/discovery/creature_comparison_component_v74.json)
and the [plan](../../sdk/discovery/creature_jolt_landing_v3.json)
require all 16 pilot entries, the serial read, four replay
partitions and independent verification on the same source.
Only then can 56 scored starts test the twelve matched gains
and sixteen controls. Both fresh copies count. Keep each veto,
contact history and first change in motion. This decision
opened no physical world.

### 2026-12-30. The same Jolt direction failure on two floors

Changing the box to an analytical plane left the first Jolt
brake invalid. The [plane pilot](../../sdk/discovery/creature_jolt_floor_stop_result_v2.json)
passed 2,721 safety checks and 1,104 adapter checks. On body 19,
the upper front left leg again reported an unloaded point with a
direction outside the original limit of 0.00001 on solve 20.
Both pilots stopped before any selected movement. Each left
15 pilot entries and 56 scored starts unopened.

The [declared comparison](../../sdk/discovery/creature_jolt_landing_design_v2.json)
covers the first 20 solves. The initial moving bodies, joints,
motors and four brake commands matched exactly. The ordered point
records differed on solve 1. Body, joint and motor observations
first differed on solve 19. The sets of loaded bodies agreed
throughout. Both runs reported 40 torso points and 12 leg points.
Only the torso had positive vertical impulse, once on each of
solves 19 and 20. Every reported floor height passed.

| Measurement | [Box](../../sdk/discovery/creature_jolt_floor_stop_result_v1.json) | Plane |
| --- | ---: | ---: |
| First footprint error from the projected torso corner in metres | 0.0000004979 | 0.0000000500 |
| Vertical impulse on solve 19 in N s | 0.35133 | 0.35151 |
| Vertical impulse on solve 20 in N s | 0.82108 | 0.82081 |
| Distance of the failed direction from vertical | 0.00043384 | 0.00043417 |
| Distance from the direction predicted by the leg rotation | 0.0000000320 | 0.0000000381 |
| Distance of the torso direction from its rotation prediction | 0.00019628 | 0.00019634 |

We added the last two comparisons after seeing the failures.
Jolt can [store a direction in the second body's frame](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/Constraints/ContactConstraintManager.cpp#L964-L972)
and [carry it through that body's rotation](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/Constraints/ContactConstraintManager.cpp#L730-L850).
Here the floor was first and the moving body second. We expressed
the measured direction at solve 19 in the moving frame, then
rotated it back to world space with the detection axes at solve 20.
The leg prediction was close on both floors. The torso direction
stayed much closer to vertical. The record also includes solve 18,
the other earlier pose within the [default distance and angle bounds](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/jolt_project_settings.cpp#L47-L89).
Neither recording identifies an internal cache hit or which
earlier pose supplied a cached value.

The plane child also logged a [free-object count assertion](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Core/FixedSizeFreeList.inl#L8-L16)
during shutdown. Process containment passed. The affected object
and the cause remain unknown. Keep the raw error and check early
shutdown separately from normal completion. After 1,215 synthetic
checks, the two retrospective reads agreed on the plane refusal,
the 160 measured motor applications and the two contact histories.
[Component 73](../../sdk/discovery/creature_comparison_component_v73.json)
keeps both pilots invalid.

The next comparison keeps the plane and disables body-pair contact
reuse in the isolated project before startup. Godot [copies the setting into each space](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/spaces/jolt_space_3d.cpp#L109-L128).
This [bypasses the reuse branch](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/PhysicsSystem.cpp#L964-L985) and may change
contact times, loads, cost and motion. Keep all checks, including
unloaded points, and require a fresh pilot before scoring.

### 2026-12-30. A level plane for the prepared Jolt drop

The [first Jolt pilot](../../sdk/discovery/creature_jolt_floor_stop_result_v1.json)
ended on an unloaded direction at solve 20. Filtering out that
point would change the test after observation. This
[successor](../../sdk/discovery/creature_jolt_landing_design_v2.json)
changes the ground in the prepared route only. The finite box
is replaced by a plane facing up at Y=0. All nine moving solids
keep their original dimensions and margins. A different ground
shape can change the timing and size of the impulses. The old
brake is excluded from all movement comparisons.

Both readers check the measured plane equation and all entries
of the static body and shape transforms. At each reported
contact, reconstruct both witnesses in their detection frames.
The floor height and the Euclidean distance of the moving normal
from up must each be within 0.00001 in their original units.
An unloaded point still has to pass. Keep the signed vertical
impulse once on the moving side and sum by solid. The first
positive footprint has the same 0.00005 m horizontal limit and
signed arm requirement as before.

The first local draft passed 142 focused checks. An indentation
error in the separate replay program stopped compilation before
its owner launched. Moving the helper to module scope changed
the program digest and its dependent bindings. The earlier
receipt and draft checksums stay separate. All figures below
use the corrected source and fresh verification identifiers.

| Check before freezing the source | Observed |
| --- | --- |
| Independent input comparison | All 16 pilot and 56 scored probe packets matched the retained inputs after restoring their original identifiers and schema |
| Earlier admission records | The interrupted Jolt receipt and the earlier host approvals could not admit these starts |
| Earlier decisions checked on their recorded states | 33,792 on Warp and 19,008 each on CPU MuJoCo and Rapier |
| Software checks per schedule | 2,721 across 100 suites, including 142 for the metered route |
| Adapter checks per input | 69, including nine on the plane without creating a test body |
| Totals across input checks | 1,104 for the pilot and 3,864 for the scored schedule |

The [plan](../../sdk/discovery/creature_jolt_landing_v2.json)
retains the four exposed placements and seven programs, with
two fresh starts per combination. The 16 ungraded starts must
first establish setup, delivery, switching, repeat and replay
agreement. Compare four independent replay partitions with the
serial read and require the separate reader on the same source.
Withhold the entire panel on a failed pilot.

For the ungraded brake on body 19, compare only the first 20
solves against the interrupted record. Keep changes in the order
of contacts separate from changes in load and motion. Count
height and direction failures at every point and match the four
command vectors. This diagnostic cannot grant any credit.

Each of the twelve comparisons needs both fresh copies under
the same load, joint, command and alignment rules. Preserve
each failure. Record the first difference in motor commands,
contact, load and motion. Keep the contact and load histories
for solves 1,140 through 1,320 as descriptive evidence. They
carry no new threshold. [Component 72](../../sdk/discovery/creature_comparison_component_v72.json)
binds both schedules and both later comparison readers. No
physical start contributed to this decision.

### 2026-12-30. Why the first Jolt pilot stopped at the floor check

The [first metered pilot](../../sdk/discovery/creature_jolt_floor_stop_result_v1.json)
passed 2,711 safety checks and 960 adapter checks. The brake
on body 19 consumed four replies. Evaluation stopped during
the fifth request, before a fifth command. All 160 motor
applications through solve 20 matched the commanded brake.

| Measurement on the retained start | Result |
| --- | --- |
| Reported points | 40 on the torso and 12 on the upper front left leg |
| Positive vertical impulse | Two torso points, 0.35133 N s on solve 19 and 0.82108 N s on solve 20 |
| First loaded footprint | 0.0000004979 m from a projected torso corner, signed arm 0.006216021 m |
| Largest absolute floor height | 0.0000004843 m, below the 0.00001 m limit |
| Direction failures | One unloaded point on the upper front left leg, solve 20 |

At the failed point the moving witness was 0.015777 m above
the floor and its partner was about 0.000000142 m below it.
The measured normal on the moving side was about
(0.00008051, 0.99999988, 0.00042630). Its Euclidean distance
from up was 0.00043384, above the
[original limit](../../sdk/discovery/creature_jolt_landing_design_v1.json)
of 0.00001. Zero impulse removes this point from positive load.
It still counts in the check on every reported direction.

After 1,171 synthetic checks, both retrospective reads agreed on
the first refusal and the full point record. This locates the
failed measurement. The cause remains open. The original start
is invalid and cannot be graded. [Component 71](../../sdk/discovery/creature_comparison_component_v71.json)
preserves that start, 15 unstarted pilot entries and 56 withheld
scored starts.

Use a level plane under fresh identities, keep every limit and
check its transform in both readers. A plane changes collision
geometry and can change contact times, impulses and movement.
Repeat the pilot before any comparison.

### 2026-12-30. Detection and solved contact in Jolt

[Component 70](../../sdk/discovery/creature_comparison_component_v70.json)
carries the same three leg placements, brake and three opening
strokes to [Jolt](../../sdk/discovery/creature_jolt_landing_design_v1.json).
Compare each program with its own unchanged stroke on the
same observation and with the corresponding fresh start.
Switch detection and the first changed motor target can occur
on different commands. Preserve both times.

The contact point in the [instrumented scene](../../sdk/discovery/creature_jolt_landing.gd)
belongs to the frame where Jolt detected the contact. The
body can have moved by the time a reader sees it. Reconstruct
each point in its own recorded frame and match its clock to
the solved impulse. Check axis lengths, orthogonality and
handedness even when a point has a zero local coordinate. Preserve both sides and check that their
impulses oppose each other. Sum the signed vertical component
on the moving side for each body, including friction. Count
only positive body totals as load. Keep zero and negative
measurements in the record.

Keep the space inactive until the first command. Start the eight
motor clocks, nine body callbacks and space counter together.
Require one complete sample per step, even on steps without
contact. Record per-step effort and the difference between
measured momentum change and the sum of gravity and ground
impulse. Keep the timing differences, incomplete energy records
and continuous collision detection activity visible. These
diagnostics have no performance cutoff.

On solves 1140 through 1320, retain separate sets for reported
floor contact and positive vertical reaction on each solid.
Count how often the torso or any upper link still carries a
load. Check whether all four distal links carry load together
and whether they alone do so. Keep controls separate from the
three selected programs. Every repeat stays in these counts,
including vetoes. These are observations within a drop. They
cannot turn an alignment gain into standing.

Record the metered Jolt binary, launcher, controller and isolated
project separately. Check them against both earlier schedules.
The identity probes run at 120 Hz without creating a robot.
The planned drop uses one control command for five consecutive
600 Hz solves. The shared Rapier checker has its own digest.

Two local checks first failed during preparation. One test
command used the stride build instead of the declared drop
controller. The other compared a fixed Rapier declaration
against a directory that had gained eleven Python modules.
Both issues were resolved before either schedule started.

The [Rapier test](../../sdk/discovery/test_creature_rapier_landing.py)
checks the digest of the original declaration and the names
of the 1,415 Python modules in the discovery directory at
`b5266b49`. Both readers must refuse that declaration in the
expanded checkout. A separate test fixture adds the new names
and clears its runtime binding before constructing the packets.
No recorded declaration or admission rule changed. All 305
local checks passed on the revised sources.

One start lasts 2.2 seconds. Each of 264 commands covers five
steps. Solve 240 belongs to both earlier windows. The last
floor is the lowest upright alignment from solve 1140 through
1320, including both endpoints. Use the strongest brake on
each earlier window and the best of eight controls for the
last floor. Keep every control even if it fails a separate
check. Apply the same strict margins and all joint limits.

The [previous comparison](../../sdk/discovery/creature_rapier_landing_result_v2.json)
supplies history for a comparison on the same cases. Its pilot
cannot authorize a Jolt start. The new pilot uses all seven
arms and one additional brake on each of two poses. Both
brake pairs must repeat and all six switches must change a
delivered command in time. The movement need not improve for
the pilot to pass. Keep all pilot observations out of scoring.

Score both fresh copies of each program on four prepared starts.
The twelve pose and program combinations use only two bodies.
A repeat checks consistency. It adds no new anatomy. Inspect
the earliest disagreement before changing any movement. Equal
outcomes on this panel would leave engine equivalence and
unassisted standing unresolved.

### 2026-12-29. The prepared landing in Rapier and both MuJoCo implementations

Rapier repeated all twelve improvements seen in CPU MuJoCo
and Warp. All three movements passed twice on each of four
starting positions. The smallest lead over the best control
was 0.02071 on body 1 near side. A minimum near 0.45 on a
scale where one means upright still leaves a large tilt.

The [design](../../sdk/discovery/creature_rapier_landing_design_v2.json)
kept two bodies, four starting positions and three variants.
The three variants use the same held leg targets after the
switch. Count these as three versions of one strategy. The [comparison](../../sdk/discovery/creature_rapier_landing_result_v2.json)
retains both fresh starts for every movement, including the
brake and each of the three unchanged strokes.

**Delivery before scoring**

Both roles ran the 2,579 checks on the
[same source](../../sdk/discovery/creature_comparison_component_v68.json) before simulation. Each role also tested every native packet with 74 checks before simulation.
All 16 pilot starts completed. The four brakes first loaded the
intended target, both repeated pairs matched, and all twelve
active starts moved their targets on time. The partitioned and
serial reconstructions agreed. Independent verification of the
pilot admitted the 56 scored starts. All completed.

| Pilot pose | Program | Switch command | First changed target | First differing solve | Matched |
| --- | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | 13 | 13 | 66 | Yes |
| 19 near | 1000 | 15 | 15 | 76 | Yes |
| 19 near | 1144 | 18 | 18 | 91 | Yes |
| 1 side | 1072 | 21 | 21 | 106 | Yes |
| 1 side | 1000 | 18 | 18 | 91 | Yes |
| 1 side | 1144 | 20 | 24 | 121 | Yes |

Commands start at zero. The first changed target is the first
different numerical velocity at float32 precision on the same
input. A signed zero alone does not count. The solve column
compares applied controls with the separately started original
stroke. Command k first applies on solve 5k + 1. These pilot
measurements check delivery and receive no score.

**Late alignment**

All 28 pairs repeated exactly. The selected starts cleared
every joint limit check. Eighteen of 32 controls crossed a
limit, for 162 solves in total. We kept all eight controls
per position. Both brake copies tied for best control on
every position, in both CPU MuJoCo and Rapier.

The lead depended heavily on the brake. On body 1 near side,
the brake in Rapier finished 0.19298 higher than in CPU
MuJoCo. The three selected movements finished only 0.02322
to 0.02392 higher. The table compares the smallest lead among
the three programs in each host. It describes the recorded
scores after the decision.

| Placement | CPU brake | Rapier brake | CPU smallest lead | Rapier smallest lead |
| --- | ---: | ---: | ---: | ---: |
| 19 near | 0.11405 | 0.10746 | 0.36151 | 0.37998 |
| 19 side | 0.06872 | 0.09315 | 0.40685 | 0.39418 |
| 1 near | 0.23778 | 0.43076 | 0.19047 | 0.02071 |
| 1 side | 0.14222 | 0.33279 | 0.28603 | 0.11552 |

The next table gives the full result by program.

| Pose | Program | Warp minimum | CPU minimum | Rapier minimum | Best control | Lead | Change from solve 240 | Clear | Pass | Credited |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | 0.47557 | 0.47557 | 0.48754 | 0.10746 | 0.38009 | 0.26778 | 2 | 2 | Yes |
| 19 near | 1000 | 0.47557 | 0.47557 | 0.48744 | 0.10746 | 0.37998 | 0.27164 | 2 | 2 | Yes |
| 19 near | 1144 | 0.47557 | 0.47557 | 0.48747 | 0.10746 | 0.38001 | 0.25875 | 2 | 2 | Yes |
| 19 side | 1072 | 0.47557 | 0.47557 | 0.48744 | 0.09315 | 0.39428 | 0.32728 | 2 | 2 | Yes |
| 19 side | 1000 | 0.47557 | 0.47557 | 0.48734 | 0.09315 | 0.39418 | 0.33066 | 2 | 2 | Yes |
| 19 side | 1144 | 0.47557 | 0.47557 | 0.48738 | 0.09315 | 0.39423 | 0.29219 | 2 | 2 | Yes |
| 1 near | 1072 | 0.42825 | 0.42825 | 0.45147 | 0.43076 | 0.02071 | 0.21203 | 2 | 2 | Yes |
| 1 near | 1000 | 0.42825 | 0.42825 | 0.45217 | 0.43076 | 0.02141 | 0.21225 | 2 | 2 | Yes |
| 1 near | 1144 | 0.42825 | 0.42825 | 0.45199 | 0.43076 | 0.02123 | 0.20462 | 2 | 2 | Yes |
| 1 side | 1072 | 0.42825 | 0.42825 | 0.44831 | 0.33279 | 0.11552 | 0.25475 | 2 | 2 | Yes |
| 1 side | 1000 | 0.42825 | 0.42825 | 0.44967 | 0.33279 | 0.11688 | 0.23921 | 2 | 2 | Yes |
| 1 side | 1144 | 0.42825 | 0.42825 | 0.44851 | 0.33279 | 0.11572 | 0.23585 | 2 | 2 | Yes |

The final minimum is the lowest vertical component of the torso
up axis on solves 1140 through 1320. One means upright.
The Warp column uses four starts. CPU and Rapier use two each.
The remaining columns describe Rapier. Lead and change show the smaller value on two starts.
Lead uses the highest final minimum of the eight same-pose
controls, including those with vetoes. Change compares each
start's final minimum with its alignment at solve 240.

Clear counts starts without a veto. For Pass, the minimum gain
from the starting orientation must be positive and beat the
better brake on each of two windows, solves 120 to 240 and
240 to 1320 inclusive. Lead and change must both be positive.
A credited case needs both starts to pass, matching repeats
on all seven arms at that pose and both interventions
identified. The unrounded margin must exceed 0.00001.
Near and side denote the 1.45 radian and exact side starts on
the indicated body. The number in the Pose column identifies the body.

**When the histories separated**

The [Rapier, CPU and Warp comparison](../../sdk/discovery/creature_rapier_comparison_result_v2.json)
passed 5,575 checks. Two readings reconstructed
63,360 commands and 316,800 solves each. The pilots are excluded.

On body 1 near side, both brake targets stayed identical
across the builds. Rapier reported a floor point on the rear
right upper link at solve 16. CPU first reported contact at
20. Both first carried positive load at 20. On solve 87
Rapier also loaded the rear left distal link while CPU still
loaded only the rear right upper link. The gap in their late
brake minima was larger than any gap for the selected programs.

All 48 active Rapier and CPU pairs first differed in their
motor targets at solve 6, before either build reported floor
contact. At that solve the largest absolute difference across
eight motors ranged from 0.00182 to 0.00200 rad/s across the
pairs. The first positive load differed in 10 of 24 selected
CPU pairs and 40 of 96 selected Warp pairs. Every selected
pair still agreed on the switch and the command where its
effect began. No timing comparison isolates a cause.

The new floor also passed the original contact checks. On the
same ungraded body 19 brake, the
[earlier slab](../../sdk/discovery/creature_rapier_floor_stop_result_v1.json)
failed the normal check on 83 of 5,812 selected points. The
half-space passed on all 4,680. The first recorded points
differed at solve 16. Body, joint and motor readings first
differed at 20. This retrospective check adds no score. The
earlier pilot remains invalid and its 56 starts stayed withheld.

| First disagreement | Warp (256) | CPU MuJoCo (56) |
| --- | ---: | ---: |
| Motor target value | 192 (6) | 48 (6) |
| Motor target over 0.001 rad/s | 192 (6) | 48 (6) |
| Floor contact set | 256 (16 to 17) | 56 (16 to 17) |
| Bodies with positive vertical load | 256 (19 to 347) | 56 (19 to 347) |
| Joint angle over 0.001 rad | 256 (20 to 21) | 56 (20 to 21) |
| Torso up component over 0.00001 | 256 (2 to 20) | 56 (2 to 20) |
| Joints beyond their limits | 72 (282 to 607) | 18 (282 to 661) |

Each column compares Rapier with the named host on matching
inputs. Each entry gives the number of pairs that differed
and, in parentheses, the earliest and latest first disagreement.
A single step means every first disagreement fell on that
step. Each step lasts 1/600 second. The two target rows use
binary32 values and ignore the sign of zero. The thresholds
use strict absolute differences. The load row compares which
solids carried positive vertical load in each host's own reading.
Impulse and force magnitudes stay separate.

Each earlier Warp repetition contributes a pair for each matching
new start. For each target engine, pair the same copy of each
assignment. Reusing histories in these comparisons leaves the
decision at twelve cases.

Each pair of implementations uses the same twelve cases. A case
needs both fresh starts to pass, matched onsets and repeat
agreement on every arm. Warp's count uses the four earlier
finishes for each selected movement.
All twelve were selected for that result.

| Left | Right | Both | Left only | Right only | Neither |
| --- | --- | ---: | ---: | ---: | ---: |
| Warp | CPU MuJoCo | 12 | 0 | 0 | 0 |
| Warp | Rapier | 12 | 0 | 0 | 0 |
| CPU MuJoCo | Rapier | 12 | 0 | 0 | 0 |

**Joint limits on the scored starts**

| Host | Controls with a crossing | Selected starts with a crossing |
| --- | ---: | ---: |
| Warp | 36/80 | 0/48 |
| CPU MuJoCo | 16/32 | 0/24 |
| Rapier | 18/32 | 0/24 |

The table below lists every placement and program where the
hosts differed on whether a joint crossed a limit, or repeats
split. The number after each fraction is the first offending
solve. Different first solves are shown together. Earlier
and later crossings count once per start in these fractions.

| Placement | Program | Warp | CPU MuJoCo | Rapier |
| --- | --- | --- | --- | --- |
| 1 side | 222 | 4/4 at 607 | 0/2 | 2/2 at 661 |

**Vertical impulse check in Rapier**

Subtract gravity from the change in vertical momentum, then
subtract the recorded ground impulse. A signed sum can hide
opposing errors. The peak column shows the largest absolute
difference in one solve. All three measurements use N s.
They have no performance cutoff.

| Starts | Solves | Ground impulse | Signed difference | Peak | Solve |
| --- | ---: | ---: | ---: | ---: | ---: |
| 16 pilot | 21,120 | 1623.57 | 0.00111509 | 1.358e-5 | 1040 |
| 56 scored | 73,920 | 5683.83 | 0.00410384 | 1.358e-5 | 1040 |

Across the scored starts the solver selected 223,740
of 223,740 reported points. Subtracting the incoming
multiplier left a positive weight on 197,986 points,
including 1,354 with a positive gap. No positive last
multiplier was hidden by equal accumulated and incoming
values at the reporting precision.
Adding the last multiplier again
would count the same contribution twice.

**Interpretation**

The landing gain held across these three implementations.
The motions differed before impact and the control margins
varied by body. Measure the same cases on metered Jolt and
check whether any late improvement still relies on the torso
or upper links bearing weight. Keep standing and entry after
a disturbance separate.

### 2026-12-29. A level plane for the second Rapier landing pilot

The [first pilot](../../sdk/discovery/creature_rapier_floor_stop_result_v1.json)
stopped on a floor direction at solve 93. To test a different
floor, the [second design](../../sdk/discovery/creature_rapier_landing_design_v2.json)
uses an upward half-space on the same fixed parent. Height,
material, collision groups and the checks on every selected
contact stay the same. The walking adapter keeps its floor.

The probes placed the front right lower leg at the recorded
poses just before the first refusal, the largest height error
and the largest direction error. Each query began with a fresh
contact manifold. It used a prediction distance of 5 mm to
include the positive gap at solve 241. Simulation keeps its
own prediction distance. Direction error is the largest absolute
component of the difference from vertical.

| Solve | First shape | Slab points | Direction error | Height error (m) | Plane points | Direction error | Height error (m) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 93 | floor | 3 | 1.449e-5 | 3.725e-9 | 1 | 0 | 0 |
| 93 | body | 3 | 8.821e-6 | 7.935e-7 | 1 | 2.384e-7 | 0 |
| 102 | floor | 3 | 2.954e-6 | 3.725e-9 | 2 | 0 | 0 |
| 102 | body | 3 | 2.977e-6 | 2.608e-8 | 2 | 1.192e-7 | 0 |
| 241 | floor | 3 | 1.053e-5 | 3.725e-9 | 1 | 0 | 0 |
| 241 | body | 3 | 4.897e-6 | 3.837e-7 | 1 | 2.384e-7 | 0 |

Of six slab queries, two exceeded the 0.00001 direction
limit. Both took the floor as the first shape. At solve 93
that order reproduced all three recorded normal components
bit for bit, even with a fresh manifold. Reversing the order
put the error below the limit. Neither order reproduced the
stored direction exactly at 102 or 241. The probes show that
the slab can exceed the limit without solver history. They
cannot explain the full sequence of errors in the first pilot.

The half-space passed all six checks. It returned one or two
points per query while the slab returned three. The largest
direction error on the half-space was under 2.4 percent of
the limit and the measured height error was zero throughout.
The point counts give a reason to check impulse delivery again
during motion.

Both schedules passed 2,579 checks across 99 suites apiece.
Each input passed 74 adapter checks, including the six paired
queries and four simple box and capsule queries. The readings
above agreed across all 16 pilot inputs and all 56 panel
inputs. The archive checks reconstructed 33,792 Warp commands
and 19,008 CPU commands and refused the earlier authorizations.
There were no new integrations.

[Component 68](../../sdk/discovery/creature_comparison_component_v68.json)
requires an ungraded pilot. Both brake pairs must repeat,
all four brakes must be on target and all twelve active starts
must actuate. Verify six changes against their original strokes.
An independent reader must confirm the whole route before any
scored start on that publication.

Report the total signed difference between required and
measured vertical impulse and its largest absolute value in
one solve. Keep pilot and panel separate. These quantities
carry no movement grade.

Programs 1072, 1000 and 1144 each face two bodies and two
placements per body. On each placement both fresh repeats
must clear the original limits and improve on all eight
controls and their own alignment at solve 240. Record the
minimum from solves 1,140 through 1,320 and both earlier
improvement windows. A changed floor can redistribute
impulses. These tests cannot establish floor equivalence,
entry from a fall or sustained recovery.

### 2026-12-29. Why the first Rapier landing stopped at the floor check

The [pilot](../../sdk/discovery/creature_rapier_floor_stop_result_v1.json)
ended on its first start, the unchanged brake on body 19.
The gate passed 2,576 safety checks and 992 adapter checks.
The child consumed all 264 commands and finished 1,320 solves.
Evaluation stopped at a selected point on the front right lower
leg. The [original protocol](../../sdk/discovery/creature_rapier_landing_v1.json)
requires both the point and its direction to agree with the
floor. The error message covered both tests.

At solve 93 the point was at floor height. Its normal had
horizontal components of about 0.00001311 and -0.00001449.
Either exceeded the limit of 0.00001. Subtracting the incoming
multiplier left about 0.04225 N s of normal impulse at this
point. Ignoring points with zero net impulse would still have
left the first refusal.

| Check on the retained journal | Result |
| --- | --- |
| Selected points | 5,812 on 1,305 solves |
| Direction exceeded the limit | 83 points on 39 solves, all on the same lower leg |
| Of those, positive net normal impulse | 31 points on 16 solves |
| Largest direction error in one component | 0.00004200 at solve 241 |
| Largest absolute height error | 0.00000001490 m at solve 102 |
| Height exceeded the limit | 0 points |

Two reads checked the original request and reply chain and
agreed on all 39 rejected steps. The observed points were at
most 0.424 m from the center along either horizontal axis.
The floor extended 10 m each way. These observations isolate
the failed condition. They do not establish why the engine
returned those directions.

[Component 67](../../sdk/discovery/creature_comparison_component_v67.json)
retains the invalid start, 15 untouched pilot entries and the
withheld panel of 56. There is no grade or transfer decision.
Use a fresh route with an analytical floor, keep the measured
normal and the original limits, and verify the new geometry
before any scored comparison. A changed collision shape can
change the impulses even at the same height.

### 2026-12-29. First load and actuator delivery in Rapier

[Component 66](../../sdk/discovery/creature_comparison_component_v66.json)
carries the three selected movements, brake and three unchanged
opening strokes to [Rapier](../../sdk/discovery/creature_rapier_landing_design_v1.json).
Compare each program with its own unchanged stroke on the
same observation and with the corresponding fresh start.
Switch detection and the first changed motor target can occur
on different commands. Preserve both times.

Rapier can keep a point after it stops carrying load. A total
reported on a selected point can also include the multiplier
it brought into the step. Counting that total every step could
count an old contribution again. Keep the solver index, both
witnesses, the incoming multiplier, the total and the last
internal value. Subtract the incoming value once after widening
the two measured numbers. The last internal value is already
included. Record a positive separation separately because the solver can
act before the surfaces meet.

A corrected value of zero has zero weight in this comparison.
Finite precision can hide an increment. Keep a count of those
zero differences with a positive final multiplier. Report the
vertical momentum discrepancy for each start without using it
as a success test. The [native route](../../sdk/adapters/rapier/src/development/creature_prepared_drop.rs)
retains a final internal motor sample. That sample is insufficient
to infer work over a whole command.

One start lasts 2.2 seconds. Each of 264 commands covers five
steps. Solve 240 belongs to both earlier windows. The last
floor is the lowest upright alignment from solve 1140 through
1320, including both endpoints. Use the strongest brake on
each earlier window and the best of eight controls for the
last floor. Keep every control even if it fails a separate
check. Apply the same strict margins and all joint limits.

The [previous comparison](../../sdk/discovery/creature_cpu_landing_result_v1.json)
supplies history for a comparison on the same cases. Its pilot
cannot authorize a Rapier start. The new pilot uses all seven
arms and one additional brake on each of two poses. Both
brake pairs must repeat and all six switches must change a
delivered command in time. The movement need not improve for
the pilot to pass. Keep all pilot observations out of scoring.

Score both fresh copies of each program on four prepared starts.
The twelve pose and program combinations use only two bodies.
A repeat checks consistency. It adds no new anatomy. Inspect
the earliest disagreement before changing any movement. Equal
outcomes on this panel would leave engine equivalence and
unassisted standing unresolved.

### 2026-12-29. Two MuJoCo implementations on the same four placements

All three selected movements repeated the late alignment gain
on each of the four starting positions. Both CPU copies passed
in every case. The smallest lead over the strongest control
was 0.19047 on a scale where one is upright.

The [design](../../sdk/discovery/creature_cpu_landing_design_v1.json)
kept two bodies, four starting positions and three variants.
On each pose the three openings
lead to the same set of held leg targets after the switch. Count these as three versions of
one strategy. The [comparison](../../sdk/discovery/creature_cpu_landing_result_v1.json)
retains both fresh starts for every movement, including the
brake and each of the three unchanged strokes.

**Delivery before scoring**

Both roles ran the 2,010 checks on the
[same source](../../sdk/discovery/creature_comparison_component_v64.json) before simulation.
All 16 pilot starts completed. The four brakes first loaded the
intended target, both repeated pairs matched, and all twelve
active starts moved their targets on time. The partitioned and
serial reconstructions agreed. Independent verification of the
pilot admitted the 56 scored starts. All completed.

| Pilot pose | Program | Switch command | First changed target | First differing solve | Matched |
| --- | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | 13 | 13 | 66 | Yes |
| 19 near | 1000 | 15 | 15 | 76 | Yes |
| 19 near | 1144 | 18 | 18 | 91 | Yes |
| 1 side | 1072 | 21 | 21 | 106 | Yes |
| 1 side | 1000 | 18 | 18 | 91 | Yes |
| 1 side | 1144 | 20 | 24 | 121 | Yes |

Commands start at zero. The first changed target is the first
different numerical velocity at float32 precision on the same
input. A signed zero alone does not count. The solve column
compares applied controls with the separately started original
stroke. Command k first applies on solve 5k + 1. These pilot
measurements check delivery and receive no score.

**Late alignment**

All 28 repeat pairs matched. The 24 selected starts first loaded
the intended solid, changed targets on time and stayed inside
the joint limits. Sixteen of the 32 controls crossed a joint
limit, for 744 steps across those starts. They still count
among the controls. None of the 56 starts reached the
controller's upright stance phase.

The openings gave different alignments at solve 240. By the
last window the minima across both positions and all three
openings differed by less than 0.00000003 on either body.
The shared held position is worth testing separately.
These assignments cannot isolate its effect.

| Pose | Program | Warp minimum | CPU minimum | Best control | Lead | Change from solve 240 | Clear | Pass | Credited |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 19 near | 1072 | 0.47557 | 0.47557 | 0.11405 | 0.36151 | 0.25458 | 2 | 2 | Yes |
| 19 near | 1000 | 0.47557 | 0.47557 | 0.11405 | 0.36151 | 0.25956 | 2 | 2 | Yes |
| 19 near | 1144 | 0.47557 | 0.47557 | 0.11405 | 0.36151 | 0.24921 | 2 | 2 | Yes |
| 19 side | 1072 | 0.47557 | 0.47557 | 0.06872 | 0.40685 | 0.30857 | 2 | 2 | Yes |
| 19 side | 1000 | 0.47557 | 0.47557 | 0.06872 | 0.40685 | 0.31429 | 2 | 2 | Yes |
| 19 side | 1144 | 0.47557 | 0.47557 | 0.06872 | 0.40685 | 0.28708 | 2 | 2 | Yes |
| 1 near | 1072 | 0.42825 | 0.42825 | 0.23778 | 0.19047 | 0.19372 | 2 | 2 | Yes |
| 1 near | 1000 | 0.42825 | 0.42825 | 0.23778 | 0.19047 | 0.19309 | 2 | 2 | Yes |
| 1 near | 1144 | 0.42825 | 0.42825 | 0.23778 | 0.19047 | 0.18549 | 2 | 2 | Yes |
| 1 side | 1072 | 0.42825 | 0.42825 | 0.14222 | 0.28603 | 0.24013 | 2 | 2 | Yes |
| 1 side | 1000 | 0.42825 | 0.42825 | 0.14222 | 0.28603 | 0.22538 | 2 | 2 | Yes |
| 1 side | 1144 | 0.42825 | 0.42825 | 0.14222 | 0.28603 | 0.22047 | 2 | 2 | Yes |

The final minimum is the lowest vertical component of the torso
up axis on solves 1140 through 1320. One means upright.
The CPU columns use two starts. The Warp column uses four.
The lead and change columns show the smaller of the two CPU values.
Lead uses the highest final minimum of the eight same-pose
controls, including those with vetoes. Change compares each
start's final minimum with its alignment at solve 240.

Clear counts starts without a veto. For Pass, the minimum gain
from the starting orientation must be positive and beat the
better brake on each of two windows, solves 120 to 240 and
240 to 1320 inclusive. Lead and change must both be positive.
A credited case needs both starts to
pass, matching repeats on all seven arms at that pose and both
interventions identified. The unrounded margin must exceed 0.00001.
Near and side denote the 1.45 radian and exact side starts on
the indicated body. The number in the Pose column identifies the body.

**When the histories separated**

The [CPU and Warp comparison](../../sdk/discovery/creature_landing_transfer_result_v1.json)
passed 1,947 checks. Two readings reconstructed
48,576 commands and 242,880 solves each. The pilots are excluded.

All 256 pairs agreed on the first loaded step. All 96 selected
pairs agreed on the switch command and the onset of its effect.
Their largest gap in late minimum alignment was under 0.0000013.
The largest gap across all controls was 0.00873.

The first numerical velocity difference on every active pair
appeared on solve 6. The largest such difference was below
0.00000081 rad/s. Of the selected movements, only 1144 on
body 1 at exact side later exceeded 0.001 rad/s. In all eight
pairs the measured actuator and vertical force gaps crossed
their diagnostic thresholds on solve 349, the target on 351,
alignment on 360 and a joint angle on 440. Contact and positive
support sets first differed on 493. Warp reported both rear
distal links. CPU also reported both rear upper links.

The eight pairs with different vetoes all use the original
stroke 222 on that same pose. At step 508 Warp carried weight
on both rear distal links while CPU carried it only on the
rear left. At 607, the
[four Warp copies](../../sdk/discovery/creature_landing_repeat_result_v2.json)
reported rear right hip angles from 0.72007173 to 0.72007227
rad. The upper limit is 0.72 rad. Neither CPU copy crossed
the limit. The event order does not establish causation.

| First difference | Selected pairs (96) | Control pairs (160) | Earliest step | Latest first step |
| --- | ---: | ---: | ---: | ---: |
| Any binary32 target | 96 | 96 | 6 | 6 |
| Target over 0.001 rad/s | 8 | 40 | 351 | 1281 |
| Floor contact set | 8 | 48 | 416 | 1319 |
| Loaded body set | 8 | 48 | 416 | 1319 |
| Hinge angle over 0.001 rad | 8 | 16 | 440 | 676 |
| Torso up component over 0.00001 | 8 | 120 | 360 | 1291 |
| Actuator force over 0.001 N m | 32 | 94 | 304 | 1287 |
| Total vertical ground force over 0.1 N | 8 | 74 | 349 | 1307 |
| Joints outside their limits | 0 | 8 | 607 | 607 |

Each row counts pairs that disagreed at least once. The last
two columns give the range of first differences among those
pairs. Solver steps start at one, at 600 steps per second. A
motor command first applies at step one of its five-step block.
The first row compares values at float32 precision, ignoring
the sign of zero. The other numerical rows use absolute gaps
strictly above the stated value. A geometrical contact and a
positive vertical load are separate observations.

Each new CPU start is compared with every Warp repetition for
the same pose and program. The 256 comparisons reuse the
same 184 histories. They locate differences in time. Only the
twelve original pose and movement combinations count toward
the transfer decision.

The switch improved a short prepared landing on two exposed
bodies. A minimum near 0.48 still leaves considerable tilt.
Check Rapier and Jolt separately before making any wider
claim. Keep the longer standing test of movement 1131 separate.

### 2026-12-29. The repeated leg movements on CPU MuJoCo

[Component 64](../../sdk/discovery/creature_comparison_component_v64.json)
asks whether the [three repeated gains](../../sdk/discovery/creature_landing_repeat_result_v2.json)
survive a change of solver. Hold the four prepared poses, the
original three strokes and the brake fixed. Each of 264 commands
covers five integrations. Retain all four controls and both fresh
copies. The independent unit is a pose and a selected program.
There are twelve such comparisons.

All three [controllers](../../sdk/discovery/creature_pitch_landing.py)
switch when the measured up component first reaches 0.04.
They use the same held leg targets on a given pose. The opening
stroke differs. Compare each switch with its own unchanged stroke
on the same measured input before interpreting the joint motion.

Program 1072 opens with stroke 135, program 1000 with 141 and
program 1144 with 222. The held hip targets are -0.504 rad in
front and +0.576 rad in back for the front preparation. The rear
preparation uses -0.576 rad in front and +0.504 rad in back.
The held knee targets are zero. The stance override, rate limits
and guards still apply. Count the three variants as one strategy
on two bodies. Body 19 starts at the front and body 1 at the rear.
Each has a 1.45 rad roll magnitude and an exact side start.

On 40 of the 48 selected Warp starts the first changed target
coincided with the switch. The eight delays occurred on the
exact side with program 1144. On body 19 the switch was at
command 23 and the first change at 24. On body 1 these were 20
and 24. Each pattern repeated four times. The latter delay is
one thirtieth of a second. The [controller replay](../../sdk/discovery/creature_comparison_component_v64.json)
compares eight float32 targets against the unchanged stroke on
the same input. The recorded switch alone cannot establish a
changed motor command.

The [plan](../../sdk/discovery/creature_cpu_landing_design_v1.json)
uses the worst alignment in the last 181 measured states, including
both boundaries. Require the two earlier improvement tests and the
same force, contact and joint checks. Compare against the strongest
control on each pose. Check the first change in the applied command
and the first change in the motion separately. Keep the terminal
solve even after the last controller reply.

The earlier Warp panel included four copies of each selected motion
and twenty controls per pose, eight of them brakes. CPU uses two
copies of each motion and eight controls, two of them brakes.
A larger control set can raise the benchmark. More repeats give
more chances for a veto. Compare the individual cases, the
delivered targets and the measured gains directly. Counts alone
cannot establish engine equivalence.

The 15 position coordinates describe the free root with a
quaternion and the eight hinges. The 14 velocities use three
angular components. Measure torso alignment as the vertical
component of the up axis, with one for fully upright. Preserve
the hip limits of +/-0.72 rad and knee interval from -0.15 to
1.10 rad. A boundary value is allowed. A crossing on any
solve vetoes the full start.

The [geometry check](../../sdk/discovery/actuation_recovery_mechanics.py)
limits the error in the squared quaternion norm to 1e-10 before
normalizing it. An early test used the norm itself. A scale error
of 8e-11 changes the squared norm by about 1.6e-10 and correctly
failed the original check. Both readers now use that original
limit. The [regression cases](../../sdk/discovery/test_creature_cpu_landing.py)
cover both signs of the error at 4e-11 and 8e-11. The readers
still compare signed orientation components after integration.
The pilot must also be live, complete and ready before admission.
A receipt from another pilot blocks scoring even if the totals match.

The controller matched all 270,336 recorded targets across
33,792 original Warp observations. Two checks of the
[earlier CPU records](../../sdk/discovery/creature_cpu_impact_result_v1.json)
covered the motion of each body, the joint axes, the center of
mass and the state after all 30,720 integrations. Those earlier
20-degree starts used braking. The same two checks covered
another 5,180 integrations and 1,036 command boundaries in the
[fold pilot](../../sdk/discovery/creature_cpu_fold_result_v1.json),
including active motion in all 14 starts. Across the eight
actuators, 46 samples reached a force limit. The new comparison
uses 80 degrees and adds all three strokes and their three
switched variants. Both history checks used existing data.
Only a fresh pilot can admit the scored panel. A change in
orientation after a prepared drop cannot establish unassisted
standing or recovery from a fall.

### 2026-12-29. Two responses through the 18-second boundary

[Comparison 63](../../sdk/discovery/creature_comparison_component_v63.json)
retains both the [individual gains](../../sdk/discovery/creature_wave_tail_result_v1.json)
and the [failed panel decision](../../sdk/discovery/creature_wave_persistence_result_v1.json).
The pause and ramp passed both copies of every case. Immediate
full amplitude led to tilt and torso contact in all eight starts.
Six of those starts also failed delivery later. Both responses
therefore missed the rule for the panel as a whole.

Four cases pair bodies 2 and 4 with two small signed lateral
speeds. The unit is a body and speed, with two starts of each
program. Six ungraded starts on body 2 tested the full switch
before all 24 fresh scored starts. No pilot contributes to a
score. The two copies check repeatability on this build.

Opening 7 keeps its 360-command wave. The other two arms use
stride 187 from command 181. They share the same speed warning,
triggered by three consecutive losses greater than 0.2 m/s
against the corresponding phase one stride earlier. From that
warning, one immediately restores the full wave. The other sets
amplitude to zero for 32 commands and restores it over 64 with
the phase clock still running. The comparison isolates that
combination. It cannot separate the pause from the ramp.

The [plan](../../sdk/discovery/creature_wave_tail_v1.json)
retains the earlier split description of 1200 and 1440 commands.
Those counts regenerate the old preparation. The numeric plan
and [design](../../sdk/discovery/creature_wave_tail_design_v1.json)
require 1560 pilot and 2160 scored commands at 120 Hz. The native
entry rejects both old lengths for this study. The journals and
independent readings verify 9360 pilot commands, 51,840 scored
commands and all 30 terminal states. The declaration is unchanged.

#### Travel and eligibility

The two offline readings checked 48 scored histories,
86,400 signed replies and 86,448 states, including the terminal
boundaries. For opening 7 and the pause and ramp, compare the
entire first twelve seconds with the previous panel. Compare
the new immediate branch with the earlier uninterrupted stride
through the warning state, before the first changed command.
Travel measures torso motion along world X from boundary 240
at two seconds. A lead uses the matching opening. Means include both
copies even on a veto. Times use the start of the walk.

| Program | Eligible at 18 s | Lead at 12 s (m) | Advance from 12 to 15 s (m) | Advance from 15 to 18 s (m) | Lead at 18 s (m) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening 7 | 8 of 8 | 0.0000 | 0.3598 | 0.3582 | 0.0000 |
| Immediate return | 0 of 8 | -0.3823 | -0.0016 | -0.0021 | -1.1041 |
| Pause and ramp | 8 of 8 | 0.1954 | 0.3595 | 0.3617 | 0.1985 |

The pause and ramp averaged 2.10383 m from two to eighteen
seconds. Opening 7 averaged 1.90528 m. The mean lead changed
by only 0.00319 m over the last six seconds. Almost all of the
final advantage was already present at twelve seconds. Distance
on the fallen immediate branch remains descriptive.

Each row uses the corresponding opening. The alarm is a zero-based
command number. The last column records whether the arm held its
lead at every sampled boundary from 12 through 18 seconds. The
immediate arm was already behind at the start of that interval.

| Body | Initial lateral speed (m/s) | Alarm | Response | Lead at 12 s (m) | Lead at 15 s (m) | Lead at 18 s (m) | Held lead throughout |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 2 | -0.0045 | 1098 | Immediate | -0.2472 | -0.6072 | -0.9658 | No |
| 2 | -0.0045 | 1098 | Pause and ramp | 0.1466 | 0.1440 | 0.1500 | Yes |
| 2 | +0.0045 | 1098 | Immediate | -0.3671 | -0.7473 | -1.1081 | No |
| 2 | +0.0045 | 1098 | Pause and ramp | 0.1519 | 0.1496 | 0.1554 | Yes |
| 4 | -0.0045 | 1096 | Immediate | -0.4579 | -0.8121 | -1.1729 | No |
| 4 | -0.0045 | 1096 | Pause and ramp | 0.2309 | 0.2320 | 0.2326 | Yes |
| 4 | +0.0045 | 1096 | Immediate | -0.4571 | -0.8085 | -1.1694 | No |
| 4 | +0.0045 | 1096 | Pause and ramp | 0.2520 | 0.2547 | 0.2562 | Yes |

On every measured boundary from 1440 through 2160 the pause
and ramp stayed ahead of the opening. The smallest lead was
0.12302 m on body 2 with the negative start at boundary 1905
(15.875 s). The smaller of the two added advances was at least
0.35551 m on each buffered start. On every one, mass center
velocity along X also turned negative at least once between
twelve and eighteen seconds. Positive progress over a period
can include that reversal.

#### What changed at the switch

The [earlier replication](../../sdk/discovery/creature_neutral_return_result_v4.json)
matched all 24 prescribed histories. For the two unchanged
arms each match covered 1441 states and 1440 replies. The new
immediate branch matched the earlier stride up to the warning,
including the pre-command state. All eight comparisons of the
two active responses shared the same warning within the pair.

The table gives the first observed differences after the alarm
between the immediate return and the pause and ramp. Entries
after the cue column count completed commands from that cue.
Motor refers to the boundary reporting the preceding command.
Hinge means a position difference. A contact set records presence
without measuring load. Numeric comparisons use the declared
absolute tolerance of 0.0000001.

| Body | Start sign | Cue | Motor | Speed | Torso X | Tilt | Hinge | Foot set | Ground set |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | Negative | 1098 | 1 | 1 | 1 | 1 | 1 | 4 | 4 |
| 2 | Positive | 1098 | 1 | 1 | 1 | 1 | 1 | 4 | 4 |
| 4 | Negative | 1096 | 1 | 1 | 1 | 1 | 1 | 3 | 3 |
| 4 | Positive | 1096 | 1 | 1 | 1 | 1 | 1 | 4 | 4 |

The first changed word was issued on the alarm. Its readback,
mass center X velocity, torso X, tilt and hinge positions first
differed at the next measured boundary. The observed foot and
ground sets changed relative to the other response three or four
boundaries after the alarm. These observations give the order of
the events. They cannot identify which foot carried the load.

The opening uses the alarm time from the matched pair. The first
two intervals together last 0.8 s. The third starts at the same
boundary for all three programs, when the ramp has finished. These entries are signed changes in torso X in
meters. An advance in an interval and an advantage over the
opening answer different questions.

| Program | First 32 commands | Next 64 | End of ramp to 12 s |
| --- | ---: | ---: | ---: |
| Opening 7 | 0.0458 | 0.0713 | 0.2232 |
| Immediate return | -0.0554 | -0.2643 | -0.1797 |
| Pause and ramp | -0.0173 | -0.0467 | 0.1423 |

Velocity uses the mass-weighted world X velocity of all nine
bodies. Each start averages 720 observations from boundary 1440
through 2159. The last two columns bound these start averages
in m/s. Travel uses the torso and includes the final state.

| Program | Travel after 12 s (m) | Mean X velocity (m/s) | Smallest average | Largest average |
| --- | ---: | ---: | ---: | ---: |
| Opening 7 | 0.71800 | 0.11989 | 0.11948 | 0.12026 |
| Immediate return | -0.00373 | -0.00083 | -0.00403 | 0.00103 |
| Pause and ramp | 0.72119 | 0.12036 | 0.12000 | 0.12089 |

#### Why the panel failed

The immediate arm exceeded 0.6 rad of tilt 67 to 80 commands after
the alarm. The torso then touched the ground on each start.
Both copies on body 2 with the negative start also failed the
height check. In three cases both copies later crossed the
upper rear knee limit of 1.10 rad.
These are observed boundary indices at 120 Hz. The initial
state is zero. The two copies agree on every listed event.

| Body | Start sign | Alarm | Tilt over 0.6 rad | Torso contact | First knee crossing | Flagged samples per copy | Worst joint margin (rad) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | Negative | 1098 | 1165 | 1186 | none | 0 | 0.009927 |
| 2 | Positive | 1098 | 1168 | 1190 | 1673 | 11 | -0.000977 |
| 4 | Negative | 1096 | 1168 | 1194 | 1310 | 42 | -0.001066 |
| 4 | Positive | 1096 | 1176 | 1202 | 1305 | 33 | -0.001139 |

The owner and independent replay checked every boundary. A separate
read of the 172 flagged positions found 100 right and 72 left
rear knee samples. The largest excess was 0.00113943 rad. The
crossings came after the tilt veto and torso contact. Their
timing cannot explain the initial loss of balance.

All 24 starts completed. Delivery passed on 18. Each of the
eight matched comparisons favored the pause and ramp by veto.
The rule leaves the direct comparison of final distances
undefined on a veto. Keep the measured margins against the
opening. The same rule requires delivery on the entire panel
for either response to earn persistence. Both flags are false
and there is no overall preference.

Keep this comparison closed. On fresh starts, compare the same
ramp beginning at the alarm with the unchanged pause and ramp
and opening 7. Removing the hold also changes the phase at
which the ramp begins. Require a change in the applied targets,
the same motion and delivery checks and the same duration.
This remains development evidence on two exposed bodies.

### 2026-12-29. Separating the pause and testing two further periods

[Component 62](../../sdk/discovery/creature_comparison_component_v62.json)
refines the [repeated Rapier result](../../sdk/discovery/creature_neutral_return_result_v4.json).
The earlier response gave up 57.29 percent of its mean lead
between the warning and twelve seconds. An immediate return
at the same warning isolates the effect of the entire pause
and ramp. An extra two periods separate the distance gained
before the warning from the ability to keep moving.

**Comparison.** The [protocol](../../sdk/discovery/creature_wave_tail_design_v1.json)
keeps the controller, phase, signed inputs and motor limits
fixed. The ungraded pilot covers both signs, all three arms
and 120 commands beyond the earlier endpoint. Require a new
pilot verification and all 24 scored starts. Check the exact
repeats and compare both responses with both copies of opening 7
at four endpoints. Count continued advantage separately for
each response. A preference requires the same direction on
every matched start. If one response loses eligibility, report
the veto separately from measured distance margins.

**Before motion.** Both schedules passed the synthetic checks.
On recorded inputs the controller reproduced the original
targets through the part each arm shares with its predecessor.
The extra commands used held inputs to test the longer clock.
Only fresh starts can resolve the displacement and safety
questions. No pilot grade enters the scored panel.

The first synthetic pilot check stopped in five older effort tests.
The shared reader required a field absent from the short fixtures.
No world started. The refusal review retains the original sources
and all six withheld inputs. A second attempt stopped during suite 53.
Its 849 completed checks, partial log and 3,303 file digests have
a separate review. The last test lacks an exit record. Both
rosters then passed in fresh attempts.

All 24 deliveries and both copies of each trajectory must agree.
A joint-limit failure blocks both persistence claims. Distinguish
the warning's heading-projected speed from world X speed of the
mass center and the torso displacement used to score distance.
Repeated histories do not increase the number of distinct cases.

**Which clocks apply.** The plan inherited the text of the earlier
split, including 1,200 and 1,440 commands. Its population stays
fixed. The new schedule, input checks and packet budgets require
1,560 commands for each ungraded pilot walk and 2,160 for each
scored walk. Keep the 1,440 boundary for the twelve-second
comparison. A truncated walk cannot count as a complete start.

### 2026-12-26. Repeating the four Rapier gains

[Component 61](../../sdk/discovery/creature_comparison_component_v61.json)
closed the [fresh starts](../../sdk/discovery/creature_neutral_return_result_v4.json)
on the same two bodies, impairment and signed lateral velocities.
All six ungraded starts cleared the delivery check. Each of the
four body and sign comparisons passed twice. From seconds two
through twelve the response added between 0.14661 m and 0.25202 m
over opening 7. All eight continuous strides tipped. All eight
responses and eight opening controls stayed eligible.

**What repeated.** Changing the acquisition order moved each
start to another slot. Two readings of the [paired histories](../../sdk/discovery/creature_response_repetition_result_v1.json)
checked the original and fresh records at 34,584 pairs of
boundaries and reconstructed 69,120 replies. All 24 trajectories
agreed, including the warnings and grades. Repeated measurements
of the same cases do not increase the number of bodies tested.

**Where the lead came from.** The gap from boundary 240 to the
warning averaged 0.45743 m. During the pause and ramp the response
moved backward 0.06406 m, then forward 0.14230 m. Over that same
post-warning interval opening 7 gained 0.34033 m. Subtracting
the two displacements leaves a mean advantage of 0.19535 m at
the end. Test whether the pause itself matters and whether that
remaining advantage lasts another two periods. Keep standing and
engine transfer as separate decisions.

### 2026-12-26. Reversing the order of the Rapier comparison

[Component 60](../../sdk/discovery/creature_comparison_component_v60.json)
asks if the [earlier advantage](../../sdk/discovery/creature_neutral_return_result_v3.json)
recurs with new starts and a different order. All four
pairs previously beat the opening motion over the last
ten seconds. Every unchanged stride eventually tipped. No
new response, threshold or motion is fitted here.

**Order.** The [repeat](../../sdk/discovery/creature_neutral_return_design_v4.json)
opens with the same six ungraded assignments. A fresh
verified route admits 24 scored starts. Start with the
second repetition on body 4, then body 2. Visit sign 1
before sign 0. Run the response before the unchanged
stride and the opening. Reverse the three arms in the
remaining repetition. Keep both repetitions in one
body and sign comparison. Restore the original order
only for the fixed estimator.

**Checks.** Both setup readers reproduced all 30 earlier
input packets. The old pilot did not authorize a new
comparison. Both prospective rosters passed 1,377 checks.
Retain both sets of signed inputs, alerts and commands
to identify the first difference. Require all four cases
to pass both times, including forward displacement after
the ramp. Motion beyond twelve seconds and the effect of
the interruption itself require a separate comparison.

### 2026-12-26. Three repeated gains and a short interval of support

[Component 59](../../sdk/discovery/creature_comparison_component_v59.json)
retains the [failed first pilot](../../sdk/discovery/creature_landing_repeat_result_v1.json)
and 128 withheld starts. On a [new publication](../../sdk/discovery/creature_landing_repeat_result_v2.json)
the 32 ungraded starts passed both readers. The 128 scored
starts included 32 brakes, 48 continuing strokes and 48
selected movements. Every selected movement improved on
its own early endpoint and the best final floor among all
20 controls on that pose. None crossed a joint limit.
Each program passed four fresh starts on each of the four
prepared poses. The smallest advantage over the early
endpoint was 0.18548 and over the controls was 0.19046.
The final floors lay between 0.42824 and 0.47557 on a
scale where 1 is fully upright. No selected start entered
stance mode.

**Differences after selection.** The [event readers](../../sdk/discovery/creature_landing_repetition_drift_result_v1.json)
matched each fresh movement to the same program and pose
in the screen. Every changed word first appeared at the
original command. Against the screened history, six had
a later departure of the load center. The other 42 never
left the declared ranges. All final floors differed by
less than 0.0000003. Against fresh unchanged strokes,
alignment departed first in all 48 cases. Differences in
arrival time and support remain descriptive.

**Support.** The [standing readers](../../sdk/discovery/creature_landing_dwell_result_v1.json)
checked all 1,520,640 solves across both scored studies.
Among the 48 new placements, eight reported four contacts
at least once and four loaded all four feet. No solve
in either study met all six standing conditions. Among
admissible histories only program 1131 on body 1 at the
exact side came within one condition. At its first stance
request only the rear feet carried load. At solves 1205
through 1210, all four did. Only angular speed failed
then. At solve 1211 both rear contacts disappeared.
On 254 solves, including the last one, only the contact
requirement failed. Keep these measured clocks separate
from entry, a new twelve-second test and engine transfer.

### 2026-12-25. Restoring the final pilot coverage check

[Component 58b](../../sdk/discovery/creature_comparison_component_v58b.json)
keeps the [first pilot](../../sdk/discovery/creature_landing_repeat_result_v1.json)
invalid. The native reader had verified 8,448 commands
and 42,240 solves. The owner then asked the selected
module for a coverage function it did not expose. The
final source check never ran. The 128 scored starts
stayed closed. The archive diagnostic reproduced the
error and rechecked 4,501 files. An independent decoder
verified all 32 histories on the original publication.
This cannot fill in a missing check from the original run.

**Change.** The [fresh comparison](../../sdk/discovery/creature_landing_repeat_design_v2.json)
exposes the same prepared motion reader as the earlier
screen. Six added controls cover the dispatch and refusal
of stale or incomplete inputs. Both roles passed 917
checks. On the old logs the production dispatch and the
independent decoder agreed on the 32 histories. Admission
refused the retired identity. The first archive check
expected a later rejection message. A fresh check changed
only that expectation and preserved the refusal.

**Unchanged.** Keep the original seed, selection, motions,
joint limits, order, paired controls, time windows and
the two planned archive checks. On 92 saved histories
the same 33,792 commands matched the repeat schedule.
Require a [new pilot](../../sdk/discovery/creature_landing_repeat_route_v2.json)
and independent audit before the [128 starts](../../sdk/discovery/creature_landing_repeat_main_v2.json).
The old pilot cannot be used for scoring or admission.

### 2026-12-25. Repeating the three highest ranked switches

[Component 58](../../sdk/discovery/creature_comparison_component_v58.json)
selects 1072, 1000 and 1144 from the [complete panel](../../sdk/discovery/creature_pitch_landing_result_v1.json).
Each screening score used one start on each of four poses.
Variation across new starts and across batch positions could
change the order. The [repeat](../../sdk/discovery/creature_landing_repeat_design_v1.json)
keeps the choices, original strokes, contact limits, endpoint
and vetoes. There is no replacement for a missed trial.

**Assignment.** Each pose receives four repetitions. Each
uses two brakes, three unchanged approaches and the three
selected programs. Rotate positions and put each program
in the first batch twice and the second batch twice. For
a repeated finish require all 16 starts of that code. For
confirmation also require four original finishes. Retain
both results even when they differ.

**Prior checks.** Replaying 33,792 commands from 92 retained
histories verified all 128 proposed assignments, signed words
and switch times on the old inputs. Both rosters passed 911
checks and independent review. Fresh motion still requires
the full [pilot](../../sdk/discovery/creature_landing_repeat_route_v1.json)
and its exact proof on this publication. Keep each earlier
grade and every new outcome.

**Two later checks.** The [comparison](../../sdk/discovery/creature_comparison_component_v58.json)
also fixes the two archive questions and reader digests.
Match each repeat to the original choice and four new
unchanged strokes. Check for earlier departures and
movement after the first changed command. Separately
apply the [standing conditions](../../sdk/discovery/creature_righting.py)
to all 1,152 scored histories in the two studies. Keep
reported contacts and positive upward loads separate.
No reading can extend a history beyond 2.2 seconds or
change a selection.

### 2026-12-25. Sustained alignment and two clean entries into stance mode

[Component 57](../../sdk/discovery/creature_comparison_component_v57.json)
keeps all [four poses](../../sdk/discovery/creature_pitch_landing_result_v1.json).
The 32 ungraded starts exercised both limbs and both rolls.
Each pose then received 216 new movements, ten fresh brakes
and ten starts on each of three unchanged strokes. Every
change reached the motors before command 48. In 58 starts
the issued values changed later than the posture request.

**Screen.** Of 864 changes, 846 stayed within the guards.
Of 216 programs, 27 finished on all four poses. All 27
held the near hip at -0.7 and the near knee at zero in
the normalized target convention. Every combination of
the other three choices in that slice finished. The first
three were 1072, 1000 and 1144. They used different opening
strokes and the same posture from 0.04 alignment. Their
lowest final floors were about 0.428. No selected start
entered stance. Require new starts in all four positions
and all original comparisons before crediting this result.

**First departures.** The [two event readers](../../sdk/discovery/creature_landing_divergence_result_v1.json)
checked every solve against ten unchanged strokes on
the same pose and opening. Before the first delivered
change, all three measures stayed within their measured
ranges. Afterwards alignment departed first on 810
starts and tied with the center of vertical load on 36.
That center moved outside the range first on 18. A new
set of loaded parts never led. This comparison cannot
identify a cause. Of 864 starts, 148 finished their pose.
The long margin was the first miss in 668.

**A different outcome on one body.** Stance mode uses
height and alignment. It appeared in 20 changed starts
on body 1 and in none of 160 controls. Eighteen reached
the mode before a rear hip crossed its limit at solves
843 through 892. Two clean starts came from the exact
side. Program 1129 entered for 18 commands. Program 1131
remained in that mode from command 153 through 263 and
kept its last floor above 0.984. Each program missed
the other three poses. Program 1129 never loaded three
feet together. Program 1131 first did so at solve 1205.
Of the remaining 116 solves including that one, only
six had at least three feet carrying upward force.
Neither the first stance command nor the endpoint at
2.2 seconds tests entry or a twelve-second hold.

### 2026-12-25. A measured change of leg posture during the rise

[Comparison 56](../../sdk/discovery/creature_comparison_component_v56.json)
uses the [earlier loss of alignment](../../sdk/discovery/creature_pitch_duration_result_v1.json)
and [observed joint limits](../../sdk/discovery/creature_duration_margin_result_v2.json).
Opposing torque was already at its cap on every steep hip crossing.
On the twelve active steep starts without crossings even the
[bound with fixed traction](../../sdk/discovery/creature_friction_reserve_result_v1.json)
opposed the rise in the 60 solves ending at peak alignment.
Changing the movement before reaching that state could alter
the load distribution. An earlier brake applied at the same
crossing may lack time and spare torque.

The [fixed search](../../sdk/discovery/creature_pitch_landing_design_v1.json)
compares three measured switch levels and three opening strokes with
24 coordinated leg targets. The active legs take a single target in
place of further rocking. The ordinary upright override still applies.
Compare every candidate with ten new brakes and ten copies of each
unchanged stroke on each pose. Count the early and longer minima, the
last cycle against the strongest control and any gain beyond solve
240. Preserve raw values under a veto. Results remain specific to
four exposed starting conditions in GPU MuJoCo Warp. Repeated
confirmation and entry from a push are separate experiments.

**Sensor check.** The first historical replay stopped before
any new motion. Its checker used the generalized coordinate
quaternion. The controller receives a quaternion built from
the separately rounded torso matrix. Reconstruct that input
and require an exact match to the request. Compute normalized
alignment independently and retain the same numerical check.
Keep the original reader, its failure and both source states
verifiable. The motion scores still use the solver coordinates.

The second replay checked 165,888 commands from 48 histories.
Every one of the 3,456 paired alternatives reached a motor
before command 48 on those inputs. In 3,224 pairs the first
delivered change coincided with the switch. The other 232
needed one to ten more commands. Measure both clocks on
fresh starts.

### 2026-12-25. Preserving the early Rapier gain through twelve seconds

[Comparison 55](../../sdk/discovery/creature_comparison_component_v55.json)
completed the [neutral interval and restart](../../sdk/discovery/creature_neutral_return_result_v3.json)
on both signs of bodies 2 and 4. The six pilot starts passed
the repaired handoff. They did not enter the score. Both orders
of the 24 scored starts agreed exactly. The 20 control grades
and ten existing alerts across both roles matched the previous
recordings. Independent readers verified 41,760 commands.
All 24 scored starts passed delivery. All eight opening walks
and all eight responding walks stayed eligible. Each unchanged
stride 187 exceeded the tilt limit and touched the torso down.

**Travel.** The score measures torso X displacement from
boundary 240 to 1,440 in a twelve-second test. Each row gives
one exposed pair. The repeated starts returned the same values.

| Body | Sign | Opening 7 (m) | Response (m) | Lead (m) |
| --- | --- | ---: | ---: | ---: |
| 2 | 0 | 1.18204 | 1.32865 | 0.14661 |
| 2 | 1 | 1.18311 | 1.33499 | 0.15188 |
| 4 | 0 | 1.19197 | 1.42289 | 0.23091 |
| 4 | 1 | 1.19201 | 1.44402 | 0.25202 |

**Timing.** The [independent event readings](../../sdk/discovery/creature_response_sequence_result_v1.json)
agree on 34,584 boundaries. The speed cue arrived at 1,096 or
1,098 during backward motion. First the signed motor words
changed. Speed, tilt and joint motion differed at the next
boundary. The set of feet differed four to six steps after
the change. The rear left foot stayed present on all eight
responses. It left on all eight unchanged strides. They crossed
0.6 rad 65 to 79 steps after the cue. The responding walks
stayed below the warning threshold after the cue. These are
contact observations. The sequence alone cannot identify the
supporting impulse.

**Why the lead still needs testing.** The neutral interval
and ramp cost 0.039 to 0.082 m. Every responding walk gained
0.138 to 0.146 m after the ramp. Over the whole interval
from the cue to the end the response gained a mean 0.078 m.
Opening 7 gained 0.340 m over that same interval. The earlier
lead was large enough to finish 16.45% ahead on the ratio of
means. Require a fresh comparison on the original clock and
a later observation before crediting persistence. Isolate the
contribution of the intervention on Rapier. The
[other engines](../../sdk/discovery/creature_cycle_transfer_result_v1.json)
have different warning patterns. Keep them separate.

### 2026-12-25. Checking the link between replay and scoring

[Comparison 54](../../sdk/discovery/creature_comparison_component_v54.json)
records a [complete pilot](../../sdk/discovery/creature_neutral_return_result_v2.json)
and the next failed check. On both signs the motor words changed
at command 1,098. The serial and four partitioned readings matched
across 7,200 commands and 7,206 states. The digest also matched the
repaired reading of the [first recordings](../../sdk/discovery/creature_neutral_return_result_v1.json).
Keep the earlier grade and both sets of 24 withheld starts.
The pilot cannot earn a walking score.

**Where the handoff stopped.** The shared prerequisite calls
the study's roster without an argument. The neutral study required
an explicit pilot or main flag. An independent check verified the
17,848 files and reproduced that error on the same publication.
The scored owner had no directory, claim or motion.

**What must pass.** The [corrected roster](../../sdk/discovery/creature_neutral_return_contract.py)
selects the six pilot inputs by default. An archival check used
that roster and the shared verifier to check the previous gate and
receipt. It also rejected six invalid links under the new plan.
Both prospective rosters passed 1,340 checks in 61 suites and
103 adapter checks per input. Keep both signs, exact command
counts, paired changes and the full restart in the
[new comparison](../../sdk/discovery/creature_neutral_return_v3.json).
Use the new pilot's independent receipt only after the full
handoff succeeds on that same clean publication.

### 2026-12-25. Checking the entire Rapier pilot after a replay failure

[Comparison 53](../../sdk/discovery/creature_comparison_component_v53.json)
keeps all six [first starts](../../sdk/discovery/creature_neutral_return_result_v1.json)
invalid. Each had 1,200 commands. Both replay paths had selected
a motor reader that assigned this packet a short pilot of 145
commands or a full comparison of 1,440. All four workers stopped
on the length check. No scored start ran.

**Checking the recording.** The first archive diagnostic omitted
its scope and remains invalid. A second check verified all 17,848
files. Each of 7,200 replies matched the state that consumed it.
All six packets failed the old length check. The recordings
include six initial states and 7,200 subsequent states.

**Checking the repair.** The serial and partitioned readers now
check the [signed Rapier role](../../sdk/discovery/check_creature_neutral_return_replay.py),
the exact clock, every reply digest and the absence of Jolt
motor telemetry. Both readings matched on all six original starts
and reconstructed the ungraded owner decision. The new synthetic
gates each passed 1,313 checks in 61 suites. They also passed
103 adapter checks per input. Keep the earlier grade, the
[original physical question](../../sdk/discovery/creature_neutral_return_design_v2.json)
and its limits. Only the [new pilot](../../sdk/discovery/creature_neutral_return_v2.json)
with independent agreement can admit the new scored starts.

### 2026-12-25. Interrupting a stride on the measured loss of speed

[Comparison 52](../../sdk/discovery/creature_comparison_component_v52.json)
asks whether one change across all four legs can arrest the
[backward motion](../../sdk/discovery/creature_warning_window_result_v1.json).
A smaller reach at the same cadence would adjust one placement
again. A [short reach](../../sdk/discovery/creature_reach_return_result_v1.json)
already extended rear right contact without keeping the
body upright. Even the [earlier return](../../sdk/discovery/creature_timed_return_result_v1.json)
during a favorable [geometric interval](../../sdk/discovery/creature_cue_footprint_result_v1.json)
advanced the tilt. Change the entire stance and swing
reference once. Credit any gain to the full combination.

**The test.** Use the same [measured loss](../../sdk/discovery/creature_cycle_watch_result_v2.json)
across three consecutive commands against the speed one
period earlier. Compare opening 7 and continuing stride 187
with a third arm that follows the stride until the first
alarm. Starting on that very command, set the amplitude of
the original wave to zero for 32 commands, then raise it
smoothly over 64 commands. Use the original clock. Force
limits, provider, controller memories and feedback continue.
A zero amplitude cannot guarantee stationary feet.

**The pilot and replay.** Both rosters passed 1,289 checks
in 61 suites each. The independent checks covered 618
adapter checks for the pilot and 2,472 for the main roster.
On [the recorded states](../../sdk/discovery/creature_passive_comparison_result_v2.json)
check the exact signed motor words from the same state and
memory on each command. All ten stride recordings changed
at the first alarm. The 970 alternative commands were
computed on the original trajectory. None determined the
next input. Require the real change on both signs of body 2
in the [fresh pilot](../../sdk/discovery/creature_neutral_return_v1.json)
and independent replay before scoring.

**What counts.** Four body and sign combinations each have
two fresh repetitions. For both continuing arms preserve
the early distance advantage over both copies of opening 7.
Verify the first actual command difference at the common
alarm. Require both unchanged copies to tip at least twelve
commands later. The response must stay eligible at twelve
seconds, beat both opening distances and make forward
progress after the restart. Require the same motion on
repetition and keep every late veto. An incomplete comparison
earns no gain. Keep the response on Rapier given the
[alerts on eligible walks](../../sdk/discovery/creature_cycle_transfer_result_v1.json)
on CPU MuJoCo and instrumented Jolt.

### 2026-12-25. What remained after the pitch gain

The [first 0.4 seconds](../../sdk/discovery/creature_end_pitch_result_v1.json)
ended during a rise. [Comparison 51](../../sdk/discovery/creature_comparison_component_v51.json)
followed the [same programs on fresh starts](../../sdk/discovery/creature_pitch_duration_result_v1.json)
to 2.2 seconds. Both readers verified the 32 ungraded starts
and 128 scored starts, 42,240 commands and 211,200 solves.
The first contact decisions and early vetoes on all 128
scored starts matched the earlier test. Paired minima in the
original window differed by less than 0.00000038.

**A larger turn without a recovery.** At 80 degrees all
48 active starts again stayed above their own starting
alignment and beat their strongest fresh brake over solves
120 through 240. Only 24 cleared the matched shallow
start throughout. All 48 improved beyond solve 240 and
then fell below their own initial alignment. None beat
its strongest braking floor over the longer interval.
All 16 steep brakes reached their highest later alignment
at the last solve. At 20 degrees all 48 active starts
missed the local gain and stayed inside the joint limits.
All 16 shallow brakes crossed a hip limit by the end.

The table shows peak alignment at 80 degrees, rounded to
three decimals. A value of one is upright and zero means
the torso up axis is horizontal. Each cell covers four
slot rotations on one pose. Keep all readings, including
joint failures. The brake column gives the final reading,
which is also its peak in the longer window.

| Prepared body and roll magnitude | 141 | 135 | 222 | Brake |
| --- | ---: | ---: | ---: | ---: |
| 19 at 1.45 radians | 0.335 | 0.632 | 0.337 | 0.150 |
| 19 on its side | 0.316 | 0.564 | 0.323 | 0.091 |
| 1 at 1.45 radians | 0.823 | 0.698 | 0.787 | 0.339 |
| 1 on its side | 0.754 | 0.638 | 0.727 | 0.208 |

Twelve active starts cleared 0.75 and none cleared 0.90.
All twelve above 0.75 had a hip veto. Only program 135
kept any steep starts inside all joint limits. Those
twelve also fell. None reached the controller stance.

**Ordering the decline.** Both [contact and rotation calculations](../../sdk/discovery/creature_peak_support_result_v1.json)
found the first peak between solves 293 and 506. The first
loss above 0.00001 came one solve later on 24 starts and
two solves later on 24. The next change in loaded parts
followed that loss by one to 160 solves. Pitch contributed
more than roll to both the rise after solve 240 and the
subsequent decline on every steep active start. None loaded
three distal segments together after the early endpoint.
Only the torso carried load on every final sample in this group.

**Why a final warning may be too late.** The
[initial margin analysis](../../sdk/discovery/creature_duration_margin_result_v1.json)
passed 401 synthetic checks and stopped before writing any
forecast. A loop assigned an input name to the output stream
variable. The [successor](../../sdk/discovery/creature_duration_margin_result_v2.json)
reproduced that error and checked the corrected path with
a four-cell synthetic batch. Two new readings agreed on
all 33,792 commands. The first read remains invalid.

| Rate used and forecast horizon | Matched first alert | Early | Missed | Quiet on 76 clean starts |
| --- | ---: | ---: | ---: | ---: |
| Measured, five solves | 48 | 4 | 0 | 76 |
| Delivered, five solves | 0 | 0 | 52 | 76 |
| Measured, ten solves | 40 | 12 | 0 | 76 |
| Measured, twenty solves | 40 | 12 | 0 | 76 |

At five solves only four matched first alerts left an entire
command of notice. The four early alerts preceded the crossing
by seven solves on the same rear preparation under program
222. A later alert gave two solves of notice. Preserve the
first result. All 36 steep crossings occurred with opposing
motor torque at its cap and outward constraint torque of
greater magnitude. The comparison covers two terms in the
joint equation. It cannot isolate the acceleration.
Thirty-two occurred before the peak. A late demand for more
opposing velocity cannot raise the same motor cap.

**How much can shifting load do?** In each solve the
[projection](../../sdk/discovery/creature_upright_moment_result_v1.json)
uses the torso up axis crossed with world up. Its dot
product with angular velocity gives the instantaneous
rate of change of alignment. Project the contact moment
about the whole-body mass center in that direction. The
direction changes with the body. The integrated projection
alone cannot predict the rotation.

On all 48 active steep starts the projected contact impulse
was positive over solves 1 through 240. It was negative over the
60 solves ending at peak and the following 60. Moving all
positive vertical force to the best reported point at each
solve could give a positive bound in 40 of the first windows
and all 48 later windows. The eight negative upper bounds
before peak involved both rear poses under 135. The best
point would have needed another 63 to 81 mm of favorable
horizontal reach to reach zero in that calculation.

**What remains after friction.** [Reserving normal force](../../sdk/discovery/creature_friction_reserve_result_v1.json)
for each measured tangential demand reduced the available
change. The table counts positive upper bounds across the
same 48 steep active starts. Each side of the peak covers
0.1 seconds. The single peak solve belongs to the first
window.

| Allowed destinations and load | Through peak | Peak solve | After peak |
| --- | ---: | ---: | ---: |
| Every reported point | 40 | 36 | 48 |
| Only loaded points | 40 | 36 | 48 |
| Loaded points with friction reserve | 16 | 8 | 20 |
| Only the prepared end with reserve | 8 | 4 | 8 |
| Only the opposite end with reserve | 0 | 0 | 0 |
| Only the torso with reserve | 8 | 4 | 16 |

With the reserve, four starts retained a positive upper
bound on both sides. They were the four repetitions of
222 on body 19 at the exact side roll. All four crossed
a hip limit. No steep active start without a crossing
had a positive bound in the first window. These calculations
hold the recorded trajectories and horizontal forces fixed.
A realizable motor response remains open. Change the
coordinated approach to loading and the contact positions
before another attempt to redistribute force alone.

### 2026-12-25. Following the rise for six more cycles

[Comparison 50](../../sdk/discovery/creature_comparison_component_v50.json)
extends the [earlier test](../../sdk/discovery/creature_end_pitch_result_v1.json)
because the [48 steep active starts](../../sdk/discovery/creature_pitch_crossing_result_v1.json)
were still improving their vertical alignment when the
recording ended. Their [pitch change](../../sdk/discovery/creature_pitch_turn_result_v1.json)
accounted for most of that improvement. The earlier same
program comparisons with the shallower start still stand.

The [duration rule](../../sdk/discovery/creature_pitch_duration_design_v1.json)
changes the recording length on fresh starts. Keep the four
matched placements, both angles, three strokes, braking and
four balanced rotations. Preserve every motor command,
contact reaction and native solve. Compare the shortest
record first. The longer comparison begins with the very
last sample of that record and spans 216 additional commands
at 120 Hz. A later veto affects the longer comparison. The
old endpoint stays in both records.

The final 180 solver intervals cover a whole stroke cycle.
Compare its minimum, including both endpoints, with that
same start at solve 240. A temporary maximum cannot earn a
gain for that cycle. Record the closest joint margin and
when ground load, posture and support changed. Crossing an
alignment marker or activating the stance controller cannot
establish sustained standing. Keep preparation separate from
entry and from the [walking observations](../../sdk/discovery/creature_cycle_watch_result_v2.json).

### 2026-12-25. The time left at the speed warning

[Comparison 49](../../sdk/discovery/creature_comparison_component_v49.json)
separates the time before a foot returns from the time
remaining to prevent a reversal. Eight ungraded and 32
scored starts completed [independent replay](../../sdk/discovery/creature_cycle_watch_result_v2.json).
The speed alarm fired at command 1098 on body 2 and 1096 on
body 4, on both signs and both repetitions. Opening 7 was
silent throughout. The angle alarm came late
on all eight strides. Requiring both conditions did too. Two
repetitions on each sign give four body and sign cases.

[Comparing both histories](../../sdk/discovery/creature_passive_comparison_result_v2.json)
required checking the attempt, cell, clock and two digest
links for each pair of files. The [initial count](../../sdk/discovery/creature_passive_comparison_result_v1.json)
stopped after 79,709 pairs. It had included a Windows
access log under the request prefix. Keep the attempt
invalid. Two new readings checked the exact messages and
both access records independently. Each access record
reported a single refusal followed by a recorded request.
Both new passes reproduced the initial count error and
all preceding pairs. Only the attempt and the
verified link values could differ. Both readings found
identical remaining bytes on 111,400 paired records. This
addresses whether the observer affected these walks. It
does not measure overhead or predict a new start.
Every opening stayed eligible. Every other walk tilted.
After tilt, four walks exceeded 1.1 radians at the rear right
knee, first at boundary 1307. Keep all 22 crossings and
the combined veto.

**Where the time went.** The alarm came 49 to 55 commands
before the measured rear left contact on the old responses.
In the [unchanged stride](../../sdk/discovery/creature_warning_window_result_v1.json)
the rear left foot was still present for 36 or 37 commands
from that alarm. The center of mass was moving backward on
both the heading and world X axes. The negative run containing
the alarm had begun two to four commands earlier. Over 24
commands, acceleration one cycle earlier contributed more
to the speed comparison than the current slowdown did. In
the last twelve commands the current slowdown dominated.
Opening controls moved forward at the paired times.

**Where the body was.** The [two geometry calculations](../../sdk/discovery/creature_cue_footprint_result_v1.json)
used the static center and a projection incorporating its
velocity and height. Body 2 had just lost front left contact.
Both projections lay outside the remaining triangle. Body 4
lost front left contact one or two commands after the alarm
and both points went outside. The moving point was also
outside at those times on all eight eligible openings.
An outline of contact points cannot establish force or
determine failure.

The longest preceding forward intervals with rear left
presence overlapped the two interior measurements on every
stride at commands 1075 through 1091. This is a retrospective
intersection. The [old switch at 1080](../../sdk/discovery/creature_timed_return_result_v1.json)
already lay in it and advanced the tilt failure. A new
response can test whether briefly interrupting the reference
and then rebuilding it will arrest the reversal. Require
same-state motor comparisons followed by a new physical
comparison. Keep prevention of the earlier reversal open.

**Would the warning travel across engines?** The
[archived comparison](../../sdk/discovery/creature_cycle_transfer_result_v1.json)
used all 92,160 pre-command records from the [64 earlier walks](../../sdk/discovery/creature_stride_transfer_result_v1.json).
It measured notice to the first veto, a different endpoint
from the rear left contact used above. All 32 pairs of
repetitions had matching first alerts and dispositions.

| Recorded image | Opening 7 | Continuing stride 187 |
| --- | --- | --- |
| Rapier | Eight quiet, eligible starts | Eight warnings 65 to 79 commands before tilt |
| CPU MuJoCo | Eight quiet, eligible starts | Four warnings among eight eligible starts, all on body 2 |
| Instrumented Jolt | Four warnings on four eligible starts, two before a joint veto and two early tilt losses | Six warnings on six eligible starts and two early tilt losses |
| Stock Jolt | Four alarms with unknown effort and no other veto, two before a joint veto and two early tilt losses | Six alarms with unknown effort and no other veto, plus two early tilt losses |

All 16 matched Jolt clocks agreed. Stock effort remains
unknown. Neither Jolt build can catch the early losses
with a sensor that first fires at command 522. On both
signs of body 2, the eligible CPU strides were already
moving backward along the heading when they warned.
Requiring a negative speed at the alarm alone would
retain these four false indications. Keep any response
specific to the Rapier experiment. The other images need
separate evidence of benefit and protection of clean walks.

### 2026-12-25. Checking a completed walk before a fresh pilot

[Comparison 48](../../sdk/discovery/creature_comparison_component_v48.json)
separates an [invalid pilot](../../sdk/discovery/creature_cycle_watch_interruption_result_v1.json)
from a missed warning. The observer used the same signed
reach packets as the earlier comparison. The host accepted
the first packet and the journal held every request. The
[completed walk grader](../../sdk/discovery/creature_feedback_observation.py)
recognized only the original reach plan and stopped on the
first opening. The owner retained a false final binding flag.
Its independent reader recorded one claimed start and zero
accepted walks. Keep the error, seven unused pilot slots and
32 withheld starts.

An initial offline check expected a successful owner and
stopped at that condition. A second required the actual
refusal, checked the saved journal independently and reproduced
the exception at the plan check. Neither read created a world.

The [second design](../../sdk/discovery/creature_cycle_watch_design_v2.json)
pairs only the named successor with the unchanged reach input,
controller and host. The [regression test](../../sdk/discovery/test_creature_cycle_watch.py)
calls the production grader on the saved walk. Both historical
rehearsals first reproduce the original refusal and check the
successor against the same archived walk. They then reconstruct
all 40 earlier [reach histories](../../sdk/discovery/creature_reach_return_result_v1.json)
through the completed walk grader and the aggregate decision.
Every grade and journal agrees. A new pilot still has to
complete all eight walks and both forms of independent review.
No motion result follows from these replays.

### 2026-12-25. Testing the warning at command time

[Comparison 47](../../sdk/discovery/creature_comparison_component_v47.json)
checks the [cycle comparison](../../sdk/discovery/creature_own_period_result_v1.json)
before the controller replies. The [observer](../../sdk/discovery/creature_cycle_watch.py)
projects mass-weighted velocity onto the horizontal forward
axis. It compares each sample with the same point in the
preceding period, 360 commands for opening 7 and 260 for
stride 187. Starting at command 520, three consecutive losses
above 0.2 m/s set the warning. The tilt and contact responses
remain unchanged. Use the pre-command samples through the
original tilt trigger on continuation arms and all commands
on the stable reference.

The [independent reader](../../sdk/discovery/check_creature_cycle_watch_replay.py)
checks the previous reply, contact sites, velocity, angle and
first alert from each native request. The deadline is the
subsequent measured rear left support addition on the two
return arms. The observer cannot read this future event.
Require 24 to 260 commands of notice on all eight original
stride continuations and no alerts on eight controls. Two
repetitions on four body and sign pairs still describe only
those four assignments. A timing result cannot establish a
better response or increased travel.

The first full rehearsal incorrectly expected the combined
result to pass because the timing study had passed. On the
earlier walks both orders on body 4 crossed a knee limit on
side 0 with reach and side 1 with return after tilt. The
second rehearsal required these same four vetoes, the original
warning times and the same 32 journals. All three matched.
Keep timing, delivery and motion outcomes distinct.

### 2026-12-25. Pitch gain and delayed crossing

[Comparison 46](../../sdk/discovery/creature_comparison_component_v46.json)
records the [measured change of placement](../../sdk/discovery/creature_end_pitch_result_v1.json).
The four exposed body and roll pairs give four comparisons.
Each brake and active stroke occupied all four batch positions.
At 80 degrees all 48 active starts had a positive minimum
gain over solves 120 to 240. At 20 degrees all 48 finished
below their initial alignment. The absolute floor at 80 degrees
beat the best matched 20 degree floor in every active case.
Each code still missed the initial reference in eight starts.

The [force reconstruction](../../sdk/discovery/creature_pitch_turn_result_v1.json)
shows why a projected lever cannot certify a turn. In the
steep active group the normal force lost favorable leverage
on the moving axis at solves 103 to 105. The selected lower
leg never bore weight. The local pitch contribution exceeded
98 percent of the final gain on each path. On body 1 the
full ground moment first opposed inward roll on 20 of 24
active starts even with a favorable vertical contribution.

A separate [timing analysis](../../sdk/discovery/creature_pitch_crossing_result_v1.json)
keeps the original window fixed. At roll magnitude 1.45 the
shallower initial mark was about 0.1132. The steep paths
started near 0.0209. All 24 passed that mark between solves
128 and 168, after scoring began at 120. The 24 exact side
starts passed by solve 13. All 48 ended at their highest
measured alignment, between 0.179 and 0.304 on a scale where
one is upright. Test longer fresh records to locate the peak,
any reversal and later contact or joint changes. Keep the
prepared drop separate from getting into that pose.

### 2026-12-25. Ground support after a pitch change

[Comparison 45](../../sdk/discovery/creature_comparison_component_v45.json)
changes the start after the [repeats](../../sdk/discovery/creature_tuck_repeat_result_v1.json)
lost alignment on every active path. Another choice of stroke
and a change to the initial geometry are separate options. The
[projected path](../../sdk/discovery/creature_end_support_result_v1.json)
suggested that at 80 degrees a larger portion of each motion
could have a favorable lever. The [new comparison](../../sdk/discovery/creature_end_pitch_design_v1.json)
uses no assistance after release. The new start changes height,
orientation and which surface touches first. At a roll of
1.45 radians, the initial vertical component falls from about
0.1132 to 0.0209. A larger gain can leave the torso less upright.
Require all 16 starts per active code at 80 degrees to beat both
the best absolute late floor and the initial vertical component
of the corresponding 20 degree starts, as well as the local
gain and brake tests. Keep raw brakes even when they cross a
joint limit. These four paired poses carry no standing, push
entry, transfer or learning claim.

### 2026-12-25. Repeated loss, changed support and a cycle warning

[Component 44](../../sdk/discovery/creature_comparison_component_v44.json)
closes [four repeats per pose and arm](../../sdk/discovery/creature_tuck_repeat_result_v1.json).
All 48 active starts cleared the joint checks and lost less
vertical alignment than every corresponding fresh brake. The
worst margins for 141, 135 and 222 were 0.01289, 0.01843 and
0.04323. The largest spread of minima for a fixed program and
pose was below 0.00000054. All 64 minima occurred at the final
solve. No observed gain persisted through the late interval.

The [end support calculation](../../sdk/discovery/creature_end_support_result_v1.json)
examined all 15,424 reset and solved states. A signed pitch
increase of 60 degrees on the recorded paths extended the common
run of favorable normal leverage from 43 to 233 samples. Forty
of 48 active histories remained favorable throughout. Eight
rear right histories at 1.45 rad lost the sign. The new angle
would put the torso lowest on body 19. A separate calculation
holding pitch fixed gave 194 common samples at every tested
angle. Neither case measures a new trajectory or allows a root
constraint in a trial.

On [39,798 Rapier observations](../../sdk/discovery/creature_cycle_loss_result_v1.json),
a forward speed drop above 0.20 m/s for three consecutive
commands relative to 260 commands earlier alerted on all eight
fast starts at 1096 or 1098. All eight stable openings alerted
at 643. Measuring [one cycle for each gait](../../sdk/discovery/creature_own_period_result_v1.json)
changed only the opening lag to 360. No opening alerted. The
fast gait retained 49 to 55 commands of warning before the rear
left contact. Nose rise alone or with speed loss gave seven to
nine. The sixteen shared prefixes confirm timing only. Keep
the four body and side cases distinct from their repetitions
and test the warning and any response prospectively.

### 2026-12-25. Repeated motion and batch position

[Comparison 43](../../sdk/discovery/creature_comparison_component_v43.json)
takes the first three programs admissible on every pose from the
[complete ordering](../../sdk/discovery/creature_tuck_motion_result_v1.json).
All three beat the raw brake by the required margin on the four
poses. All three lost vertical alignment. The [repeat](../../sdk/discovery/creature_tuck_repeat_design_v1.json)
keeps the selected programs fixed and rotates each through all
four positions. A single active veto blocks a repeated advantage
for its program. A smaller loss still fails the positive gain
test. A separate comparison checks whether the hip crossings
on the two 1.45 rad brake starts recur on every copy without
crossings on the active or exact side starts. These are four
exposed poses on two bodies. No transfer, learning or recovery
claim follows from the schedule.

### 2026-12-25. Safety and direction through the second load

[Comparison 42](../../sdk/discovery/creature_comparison_component_v42.json)
records the [prepared motion search](../../sdk/discovery/creature_tuck_motion_result_v1.json).
At solve 79, 729 of 972 active starts had gained vertical alignment.
At 120, 667 retained a positive gain. At 240, none did. Every
active start stayed inside the joint limits. The comparison keeps
the 26 brakes with hip crossings in the raw scores. Fifty-eight
programs lost less than the strongest brake on each pose. No
program passed both the positive gain and margin requirements.

The [rotation reconstruction](../../sdk/discovery/creature_tuck_axes_result_v1.json)
covers the selected brake, the best individual stroke and the
first program in the full ranking on each pose. The eight active
histories first differed in applied velocity and force on solve
one. On eleven of twelve traces the first loss of inward rate
followed lower leg loading by three to ten solves. Program 141
on the rear side lost it at 24, moved inward again by 120 and
loaded the lower leg at 125. On all twelve the longitudinal
rotation contributed a larger loss of alignment than the size
of the transverse contribution. These histories cannot identify
a single cause for the reversal.

The separate [Rapier projection study](../../sdk/discovery/creature_approach_speed_result_v1.json)
tested one velocity offset across 104 frames from eight approaches.
The smallest common forward offset was 0.7724 m/s on the recorded
contacts. Optimistic rear left placements with 24 commands of
notice reduced it to 0.5229 m/s. Even with motion in both horizontal
axes the smallest common change remained 0.5112 m/s. A forward
change within 0.20 m/s then worked geometrically on the four body
4 copies alone. These calculations hold each pose fixed, allow
a different placement at every sample and cannot predict how a
physical change in speed would move the body.

### 2026-12-25. Changing the body path through the second load

[Comparison 41](../../sdk/discovery/creature_comparison_component_v41.json)
uses two [prepared CPU cases](../../sdk/discovery/creature_distal_transfer_result_v1.json)
with the earliest and latest knee transfers at 1.45 radians.
On body 19 at the front left the transfer came at solve 25.
On body 1 at the rear right it came at solve 60. At a right
angle on the same two limbs the transfers came at solves 96
and 116. These are anchors for a test in Warp. Agreement
between the engines remains open.

The [search](../../sdk/discovery/creature_tuck_motion_design_v1.json)
varies the other three legs together while preserving the
prepared placement. Use full histories. Count the first
loaded shape, every strict angle violation and the lowest
upward gain throughout the last 0.2 seconds. Compare each
minimum with the largest raw minimum among the thirteen
brakes for that pose, including vetoed brakes. The independent
reader recovers the vertical forces from the constraint
indices and recalculates the guarded targets. A first
schedule check caught an extra brake in the reader at slot
252. Both enumerations now put the last two brakes at slots
231 and 255. No movement evidence follows from those checks.

### 2026-12-25. Long contact and the direction of the first tilt

[Comparison 40](../../sdk/discovery/creature_comparison_component_v40.json)
separates the recorded [contact duration](../../sdk/discovery/creature_reach_return_result_v1.json)
from balance. On eight reaches the rear right contact lasted
43 to 61 commands longer. Tilt arrived one command earlier on
four starts, at the same command on two and two commands later
on two. All missed the walking rule. Preserve the four later
rear right knee violations.

Two independent reconstructions of each diagnostic used the
same 39,798 boundaries on the 32 scored starts. Each stops at
the first veto or the last observed boundary. The moving point
adds horizontal center of mass velocity times the square root
of height divided by gravity to the horizontal mass center.
This constant height approximation ignores angular momentum,
changes of height and later changes of support.

The [lateral interval](../../sdk/discovery/creature_lateral_bound_result_v1.json)
contained that point at acquisition. The vertical component
of the local forward axis was larger in magnitude than the
right axis component at all 24 first tilt vetoes. The
[ground contact triangle](../../sdk/discovery/creature_support_hull_result_v1.json)
missed the point by 37 to 80 mm at acquisition. Allowing
instantaneous legal joint placement at that torso pose
closed the geometric gap only on body 4. The relaxation can
combine incompatible leg positions and ignores speed limits.
Neither this calculation nor reported contact gives the force
on a foot. No common early alarm met the declared rule.

### 2026-12-25. Matching a new command to a measured motor response

[Comparison 39](../../sdk/discovery/creature_comparison_component_v39.json)
keeps the [previous trigger and decision rule](../../sdk/discovery/creature_reach_return_design_v1.json).
Both readers reconstruct the first change from the diagonal
pair to three feet, the twelve active commands and withdrawal.
The rehearsal holds native readback fixed while replacing the
request and its transport record. The reader must veto delivery
on the next boundary. This tests an apparent improvement that
could arise from scoring requests without their consequences.
The first attempt stopped on a schema mismatch. The corrected
pilot still requires 1,200 commands per start. The longer panel
requires 1,440. Contact duration alone grants no walking credit.

The first full synthetic gate stopped after 778 passing tests.
A historical sweep expected the previous runtime in the current
working tree. Verify its original bytes and the earlier clocks at
their exact revisions, plus the reviewed successor on disk and
at its publication. The [two archived exchange rehearsals](../../sdk/discovery/creature_comparison_component_v39.json)
were repeated on the corrected source. The first gate produced
no movement data.

### 2026-12-25. A second load and the time available to move a foot

[Comparison 38](../../sdk/discovery/creature_comparison_component_v38.json)
keeps two mechanisms separate. In the [prepared CPU drops](../../sdk/discovery/creature_cpu_impact_result_v1.json)
the first loaded cap changed in every pair. The early advantage
did not last. The [next contact](../../sdk/discovery/creature_distal_transfer_result_v1.json)
was at the knee end while the foot tip was still clear at reversal.
Even free hinge choices lost a clearance solution by solve 120
along every measured torso path. Test changes to that path.

For walking, [two geometric readers](../../sdk/discovery/creature_outer_reach_result_v1.json)
agreed on 210 boundaries after an earlier reader stopped before
scoring. On all twelve histories the nearest reachable point at
loss required 7.64 to 10.93 mm of horizontal motion from the
current foot. A correction starting at acquisition would need
ten or eleven commands in the ideal integrator. Only four to six
were available. The new deterministic reference projects the
extended leg toward the floor and forecasts one command with
measured twist. The independent check uses conjugate rotation
and the hinge circle. It recomputes the motor limits, provider
correction and mapped velocity. The comparison holds prior memory
and observed state fixed. It cannot establish continued support.

### 2026-12-25. Contact location, joint limits and a prepared drop

[Comparison 37](../../sdk/discovery/creature_comparison_component_v37.json)
closes the [Rapier response pilot](../../sdk/discovery/creature_plant_return_result_v1.json)
on 1aade3b0. Program 128 changed six targets at the new support.
Tilt came one command later on both changed returns. Each then
crossed the rear left hip limit twice. All eight histories survive
and the main comparison stays closed. A reader ownership conflict
and its successful separate reconstruction are both retained.

Two reconstructions follow the same cap center on 210 boundaries
of twelve walks. Clearance at loss was 2.98 to 3.92 mm. On the two
pilot pairs the change in downward speed relative to the torso
had the same sign. In the world frame it was +0.04249 and
-0.00210 m/s. A posture intervention needs to account for torso
motion and available joint travel.

The [ordinary hinge screen](../../sdk/discovery/creature_hip_cap_result_v1.json)
tested 84,912 placements against as many straight controls. At 20,
21 and 22 degrees, all eight exposed shapes admit the near hip
cap as the lowest point across both ends, sides and roll angles.
At 20 degrees the narrowest clearance was 1.886 mm and the
smallest signed normal lever was 20.785 mm. The
[paired drop test](../../sdk/discovery/creature_cpu_impact_design_v1.json)
asks whether this geometric opportunity becomes a positive load
and carries through friction and any change in support to a turn.
It leaves entry, durability and standing open.

### 2026-12-24. Distance over fourteen seconds and the first contact change

[Comparison 36](../../sdk/discovery/creature_comparison_component_v36.json)
records a [fresh Warp comparison](../../sdk/discovery/creature_stride_duration_result_v2.json)
under the same weakened actuation. Bodies 0, 12 and 23 retained all
three distance gains. Body 1 lost its last surviving repetition
just after twelve seconds. That repetition had already warned.
The earlier warning on body 0 did not recur.

The [two contact readers](../../sdk/discovery/creature_alert_support_result_v1.json)
agree on all 92,160 decisions. All 16 alerts preceded a rear left
addition followed one command later by loss of the rear right.
Four of fourteen losses missed the proposed twelve-command window
for the addition. These were observations during unchanged 187.

The [Rapier test](../../sdk/discovery/creature_plant_return_design_v1.json)
takes the first contact change after the warning. Test a new
command only if the original diagonal remains intact and the rear
left joins alone. Compare the measured contacts with the continued
return and inspect the exact readbacks before attributing motion.
A presence bit gives no normal force.

### 2026-12-24. The first command past twelve seconds

[Comparison 35](../../sdk/discovery/creature_comparison_component_v35.json)
preserves the [original refusal](../../sdk/discovery/creature_stride_duration_refusal_v1.json).
At decision 1440 the opening worked on both saved observations.
The declared stride failed on both. The original Rust discovery
clock ended there even though the host planned another two seconds.
The first integration check exercised the schedule and missed the
compiled limit. The replacement gate restores both actual inputs.

A separate development image changes that limit only for 187.
The replay matched all 9,600 previously delivered records. Both
interfaces agreed on 480 additional commands, including 478
held-pose checks. Only fresh movement can answer the [duration
question](../../sdk/discovery/creature_stride_duration_design_v2.json).
All original panel roles, warning rules, scores and vetoes stand.

### 2026-12-24. A third contact and a held motor target

[Component 34](../../sdk/discovery/creature_comparison_component_v34.json)
records five studies on the exposed development archive. Imposing
one target for all five solves of each command excluded the
[normal load change](../../sdk/discovery/creature_rocking_hinges_result_v1.json)
on the final window of eight counterstrokes. The [side leverage
test](../../sdk/discovery/creature_side_levers_result_v2.json)
separates wider prepared models from the actual walking bodies.

No fixed stride passed at the [matched warning](../../sdk/discovery/creature_bearing_stride_result_v1.json).
Reading [2,480 observations](../../sdk/discovery/creature_support_geometry_result_v4.json)
placed a third contact between the warning and a change in the
support pair. At acquisition two stride commands met the [foot
and righting tests](../../sdk/discovery/creature_third_contact_result_v1.json).
Only 128 leads. The request has no demonstrated physical effect.

The [duration plan](../../sdk/discovery/creature_stride_duration_design_v1.json)
preserves the earlier horizons while testing two more seconds on
fresh starts. All bodies have been exposed. No outside data,
training or qualification enters this comparison.

### 2026-12-24. Six more bodies and a late warning

[Component 33](../../sdk/discovery/creature_comparison_component_v33.json)
binds the [Warp result](../../sdk/discovery/creature_stride_breadth_result_v1.json)
to 31 receipts on 0b532479, including the refused first warning
read. All six exposed bodies used the same command and controller
build in both motor conditions. Program 187 kept every impaired gain
and every nominal walk on three. All 72 candidates changed targets
on a matched input at decision 181. Separate runs already differed
earlier in their solved motion, including pairs of unchanged controls.

The previous three-observation lean signal gave 187 to 272 solves
of notice on all ten failures. Two clean starts also triggered.
The latter had less time left than the shortest observed lead.
Treat both as extras and keep the original grade. This observation
comes from previously inspected histories.

The next two questions reuse the existing development archive.
Test held joint demands on the recovery paths. Test alternatives
to the Rapier return on matched stride states. No outside data,
learning or physical outcomes enter either calculation.

### 2026-12-24. Earlier return and the limits of one stride

[Component 32](../../sdk/discovery/creature_comparison_component_v32.json)
binds the [timing result](../../sdk/discovery/creature_timed_return_result_v1.json)
and [ten archive studies](../../sdk/discovery/creature_return_diagnostics_result_v1.json)
on 3f71e75e to 55 receipts, including earlier refusals. All 40
Rapier starts replayed. Switching at 1,080 preserved the early
gain, then brought tilt forward on all eight returns. The lean
reduction reversed and the transverse component dominated at both
checkpoints. A change of support is a separate question.

On the recovery paths, a redistribution across contacts survived
the counterstroke power screen. Torso-only redistribution failed.
Joint demands remain open. Both Jolt alternatives changed commands
on all eight warning inputs. No resulting motion was measured.
The isolated response timing cleared the five percent threshold
in both comparisons with matching bytes. Integration remains open.

The [breadth design](../../sdk/discovery/creature_stride_breadth_design_v1.json)
tests unchanged 187 on six further exposed development bodies.
It separates the two signed starts, clean walking, post-ramp gain
and tracking error. The source is the existing development corpus.
No reserved families, outside data, training or release are involved.

### 2026-12-24. Rapier response, timing and feasibility

[Component 31](../../sdk/discovery/creature_comparison_component_v31.json)
binds 17 comparisons on 6deb7c9e to 85 receipts. Independent
reconstruction retained the earlier declarations for the six
studies that needed a new attempt. Only the [Rapier comparison](../../sdk/discovery/creature_lean_return_result_v3.json)
stepped physical worlds. Its six pilot and 24 main starts delivered
41,760 commands. All eight returns still tilted, ten to fourteen
decisions later than 187. Both repetitions on body 4 sign 1 later
crossed the joint 7 angle limit. No signed case passed both endpoints.

Twelve commands after the [first difference](../../sdk/discovery/creature_lean_return_response_result_v1.json)
all eight were leaning less than controls but more than at the
warning. At decision 1,080 the [paired controller calls](../../sdk/discovery/creature_lean_command_contrast_result_v1.json)
changed five motor targets. The [next test](../../sdk/discovery/creature_timed_return_design_v1.json)
keeps all three controls, adds that clock and requires eight
fresh pilot starts and 32 separate main starts on the same
freeze. The original invalid pilot stays invalid.

The [Jolt comparison](../../sdk/discovery/creature_jolt_following_result_v2.json)
covers only the first 300 commands on 32 exposed histories. The
warning caught eight early tilts 39 to 42 decisions before the
veto and stayed quiet on the other 24 histories. Both programs
tilted on the affected sign. Stock effort remains unknown.
The [preparation comparison](../../sdk/discovery/creature_rapier_prefix_result_v1.json)
found that all eight alternatives changed the drive as well.
An assembled prefix does not establish causal isolation in motion.

For roll, [steering with zero positive slip work](../../sdk/discovery/creature_rocking_slip_result_v2.json)
allowed a favorable impulse at each measured solve. A constant
motor target could not supply the [required compensation](../../sdk/discovery/creature_rocking_torque_result_v1.json)
on 202 of 576 commands. The control failed the extra precision
test on the same 568 commands as the alternative. Keep these
failures distinct from the continuous conflicts.

A [direct allocation test](../../sdk/discovery/creature_composition_direct_result_v1.json)
preserved 46,080 responses with measured reductions of 11.20% and
11.90% in offline response time. File ordering had mixed results.
No owner uses the allocation change in this comparison. The
[receiver trial](../../sdk/discovery/creature_receiver_answer_result_v1.json)
retained 150 isolated transactions including explicit cancellation
and late answers. Test client interruption before live integration.

The unchanged arms reproduced all 7,200 earlier pilot commands
and replies. On the two archive panels the reader rejected 192
altered inputs. Deliberately withholding the changed motor targets
raised the delivery veto on the next sample in eight of eight
cases. The earlier path and argument errors in the tests
remain in the component. Neither exercised a physical world.

Both prospective gates completed 2,066 safety cases and 3,600 adapter
checks in total with 160 verified child shutdowns. The 596 focused tests,
595 closure mutations and 26 role substitutions checked the source
and reader boundaries. These gates used zero physical worlds.

### 2026-12-24. Stopped pilot and an exact rehearsal of the reader

[Component thirty](../../sdk/discovery/creature_comparison_component_v30.json)
closes eight records on 3395f7ce. The [published pilot](../../sdk/discovery/creature_lean_return_result_v2.json)
recorded 7,200 commands. All four workers stopped at the same
horizon assertion before reaching the Rapier path. The six starts
are invalid. There is no grade for the gait and the 24 remaining
starts are withheld. This failure consumes the identities and
does not count against the mechanism.

The [offline check](../../sdk/discovery/creature_lean_reader_check_result_v1.json)
reproduced the failure on all six streams. With the new horizon
restricted to the signed assignment, a second decoder confirmed
the complete technical decision and matching signal digests. A
contained rehearsal then replayed the actual packets and all 7,206
observations. Its partitioned output matched the serial bytes.
The [fresh plan](../../sdk/discovery/creature_lean_return_v3.json)
keeps the same 41,760-command budget and scientific criteria.

The [contact bound](../../sdk/discovery/creature_rocking_direction_result_v1.json)
found two ways to obtain favorable angular impulse if contacts
could be changed freely on the recorded paths. Test what steering
can achieve with measured effort and dissipation before a fresh
start. The [preparation comparison](../../sdk/discovery/creature_rapier_preparation_result_v1.json)
found four complete openings with more inward room before
saturation and no crossings on either body. Their later commands
also differed. Isolate the early part in a separate comparison.

The [response test](../../sdk/discovery/creature_composition_buffer_result_v2.json)
cut composition calls in half in offline replay. The
[message sample](../../sdk/discovery/creature_archive_file_cost_result_v2.json)
and [width check](../../sdk/discovery/creature_archive_file_width_result_v1.json)
favored serial checks of open files on the larger sample. Both
original fixture failures remain in the record. No native speed
claim follows. The [receiver stand-in](../../sdk/discovery/creature_receiver_reservation_result_v1.json)
excluded visits after completed markers while still permitting a
blocked marker. Clients need explicit acknowledgment.

Both prospective gates completed 1,990 safety cases and 2,490 adapter
checks in total with 148 verified child shutdowns. The 558 focused tests,
280 closure mutations and 26 role substitutions checked the source
and reader boundaries. These gates used zero physical worlds.

### 2026-12-24. A CPU gain, late Rapier tilt and the return comparison

[Component twenty-nine](../../sdk/discovery/creature_comparison_component_v29.json)
closes the [matched receiving trial](../../sdk/discovery/creature_stride_transfer_result_v1.json)
on 973517a8. All 80 starts were observed, with 95,504 commands and
191,008 native steps. No shared three-engine gain was established.
The two [motion readings](../../sdk/discovery/creature_stride_motion_result_v2.json)
kept the first refused input mapping. The [lean analysis](../../sdk/discovery/creature_stride_lean_result_v1.json),
[period comparison](../../sdk/discovery/creature_stride_cadence_result_v1.json)
and [restored targets](../../sdk/discovery/creature_stride_reversion_result_v1.json)
motivate a fresh response trial only on exposed Rapier cases.

The [approach study](../../sdk/discovery/creature_rapier_approach_result_v1.json)
identified an event with no new inward target on the final approach.
For recovery, [folded poses](../../sdk/discovery/creature_folded_roll_arc_result_v1.json)
connected the discrete roll angles but the [transition time](../../sdk/discovery/creature_roll_handoff_cost_result_v1.json)
exceeded the available interval. The [braking limit](../../sdk/discovery/creature_rocking_brake_range_result_v3.json)
fell short even at the optimistic endpoints. Preserve the two refused
controls and separate all three calculations from physical results.

The [owner clock](../../sdk/discovery/creature_stride_clock_result_v1.json),
[replay comparison](../../sdk/discovery/creature_stride_replay_width_result_v1.json)
and [response costs](../../sdk/discovery/creature_stride_response_cost_result_v1.json)
separate elapsed and CPU costs. The [receiver experiment](../../sdk/discovery/creature_receiver_entry_result_v1.json)
kept the late marker failure visible. Neither native concurrency nor
automatic resumption follows.

The [first draft](../../sdk/discovery/creature_lean_return_design_v1.json)
and [unlaunched plan](../../sdk/discovery/creature_lean_return_v1.json)
carried the earlier aggregate average of two native steps per command.
Both original Rapier roles gave exactly one. Retain all 38 staged files
and the 548 focused checks. A separate draft setup report also used
the old multiplier. Its replacement reconstructs the counts directly
from the assigned packets. The [corrected design](../../sdk/discovery/creature_lean_return_design_v2.json)
and [new plan](../../sdk/discovery/creature_lean_return_v2.json)
bind 41,760 commands and the same number of native steps.

A zero-world rehearsal reconstructed 15,840 commands and 230
same-state probes. The two readers rejected 120 altered records and
caught the four substituted returns at the next solver boundary.
Those returns used the original measured motor readings on purpose.
The recorded motions cannot answer how the new command affects
the next state.

Both prospective gates completed 1,972 safety cases and 2,490 adapter
checks in total with 148 verified child shutdowns. The 549 focused tests,
455 closure mutations and 26 role substitutions checked the source
and reader boundaries. These gates used zero physical worlds.

### 2026-12-24. A prepared-turn miss, passive warnings and receiving trials

[Component twenty-eight](../../sdk/discovery/creature_comparison_component_v28.json)
records 146 starts, 94,516 decisions and 278,980 solver steps on
6685e8d2. Four native owners retained 110,581 files and 8,347,603,825
bytes. The [reversal](../../sdk/discovery/creature_reversal_pitch_result_v2.json)
missed the signed advantage in every case. The
[paired reconstruction](../../sdk/discovery/creature_reversal_momentum_result_v2.json)
keeps the fixed clocks and excludes every later peak from the
decomposition. It retains the first reader's extraction error.
The [two-channel rule](../../sdk/discovery/creature_rapier_warning_result_v1.json)
caught two more first events than either forecast alone. The
[zero mask](../../sdk/discovery/creature_rapier_mask_result_v1.json) and
[bounded braking](../../sdk/discovery/creature_rapier_braking_result_v1.json)
found no complete intervention. All commands remained unchanged.

The [reader experiment](../../sdk/discovery/creature_signed_reader_width_result_v1.json)
reproduced 23,040 historical commands across four passes. Four readers
saved 47.4 and 50.2 seconds against serial replay in opposite orders
with higher CPU cost. These were repeated reads of four histories.
Use the [transfer pilot](../../sdk/discovery/creature_stride_transfer_design_v1.json)
to test the new reader on fresh observations. Keep physical work serial.

The two prospective gates ran 1,878 safety cases, 6,420 adapter checks and
196 verified shutdowns. The 502 focused tests, 210 result mutations and
26 role substitutions checked the staged inputs. The early independent
reader reversed the two slots for body 4 on its second repetition.
The correction uses the original signed slots.

The first pilot gate stopped before motion. Godot rejected the decoded
repetition `0.0` because membership in an integer list distinguishes
numeric types. The same packet with integer zero passed. The revised
check admits the exact wire values `0.0` and `1.0` subject to the role.
The original pilot packet passed and all twelve counterexamples
failed in the isolated replay. The [component](../../sdk/discovery/creature_comparison_component_v28.json)
keeps the three checks under `prepublication_notes.refused_gate` and
retains the failed diagnostics. The transfer work through publication
used zero new worlds.

### 2026-12-24. One sustained stride gain and a refused preparation

[Component twenty-seven](../../sdk/discovery/creature_comparison_component_v27.json)
records the fresh [full Warp repetitions](../../sdk/discovery/creature_stride_repeat_result_v1.json)
and [first differences](../../sdk/discovery/creature_stride_repeat_miss_result_v1.json)
on 9ecca5ad. Three selected programs each ran on four exposed
conditions in three rounds. Each comparison used the best of six
eligible returns from the same opening. The 12 pilot starts were
separate. Program 187 cleared every veto. Its smallest short and
long margins were 0.206992 and 0.687472 m. The earlier short summary
truncated the value to 20.69 cm. The cases retain the exact values.
The two other programs each missed once. Preserve both failures.
Mean forward speed after the ramp remained below 0.20 m/s on all
twelve survivor starts.

The 13 owners retained 35,181 files and 23,289,992,869 bytes across
207,360 commands and 1,036,800 solves. Owner time totalled 13,312.501
seconds, including 5,188.643 worker seconds. External verification
added 1,402.636 seconds. The [scheduling estimate](../../sdk/discovery/creature_stride_repeat_layout_result_v1.json)
supports testing one admission per eleven pairs at the original
width. It does not measure a speedup.

The [invalid pilot](../../sdk/discovery/creature_reversal_pitch_result_v1.json)
stopped despite agreement of the native readers. The [history check](../../sdk/discovery/creature_reversal_reset_review_result_v1.json)
isolated the reset dispatch. Keep the same physical question with
fresh identities. The [Rapier rehearsal](../../sdk/discovery/creature_rapier_warning_rehearsal_result_v2.json)
checked a retrospective warning rule without changing the controller.
The [copy comparison](../../sdk/discovery/creature_signed_copy_budget_result_v3.json)
determines the repeat budget for a later targeted trial, with
separate stock and instrumented Jolt accounting. These results use
local development evidence. No external asset or model was added.

The three prospective gates completed 2,457 safety tests and
3,120 Rapier adapter checks. Their 196 cleanup reports cover the two
Rapier roles and the reversal gate. Owner time totalled 814.49 seconds.
The 376 focused tests, 140 closure mutations and archived replay
ran separately. The earlier entry-point check stopped before calling
the CPU owner. No prepublication check started a world.

### 2026-12-23. Continuing travel and the duration of a gain

[Component twenty-six](../../sdk/discovery/creature_comparison_component_v26.json)
binds the readings on 8aeb76ca to two separate prospective comparisons.
The [short sweep](../../sdk/discovery/creature_stride_sweep_result_v2.json)
keeps all 216 settings, 864 signed candidate cases, 144 fresh controls
and the separate 32-start pilot. The strongest minima belong to 187,
2 and 109. All passed the four short cases. Joint crossings affected
438 candidate starts. No short gain counts as sustained walking.
The earlier interrupted attempt retains its own invalid and withheld
starts. No observation from it contributes to this ranking.

The [cost projection](../../sdk/discovery/creature_stride_confirmation_budget_result_v1.json)
suggests six pairs and five pairs should fit the one-hour limit
in separate jobs. The estimate for eleven pairs exceeds it. Check
those estimates against the worker and verification clocks. Report
the remaining owner time separately when it includes several stages. The [long comparison](../../sdk/discovery/creature_stride_repeat_design_v1.json)
requires all repeats on both impaired development bodies and both signs.
The [other intervention](../../sdk/discovery/creature_reversal_pitch_design_v1.json)
changes the initial command on the two coupled inverted placements,
with six unchanged controls. The two comparisons use separate runtimes.

The [refused warning comparison](../../sdk/discovery/creature_rapier_warning_delivery_result_v1.json)
confused the old target field with the original request. The
[reconstructed delivery](../../sdk/discovery/creature_rapier_warning_delivery_result_v2.json)
keeps the request, applied velocity and measured rate separate.
No rounding change explained any of the four disagreements. The
earlier unused offline seed differed from all 32 launch packets.
The union of the two warnings covered all seven first events, with
two false alerts on the same evidence. Freeze a fresh observational
comparison before trying any response. This adds no training, sealed
evaluation, qualification or release evidence.

The full preflight verified 7,064 safety checks and 490 cleanup reports
across fourteen owners. Their combined wall time was 4499.92 seconds.
The 275 focused tests and 80 closure mutations are separate.
The archive readers also checked the earlier short commands, 14,400
full-length commands and 96 historical turn windows. All 4 preflight
refusals remain in the review record. None of these checks ran a world.

### 2026-12-23. Support impulse, signed warnings and a compact timeout

[Component twenty-five](../../sdk/discovery/creature_comparison_component_v25.json)
binds the measurements on 7ae5d23e and the new declarations.
The [support screen](../../sdk/discovery/creature_leverage_pitch_result_v1.json) and four independent
archive comparisons retain the miss. More reach coincided with less
initial impulse and motion was mixed at the first lost degree.
[All 32 directed cases](../../sdk/discovery/creature_lever_event_order_result_v1.json) retained load through
the loss, with opposition from solve one. A later reversal cannot
explain the onset of this contribution.
The [signed review](../../sdk/discovery/creature_signed_approach_result_v2.json) and
[one-command test](../../sdk/discovery/creature_signed_warning_result_v2.json) use the same 128 main starts.
Measured rate warned on all four CPU MuJoCo crossings and all eleven on
each Jolt image. It also raised more false alarms than requested
velocity.
On Rapier, both warnings fired at three first crossings. Each warning
alone caught two more. Inspect the delivered commands and measured
motion through those four disagreements. Test any combined warning for
false alarms on fresh starts.

The [timeout](../../sdk/discovery/creature_stride_sweep_result_v1.json) and
[accounting](../../sdk/discovery/creature_stride_interruption_result_v1.json) retain all 1,040
dispositions. Only the 32 full pilot starts have independent
behavioral readback. The [new schedule](../../sdk/discovery/creature_stride_segments_design_v2.json)
keeps all starts fresh and uses whole batches. Preserve the
one-hour ceiling, original tie rule, vetoes and required repetitions.
The earlier fixture failures, interrupted writes, timing refusals
and unverified starts remain in their own records.
Thirteen staged owners took 2,993.78 seconds for 5,590 controls, 416
cleanup checks and thirteen runtime probes. The 33,215 retained files
total 3,098,005,278 bytes. The 200 focused tests, independent readers
and replay ran separately. The four-reader pass covered 16 pairs in
173.51 seconds and used 241.08 CPU seconds. All thirteen rehearsals ran
without physics.
[Four complete suites](../../sdk/discovery/creature_mechanics_kernel_result_v1.json)
each returned the same 17,641 observations. The first order saved only
4.221 seconds (3.16 percent) and the other saved 21.714 seconds (15.07
percent). Keep the original vector products.
The [Rapier overlap](../../sdk/discovery/creature_signed_paired_warnings_result_v1.json)
and both original forecasts retain their separate claim limits.
These results apply to development only. They authorize no training,
adoption, qualification or release.

### 2026-12-22. Signed openings, contact geometry and continuing gait

The [twenty-fourth comparison](../../sdk/discovery/creature_comparison_component_v24.json)
reconstructs the [signed pilot and full starts](../../sdk/discovery/creature_signed_feedback_result_v2.json)
at c8f9e0e6. The owner inventories contain 396919 files. Count 96
Jolt shutdown witnesses and 192 empty intervals separately from motion.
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

The [first reported veto](../../sdk/discovery/creature_signed_veto_clock_result_v1.json)
uses a zero-based command index and one-based completed samples.
The [joint replay](../../sdk/discovery/creature_stride_opening_limits_result_v1.json)
uses compiled and serialized bounds on the original Warp streams.
The [placement check](../../sdk/discovery/creature_prepared_leverage_result_v1.json)
measures geometry and potential energy before movement.
The [receiver comparison](../../sdk/discovery/creature_receiver_dispatch_result_v1.json)
measures attempted entry into a sentinel with the actual copy path.
Across 48 schedules, the receiver prevented all eight extra visits
through the adapter. Each body still admitted a direct visit to the
recording stand-in after acknowledged cancellation. A late direct marker
reached it too. Keep the integration veto.

The [preflight records](../../sdk/discovery/creature_comparison_component_v24.json)
retain two early stops on the placement route. A test reported front
support with zero front impulse. Keep the refusal and test the wrong
end with positive impulse as well. The next input check stopped before
assigning a gate identity. The runtime fingerprint included discovery
source files. Two comparisons against Git traced the difference to
28 edits and 27 additions. The interpreter, installed runtime, GPU
binding and both core images matched. The first correction changed
only that fingerprint. Neither stop measured recovery.

On the next tree the CPU gate passed all 907 controls. The first
stride owner completed 35 controls before the graph fixture refused
the discovery build. Verify the five cleanups, empty claim set and
four unstarted partitions. The original CPU pass and all 53 source
files remain bound to that earlier tree. The new revision changes
three modules and adds one test module. Reconstruct all four changes
and the five declarations before accepting the updated CPU bindings.

Each stride gate keeps the 398 previous controls. Three suites use
the scalar baseline and seven require the earlier batch build. The
other suites use the discovery build. The 16 additional controls
compare compiled inputs, all five motor conditions, two creature
plans and swapped image refusals. Inspect the recorded commands
before launch and during independent review. No physics ran in
these checks.

The first publication audit refused the draft after six successful
synthetic gates. A summary step omitted the three measured hosts from
the veto-clock declaration. The retained declaration was complete.
Keep the rejected component, 55 files, audit, console and original
gate receipts. Restore the full declaration and check all eight changed
source references and the one changed runtime file. The populations,
motor inputs, controls, ranking and stop rules remain fixed. Repeat
all six gates on the corrected tree. All four archive rehearsals
matched on 16 pairs, 16,640 commands and 83,200 samples after excluding
only elapsed time per pair. Keep the 64 negative cases and 352 checks.
The gate and this refusal establish only how the review proceeded.

On the corrected tree the supplemental audit asked both records for
the field named pilot. The independent reader uses route for that
panel. Retain the rejected audit, its output and the corrected copy
under durable evidence in
`sdk2-signed-role-lookup-v1-a-verification-be0a0175c1334e869ef9e1538d5affaf/receipt.json`
with SHA-256
`a24f208b999e999b26e153079b9209ab78eba6c4e74c08b507533b6b93e17d8a`.
Changing only the lookup reproduced the intended match on 64 pilot
and 128 main starts. All 14 missing, altered or swapped cases failed.
The repeated full read verified all 192 starts. The signed panel
remains ineligible because of its delivery failures.

The cost comparisons retain the first synthetic counting refusal,
a nonpositive timing interval and a malformed fixture. Both the
[isolated check](../../sdk/discovery/creature_gate_compare_cost_result_v3.json)
and the subsequent suite comparison used all 3,840 original rows.
All five suite runs retained the seven tests. The first checked every
retained result with both comparators. In the two timed pairs the new
comparison saved 10.09 seconds (18.64%) and 26.23 seconds (35.98%). CPU
time fell by 17.74% and 20.83%. Use the exact replay path with the
original failure diagnostics.
A two-thread replay checked 18,624 payloads with independent decoders.
With polling, separate files took 83.47 seconds and two append streams
took 26.77. With notifications the times were 86.46 and 12.00 seconds.
The append streams with notifications beat the original on all 16
matched comparisons. Test process boundaries and interruption before use
in a native run.
These comparisons add no new external data, qualification evidence
or permission to train.

### 2026-12-22. Jolt shutdown, leg travel and opposition to turn

The [twenty-third comparison](../../sdk/discovery/creature_comparison_component_v23.json)
retains the [first signed transfer refusal](../../sdk/discovery/creature_signed_feedback_result_v1.json).
Two independent [message reconstructions](../../sdk/discovery/creature_jolt_exit_sequence_result_v1.json)
matched 4,234 observations and 4,205 replies. Two stock starts with
access retries exited cleanly. A retry on the instrumented start with
the assertion does not establish its cause. Separate output streams
cannot establish the order of the assertion and the terminal message.

At Godot revision 5b4e0cb0f the [pool destructor](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Core/FixedSizeFreeList.inl#L8-L14)
checks that all slots are free. The [job system](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/spaces/jolt_job_system.cpp#L150-L172)
collects completed work after a step. The [server](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/modules/jolt_physics/jolt_physics_server_3d.cpp#L1611-L1634)
requires active physics to reach that path. Jolt handles [an empty space](https://github.com/godotengine/godot/blob/5b4e0cb0fd279832bbdd69fed5354d4e5ad26f88/thirdparty/jolt_physics/Jolt/Physics/PhysicsSystem.cpp#L190-L205)
separately. The pool file and job implementation and header match the
local instrumented source byte for byte. The server, space and physics
system sources differ. Treat delayed collection as a hypothesis. No
pool type, outstanding job or allocation lifetime was observed directly.
The [successor](../../sdk/discovery/creature_signed_feedback_design_v2.json)
tests an empty space after verified removal with the same binaries.
Keep the engine diagnostic veto and record every callback.

[Leg marker accounting](../../sdk/discovery/creature_continuing_travel_result_v1.json)
covers 691,200 retained solves across 96 starts. A distal marker is
neither the instantaneous contact point nor a measure of slip. The
[geometric comparison](../../sdk/discovery/creature_stride_envelope_result_v1.json)
bounds ideal reference motion without a loaded-body prediction.
The separately reconstructed [turning impulses](../../sdk/discovery/creature_turn_moment_reversal_result_v2.json)
cover 76,800 retained CPU solves. The direction of the contact moment
helps prioritize leverage tests. It cannot isolate the effect of
changing contact geometry. No holdout or training data was added.
