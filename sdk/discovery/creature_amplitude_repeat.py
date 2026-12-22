"""Fresh, full-length repeats of all four opening-amplitude leads on exposed cases."""

import hashlib
import re
from statistics import fmean

import creature_amplitude_action as action
import creature_amplitude_reconstruction as score
import creature_opening_amplitude as screen
from audit_gpu_batch_execution import same_bits
from creature_batch import require
from creature_gait_schedule import HERE, read

STUDY = "amplitude_repeat_v2"
PLAN = "creature_amplitude_repeat_design_v2.json"
ROUTE = "creature_amplitude_repeat_route_v2.json"
MAINS = tuple(f"creature_amplitude_repeat_{i}_v2.json" for i in range(1, 4))
PRIOR = "creature_opening_amplitude_result_v1.json"
DESIGN_SHA = "e75b272f62d898bd6641c81ada5beed1972eb15df75b613ac0ebbf36a507213f"
WIDTH = 2
GATES = screen.GATES + [("amplitude-repeat", "test_creature_amplitude_repeat", 45)]
NO_CLAIMS = ("automatic_adoption", "training_data_authority", "release_authority",
             "physical_acceptance_authority", "equivalence_authority")


def level(index, tick):
    require(type(tick) is int and 0 <= tick < 1440, "Repeat tick")
    # Every program is constant after tick 136. Keep the short protocol's own bound.
    return action.level(index, min(tick, 287))


class Cell(action.Cell):
    amplitude_at = staticmethod(level)


class Batch(action.Batch):
    Controller = Cell


class Probe(screen.Probe):
    Controller = Cell
    lengths = (289, 1440)


def design():
    require(hashlib.sha256((HERE/PLAN).read_bytes()).hexdigest() == DESIGN_SHA, "Repeat design changed")
    return read(PLAN)


def dependencies():
    entries = [HERE.parent.parent / row["path"] for row in design()["antecedents"]]
    scripts = [HERE/name for name in (PLAN, ROUTE, *MAINS, "creature_amplitude_repeat.py",
               "test_creature_amplitude_repeat.py")]
    return list(dict.fromkeys(screen.dependencies() + entries + scripts))


def declaration(file):
    from creature_native import gates
    require(file in (ROUTE, *MAINS), "Unexpected amplitude repeat")
    pilot = file == ROUTE
    plan = design()
    c = screen.declaration(screen.ROUTE if pilot else screen.MAIN)
    c["production_entrypoints"].append("sdk/discovery/creature_amplitude_repeat.py")
    c.update(study=STUDY, campaign_id=file[:-5], purpose=plan["question"], design_sha256=DESIGN_SHA,
             repetition=0 if pilot else MAINS.index(file)+1, predecessor=plan["predecessor"],
             maximum_worlds_per_batch=WIDTH, outer_steps=289 if pilot else 1440,
             decision=dict(unit=plan["unit"], stop=plan["stop"], design=PLAN),
             coverage=plan["pilot" if pilot else "discovery"],
             covered_code_path_risks=plan["risks"], not_covered=plan["excluded"])
    c["safety_controls"] = [dict(name=n, module=m, count=v) for n, m, v in gates(c)]
    return c


def validate(c):
    file = c["campaign_id"]+".json"
    plan = design()
    require(same_bits(c, declaration(file)) and same_bits(c["selection"], screen.population.DEFAULT_SELECTION)
            and c["maximum_trace_bytes_per_stream"] == 2**28 and c["native_reads_reduced"] is True
            and plan["levels"] == [.25, .625] and plan["clock"] == [72, 136] and plan["seed"] == action.SEED
            and plan["repetitions"] == len(MAINS) and plan["batch_width"] == WIDTH
            and plan["worlds"] == 96 and plan["route_worlds"] == 16
            and plan["route_steps"] == 289 and plan["outer_steps"] == 1440
            and plan["shortlist"] == list(score.CHANGES) and all(plan[k] is False for k in NO_CLAIMS)
            and len(c["cells"]) == (16 if file == ROUTE else 96), "Repeat changed schedule, controls or scope")
    for row in plan["antecedents"]:
        path = HERE.parent.parent / row["path"]
        require(path.stat().st_size == row["byte_length"] and hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"],
                "Changed opening amplitude predecessor")
    refused = read("creature_amplitude_repeat_result_v1.json")
    require(refused["source_commit"] == plan["technical_predecessor_source"]
            and refused["status"] == "reader_refused_panels_withheld"
            and refused["accepted_worlds"] == 0 and refused["withheld_worlds"] == 288
            and refused["world_build_count"] == refused["invalid_worlds"] == 16
            and refused["all_owners"][0]["reader_record"]["ok"] is False
            and plan["technical_step"] == "refine", "Repeat refusal missing")
    original = read("creature_amplitude_repeat_design_v1.json")
    require(all(same_bits(plan[k], v) for k, v in original.items()
                if k not in ("schema_version", "antecedents", "risks"))
            and plan["risks"][:len(original["risks"])] == original["risks"],
            "Changed scientific decision after reader refusal")
    previous = read(PRIOR)
    require(previous["source_commit"] == plan["predecessor_source"]
            and previous["comparison"]["leads"] == plan["shortlist"]
            and previous["comparison"]["confirmed_gain"] is False
            and all(previous[k] is False for k in NO_CLAIMS), "Incorrect opening shortlist")


