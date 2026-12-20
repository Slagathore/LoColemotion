"""Archive-only selector replay. Substitute candidates only inside this process."""

import contextlib
import copy
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = Path(__file__).with_name("creature_selector_cpu_v1.json")
ARCHIVE = ROOT.parent / "SporeSpore_Evidence"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def clone(value, memo=None):
    """Own nested records and preserve repeated references and cycles."""
    t = type(value)
    if t in (str, int, float, bool, type(None)):
        return value
    if memo is None:
        memo = {}
    found = memo.get(id(value))
    if found is not None:
        return found
    if t is dict:
        memo[id(value)] = out = {}
        for k,v in value.items():
            out[k if type(k) is str else clone(k,memo)] = clone(v,memo)
        return out
    if t is list:
        memo[id(value)] = out = []
        for v in value:
            out.append(clone(v,memo))
        return out
    return copy.deepcopy(value,memo)


def cross(a,b,*args,**kwargs):
    if (type(a) is np.ndarray and type(b) is np.ndarray and a.shape == b.shape == (3,)
            and a.dtype == b.dtype == np.float64 and not args and not kwargs):
        return np.array([a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]])
    return np.cross(a,b,*args,**kwargs)


@contextlib.contextmanager
def variant(arm):
    # Imported module aliases are local to this disposable replay process.
    # Never change numpy.cross, copy.deepcopy, or a production entry point.
    import actuation_recovery_mechanics as mechanics
    import coupled_contact_response as coupled
    import creature_native as native
    import creature_response_search as search
    import creature_righting as righting
    import creature_response_constraints as constraints
    import creature_response_probe as probe
    import creature_restoring_search as restoring
    require(arm in ("A","B","C","D"), "Unknown variant")
    with contextlib.ExitStack() as stack:
        if arm in ("B","D"):
            owned = SimpleNamespace(**dict(vars(copy),deepcopy=clone))
            for module in (native,righting,search,constraints,probe,restoring):
                stack.enter_context(patch.object(module,"copy",owned))
        if arm in ("C","D"):
            vectors = SimpleNamespace(**dict(vars(np),cross=cross))
            for module in (mechanics,coupled):
                stack.enter_context(patch.object(module,"np",vectors))
        yield


def validate(p):
    require(p["body_order"] == [0,1,2,3,4,5,6,0] and p["orders"] == ["ABDC","BCAD","CDBA","DACB"]*2
            and p["timed_outer_steps"] == 120 and p["clocked_controller_rows"] == 8*4*4*120
            and p["cells_per_block"] == 4 and p["decision"]["full_rows"] == 7*4*1440
            and p["decision"]["minimum_faster_blocks"] == 7
            and p["decision"]["minimum_median_paired_fraction"] == .10, "CPU crossover protocol")
    require(p["world_build_count"] == p["solver_steps"] == 0
            and all(p[k] is False for k in ("default_changed","physical_acceptance_authority",
                                             "release_authority","training_data_authority")), "CPU replay authority")


def choose(blocks):
    require(len(blocks) == 8 and all(set(b) == set("ABCD") for b in blocks), "Incomplete crossover")
    scores = {}
    for arm in "BCD":
        v = [1.-b[arm]/b["A"] for b in blocks]
        score = statistics.median(v)
        wins = sum(t > 0 for t in v)
        scores[arm] = dict(relative_reductions=v, median=score, faster_blocks=wins,
                           qualifies=wins >= 7 and score >= .10)
    leads = [k for k in scores if scores[k]["qualifies"]]
    return scores, min(leads,key=lambda k:(-scores[k]["median"],k),default=None)


