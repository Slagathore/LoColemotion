"""Disjoint replay jobs, ordered reduction, and digest/authority refusals."""
from copy import deepcopy
import math
import time
import unittest
from unittest.mock import patch

import creature_post_worker as pool


class PostWorker(unittest.TestCase):
    def setUp(self):
        self.source = {"attempt_id":"a", "worker_sha256":"00", "contract_sha256":"11"}
        self.groups = [dict(batch_id=f"batch_{i:03d}", cell_indices=[2*i,2*i+1]) for i in range(5)]
        self.reports = []
        for group in self.groups:
            report = dict(ok=True, synthetic=False, reader_world_build_count=0, gpu_worlds=2,
                          metrics=[0.,-0.],controller_rows_replayed=8,native_rows_verified=40,
                          **dict.fromkeys(pool.NO_AUTHORITY, False))
            self.reports.append(dict(group, audit=report))
        self.parts = [dict(binding=deepcopy(self.source), indices=ids, contained=True,
                      reports=[deepcopy(self.reports[i]) for i in ids]) for ids in ([0,2,4],[1,3])]

    def merged(self):
        return pool.arrange(self.parts, self.groups, self.source, 4)

    def refuse(self):
        with self.assertRaises(ValueError):
            self.merged()

    def test_ordered_merge(self):
        self.assertTrue(pool.same_bits(self.reports, self.merged()))
        self.reports[1]["audit"]["metrics"][1] = 0.
        self.assertFalse(pool.same_bits(self.reports, self.merged()))

    def test_slots(self):
        self.assertEqual(pool.slots(2), [[0],[1]])
        self.assertEqual(pool.slots(5), [[0,2,4],[1,3]])
        for n in (0,1,2.,True):
            with self.assertRaises(ValueError):
                pool.slots(n)

    def test_incomplete(self):
        self.parts.pop()
        self.refuse()

    def test_truncation(self):
        self.parts[0]["reports"].pop()
        self.refuse()

    def test_duplicate(self):
        self.parts[1]["reports"][1] = self.parts[1]["reports"][0]
        self.refuse()

    def test_order(self):
        self.parts[1]["indices"].reverse()
        self.refuse()

    def test_permutation(self):
        self.parts[0]["reports"][0]["cell_indices"].reverse()
        self.refuse()

    def test_crossed(self):
        for key in self.source:
            with self.subTest(key=key):
                self.parts[1]["binding"] = dict(self.source, **{key:"other"})
                self.refuse()

    def test_containment(self):
        self.parts[1]["contained"] = False
        self.refuse()

    def test_authority(self):
        row = self.parts[0]["reports"][2]["audit"]
        for key in pool.NO_AUTHORITY:
            row[key] = True
            self.refuse()
            row[key] = False

    def test_denominator(self):
        row = self.parts[1]["reports"][0]["audit"]
        for k in ("gpu_worlds", "controller_rows_replayed", "native_rows_verified"):
            row[k] += 1
            self.refuse()
            row[k] -= 1

    def test_invalid(self):
        row = self.parts[0]["reports"][0]["audit"]
        for k in ("ok","synthetic","reader_world_build_count"):
            prior = row[k]
            row[k] = not prior
            self.refuse()
            row[k] = prior

    def test_nonfinite(self):
        self.parts[1]["reports"][1]["audit"]["metrics"][1] = math.nan
        self.refuse()

    def test_deadline(self):
        now = time.monotonic()
        self.assertGreater(pool.remaining(now+15.),0.)
        for end in (now-1., math.nan, math.inf):
            with self.assertRaises(ValueError):
                pool.remaining(end)

    def test_wrong_study(self):
        self.assertFalse(pool.check_contract({}))
        with self.assertRaises(ValueError):
            pool.check_contract(dict(study="stand_v1", post_worker={"width":2}))

    def test_declared(self):
        for ghost in (True,False):
            doc = pool.read(pool.HERE/((pool.ROUTE if ghost else pool.MAIN)+".json"))
            self.assertTrue(pool.check_contract(doc))
            for k, value in (("width",3), ("serial_reference",not ghost),
                             ("protocol_sha256","0"*64), ("assignment","sequential")):
                bad = deepcopy(doc)
                bad["post_worker"][k] = value
                with self.assertRaises(ValueError):
                    pool.check_contract(bad)

    def test_failed_peer(self):
        from threading import Barrier, Event
        barrier, finished = Barrier(2), Event()
        def fake(command, leaf, timeout, env):
            barrier.wait(timeout=10)
            if leaf.name.endswith("-0"):
                raise RuntimeError("Broken leaf")
            finished.set()
        with patch.object(pool, "invoke", fake), patch.object(pool, "check_contract", return_value=True), \
                patch.object(pool, "sha", return_value="0"*64):
            with self.assertRaisesRegex(RuntimeError, "Broken leaf"):
                pool.launch([],pool.HERE,dict(mode="development_discovery",maximum_reader_wall_seconds=30),
                            pool.HERE,pool.PROGRAM,{})
        self.assertTrue(finished.is_set())

    def test_transfer(self):
        root = pool.HERE
        cmd = pool.args(pool.PROGRAM,pool.HERE,root,0)
        def fixture(path):
            if path.name == "cleanup.json":
                return {"ok":True}
            if path.name == "leaf.json":
                slot = int(path.parent.name[-1])
                return {"command":pool.args(pool.PROGRAM,pool.HERE,root,slot)}
            raise AssertionError(path)
        with patch.object(pool,"signature",return_value=(dict(outer_steps=4),self.groups,self.source)), \
                patch.object(pool,"read",side_effect=fixture), \
                patch.object(pool,"validate_cleanup") as cleanup, \
                patch.object(pool.Path,"read_bytes",return_value=b"{}"):
            with self.assertRaisesRegex(ValueError,"Report transfer changed"):
                pool.receive(root,"wrong",pool.PROGRAM,pool.HERE)
            self.assertEqual(cleanup.call_count,2)
            cleanup.side_effect = ValueError("Invalid cleanup")
            with self.assertRaisesRegex(ValueError,"Invalid cleanup"):
                pool.receive(root,"wrong",pool.PROGRAM,pool.HERE)
            cleanup.side_effect = None
            with patch.object(pool,"read",return_value={"command":cmd+["extra"]}):
                with self.assertRaisesRegex(ValueError,"invocation differs"):
                    pool.receive(root,"wrong",pool.PROGRAM,pool.HERE)
