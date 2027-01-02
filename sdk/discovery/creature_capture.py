"""Compact discovery capture with full live validation and explicit replay limits.

Keep solver inputs, prepared states, every native state/force/capacity sample,
and contact identities. Detailed body observations and contact geometry stay in
full canaries. Compact discovery always needs fresh full-capture confirmation.
"""
import copy
import hashlib
import json
from pathlib import Path
import math

from creature_batch import require
from gpu_quadruped_model import f32
from gpu_quadruped_probe import check_capture
from audit_gpu_batch_execution import same_bits
import creature_righting as righting
import creature_trajectory_search as trajectory

SCHEMA = "locolemotion_creature_compact_capture_v1"
ROOT = Path(__file__).resolve().parents[2]
POLICY = dict(schema_version=SCHEMA, native_reads_changed=False, file_buffering_changed=False,
              substeps_discarded=False, qualification_requires_fresh_full_capture=True)
SAMPLE_FIELDS = ("time_s", "qpos", "qvel", "actuator_force_nm", "joint_force_nm",
                 "batch_contacts", "nefc", "overflow", "warnings")
ROOT_FIELDS = {"schema_version", "cell", "outer_step", "binding", "prepared_time_s",
               "prepared_qpos", "prepared_qvel", "native_targets", "safe_no_actuation", "samples"}


def options(c):
    mode = c.get("capture_mode", "full")
    policy = c.get("compact_capture")
    require(mode in ("full", "compact_v1"), "Creature capture mode")
    if policy is None:
        require(mode == "full", "Compact capture requires declared policy")
    else:
        # Exercise both independent readback and compact projection on the
        # full support pilot. A reduced worker can never act as its own pilot.
        dual = (c.get("study") == "support_sweep_v3" and mode == "full"
                and c.get("mode") == "route_ghost" and c.get("campaign_id") == "creature_support_sweep_route_v3")
        dual |= (c.get("study") == "stride_sweep_v1" and mode == "full"
                 and c.get("mode") == "route_ghost" and (
                     c.get("campaign_id") == "creature_stride_sweep_route_v1" or
                     (c.get("campaign_id") == "creature_stride_sweep_route_v2" and "stride_segment" in c)))
        dual |= (c.get("study") == "stride_repeat_v1" and mode == "full"
                 and c.get("mode") == "route_ghost" and c.get("campaign_id") == "creature_stride_repeat_route_v1"
                 and "stride_repeat" in c)
        dual |= (c.get("study") == "stride_breadth_v1" and mode == "full"
                 and c.get("mode") == "route_ghost" and c.get("campaign_id") == "creature_stride_breadth_route_v1"
                 and "stride_breadth" in c)
        dual |= ((c.get("study"), c.get("campaign_id")) in (
                    ("stride_duration_v1", "creature_stride_duration_route_v1"),
                    ("stride_duration_v2", "creature_stride_duration_route_v2"))
                 and mode == "full" and c.get("mode") == "route_ghost"
                 and "stride_duration" in c)
        require(policy == POLICY and c.get("mode") in ("route_ghost", "development_discovery")
                and "confirmation_spec" not in c and (dual or not c.get("readback", {}).get("reference_check", False)),
                "Compact discovery scope or policy")
    if "capture_reference" in c:
        require(mode == "compact_v1" and policy == POLICY and c.get("mode") == "development_discovery",
                "Broader capture reference outside compact discovery")
    return dict(active=policy is not None, full=mode == "full")


def streams(c, shared):
    opt = options(c)
    from creature_contact_reactions import enabled
    if c.get("study") in ("front_response_v4", "rear_start_v2"):
        import creature_pair_capture as pairs
        require(shared and opt["full"] and not opt["active"] and enabled(c) and pairs.enabled(c),
                "Incomplete response recording")
        return [*pairs.STREAMS, "trace", "timing", "readback", "reactions"]
    if c.get("study") == "pair_clock_v1":
        import creature_pair_capture as pairs
        if pairs.enabled(c):
            require(shared and not opt["active"] and not enabled(c), "Invalid timing capture")
            return [*pairs.STREAMS, "trace", "timing", "readback"]
    return ((["controller", "trace", "timing"] if opt["full"] else ["timing"])
            + (["readback"] if shared else []) + (["compact"] if opt["active"] else [])
            + (["reactions"] if enabled(c) else []))


