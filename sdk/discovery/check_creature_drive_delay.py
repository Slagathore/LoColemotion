"""Read the drive timing owner and independently regrade every retained episode."""

import json
import os
from pathlib import Path
import re
import sys

from check_creature_point_history import D, E, ROOT, require, encode, body_hash, load, git, digest, pin
import creature_drive_readback as delay
import creature_support_readback as support
import creature_release_readback as release
import creature_stagger_readback as stagger
import creature_easing_readback as easing
import creature_gather_readback as gather
import creature_compressed_readback as compression
import creature_rocking_readback as rocking
import creature_axial_readback as axial
import creature_braced_readback as braced
import creature_leverage_readback as leverage
import creature_reversal_readback as reversal
import creature_cpu_readback as cpu


def packets(folder, r, claim, result, readback):
    summary = r["replay"]
    route = claim["route"]
    width = 4 if readback in (gather, compression, rocking, axial, braced, leverage, reversal, cpu.TURN, cpu.FOLD, cpu.SIDE) else 2
    names = [f"reader-part-{n}" for n in range(width)] + (["reader-serial"] if route else [])
    duration = summary["wall_s"]
    require(set(duration) == set(names) and all(v > 0 for v in duration.values()))
    require(
        max(duration[n] for n in names[:width]) <= summary["parallel_s"]
        and summary["parallel_s"] + duration.get("reader-serial", 0) <= r["wall_by_stage_s"]["reader"] <= 3600
    )
    expected = list(readback.source_roles(route))
    parts = [list(range(k, len(expected), width)) for k in range(width)]
    require(summary["parts"] == parts)
    for name, indexes in zip(names[:width], parts, strict=True):
        p = load(folder / name / "packet.json")
        require(
            p["attempt"] == folder.name
            and p["source"] == body_hash(claim)
            and p["worlds"] == p["steps"] == 0
            and p["indices"] == indexes
            and p["slot"] == indexes[0]
            and p["digest"] == body_hash(p["data"])
        )
        if readback is cpu.SIDE:
            require(set(p) == {"attempt", "source", "slot", "worlds", "steps",
                               "indices", "data", "digest", "contrasts"})
            slot = indexes[0]
            timing = result["timing"]
            require(len(timing) == (4 if route else 24))
            parts0 = [i for i in range(len(timing)) if i % 4 == slot]
            body = dict(source=body_hash(claim), slot=slot, indices=parts0,
                        data=[timing[i] for i in parts0])
            require(encode(p["contrasts"]) == encode(dict(body, digest=body_hash(body))))
        for i, item in zip(indexes, p["data"], strict=True):
            row = result["decisions"]["reports"][i]
            require(
                encode(item)
                == encode(dict(grade=row, spec=expected[i], details=result["details"][row["cell"]]))
            )
    if route:
        require(
            summary["serial_agreement"] is True
            and digest(folder / "reader-serial/result.json") == r["reader_sha256"]
        )
    else:
        require(summary["serial_agreement"] is None and not (folder / "reader-serial").exists())
    return summary


def counts(d, r, plan):
    stages = r["completed_stages"]
    sizes = {k: v for k, _, v in plan["gates"]}
    require(
        stages
        == [k + "-gate" for k in sizes] + ["probe"] + (["native", "reader"] if r["physical_started"] else [])
    )
    require(set(stages) == set(r["wall_by_stage_s"]) and all(t > 0 for t in r["wall_by_stage_s"].values()))
    require(sum(r["wall_by_stage_s"].values()) <= r["wall_s"] and r["safety_controls"] == sizes)
    observed = [stage for stage in stages if stage != "reader"]
    if "reader" in stages:
        observed.extend(f"reader-part-{i}" for i in range(plan["reader_parts"]))
        if r["route"]:
            observed.append("reader-serial")
    for stage in observed:
        out = d / stage
        clean = load(out / "cleanup.json")
        require(
            clean["ok"]
            and not clean["errors"]
            and clean["stable_handles"]
            and clean["exact_job_membership"]
            and clean["pid_reopened_after_job_close"] is False
            and clean["cleanup_seconds"] == 10.0
            and not clean["release_authority"]
            and not clean["physical_acceptance_authority"]
            and all(m["final_wait"] == 0 for m in clean["members"] if m["member"])
        )
        if stage.endswith("-gate"):
            raw = (out / "stderr.log").read_text(encoding="utf8")
            require(
                re.findall(r"Ran (\d+) tests? in ", raw) == [str(sizes[stage[:-5]])]
                and raw.rstrip().endswith("OK")
            )
        else:
            require(not (out / "stderr.log").read_bytes().strip())
    probe = (d / "probe/stdout.log").read_text(encoding="utf8")
    require(
        probe.count("POINT_GATE ") == 1 and json.loads(probe.partition("POINT_GATE ")[2]) == r["preflight"]
    )
    return len(observed)


