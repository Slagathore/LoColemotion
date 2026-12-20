"""Full-observation developer trial of grouped prepared-state transfers.

No world or observation cache. Only the layout, buffers and copy graph
survive an interval. The pinned converter visits the same logical fields.
"""
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
import warp as wp

from creature_batch import require
from creature_readback import PreparedReadback

HERE = Path(__file__).resolve().parent
TRIALS = ("route","a1","b1","b2","a2")
ROUTE = "creature_packed_readback_route_v2.json"
BASE = "creature_readback_v1.json"
GATES = [("packed-readback","test_creature_packed_readback",13)]
RULE = dict(order=list(TRIALS),reference="shared_snapshot",candidate="grouped_pinned_copy",
            worker_gain_minimum=.10,owner_gain_minimum=.05,require_both_pairs=True,
            exact_rows=True,adoption_authority=False,maximum_bytes_per_lease=16*1024*1024)


def file(trial):
    require(trial in TRIALS,"Unknown packed trial")
    return f"creature_packed_readback_{trial}_v2.json"


def dependencies():
    return [HERE/k for k in ("creature_packed_readback.py","test_creature_packed_readback.py",
                              BASE,*(file(t) for t in TRIALS))]


def enabled(c):
    return c.get("study") == "packed_readback_v1" and c["transfer_trial"] in ("route","b1","b2")


def validate(c):
    trial = c["transfer_trial"]
    route = trial == "route"
    base = json.loads((HERE/BASE).read_bytes())
    require(c["campaign_id"]+".json" == file(trial) and c["seed"] == 1061168
            and c["mode"] == ("route_ghost" if route else "development_discovery")
            and c["outer_steps"] == (24 if route else 480)
            and c["readback"] == dict(mode="shared_snapshot",reference_check=route)
            and c["maximum_worlds_per_batch"] == 2 and c["transfer_rule"] == RULE
            and all(c[k] == base[k] for k in ("cells","initial_lateral_velocities_m_s","controller_component"))
            and c["predecessor"] == dict(path="sdk/discovery/"+BASE,sha256=hashlib.sha256((HERE/BASE).read_bytes()).hexdigest())
            and not any(k in c for k in ("population_spec","righting_spec","confirmation_spec","compact_capture")),
            "Packed transfer trial or paired input drift")


def stable(path):
    # Conditional converter paths still use the original lazy read. No
    # speculative extra field is allowed in the audit of logical requests.
    return (path != "contact.efc_address" and not path.startswith(("efc.J","island","tree_island"))
            and "[" not in path)


def source(data,path):
    value = data
    for part in path.split("."):
        value = getattr(value,part)
    return value


def metadata(arrays):
    count = sum(a.nbytes for a in arrays.values())
    require(arrays and 0 < count <= RULE["maximum_bytes_per_lease"], "Packed transfer byte budget")
    return dict(paths=sorted(arrays),bytes=count)


