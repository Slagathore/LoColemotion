"""Verify schedule arithmetic, refusal cases, and public resolver parity without physics."""
import copy
import json
import os
from pathlib import Path
import unittest
from contextlib import ExitStack
from unittest.mock import patch
import mujoco

import creature_batch as base
import creature_gait_action as g
import test_creature_batch as fixtures


class GaitChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core_path = Path(os.environ["QUADRUPED_TEST_CORE"])
        if fixtures.sha(cls.core_path) != fixtures.expected_test_core():
            raise ValueError("Gait core binding")
        cls.core = base.bridge.LocomotionCore(cls.core_path)
        cls.template = fixtures.fixture_methods._fixture(cls.core)["provider_request"]["state"]
        cls.profiles = json.loads((fixtures.ROOT/"sdk/discovery/creature_breadth_v1.json").read_bytes())["population_spec"]["profiles"]

    def setUp(self):
        trap = ExitStack()
        self.addCleanup(trap.close)
        for name in ("MjModel","MjData","mj_step","mj_step1","mj_step2","mj_forward"):
            trap.enter_context(patch.object(mujoco,name,side_effect=AssertionError("Physics in gait checks")))
        self.wave = dict(zip(g.PARAMETERS,(348,66,96,1700),strict=True))
        self.gait = dict(self.profiles[-1],id="wave_control",schedule=self.wave)
        self.cells = [dict(cell_id="schedule_test_"+str(i),descriptor=fixtures.S169,profile=p)
                      for i,p in enumerate((self.profiles[0],self.profiles[-1],self.gait))]

    def get(self, cls=g.GaitBatch, cells=None):
        obj = cls(self.core, self.cells if cells is None else cells, seed=1061183)
        self.addCleanup(obj.close)
        return obj

    def observe(self, batch, step, support=True):
        return [fixtures.observation(c,fixtures.fixture(c.creature,self.template),step,support)
                for c in batch.controllers]

    def request(self):
        b = self.get()
        return b.step(self.observe(b,0))[-1]["resolution_request"]["provider_request"]

    def test_clock_has_exact_zero_delta(self):
        for step in range(720):
            self.assertEqual(g.wave_delta(step,g.CLOCK), [0.]*8)

    def test_periodic_and_separated(self):
        wave = g.schedule(self.wave)
        for k in range(wave[0]):
            self.assertLessEqual(sum(g.shape(k,wave,limb)[1]>0 for limb in g.ORDER),1)
            for limb in g.ORDER:
                self.assertEqual(g.shape(k,wave,limb),g.shape(k+wave[0],wave,limb))
            self.assertLessEqual(max(map(abs,g.wave_delta(k,wave))),.25)

    def test_legacy_canonical_phase(self):
        for t,limb in enumerate(("rear_left","front_left","rear_right","front_right")):
            self.assertAlmostEqual(g.shape(t*90,g.CLOCK,limb)[0],-.30)
            self.assertAlmostEqual(g.shape(t*90+36,g.CLOCK,limb)[1],1.835)
            self.assertEqual(g.shape(t*90+72,g.CLOCK,limb),(.30,0.))

    def test_bounds_clock_and_overlap(self):
        for field,values in zip(g.PARAMETERS,((335,385,359,True),(0,53,83,72.),(71,109,False),(1449,1951,float("nan"))),strict=True):
            for v in values:
                with self.subTest(field=field,value=v),self.assertRaises(ValueError):
                    g.schedule(dict(self.wave,**{field:v}))
        for bad in (dict(self.wave,period_steps=336,swing_steps=82),dict(self.wave,foo=0),{},None):
            with self.assertRaises(ValueError):
                g.schedule(bad)
        for step in (-1,None,True,.25):
            with self.assertRaises(ValueError):
                g.wave_delta(step,g.CLOCK)

    def test_wrong_profile(self):
        for key,value in (("id","baseline"),("factor",None),("schedule",None),
                          ("ordered_coefficients",[.3]*8),("hidden_label","nominal")):
            with self.subTest(k=key),self.assertRaises(ValueError):
                g.candidate(dict(self.gait,**{key:value}))

    def test_known_controls_unchanged(self):
        a,b = self.get(base.CreatureBatch,self.cells[:2]),self.get()
        for k,support in enumerate((True,False,None,True)):
            packets = self.observe(b,k,support)
            fixtures.assert_bits(self,a.step(packets[:2]),b.step(packets)[:2])

    def test_actual_batch_scalar_and_limits(self):
        b = self.get()
        separate = [self.get(g.GaitCell,row) for row in self.cells]
        seen = set()
        previous = [0.]*8
        for k in range(18):
            packets = self.observe(b,k)
            expected = [cell.step(o) for cell,o in zip(separate,packets,strict=True)]
            actual = b.step(packets)
            fixtures.assert_bits(self,expected,actual)
            z = actual[-1]
            request = z["resolution_request"]["provider_request"]
            response = z["resolution_request"]["provider_response"]
            self.assertEqual(response["provenance"]["provider_id"],g.PROVIDER)
            self.assertEqual(request["safety_envelope"]["ordered_actuator_limits"][0]["maximum_slew_per_step_rad_s"],.02)
            for i,r in enumerate(z["resolution"]["ordered_commands"]):
                if z["resolution"]["fallback_reason"]=="none":
                    seen.add("applied")
                    applied = r["applied_correction_rad_s"]
                    self.assertLessEqual(abs(applied),.25)
                    self.assertLessEqual(abs(applied-previous[i]),.02000000000001)
                    if abs(applied-previous[i])>=.0199999999:
                        seen.add("slew")
                    previous[i]=applied
                else:
                    self.assertEqual(z["resolution"]["fallback_reason"],"safe_no_actuation")
                    previous[i]=0.
        self.assertEqual(seen,{"applied","slew"})

    def test_nonzero_delta_on_zero_target(self):
        packet = self.request()
        r = packet["deterministic_baseline"]["ordered_commands"]
        for row in r:
            row["combined_canonical_target_velocity_rad_s"]=0.
        packet["command"].update(valid_from_step=48,valid_through_step=48)
        packet["state"]["semantic_step"]=48
        output = g.propose(self.core,packet,self.gait)
        values = [x["canonical_velocity_delta_rad_s"] for x in output["ordered_corrections"]]
        self.assertEqual(values,g.wave_delta(48,g.schedule(self.wave)))
        self.assertTrue(any(values))

    def test_command_model_or_order_drift(self):
        packet = self.request()
        for part,key,value in ((None,"expected_model_sha256","bad"),(None,"provider_id","unknown"),
                  ("command","phase_progression_mode","contact_gated"),("command","valid_through_step",800),
                  ("command","desired_heading_rad",.01),("provider_memory","provider_id","crossed")):
            z = copy.deepcopy(packet)
            (z if part is None else z[part])[key]=value
            with self.subTest(field=key),self.assertRaises(ValueError):
                g.propose(self.core,z,self.gait)
        packet["deterministic_baseline"]["ordered_commands"].reverse()
        with self.assertRaises(ValueError):
            g.propose(self.core,packet,self.gait)

    def test_changed_envelope(self):
        packet = self.request()
        packet["safety_envelope"]["ordered_actuator_limits"][0]["maximum_slew_per_step_rad_s"]=.021
        with self.assertRaises(ValueError):
            g.propose(self.core,packet,self.gait)

    def test_failed_cell_does_not_advance_others(self):
        b = self.get()
        before = fixtures.memories(b)
        with patch.object(g,"propose",side_effect=ValueError("reject")),self.assertRaises(ValueError):
            b.step(self.observe(b,0))
        fixtures.assert_bits(self,before,fixtures.memories(b))


if __name__=="__main__":
    unittest.main()
