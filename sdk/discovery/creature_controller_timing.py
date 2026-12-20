"""Matched worker and full owner costs for a verified controller replay lead."""
import contextlib
import hashlib
import json
import math
from pathlib import Path
from unittest.mock import patch

from creature_batch import require
import creature_restoring_selector as sel
import creature_selector_cpu as replay

HERE=Path(__file__).resolve().parent
GATES=[("controller-replay","test_creature_selector_cpu",10),
       ("controller-timing","test_creature_controller_timing",10)]
TRIALS=("route","a1","b1","b2","a2")
ROUTE="creature_controller_timing_route_v1.json"
SOURCE="creature_selector_cpu_result_v1.json"
TREATMENT="D"
RULE=dict(order=list(TRIALS),treatment=TREATMENT,controller_gain_minimum=.10,worker_gain_minimum=.05,
          owner_gain_minimum=.03,require_both_pairs=True,identical_observations_and_decisions=True,
          adoption_authority=False,controller_row_budget=19200)
RECIPE=dict(sel.RECIPE,schema_version="locolemotion_controller_timing_v1",source_body_indices=[1],
            starts_rad=sel.CONFIRM_RECIPE["starts_rad"],seed=1061175,outer_steps=480)
RECIPE.pop("prior_strata")


def file(trial):
    require(trial in TRIALS,"Controller timing trial")
    return f"creature_controller_timing_{trial}_v1.json"


def dependencies():
    return [HERE/n for n in ("creature_controller_timing.py","test_creature_controller_timing.py",
            "creature_selector_cpu.py","test_creature_selector_cpu.py","creature_selector_cpu_v1.json",
            SOURCE, "creature_selector_confirmation_native_result_v1.json",*(file(k) for k in TRIALS))]


def spec(route):
    result = sel.spec(route,True)
    if not route:
        for key in ("descriptors","profiles_by_body"):
            result[key] = result[key][:1]
    return result


def validate(c):
    t = c["timing_trial"]
    route = t=="route"
    prev = HERE/SOURCE
    lead = json.loads(prev.read_bytes())
    require(c["study"]=="controller_timing_v1" and c["campaign_id"]+".json"==file(t)
            and c["mode"]==("route_ghost" if route else "development_discovery")
            and c["response_search"]==RECIPE and c["seed"]==RECIPE["seed"] and c["timing_rule"]==RULE
            and c["righting_spec"]==spec(route) and c["outer_steps"]==(2 if route else 480)
            and c["predecessor"]==dict(path="sdk/discovery/"+SOURCE,sha256=hashlib.sha256(prev.read_bytes()).hexdigest())
            and lead["eligible_native_cost_lead"]==TREATMENT and lead["exact_matched_rows_per_full_arm"]==40320
            and c["maximum_worlds_per_batch"]==4 and c["retain_planning_state"] is True
            and c["readback"]==dict(mode="shared_snapshot",reference_check=False) and c["capture_mode"]=="full"
            and c["minimum_free_storage_bytes"]>=128*2**30 and c["trajectory_reference_by_body"]==[2]
            and not any(k in c for k in ("compact_capture","capture_reference","response_probe",
                                       "response_confirmation","post_native_path_screen","contact_reactions")),
            "Controller timing reference, arms or scope")


def expanded(c):
    import creature_response_search as search
    import creature_trajectory_search as trajectory
    validate(c)
    require(c["predictor_component"]==search.probe.ACTUATOR_COMPONENT and c["trajectory_screen"]==trajectory.POLICY
            and len(c["cells"])==10,"Controller timing expanded identity")
    search.source_document(sel.SOURCE)
    for pin in search.source_document(search.probe.ACTUATOR_COMPONENT)["source_pins"]:
        search.source_document_bytes(pin)


def arm(trial):
    require(trial in TRIALS, "Unregistered controller timing arm")
    return "A" if trial in ("a1","a2") else TREATMENT


@contextlib.contextmanager
def activate(trial,worker):
    """Change imported aliases only within the contained native worker."""
    import creature_native as native
    import actuation_recovery_mechanics as mechanics
    choice=arm(trial)
    with replay.variant(choice), patch.object(worker,"copy",native.copy):
        require((worker.copy.deepcopy is replay.clone)==(choice in ("B","D"))
                and (mechanics.np.cross is replay.cross)==(choice in ("C","D")),
                "Controller timing activation failed")
        yield


def coverage(folder,c,a):
    return sel.verify_route(dict(contract=c,audit=a))


def judge(times,identical):
    fields=("controller","worker","owner")
    require(list(times)==list(TRIALS[1:]) and type(identical) is bool
            and all(type(t[k]) in (float,int) and math.isfinite(t[k]) and t[k]>0
                    for t in times.values() for k in fields),"Controller timing order or rows")
    comparisons=[("a1","b1"),("a2","b2")]
    paired=[{k:1-times[b][k]/times[a][k] for k in fields} for a,b in comparisons]
    passes=identical and all(times[b][k]<=(1.-RULE[k+"_gain_minimum"])*times[a][k]
                             for a,b in comparisons for k in fields)
    return dict(paired_reductions=paired,full_replay_equal=identical,signal=passes,
                default_changed=False,release_authority=False)