def load_inputs(p):
    import creature_native as native
    from run_creature_native import source_paths
    d = ARCHIVE / p["archive_relative_path"]
    path = ROOT / p["contract"]
    require(sha(d/"receipt.json") == p["receipt_sha256"] and sha(path) == p["declaration_sha256"],
            "CPU input binding")
    r = json.loads((d/"receipt.json").read_bytes())
    c = native.declaration(path)
    require(r["source_commit"] == p["source_commit"] and r["ok"] and r["source_runtime_unchanged"]
            and r["physical_started"] and r["contract"] == c and r["audit"]["ok"] and not r["synthetic"]
            and r["audit"]["controller_rows_replayed"] == 100800 and c["retain_planning_state"],
            "CPU source or archive ineligible")
    for f in source_paths(path,c):
        require(f.read_bytes() == (d/"source"/f.relative_to(ROOT)).read_bytes(), "CPU source drift")
    for group in ("source","runtime"):
        for f,expected in r["bindings"][group].items():
            require(sha(ROOT / f) == expected, "CPU source or runtime drift")
    paths = {}
    for b in r["audit"]["batches"]:
        ids = b["cell_indices"]
        if len(ids) != 4:
            continue
        meta = [c["righting_metadata"][i] for i in ids]
        role = {(m["start_index"],m["candidate_index"]) for m in meta}
        index = meta[0]["body_index"]
        require(index not in paths and all(m["body_index"] == index for m in meta)
                and role == {(0,3),(0,4),(1,3),(1,4)}, "Unmatched selector batch")
        path = d/"native"/b["batch_id"]/"controller.jsonl"
        entry, = [a for a in r["artifacts"] if a["path"] == path.relative_to(d).as_posix()]
        require(sha(path) == entry["sha256"] and path.stat().st_size == entry["bytes"], "CPU stream binding")
        paths[index] = (path, entry, native.batch_contract(c,ids))
    require(set(paths) == set(range(7)), "CPU body coverage")
    return paths


def inputs(batch, step, k):
    observations = []
    for i,(cell,row) in enumerate(zip(batch.controllers,step,strict=True)):
        require(row["outer_step"] == k and row["cell"] == i and row["binding"]["cell_id"] == cell.cell_id,
                "CPU replay cell order")
        observations.append(dict(cell_id=cell.cell_id,descriptor_sha256=cell.binding["descriptor_sha256"],
            model_xml_sha256=cell.binding["model_xml_sha256"], state=row["request"]["state"],
            stability=row["stability"],kinematics=row["kinematics"]))
    return observations


def refusals(batch, step):
    from creature_response_search import observe
    results = []
    for corruption in ("missing","digest","binding"):
        obs = [observe(ctrl,o,row["native_observation"]) for ctrl,o,row in
               zip(batch.controllers,inputs(batch,step,0),step,strict=True)]
        if corruption == "missing":
            del obs[0]["whole_body_contacts"]
        if corruption == "digest":
            obs[0]["whole_body_contacts"]["state_sha256"] = "0"*64
        if corruption == "binding":
            obs[0]["cell_id"] = obs[1]["cell_id"]
        try:
            batch.step(obs)
        except ValueError as exc:
            results.append([corruption,type(exc).__name__,str(exc)])
        else:
            raise ValueError("CPU refusal bypass")
        require(all(cell.step_index == 0 for cell in batch.controllers), "Failure advanced a cell")
    return results


def timed(core, src, count, arm, check_refusals=False):
    import creature_native as native
    from creature_response_search import SearchBatch, observe
    from audit_gpu_batch_execution import same_bits
    path,entry,sub = src
    elapsed = 0
    errors = []
    with variant(arm), path.open("rb") as stream:
        batch = SearchBatch(core,sub["cells"],seed=sub["seed"])
        try:
            for k in range(count):
                raw = [next(stream) for _ in range(4)]
                step = list(map(json.loads,raw))
                if k == 0 and check_refusals:
                    errors = refusals(batch,step)
                observations = inputs(batch,step,k)
                start = time.perf_counter_ns()
                obs = [observe(ctrl,o,row["native_observation"]) for ctrl,o,row in
                       zip(batch.controllers,observations,step,strict=True)]
                owned = native.planning_states(batch)
                replay = batch.step(obs)
                elapsed += time.perf_counter_ns()-start
                for i,(x,y) in enumerate(zip(replay,step,strict=True)):
                    require(same_bits(x,{key:y[key] for key in x}), f"CPU decision drift {arm}/{k}/{i}")
                    require(same_bits(y,json.loads(raw[i])), f"CPU input mutation {arm}/{k}/{i}")
                    require(owned[i]["state"]["step_index"] == k and owned[i]["binding"] == y["binding"],
                            f"CPU planning state {arm}/{k}/{i}")
                yield k,owned
            if count == 1440:
                require(not stream.read(1), "CPU extra controller rows")
        finally:
            batch.close()
    yield None,dict(arm=arm,seconds=elapsed/1e9,rows=4*count,refusals=errors)


