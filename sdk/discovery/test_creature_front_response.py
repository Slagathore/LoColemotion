"""Prove the registered clocks and rejections with zero solver steps."""

from collections import Counter
from copy import deepcopy
import io
import os
from pathlib import Path
from unittest import TestCase

import creature_native as native
import creature_comparison as comparison
import creature_front_response as study
from creature_catch_roster import placement, anchor, CANDIDATES
from creature_capture import streams
import creature_pair_capture as split
import check_creature_catch_roster as roster
from check_creature_tuck_motion import crosscheck_schedule
from check_creature_front_response import review
from run_creature_native import source_paths


def grid(role):
    c = dict(tuck_role=role,study=study.STUDY,batch_partition="body_shape",maximum_worlds_per_batch=4,naconmax_per_world=64)
    study.expand(c)
    return c


def refs(c):
    return [dict(study.checked(d)["binding"],cell_id=d["cell_id"],candidate_id=d["profile"]["id"])for d in c["cells"]]


def capture():
    return dict(grid("route"),seed=study.SEED,timestep_s=1/600,internal_steps_per_outer=5,mode="route_ghost",
         campaign_id=Path(study.ROUTE).stem,outer_steps=1440,capture_mode="full",tuck_reactions=study.POLICY,
         readback=dict(mode="shared_snapshot",reference_check=True),maximum_trace_bytes_per_stream=2**28,
         maximum_worker_wall_seconds=10800,maximum_reader_wall_seconds=10800,
         minimum_free_storage_bytes=64*2**30)


