"""Development provider for a bounded, clocked gait correction.

The schedule changes a velocity request. It cannot set a joint position,
advance the engine clock, or change the host's composition and safety limits.
"""
import copy
import math

import creature_batch as base
from creature_batch import require
from showcase_model import validate_descriptor

PROVIDER = "creature_clocked_gait"
VERSION = "untrained_wave_v1"
KIND = "bounded_creature_wave_correction_v1"
ORDER = ("front_left", "front_right", "rear_left", "rear_right")
MOTORS = [limb+"_"+joint+"_motor" for limb in ORDER for joint in ("hip","knee")]
PARAMETERS = ("period_steps","swing_steps","front_lag_steps","knee_peak_mrad")
CLOCK = (360,72,90,1835)


def schedule(values):
    require(type(values) is dict and set(values) == set(PARAMETERS)
            and all(type(v) is int for v in values.values()), "Gait parameters")
    period, swing, lag, peak = (values[k] for k in PARAMETERS)
    # Keep nominal limb order and never ask two legs to swing at once.
    require(336 <= period <= 384 and period % 2 == 0 and 54 <= swing <= 82
            and 72 <= lag <= 108 and swing <= min(lag,period//2-lag)
            and 1450 <= peak <= 1950, "Gait phase or clearance bounds")
    return period,swing,lag,peak


def shape(step, wave, limb):
    period, swing, lag, peak = wave
    offset = (lag if limb.startswith("front") else 0) + (period//2 if limb.endswith("right") else 0)
    phase = (step-offset) % period
    lifting = phase < swing
    x = phase/swing if lifting else (phase-swing)/(period-swing)
    hip = (1 if lifting else -1) * (.60*x*x*(3.-2.*x)-.30)
    knee = (peak/1000.)*math.sin(math.pi*x) if lifting else 0.
    return hip,knee


def wave_delta(step, wave):
    # Canonical positive flexion. The legacy host sign belongs to the engine
    # adapter. Compare two clock references, leaving baseline feedback intact.
    require(type(step) is int and step >= 0,"Gait clock")
    return [max(-.25,min(.25,8.*(goal-control)))
            for limb in ORDER
            for goal,control in zip(shape(step,wave,limb),shape(step,CLOCK,limb),strict=True)]


def candidate(value):
    require(type(value) is dict and "schedule" in value,"Gait profile")
    schedule(value["schedule"])
    root = base.profile({k:v for k,v in value.items() if k!="schedule"})
    require(root["factor"]==0 and root["id"].startswith("wave_"),"Gait identity")
    return dict(root,schedule=copy.deepcopy(value["schedule"]))


def propose(core, request, value):
    value = candidate(value)
    validate_descriptor(request["descriptor"])
    model = dict(kind=KIND,candidate=value,trained=False)
    require(request["provider_id"]==PROVIDER and request["expected_provider_version"]==VERSION
            and request["provider_memory"]["provider_id"]==PROVIDER
            and request["expected_model_id"]==value["id"]
            and request["expected_model_sha256"]==core.canonicalize_json(model)["sha256"]
            and request["expected_training_corpus_id"]=="untrained_no_training_corpus"
            and request["expected_training_corpus_sha256"]==core.canonicalize_json(base.EMPTY_CORPUS)["sha256"],
            "Gait identity or model binding")
    command = request["command"]
    step = request["state"]["semantic_step"]
    require(command["valid_from_step"]==step==command["valid_through_step"]
            and command["phase_progression_mode"]=="clocked" and command["gait_family_id"]=="lateral_wave"
            and command["gait_amplitude"]==1. and command["speed_class"]=="walk"
            and command["desired_planar_velocity_task_m_s"]==dict(x=.2,y=0.,z=0.)
            and command["desired_heading_rad"]==0. and command["desired_yaw_rate_rad_s"] is None,
            "Gait command or phase")
    rows = request["deterministic_baseline"]["ordered_commands"]
    limits = request["safety_envelope"]["ordered_actuator_limits"]
    require([r["actuator_id"] for r in rows]==MOTORS==[r["actuator_id"] for r in limits]
            and all(r["maximum_absolute_correction_rad_s"]==base.MAXIMUM_CORRECTION
                    and r["maximum_slew_per_step_rad_s"]==base.MAXIMUM_SLEW for r in limits),
            "Gait actuator order or envelope")
    delta = wave_delta(step,schedule(value["schedule"]))
    memory = copy.deepcopy(request["provider_memory"])
    memory["sequence"] += 1
    return dict(schema_version="sporespore_adaptation_provider_response_v1",
        request_id=request["request_id"],request_sha256=core.canonicalize_json(request)["sha256"],
        status="applied",confidence=1.,support_distance=0.,
        ordered_corrections=[dict(actuator_id=row["actuator_id"],
            canonical_velocity_delta_rad_s=k*row["combined_canonical_target_velocity_rad_s"]+add)
            for k,row,add in zip(value["ordered_coefficients"],rows,delta,strict=True)],
        next_memory=memory,
        provenance=dict(provider_id=PROVIDER,provider_version=VERSION,
            model_id=request["expected_model_id"],model_sha256=request["expected_model_sha256"],
            training_corpus_id=request["expected_training_corpus_id"],
            training_corpus_sha256=request["expected_training_corpus_sha256"],seed=request["seed"],
            engine_specific_logic_used=False,direct_world_access_used=False,weights_mutated=False,
            physical_acceptance_authority=False),
        candidate_experience=None,
        diagnostics=["untrained clocked schedule within declared walk support"],
        physical_acceptance_authority=False)


class GaitCell(base.CreatureController):
    def __init__(self, core, declaration, *, seed, phase_mode="clocked"):
        require(phase_mode=="clocked","Scheduled development clock")
        value = declaration["profile"]
        self.scheduled = "schedule" in value
        if self.scheduled:
            value = candidate(value)
            declaration = dict(declaration,profile={k:v for k,v in value.items() if k!="schedule"})
        super().__init__(core,declaration,seed=seed,phase_mode=phase_mode)
        if self.scheduled:
            self.candidate = value
            self.contract["provider"]["kind"] = KIND
            self.provider_memory["provider_id"] = PROVIDER

    def proposal_input(self,core,request,baseline):
        packet = super().proposal_input(core,request,baseline)
        if self.scheduled:
            packet.update(provider_id=PROVIDER,expected_provider_version=VERSION)
        return packet

    def proposal_output(self,core,packet):
        return propose(core,packet,self.candidate) if self.scheduled else super().proposal_output(core,packet)


class GaitBatch(base.CreatureBatch):
    Controller = GaitCell
