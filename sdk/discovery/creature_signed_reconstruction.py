"""Independent roster and native transfer replay. Never import the owner or packet builder."""
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import re

from creature_batch import bridge
from creature_feedback_replay import identity, double, words, STATE, COMMAND
from creature_host_targets import profile
from creature_signed_audit import archive_tables, reference_projection
from check_creature_signed_agreement import check_statement
from creature_jolt_reconstruction import ENGINE

if not __debug__:
    raise RuntimeError("Signed comparison requires assertions")

D = Path("sdk/discovery")
E = Path("../SporeSpore_Evidence")
HOSTS = ("mujoco", "rapier_parry", "godot_jolt", "godot_jolt_metered")
ARMS = ("fixed27","repeat","baseline","scheduler","hold_low","rise_low","hold_mid","rise_mid")


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for data in iter(lambda: stream.read(2**20), b""):
            h.update(data)
        return h.hexdigest()


def checked(directory, reference):
    f = directory / reference["path"]
    assert f.resolve(strict=True).is_relative_to(directory.resolve(strict=True)) and f.is_file()
    assert digest(f) == reference["sha256"] and f.stat().st_size == reference.get("bytes",reference.get("byte_length"))
    return f


def read(directory, reference):
    return json.loads(checked(directory, reference).read_bytes())


def design(plan):
    source = D / "creature_signed_feedback_design_v2.json"
    assert digest(source) == "6dacf52fcb89ceb34b02e2755642271e5482a47106a761453e6fde8e01b497e6"
    expected = json.loads(source.read_bytes())
    assert identity({k:plan[k] for k in expected}) == identity(expected)
    assert plan["schema_version"] == "locolemotion_signed_feedback_design_v2"
    assert plan["id"] == "sdk2-signed-feedback-v2" and plan["route"] == "sdk2-signed-feedback-route-v2"
    assert plan["hosts"] == list(HOSTS) and plan["measured_hosts"] == [HOSTS[0], HOSTS[1], HOSTS[-1]]
    assert plan["steps"] == 1440 and plan["route_steps"] == 145 and plan["seed"] == 1062259
    old = read(Path("."), plan["prior_failure"])
    audit = read(Path("."), plan["exit_sequence"])
    prior = old["summary"]
    sequence = audit["summary"]["result"]
    assert old["source_commit"] == audit["source_commit"] == plan["source_parent_commit"]
    assert prior["started"] == prior["observed"] + prior["invalid"] == 61
    assert prior["invalid"] == 1 and not prior["success"] and not prior["main_started"]
    assert prior["invalid_cell"] == sequence["failed"] and not sequence["route_complete"]
    assert audit["summary"]["agreement"] and sequence["replies"] == 4205
    assert plan["shutdown"]["nodes"] == 29 and plan["shutdown"]["empty_callbacks"] == 2
    earlier = read(Path("."), plan["prior_repeat"])
    assert earlier["source_commit"] == plan["repeat_source"] and earlier["independent_agreement"]
    assert earlier["accepted_worlds"] == 304 and earlier["solver_steps"] == 2096720
    assert earlier["controller_decisions"] == 419344 and len(earlier["all_owners"]) == 4
    assert earlier["withheld_worlds"] == earlier["invalid_worlds"] == 0
    carried = [i for i in (4,5,6,7) if all(next(row for row in panel["comparison"]["arms"]
              if row["index"] == i)["shortlisted"] for panel in earlier["all_owners"][1:])]
    assert carried and plan["survivors"] == carried == earlier["comparison"]["survivors"]
    assert plan["arms"] == [0,1,2,3] + carried
    assert plan["route_worlds"] == 8*len(plan["arms"]) and plan["main_worlds"] == 16*len(plan["arms"])
    assert plan["route_controls"] == plan["route_worlds"]*145 and plan["main_controls"] == plan["main_worlds"]*1440
    assert plan["gate_only_controls"] == dict(zip(HOSTS, (46,65,85,93), strict=True))
    original = read(Path("."),plan["effort"])
    assert all(plan[k] == original[k] for k in ("eligibility","godot_version","instrumented_version",
           "runtime","executables","controller_sha256","provider","reply_policy","witness_policy","worker_limit_s"))
    assert plan["experiment"]["binaries"] == original["experiment"]["binaries"]
    assert plan["gates"][:26] == original["gates"]
    assert len(plan["gates"]) == len({g[1] for g in plan["gates"]}) == len({g[0] for g in plan["gates"]}) == 46
    assert sum(g[2] for g in plan["gates"]) == 729
    for anchor in ("mapper","budgets","inward"):
        a = read(Path("."),plan[anchor])
        assert a["source_commit"] == plan["repeat_source"] and a["world_build_count"] == a["solver_steps"] == 0
        assert a["summary"]["agreement"] and a["summary"]["result"]["priority"]
        if anchor == "mapper":
            assert a["summary"]["result"]["priority"] == ["screen","signed"]
            for image in ("screen","signed"):
                counts = a["summary"]["result"]["counts"][image]
                assert set(counts) == set(HOSTS[:3]) and all(x["rows"]==x["exact_rows"]==2304 and
                    x["different"]==x["refused"]==0 for x in counts.values())
    return earlier


