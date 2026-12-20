"""Finite three-profile delivery comparison on archived and synthetic inputs.

Run through the repository's retained zero-world comparison owner. This reads
two immutable core images without installing them. It never starts a solver.
"""
import collections
import copy
import hashlib
import importlib
import json
import pathlib
import sys
import unittest

from creature_trajectory_diagnosis import Archive
import creature_host_targets as transport
import creature_provider_boundary_v2 as vectors

HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PLAN=HERE/"creature_host_targets_v1.json"


def read(path):
    return json.loads(path.read_bytes())


def exact(v):
    return json.dumps(v,sort_keys=True,allow_nan=False,separators=(",",":"))


def require(v,msg):
    if not v:
        raise ValueError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def linked(root,record):
    p=(root/record["path"]).resolve()
    require(p.is_relative_to(root.resolve()) and digest(p)==record["sha256"]
            and p.stat().st_size==record["byte_length"],"Linked file drift")
    return p


def recorded(e,plan):
    binding=plan["native_recordings"]
    old=read(HERE/"creature_mass_native_result_v2.json")["route"]
    d=e/binding["archive_relative_path"]
    r=read(linked(d,binding["receipt"]))
    require(r["ok"] and r["physical_started"] and not r["synthetic"]
            and r["source_commit"]==binding["source_commit"]==old["source_commit"]
            and old["evidence"]["owner_receipt"]==binding["receipt"] and
            old["evidence"]["archive_relative_path"]==d.name and r["comparison_route_coverage"]["complete"]
            and r["contract"]["mode"]=="route_ghost","Wrong recorded packet source")
    proof=binding["recount"]
    reader=e/proof["archive_relative_path"]
    rr=read(linked(reader,proof["receipt"]))
    require(rr["ok"] and rr["source_and_input_receipts_unchanged"]
            and read(linked(reader,rr["stdout"]))["owner_receipt"]==binding["receipt"],"Incomplete earlier replay")
    arc=Archive(d,r)
    cells={}
    for g in r["audit"]["batches"]:
        for line in arc.lines("native/"+g["batch_id"]+"/controller.jsonl"):
            v=json.loads(line)
            i=g["cell_indices"][v["cell"]]
            key=(i,v["outer_step"])
            require(v["binding"]["cell_id"]==r["contract"]["cells"][i]["cell_id"]
                    and v["binding"]["candidate_id"]=="joint_population_27" and key not in cells,
                    "Recorded membership")
            cells[key]=v
    require(set(cells)=={(i,t) for i in range(8) for t in range(2)}
            and len(cells)==binding["packets"],"Incomplete route packet set")
    return {f"route_{i}_{t}":cells[i,t] for i,t in sorted(cells)}


def single(core,packet,host):
    try:
        return dict(kind="delivered",delivery=transport.deliver(core,packet,host))
    except vectors.v1.fixture.LocomotionCoreError as exc:
        return dict(kind="host_refusal",code=exc.failure_code)
    except transport.DeliveryError as exc:
        return dict(kind="stopped_before_delivery",code=str(exc))
    except Exception as exc:
        return dict(kind="invalid",code=type(exc).__name__,detail=str(exc))


def faults(row,prior,reference):
    status=row["kind"]
    if row["expected"]=="ACTUATION_INVALID":
        return [] if status=="host_refusal" and row["code"]==row["expected"] else ["wrong_host_refusal"]
    if status!="delivered":
        return [status]
    delivered=row["delivery"]
    old=delivered["baseline_mapping"]
    resolved=delivered["resolution"]
    errors=[]
    if resolved["fallback_reason"]!=row["expected"]:
        errors.append("reason")
    if prior is not None:
        if exact(resolved)!=exact(prior["resolution"]):
            errors.append("archived_resolution")
        if row["host"]=="mujoco" and (exact(old)!=exact(prior["composition"]["host_mapping"])
            or list(map(float.hex,delivered["targets"]))!=list(map(float.hex,prior["native_targets"]))):
            errors.append("archived_mapping")
    else:
        archived=reference[row["case"]]
        if exact(row["packet"])!=exact(archived["request"]):
            errors.append("packet_identity")
        if any(exact(resolved)!=exact(x) for x in archived["calls"]):
            errors.append("archived_resolution")
        errors.extend(vectors.evaluate(dict(case=row["case"],request=row["packet"],
                              calls=[resolved,archived['calls'][0]]),row["expected"]))
    return errors


def run(e):
    plan=read(PLAN)
    for x in plan["source_pins"]:
        linked(ROOT,x)
    ref=read(HERE/"creature_provider_boundary_result_v2.json")
    earlier=ref["evidence"]
    d=e/earlier["archive_relative_path"]
    source=read(linked(d,earlier["receipt"]))
    require(source["ok"] and source["source_and_input_receipts_unchanged"],"Unverified provider precedent")
    reference={trial["profile"]:{v["case"]:v for v in trial["cases"]}
               for trial in read(linked(d,earlier["stdout"]))}
    native=recorded(e,plan)
    require(plan["requested_deliveries"]==192 and len(plan["cases"])==16
            and set(plan["roles"])=={"before","after"} and len(set(plan["hosts"]))==3
            and all(read(vectors.PLAN)["cases"][k]==v for k,v in plan["cases"].items()),
            "Changed trial denominator or grade")
    for name,count in plan["controls"].items():
        tests=unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))
        r=unittest.TextTestRunner(stream=sys.stderr,verbosity=2).run(tests)
        require(r.testsRun==count and r.wasSuccessful() and not r.skipped,"Delivery control")
    rows=[]
    for role,build in (("before",ref["prebuild"]),("after",ref["postbuild"])):
        d=e/build["archive_relative_path"]
        rr=read(linked(d,build["receipt"]))
        require(rr["ok"] and rr["source_and_input_receipts_unchanged"]
                and build["binary"]["sha256"]==plan["roles"][role]
                and read(linked(d,rr["stdout"]))["image"]==build["binary"],"Image predecessor")
        core=vectors.v1.fixture.LocomotionCore(linked(d,build["binary"]))
        packets={name:vectors.request(core,name) for name in plan["cases"]}
        packets.update({k:v["resolution_request"] for k,v in native.items()})
        require(len(packets)==plan["packets_per_image"],"Delivery packet count")
        for name,packet in packets.items():
            prior=native.get(name)
            for host in plan["hosts"]:
                expected=plan["cases"].get(name,"none")
                trial=single(core,copy.deepcopy(packet),host)
                row=dict(image=role,case=name,host=host,packet=packet,expected=expected,**trial)
                try:
                    row["faults"]=faults(row,prior,reference[role])
                except Exception as exc:
                    row["faults"]=["invalid_evaluator:"+type(exc).__name__]
                print("DELIVERY "+exact(row),file=sys.stderr,flush=True)
                rows.append({k:row[k] for k in ("case","host","image","kind","expected","code","faults") if k in row})
    require(len(rows)==plan["requested_deliveries"],"Incomplete delivery matrix")
    for x in plan["source_pins"]:
        linked(ROOT,x)
    return dict(rows=rows,counts={k:dict(collections.Counter(r["kind"] for r in rows if r["image"]==k))
                 for k in plan["roles"]},controls=sum(plan["controls"].values()),plan=digest(PLAN),
                 ledger_scope=plan["ledger_scope"],world_build_count=0,solver_steps=0,training_data_authority=False,
                 physical_acceptance_authority=False,release_authority=False)