def landing_proof(previous, plan, head):
    """Recover the exact review used at admission."""
    source = plan["route"]
    uid = previous["verification"]
    require(re.fullmatch(re.escape(source) + r"-verification-[0-9a-f]{32}", uid))
    directory = E / uid
    require(directory.resolve() == directory and directory.is_dir())
    receipt = directory / "receipt.json"
    require(digest(receipt) == previous["verification_sha256"])
    proof = load(receipt)
    require(proof["source_commit"] == head and proof["archive_relative_path"] == uid
            and proof["ok"] is True and proof["source_and_input_receipts_unchanged"] is True
            and proof["exit_code"] == proof["world_build_count"] == proof["solver_steps"] == 0
            and proof["input_receipts"] == {source: previous["owner_sha256"]})
    for role, name in (("stdout", "stdout.log"), ("stderr", "stderr.log"), ("invocation", "invocation.json")):
        observed = directory / name
        require(observed.resolve() == observed and encode(pin(observed, directory)) == encode(proof[role]))
    call = load(directory / "invocation.json")
    require(call["program"] == (D / "check_creature_cpu_landing.py").read_text(encoding="utf8")
            and call["executable_sha256"] == digest(Path(sys.executable))
            and encode(call["additional_bindings"]) == encode(dict(attempt_id=source, route=True,
                                                                   plan=digest(cpu.LANDING.PLAN))))
    return load(directory / "stdout.log")


def landing_authorization(previous, plan, head):
    """On a main audit, reconstruct the complete pilot once more on the unchanged revision."""
    source = plan["route"]
    sealed = landing_proof(previous, plan, head)
    require(sealed["archive_relative_path"] == source and sealed["source_commit"] == head
            and sealed["live"] is True and (sealed["worlds"], sealed["controls"], sealed["steps"]) == (16, 4224, 21120)
            and sealed["route"] is True and sealed["complete"] is True and sealed["comparison"] is None
            and sealed["coverage"]["ready"] is True and sealed["route_binding"] is None
            and encode(verify(source, cpu.LANDING)) == encode(sealed))