def inputs(plan, rev, route, attempt):
    build = read(Path("."), plan["provider"])["postbuild"]
    folder = E/build["archive_relative_path"]
    image = checked(folder, build["binary"])
    assert digest(image) == plan["controller_sha256"] == "dea0c355f417b4bb6186a448135e8be4a0f996828f19dc4dfbaafbf7e8a34b2e"
    assert read(folder,build["receipt"])["ok"] and read(folder,build["stdout"])["image"] == build["binary"]
    return setup_inputs(plan, rev, route, attempt, image, plan["arms"])


def setup_inputs(plan, rev, route, attempt, image, indices):
    """Recompute setup mappings with the verified controller image of this trial."""
    core = bridge.LocomotionCore(image)
    controller = digest(image)
    first = read(Path("."), plan["opening"])
    result = read(Path("."), plan["opening_result"])
    owner = result["all_owners"][1]
    opening = E / owner["owner"]
    assert opening.resolve().parent == E.resolve() and digest(opening/"receipt.json") == owner["digest"]
    receipt = json.loads((opening/"receipt.json").read_bytes())
    assert receipt["contract"] == dict(first,naconmax=6144) and receipt["source_commit"] == result["source_commit"]
    assert receipt["physical_started"] and receipt["ok"] and receipt["zero_world_gate_passed"] and not receipt["synthetic"]
    assert result["independent_agreement"] and result["full_capture"] and len(first["cells"]) == 96
    refs = {r["path"]:r for r in receipt["artifacts"]}
    assert len(refs) == len(receipt["artifacts"])
    groups, selected = {}, {}
    for i,cell in enumerate(first["cells"]):
        b,condition,idx,side = map(int,cell["cell_id"].split("_")[1:])
        if condition != 1 or b not in ([2] if route else [2,4]) or idx not in indices:
            continue
        start = first["initial_lateral_velocities_m_s"][i]
        assert start == (-.0045,.0045)[side]
        prefix = f"native/batch_{i//4:03d}/"
        model = read(opening, refs[prefix+f"cell_{i%4}/creature.json"])
        if prefix not in groups:
            with checked(opening,refs[prefix+"controller.jsonl"]).open("rb") as stream:
                groups[prefix] = [json.loads(next(stream)) for _ in range(32)]
        rows = [x for x in groups[prefix] if x["binding"]["cell_id"] == cell["cell_id"]]
        assert len(rows) == 8 and [x["outer_step"] for x in rows] == list(range(8))
        assert all(x["cell"] == i%4 and x["binding"]["model_xml_sha256"] == model["binding"]["model_xml_sha256"] for x in rows)
        assert model["descriptor"] == cell["descriptor"] and cell["motor_effectiveness"] == [.75,.75,1.,1.]*2
        assert (b,idx,side) not in selected
        selected[b,idx,side] = cell, model, rows, start
    assert set(selected) == set(product(([2] if route else [2,4]),indices,(0,1)))
    tables = archive_tables(plan)
    all_inputs = {}
    for host in HOSTS:
        for (b,idx,side), (assignment,model,rows,speed) in selected.items():
            code = f"{host}_{b}_1_{idx}_{side}"
            endpoint = HOSTS[2] if host == HOSTS[-1] else host
            extras = dict(engine_sha256=ENGINE,jolt_meter="motor_v2") if host == HOSTS[-1] else {}
            base, frames, values, projected = [],[],[],[]
            binding = model["binding"]
            for t, row in enumerate(rows):
                request = row["resolution_request"]["provider_request"]
                current = request["deterministic_baseline"]
                assert current["semantic_step"] == t and request["descriptor"] == assignment["descriptor"]
                frame = core.canonical_velocity_host_map_v1(dict(
                    schema_version="sporespore_canonical_velocity_host_map_request_v1", descriptor=assignment["descriptor"],
                    canonical_actuation=current, host_profile=profile(endpoint)))
                assert frame["semantic_step"] == t and frame["world_build_count"] == 0
                x = [q["combined_canonical_target_velocity_rad_s"] for q in current["ordered_commands"]]
                target = [-a if endpoint == "godot_jolt" else a for a in x]
                assert list(map(double,target)) == [double(q["host_target_velocity_rad_s"]) for q in frame["ordered_commands"]]
                assert len(target) == 8
                base.append(current)
                frames.append(frame)
                values.append(x)
                projected.append(list(map(words,target)))
            p = dict(schema_version="locolemotion_signed_feedback_input_v1",
                feedback_schema="locolemotion_signed_feedback_session_v1", host=endpoint, cell_id=code, name=model["descriptor"]["morphology_id"],
                descriptor=model["descriptor"], descriptor_sha256=binding["descriptor_sha256"], morphology=model["compiled"]["morphology"],
                morphology_sha256=binding["morphology_spec_sha256"], model_xml_sha256=binding["model_xml_sha256"],
                xml=model["model_xml"], height=model["spec"]["initial_qpos"][2], assignment=assignment,
                godot_caps=[v["jolt"]["selected"] for v in tables[0][assignment["cell_id"]]["motors"]],
                attempt_id=attempt,source_commit=rev,seed=1062259,arm=ARMS[idx],lateral_velocity_m_s=speed,
                validate_only=False,controller_sha256=controller,frequency=120,input_only_controls=8,
                decisions=145 if route else 1440,frames=frames,canonical=base,targets=values,target_bits=projected,**extras)
            p["envelope"] = reference_projection(tables,p)
            all_inputs[code] = p
    return all_inputs, {ARMS[k[1]]:v[0]["profile"] for k,v in selected.items()}, image


