"""Paired M1 mass distribution under fixed actuator limits, development only."""
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from creature_batch import CreatureBatch, CreatureController, require
import creature_challenge as challenge

HERE = Path(__file__).resolve().parent
ROUTE = "creature_mass_route_v1.json"
MAIN = "creature_mass_v1.json"
PRIOR = "creature_confirmation_native_result_v1.json"
GATES = [("mass","test_creature_mass",12)]
SCALES = [.95,1.05]
# Use the smaller feasible cap of both compiler outputs, rounded down one
# binary64 step before applying each condition. No actuator can be uprated.
CAPS = [math.nextafter(x,0.) for x in (6.27,5.13)]*4
RULE = dict(front_scales=SCALES,unimpaired_caps_nm=CAPS,starts_m_s=[-.004,.004],
            weak_indices=[0,1,4,5],effectiveness=.75, candidate="joint_population_27",
            target_velocity_m_s=[.2,0.],steady_window_s=[2.,12.],
            minimum_weak_improvements=4,maximum_weak_losses=0,required_nominal_passes=16,
            minimum_eligible_per_pair=2,replication_required=True,causal_mass_only_claim=False)


def dependencies():
    return [HERE/f for f in ("creature_mass.py","test_creature_mass.py",ROUTE,MAIN,PRIOR,
                             "creature_breadth_v1.json","creature_confirmation_v1.json",
                             "creature_challenge.py","test_creature_challenge.py",
                             "creature_challenge_protocol_v1.json","creature_challenge_exposures_v1.json",
                             "creature_challenge_reservation_v1.json")]


def pairs(base):
    return [dict(base,front_limb_mass_scale=s) for s in SCALES]


def population(route):
    from showcase_model import S169
    banned = challenge.verify_reservation()
    fixture = {k:S169[k] for k in challenge.AXES}
    geometries = [fixture] if route else challenge.mass_pilot_families(banned)
    reference = json.loads((HERE/"creature_breadth_v1.json").read_bytes())["population_spec"]
    profile, = [p for p in reference["profiles"] if p["id"] == RULE["candidate"]]
    cells, speeds, ids = [],[],[]
    for b,geometry in enumerate(geometries):
        base = dict(geometry,schema_version=S169["schema_version"],morphology_id=f"mass_{b:02d}")
        for s,body in enumerate(pairs(base)):
            if not route:
                key = challenge.admit(body,"development",banned)
                ids.append(key)
            elif body["morphology_id"] == S169["morphology_id"]:
                raise ValueError("Development route must label its modified S169 geometry")
            for q,condition in enumerate(reference["conditions"]):
                for t,v in enumerate(RULE["starts_m_s"]):
                    cells.append(dict(cell_id=f"mass_{b}_{s}_{q}_{t}",descriptor=body,profile=profile,
                                      motor_effectiveness=condition["motor_effectiveness"]))
                    speeds.append(v)
    if not route:
        require(len(ids)==16 and len(set(ids))==8 and ids[0::2]==ids[1::2],"Mass paired family crossing")
    return cells,speeds


def validate(c):
    route = c["mode"] == "route_ghost"
    prior = HERE/PRIOR
    require(c["campaign_id"]+".json" == (ROUTE if route else MAIN) and c["seed"] == 1061171
            and c["selection"] == json.loads((HERE/"creature_breadth_v1.json").read_bytes())["selection"]
            and c["outer_steps"] == (2 if route else 1440) and c["mass_rule"] == RULE
            and c["readback"]["reference_check"] is route and c["maximum_worlds_per_batch"] == 4
            and len(c["cells"]) == (8 if route else 64)
            and (c["cells"],c["initial_lateral_velocities_m_s"]) == population(route)
            and c["predecessor"] == dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(prior.read_bytes()).hexdigest())
            and not any(k in c for k in ("response_search","righting_spec","compact_capture","confirmation_spec","population_spec")),
            "Mass pilot inputs, exposure or clock")


def restrict(creature,core):
    spec = creature["spec"]
    tree = ET.fromstring(creature["model_xml"])
    motors = tree.findall("actuator/velocity")
    require(len(motors)==8 and creature["descriptor"]["front_limb_mass_scale"] in SCALES, "Mass topology or scale")
    spec["common_force_caps_nm"] = CAPS.copy()
    for i,(m,cap,factor,original) in enumerate(zip(motors,CAPS,spec["effectiveness_factors"],
                                               spec["nominal_force_ranges"],strict=True)):
        require(original[0] <= -cap and original[1] >= cap and m.attrib["name"] == spec["ordered_actuators"][i]
                and math.isclose(spec["velocity_gains"][i],10.*factor,abs_tol=1e-14,rel_tol=0.),
                "Mass intervention increases force, crosses motors or changes gain")
        bounds = [-cap*factor,cap*factor]
        spec["force_ranges"][i] = bounds
        m.set("forcerange"," ".join(format(x,".17g") for x in bounds))
    creature["model_xml"] = ET.tostring(tree,encoding="unicode")+"\n"
    creature["binding"].update(model_xml_sha256=hashlib.sha256(creature["model_xml"].encode()).hexdigest(),
                               inputs_sha256=core.canonicalize_json(spec)["sha256"])
    return creature