class Panels(TestCase):
    def test_attribution(self):
        all_ = []
        for role,n in zip(study.ROLES,(40,80,80),strict=True):
            c = grid(role)
            self.assertEqual(len(c["cells"]),n)
            self.assertEqual(study.assignments(role),roster.expected(role))
            self.assertEqual(refs(c),[dict(roster.originals()[r["pose"]]["binding"],cell_id=r["cell_id"],
                candidate_id=roster.stroke(r["pose"],r["code"])["id"]) for r in c["cells"]])
            roster.crosscheck(c,refs(c))
            all_.extend(x["cell_id"] for x in c["cells"])
        self.assertEqual(len(set(all_)),200)

    def test_balance(self):
        panel = study.assignments("first")+study.assignments("second")
        for p in study.POSES:
            self.assertEqual(Counter(z for q,k,z in panel if p==q),Counter([None,141,135,222,1131,3001,1131,3002]*4))
            for arm in (None,141,135,222,*CANDIDATES):
                slots = [j for q,j,r in panel if q==p and r==arm]
                times = 2 if arm==1131 else 1
                self.assertEqual(Counter(j%4 for j in slots),{k:times for k in range(4)})
                self.assertEqual(Counter(j//4%2 for j in slots),{k:2*times for k in range(2)})
        for turn in range(4):
            self.assertEqual([r[1:]for r in panel if r[0]==7 and r[1]//8==turn],
                             [r[1:]for r in panel if r[0]==8 and r[1]//8==turn])

    def test_alias(self):
        for role in study.ROLES:
            c = grid(role)
            for r in c["cells"]:
                for bad in (dict(r,slot=r["slot"]^1),dict(r,pose=7 if r["pose"]==8 else 8)):
                    with self.assertRaises(ValueError):
                        study.checked(bad)
            with self.assertRaises(ValueError):
                study.expand(c)

    def test_mirror(self):
        left,right = map(placement,(8,7))
        self.assertEqual(left["binding"],right["binding"])
        self.assertEqual((left["limb"],left["sign"],left["pitch_degrees"]),(2,1,80))
        self.assertEqual(anchor(left)[1],-anchor(right)[1])
        for key in ("sign","tilt","index","pitch_degrees"):
            with self.assertRaises(ValueError):
                anchor(dict(left,**{key:0}))

    def test_width(self):
        for role in study.ROLES:
            c = grid(role)
            parts = native.partition(c,refs(c))
            self.assertEqual([p["cell_indices"] for p in parts],[list(range(i,i+4))for i in range(0,len(c["cells"]),4)])
            for part in parts:
                subset = native.batch_contract(c,part["cell_indices"])
                self.assertEqual(len(set(r["pose"]for r in subset["cells"])),1)

    def test_contamination(self):
        c = grid("second")
        binds = refs(c)
        for k in ("body_shape_sha256","candidate_id","cell_id"):
            mismatch = deepcopy(binds)
            mismatch[4][k]="bad"
            with self.assertRaises(ValueError):
                native.partition(c,mismatch)

    def test_recording(self):
        c = capture()
        self.assertTrue(split.enabled(c))
        self.assertEqual(streams(c,True),[*split.STREAMS,"trace","timing","readback","reactions"])
        with self.assertRaises(ValueError):
            streams(c,False)
        cut = native.batch_contract(c,[0,1,2])
        with self.assertRaises(ValueError):
            split.enabled(cut)

    def test_captures(self):
        c = capture()
        for key,x in (("seed",1062571),("maximum_worlds_per_batch",2),("tuck_reactions",{}),("outer_steps",264),
                      ("post_worker",{}),("readback",{}),("capture_mode","compact_v1"),
                      ("maximum_trace_bytes_per_stream",2**29),("minimum_free_storage_bytes",0)):
            with self.assertRaises(ValueError):
                split.enabled(dict(c,**{key:x}))

    def test_stream_clocks(self):
        files = {name:io.StringIO()for name in split.STREAMS}
        writer = split.PairWriter(files,1440)
        for i in range(5760):
            writer.append(dict(cell=i%4,outer_step=i//4,signature=i))
        self.assertEqual(writer.finish(),tuple(f.tell() for f in files.values()))
        def probe():
            return list(split.controller_rows({k:io.StringIO(f.getvalue())for k,f in files.items()},1440))
        self.assertEqual([r["signature"]for r in probe()],list(range(5760)))
        files["controller_23"].write("{}\n")
        with self.assertRaises(ValueError):
            probe()

    def test_both_signs(self):
        proof = dict(complete=True,route=True,ready=True,role="route",worlds=40,commands=57600,steps=288000,
                     brakes=5,brakes_on_target=5,active=35,changed_active=35,variants=20,delivered=20,
                     exact_side_exercised=[3001,3002])
        study.ready(proof)
        for key in proof:
            with self.assertRaises(ValueError):
                study.ready(dict(proof,**{key:None}))

    def test_complete_owners(self):
        for roles in ((),("first",),("route","first"),("route","second"),("route","second","first")):
            with self.assertRaises(ValueError):
                review(None,dict.fromkeys(roles),"a",None)

    def test_design_dependency(self):
        arm = dict(first_word=[991,991],first_effort=[991,991],active=[198,199],complete=[198])
        d = dict(justifies_test=True,arms=dict(forward=arm,backward=arm),simultaneous=[198])
        source = dict(selection=dict(selected="landing_rear_side_7_244",slot=244,order=[1131,1184,1021,1074]),
                      reader_self_checks=48, safety_controls=5447)
        r = dict(schema_version="locolemotion_creature_front_approach_result_v1",protocol=source,decision=d,
                 independent_agreement=True,solver_steps=0,world_build_count=0,observations=dict(reading=d),controls=5447)
        pin = dict(path="test")
        warn = dict(path="sdk/discovery/creature_transfer_warning_result_v3.json")
        pair = dict(front_approach=pin,transfer_warning=warn)
        p = dict(schema_version="locolemotion_creature_comparison_component_v79",
                 closed_comparisons=pair,closed_receipts=9,decision=d)
        study.predecessor(p,r,pin)
        for missing in (dict(front_approach=pin),dict(transfer_warning=warn),
                        dict(front_approach=warn,transfer_warning=pin)):
            with self.assertRaises(ValueError):
                study.predecessor(dict(p,closed_comparisons=missing),r,pin)
        with self.assertRaises(ValueError):
            study.predecessor(dict(p,closed_receipts=3),r,pin)
        bad = [dict(d,justifies_test=False),dict(d,simultaneous=[]),dict(d,simultaneous=[True]),dict(d,simultaneous=[240])]
        for key,values in (("first_word",[None,991]),("first_effort",[992,991]),("active",[199]),
                           ("complete",[199]),("complete",[198,198]),("first_effort",[991,True])):
            bad.append(dict(d,arms=dict(forward=arm,backward=dict(arm,**{key:values}))))
        for changed in bad:
            with self.assertRaises(ValueError):
                study.predecessor(dict(p,decision=changed),dict(r,decision=changed,observations=dict(reading=changed)),pin)


class BoundInputs(TestCase):
    def test_path_set(self):
        groups = set()
        for role in study.ROLES:
            path = study.HERE/study.file(role)
            c = native.declaration(path)
            inputs = source_paths(path,c)
            self.assertTrue(all(x.is_file()for x in inputs))
            groups.add(frozenset(inputs))
            self.assertEqual(tuple(native.controller_types(c)),(study.Batch,study.Cell))
            self.assertEqual(c["safety_controls"],[dict(name=n,module=m,count=k) for n,m,k in native.gates(c)])
            self.assertEqual(comparison.lane(c),study)
            crosscheck_schedule(c,refs(c))
        self.assertEqual(len(groups),1)

    def test_preflight(self):
        core = Path(os.environ["QUADRUPED_TEST_CORE"])
        for role,n in zip(study.ROLES,(10,20,20),strict=True):
            c = native.declaration(study.HERE/study.file(role))
            r = native.preflight(c,core)
            self.assertEqual((r["world_build_count"],r["solver_steps"],r["planned_gpu_worlds"]),(0,0,4*n))
            self.assertEqual([b["cell_indices"]for b in r["batches"]],[list(range(4*i,4*i+4))for i in range(n)])

    def test_wrong_header(self):
        d = study.declaration("first")
        for key in ("seed","decision","ledger_scope","production_entrypoints","coverage","maximum_reader_wall_seconds"):
            with self.assertRaises(ValueError):
                study.validate(dict(d,**{key:False}))
        for missing in ("study","campaign_id"):
            m = dict(d)
            if missing=="study":
                del m["study"]
            else:
                m[missing]="creature_landing_repeat_main_v2"
            with self.assertRaises(ValueError):
                comparison.validate(m,study.HERE/study.file("first"))

    def test_older_seed(self):
        c = grid("second")
        with self.assertRaises(ValueError):
            study.Cell(None,c["cells"][0],1062571)

class Restart(TestCase):
    def history(self):
        import json
        d = study.design()
        old = {k:json.loads((study.ROOT/p["path"]).read_bytes()) for k,p in d["restart"]["pins"].items()}
        return d,old["design"],old["refusal"],old["repair"]

    def test_fresh_roles(self):
        self.assertEqual(study.STUDY,"front_response_v4")
        for role in study.ROLES:
            self.assertEqual(study.file(role),f"creature_front_response_{role}_v4.json")
        self.assertFalse(Path("sdk2-front-response-review-route-v1-verification-x").match(study.REVIEW_GLOB))
        self.assertTrue(Path("sdk2-front-response-review-route-v4-verification-x").match(study.REVIEW_GLOB))

    def test_earlier_pilot_is_ungraded(self):
        d,old,failure,repair = self.history()
        study.restart_identity(d,old,failure,repair)
        for flag in ("pilot_verified","delivery_admission"):
            f = deepcopy(failure)
            f["dispositions"][flag] = True
            with self.assertRaises((ValueError,RuntimeError)):
                study.restart_identity(d,old,f,repair)

    def test_missing_clock_proof(self):
        d,old,failure,repair = self.history()
        repair["verification"]["retained_histories"] = 39
        with self.assertRaises((ValueError,RuntimeError)):
            study.restart_identity(d,old,failure,repair)

    def test_fixed_policy_and_schedule(self):
        d,old,failure,repair = self.history()
        for key in ("seed","standing","trigger","delivery","rule","combined_rule","budget","slots"):
            with self.assertRaises((ValueError,RuntimeError)):
                study.restart_identity(dict(d,**{key:None}),old,failure,repair)

class RepeatedStanding(TestCase):
    @classmethod
    def setUpClass(cls):
        import json
        pins = study.design()["restart"]["pins"]
        cls.history = {k:json.loads((study.ROOT/p["path"]).read_bytes()) for k,p in pins.items()}
        cls.turns = cls.history["lead_result"]["decision"]["turns"]
        records = cls.history["lead_result"]["observations"]
        cls.records = {role:records[role] for role in ("first","second")}

    def test_two_ways_to_count_prior_stands(self):
        from check_creature_front_response import count_unchanged
        d = study.unchanged_standing(self.turns)
        self.assertEqual(d, count_unchanged(self.records))
        self.assertTrue(d["repeated"])
        self.assertEqual([r["stood"] for r in d["by_pose"]], [0,0,0,8,8])

    def test_both_unchanged_copies_required(self):
        from check_creature_front_response import count_unchanged
        for pose in (7,8):
            turns = deepcopy(self.turns)
            record = next(q for q in turns if q["pose"]==pose)
            label = record["unchanged"].pop()
            rows = deepcopy(self.records)
            entry, = [q for v in rows.values() for q in v if q["cell_id"]==label]
            entry["vetoes"] = ["joint"]
            decision = study.unchanged_standing(turns)
            self.assertFalse(decision["repeated"])
            self.assertEqual(decision["rear_stands"],15)
            self.assertEqual(decision, count_unchanged(rows))
            entry["vetoes"] = []
            entry["standing"]["windows"]["7200"]["supported"]["terminal"] = 299
            self.assertEqual(decision, count_unchanged(rows))

    def test_incomplete_and_duplicated_standing_orders(self):
        from check_creature_front_response import count_unchanged
        with self.assertRaises((ValueError,RuntimeError)):
            count_unchanged({"first":self.records["first"]})
        for entries in (self.turns[1:], [self.turns[0],*self.turns[:-1]]):
            with self.assertRaises((ValueError,RuntimeError)):
                study.unchanged_standing(entries)
        entries = deepcopy(self.turns)
        row = next(q for q in entries if q["pose"]==8)
        row["unchanged"][1] = row["unchanged"][0]
        with self.assertRaises((ValueError,RuntimeError)):
            study.unchanged_standing(entries)

    def test_confirmation_keeps_its_arms_and_rule(self):
        d = study.design()
        for key in ("standing","slots","seed","action","budget","delivery","prefix","test_batch"):
            with self.assertRaises((ValueError,RuntimeError)):
                study.keep_standing_question(dict(d,**{key:None}),self.history)
        with self.assertRaises((ValueError,RuntimeError)):
            study.keep_standing_question(dict(d,confirmation=dict(d["confirmation"],required=15)),self.history)
        self.assertFalse(Path("sdk2-front-response-review-route-v2-verification-x").match(study.REVIEW_GLOB))

    def test_censored_comparison_cannot_count(self):
        d = study.design()
        study.require_interruption(d, self.history)
        f = self.history["expired_failure"]
        for k,v in (("graded",80),("timeout",False),("complete_captures",172),("scientific_miss",True)):
            altered = dict(self.history, expired_failure=dict(f, decision=dict(f["decision"], **{k:v})))
            with self.assertRaises((ValueError,RuntimeError)):
                study.require_interruption(d, altered)
        for k in ("confirmed_gain","count_as_scientific_miss"):
            altered = dict(self.history, expired_failure=dict(f, **{k:True}))
            with self.assertRaises((ValueError,RuntimeError)):
                study.require_interruption(d, altered)

    def test_changed_time_limits_only(self):
        d = study.design()
        before = self.history["expired_design"]["budget"]
        study.fixed_budget(d["budget"], before)
        for name in d["budget"]:
            with self.assertRaises((ValueError,RuntimeError)):
                study.fixed_budget(dict(d["budget"], **{name:None}), before)
        with self.assertRaises((ValueError,RuntimeError)):
            study.fixed_budget(before, before)
        for key in ("poses","confirmation","standing","slots","seed","trigger","delivery","vetoes","action","rule"):
            with self.assertRaises((ValueError,RuntimeError)):
                study.require_interruption(dict(d, **{key:None}), self.history)

    def test_worker_and_reader_ceilings(self):
        for role in study.ROLES:
            c = study.declaration(role)
            for key in ("maximum_worker_wall_seconds","maximum_reader_wall_seconds"):
                self.assertEqual(c[key],10800)
                without = c.copy()
                del without[key]
                with self.assertRaises((ValueError,RuntimeError)):
                    study.validates_capture(without)
                for changed in (False,3600,7200,10799,10800.0,10801,14400):
                    with self.assertRaises((ValueError,RuntimeError)):
                        study.validates_capture(dict(c, **{key:changed}))
            self.assertEqual(c["decision"]["budget"]["independent_s"],14400)

    def test_refuse_interrupted_identities(self):
        d = study.design()
        self.assertFalse(Path("sdk2-front-response-review-route-v3-verification-x").match(study.REVIEW_GLOB))
        for role in study.ROLES:
            k = "expired_" + role
            with self.assertRaises((ValueError,RuntimeError)):
                study.require_interruption(d, dict(self.history, **{k:study.declaration(role)}))
            with self.assertRaises((ValueError,RuntimeError)):
                study.validate(self.history[k])