def row(p, grade, views, observed, route):
    if route:
        assert "signed" not in observed and len(views) == 146
        return None
    assert len(views) == 1441
    host, b, condition, arm, side = p["cell_id"].rsplit("_",4)
    b, i, s = int(b), int(arm), int(side)
    assert host in HOSTS and condition == "1"
    status = grade["status"]
    if any(x != "effort" for x in grade["issues"]) or ("effort" in grade["issues"] and not grade["unknown"]):
        status = "miss"
    assert grade["eligible"] is (status == "eligible")
    assert host != HOSTS[2] or grade["unknown"] == ["nonzero_force"]
    x, _, z = views[-1]["poses"]["torso"][0]
    r, _, q = views[136]["poses"]["torso"][0]
    distance = x - views[0]["poses"]["torso"][0][0]
    late = x - r
    speed_error = math.hypot(late*120/1304-.2, (q-z)*120/1304)
    result = observed["signed"]
    assert math.isclose(speed_error,result["late_error"],abs_tol=1.e-15,rel_tol=0)
    expected = dict(cell=f"amplitude_{b}_1_{i}_{s}", host=host, body=b, index=i, start=s, verdict=status,
         unknown=grade["unknown"], full_m=distance,late_m=late,progress=distance>0 and late>0,
         full_error=observed["screen"]["raw_tracking"]["full"]["error_m_s"],late_error=result["late_error"])
    assert identity(expected) == identity(result)
    return expected


def at(directory, label, name, tick, outcomes, end):
    leaf = directory / ("motion-"+label)
    if name == "result":
        grade = outcomes[label]
        codes = {tag for tag,items in grade["delivery"]["failed"].items() for t,_ in items if t==tick}
        reasons = {tag for tag,time in grade["screen"]["failures"].items() if time[0]==tick}
        return [sorted(codes),sorted(reasons),grade["screen"]["disposition"] if tick == end else None]
    if name in ("observation","command"):
        with (leaf/"control.jsonl").open("rb") as lines:
            x = next(json.loads(r) for i,r in enumerate(lines) if tick == i)
        control = x["command"]
        if name == "command":
            return [control["resolution"]]+[x["reply"][k] for k in ("canonical","targets","words")]
        return [control["request"]["state"],control["stability"],control["kinematics"]]
    data = json.loads((leaf/("ask_%04d.json" % tick)).read_bytes())["snapshot"]
    def columns(key, keys):
        return [[item[k] for k in keys.split()] for item in data[key]]
    if name == "parameter":
        return columns("hinges","id enabled cap limits velocity")
    if name == "motion":
        return [columns("segments","id p q v w"),columns("hinges","id angle rate")]
    assert name == "contact"
    return [columns("segments","id ground count"), data["feedback"]]


