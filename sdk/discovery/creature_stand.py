"""Map the end of a recovery on exposed bodies using fresh, partial-tilt starts."""
import hashlib
import json
from pathlib import Path

import numpy as np

from creature_batch import require
import creature_righting as righting
from showcase_model import S169,generated

HERE = Path(__file__).resolve().parent
ROUTE = "creature_stand_route_v2.json"
MAIN = "creature_stand_v2.json"
GATES = [("stand-map","test_creature_stand",10)]
PRIOR = "creature_selector_confirmation_native_result_v1.json"
START = [.04,-.08]*4
RULE = dict(start_joint_positions_rad=START, initial_angular_speed_rad_s=0., initial_clearance_m=.005,
    signed_pair_per_body_tilt=True, minimum_terminal_supported_steps=300, maximum_joint_crossings=0,
    qualification_requires_distinct_confirmation=True, inversion_recovery_authority=False)


def dependencies():
    return [HERE/v for v in ("creature_stand.py","test_creature_stand.py",ROUTE,MAIN,PRIOR,
                             "creature_righting_route_v1.json","creature_selector_confirmation_v1.json")]


def population(route):
    src = json.loads((HERE/"creature_selector_confirmation_v1.json").read_bytes())
    corner, = [v for v in src["righting_spec"]["descriptors"] if v["morphology_id"] == "contact_envelope_corner_000"]
    brake = src["righting_spec"]["profiles"][0]
    active = dict(brake,id="neutral_position_gain_6",mode="rock",half_period_steps=24)
    rolls = [0.,.5] if route else [.18,-.18,.5,-.5]
    return dict(schema_version=righting.SCHEMA, descriptors=[S169] if route else [generated(6119),corner,generated(14172)],
                profiles=[brake,active],conditions=[dict(id="nominal",motor_effectiveness=[1.]*8)],
                starts=[dict(id="tilt_"+str(i),roll_rad=v) for i,v in enumerate(rolls)])


def validate(c):
    route = c["mode"] == "route_ghost"
    prior = HERE/PRIOR
    require(c["campaign_id"]+".json" == (ROUTE if route else MAIN) and c["seed"] == 1061165
            and c["outer_steps"] == (12 if route else 240) and c["stand_rule"] == RULE
            and c["readback"]["reference_check"] is route and c["maximum_worlds_per_batch"] == 4
            and c["righting_spec"] == population(route) and c["righting_selection"] == righting.SELECTION
            and c["predecessor"] == dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(prior.read_bytes()).hexdigest())
            and not any(k in c for k in ("response_search","trajectory_screen","compact_capture","selection")),
            "Stand map identity or exposure")


def initial_arrays(creatures,c):
    # The mild bend exercises neutral feedback even when a symmetric upright
    # body would otherwise stay at zero targets. This runs at setup only.
    require(c["stand_rule"] == RULE, "Stand map start drift")
    q,v = righting.initial_arrays(creatures,c["initial_roll_angles_rad"])
    for i,(creature,angle) in enumerate(zip(creatures,c["initial_roll_angles_rad"],strict=True)):
        q[i,2] = .005-righting.ground_clearance(creature,angle,START)
        q[i,7:] = START
    return q,v


def coverage(folder,c,audit):
    require(c["mode"] == "route_ghost" and audit["ok"] is True and not audit["synthetic"]
            and audit["gpu_worlds"] == 4 and audit["controller_rows_replayed"] == 48
            and audit["native_rows_verified"] == 240 and audit["readback"]["reference_observations_checked"] == 48
            and audit["reader_world_build_count"] == 0 and len(audit["metrics"]) == 4
            and all(m["joint_limit_violation_steps"] == 0 for m in audit["metrics"]), "Stand route replay")
    require([g["cell_indices"] for g in audit["batches"]] == [[0,1,2,3]],"Stand route layout")
    directory = folder/"native"/audit["batches"][0]["batch_id"]
    seen, active, contact = [0]*4, set(), set()
    with (directory/"controller.jsonl").open("rb") as stream:
        for line in stream:
            r = json.loads(line)
            i = r["cell"]
            require(r["outer_step"] == seen[i] and r["binding"]["cell_id"] == c["cells"][i]["cell_id"],
                    "Stand route cell or count")
            if not seen[i]:
                require(np.array_equal(np.asarray(r["native_observation"]["qpos"][7:],np.float32),
                                       np.asarray(START,np.float32)), "Stand route initial bend")
            seen[i] += 1
            if any(r["native_targets"]):
                active.add(i)
    with (directory/"trace.jsonl").open("rb") as stream:
        for line in stream:
            r = json.loads(line)
            if any(0 in x["geom"] for x in r["contacts"]):
                contact.add(r["cell"])
    require(active == {1,3} and contact == set(range(4)) and seen == [12]*4,
            "Stand route needs feedback, braking and ground contacts")
    return dict(complete=True,worlds=4,nonzero_command_cells=sorted(active),ground_contact_cells=sorted(contact),
                recovery_benefit_established=False,physical_acceptance_authority=False)


def grade(episodes):
    table = {}
    for row in episodes:
        b,s,p = row["body_index"],row["start_index"],row["candidate_index"]
        require((b,s,p) not in table and row["condition_index"] == 0, "Stand map duplicate or impairment")
        m = row["metrics"]
        passed = m["joint_limit_violation_steps"] == 0 and m["terminal_upright_dwell_steps"] >= 300
        require(row["eligible"] is passed, "Stand map grade drift")
        table[b,s,p] = passed
    require(set(table) == {(b,s,p) for b in range(3) for s in range(4) for p in range(2)},
            "Stand map incomplete")
    result = []
    for b in range(3):
        for start in (0,2):
            both = [all(table[b,s,p] for s in (start,start+1)) for p in (0,1)]
            result.append(dict(body=b,tilt_rad=(.18 if start == 0 else .5),brake=both[0],neutral=both[1],
                               label=["neither","neutral_only","brake_only","both"][2*both[0]+both[1]]))
    return result