def project(controls, samples, *, support=False, stride=False):
    """Serialize only after the unchanged full live validators accept the block."""
    n = len(controls)
    require(n > 0 and len(samples) == 5 and all(len(block) == n for block in samples),
            "Compact projection denominator")
    rows = []
    for cell, control in enumerate(controls):
        native = control["native_observation"]
        row = dict(schema_version=SCHEMA, cell=cell, outer_step=control["outer_step"],
            binding=control["binding"], prepared_time_s=native["time_s"],
            prepared_qpos=native["qpos"], prepared_qvel=native["qvel"],
            native_targets=[f32(v) for v in control["native_targets"]],
            safe_no_actuation=control["resolution"]["safe_no_actuation"], samples=[])
        if support:
            import creature_support_delivery as delivery
            row["delivery"] = delivery.project(control)
        if stride:
            from creature_stride_delivery import project as project_stride
            require(support, "Missing stride correction stream")
            row["stride"] = project_stride(control)
        if "response_search" in control["resolution"]:
            row["response_control"]=dict(decision=control["resolution"]["response_search"],
                sequence=control["resolution"].get("sequence"))
        for block in samples:
            sample = block[cell]
            row["samples"].append(dict({k:sample[k] for k in SAMPLE_FIELDS},
                contacts=[dict(native_index=h["native_index"], geom=h["geom"]) for h in sample["contacts"]]))
        rows.append(row)
    return copy.deepcopy(rows)


def verify_projection(rows, controls, samples, *, support=False, stride=False):
    """Check raw fields independently of the compact producer in every full canary."""
    require(len(rows) == len(controls) and len(samples) == 5, "Full/compact population")
    for i, (row, control) in enumerate(zip(rows, controls, strict=True)):
        native = control["native_observation"]
        require(row["cell"] == control["cell"] == i and row["outer_step"] == control["outer_step"]
            and same_bits(row["binding"], control["binding"])
            and same_bits(row["native_targets"], [f32(v) for v in control["native_targets"]])
            and same_bits(row["prepared_time_s"], native["time_s"])
            and same_bits(row["prepared_qpos"], native["qpos"])
            and same_bits(row["prepared_qvel"], native["qvel"])
            and row["safe_no_actuation"] is control["resolution"]["safe_no_actuation"]
            and len(row["samples"]) == 5, "Full/compact prepared observation or solver input")
        require(("delivery" in row) is support and ("stride" in row) is stride, "Full/compact sweep scope")
        if stride:
            from creature_stride_delivery import project as project_stride
            require(support and same_bits(row["stride"], project_stride(control)), "Full/compact stride request")
        if support:
            import creature_support_delivery as delivery
            require(same_bits(row["delivery"], delivery.project(control)), "Full/compact support delivery")
        require(("response_control" in row)==("response_search" in control["resolution"]),
            "Full/compact response presence")
        if "response_control" in row:
            require(same_bits(row["response_control"],dict(decision=control["resolution"]["response_search"],
                sequence=control["resolution"].get("sequence"))), "Full/compact response decision or phase state")
        for sub, actual in enumerate(row["samples"]):
            raw = samples[sub][i]
            require(raw["cell"] == i and raw["step"] == 5*row["outer_step"]+sub+1
                and same_bits(raw["ctrl"], row["native_targets"])
                and all(same_bits(actual[k], raw[k]) for k in SAMPLE_FIELDS),
                "Full/compact native sample")
            require(all(h["world"] == i for h in raw["contacts"])
                and same_bits(actual["contacts"], [dict(native_index=h["native_index"], geom=h["geom"])
                                                   for h in raw["contacts"]]), "Full/compact contact identity")


def vector(value, n):
    return type(value) is list and len(value) == n and all(type(v) in (int, float) and math.isfinite(v) for v in value)


