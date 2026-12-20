"""Synthetic controls for compiler admission. No kernel or model is constructed."""
import os
from pathlib import Path
import sys
import unittest

import creature_compile_permit as protocol


class CompilerPermit(unittest.TestCase):
    def setUp(self):
        self.request=dict(pid=12,parent=11,permit=10,role="test",creation_filetime=102,plan="test")
        self.members=[dict(pid=k,parent=k-1,creation_filetime=90+k,exact_member=True) for k in (10,11,12)]

    def test_nested_path(self):
        self.assertEqual(protocol.check_chain(self.request,self.members,10),[12,11,10])

    def test_direct_path(self):
        rows=self.members.copy()
        rows[2]=dict(rows[2],parent=10)
        self.assertEqual(protocol.check_chain(dict(self.request,parent=10),rows,10),[12,10])

    def test_expired_or_crossed_leaf(self):
        for updates in (dict(pid=10),dict(pid=13),dict(pid=True),dict(parent=10),
                        dict(creation_filetime=101),dict(permit=11)):
            with self.assertRaises(ValueError):
                protocol.check_chain(dict(self.request,**updates),self.members,10)

    def test_missing_ancestor(self):
        for k in range(3):
            with self.assertRaises(ValueError):
                protocol.check_chain(self.request,self.members[:k]+self.members[k+1:],10)

    def test_crossed_job(self):
        for k in range(3):
            rows=self.members.copy()
            rows[k]=dict(rows[k],exact_member=False)
            with self.assertRaises(ValueError):
                protocol.check_chain(self.request,rows,10)

    def test_replaced_parent(self):
        rows=self.members.copy()
        rows[1]=dict(rows[1],creation_filetime=103)
        with self.assertRaises(ValueError):
            protocol.check_chain(self.request,rows,10)

    def test_repeated_identity(self):
        with self.assertRaises(ValueError):
            protocol.check_chain(self.request,self.members+[self.members[0]],10)

    def test_cycle(self):
        rows=self.members.copy()
        rows[1]=dict(rows[1],parent=11)
        with self.assertRaises(ValueError):
            protocol.check_chain(self.request,rows,10)

    def test_refuse_relative_folders(self):
        with self.assertRaises(ValueError):
            protocol.run_child([],Path("."),60,{},"test","test")

    def test_live_inert_leaf(self):
        base=Path(os.environ["EXPLORER_TEST_OUTPUT"]).resolve(strict=True)
        stage=base/"compiler-inert-leaf"
        env=dict(PYTHONPATH=os.environ["PYTHONPATH"],PYTHONIOENCODING="utf-8")
        inert=("import creature_compile_permit as p,sys; "
               "p.await_attestation(p.Path(sys.argv[1]),'probe','no-compiler'); "
               "assert 'mujoco_warp' not in sys.modules")
        protocol.run_child([sys.executable,"-B","-c",inert,str(stage)],stage,60,env,"probe","no-compiler")
        proof=protocol.read(stage/"attestation.json")
        identity=protocol.read(stage/"request.json")
        permit=int((stage/"contained.permit").read_text())
        self.assertEqual(proof["request"],identity)
        self.assertEqual(proof["path"],protocol.check_chain(identity,proof["members"],permit))
        self.assertEqual(proof["path"][:2],[identity["pid"],identity["parent"]])
        self.assertEqual(proof["path"][-1],permit)
        self.assertTrue(protocol.read(stage/"cleanup.json")["ok"])
        with self.assertRaises(ValueError):
            protocol.run_child([],stage,60,env,"probe","no-compiler")


if __name__=="__main__":
    unittest.main()
