"""Measure the loading interval shared by the returning rear foot and both diagonal feet."""

import math

from creature_batch import require
import creature_contact_reactions as reactions
import creature_knee_phase as phase
from creature_knee_phase import Batch, Cell, HERE, WIDTH, action, pool, read

STUDY = "knee_transfer_v1"
ROUTE = "creature_knee_transfer_route_v1.json"
MAIN = "creature_knee_transfer_v1.json"
PLAN = "creature_knee_transfer_design_v1.json"
PREVIOUS = "creature_knee_phase_native_result_v1.json"
GEOMETRY = "creature_knee_contact_geometry_result_v1.json"
PROFILES = phase.PROFILES[:5]
TEST = ("knee-transfer", "test_creature_knee_transfer", 35)
GATES = [*phase.GATES, TEST]


def dependencies():
    return phase.dependencies() + [HERE / p for p in (
        ROUTE, MAIN, PLAN, PREVIOUS, GEOMETRY, "creature_knee_transfer.py", "test_creature_knee_transfer.py",
    )]


def design():
    require(pool.sha(HERE / PLAN) == "595e4408abbc78ce0a080c0b1df12df7c2750ea407eb78deee838882a798cf8e", "Transfer design changed")
    return read(PLAN)


def panel(route):
    require(type(route) is bool, "Unknown transfer role")
    cells, speeds, names = phase.panel(route)
    keep = [i for i, role in enumerate(names) if role["arm"] in PROFILES]
    require(len(keep) == (8 if route else 60), "Wrong transfer population")
    for i in keep:
        identity = names[i]["cell_id"].replace("knee_", "transfer_", 1)
        cells[i]["cell_id"] = names[i]["cell_id"] = identity
    return tuple([values[i] for i in keep] for values in (cells, speeds, names))


def settings(route):
    return dict(phase.settings(route), protocol_sha256=pool.sha(HERE / PLAN))


def declaration(route):
    c = phase.declaration(route)
    require(pool.same_bits(c, read(phase.ROUTE if route else phase.MAIN)), "Knee template drift")
    del c["knee_phase"]
    plan = design()
    cells, speeds, _ = panel(route)
    c["production_entrypoints"].append("sdk/discovery/creature_knee_transfer.py")
    tests = c["safety_controls"]
    i = next(i for i, v in enumerate(tests) if v["name"] == "comparison")
    tests.insert(i, dict(name="creature-contact-reactions", module="test_creature_contact_reactions", count=8))
    tests.append(dict(zip(("name", "module", "count"), TEST, strict=True)))
    c["decision"].update(design=PLAN, stop=plan["stop"])
    c.update(
        campaign_id=(ROUTE if route else MAIN)[:-5],
        purpose=plan["question"],
        study=STUDY,
        cells=cells,
        initial_lateral_velocities_m_s=speeds,
        seed=plan["seed"],
        outer_steps=108 if route else 288,
        knee_transfer=plan,
        knee_reactions=reactions.POLICY.copy(),
        predecessor=plan["predecessor"],
        post_worker=settings(route),
        coverage=[
            "unchanged, same-slot repeat and absent controls",
            "opposed immediate rear right knee corrections with ordinary return at decision 60",
            "complete solved reaction stream, contact order and free-root balance",
            "three-foot load window through solve 540",
            "weak body 2 integration" if route else "both powers and start signs on bodies 2, 4, 19",
        ],
    )
    return c


def check_schedule(c):
    ghost = c["mode"] == "route_ghost"
    require(
        c["mode"] in ("route_ghost", "development_discovery") and c["study"] == STUDY
        and c["campaign_id"] + ".json" == (ROUTE if ghost else MAIN)
        and c["capture_mode"] == "full" and c["batch_partition"] == "body_shape"
        and c["maximum_reader_wall_seconds"] == (900 if ghost else 3600)
        and c["maximum_worlds_per_batch"] == WIDTH == 4 and "admission" not in c
        and c["outer_steps"] == (108 if ghost else 288)
        and len(c["cells"]) == (8 if ghost else 60)
        and pool.same_bits(c["post_worker"], settings(ghost))
        and pool.same_bits(c["knee_reactions"], reactions.POLICY)
        and c["knee_transfer"] == design() and pool.read(pool.BASIS)["eligible_for_prospective_trial"] is True,
        "Invalid knee transfer schedule",
    )
    return True


