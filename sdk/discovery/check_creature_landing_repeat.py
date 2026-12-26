"""Check all batch positions and all fresh margins against the original ranking."""

from creature_batch import require
from check_creature_end_pitch import placements
from check_creature_tuck_motion import policy, strict
from check_creature_pitch_landing import CONTROLS, decode, grade_case, slots as pilot_schedule


PICKS = (1072, 1000, 1144)
PREVIOUS = (1072, 1000, 1144)
SEQUENCE = ("route", "main")


def slots(role):
    if role == "route":
        return pilot_schedule(role)
    require(role == "main", "No partial confirmation")
    # Build the two rows by placing each program into its final position.
    table = []
    for p in (4, 5, 6, 7):
        for turn, leaders in enumerate(((), (2, 3), (1, 3), (1, 2))):
            batches = [[None]*4 for _ in range(2)]
            for j, (original, code) in enumerate(zip(CONTROLS[1:], PICKS, strict=True), 1):
                slot = (p+j+turn) % 4
                second = int(j not in leaders)
                if p in (5, 7):
                    second = 1-second
                batches[second][slot] = code
                batches[1-second][slot] = original
            table.extend((p, turn*8+i, code) for i, code in enumerate(batches[0]+batches[1]))
    return table


def crosscheck(c, bindings):
    role, poses = c["tuck_role"], placements()
    require(c["study"] == "landing_repeat_v2" and c["seed"] == 1062571
            and c["mode"] == ("route_ghost" if role == "route" else "development_discovery")
            and c["readback"]["reference_check"] is (role == "route")
            and (c["outer_steps"], c["internal_steps_per_outer"], c["timestep_s"]) == (264, 5, 1/600)
            and c["capture_mode"] == "full" and "post_worker" not in c, "Invalid landing clock or role")
    for (p, slot, code), cell, bound in zip(slots(role), c["cells"], bindings, strict=True):
        case = poses[p]
        if code in CONTROLS:
            profile = policy(case, code)
        else:
            opening, _, _ = decode(code, case["limb"])
            profile = dict(policy(case, opening), id="land_%d_%d" % (p, code))
        label = "confirm_%s_%d_%03d" % (role, p, slot)
        expected = dict(cell_id=label, code=code, slot=slot, pose=p, role=role, profile=profile,
                        motor_effectiveness=[1]*8, descriptor=case["declaration"]["descriptor"])
        require(strict(expected, cell) and strict(bound, dict(case["binding"], cell_id=label, candidate_id=profile["id"])),
                "Landing pose, command or slot mismatch")


def independent_assessment(rows):
    for row, item in zip(rows, slots("main"), strict=True):
        p, slot, code = item
        require((row["pose"], row["slot"], row["code"]) == item and row["seed"] == 1062571
                and row["cell_id"] == f"confirm_main_{p}_{slot:03d}" and row["pitch_degrees"] == 80,
                "Unexpected confirmation row")
    controls = []
    outcomes = []
    for start in range(0, 128, 32):
        pose = rows[start:start+32]
        unchanged = [q for q in pose if q["code"] not in PICKS]
        brakes = [q for q in unchanged if q["code"] is None]
        require(len(unchanged) == 20 and len(brakes) == 8, "Incorrect controls")
        controls.append(dict(pose=pose[0]["pose"], early_brake=sorted(r["prefix"]["minimum"] for r in brakes)[-1],
                             long_brake=sorted(r["minimum"] for r in brakes)[-1],
                             last_control=sorted(q["duration"]["final_floor"]+q["initial_up"] for q in unchanged)[-1],
                             controls=[q["cell_id"] for q in unchanged]))
    def count(records):
        return {k: len([q for q in records if q[k]]) for k in ("delivered", "admissible", "local", "finish")}
    for code in PICKS:
        poses = []
        all_cases = []
        for p, ref in enumerate(controls, 4):
            found = []
            for repeat in range(4):
                offset = (p-4)*32+repeat*8
                batch = rows[offset:offset+8]
                hit, = [v for v in batch if v["code"] == code]
                index = batch.index(hit)
                result = grade_case(hit, p, ref["last_control"], ref["early_brake"], ref["long_brake"])
                found.append(dict(result, repetition=repeat, slot=index%4, half=int(index >= 4),
                                  delivered=hit["landing"]["delivered"]))
            all_cases.extend(found)
            poses.append(dict(pose=p, cases=found, **count(found), passed=all(v["finish"] for v in found)))
        passed = all(v["passed"] for v in poses)
        outcomes.append(dict(code=code, poses=poses, **count(all_cases), screened=code in PREVIOUS,
                             repeat=passed, confirmed=code in PREVIOUS and passed))
    again = [r["code"] for r in outcomes if r["finish"] == 16]
    return dict(controls=controls, results=outcomes, repeats=again, confirmed=[v for v in again if v in PREVIOUS],
                starts=len(rows), alternatives=len(PICKS)*16, unchanged=sum(len(v["controls"]) for v in controls),
                automatic_adoption=False, training_data_authority=False, physical_acceptance_authority=False,
                qualification_authority=False, release_authority=False)
