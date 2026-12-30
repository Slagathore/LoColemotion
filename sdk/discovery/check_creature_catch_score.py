"""Independent counts with a fixed four-turn table and no favorable copy selection."""

from check_creature_catch_roster import expected
from check_creature_tuck_motion import strict
from creature_batch import require


def independently_count(rows,role):
    require(role in ("route","first","second") and len(rows)==(40 if role=="route" else 80),
            "Wrong coverage count")
    brakes = hits = motions = actions = delivered = 0
    responses = []
    for row,(p,i,c) in zip(rows,expected(role),strict=True):
        require(strict([row["pose"],row["slot"],row["code"]],[p,i,c])
                and row["cell_id"]=="catch_%s_%d_%03d"%(role,p,i),"Different response roster")
        if c is None:
            brakes += 1
            hits += int(row["target_contact"])
            require(row["first_command_change"] is None, "Brake moved")
        elif row["prefix"]["first_command_change"] is not None:
            motions += 1
        if c in (3001,3002,1131):
            actions += 1
            delivered += int(row["landing"]["first"] is not None and row["landing"]["first"]<=47)
        if c in (3001,3002) and row["response"]["first"] is not None:
            responses.append([p,i,c])
    heard = sorted(set(arm for p,_,arm in responses if p>6))
    pilot = role=="route"
    passed = (hits==5 and motions==35 and delivered==20 and heard==[3001,3002]) if pilot else None
    return dict(role=role,complete=True,worlds=len(rows),commands=1440*len(rows),steps=7200*len(rows),
                ready=passed,route=pilot,brakes=brakes,active=len(rows)-brakes,brakes_on_target=hits,
                changed_active=motions,variants=actions,delivered=delivered,rear_effects=responses,
                exact_side_exercised=heard,physical_acceptance_authority=False,release_authority=False)


def independent_assessment(panels):
    require(list(panels)==["first","second"], "Both scored groups required")
    by_cell = {}
    raw, passed, refused = 0,0,{}
    for role,records in panels.items():
        independently_count(records,role)
        for r in records:
            end = r["standing"]["windows"]["7200"]
            held = end["supported"]["terminal"] >= 300 and end["joint_first"] is None
            raw += int(held)
            passed += int(held and not r["vetoes"])
            require(held is r["standing"]["stood"] and (held and not r["vetoes"]) is r["valid_stand"],
                    "Misclassified terminal outcome")
            for issue in r["vetoes"]:
                refused[issue] = refused.get(issue,0)+1
            by_cell[r["pose"], r["slot"]] = r
    require(len(by_cell) == 160, "Extra or missing starts")
    comparison = []
    votes = {3001:[],3002:[]}
    for p in range(4,9):
        for t in range(4):
            group = [by_cell[p,i] for i in range(8*t,8*t+8)]
            winners = [x for x in group if x["valid_stand"]]
            twins = [x for x in group if x["code"]==1131]
            pair = {x["code"]:x for x in group if x["code"] in (3001,3002)}
            refs = [x for x in group if x not in twins and x not in pair.values()]
            repeat = [x["cell_id"]for x in twins if x in winners]
            baseline = [x["cell_id"]for x in refs if x in winners]
            signs = []
            for arm in (3001,3002):
                v = pair[arm]
                u = pair[3002 if arm==3001 else 3001]
                def clear(k):
                    require([p["control"]for p in k["pairs"]]==[x["cell_id"]for x in twins],
                            "Wrong copy references")
                    return all(q["identified"]for q in k["pairs"])
                require(v["both_identified"] is clear(v),"Mixed identification")
                available = not any(x["vetoes"]for x in twins)
                success = v in winners
                better = success and available and len(repeat)==0
                worse = not success and len(repeat)+len(baseline)>0
                separate = (better and pair[3002]["reversal"]["identified"]
                            and clear(v) and clear(u) and not u["vetoes"] and u not in winners
                            and not baseline and all(z["target_contact"] for z in refs))
                item = dict(code=arm,stood=success,both_controls_eligible=available,win=better,
                            loss=worse,identified_win=better and clear(v),isolated_win=separate)
                votes[arm].append((item,v))
                signs.append(item)
            comparison.append(dict(pose=p,turn=t,successful=[r["cell_id"]for r in winners],unchanged=repeat,
                                   other_controls=baseline,arms=signs))
    verdicts = []
    for arm,histories in votes.items():
        levels = []
        for offset in range(0,20,4):
            a = histories[offset:offset+4]
            levels.append(dict(pose=4+offset//4,sign=arm,signals=len([v for _,v in a if v["response"]["trigger"] is not None]),
                deliveries=len([v for _,v in a if v["response"]["first"] is not None]),
                identified=sum(all(d["identified"]for d in v["pairs"])for _,v in a),
                any_loaded=sum(v["standing"]["windows"]["7200"]["loaded"]["first"] is not None for _,v in a),
                stood=sum(v["valid_stand"]for _,v in a),
                win=sum(d["win"]for d,_ in a),loss=sum(d["loss"]for d,_ in a),
                identified_win=sum(d["identified_win"]for d,_ in a),isolated_win=sum(d["isolated_win"]for d,_ in a)))
        side = histories[-8:]
        verdicts.append(dict(code=arm,cases=levels,repeated_on_both_sides=all(v["valid_stand"]for _,v in side),
              isolated_gain=all(k["isolated_win"]for k,_ in side) and all(not k["loss"]for k,_ in histories)))
    return dict(worlds=len(by_cell),commands=1440*len(by_cell),steps=7200*len(by_cell),turns=comparison,
                signs=verdicts,valid_stands=passed,unconditional_endings=raw,vetoes=refused,
                automatic_adoption=False,physical_acceptance_authority=False)