def validates_capture(c):
    """Only the exact parent or one of its aligned four-cell projections can use reactions."""
    from creature_native import batch_contract

    ghost = c["mode"] == "route_ghost"
    parent = declaration(ghost)
    require(check_schedule(parent) and pool.same_bits(parent, read(ROUTE if ghost else MAIN)),
            "Unbound reaction source")
    if "naconmax" in c:
        parent["naconmax"] = len(parent["cells"]) * parent["naconmax_per_world"]
    if c.get("batch_partition") == "single":
        require(len(c["cells"]) == WIDTH and "naconmax" in c, "Wrong reaction batch size")
        key = c["cells"][0]["cell_id"]
        indexes = [i for i, a in enumerate(parent["cells"]) if a["cell_id"] == key]
        require(len(indexes) == 1 and indexes[0] % WIDTH == 0, "Crossed reaction batch")
        first = indexes[0]
        parent = batch_contract(parent, list(range(first, first + WIDTH)))
    require(pool.same_bits(c, parent), "Reaction capture drift")
    return True


def validate(c):
    prior = read(PREVIOUS)
    geometry = read(GEOMETRY)
    plan = design()
    require(
        check_schedule(c) and validates_capture(c)
        and pool.sha(HERE / PREVIOUS) == plan["predecessor"]["sha256"]
        and pool.sha(HERE / GEOMETRY) == plan["geometry"]["sha256"]
        and prior["status"] == "early_knee_effect_without_new_pairs"
        and geometry["status"] == "geometric_overlap_before_release_force_unrecorded"
        and geometry["next"] == plan["experiment"] == MAIN[:-5]
        and plan["pilot"] == ROUTE[:-5]
        and (plan["profiles"], plan["bodies"], plan["powers"]) == (list(PROFILES), [2,4,19], [0,1])
        and plan["motors"] == [7] and plan["starts"] == [0] and plan["count"] == 60
        and plan["seed"] == 1061271 and plan["starts_m_s"] == [-0.0045, 0.0045]
        and plan["route_worlds"] == 8 and plan["main_worlds"] == 60
        and c["selection"] == phase.population.DEFAULT_SELECTION
        and c["maximum_trace_bytes_per_stream"] == 2**28,
        "Altered knee transfer evidence or schedule",
    )
    phase.validate(phase.declaration(c["mode"] == "route_ghost"))


def coverage(folder, c, a):
    pulse = phase.parent.pulse_coverage(
        folder, c, a, panel(True), PROFILES, phase.CHANNELS, phase.PROVIDER, 8, 108
    )
    report = a["contact_reactions"]
    require(
        report["samples_verified"] == a["native_rows_verified"] == 4320
        and not report["controller_input"] and not report["recovery_authority"]
        and len(report["cells"]) == len(c["cells"]) == 8
        and all(x["cell_id"] == k["cell_id"] and x["samples"] == 540
                for x, k in zip(report["cells"], c["cells"], strict=True)),
        "Incomplete pilot reaction coverage",
    )
    return dict(pulse, reactions=4320)


