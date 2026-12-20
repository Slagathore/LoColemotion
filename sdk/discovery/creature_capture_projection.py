"""Bind a reaction-capture request to one exact group of the frozen parent.

Only the full body-shape declaration can start a reader. A single projected
batch can select streams but has no owner, replay or launch authority.
"""
from pathlib import Path

from audit_gpu_batch_execution import same_bits
from creature_batch import require
import creature_post_worker as pool

HERE=Path(__file__).resolve().parent
TEST=("capture-projection","test_creature_capture_projection",20)
PRIOR=HERE/"creature_comparison_component_v6.json"
FAILURE=HERE/"creature_batch_scope_interruption_v1.json"
PREVIOUS=HERE/"creature_post_worker_v2.json"


def packages():
    schedule=pool.read(pool.DISTAL_PLAN)
    campaigns=[s for lane in (schedule,schedule["wider_repeat"]) for s in (lane["route"],*lane["main"])]
    return [PRIOR,FAILURE,PREVIOUS,HERE/"creature_capture_projection.py",HERE/"test_creature_capture_projection.py",
            HERE/"creature_wider_repeat.py",HERE/"creature_distal_loading.py",
            *[HERE/(key.removesuffix("_v2")+"_v1.json") for key in campaigns],
            *[HERE/(key+".json") for key in campaigns]]


def original(campaign):
    schedule=pool.read(pool.DISTAL_PLAN)
    ids=[s for lane in (schedule,schedule["wider_repeat"]) for s in (lane["route"],*lane["main"])]
    require(campaign in ids and campaign.endswith("_v2") and len(ids)==len(set(ids))==10,
            "Unrecognized capture successor")
    old=campaign.removesuffix("_v2")+"_v1"
    c=pool.read(PRIOR)
    entry=c["studies"]["wide" if campaign.startswith("creature_wider_repeat_") else "distal"]["campaigns"][old]
    path=HERE/(old+".json")
    require(pool.sha(PRIOR)=="51f9b0e12c7b5d5dbcaf7f534aad4736df689d533e1724bb46d47a592062d96e" and pool.sha(path)==entry["sha256"] and
            pool.sha(PREVIOUS)==schedule["previous_schedule_sha256"] and
            pool.sha(FAILURE)==schedule["failure_sha256"],"Capture predecessor digest")
    failure=pool.read(FAILURE)
    require(failure["source_commit"]=="f2ac7292fad49df44733d3afca695272aec31ed1" and
            failure["status"]=="interrupted_before_construction" and failure["world_build_count"]==0
            and failure["solver_steps"]==0 and failure["attempt_consumed"] is True
            and failure["incompatible_batches"]==70 and failure["compatible_walking_batches"]==24,
            "Interrupted campaign not accounted for")
    doc=pool.read(path)
    require(doc["campaign_id"]==old and doc["study"] in ("distal_loading_v1","wider_repeat_v1")
            and doc["safety_controls"][-1]["name"]=="owner-intervals","Original capture study or safety controls")
    return doc


def successor(campaign):
    # Enumerate every permitted change. This preserves all controls, poses,
    # assignments, decision fields, seeds, durations and physical budgets.
    doc=original(campaign)
    doc["campaign_id"]=campaign
    doc["post_worker"]=pool.distal_settings(doc["mode"]=="route_ghost")
    doc["production_entrypoints"].append("sdk/discovery/creature_capture_projection.py")
    doc["safety_controls"].insert(-1,dict(zip(("name","module","count"),TEST,strict=True)))
    return doc


def validate(c):
    require(same_bits(c,successor(c["campaign_id"])) and pool.check_contract(c),
            "Modified capture declaration")


def check(c):
    # The parent is rebuilt from its immutable predecessor. Never relabel the
    # incoming object as a parent or accept a caller's proposed group indices.
    import creature_native as n
    parent=successor(c["campaign_id"])
    require(pool.check_contract(parent),"Reader evidence unavailable")
    if c.get("batch_partition")=="body_shape" and "cells" not in c:
        return same_bits(c,parent)
    parent.update(n.righting.expand(parent["righting_spec"]))
    if c.get("batch_partition")=="body_shape" and "naconmax" not in c:
        return same_bits(c,parent)
    parent["naconmax"]=len(parent["cells"])*parent["naconmax_per_world"]
    if c.get("batch_partition")!="single":
        return same_bits(c,parent)
    require(same_bits(successor(c["campaign_id"]),pool.read(HERE/(parent["campaign_id"]+".json"))),
            "Unbound projected parent")
    require(parent["maximum_worlds_per_batch"]==len(c["cells"])==3,"Incomplete reaction batch")
    # This design assigns one contiguous triple of profiles per signed start.
    # The gate also checks every group against the actual compiler partition.
    first=c["cells"][0]["cell_id"]
    starts=[i for i,row in enumerate(parent["cells"]) if row["cell_id"]==first]
    require(len(starts)==1 and starts[0]%3==0,"Unordered reaction batch")
    group=list(range(starts[0],starts[0]+3))
    expected=n.batch_contract(parent,group)
    require(same_bits(c,expected),"Projected reaction inputs differ from frozen group")
    return True
