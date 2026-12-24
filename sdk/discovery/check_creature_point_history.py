"""Second reading of CPU search evidence without importing the sampler or constructing a model.

This script consumes LOCO_POINT_AUDIT from its bound invocation. Report an
interruption separately. Never infer a zero grade for a missing episode.
"""

import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys

import numpy as np

ROOT = Path.cwd()
D = ROOT / "sdk/discovery"
E = (ROOT.parent / "SporeSpore_Evidence").resolve()
PLAN = D / "creature_control_points_v1.json"
NOMINAL = [
    [0.84, 0.79, 0.02, 0.03, 92],
    [0.06, 0.03, 0.74, 0.76, 76],
    [0.05, 0.02, 0.87, 0.16, 70],
    [0.73, 0.04, 0.74, 0.03, 55],
]
ARMS = ("teacher", "fixed")
ANCHORS = ("zero_velocity_brake", "side_timed", "response_unchanged", "inward", "incumbent")
PHYSICAL = (0, 1, 3, 6)


def require(value):
    if not value:
        raise ValueError("CPU evidence does not reconstruct")


def load(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def encode(v):
    return json.dumps(v, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def body_hash(v):
    return hashlib.sha256(encode(v)).hexdigest()


def pin(p, base):
    return dict(path=p.relative_to(base).as_posix(), sha256=digest(p), byte_length=p.stat().st_size)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def counts(d, r, plan):
    stages = r["completed_stages"]
    sizes = {k: v for k, _, v in plan["gates"]}
    require(
        stages
        == [k + "-gate" for k in sizes]
        + ["probe"]
        + (["native", "reader"] if r["physical_started"] else [])
    )
    require(set(stages) == set(r["wall_by_stage_s"]) and all(t > 0 for t in r["wall_by_stage_s"].values()))
    require(sum(r["wall_by_stage_s"].values()) <= r["wall_s"] and r["safety_controls"] == sizes)
    for stage in stages:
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
    return len(stages)


def sample(b, cycle, center):
    rng = random.Random(1061228 + b * 100 + cycle)
    change = [[rng.gauss(0.0, sigma) for sigma in (0.18, 0.16, 0.18, 0.16, 8.0)] for _ in range(4)]
    rows = [center]
    for sign in (-1, 1):
        trial = []
        for c, t, base in zip(center, change, NOMINAL, strict=True):
            pose = []
            for i in range(4):
                val = c[i] + sign * t[i]
                pose.append(round(min(0.9, base[i] + 0.12, max(-0.9, base[i] - 0.12, val)), 9))
            pose.append(min(base[4] + 8, max(base[4] - 8, round(c[4] + sign * t[4]))))
            trial.append(pose)
        rows.append(trial)
    return rows


def select(pairs):
    require(len(pairs) in (3, 6))
    invalid = set()
    by_program = {}
    for i, p in enumerate(pairs):
        key = p[0]["program"]
        require(len(p) == 2 and key == p[1]["program"] and [x["sign"] for x in p] == [1, -1])
        if any(x["crossings"] or x["nonconvergence"] for x in p):
            invalid.add(key)
        by_program.setdefault(key, i)

    def cost(i):
        a, b = pairs[i]
        return (
            -int(a["eligible"]) - int(b["eligible"]),
            -min(a["terminal"], b["terminal"]),
            -min(a["peak"], b["peak"]),
            -min(a["finish"], b["finish"]),
            a["positive_j"] + b["positive_j"],
            i,
        )

    return min((i for n, i in by_program.items() if n not in invalid), key=cost, default=None)


def scan(folder, info, spec):
    n = spec["decisions"]
    c = load(folder / "creature.json")
    body = c["compiled"]
    joints = body["morphology"]["morphology_spec"]["joints"]
    feet = set(
        c["spec"]["geom_names"].index(t["body_id"] + "_geom")
        for t in body["morphology"]["morphology_spec"]["contact_sites"]
    )
    require(len(joints) == 8 and feet == {3, 5, 7, 9})
    model = load(folder / "metadata.json")
    q = model["initial"]
    v = [0.0] * 14
    require(
        body_hash(q) == info["initial"]
        and digest(folder / "model.xml") == info["model"]
        and digest(folder / "solves.jsonl") == info["sha256"]
        and digest(folder / "control.jsonl") == info["control_sha256"]
    )
    if spec["start"].startswith("reversal_"):
        from creature_reversal_readback import initial
        initial(body, spec, q)
    elif spec["start"].startswith("leverage_"):
        from creature_leverage_readback import initial
        initial(body, spec, q)
    elif spec["start"].startswith("braced_"):
        from creature_braced_readback import initial
        initial(body, spec, q)
    else:
        require(
            q[:2] == [0.0, 0.0]
            and q[7:] == [q[7]] + [0.0] * 7
            and q[7] == (joints[0]["upper_limit_rad"] * 0.98 if spec["start"] == "upper" else 0.0)
        )
    angle = 0 if spec["start"] == "upright" else spec["sign"] * (math.pi - 0.05)
    require(q[3:7] == [math.cos(angle / 2), math.sin(angle / 2), 0.0, 0.0])
    duration = longest = violations = updates = unresolved = 0
    best = -1.0
    energy = 0.0
    first = {}
    old = [0.0] * 8
    speeds = hashlib.sha256()
    with (folder / "control.jsonl").open("rb") as actions, (folder / "solves.jsonl").open("rb") as history:
        for k in range(n):
            item = json.loads(next(actions))
            cmd = item["command"]
            obs = item["native_observation"]
            resolution = cmd["resolution"]
            code = resolution.get("response_search", {}).get("selection_reason")
            skill = "active" if spec["label"] not in ARMS or k < 336 else "brake" if k < 360 else "stand"
            require(
                item["skill"] == skill
                and item["outer_step"] == cmd["request"]["state"]["semantic_step"] == k
            )
            require(
                encode(obs["qpos"]) == encode(q)
                and encode(obs["qvel"]) == encode(v)
                and resolution["previous_canonical_velocities_rad_s"] == old
            )
            if obs["contacts"] and "whole_body_contacts" in cmd["request"]:
                first.setdefault("feedback", k)
            if code in ("position_restoration", "upright_stance"):
                first.setdefault(code, k)
            if code == "model_nonconvergence":
                unresolved += 1
            old = cmd["native_targets"]
            speeds.update(encode(old))
            for i in range(5):
                row = json.loads(next(history))
                updates += 1
                require(
                    row["step"] == updates
                    and abs(row["time_s"] - updates / 600.0) < 1e-10
                    and encode(row["ctrl"]) == encode(old)
                    and not any(row["warnings"])
                    and row["before_qpos"] == q
                    and row["before_qvel"] == v
                )
                if not i:
                    require(row["contacts"] == obs["contacts"])
                f = np.array(row["joint_force_nm"], float)
                require(
                    f.tolist() == row["actuator_force_nm"] == row["sensors"][::2] == row["sensors"][1::2]
                )
                energy += float(np.maximum(0.0, f * (np.array(row["qpos"][7:]) - q[7:])).sum())
                q, v = row["qpos"], row["qvel"]
                up = 1.0 - 2.0 * (q[4] ** 2 + q[5] ** 2)
                best = max(best, up)
                touch = set()
                for contact, hit in zip(row["contacts"], row["reactions"], strict=True):
                    require(hit["index"] == contact["native_index"] and 0 in contact["geom"])
                    touch.add(max(contact["geom"]))
                    loc = hit["address"]
                    count = hit["dim"]
                    require(
                        hit["wrench"]
                        == (
                            [0.0] * 6
                            if loc < 0
                            else row["constraint"][loc : loc + count] + [0.0] * (6 - count)
                        )
                    )
                crossed = any(
                    x > j["upper_limit_rad"] or x < j["lower_limit_rad"]
                    for x, j in zip(q[7:], joints, strict=True)
                )
                violations += int(crossed)
                level = q[2] / body["geometry"]["initial_torso_center_y_m"]
                still = math.sqrt(sum(x * x for x in v[3:6])) <= 0.5
                if (
                    not crossed
                    and still
                    and 1 not in touch
                    and feet <= touch
                    and level >= 0.75
                    and up >= 0.95
                ):
                    duration += 1
                    longest = max(duration, longest)
                else:
                    duration = 0
        require(not actions.read(1) and not history.read(1) and updates == n * 5)
    deg = lambda u: math.degrees(math.acos(max(-1.0, min(1.0, -u))))
    grade = dict(
        body=spec["body"],
        cell=folder.name,
        program=spec["program"],
        sign=spec["sign"],
        label=spec["label"],
        decisions=n,
        steps=updates,
        crossings=violations,
        nonconvergence=unresolved,
        peak=deg(best),
        finish=deg(up),
        terminal=duration,
        longest=longest,
        positive_j=energy,
        eligible=not violations and duration >= 300,
    )
    require(load(folder / "summary.json")["result"] == grade)
    return grade, first, (info["model"], info["initial"], info["sha256"], speeds.hexdigest())


def forecast(left, right, refs):
    if left is None:
        return dict(
            selected=False, advantage=False, regression=False, terminal_pair=False, rotation_lead=False
        )
    peers = refs + ([right] if right is not None else [])

    def beats(x, y):
        return min(x[i]["peak"] - y[i]["peak"] for i in range(2)) >= 5.0

    gain = all(beats(left, r) for r in refs)
    other = right is not None and beats(left, right)
    loss = any(v[i]["eligible"] and not left[i]["eligible"] for v in peers for i in range(2))
    if right is not None and all(beats(right, row) for row in refs) and not gain:
        loss = True
    return dict(
        selected=True,
        rotation_lead=gain,
        regression=loss,
        terminal_pair=all(x["eligible"] for x in left),
        beats_other=other,
        advantage=gain and other and not loss,
        peak_deltas=[[a["peak"] - b["peak"] for a, b in zip(left, w, strict=True)] for w in peers],
    )


def grade(root, route, report):
    steps = []
    plans = {}
    decision = {}
    first_seen = {}
    touch = 0
    same = True
    repeat = []
    for body in [2] if route else PHYSICAL:

        def read(label, sign, cycle=None, index=None, knots=None, start="inverted", length=480):
            nonlocal same, touch
            sample_id = label if knots is None else f"{label}_{cycle}_{index}"
            cell = f"points_{body}_{sample_id}_{'p' if sign == 1 else 'n'}_{start}"
            f = root / cell
            role = load(f / "role.json")
            require(
                [
                    role[k]
                    for k in ("body", "label", "sign", "cycle", "index", "points", "start", "decisions")
                ]
                == [body, label, sign, cycle, index, knots, start, length]
            )
            prof = role["declaration"]["profile"]
            require(role["program"] == body_hash(knots or prof) and role["declaration"]["cell_id"] == cell)
            if knots:
                require(
                    prof["id"] == "point_search"
                    and prof["response_search"]["withdrawal"] == "restore_position"
                )
                for knot, stage in zip(knots, prof["phases"][:4], strict=True):
                    pose = knot[:4] if sign > 0 else knot[2:4] + knot[:2]
                    require(
                        stage["pose"] == pose + [-x for x in pose]
                        and stage["maximum_hold_steps"] == knot[-1] == stage["minimum_hold_steps"] + 1
                    )
            claim = load(f / "world-claimed.json")
            require(
                claim
                == dict(
                    cell=cell,
                    role_sha256=digest(f / "role.json"),
                    claim=digest(root.parent / "consumed.json"),
                    attempt_id=root.parent.name,
                )
            )
            record, seen, physical = scan(f, report["details"][cell], role)
            if label == "teacher" and "feedback" in seen:
                touch += 1
            if start == "upper":
                require("position_restoration" in seen)
            if start == "upright":
                require("upright_stance" in seen)
            if knots:
                key = body, sign, start, role["program"]
                if key in first_seen:
                    earlier, signature = first_seen[key]
                    require(physical[:2] == signature[:2])
                    repeat.append((earlier, cell, signature == physical))
                    same = same and signature == physical
                else:
                    first_seen[key] = (cell, physical)
            steps.append(record)
            return record

        anchors = []
        for k, label in enumerate(ANCHORS):
            anchors.append(
                [
                    read(label, side, length=18 if route else 480)
                    for side in ((1 - 2 * (k % 2),) if route else (1, -1))
                ]
            )
        if route:
            read("fixed", 1, 0, 0, NOMINAL, "upright", 18)
            read("fixed", -1, 0, 1, sample(2, 0, NOMINAL)[1], "upper", 18)
        winners = {}
        for name in ("teacher",) if route else ("fixed", "teacher") if body in (0, 3) else ARMS:
            programs = []
            initial = sample(body, 0, NOMINAL)
            for cycle in (0, 1):
                if cycle == 0:
                    trials = initial
                else:
                    candidate = select(programs)
                    middle = (candidate or 0) if name == "teacher" else 0
                    trials = sample(body, 1, initial[middle])
                for index, p in enumerate(trials):
                    programs.append([read(name, side, cycle, index, p) for side in (1, -1)])
            winner = select(programs)
            plans[f"{body}_{name}"] = dict(
                eligible_choice=candidate, center=middle, moved=middle != 0, winner=winner
            )
            winners[name] = programs[winner] if winner is not None else None
        if not route:
            a, b = winners["teacher"], winners["fixed"]
            decision[str(body)] = dict(
                teacher=forecast(a, b, anchors),
                fixed=forecast(b, a, anchors),
                winners={k: [u["cell"] for u in x] if x else [] for k, x in winners.items()},
            )

    require(touch and report["decisions"] == dict(plans=plans, reports=steps) == load(root / "worker.json"))
    require(len(report["pairs"]) == len(repeat) >= (2 if route else 40))
    for row, (a, b, equal) in zip(report["pairs"], repeat, strict=True):
        require(row["reference"] == a and row["repeat"] == b)
        if not equal:
            require(bool(row["first"]))
        same = same and not row["first"] and row["grade_equal"]
    if route:
        require(same and report["coverage"]["complete"] and report["comparison"] is None)
    else:
        complete = all(d[v]["selected"] for d in decision.values() for v in ARMS)
        regression = any(d["teacher"]["regression"] for d in decision.values())
        x, y = [sum(d[k]["advantage"] for d in decision.values()) for k in ARMS]
        leads = {
            k: [b for b, d in decision.items() if d[k]["rotation_lead"] or d[k]["terminal_pair"]]
            for k in ARMS
        }
        require(
            report["comparison"]
            == dict(
                bodies=decision,
                teacher_wins=x,
                fixed_wins=y,
                teacher_regression=regression,
                complete_safe_comparison=complete,
                repeat_agreement=same,
                leads=leads,
                teacher_priority=complete and same and x >= 2 and y == 0 and not regression,
                recovery_demonstrated=False,
                training_authority=False,
                release_authority=False,
            )
        )
    return dict(
        worlds=len(steps),
        controls=sum(row["decisions"] for row in steps),
        steps=sum(row["steps"] for row in steps),
        coverage=report["coverage"],
        plans=plans,
        crossings=sum(r["crossings"] > 0 for r in steps),
        eligible=sum(r["eligible"] for r in steps),
        comparison=report["comparison"],
        repeat_pairs=len(repeat),
        matches=same,
    )


def verify(owner):
    plan = load(PLAN)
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
            and load(D / "creature_comparison_component_v8.json")["control_points"] == pin(PLAN, ROOT)
        )
    else:
        require(head == plan["source_parent_commit"])
    require(r["runtime_sha256"] == plan["runtime_sha256"] == body_hash(r["bindings"]))
    require(digest(Path(sys.executable)) == r["bindings"]["interpreter"])
    for key, env in (("core", "QUADRUPED_TEST_CORE"), ("baseline", "PORTABLE_BATCH_BASELINE_CORE")):
        require(digest(Path(os.environ[env])) == r["bindings"][key] == plan[key + "_sha256"])
    for ref in plan["source_pins"]:
        require(pin(ROOT / ref["path"], ROOT) == ref)
    paths = {
        f.relative_to(d).as_posix(): f for f in d.rglob("*") if f.is_file() and f != d / "receipt.json"
    }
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
    )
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
    limit = 19 if route else 136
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
    )
    if not route:
        prev = r["route_receipt"]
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
    out.update(grade(d / "episodes", route, result))
    require(
        out["worlds"] == result["cells"] == len(tickets) == limit
        and out["controls"] == result["controls"] == (5886 if route else 65280)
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
    print(json.dumps(verify(os.environ["LOCO_POINT_AUDIT"]), allow_nan=False, separators=(",", ":")))
