"""Read both measured branch inputs for the Rapier support comparison."""

from copy import deepcopy
import itertools
import json
import math
from pathlib import Path
import struct

from creature_command_packet import encode
from creature_feedback_session import check_consumption, check_speeds, read_request, reply_bytes, speed_envelope
from creature_frozen_input import DENIED, analysis, bytes_for, canonical, finite, require, sha
from creature_host_targets import deliver
from creature_batch import bridge

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PLAN = HERE / "creature_bearing_stride_design_v1.json"
SCOPE = dict(subsystem="discovery", engine_scope="rapier", authority_mode="archive_only",
             question_class="finite decision")
IMAGE = "d304076a8f3219bea45508ff5728b959c5b8c1bf3c072e36252c601a2fa274bd"
HOST = "rapier_parry"
LIMIT = 1e-8
CLOCKS = ("early", "warning")
GRID = tuple(range(108, 216))
CONTROLS = (187, None)


def design():
    spec = json.loads(PLAN.read_bytes())
    require(spec["ledger_scope"] == SCOPE and spec["schema_version"] == "locolemotion_creature_bearing_stride_design_v1"
            and spec["grid"] == dict(opening=7, period=[180, 200, 220, 240, 260, 280], stroke_mrad=[300,360,420,480,540,600],
                                     duty=[8, 9, 10], first_index=108, last_index=215, reference=187,
                                     substitute="lateral_wave", seed=1062259, early=1080, instances=8)
            and spec["world_build_count"] == spec["solver_steps"] == 0 and all(spec[k] is False for k in DENIED),
            "Stride screen scope")
    require(len(spec["modules"]) == 5 and len({item["path"] for item in spec["modules"]}) == 5,
            "Module roster")
    for item in [spec["component"], *spec["modules"], *spec["sources"].values()]:
        bytes_for(ROOT, item)
    return spec


def case(body, side, arm, rep):
    require(body in (2, 4) and side in (0, 1) and arm in ("v187", "r7", "return", "advance")
            and rep in (0, 1), "Bad signed role")
    return f"rapier_parry_{body}_1_7_{side}_{arm}_{rep}"


def word(value):
    return int.from_bytes(struct.pack(">f", value), "big")


def velocity(value):
    require(type(value) is int and 0 <= value < 2**32, "Motor word outside binary32")
    x = struct.unpack(">f", value.to_bytes(4, "big"))[0]
    require(math.isfinite(x), "Nonfinite target")
    return x


def read_panel(archive):
    s = design()["sources"]
    study = json.loads(bytes_for(ROOT, s["timing"]))
    prior = json.loads(bytes_for(ROOT, s["diagnostics"]))
    contract = json.loads(bytes_for(ROOT, study["design"]))
    require(study["source_commit"] == prior["source_commit"] and study["world_build_count"] == 40
            and study["invalid_worlds"] == study["withheld_worlds"] == 0 and study["all_claims_accounted"]
            and study["verified_decisions"] == 55680 and study["accounting_agreement"], "Incomplete timing result")
    pilot, main = study["jobs"]
    for j in (pilot, main):
        base = archive / j["owner"]
        require(base.parent == archive and base.resolve(strict=True) == base, "Untrusted owner")
        r = json.loads(bytes_for(base, j["receipt"]))
        x = analysis(archive, j["verification"])
        gate = json.loads(bytes_for(base, j["gate"]))
        claim = json.loads(bytes_for(base, j["claim"]))
        declaration = json.loads(bytes_for(base, j["declaration"]))
        require(x["source_commit"] == r["source_commit"] == study["source_commit"] == claim["source_commit"]
                and claim["gate_complete"] and claim["attempt_id"] == base.name and gate["zero_world_gate_passed"]
                and claim["gate_receipt_sha256"] == j["gate"]["sha256"]
                and claim["declaration_sha256"] == gate["declaration_sha256"] == r["declaration_sha256"]
                == declaration["declaration_sha256"] == study["protocol"]["sha256"]
                and declaration["plan"] == json.loads(bytes_for(ROOT, study["protocol"]))
                and x["complete"] and x["receipt"]["sha256"] == j["receipt"]["sha256"]
                and r["ok"] and r["physical_started"] and r["source_runtime_unchanged"] and not r["synthetic"]
                and r["route"] is (j is pilot) and r["result"] == x["decision"], "Incomplete owner proof")
        if j is pilot:
            require(x["success"] and x["delivery_review"] and x["worlds"] == 8 and x["controls"] == 9600
                    and x["partition"]["outputs"] == x["partition"]["serial"], "No delivered pilot")
    require(r["route_binding"] == x["prior"] == dict(source=pilot["owner"], owner_sha256=pilot["receipt"]["sha256"],
            verification=pilot["reader"], verification_sha256=pilot["verification"]["receipt"]["sha256"])
            and x["worlds"] == 32 and x["controls"] == 46080 and x["cleanup_jobs"] == 124 and not x["delivery_review"]
            and not x["success"] and base.name == "sdk2-timed-return-v1", "Lost timing miss or pilot")
    names = [case(*k) for k in itertools.product((2,4), (0,1), ("v187","r7","return","advance"), (0,1))]
    require(x["dispositions"] == dict.fromkeys(names,"observed") and set(r["packets"]) == set(names)
            and set(x["verified"]) == set(names), "Missing exposure")
    files = {v["path"]: v for v in r["artifacts"]}
    require(len(files) == len(r["artifacts"]) == x["inventory_files"], "Repeated timing artifact")
    source = contract["discovery_image"]
    folder = archive/source["archive_relative_path"]
    require(folder.resolve(strict=True) == folder and folder.parent == archive and
            sha(bytes_for(folder, source["library"])) == IMAGE == contract["controller_sha256"], "Controller drift")
    history = prior["studies"]["bearing-correction"]["attempts"]["2"]
    measured, check = [analysis(archive, history[k]) for k in ("read", "verify")]
    require(check["agreement"] and check["decision"] == measured["decision"] and check["decision"]["projection_leads"] == [],
            "Missing correction result")
    pairs = {pair["cells"][0]: pair for pair in x["decision"]["matched"]}
    require(set(pairs) == set(measured["decision"]["cases"]) == {k for k in names if "_v187_" in k}
            and len(x["decision"]["matched"]) == 8, "Unmatched inputs")
    return (base, files, r["packets"], study["source_commit"]), pairs, measured["decision"]["cases"], folder/source["library"]["path"]