def coverage(folder, c, audit):
    validate({k: v for k, v in c.items() if k != "naconmax"})
    require(c["campaign_id"] == ROUTE[:-5] and c["repetition"] == 0 and c["study"] == STUDY,
            "Repeat route identity")
    return screen.check_pilot(folder, c, audit, WIDTH, 289, Cell)


def check_chain(responses):
    """Check a contiguous prefix of independently read roles before another launch."""
    from creature_native import gates
    files = (ROUTE, *MAINS)
    require(type(responses) is list and 1 <= len(responses) <= len(files), "Incomplete repeat prefix")
    commit = responses[0]["source_commit"]
    require(re.fullmatch("[0-9a-f]{40}", commit), "Repeat source")
    seen = set()
    for i, result in enumerate(responses):
        pilot = i == 0
        contract = declaration(files[i])
        n = 16 if pilot else 96
        steps = n*contract["outer_steps"]
        run = result["archive_relative_path"]
        sha = result["owner_receipt"]["sha256"]
        require(result["file"] == files[i] and result["source_commit"] == commit
                and re.fullmatch("sdk2-"+files[i][:-5].replace("_", "-")+"-[0-9a-f]{32}", run)
                and sha not in seen and re.fullmatch("[0-9a-f]{64}", sha)
                and result["owner_receipt"]["path"] == "receipt.json" and result["worlds"] == n
                and result["controls_passed"] == sum(k for _, _, k in gates(contract))
                and result["cleanup_reports_verified"] == len(gates(contract))+3
                and result["full_rows"] == result["controller_rows_replayed"] == result["planner_checks"] == steps
                and result["full_samples"] == result["native_samples_verified"] == steps*5
                and result["validation_agreement"] is True and result["confirmed_gain"] is False
                and all(result[k] is False for k in NO_CLAIMS), "Unverified or duplicated repeat")
        seen.add(sha)
        roles = screen.panel(pilot)[2]
        screen.check_delivery(result["delivery"], roles, contract["outer_steps"])
        if pilot:
            proof = result["coverage"]
            require(proof["complete"] is True and proof["worlds"] == 16 and proof["matched_repeats"] == 2
                    and proof["matched_return_starts"] == 4 and proof["reference_checked"] == steps
                    and same_bits(proof["delivery"], result["delivery"]), "Unverified repeat pilot")
            route = dict(archive_relative_path=run, receipt_sha256=sha, source_commit=commit,
                         artifacts_verified=result["artifacts_verified"], route_worlds=n,
                         coverage_complete=True, physical_acceptance_authority=False)
            continue
        require(same_bits(result["route_prerequisite"], route), "Mismatched repeat pilot")
        rows = result["episodes"]
        for row, role in zip(rows, roles, strict=True):
            expected = score.full_episode(role, row["metrics"], row["first_steps"], row["through_136"])
            require(same_bits(row, expected), "Changed full amplitude outcome")
        require(same_bits(score.compare(rows), result["comparison"]), "Changed repeat decision")


def tracking(rows, arm, reference):
    """Matched signed starts only. Positive error differences favor the control."""
    common = [case for case in score.STARTS if rows[arm, *case]["eligible"] and rows[reference, *case]["eligible"]]
    data = dict(reference=reference, starts=[list(case) for case in common])
    for k in ("velocity_error_m_s", "post_velocity_error_m_s"):
        values = [rows[arm, *case][k]-rows[reference, *case][k] for case in common]
        data[k] = dict(differences=values, mean=fmean(values) if common else None)
    return data


def compare_repeats(responses):
    require(len(responses) == 4, "All three fresh panels required")
    check_chain(responses)
    panels = responses[1:]
    tables = [{(r["index"], r["body"], r["condition"], r["start"]): r for r in p["episodes"]} for p in panels]
    groups = []
    survivors = []
    for arm in range(8):
        counts = [sum(t[arm, *case]["eligible"] for t in tables) for case in score.STARTS]
        cases = [dict(start=list(case), eligible_runs=n, agreement=n in (0, 3))
                 for case, n in zip(score.STARTS, counts, strict=True)]
        runs = [p["comparison"]["arms"][arm] for p in panels]
        additions = [r["impaired_additions"] for r in runs]
        common = [pair for pair in additions[0] if pair in additions[1] and pair in additions[2]]
        accepted = [r["shortlisted"] for r in runs]
        if all(accepted):
            survivors.append(arm)
        matched = [[tracking(t, arm, i) for i in score.CONTROLS] for t in tables]
        groups.append(dict(index=arm, arm=action.ARMS[arm], cases=cases, agreement=sum(x["agreement"] for x in cases),
                           eligible=[len(r["starts"]) for r in runs], additions=additions, common_additions=common,
                           missed_progress=[r["without_progress"] for r in runs], lost=[r["lost"] for r in runs],
                           met_rule=accepted, sustained=all(accepted), matched_tracking=matched))
    return dict(repetitions=3, roles=4, compared_worlds=288, arms=groups, survivors=survivors,
                leads_by_repeat=[p["comparison"]["leads"] for p in panels],
                control_disagreement=[p["comparison"]["repeat_disagreement"] for p in panels],
                control_pair_disagreement=[p["comparison"]["pair_disagreement"] for p in panels],
                next_engines=["mujoco_cpu", "rapier", "jolt"] if survivors else [],
                evidence_scope="exposed_development_repeats", **dict.fromkeys(NO_CLAIMS, False))
