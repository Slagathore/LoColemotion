"""Reconstruct all unchanged starts of the earlier Jolt response panel.

After the historical warning, feed recorded observations to both controller
paths through the return. No later observation is evidence of what a different
action would have done. Never grade these artificial command sequences.
"""

import hashlib
import io
import json

from creature_batch import bridge
from creature_command_sources import checked
from creature_feedback_observation import case
from creature_feedback_session import reply_bytes
from creature_feedback_replay import identity, messages, replay, survey, recount, source_words, STATE, COMMAND
from creature_stride_transfer_jobs import reconstruct_delivery
import creature_jolt_lean as live
import creature_jolt_lean_contract as gate
import creature_jolt_lean_score as score
import creature_jolt_reconstruction as meter
import check_creature_jolt_lean_inputs as audit
import check_creature_jolt_lean_replay as review
from run_creature_host_caps import ARCHIVE, ROOT, load, sha

if not __debug__:
    raise RuntimeError("Fixture requires assertions")


class Sample:
    def __init__(self,name,body):
        self.name = name
        self.body = body

    def open(self,mode):
        assert mode=="rb"
        return io.BytesIO(self.body)

    def read_bytes(self):
        return self.body


class InMemory:
    def __init__(self,objects):
        self.objects = {name:Sample(name,body) for name,body in objects.items()}

    def __truediv__(self,key):
        return self.objects[key]

    def iterdir(self):
        return iter(self.objects.values())


def stamp(b):
    return hashlib.sha256(b).hexdigest()


def project(archived, p, core):
    assert p["attempt_id"]=="fixture-only" and p["continuation"]["action"]=="keep"
    policy = live.LeanSession(core,p)
    n = p["decisions"]
    old, samples, stamps, keys, transcript = "", [], [], {}, []
    try:
        for k, source in enumerate(archived["samples"][:n+1]):
            # A new fixture label and a new envelope imply new consumption hashes.
            # The controller states, times, measured motors and contacts stay exact.
            assert k==source["tick"]
            frame = dict(source,consumed_reply_sha256=old)
            if "solved_motors" in frame:
                assert source["solved_motors"]["reply_sha256"]==source["consumed_reply_sha256"]
                frame["solved_motors"] = dict(source["solved_motors"],reply_sha256=old)
            samples.append(frame)
            request = identity(dict(snapshot=frame,cell_id=p["cell_id"],attempt=p["attempt_id"]))
            keys[f"ask_{k:04d}.json"] = request
            stamps.append(stamp(request))
            if k==n:
                break
            event = policy.respond(frame,stamps[-1])
            answer = event["reply"]
            assert identity(answer["targets"])==identity(archived["targets"][k])
            assert answer["words"]==archived["target_bits"][k]
            keys[f"reply_{k:04d}.json"] = packed = reply_bytes(p,answer)
            old = stamp(packed)
            transcript.append(identity(event)+b"\n")
    finally:
        policy.close()
    keys["control.jsonl"] = b"".join(transcript)
    metadata = dict(archived["metadata"],cell_id=p["cell_id"],native_steps=n)
    full = dict(p,targets=archived["targets"][:n],target_bits=archived["target_bits"][:n])
    return InMemory(keys), full, stamps, dict(metadata,samples=samples,updates=[]),metadata