def frames(source, name, ticks):
    base, files, hashes, rev = source
    label = "motion-" + name

    def get(path):
        return bytes_for(base, files[label+"/"+path])

    packet = json.loads(bytes_for(base, files[label+".json"]))
    require(packet["cell_id"] == name and packet["host"] == HOST and packet["source_commit"] == rev
            and packet["decisions"] == 1440 and packet["seed"] == 1062259 and packet["controller_sha256"] == IMAGE
            and packet["assignment"]["motor_effectiveness"] == [.75, .75, 1., 1.]*2
            and hashes[name] == files[label+".json"]["sha256"], "Crossed replay packet")
    data = get("control.jsonl").splitlines()
    require(len(data) == 1440, "Incomplete control history")
    known = {}
    for tick in ticks:
        require(type(tick) is int and 1080 <= tick < 1440, "Unregistered input clock")
        ask = get(f"ask_{tick:04d}.json")
        raw = get(f"reply_{tick:04d}.json")
        original = read_request(ask, packet, tick)
        check_consumption(original, sha(get(f"reply_{tick-1:04d}.json")))
        next_observation = read_request(get(f"ask_{tick+1:04d}.json"), packet, tick+1)
        check_consumption(next_observation, sha(raw))
        msg = json.loads(data[tick])
        cmd, ack = msg["command"], msg["reply"]
        require(encode(msg) == data[tick] and reply_bytes(packet, ack) == raw and ack["sha256"] == sha(ask)
                and ack["tick"] == tick and ack["cell_id"] == name and ack["engine"] == HOST
                and ack["words"] == [word(v) for v in finite(ack["targets"],8)]
                and ack["targets"] == msg["delivery"]["targets"], "Reply mismatch")
        require(cmd["request"]["state"]["semantic_step"] == tick and "stride_prior" in cmd
                and all(canonical(cmd[k]) == canonical(original[k]) for k in ("kinematics","stability"))
                and canonical(cmd["request"]["state"]) == canonical(original["state"]), "Unmatched controller input")
        state = {k: v for k, v in original.items() if k != "consumed_reply_sha256"}
        known[tick] = (packet, msg, sha(canonical(state)))
    return known


def inputs(source, name, pair, old):
    active, delayed, early = pair["cells"]
    require(name == active and delayed == active.replace("_v187_", "_return_")
            and early == active.replace("_v187_", "_advance_") and pair["advance"] == 1080
            and pair["identified"] and not pair["earlier_difference"] and pair["stride_delivered"]
            and pair["common"] > 1080, "Unidentified intervention")
    clocks = {"early": 1080, "warning": pair["common"]}
    original = frames(source,name,clocks.values())
    out = {}
    for k, alt in (("early",early),("warning",delayed)):
        tick = clocks[k]
        p, ref, stamp = original[tick]
        _, switch, other = frames(source,alt,[tick])[tick]
        previous = old[k]
        require(stamp == other == previous["baseline_bytes"] == previous["other_bytes"]
                and previous["arm"] == alt and previous["clock"] == tick and previous["matched"]
                and [v[1] for v in previous["words"]] == ref["reply"]["words"]
                and previous["changed"] == switch["reply"]["words"], "Lost measured pair")
        require(canonical(ref["command"]["stride_prior"]) == canonical(switch["command"]["stride_prior"])
                and canonical(ref["command"]["request"]["memory"]) == canonical(switch["command"]["request"]["memory"]),
                "Unmatched prior state")
        out[k] = dict(tick=tick, stamp=stamp, packet=p, ref=ref, switch=switch, old=previous)
    return out