class Buffers:
    """One instance per native batch. The initial lease is the layout sample."""
    def __init__(self):
        self.graph = None
        self.groups = []
        self.plan = {}
        self.next_step = 0

    def build(self,data,arrays):
        require(self.graph is None,"Packed layout already sealed")
        groups = defaultdict(list)
        for name,v in sorted(arrays.items()):
            if v.nbytes and stable(name):
                item = source(data,name)
                if not item.is_contiguous:
                    continue
                require(item.device.is_cuda and item.size > 0,"Unexpected prepared array device")
                groups[item.dtype].append((name,item,v.shape,v.dtype,v.nbytes))
        info = metadata({k:arrays[k] for group in groups.values() for k,*_ in group})
        copies = []
        for dtype,items in groups.items():
            count = sum(item.size for _,item,*_ in items)
            gpu = wp.empty(count,dtype=dtype,device=items[0][1].device)
            cpu = wp.empty(count,dtype=dtype,device="cpu",pinned=True)
            view = cpu.numpy()
            self.groups.append((gpu,cpu,view))
            offset = 0
            for name,item,shape,typ,size in items:
                target = view[offset:offset+item.size]
                require(target.nbytes == size and target.dtype == typ, "Packed dtype mismatch")
                self.plan[name] = (item,item.ptr,target.reshape(shape))
                copies.append((gpu,item,offset))
                offset += item.size
        self.device = self.groups[0][0].device
        require(all(item.device == self.device for _,item,_ in copies), "Packed mixed devices")
        with wp.ScopedCapture(device=self.device,apic=False) as capture:
            for dest,item,offset in copies:
                wp.copy(dest,item,dest_offset=offset,count=item.size)
            for gpu,cpu,_ in self.groups:
                wp.copy(cpu,gpu)
        self.graph = capture.graph
        self.info = dict(info,groups=len(self.groups))

    def begin(self,data,k):
        require(k == self.next_step, "Packed interval order")
        self.next_step += 1
        lease = PreparedReadback(data)
        if k:
            require(self.graph is not None,"Packed missing graph")
            for path,(item,pointer,view) in self.plan.items():
                actual = source(data,path)
                require(actual is item and actual.ptr == pointer,"Packed source changed")
            wp.capture_launch(self.graph)
            wp.synchronize_device(self.device)
            lease.prefetched = {p:v[2] for p,v in self.plan.items()}
        return lease

    def finish(self,data,lease,k):
        require(k+1 == self.next_step and lease.used and not lease.active and not lease.prefetched,
                "Packed stale lease or unrequested field")
        if k == 0:
            self.build(data,lease.arrays)
        return dict(step=k,layout_only=(k==0),groups=0 if not k else self.info["groups"],
                    paths=[] if not k else self.info["paths"],bytes=0 if not k else self.info["bytes"])


def validate_transfer(row,k):
    t = row["transfer"]
    require(set(t) == {"step","layout_only","groups","paths","bytes"} and t["step"] == k
            and t["layout_only"] is (k == 0) and all(type(t[key]) is int for key in ("groups","bytes","step"))
            and type(t["paths"]) is list and t["paths"] == sorted(set(t["paths"])),
            "Packed journal header")
    if k == 0:
        require(not t["paths"] and t["groups"] == t["bytes"] == 0,"Packed layout transfer")
    else:
        paths = {v["path"]:v["bytes"] for v in row["fields"]}
        require(0 < t["groups"] < len(t["paths"]) and all(stable(n) and paths.get(n,0)>0 for n in t["paths"])
                and sum(paths[n] for n in t["paths"]) == t["bytes"] <= RULE["maximum_bytes_per_lease"]
                and {"qpos","qvel","time","ctrl"} <= set(t["paths"]),"Packed journal omissions or accounting")
    return {name:v for name,v in row.items() if name != "transfer"}


def coverage(folder,c,a):
    require(c["mode"] == "route_ghost" and a["ok"] and not a["synthetic"]
            and a["gpu_worlds"] == len(c["cells"]) == 6 and a["controller_rows_replayed"] == 144
            and a["native_rows_verified"] == 720 and a["reader_world_build_count"] == 0
            and a["readback"]["reference_observations_checked"] == 144,"Packed route coverage")
    intervals = 0
    for batch in a["batches"]:
        with (folder/"native"/batch["batch_id"]/"readback.jsonl").open("rb") as f:
            rows = [json.loads(line) for line in f]
        require(len(rows) == 24,"Packed route journal count")
        for k,v in enumerate(rows):
            validate_transfer(v,k)
            intervals += k>0
    return dict(complete=True,worlds=6,paired_original_observations=144,packed_intervals=intervals,
                physical_acceptance_authority=False,adoption_authority=False)


def judge(times,identical):
    require(list(times) == list(TRIALS[1:]) and type(identical) is bool and all(
        type(v[k]) in (int,float) and np.isfinite(v[k]) and v[k]>0 for v in times.values()
        for k in ("owner","worker")), "Packed timing matrix")
    paired = [{k:1-times[b][k]/times[a][k] for k in ("worker","owner")} for a,b in [("a1","b1"),("a2","b2")]]
    return dict(paired_reductions=paired,full_replay_equal=identical,
                signal=identical and all(times[b]["worker"] <= .90*times[a]["worker"]
                    and times[b]["owner"] <= .95*times[a]["owner"] for a,b in [("a1","b1"),("a2","b2")]),
                default_changed=False,release_authority=False)