def branch(p, samples, views, logs, core, cue):
    assert p["continuation"]["action"] in ("plant","brace") and p["decisions"]==1440
    policy = live.LeanSession(core,p)
    copy = [{} for _ in range(1441)]
    rebuilt = review.annotate(p,samples,copy,core)
    try:
        words = []
        for k in range(cue+113):
            sample = samples[k]
            event = policy.respond(sample,stamp(identity(sample)))
            cmd = event["command"]
            request = cmd["request"]
            review.reenact(rebuilt,event,k,request["state"],cmd["stability"],cmd["kinematics"],copy[k])
            same = rebuilt.step(dict(cell_id=rebuilt.cell_id,descriptor_sha256=p["descriptor_sha256"],
                model_xml_sha256=rebuilt.binding["model_xml_sha256"],state=request["state"],
                stability=cmd["stability"],kinematics=cmd["kinematics"]))
            assert identity(same)==identity(cmd)
            assert copy[k]["observed_input"]==views[k]["observed_input"]
            if k<cue:
                assert identity(cmd)==identity(logs[k]["command"])
                assert copy[k]["schedule"]==views[k]["schedule"]
            elif k == cue:
                assert copy[k]["schedule"] != views[k]["schedule"]
            elif k == cue+112:
                assert copy[k]["schedule"] == views[k]["schedule"]
            words.append(event["reply"]["words"])
        changed = score.numeric(words[cue], logs[cue]["reply"]["words"])
        assert changed and policy.watch.cue == cue
        return changed, words
    finally:
        policy.close()
        rebuilt.close()


def exercise(archived,p,plan,profile,core,packets):
    n = p["decisions"]
    key = p["cell_id"]
    route = n==300
    directory,full,stamps,raw,metadata = project(archived,p,core)
    report,signals = case(directory,p,metadata,plan,route,stride_core=core)
    solved = reconstruct_delivery(full,raw["samples"],report,review,meter,False,False,False,early=True)
    version = plan["instrumented_version"] if solved is not None else plan["godot_version"]
    views,failed = survey(key,full,raw,report["delivery"],version,solved,signed=p["envelope"])
    codes,first,condition = replay(full,directory,core,profile,views,stamps,raw)
    grade = recount(full,views,raw,codes,first,condition,report,route,solved)
    record = review.windows(full,views,raw,failed,codes,first,condition,report,route,solved,grade)
    assert identity(record)==identity(report["stride"])
    if not route:
        assert identity(record)==identity(archived["stride"])
    switch = review.switches(views,report)
    cue = switch["cue"]
    assert cue==((224 if switch["initial"]=="r7" else 217) if "_2_1_7_0_" in key else None)
    trace = meter.streams(directory,raw,report)
    assert set(trace)==set(signals["timeline"][0])
    for name,ticks in trace.items():
        assert ticks==[x[name] for x in signals["timeline"] if name in x]
    fields = STATE+COMMAND+("position","schedule","observed_input")
    history = [{f:x[f] for f in fields if f in x} for x in views]
    empty, native, numerical, joints = review.histories(history,history,trace,trace,n)
    assert set(empty)==set(fields) and all(t is None for t in [*empty.values(),*native.values(),numerical])
    assert not joints
    changes = {}
    extra = None
    if not route and cue is not None:
        logs = list(map(json.loads,(directory/"control.jsonl").read_bytes().splitlines()))
        histories = {}
        for name in ("plant","brace"):
            alt = packets[key.removesuffix("_keep")+"_"+name]
            changes[name], histories[name] = branch(alt,raw["samples"],views,logs,core,cue)
        extra = score.extra_action(histories["plant"], histories["brace"], cue)
        assert extra["separated"]
    return dict(name=key,commands=n,cue=cue,complete=True,changed_joints=changes,extra_knee=extra,
                owner_and_reader_agree=True,windows=list(record),measured=solved is not None,
                history=stamp(identity(history)),native=stamp(identity(trace)),scores=stamp(identity(record)))


def native_source(p,job,owner,index):
    key = p["cell_id"]
    root = ARCHIVE.resolve(strict=True)/job["owner"]
    payload = root/("motion-"+key+".json")
    folder = root/("motion-"+key)
    assert folder.resolve(strict=True)==folder and payload.resolve(strict=True)==payload
    assert sha(payload)==owner["packets"][key] and payload.read_bytes()==identity(source_words(p))
    metadata = owner["observations"][key]["metadata"]
    assert metadata["cell_id"]==key and metadata["native_steps"]==1440
    for f in folder.iterdir():
        tag = f.relative_to(root).as_posix()
        assert f.resolve(strict=True)==f and f.is_file()
        assert sha(f)==index[tag]["sha256"] and f.stat().st_size==index[tag]["bytes"]
    raw, full, _ = messages(folder,p,metadata)
    return dict(metadata=metadata,samples=raw["samples"],targets=full["targets"],target_bits=full["target_bits"],
                stride=owner["observations"][key]["stride"])


