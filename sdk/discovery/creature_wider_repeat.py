"""Twelve-second standing from the wider placement with an identical-input repeat."""
import hashlib
import json
from pathlib import Path

from creature_batch import require
import creature_righting as righting
import creature_prepared_repeat as prepared
import creature_wider as earlier
import creature_spread as spread
import creature_post_worker as pool
import creature_capture_projection as projection
from creature_spread import Batch, Cell, HOLD, contact

HERE=Path(__file__).resolve().parent
ROUTE="creature_wider_repeat_route_v2.json"
PRIOR="creature_wider_native_result_v1.json"
TILTS=(1.225,-1.225)
START=[1.45,0.]*2+[-1.45,0.]*2
RULE=json.loads(r'''{"schema_version":"locolemotion_wider_support_confirmation_v1","ledger_scope":{"subsystem":"discovery","engine_scope":"mujoco_warp","authority_mode":"development_discovery","question_class":"finite decision"},"question":"At 1.225 rad, which of the three prepared delayed leads repeat at twelve seconds under both directions of angular motion? Does repeating the sole discordant body at identical inputs change the verdict?","seed":1061229,"release_abs_rad":1.225,"initial_speed_rad_s":0.25,"clearance_m":0.005,"reference_roll_rad":1.2,"candidates":["brake","immediate_neutral","delayed"],"split":"All three wider leads with unchanged controller targets. Starts with front and rear hip angles of +1.45 and -1.45 rad and zero knees, inside the 1.60 rad limits but beyond the 1.44 rad normalized target bound. Keep 5 mm initial clearance. Vary absolute roll from 1.20 to 1.225 rad. Cross both roll signs with inward and outward rates of 0.25 rad/s. No fitting to this panel or repeats. Retain braking, immediate and delayed controllers and their 1.20 rad target limits for the spread phase.","unit":"One body and controller. Require all four signed starts with at least 300 consecutive terminal upright samples and no joint limit violation across the full episode. Report individual and all-four outcomes and first losses independently. No recovery inference from initial stance.","priority":"Require at least two all-four gains over immediate extension, zero paired losses and no new crossing on a successful precursor for continued use as a target posture. Credit each exact repeat separately. Require all three to say the whole lead reproduced. Report the same comparisons against braking and report every nonconfirmation. Do not move thresholds on an inconclusive result.","budget":"Six fresh route worlds on the first body at 74 intervals covering both roll signs and both rate directions. Then 18 inward and 18 outward, then 6 outward and 6 inward checks, each 1440 intervals. One controller decision per 1/120 s, five solver steps with complete reaction capture. Three worlds per batch and 256 MiB per stream. One route on the unchanged freeze, one exclusive owner per group. Two disjoint reader jobs and serial reference on the route, complete independent reconstruction.","stop":"Require preflight, route, complete replay and all 36 main and twelve repeat results. Stop dependents on invalid start, changed bindings, missing or extra cells, budget overrun, cleanup failure, telemetry gap, nonfinite or disagreeing readback. Keep failures at the original threshold. No adoption, fitting, held-out, robustness or recovery claim.","authority":"Partial prepared starts only. No credit for reaching this posture.","start_abs_hip_rad":1.45,"controller_goal_abs_hip_rad":1.2,"roles":["route","inward","outward","outward_check","inward_check"],"replicate":"Repeat both signs, both rates and the three identical policies on the second body alone. It is the only body whose immediate and delayed four-second grades disagreed. Preserve identical local slot, engine input words, shape, controller profiles and clock. Use fresh independent simulations in reverse rate order. Compare first mismatched solved state, action, joint force and support, first command and state equality, first violation, dwell, worst margin and terminal grade. Archive each discrepancy, including ones after early agreement. Require matched first states, actuator settings and commands. Subsequent differences are measured outcomes.","consistency":"Grade the original twelve starts per arm first. Evaluate all twelve extra episodes separately. The second body only supports a repeated success for a policy if all four primary starts and both signed starts at each rate in the checks pass. No denominator change, cherry-picking or counting repeats as bodies. Report whether any eligibility flips and any whole-body verdict changes. Withhold priority on any changed eligibility in any repeated arm or any extra delayed violation. Keep the original priority, whole lead and discordance fields regardless. This is a diagnostic of finite replay variation, never a causal estimate.","source_commit":"6f25a44bcfde29ee91051512fead48864c33ae35"}''')
ROLES=tuple(RULE["roles"])
GATES=[*prepared.GATES,("wider","test_creature_wider",12),
       ("synthetic-schedule","test_creature_gate_schedule",11),("paired-replay","test_creature_post_worker",18),
       ("wider-repeat","test_creature_wider_repeat",21),projection.TEST]


def file(role):
    require(role in ROLES,"Wider repeat role")
    return "creature_wider_repeat_"+role+"_v2.json"