class ControlledCell(CreatureController):
    def __init__(self,core,declaration,*,seed,phase_mode="clocked"):
        super().__init__(core,declaration,seed=seed,phase_mode=phase_mode)
        try:
            restrict(self.creature,core)
        except BaseException:
            self.close()
            raise


class ControlledBatch(CreatureBatch):
    Controller = ControlledCell


def contrast(rows):
    groups = {}
    for r in rows:
        key = tuple(r["key"])
        require(key not in groups and type(r["eligible"]) is bool, "Mass duplicate or invalid result")
        groups[key] = r["eligible"]
    require(set(groups)=={(b,m,q,s) for b in range(8) for m in range(2) for q in range(2) for s in range(2)},
            "Mass incomplete geometry")
    cells = []
    for b in range(8):
        four = [int(all(groups[b,m,q,s] for s in (0,1))) for q in (0,1) for m in (0,1)]
        nominal,weak = four[1]-four[0],four[3]-four[2]
        cells.append(dict(body=b,nominal=four[:2],weak=four[2:],weak_change=weak,nominal_change=nominal,
                          interaction=weak-nominal))
    counts = {k:sum(c["weak_change"] == v for c in cells) for k,v in (("wins",1),("ties",0),("losses",-1))}
    nom = sum(sum(c["nominal"]) for c in cells)
    passes = counts["wins"]>=4 and counts["losses"]==0 and nom==16
    return dict(cells=cells,**counts,nominal_both_start_passes=nom,priority=passes,
                broader_load_test=any(c["nominal_change"] for c in cells),replication_required=True)


def validate_compiled(creatures,c):
    require(len(creatures)==len(c["cells"]) and len(creatures)%8==0, "Mass compile denominator")
    for start in range(0,len(creatures),8):
        group = creatures[start:start+8]
        geometry = tuple(group[0]["descriptor"][k] for k in challenge.AXES)
        for i,v in enumerate(group):
            d,s,m = v["descriptor"],v["spec"],v["compiled"]["morphology"]["morphology_spec"]
            scale = SCALES[i//4]
            expected = [1.]*8 if i%4<2 else [.75,.75,1.,1.,.75,.75,1.,1.]
            require(tuple(d[k] for k in challenge.AXES)==geometry and d["front_limb_mass_scale"]==scale
                    and s["effectiveness_factors"]==expected and s["velocity_gains"]==[10*x for x in expected]
                    and s["force_ranges"]==[[-x*y,x*y] for x,y in zip(CAPS,expected,strict=True)]
                    and v["compiled"]["descriptor"]==d==c["cells"][start+i]["descriptor"]
                    and v["binding"]["model_xml_sha256"]==hashlib.sha256(v["model_xml"].encode()).hexdigest(),
                    "Mass input, authority or identity drift")
            bodies = m["bodies"]
            require(len(bodies)==9 and math.isclose(sum(b["mass_kg"] for b in bodies),4.72,rel_tol=0,abs_tol=1e-12),
                    "Mass total")
            for k,b in enumerate(bodies[1:]):
                mass = (.25 if k%2==0 else .18)*(scale if k<4 else 2.-scale)
                radius,length = b["collision"]["radius_m"],b["collision"]["length_m"]
                side = mass*(3.*radius**2+length**2)/12.
                inertia = [side,.5*mass*radius**2,side]
                require(math.isclose(b["mass_kg"],mass,abs_tol=1e-14,rel_tol=0)
                        and all(math.isclose(b["inertia_diagonal_kg_m2"][axis],x,abs_tol=1e-14,rel_tol=0)
                                for axis,x in zip("xyz",inertia,strict=True)), "Mass or inertia mismatch")
        for k in range(4):
            lo,hi = group[k],group[k+4]
            for name in ("ordered_actuators","ordered_joints","initial_qpos","velocity_gains","force_ranges"):
                require(lo["spec"][name] == hi["spec"][name], "Mass pair changed "+name)


def coverage(folder,c,a):
    require(c["mode"] == "route_ghost" and a["ok"] and not a["synthetic"] and a["gpu_worlds"] == 8
            and a["controller_rows_replayed"] == 16 and a["native_rows_verified"] == 80
            and a["readback"]["reference_observations_checked"] == 16 and a["reader_world_build_count"] == 0
            and [g["cell_indices"] for g in a["batches"]] == [list(range(4)),list(range(4,8))],
            "Mass route population or replay")
    creatures = []
    for g in a["batches"]:
        p = folder/"native"/g["batch_id"]
        for i in range(4):
            creatures.append(json.loads((p/f"cell_{i}"/"creature.json").read_bytes()))
    validate_compiled(creatures,c)
    require(all(m["safe_no_actuation_steps"] == 0 for m in a["metrics"]), "Mass route actuation absent")
    return dict(complete=True,worlds=8,distinct_shapes=2,compiled_inertia_checked=True,
                original_observations=16,physical_acceptance_authority=False)