def check():
    plan = load(gate.PLAN)
    gate.validate_plan(plan)
    audit.design(plan)
    fixed = plan["predecessors"]
    old = load(checked(ROOT,fixed["earlier_plan"]))
    prior = load(checked(ROOT,fixed["earlier_result"]))
    study = load(checked(ROOT,fixed["projection"]))["observations"]
    assert study["independent_agreement"] and study["decision"]["selected"] == "project"
    assert prior["declaration"] == fixed["earlier_plan"]
    job = dict(prior["main"],owner=prior["main"]["archive_relative_path"])
    assert job["owner"] == old["id"] == "sdk2-jolt-lean-v1"
    directory = ARCHIVE.resolve(strict=True)/job["owner"]
    receipt = checked(directory,job["receipt"])
    owner = load(receipt)
    assert owner["ok"] and owner["source_runtime_unchanged"] and owner["source_commit"]==prior["source_commit"]
    assert owner["physical_started"] and len(owner["started_cells"]) == 96
    originals,profiles,library = audit.inputs(old,prior["source_commit"],False,job["owner"])
    originals = {k:p for k,p in originals.items() if k.endswith("_keep")}
    assert list(originals) == [k for k in owner["started_cells"] if k.endswith("_keep")]
    assert len(originals)==32 and gate.controller_image(plan) == library.resolve(strict=True)
    core = bridge.LocomotionCore(library)
    index = {item["path"]:item for item in owner["artifacts"]}
    assert len(index)==len(owner["artifacts"])
    panels = {}
    for role in (True,False):
        packets, prof, file = audit.inputs(plan,plan["source_parent_commit"],role,"fixture-only")
        produced = live.build_packets(plan,plan["source_parent_commit"],role,"fixture-only",core)
        assert identity(list(packets.values()))==identity(produced)
        assert list(gate.keys(role))==list(packets) and file==library and prof==profiles
        panels[role] = packets

    output = []
    for name,p in originals.items():
        source = native_source(p,job,owner,index)
        for role,panel in panels.items():
            if name not in panel:
                assert role and ("_4_1_7_" in name or name.endswith("_1_keep"))
                continue
            recovered = dict(panel[name],decisions=1440,source_commit=prior["source_commit"],attempt_id=job["owner"])
            assert identity(recovered)==identity(p)
            row = exercise(source,panel[name],plan,profiles[p["arm"]],core,panel)
            output.append(row)
    assert sum(x["commands"]==300 for x in output)==8 and sum(x["commands"]==1440 for x in output)==32
    assert sum(len(x["changed_joints"]) for x in output)==16 and sum(x["measured"] for x in output)==20
    assert sum(x["cue"] is not None for x in output)==12 and sum(x["commands"] for x in output)==48480
    assert checked(directory,job["receipt"])==receipt and sha(library)==plan["controller_sha256"]
    return dict(schema_version="locolemotion_jolt_lean_fixture_v2",ledger_scope=plan["ledger_scope"],
                plan=sha(gate.PLAN),source=prior["source_commit"],owner=job["owner"],receipt=job["receipt"],
                entries=output,recorded_intervals_checked=48480,first_actions=16,original_motion_only=True,synthetic_envelopes=True,
                route_authority=False,world_build_count=0,solver_steps=0,physical_acceptance_authority=False,
                training_data_authority=False,automatic_adoption=False,release_authority=False)


if __name__=="__main__":
    print(json.dumps(check(),allow_nan=False,separators=(",",":")))
