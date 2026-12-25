"""Coordinated free-limb strokes during a prepared impact on ordinary models."""

from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path

import numpy as np

from creature_batch import compile_creature, identifier, require
from creature_contact_reactions import POLICY
import creature_cpu_impact as impact
from creature_cpu_trials import IMPACT
import creature_prepared_turn as previous
from creature_righting import RightingBatch, RightingController, profile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = HERE / "creature_tuck_motion_design_v1.json"
PLAN_SHA = "e3a2f32a671f49ef171cc9fd22d7d08a635e304b1d77a81d5e724686299cad4f"
STUDY = "tuck_motion_v1"
CASES = ((19, 0, 0), (19, 1, 0), (1, 0, 3), (1, 1, 3))
ROLES = ("route", "front_near", "front_side", "rear_near", "rear_side")
ROUTE = "creature_tuck_motion_route_v1.json"
BRAKES = (*range(0, 232, 21), 255)
SEED = 1062512
GATES = [*previous.GATES, ("cpu-impact", "test_creature_cpu_impact", 36),
         ("tuck-motion", "test_creature_tuck_motion", 56),
         ("tuck-outcomes", "test_creature_tuck_outcomes", 32)]


def same(left, right):
    def render(value):
        return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return render(left) == render(right)


def design():
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA, "Tuck motion design changed")
    spec = json.loads(raw)
    for item in spec["antecedents"]:
        data = (ROOT / item["path"]).read_bytes()
        require(len(data) == item["byte_length"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "Changed prepared impact source")
    require(spec["cases"] == list(map(list, CASES)) and spec["seed"] == SEED
            and spec["sequence"] == list(ROLES) and spec["main_brake_slots"] == list(BRAKES)
            and spec["pilot_codes"] == [0, 121, 242], "Tuck motion schedule")
    return spec


def file(role):
    require(role in ROLES, "Unknown prepared pose")
    return f"creature_tuck_motion_{role}_v1.json"


def dependencies():
    # Every linked role binds all five original declaration files.
    antecedents = design()["antecedents"]
    cpu = json.loads((HERE / "creature_cpu_impact_v1.json").read_bytes())
    paths = [*previous.dependencies(), PLAN, *(HERE / file(r) for r in ROLES),
             *(ROOT / d["path"] for d in antecedents), HERE / "creature_cpu_impact_v1.json",
             *(HERE / name for name in ("creature_tuck_motion.py", "creature_tuck_outcomes.py",
                                         "check_creature_tuck_motion.py", "test_creature_tuck_motion.py",
                                         "test_creature_tuck_outcomes.py"))]
    paths.extend(ROOT / r["path"] for r in cpu["source_pins"]
                 if r["path"].endswith((".py", ".json")) and r["path"].startswith("sdk/discovery/"))
    return list(dict.fromkeys(paths))


def program(code, limb):
    require(type(limb) is int and limb in (0, 3), "Undeclared prepared limb")
    if code is None:
        return deepcopy(brake())
    require(type(code) is int and 0 <= code < 243, "Unknown reaction code")
    a, b, c, bend, cycle = [(code // scale) % 3 for scale in (81, 27, 9, 3, 1)]
    free = {limb ^ 2: a-1, limb ^ 1: b-1, limb ^ 3: c-1}
    first, second = [], []
    for i in range(4):
        end = 1 if i < 2 else -1
        if i == limb:
            first.extend([-.90*end, 0.])
            second.extend([-.55*end, 0.])
        else:
            hip = -.90*end*free[i] if free[i] else 0.
            flex = bend == 2 or (bend == 1 and i%2 != limb%2)
            first.extend([hip, .9 if flex else 0.])
            second.extend([-hip if hip else 0., 0.])
    return profile(dict(id=f"stroke_{limb}_{code:03d}", mode="rock", pose_a=first, pose_b=second,
                        half_period_steps=(18, 24, 120)[cycle], position_gain_s_inv=12.,
                        maximum_speed_rad_s=3.5, maximum_slew_rad_s_per_step=.2))


@lru_cache(maxsize=1)
def brake():
    return profile(IMPACT.design()["brake"])


@lru_cache(maxsize=1)
def prepared():
    roles = IMPACT.schedule(False)
    return tuple(next(r for r in roles if (r["body"], r["tilt"], r["limb"]) == case
                      and r["arm"] == "tuck" and not r["repeat"]) for case in CASES)


def assignments(role):
    file(role)
    if role == "route":
        return [(pose, slot, code) for pose in range(4)
                for slot, code in enumerate((None, 0, 121, 242))]
    pose = ROLES.index(role)-1
    codes = iter((53*i + SEED + 41*pose) % 243 for i in range(243))
    return [(pose, slot, None if slot in BRAKES else next(codes)) for slot in range(256)]


def declaration_for(role, pose, slot, code):
    reset = prepared()[pose]
    return dict(cell_id=f"tuck_{role}_{pose}_{slot:03d}", role=role, pose=pose, slot=slot, code=code,
                descriptor=deepcopy(reset["declaration"]["descriptor"]), motor_effectiveness=[1]*8,
                profile=program(code, reset["limb"]))


def checked(cell):
    role, pose, slot = cell["role"], cell["pose"], cell["slot"]
    require(role in ROLES and type(pose) is int and 0 <= pose < 4 and type(slot) is int
            and 0 <= slot < (4 if role == "route" else 256), "Prepared cell coordinates")
    item = assignments(role)[4*pose + slot if role == "route" else slot]
    require(same(cell, declaration_for(role, *item)), "Prepared cell changed")
    return prepared()[pose]


def expand(c):
    require("cells" not in c and "initial_lateral_velocities_m_s" not in c
            and c["study"] == STUDY, "Duplicate impact assignment")
    role = c["tuck_role"]
    c["cells"] = [declaration_for(role, *row) for row in assignments(role)]
    c["initial_lateral_velocities_m_s"] = [0.] * len(c["cells"])


def declaration(role):
    ghost = role == "route"
    plan = design()
    base = json.loads((HERE / previous.ROUTE).read_bytes())
    for key in ("righting_spec", "righting_selection", "loaded_reactions", "loaded_role", "post_worker"):
        del base[key]
    base["safety_controls"].extend(dict(name=k, module=m, count=n) for k, m, n in GATES[-3:])
    files = ("run_creature_native", "creature_native", "creature_comparison", "creature_righting",
             "creature_cpu_impact", "creature_contact_reactions", "creature_tuck_motion",
             "creature_tuck_outcomes", "check_creature_tuck_motion")
    mode = "route_ghost" if ghost else "development_discovery"
    base.update(campaign_id=Path(file(role)).stem, mode=mode, study=STUDY, tuck_role=role,
                ledger_scope=dict(plan["ledger_scope"], authority_mode="development_route_ghost" if ghost else mode),
                purpose=plan["question"] + " Group " + role, seed=SEED, outer_steps=48, decision=plan,
                predecessor=plan["antecedents"][0], tuck_reactions=deepcopy(POLICY),
                readback=dict(mode="shared_snapshot", reference_check=ghost),
                production_entrypoints=["sdk/discovery/"+name+".py" for name in files],
                minimum_free_storage_bytes=64*2**30, maximum_worker_wall_seconds=3600,
                maximum_reader_wall_seconds=3600,
                coverage=["nominal bodies 19 and 1", "two signed ends", "two rolls",
                          "brake and three stroke clocks", "replayed native velocities and reaction loads"],
                covered_code_path_risks=["unchanged brake", "selected hip tuck", "reversal and no reversal",
                                         "every solve joint guard", "force direction", "ordered full streams"],
                not_covered=["push entry", "standing", "unseen families", "engine transfer", "learning"]
                            + (["full search", "ranking"] if ghost else []))
    return base


def validates_capture(c):
    role = c["tuck_role"]
    require(c["study"] == STUDY and c["campaign_id"] + ".json" == file(role)
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["capture_mode"] == "full" and c["maximum_worlds_per_batch"] == 4
            and c["batch_partition"] in ("single", "body_shape") and c["outer_steps"] == 48
            and same(c["tuck_reactions"], POLICY) and c["seed"] == SEED
            and not any(k in c for k in ("compact_capture", "post_worker", "righting_spec", "loaded_role",
                                         "loaded_reactions", "admission", "capture_reference")),
            "Unbound prepared reaction capture")
    return True


def validate(c):
    require(validates_capture(c) and same(c, declaration(c["tuck_role"])),
            "Changed prepared movement declaration")


def initial_arrays(creatures, c, check_cell=checked):
    positions, velocities = [], []
    for creature, cell in zip(creatures, c["cells"], strict=True):
        q, v = impact.reset(creature, check_cell(cell))
        positions.append(q)
        velocities.append(v)
    return np.asarray(positions, np.float32), np.asarray(velocities, np.float32)


class Cell(RightingController):
    """Keep the ordinary model and reuse the existing guarded position controller."""

    expected_seed = SEED
    check_cell = staticmethod(checked)

    def __init__(self, core, declaration, seed):
        require(type(seed) is int and seed == self.expected_seed, "Prepared stroke seed")
        case = self.check_cell(declaration)
        self.cell_id = declaration["cell_id"]
        self.candidate = profile(declaration["profile"])
        self.creature = compile_creature(core, declaration["descriptor"], declaration["motor_effectiveness"])
        self.spec = self.creature["compiled"]["morphology"]["morphology_spec"]
        require(identifier(self.cell_id) and self.creature["binding"] == case["binding"]
                and "recovery_compilation" not in self.creature
                and [a["joint_id"] for a in self.spec["actuators"]] == self.creature["spec"]["ordered_joints"],
                "Prepared stroke nominal model")
        self.previous, self.step_index, self.closed = [0.]*8, 0, False


class Batch(RightingBatch):
    Controller = Cell


def coverage(folder, c, audit):
    from creature_tuck_outcomes import inspect_role
    require(c["mode"] == "route_ghost" and c["tuck_role"] == "route", "Prepared motion route only")
    return inspect_role(Path(folder), c, audit)["coverage"]


REVIEW = "from check_creature_tuck_motion import retained_review\nretained_review()"


REVIEW_GLOB = "sdk2-tuck-review-route-v1-verification-*"


def prior_roles(role, attempts, source, bindings, *, roles=ROLES, study=STUDY):
    """Once a role starts, a technical failure or missing receipt consumes the sequence."""
    require(role in roles, "Prepared approval role")
    needed = roles[:roles.index(role)]
    require(set(attempts) == set(needed), "Already used role or missing earlier prepared movement")
    for earlier in needed:
        owner, sha, r = attempts[earlier]
        require(len(sha) == 64 and r["source_commit"] == source and r["source_status"] == []
                and r["ok"] is True and r["synthetic"] is False and r["physical_started"] is True
                and r["source_runtime_unchanged"] is True and r["zero_world_gate_passed"] is True
                and r["audit"]["ok"] is True and r["bindings"] == bindings
                and r["contract"]["tuck_role"] == earlier and r["contract"]["study"] == study,
                "Earlier prepared role failed or mixed publications")
        if earlier != "route":
            proof = r["comparison_route_prerequisite"]
            require((proof["archive_relative_path"], proof["receipt_sha256"]) == attempts["route"][:2],
                    "Different prepared pilot")
    return {key: dict(owner=attempts[key][0], sha256=attempts[key][1]) for key in needed}


def admit(evidence, folder, c, receipt):
    # Called with the native operation mutex held, before any world can be claimed.
    from run_contact_sequence_native_v2 import validate_cleanup
    from creature_comparison import lane
    family = lane(c)
    source, role = receipt["source_commit"], c["tuck_role"]
    seen = {}
    for key in family.ROLES:
        for entry in evidence.glob("sdk2-"+Path(family.file(key)).stem.replace("_", "-")+"-*"):
            if entry == folder:
                continue
            require(entry.resolve(strict=True) == entry and entry.parent == evidence, "Prepared archive alias")
            data = (entry/"receipt.json").read_bytes()
            r = json.loads(data)
            if r["synthetic"] is True:
                require(not (entry/"consumed.json").exists() and r["physical_started"] is False
                        and not r["physical_launch_requested"], "Synthetic prepared claim")
                continue
            require(key not in seen, "Multiple prepared owners")
            seen[key] = (entry.name, hashlib.sha256(data).hexdigest(), r)
    previous_roles = prior_roles(role, seen, source, receipt["bindings"], roles=family.ROLES, study=family.STUDY)
    if role != "route":
        pilot = receipt["comparison_route_prerequisite"]
        require((pilot["archive_relative_path"], pilot["receipt_sha256"]) == seen["route"][:2],
                "Unbound prepared pilot prerequisite")
        valid = []
        for d in evidence.glob(family.REVIEW_GLOB):
            require(d.resolve(strict=True) == d and d.parent == evidence, "Prepared review alias")
            check = json.loads((d/"receipt.json").read_bytes())
            if not check["ok"] or check["source_commit"] != source:
                continue
            require(check["source_and_input_receipts_unchanged"] and check["exit_code"] == 0
                    and check["world_build_count"] == check["solver_steps"] == 0
                    and check["input_receipts"] == {seen["route"][0]: seen["route"][1]},
                    "Prepared pilot read identity")
            files = {}
            for part in ("invocation", "stdout", "stderr", "cleanup", "leaf"):
                ref = check[part]
                path = d/ref["path"]
                require(path.resolve(strict=True).is_relative_to(d), "Prepared review path")
                files[part] = path.read_bytes()
                require(len(files[part]) == ref["byte_length"] and hashlib.sha256(files[part]).hexdigest() == ref["sha256"],
                        "Changed prepared review file")
            validate_cleanup(json.loads(files["cleanup"]))
            inv = json.loads(files["invocation"])
            result = json.loads(files["stdout"])
            require(inv["program"] == family.REVIEW and inv["source_commit"] == result["source_commit"] == source
                    and inv["input_receipts"] == check["input_receipts"] and result["ok"]
                    and result["independent_agreement"] and result["decision"] is None
                    and result["owners"]["route"]["receipt_sha256"] == seen["route"][1]
                    and result["owners"]["route"]["coverage"] == seen["route"][2]["comparison_route_coverage"],
                    "Unverified prepared pilot read")
            valid.append(dict(archive_relative_path=d.name, sha256=hashlib.sha256((d/"receipt.json").read_bytes()).hexdigest()))
        require(len(valid) == 1, "Require one independent pilot reconstruction")
        previous_roles["independent_pilot"] = valid[0]
    return previous_roles
