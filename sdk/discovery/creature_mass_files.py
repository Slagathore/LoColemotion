"""Same full-capture mass contrast with two starts per stream.

The original eight assignments remain a separately identified development
cohort. The fresh cohort uses other development families, without pooling.
"""
import hashlib
import json
from pathlib import Path

from creature_batch import require
import creature_challenge as groups
import creature_mass as pilot
from creature_mass import ControlledBatch, ControlledCell, validate_compiled

HERE = Path(__file__).resolve().parent
ROLES = ("route","declared","fresh")
ROUTE = "creature_mass_route_v3.json"
PRIOR = "creature_mass_native_result_v2.json"
SALT = b"m1-mass-paired-files-v3"
RULE = dict(roles=list(ROLES),maximum_worlds_per_batch=2,maximum_trace_bytes_per_stream=268435456,
            full_intervals=1440,declared_cohort_inference="exposed_development_only",
            primary="fresh",pooling=False,prior_native_rows_reused=False,
            fresh_development_salt=SALT.decode(),separate_decisions=True)
GATES = [*pilot.GATES,("mass-files","test_creature_mass_files",10)]


def file(role):
    require(role in ROLES,"Mass file role")
    return "creature_mass_"+role+"_v3.json"


def dependencies():
    return [HERE/f for f in ("creature_mass_files.py","test_creature_mass_files.py",PRIOR,
                             *[file(k) for k in ROLES])] + pilot.dependencies()


def family_ids(cells,banned):
    keys = [groups.admit(q["descriptor"],"development",banned) for q in cells]
    require(len(keys)==64 and len(set(keys))==8
            and all(keys[i]==keys[i//8*8] for i in range(64)), "Mass split layout")
    return set(keys)


def fresh_geometries(banned,prior):
    # Carry forward the eight strata in the pilot. Use a disjoint ordering.
    choices={}
    for key in groups.eligible_keys("development",set(banned)|set(prior)):
        octant = tuple(v>="5" for v in key[:3])
        item = (groups.digest(SALT+b"/rank/"+key.encode()),key)
        if octant not in choices or item<choices[octant]:
            choices[octant]=item
    require(len(choices)==8,"Mass development capacity")
    return [groups.make_geometry(choices[k][1],SALT) for k in sorted(choices)]


def population(role):
    file(role)
    cells,speeds = pilot.population(role=="route")
    if role=="route":
        return cells,speeds
    banned=groups.verify_reservation()
    prior=family_ids(cells,banned)
    original=json.loads((HERE/pilot.MAIN).read_bytes())
    require(cells==original["cells"] and speeds==original["initial_lateral_velocities_m_s"],
            "Changed declared cohort")
    if role=="fresh":
        geo=fresh_geometries(banned,prior)
        for i,row in enumerate(cells):
            row["descriptor"]=dict(row["descriptor"],**geo[i//8],morphology_id=f"mass_fresh_{i//8:02d}")
        require(not prior.intersection(family_ids(cells,banned)),"Mass family reuse")
    return cells,speeds


def validate(c):
    role=c["mass_role"]
    route=role=="route"
    prev=HERE/PRIOR
    old=json.loads(prev.read_bytes())
    require(old["status"]=="invalid_controller_capture_limit" and not old["scientific_result_available"]
            and old["incomplete_owner"]["overrun"]["limit_bytes"]==RULE["maximum_trace_bytes_per_stream"]
            and old["incomplete_owner"]["overrun"]["two_world_max_sampled_line_projection"]<RULE["maximum_trace_bytes_per_stream"],
            "Mass capture precursor")
    require(c["study"]=="mass_files_v1" and c["campaign_id"]+".json"==file(role)
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["seed"]==1061191 and c["capture_mode"]=="full" and c["mass_files"]==RULE
            and c["mass_rule"]==pilot.RULE and c["selection"]==json.loads((HERE/pilot.MAIN).read_bytes())["selection"]
            and c["maximum_worlds_per_batch"]==2 and c["maximum_trace_bytes_per_stream"]==268435456
            and c["outer_steps"]==(2 if route else 1440) and c["readback"]["reference_check"] is route
            and c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(prev.read_bytes()).hexdigest())
            and (c["cells"],c["initial_lateral_velocities_m_s"])==population(role)
            and not any(k in c for k in ("response_search","righting_spec","compact_capture","confirmation_spec","population_spec")),
            "Mass file layout, inputs or clock")


def coverage(folder,c,a):
    require(c["mode"]=="route_ghost" and a["ok"] and not a["synthetic"] and a["gpu_worlds"]==8
            and a["controller_rows_replayed"]==16 and a["native_rows_verified"]==80
            and a["readback"]["reference_observations_checked"]==16 and a["reader_world_build_count"]==0
            and [g["cell_indices"] for g in a["batches"]]==[[i,i+1] for i in (0,2,4,6)],
            "Mass file route replay")
    creatures=[]
    for g in a["batches"]:
        p=folder/"native"/g["batch_id"]
        for i in range(2):
            creatures.append(json.loads((p/f"cell_{i}"/"creature.json").read_bytes()))
        require(all(0<(p/(k+".jsonl")).stat().st_size<=268435456
                    for k in ("controller","readback","trace","timing")), "Mass file stream")
    validate_compiled(creatures,c)
    require(all(m["safe_no_actuation_steps"]==0 for m in a["metrics"]), "Mass route actuation absent")
    return dict(complete=True,worlds=8,distinct_shapes=2,compiled_inertia_checked=True,batches=4,
                original_observations=16,physical_acceptance_authority=False)