class Reader:
    """Reconstruct outcomes from retained samples without claiming controller replay."""
    def __init__(self, c, creatures, positions, velocities):
        self.c, self.creatures = c, creatures
        self.n = len(creatures)
        self.positions, self.velocities = positions.tolist(), velocities.tolist()
        self.previous = [None]*self.n
        self.stride = c.get("study") in ("stride_sweep_v1", "stride_repeat_v1", "stride_breadth_v1", "stride_duration_v1", "stride_duration_v2")
        self.support = self.stride or c.get("study") == "support_sweep_v3"
        if self.support:
            self.corrections = [[0.] * 8 for _ in creatures]
        self.response_states = [dict(action_index=0,next_replan_step=0) for _ in creatures]
        self.sequence_states = [None]*self.n
        self.outer = 0
        self.sequence = any(k in c for k in ("body_moment_search", "moment_handoff_search", "support_exchange_search", "support_sharing_search", "torque_map_search")) or any(p["mode"] == righting.sequence.MODE for p in c.get("righting_spec", {}).get("profiles", []))
        self.metrics = [dict(minimum_height_m=math.inf, maximum_tilt_rad=0., torso_contact_steps=0,
            safe_no_actuation_steps=0, ground_contact_steps=0, nonzero_force_steps=0,
            forward_displacement_m=0., lateral_displacement_m=0.) for _ in creatures]
        if "righting_spec" in c:
            for m in self.metrics:
                m.update(righting.initial_metrics())
                if self.sequence: m.update(righting.sequence.initial_work())
                if "trajectory_screen" in c: m.update(trajectory.initial_metrics())
                if "response_search" in c:
                    from creature_response_search import initial_metrics
                    m.update(initial_metrics(c))

    def consume(self, rows):
        require(type(rows) is list and len(rows) == self.n and self.outer < self.c["outer_steps"],
                "Compact block denominator")
        for i, row in enumerate(rows):
            creature, previous = self.creatures[i], self.previous[i]
            expected = dict(creature["binding"], cell_id=self.c["cells"][i]["cell_id"],
                            candidate_id=self.c["cells"][i]["profile"]["id"])
            selected_profile=self.c["cells"][i]["profile"]
            response_policy=selected_profile.get("response_search")
            fields=ROOT_FIELDS|({"response_control"} if response_policy is not None else set())
            if self.support:
                fields = fields | {"delivery"}
            if self.stride:
                fields = fields | {"stride"}
            require(type(row) is dict and set(row) == fields and row["schema_version"] == SCHEMA
                and type(row["cell"]) is int and row["cell"] == i
                and type(row["outer_step"]) is int and row["outer_step"] == self.outer
                and row["binding"] == expected and type(row["safe_no_actuation"]) is bool,
                "Compact identity, fields or order")
            require(vector(row["prepared_qpos"],15) and vector(row["prepared_qvel"],14)
                and vector(row["native_targets"],8) and type(row["prepared_time_s"]) in (int,float)
                and math.isfinite(row["prepared_time_s"]), "Compact prepared vectors or clock")
            require(row["prepared_qpos"] == (previous["qpos"] if previous else self.positions[i])
                and row["prepared_qvel"] == (previous["qvel"] if previous else self.velocities[i])
                and row["prepared_time_s"] == (previous["time_s"] if previous else 0.),
                "Compact state or clock continuity")
            motors=creature["compiled"]["morphology"]["morphology_spec"]["actuators"]
            require(all(v == f32(v) and abs(v) <= f32(m["maximum_target_speed_rad_s"])
                        for v,m in zip(row["native_targets"],motors,strict=True)), "Compact bounded native input")
            if self.support:
                import creature_support_delivery as delivery
                if self.stride:
                    from creature_stride_delivery import verify
                    verify(row, self.corrections[i])
                self.corrections[i] = delivery.replay(row, self.c["cells"][i], motors, self.corrections[i])
            if response_policy is not None:
                from creature_response_search import measure_control, policy
                import creature_restoring_search as restoring
                control=row["response_control"]
                require(type(control) is dict and set(control)=={"decision","sequence"}, "Compact response fields")
                decision=control["decision"]
                require(decision["schema_version"]==response_policy["schema_version"]
                    and policy(decision["policy"])==response_policy
                    and decision["state_before"]==self.response_states[i], "Compact response policy or state continuity")
                measure_control(self.metrics[i],dict(resolution={"response_search":decision},native_targets=row["native_targets"]))
                self.response_states[i]=copy.deepcopy(decision["state_after"])
                if response_policy["schema_version"]==restoring.SCHEMA:
                    self.sequence_states[i]=restoring.validate_capture(row,selected_profile,
                        creature["compiled"]["morphology"]["morphology_spec"],self.sequence_states[i])
                else:require(control["sequence"] is None,"Compact legacy response cannot carry sequence state")
            require(type(row["samples"]) is list and len(row["samples"]) == 5, "Compact native denominator")
            self.metrics[i]["safe_no_actuation_steps"] += int(row["safe_no_actuation"])
        for sub in range(5):
            samples=[row["samples"][sub] for row in rows]
            require(all(type(s) is dict and set(s) == set(SAMPLE_FIELDS)|{"contacts"} for s in samples),
                    "Compact native fields")
            for i,s in enumerate(samples):
                require(vector(s["qpos"],15) and vector(s["qvel"],14)
                    and vector(s["actuator_force_nm"],8) and vector(s["joint_force_nm"],8)
                    and type(s["time_s"]) in (int,float) and math.isfinite(s["time_s"])
                    and type(s["contacts"]) is list and type(s["warnings"]) is list,
                    "Compact finite native sample")
                caps=[[f32(v) for v in pair] for pair in self.creatures[i]["spec"]["force_ranges"]]
                check_capture(dict(s,backend="gpu"),self.c,caps)
                step=self.outer*5+sub+1
                require(abs(sum(v*v for v in s["qpos"][3:7])-1.) <= 128*2**-23
                    and abs(s["time_s"]-step*self.c["timestep_s"]) <= 4*2**-23*step*step*self.c["timestep_s"],
                    "Compact quaternion or native clock")
                for h in s["contacts"]:
                    require(type(h) is dict and set(h)=={"native_index","geom"}
                        and type(h["native_index"]) is int and type(h["geom"]) is list and len(h["geom"])==2
                        and all(type(v) is int and 0<=v<10 for v in h["geom"])
                        and 0 in h["geom"] and h["geom"][0]!=h["geom"][1], "Compact contact identity")
            require(len({s["batch_contacts"] for s in samples}) == 1
                and sorted(h["native_index"] for s in samples for h in s["contacts"]) == list(range(samples[0]["batch_contacts"])),
                "Compact global contact population")
            for i,s in enumerate(samples):
                m=self.metrics[i];creature=self.creatures[i]
                m["minimum_height_m"]=min(m["minimum_height_m"],s["qpos"][2])
                m["maximum_tilt_rad"]=max(m["maximum_tilt_rad"],math.acos(max(-1.,min(1.,1-2*(s["qpos"][4]**2+s["qpos"][5]**2)))))
                m["torso_contact_steps"]+=int(any(1 in h["geom"] for h in s["contacts"]))
                m["ground_contact_steps"]+=int(bool(s["contacts"]))
                m["nonzero_force_steps"]+=int(any(v!=0. for v in s["actuator_force_nm"]))
                m["forward_displacement_m"]=s["qpos"][0]-creature["spec"]["initial_qpos"][0]
                m["lateral_displacement_m"]=s["qpos"][1]-creature["spec"]["initial_qpos"][1]
                if "righting_spec" in self.c:
                    righting.measure(m,s,creature)
                    if "trajectory_screen" in self.c: trajectory.measure(m,s,creature)
                    if self.sequence:
                        before=self.previous[i]["qpos"] if self.previous[i] else self.positions[i]
                        righting.sequence.measure_work(m,dict(s,before_qpos=before))
                self.previous[i]=s
        self.outer+=1

    def finish(self):
        require(self.outer == self.c["outer_steps"], "Incomplete compact capture")
        return copy.deepcopy(self.metrics)