def observe_window(samples, first_miss):
    """Positive load is tested after summing signed reactions for each geometry."""
    require(len(samples) == 241, "Missing transfer interval")
    contacts, bearing, triple, loaded = {}, {}, [], []
    impulse = []
    vertical = []
    for t, (step, feet, z, total, positive) in enumerate(samples, 300):
        require(
            type(step) is int and step == t and type(feet) is int and 0 <= feet < 16
            and len(z) == 4 and len(total) == 3 and all(map(math.isfinite, (*z, *total, positive)))
            and all(not v or feet & (1 << i) for i, v in enumerate(z))
            and positive >= max(0.0, *z) and positive >= math.fsum(max(0.0, v) for v in z),
            "Invalid reaction clock or observation",
        )
        mask = sum(1 << i for i, v in enumerate(z) if v > 0)
        contacts[t], bearing[t] = feet, mask
        if t == 300:
            continue
        if feet & 13 == 13:
            triple.append(t)
        if mask & 13 == 13:
            loaded.append(t)
            impulse.append(z[2])
            vertical.append(positive)

    def release(stream):
        return next((t for t, mask in stream.items() if t > 300 and mask & 9 != 9), None)

    def contiguous(times):
        return next((i for i, v in enumerate(times) if v != times[0] + i), len(times))

    contact = triple[0] if triple else None
    force = loaded[0] if loaded else None
    lost = release(bearing)
    miss = first_miss["step"] if first_miss else None
    require(miss is None or type(miss) is int and 1 <= miss <= 1440, "Invalid gate clock")
    together = bool(contact and contact == force)
    clean = bool(together and bearing[300] & 9 == 9 and not contacts[300] & 4 and (lost is None or force < lost)
                 and (miss is None or force < miss))
    return dict(
        mask_at_300=contacts[300], load_at_300=bearing[300],
        first_contact=contact, first_load=force, contact_loss=release(contacts), load_loss=lost,
        at_contact_n=list(samples[contact - 300][2]) if contact else None,
        at_load_n=list(samples[force - 300][2]) if force else None,
        contact_run=contiguous(triple), load_run=contiguous(loaded),
        contact_solves=len(triple), load_solves=len(loaded),
        simultaneous=together, clean=clean, rear_ns=math.fsum(impulse) / 600,
        upward_ns=math.fsum(vertical) / 600, share=math.fsum(impulse) / math.fsum(vertical) if loaded else None,
        external_ns=[math.fsum(s[3][k] for s in samples[1:]) / 600 for k in range(3)],
    )


def transfer_effect(arm, fixed, repeat, opposite):
    def loss(row):
        return row["first_miss"]["step"] if row["first_miss"] else 1441

    entry, a, b, other = [row["transfer"] for row in (arm, fixed, repeat, opposite)]
    metrics = {}
    for name in ("load_solves", "rear_ns"):
        lead = entry[name] - max(x[name] for x in (a, b, other))
        spread = abs(a[name] - b[name])
        metrics[name] = dict(margin=lead, spread=spread, improves=lead > spread)
    preserved = loss(arm) >= max(loss(fixed), loss(repeat))
    return dict(**metrics, no_earlier_miss=preserved, clean=entry["clean"],
                improves=entry["clean"] and preserved and all(m["improves"] for m in metrics.values()))


def grade(rows):
    keys, passed, swaps, tests = phase.parent.compare_signed(rows, panel(False)[2], PROFILES)
    weak = [(b,t) for b in (2,4) for t in (0,1)]
    common = {k: all(keys[k,b,1,t]["transfer"]["clean"] for b,t in weak) for k in PROFILES}
    confirm = []
    for i, name in enumerate(PROFILES[3:]):
        other = PROFILES[4-i]
        profile = tests[name]
        comparisons = []
        for b, t in weak:
            current, fixed, repeat, rival = [keys[k,b,1,t] for k in (name,"fixed27","repeat",other)]
            clocks = current["first_differences"]
            require(set(clocks) == {"fixed27","repeat",other} and type(current["delivered"]) is bool,
                    "Changed transfer comparison")
            onset = [phase.evidence_first(x, 0, -1 if i == 0 else 1) for x in clocks.values()]
            comparisons.append(dict(body=b, start=t, active=current["delivered"] and all(onset),
                                    **transfer_effect(current, fixed, repeat, rival)))
        valid = all(x["active"] for x in comparisons)
        profile.update(
            delivery=valid,
            transfer=comparisons,
            mechanism=valid and common[name] and not swaps and profile["early_signal"]
                      and all(x["improves"] for x in comparisons),
        )
        profile["priority"] = profile["priority"] and valid
        confirm.extend(dict(arm=name, body=b) for b in profile["gains"])
    return dict(
        passing=passed, swaps=[list(s) for s in swaps], profiles=tests, common=common,
        requires_confirmation=confirm, confirmed_gain=False, selection_benefit=False,
        adoption=False, physical_acceptance_authority=False, release_authority=False,
    )