def leaves(x,y,path=()):
    if type(x) is type(y) and isinstance(x,(dict,list)):
        if isinstance(x,dict) and sorted(x) != sorted(y):
            yield path, "keys", sorted(x), sorted(y)
        elif isinstance(x,list) and len(x) != len(y):
            yield path, "length", len(x), len(y)
        else:
            for k in sorted(x) if isinstance(x,dict) else range(len(x)):
                yield from leaves(x[k],y[k],path+(k,))
    elif identity(x) != identity(y):
        yield path, "value", x, y


def validate_pairs(directory, packets, outputs, traces, pairs):
    assert set(traces) == {k for k,x in packets.items() if x["host"]=="godot_jolt"}
    assert len(pairs)*2 == len(traces)
    assert [r["instrumented"] for r in pairs] == [k for k,x in packets.items() if "jolt_meter" in x]
    for entry in pairs:
        a,b = entry["stock"],entry["instrumented"]
        assert a == b.replace("godot_jolt_metered_","godot_jolt_",1)
        assert identity(dict(packets[a],cell_id=b,engine_sha256=ENGINE,jolt_meter="motor_v2")) == identity(packets[b])
        assert set(entry["first"]) == set(traces[a]) == set(traces[b]) == {
            "observation","command","contact","motion","parameter","result"}
        for name, event in entry["first"].items():
            first = next(((k,l,r) for k,(l,r) in enumerate(zip(traces[a][name],traces[b][name],strict=True))
                          if l != r),None)
            if first is None:
                assert event is None
                continue
            t,u,v = first
            x,y = [at(directory, key, name, t, outputs, packets[key]["decisions"]) for key in (a,b)]
            assert [hashlib.sha256(identity(q)).hexdigest() for q in [x,y]] == [u,v]
            loc,field,left,right = next(leaves(x,y))
            assert identity(event) == identity(dict(tick=t,stock=u,instrumented=v,
                detail=dict(path=list(loc),field=field,stock=left,instrumented=right)))


def certify(directory, packets, logs, audit, owner, route, traces, earlier, plan):
    decision = owner["result"]
    records = owner["observations"]
    assert set(records) == set(packets) == set(logs) == set(audit)
    validate_pairs(directory,packets,records,traces,decision["between_builds"])
    ids = set(plan["arms"])
    bodies = [2] if route else [2,4]
    expected = set()
    for b,s in product(bodies,(0,1)):
        key = lambda host,i:f"{host}_{b}_1_{i}_{s}"
        for left, right in combinations(HOSTS,2):
            expected.update((key(left,i),key(right,i),"hosts") for i in ids)
        for h in HOSTS:
            expected.add((key(h,2),key(h,0),"provider"))
            expected.add((key(h,0),key(h,1),"copy"))
            expected.update((key(h,0),key(h,i),"program") for i in ids if i>=3)
    prior = False
    for link in decision["comparisons"]:
        a,b,kind = link["left"], link["right"], link["comparison"]
        expected.remove((a,b,kind))
        first = dict.fromkeys(STATE+COMMAND)
        for k,(l,r) in enumerate(zip(logs[a],logs[b],strict=True)):
            assert l.keys()==r.keys()
            for tag in l:
                if first[tag] is None and l[tag] != r[tag]:
                    first[tag] = k
        assert first == link["first"]
        if kind=="provider":
            clock = first["applied"] if first["applied"] is not None else len(logs[a])
            prior |= any(first[tag] is not None and first[tag] <= clock for tag in STATE+("baseline",))
        if kind in ("program","copy"):
            prior |= 0 in [first[k] for k in STATE]
    assert not expected
    assert decision["observed_before_response"] is prior
    assert decision["all_delivered"] is all(x["delivery"] for x in audit.values())
    assert decision["route"] is route and decision["worlds"] == len(packets)
    assert decision["controls"] == sum(q["decisions"] for q in packets.values())
    if route:
        assert decision["carryover"] is None
    else:
        check_statement(decision["carryover"],[audit[k]["signed"] for k in packets],
                        [r["episodes"] for r in earlier["all_owners"][1:]],plan["survivors"])
    assert all(decision[k] is False for k in ("confirmed_gain","training_data_authority","automatic_adoption",
                                              "equivalence_authority","physical_acceptance_authority","release_authority"))
    return decision
