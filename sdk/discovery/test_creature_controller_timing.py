"""Counterbalance and actuator path controls without a native world."""
import copy
import json
import unittest
from types import SimpleNamespace

import creature_controller_timing as trial


class ControllerTimingTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((trial.HERE/trial.file("a1")).read_bytes())
        self.t={k:dict(controller=100,worker=100,owner=100) if k[0]=="a"
                else dict(controller=90,worker=95,owner=97) for k in trial.TRIALS[1:]}

    def test_all_arms(self):
        for arm in trial.TRIALS:
            trial.validate(json.loads((trial.HERE/trial.file(arm)).read_bytes()))

    def test_exact_gate(self):
        self.assertTrue(trial.judge(self.t,True)["signal"])
        self.assertFalse(trial.judge(self.t,False)["signal"])

    def test_metric_loss(self):
        for metric in ("controller","worker","owner"):
            t=copy.deepcopy(self.t)
            t["b2"][metric]+=.01
            self.assertFalse(trial.judge(t,True)["signal"])

    def test_order(self):
        with self.assertRaises(ValueError):
            trial.judge(dict(reversed(self.t.items())),True)

    def test_missing_horizon(self):
        self.c["outer_steps"]-=1
        with self.assertRaises(ValueError):
            trial.validate(self.c)

    def test_full_capture(self):
        self.c["retain_planning_state"]=False
        with self.assertRaises(ValueError):
            trial.validate(self.c)

    def test_crossed_arm(self):
        self.c["timing_trial"]="b1"
        with self.assertRaises(ValueError):
            trial.validate(self.c)

    def test_ownership(self):
        import creature_native as native
        host=SimpleNamespace(copy=copy)
        for t in trial.TRIALS:
            with trial.activate(t,host):
                self.assertIs(host.copy,native.copy)
            self.assertIs(host.copy,copy)
            self.assertIs(native.copy,copy)

    def test_broken_activation(self):
        import actuation_recovery_mechanics as mechanics
        before=mechanics.np
        host=SimpleNamespace(copy=copy)
        with self.assertRaisesRegex(RuntimeError,"interrupted"):
            with trial.activate("b1",host):
                raise RuntimeError("interrupted")
        self.assertIs(mechanics.np,before)
        self.assertIs(host.copy,copy)

    def test_unseen_trial(self):
        with self.assertRaises(ValueError):
            trial.arm("b3")