def one(core,src,count,arm,check_refusals=False):
    # Hash the complete ordered planning snapshots outside the timed interval.
    snapshots = hashlib.sha256()
    for k,value in timed(core,src,count,arm,check_refusals):
        if k is None:
            return dict(value,planning_sha256=snapshots.hexdigest())
        snapshots.update(json.dumps(value,allow_nan=False,separators=(",",":")).encode()+b"\n")
    raise ValueError("CPU pass unfinished")


def run():
    import mujoco
    import creature_native as native
    p = json.loads(SPEC.read_bytes())
    validate(p)
    require(all(os.environ[k] == "1" for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS")),
            "Replay thread count")
    core_path = Path(os.environ["QUADRUPED_TEST_CORE"])
    require(sha(core_path) == json.loads((ROOT/p["contract"]).read_bytes())["core_sha256"], "CPU core identity")
    with contextlib.ExitStack() as stack:
        for name in ("MjModel","MjData","mj_step","mj_step1","mj_step2","mj_forward"):
            stack.enter_context(patch.object(mujoco,name,side_effect=AssertionError("No worlds")))
        inputs_by_body = load_inputs(p)
        core = native.bridge.LocomotionCore(core_path)
        warm = [one(core,inputs_by_body[0],8,arm,True) for arm in "ABCD"]
        print(json.dumps(dict(warmup=warm)), file=sys.stderr, flush=True)
        require(all(x["refusals"] == warm[0]["refusals"] and x["planning_sha256"] == warm[0]["planning_sha256"]
                    for x in warm), "CPU refusal or snapshot drift")
        blocks,clock = [],[]
        for body,order in zip(p["body_order"],p["orders"],strict=True):
            rows = []
            for arm in order:
                rows.append(one(core,inputs_by_body[body],120,arm))
                print(json.dumps(dict(body=body,block=len(blocks),timed=rows[-1])), file=sys.stderr, flush=True)
            require(len({x["planning_sha256"] for x in rows}) == 1, "CPU planning snapshot drift")
            clock.append({x["arm"]:x["seconds"] for x in rows})
            blocks.append(dict(body=body,order=order,passes=rows))
        scores,lead = choose(clock)
        full = []
        if lead:
            for b in range(7):
                passes = [one(core,inputs_by_body[b],1440,arm) for arm in ("A",lead)]
                print(json.dumps(dict(body=b,full=passes)), file=sys.stderr, flush=True)
                require(passes[0]["planning_sha256"] == passes[1]["planning_sha256"], "CPU full snapshot drift")
                full.append(dict(body=b,passes=passes))
        for path,entry,_ in inputs_by_body.values():
            require(sha(path) == entry["sha256"], "CPU input changed")
        return dict(schema_version="locolemotion_selector_cpu_replay_result_v1",
            planning_source_sha256=sha(SPEC), archive_receipt_sha256=p["receipt_sha256"],
            archived_inputs=[inputs_by_body[b][1] for b in range(7)], warmup=warm, blocks=blocks, scores=scores,
            eligible_native_cost_lead=lead, full=full, exact_matched_rows_per_full_arm=40320 if lead else 0,
            timings_are_controller_only=True, world_build_count=0, solver_steps=0, default_changed=False,
            physical_acceptance_authority=False, training_data_authority=False, release_authority=False)