def report(rows, full):
    return dict(profile=SCHEMA, full_capture=full, compact_controller_rows_verified=rows,
        compact_native_samples_reconstructed=rows*5, within_run_projection_verified=full,
        controller_replay_verified=full, detailed_native_capture_verified=full,
        qualification_requires_fresh_full_capture=True, training_data_authority=False,
        physical_acceptance_authority=False, release_authority=False, equivalence_authority=False)


def canary_receipt(path, c, source_commit, bindings, evidence_root):
    """Bind a same-freeze full canary, with explicit scope for broader screening."""
    path=Path(path).resolve(strict=True)
    require(path.is_relative_to(Path(evidence_root).resolve()) and path.name=="receipt.json",
            "Full canary evidence boundary")
    full=json.loads(path.read_bytes())
    audit_path=path.parent/"independent-audit.json"
    audit=json.loads(audit_path.read_bytes())
    def science(value):
        return {k:v for k,v in value.items() if k not in ("campaign_id","capture_mode","purpose","capture_comparison")}
    reference = c.get("capture_reference")
    if reference is None:
        require(science(full["contract"])==science(c), "Full canary matched contract")
    else:
        require(type(reference) is dict and set(reference)=={"path","sha256"}
                and c["mode"]=="development_discovery" and full["contract"]["mode"]=="route_ghost",
                "Full canary broader discovery scope")
        declared=(ROOT/reference["path"]).resolve(strict=True)
        require(declared.is_relative_to(ROOT) and declared.suffix==".json"
                and hashlib.sha256(declared.read_bytes()).hexdigest()==reference["sha256"]
                and full["bindings"]["source"].get(reference["path"])==reference["sha256"],
                "Full canary reference declaration binding")
        if c.get("study") == "support_sweep_v3":
            import creature_support_sweep as sweep
            sweep.check_projection(c, full, declared)
        elif c.get("study") == "stride_sweep_v1":
            from creature_comparison import lane
            lane(c).check_projection(c, full, declared)
        else:
            invariants=("core_sha256","baseline_core_sha256","runtime","device","timestep_s",
                "internal_steps_per_outer","njmax","njmax_nnz","nvmax","naconmax_per_world",
                "cpu_warning_count","native_reads_reduced","readback","maximum_worlds_per_batch",
                "controller_component","righting_selection","trajectory_screen","compact_capture")
            require(all(k in c and k in full["contract"] and c[k]==full["contract"][k] for k in invariants)
                    and {p["mode"] for p in c["righting_spec"]["profiles"]}
                        <= {p["mode"] for p in full["contract"]["righting_spec"]["profiles"]},
                    "Full canary capture interface or controller modes differ")
    n=len(full["contract"]["cells"])*full["contract"]["outer_steps"]
    require(c["capture_mode"]=="compact_v1" and full["contract"]["capture_mode"]=="full"
        and options(full["contract"])["active"]
        and full["source_commit"]==source_commit and full["source_status"]==[]
        and full["synthetic"] is False and full["ok"] is True and full["source_runtime_unchanged"] is True
        and full["bindings"]["runtime"]==bindings["runtime"] and full["bindings"]["gpu"]==bindings["gpu"],
        "Full canary source, runtime, matched contract or completion")
    require(full["audit"]==audit and audit["ok"] is True and audit["synthetic"] is False
        and audit["reader_world_build_count"]==0 and audit["gpu_worlds"]==len(full["contract"]["cells"])
        and audit["controller_rows_replayed"]==n and audit["native_rows_verified"]==5*n
        and audit["capture"]==report(n,True), "Full canary projection and replay required")
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    bound=next((v for v in full["artifacts"] if v["path"]=="independent-audit.json"),None)
    require(bound is not None and bound["sha256"]==digest(audit_path)
        and bound["bytes"]==audit_path.stat().st_size, "Full canary audit binding")
    if "contact_reach_search" in c:
        import creature_contact_reach_search as contact_search
        require(full.get("contact_route_coverage") == contact_search.verify_route(path.parent, full),
                "Contact route required branch coverage")
    if "torso_target_search" in c:
        import creature_torso_target_search as torso_search
        require(full.get("torso_route_coverage") == torso_search.verify_route(path.parent, full),
                "Torso route required projection coverage")
    if "body_moment_search" in c:
        import creature_body_moment_search as moment_search
        require(full.get("moment_route_coverage") == moment_search.verify_route(path.parent, full),
                "Moment route required command coverage")
    if "moment_handoff_search" in c:
        import creature_moment_handoff_search as handoff_search
        require(full.get("handoff_route_coverage") == handoff_search.verify_route(path.parent, full),
                "Handoff route required command coverage")
    if "support_exchange_search" in c:
        import creature_support_exchange_search as exchange_search
        require(full["contract"].get("support_exchange_search")==c["support_exchange_search"]
            and full.get("exchange_route_coverage")==exchange_search.verify_route(path.parent,full),
            "Exchange route required support coverage")
    if "support_sharing_search" in c:
        import creature_support_sharing_search as sharing_search
        require(full["contract"].get("support_sharing_search")==c["support_sharing_search"]
            and full.get("sharing_route_coverage")==sharing_search.verify_route(path.parent,full),
            "Sharing route required force and support coverage")
    if "torque_map_search" in c:
        import creature_torque_map_search as torque_search
        require(full["contract"].get("torque_map_search")==c["torque_map_search"]
            and full.get("torque_map_route_coverage")==torque_search.verify_route(path.parent,full),
            "Torque-map route required force and contact coverage")
    import creature_restoring_search as restoring
    if restoring.enabled(c):
        require(full["contract"].get("response_search")==c["response_search"]
            and full.get("response_search_route_coverage")==restoring.verify_route(full),
            "Restoring full-canary withdrawal coverage")
    return dict(receipt_path=str(path),receipt_sha256=digest(path),audit_sha256=digest(audit_path),
        full_controller_rows_replayed=n,full_native_rows_verified=5*n,within_run_projection_verified=True)
