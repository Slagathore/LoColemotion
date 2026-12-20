"""Control correctness, accounting and fail-closed behavior. No CUDA worlds."""
import copy
import json
import unittest
import numpy as np

import creature_packed_readback as p


class PackedChecks(unittest.TestCase):
    def timing(self):
        return {key:dict(worker=9. if key[0]=="b" else 10.,owner=19. if key[0]=="b" else 20.)
                for key in p.TRIALS[1:]}

    def journal(self):
        names = ["ctrl","qpos","qvel","time"]
        return dict(fields=[dict(path=k,bytes=16) for k in names],
                    transfer=dict(paths=names,step=1,layout_only=False,groups=1,bytes=64))

    def test_contracts(self):
        for key in p.TRIALS:
            c = json.loads((p.HERE/p.file(key)).read_bytes())
            p.validate(c)
            self.assertEqual(p.enabled(c),key in ("b1","b2","route"))
            with self.assertRaises(ValueError):
                p.validate(dict(c,outer_steps=1))

    def test_input_drift(self):
        c = json.loads((p.HERE/p.ROUTE).read_bytes())
        c["initial_lateral_velocities_m_s"][0] += .001
        with self.assertRaises(ValueError):
            p.validate(c)

    def test_unknown(self):
        with self.assertRaises(ValueError):
            p.file("a3")

    def test_journal(self):
        v = self.journal()
        self.assertEqual(p.validate_transfer(v,1),dict(fields=v["fields"]))
        with self.assertRaises(ValueError):
            p.validate_transfer(v,0)

    def test_conditional(self):
        for name in ("efc.J","efc.J_rowadr","contact.efc_address","island_dofadr","tree_island"):
            self.assertFalse(p.stable(name))
        self.assertTrue(p.stable("time"))

    def test_accounting(self):
        for key,value in (("paths",["time","time"]),("step",0),("bytes",63),("groups",4),
                          ("paths",["absent","ctrl","qpos","qvel","time"])):
            r = self.journal()
            r["transfer"][key] = value
            with self.assertRaises(ValueError):
                p.validate_transfer(r,1)

    def test_missing_or_invalid_layout(self):
        for data in ({},{"x":np.empty(0)}):
            with self.assertRaises(ValueError):
                p.metadata(data)
        with self.assertRaises(ValueError):
            p.Buffers().begin(None,1)

    def test_no_stale_or_crossed_intervals(self):
        buffers = p.Buffers()
        with self.assertRaises(ValueError):
            buffers.begin(None,2)
        lease = buffers.begin(None,0)
        with self.assertRaises(ValueError):
            buffers.finish(None,lease,0)
        with self.assertRaises(ValueError):
            buffers.begin(None,0)

    def test_owned_copy(self):
        from creature_readback import PreparedReadback,_HostArray
        raw = np.array([1.,2.,3.])
        with PreparedReadback(None) as lease:
            lease.prefetched = {"v":raw}
            view = _HostArray(lease,"v",raw).numpy()
            raw.fill(42)
            self.assertFalse(view.flags.writeable)
            self.assertEqual(view.tolist(),[1.,2.,3.])
            self.assertEqual(lease.prefetched,{})

    def test_cuda_lease_reuse_without_worlds(self):
        # Exercise live contiguous multidimensional and vector transfers.
        # There is no simulator, model, command or solver in this control.
        from dataclasses import dataclass
        import warp as wp

        @dataclass
        class Packet:
            qpos: object
            qvel: object
            ctrl: object
            time: object
            vectors: object
            ids: object

        wp.init()
        buffers = p.Buffers()
        specs = [((2,15),np.float32,wp.float32), ((2,14),np.float32,wp.float32),
                 ((2,8),np.float32,wp.float32), ((2,),np.float32,wp.float32),
                 ((2,4,3),np.float32,wp.vec3), ((2,3),np.int32,wp.int32)]
        raw = [np.arange(np.prod(shape),dtype=dtype).reshape(shape) for shape,dtype,_ in specs]
        device = [wp.array(arr,dtype=kind,device="cuda:0") for arr,(_,_,kind) in zip(raw,specs,strict=True)]
        data = Packet(*device)
        retained = []
        for step in range(3):
            for arr,src,(_,_,kind) in zip(device,raw,specs,strict=True):
                wp.copy(arr,wp.array(src+100*step,dtype=kind,device="cpu"))
            with buffers.begin(data,step) as lease:
                current = [getattr(lease.data,key).numpy() for key in vars(data)]
            transfer = buffers.finish(data,lease,step)
            p.validate_transfer(dict(transfer=transfer,**lease.report()),step)
            if step:
                self.assertEqual(transfer["groups"],3)
                self.assertEqual(len(transfer["paths"]),6)
            retained.append(current)
        for step,arrays in enumerate(retained):
            for src,actual in zip(raw,arrays,strict=True):
                self.assertEqual((actual.shape,actual.dtype),(src.shape,src.dtype))
                self.assertEqual(actual.tobytes(),(src+100*step).tobytes())

    def test_thresholds(self):
        times = self.timing()
        self.assertTrue(p.judge(times,True)["signal"])
        for trial in ("b1","b2"):
            for key in ("owner","worker"):
                v = copy.deepcopy(times)
                v[trial][key] += .001
                self.assertFalse(p.judge(v,True)["signal"])

    def test_fidelity(self):
        self.assertFalse(p.judge(self.timing(),False)["signal"])

    def test_time_and_order(self):
        cases = [self.timing(),dict(reversed(list(self.timing().items()))),{}]
        cases[0]["b2"]["worker"] = float("nan")
        for c in cases:
            with self.assertRaises(ValueError):
                p.judge(c,True)


if __name__ == "__main__":
    unittest.main()