def verify(owner, readback=delay):
    require(readback in (delay, support, release, stagger, easing, gather, compression, rocking, axial, braced, leverage, reversal, cpu.SEEK, cpu.ARRIVAL, cpu.TURN, cpu.STOP, cpu.FOLD, cpu.SIDE, cpu.IMPACT, cpu.LANDING))
    panel = readback in (cpu.SEEK, cpu.ARRIVAL, cpu.TURN, cpu.STOP, cpu.FOLD, cpu.SIDE, cpu.IMPACT, cpu.LANDING)
    active = readback in (support, release, stagger, easing)
    PLAN, DESIGN = readback.PLAN, readback.DESIGN
    selector = "drive_support" if active else "drive_delay"
    version = "v10" if active else "v9"
    if panel:
        selector, version = readback.selector, "v64" if readback is cpu.LANDING else "v37" if readback is cpu.IMPACT else "v18" if readback is cpu.SIDE else "v17" if readback is cpu.FOLD else "v16" if readback is cpu.STOP else "v14"
    if readback is release:
        selector, version = "drive_release", "v11"
    if readback is easing:
        selector, version = "drive_easing", "v13"
    if readback is gather:
        selector, version = "inverted_gather", "v14"
    if readback is compression:
        selector, version = "compressed_gather", "v16"
    if readback is rocking:
        selector, version = "rocking_drive", "v17"
    if readback is axial:
        selector, version = "axial_drive", "v18"
    if readback is braced:
        selector, version = "braced_pitch", "v21"
    if readback is leverage:
        selector, version = "leverage_pitch", "v24"
    if readback is reversal:
        selector, version = "reversal_pitch", "v27"
    if readback is stagger:
        selector, version = "drive_stagger", "v12"
    bundle = D / f"creature_comparison_component_{version}.json"
    plan = load(PLAN)
    require(
        pin(DESIGN, ROOT) == plan["design"]
        and plan["experiment"] == load(DESIGN)
        and digest(DESIGN) == (readback.expected if panel or readback in (gather, compression, rocking, axial, braced, leverage, reversal)
                                else "01f5ca57af6b18da0f375104b3216d6b0ef17e6962df8da1c13fed9177616774" if readback is easing
                                else "08d9482849a3f4e0f6857c04f61749ed64712b2763b0b23ac2f564438f5ae34f" if readback is stagger
                                else "3d04ca835b72b9354aec5baa7b0f8aa62961dbd4cc460ee79ac1ff15be3912c7" if readback is release
                                else "db3a24f69ae72cdc07da23651be4f7dc520a97ba62a20fe1883d9dbe390d74ff" if active else "99e3f19a7fe42ab2aacae257e30a66b9b0da10c41cd235d1095d7c08ec2bb3cb")
    )
    require(
        ROOT.as_posix() == git("rev-parse", "--show-toplevel")
        and git("remote", "get-url", "origin") == "https://github.com/Slagathore/LoColemotion.git"
        and git("config", "core.hooksPath") == ".githooks"
        and (
            owner in (plan["id"], plan["route"])
            or re.fullmatch(re.escape(plan["id"]) + r"-gate-[a-f0-9]{32}", owner)
        )
    )
    d = E / owner
    require(d.resolve() == d and d.is_dir())
    r = load(d / "receipt.json")
    route = owner == plan["route"]
    live = owner in (plan["id"], plan["route"])
    head = git("rev-parse", "HEAD")
    require(
        r["source_commit"] == head == git("rev-parse", "origin/main")
        and r["plan_sha256"] == digest(PLAN)
        and r["archive_relative_path"] == owner
        and r["route"] is route
        and r["physical_launch_requested"] is live
        and r["synthetic"] is not live
        and not any(
            r[k]
            for k in (
                "physical_acceptance_authority",
                "training_data_authority",
                "release_authority",
                "model_trained",
            )
        )
    )
    if live:
        require(
            git("rev-parse", "HEAD^") == plan["source_parent_commit"]
            and not git("status", "--short")
            and load(bundle)[selector] == pin(PLAN, ROOT)
        )
    else:
        require(head == plan["source_parent_commit"])
    require(r["runtime_sha256"] == plan["runtime_sha256"] == body_hash(r["bindings"]))
    require(digest(Path(sys.executable)) == r["bindings"]["interpreter"])
    for key, env in (("core", "QUADRUPED_TEST_CORE"), ("baseline", "PORTABLE_BATCH_BASELINE_CORE")):
        require(digest(Path(os.environ[env])) == r["bindings"][key] == plan[key + "_sha256"])
    for ref in plan["source_pins"]:
        require(pin(ROOT / ref["path"], ROOT) == ref)
    paths = {f.relative_to(d).as_posix(): f for f in d.rglob("*") if f.is_file() and f != d / "receipt.json"}
    require(len(paths) == len(r["artifacts"]))
    for ref in r["artifacts"]:
        path = paths.pop(ref["path"])
        require(path.stat().st_size == ref["bytes"] and digest(path) == ref["sha256"])
    require(not paths and load(d / "declaration.json")["plan"] == plan)
    tickets = sorted(x.parent.name for x in d.glob("episodes/*/world-claimed.json"))
    reports = sorted(x.parent.name for x in d.glob("episodes/*/summary.json"))
    require((len(tickets), len(reports)) == (r["claimed_worlds"], r["summarized_worlds"]))
    out = dict(
        archive_relative_path=owner,
        source_commit=head,
        route=route,
        live=live,
        complete=False,
        owner_receipt=pin(d / "receipt.json", d),
        identity=pin(d / "declaration.json", d),
        plan=pin(PLAN, ROOT),
        claimed=tickets,
        finished=reports,
        artifact_bytes=sum(x["bytes"] for x in r["artifacts"]),
        inventory=len(r["artifacts"]),
        wall_s=r["wall_s"],
        wall_by_stage_s=r["wall_by_stage_s"],
        world_build_count=0,
        solver_steps=0,
        training_data_authority=False,
        physical_acceptance_authority=False,
        release_authority=False,
    )
    if not r["ok"]:
        return dict(out, error=r["error"], physical_started=r["physical_started"])
    require(r["zero_world_gate_passed"] and r["source_runtime_unchanged"] and r["physical_started"] is live)
    gate = load(d / "gate-receipt.json")
    require(
        gate["zero_world_gate_passed"]
        and not gate["physical_started"]
        and gate["safety_controls"] == r["safety_controls"]
        and gate["preflight"] == r["preflight"]
        and gate["source_commit"] == head
        and gate["plan_sha256"] == digest(PLAN)
    )
    require(
        gate["preflight"]["worlds"] == gate["preflight"]["solver_steps"] == 0
        and gate["preflight"]["profiles"] == 90
        and gate["preflight"]["anchors"] == 50
        and gate["preflight"]["timings"] == (sum(readback.counts) if panel else 98 if readback is reversal
                                             else 74 if readback is leverage
                                             else 50 if readback is braced
                                             else 219 if readback is axial
                                             else 169 if readback is rocking
                                             else 131 if readback is compression
                                             else 97 if readback is gather else 121 if active else 85)
        and len(gate["preflight"]["timing_sha256"]) == 64
    )
    width = 4 if readback in (gather, compression, rocking, axial, braced, leverage, reversal, cpu.TURN, cpu.FOLD, cpu.SIDE) else 2
    require(type(plan["reader_parts"]) is int and plan["reader_parts"] == width)
    if panel or readback in (gather, compression, rocking, axial, braced, leverage, reversal):
        expected = []
        for role in (True, False):
            names = [row["declaration"]["cell_id"] for row in readback.source_roles(role)]
            require(len(set(names)) == len(names) == plan["route_worlds" if role else "worlds"])
            expected.append(dict(attempt=plan["route" if role else "id"],
                                 sizes=[len(names[k::width]) for k in range(width)], cells=names))
        require(encode(expected) == encode(gate["preflight"]["replay_roles"]))
    out.update(
        cleanup_jobs=counts(d, r, plan),
        gate=pin(d / "gate-receipt.json", d),
        preflight=gate["preflight"],
        tests=sum(r["safety_controls"].values()),
    )
    if not live:
        require(
            not tickets
            and not reports
            and not (d / "consumed.json").exists()
            and not (d / "episodes").exists()
        )
        return dict(out, complete=True, worlds=0, controls=0, steps=0)
    limit = (17 if route else 104) if active else (13 if route else 72)
    decisions = (4926 if route else 49920) if active else (3006 if route else 34560)
    if readback is gather:
        limit, decisions = (17, 4926) if route else (80, 38400)
    if readback is compression:
        limit, decisions = (27, 8802) if route else (104, 49920)
    if readback is rocking:
        limit, decisions = (41, 14598) if route else (128, 61440)
    if readback is axial:
        limit, decisions = (59, 22314) if route else (160, 76800)
    if readback is braced:
        limit, decisions = (18, 7716) if route else (32, 15360)
    if readback is leverage:
        limit, decisions = (26, 11556) if route else (48, 23040)
    if readback is reversal:
        limit, decisions = (34, 15396) if route else (64, 30720)
    if panel:
        limit = readback.counts[not route]
        decisions = limit * readback.horizons[not route]
    claim = load(d / "consumed.json")
    require(
        digest(d / "consumed.json") == r["claim_sha256"]
        and claim["gate_sha256"] == out["gate"]["sha256"]
        and claim["route"] is route
        and claim["world_limit"] == limit
        and claim["gate_complete"]
        and claim["attempt_id"] == owner
        and claim["source_commit"] == head
        and claim["plan_sha256"] == digest(PLAN)
        and claim["route_receipt"] == r["route_receipt"]
        and claim["runtime_sha256"] == plan["runtime_sha256"]
        and claim["core_sha256"] == plan["core_sha256"]
        and claim["ledger_scope"] == r["ledger_scope"] == plan["ledger_scope"]
        and all(
            claim[k] is False
            for k in ("physical_acceptance_authority", "training_data_authority", "release_authority")
        )
    )
    if not route:
        prev = r["route_receipt"]
        if readback is cpu.LANDING:
            landing_authorization(prev, plan, head)
        require(
            prev["source"] == plan["route"]
            and digest(E / plan["route"] / "receipt.json") == prev["owner_sha256"]
            and digest(E / prev["verification"] / "receipt.json") == prev["verification_sha256"]
            and load(E / prev["verification"] / "stdout.log")["complete"]
        )
    observed = d / "reader" / "result.json"
    result = load(observed)
    require(
        digest(observed) == r["reader_sha256"]
        and result["ok"]
        and tickets == reports == sorted(result["details"])
        and not any(
            result[k]
            for k in (
                "reader_worlds",
                "reader_steps",
                "training_data_authority",
                "physical_acceptance_authority",
                "release_authority",
            )
        )
    )
    out["replay"] = packets(d, r, claim, result, readback)
    out.update(readback.grade(d / "episodes", route, result))
    require(
        out["worlds"] == result["cells"] == len(tickets) == limit
        and out["controls"] == result["controls"] == decisions
        and out["steps"] == result["steps"] == out["controls"] * 5
    )
    return dict(
        out,
        complete=True,
        claim=pin(d / "consumed.json", d),
        route_binding=r["route_receipt"],
        reader=pin(observed, d),
        reader_sha256=digest(observed),
    )


if __name__ == "__main__":
    print(json.dumps(verify(os.environ["LOCO_DRIVE_AUDIT"]), allow_nan=False, separators=(",", ":")))