def replay(ctrl, prior, entry, core):
    cmd = entry["ref"]["command"]
    ctrl.memory = deepcopy(cmd["request"]["memory"])
    ctrl.provider_memory = deepcopy(prior["provider"])
    ctrl.previous = deepcopy(prior["previous"])
    ctrl.composition_memory = bridge.CompositionMemory(**deepcopy(prior["composition"]))
    obs = dict(cell_id=ctrl.cell_id, descriptor_sha256=entry["packet"]["descriptor_sha256"],
               model_xml_sha256=ctrl.binding["model_xml_sha256"], state=cmd["request"]["state"],
               stability=cmd["stability"], kinematics=cmd["kinematics"])
    trial = ctrl.step(deepcopy(obs))
    path = deliver(core, trial["resolution_request"], HOST)
    return trial, path


def bounds(entry, path):
    """Each gait can put a different motor under a reduced speed limit on this same tick."""
    active = speed_envelope(entry["packet"], path, entry["tick"])
    check_speeds(entry["packet"], dict(targets=path["targets"], limits=active), entry["tick"])
    return active


def checked(entry, program, family, trial, path):
    ref = entry["ref"]["command"]
    expected = deepcopy(ref["request"])
    expected["command"]["gait_family_id"] = family
    require(encode(trial["request"]) == encode(expected) and encode(trial["resolution"]) == encode(path["resolution"]),
            "Changed request or delivery")
    if "stride_prior" in trial:
        require(canonical(trial.pop("stride_prior")) == canonical(ref["stride_prior"]), "Unrestored memory")
    envelope = bounds(entry, path)
    if program in CONTROLS:
        origin = entry["ref" if program == 187 else "switch"]
        copy = {k:v for k, v in origin["command"].items() if k != "stride_prior"}
        require(encode(copy) == encode(trial) and encode(origin["delivery"]) == encode(path)
                and envelope == origin["reply"]["limits"],
                "Changed measured control action")
    solution = trial["resolution"]
    require(solution["adaptation_applied"] and solution["provider_status"] == "applied"
            and not solution["deterministic_baseline_fallback_used"] and not solution["safe_no_actuation"]
            and not solution["physical_acceptance_authority"] and not solution["world_build_count"],
            "Unavailable adaptation")
    req = trial["resolution_request"]["provider_request"]
    limits = req["safety_envelope"]["ordered_actuator_limits"]
    targets = finite(path["targets"], 8)
    commands = solution["ordered_commands"]
    ids = entry["ref"]["reply"]["limits"]["ids"]
    for i, (value, row, limit, motor) in enumerate(zip(targets, commands, limits, ids, strict=True)):
        require(row["actuator_id"] == limit["actuator_id"] == motor and row["valid_through_step"] == entry["tick"]
                and limit["maximum_absolute_correction_rad_s"] == .25 and limit["maximum_slew_per_step_rad_s"] == .02,
                "Motor identity or limits")
        cap = row["maximum_target_speed_rad_s"]
        proposed = row["proposed_correction_rad_s"]
        old = limit["previous_applied_correction_rad_s"]
        small = min(.25, max(-.25, proposed))
        applied = min(.25, max(-.25, min(old+.02, max(old-.02, small))))
        raw = row["baseline_canonical_target_velocity_rad_s"] + applied
        require(applied == row["applied_correction_rad_s"] and 0 < cap <= 3.5
                and value == row["final_canonical_target_velocity_rad_s"] == max(-cap, min(cap, raw))
                and cap == envelope["mapped"][i] == envelope["resolved"][i] and abs(velocity(word(value))) <= cap
                and (small != proposed) is row["absolute_correction_clamped"] and (small != applied) is row["slew_clamped"]
                and (value != raw) is row["final_speed_clamped"], "Target envelope drift")
    return dict(index=program, family=family, targets=targets, words=[word(v) for v in targets], limits=envelope,
                command_sha256=sha(encode(trial)), delivery_sha256=sha(encode(path)))


def bearing(state, kinematics, coefficient):
    obs = state["ordered_contact_observations"]
    groups = {x["contact_site_id"]:x["bears_support"] for x in obs}
    require(len(groups) == len(obs) == 4 and all(type(x["bears_support"]) is bool
            and x["bears_support"] is x["presence"] and x["normal_load_n"] is None for x in obs),
            "Unexpected Rapier support")
    sites = [k["contact_site_id"] for k in kinematics]
    require(len(sites) == 8 and all(sites.count(k) == 2 for k in groups), "Support linkage")
    pose = state["base_pose_world"]

    def vec(x, axes="xyz"):
        return finite([x[k] for k in axes] if type(x) is dict else x, len(axes))

    center = vec(pose["position_m"])
    q = vec(pose["orientation_xyzw"], "xyzw")
    require(abs(math.hypot(*q)-1) < 1e-5, "Orientation")
    terms = []
    for site, k in zip(sites, kinematics, strict=True):
        axis = vec(k["joint_axis_world_unit"])
        require(abs(math.hypot(*axis)-1) < 1e-5, "Hinge direction")
        raw = coefficient(q, center, axis, vec(k["endpoint_world_m"]), vec(k["joint_anchor_world_m"]))
        terms.append([x if groups[site] and abs(x) >= 1e-12 else 0. for x in finite(raw,2)])
    return [k for k in groups if groups[k]], terms