def dependencies():
    names=("creature_wider_repeat.py","test_creature_wider_repeat.py","test_creature_post_worker.py",
           PRIOR,*[file(k) for k in ROLES])
    return [HERE/name for name in names]+projection.packages()+earlier.dependencies()+prepared.dependencies()+[
        pool.PROGRAM,pool.PROTOCOL,pool.BASIS,pool.DISTAL_PLAN,pool.DISTAL_BASIS]


def population(role):
    require(role in ROLES,"Unknown wider repeat")
    spec=spread.population(role=="route")
    spec["starts"]=[dict(id="tilted_"+str(i),roll_rad=x) for i,x in enumerate(TILTS)]
    if role.endswith("_check"):
        spec["descriptors"]=spec["descriptors"][1:2]
    return spec


def rate(role,theta):
    require(role in ROLES and theta in TILTS,"Wider release rate")
    return prepared.rate(role.removesuffix("_check"),prepared.TILTS[TILTS.index(theta)])


def validates_capture(c):
    role=c["wider_repeat_role"]
    route=role=="route"
    require(not any(k in c for k in ("distal_reactions","distal_rule","wider_reactions","wider_rule","spread_rule","contact_reactions","schedule_reactions",
            "spread_reactions","repeat_reactions","repeat_rule","stand_rule","entry_rule","response_search",
            "compact_capture","trajectory_screen","selection"))
            and c["study"]=="wider_repeat_v1" and projection.check(c) and c["campaign_id"]+".json"==file(role)
            and c["wider_repeat_rule"]==RULE and c["wider_repeat_reactions"]==contact.POLICY and c["seed"]==1061229
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["capture_mode"]=="full" and c["outer_steps"]==(HOLD+2 if route else 1440)
            and c["maximum_worlds_per_batch"]==3 and c["righting_spec"]==population(role)
            and c["readback"]["reference_check"] is route and c["righting_selection"]==righting.SELECTION
            and c["maximum_trace_bytes_per_stream"]==268435456,"Wider repeat scope")
    return True


def validate(c):
    projection.validate(c)
    validates_capture(c)
    p=HERE/PRIOR
    r=json.loads(p.read_bytes())
    scores=earlier.grade({k:r["all_owners"][k]["episodes"] for k in ("original","extended")})
    require(c["predecessor"]==dict(path="sdk/discovery/"+PRIOR,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            and r["source_commit"]==RULE["source_commit"] and r["status"]=="completed_finite_development_comparison"
            and all(r["scores"][k]==v for k,v in scores.items())
            and scores["delayed"]["changes"]==[1,1,1] and scores["neutral"]["changes"]==[1,0,1]
            and r["confirmation_capacity"]["recount"]["width"]==3 and not r["active_acquisition_established"]
            and not r["standing_confirmed"] and not r["causal_attribution"],"Wider repeat precursor")


def initial_arrays(creatures,c):
    require(c["wider_repeat_rule"]==RULE,"Unexpected wider release rule")
    return prepared.release_arrays(creatures,c,START,rate,c["wider_repeat_role"])


def coverage(folder,c,audit):
    return prepared.release_route(folder,c,audit,TILTS,START,rate)


def grade(arms):
    return prepared.release_grade(arms,TILTS,START,rate)


def with_repeats(arms):
    """Replace only the second body for a sensitivity calculation, never for selection."""
    require(set(arms)==set(ROLES[1:]),"Missing repeat")
    main={role:arms[role] for role in ("inward","outward")}
    original=grade(main)
    replacement={}
    changed=[];crossings=0
    for role,rows in main.items():
        copies=arms[role+"_check"]
        require(len(copies)==6,"Repeat length")
        replacement[role]=[r for r in rows if r["body_index"]!=1]
        source={(r["start_index"],r["candidate_index"]):r for r in rows if r["body_index"]==1}
        for z in copies:
            key=(z["start_index"],z["candidate_index"])
            require(key in source and z["body_index"]==0 and type(z["body_index"]) is int,"Repeat index")
            before=source[key]
            require(all(z[k]==before[k] for k in ("body_id","candidate_id","condition_id","start_id",
                    "roll_rad","roll_rate_rad_s","pose","initial_height","first_target","slot","model_sha256")),
                    "Changed repeat input")
            replacement[role].append(dict(z,body_index=1))
            if before["eligible"]!=z["eligible"]:
                changed.append([role,*key])
            crossings+=int(key[1]==2 and z["violations"]>0)
    other=grade(replacement)
    consistent=[all(v) for v in zip(original["pairs"][1],other["pairs"][1],strict=True)]
    return dict(primary=original,check=other,changed=sorted(changed),extra_delayed_crossings=crossings,
                changed_body=original["pairs"][1]!=other["pairs"][1],repeated_second_body=consistent,
                repeated_all_three=consistent[2] and original["whole_lead_repeated"],
                priority=original["priority"] and not changed and not crossings,
                standalone_confirmation=False,recovery_established=False)
