"""Finite comparisons of the two signs against every fixed control."""

from collections import Counter

from creature_batch import require
from creature_catch_action import SEED
from creature_catch_roster import assignments, CANDIDATES, POSES, ROLES
from creature_tuck_motion import same


def coverage_metrics(rows,role):
    roster = assignments(role)
    n = 1 if role=="route" else 2
    require(len(rows)==40*n and len(roster)==len(rows), "Incomplete catch role")
    starts, effects = [], []
    for r,(p,k,arm) in zip(rows,roster,strict=True):
        label = f"catch_{role}_{p}_{k:03d}"
        require(r["seed"]==SEED and r["pitch_degrees"]==80 and r["cell_id"]==label
                and same([r["pose"],r["slot"],r["code"]],[p,k,arm])
                and ("landing" in r)==(arm in CANDIDATES)
                and ("response" in r)==("pairs" in r)==(arm in (3001,3002))
                and ("reversal" in r)==(arm==3002), "Wrong program, order or output")
        for sample in (r["prefix"],r["followup"],r):
            require(sample["admissible"] is (not sample["vetoes"]) and sample["cell_id"]==label
                    and sample["pose"]==p and sample["slot"]==k and sample["seed"]==SEED and sample["code"]==arm,
                    "Mismatched catch horizon")
        standing = r["standing"]
        end = standing["windows"]["7200"]
        require(standing["stood"] is (end["supported"]["terminal"]>=300 and r["joint_limit_steps"]==0)
                and r["joint_limit_steps"] == end["joint_solves"]
                and r["valid_stand"] is (standing["stood"] and r["admissible"]), "Wrong catch eligibility")
        if arm is None:
            require(r["first_command_change"] is None, "Catch brake moved")
        elif r["prefix"]["first_command_change"] is not None:
            starts.append(label)
        if "landing" in r:
            switch = r["landing"]
            require(switch["delivered"] is (switch["first"] is not None and 0 <= switch["first"] < 48)
                    and switch["delivered"] is ("late_or_missing_switch" not in r["vetoes"]),
                    "Wrong switch eligibility")
        if "response" in r:
            a = r["response"]
            require((a["first"] is not None or not r["both_identified"])
                    and len(r["pairs"])==2 and r["both_identified"] is all(d["identified"] for d in r["pairs"])
                    and (a["first"] is not None)==(a["count"]>0)
                    and (a["count"]==0)==("missing_response" in r["vetoes"])
                    and all(d["effect_command"]==a["first"] for d in r["pairs"]), "Unverified response effect")
            if a["count"]:
                require(0<=a["trigger"]<=a["first"]<(1440 if a["stop"] is None else a["stop"]),
                        "Wrong response latch")
                effects.append([p,k,arm])
    brakes = [r for r in rows if r["code"] is None]
    switches = [r for r in rows if r["code"] in CANDIDATES]
    hits = sum(r["target_contact"] for r in brakes)
    live = sum(r["landing"]["delivered"] for r in switches)
    signals = sorted({a for p,_,a in effects if p in (7,8)})
    ready = (len(starts)==35*n and hits==len(brakes) and live==len(switches) and signals==[3001,3002])
    require(len(brakes)==5*n and len(switches)==20*n, "Unbalanced catch pilot")
    return dict(complete=True,role=role,route=role=="route",ready=ready if role=="route" else None,
                worlds=len(rows),commands=1440*len(rows),steps=7200*len(rows),brakes=len(brakes),brakes_on_target=hits,
                active=35*n,changed_active=len(starts),variants=len(switches),delivered=live,
                rear_effects=effects,exact_side_exercised=signals,
                physical_acceptance_authority=False,release_authority=False)


def report_turn(batch,p,t):
    require(len(batch)==8 and len({r["cell_id"]for r in batch})==8 and all(
        (r["pose"],r["slot"]//8)==(p,t)for r in batch), "Crossed response comparison")
    copies = [r for r in batch if r["code"]==1131]
    earlier = [r for r in batch if r["code"] not in CANDIDATES]
    arms = {r["code"]:r for r in batch if r["code"]in (3001,3002)}
    require(len(copies)==len(arms)==2 and len(earlier)==4 and copies[1]["replicate"]["control"]==copies[0]["cell_id"]
            and arms[3002]["reversal"]["control"]==arms[3001]["cell_id"]
            and all([v["control"]for v in r["pairs"]]==[k["cell_id"]for k in copies]for r in arms.values()),
            "Missing or mismatched reference")
    def marker(group):
        return [r["cell_id"] for r in group if r["valid_stand"]]
    valid = marker(batch)
    references = marker(copies)
    historical = marker(earlier)
    contrasts = []
    for key in (3001,3002):
        arm = arms[key]
        opposite = arms[6003-key]
        both = all(r["admissible"] for r in copies)
        stronger = arm["valid_stand"] and both and not references
        worse = not arm["valid_stand"] and bool(references or historical)
        identified = stronger and arm["both_identified"]
        isolated = (identified and arms[3002]["reversal"]["identified"]
                    and opposite["admissible"] and opposite["both_identified"]
                    and not opposite["valid_stand"] and not historical and all(v["target_contact"] for v in earlier))
        contrasts.append(dict(code=key,stood=arm["valid_stand"],both_controls_eligible=both,
                              win=stronger,loss=worse,identified_win=identified,isolated_win=isolated))
    return dict(pose=p,turn=t,successful=valid,unchanged=references,other_controls=historical,arms=contrasts)


def assess(panels):
    require(tuple(panels)==ROLES[1:], "Require both scored catch roles")
    rows = []
    for key,part in panels.items():
        coverage_metrics(part,key)
        rows.extend(part)
    scores = [report_turn([r for r in rows if r["pose"]==p and r["slot"]//8==t],p,t)
              for p in POSES for t in range(4)]
    output = []
    for code in (3001,3002):
        cases = []
        for p in POSES:
            starts = [r for r in rows if r["code"]==code and r["pose"]==p]
            turns = [case["arms"][code-3001]for case in scores if case["pose"]==p]
            cases.append(dict(pose=p,sign=code,
                signals=sum(r["response"]["trigger"] is not None for r in starts),
                deliveries=sum(r["response"]["count"]>0 for r in starts),
                identified=sum(r["both_identified"] for r in starts),
                any_loaded=sum(r["standing"]["windows"]["7200"]["loaded"]["count"]>0 for r in starts),
                **{k:sum(turn[k] for turn in turns)for k in ("stood","win","loss","identified_win","isolated_win")}))
        exact_side = all(c["stood"]==4 for c in cases if c["pose"] in (7,8))
        selected = all(c["isolated_win"]==4 for c in cases if c["pose"] in (7,8)) and not any(c["loss"] for c in cases)
        output.append(dict(code=code,cases=cases,repeated_on_both_sides=exact_side,isolated_gain=selected))
    return dict(worlds=160,commands=230400,steps=1152000,turns=scores,signs=output,
                valid_stands=sum(r["valid_stand"]for r in rows),
                unconditional_endings=sum(r["standing"]["stood"]for r in rows),
                vetoes=dict(Counter(v for r in rows for v in r["vetoes"])),
                automatic_adoption=False,physical_acceptance_authority=False)
