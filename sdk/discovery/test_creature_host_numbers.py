"""Transport guard tests. All input and resolver records here are synthetic."""
from copy import deepcopy
import math
import unittest

import creature_host_numbers as codec
from creature_cap_contract import word, bits


def sample():
    packets, expected = [], []
    ids = [str(k) for k in range(8)]
    for n in ("first","second"):
        source, earlier = [], []
        for k,key in enumerate(ids):
            x = (k+1)/128
            source.append(dict(actuator_id=key, maximum_impulse_nms=x))
            seen = math.nextafter(x,0.) if k<3 else x
            earlier.append(dict(actuator_id=key, nominal=x,
                                actual=dict(godot_jolt=dict(parsed_hex=word(seen)))))
        shape = dict(ordered_actuator_ids=ids,morphology_spec=dict(actuators=source))
        row = dict(host_target_velocity_rad_s=-0.)
        packets.append(dict(host="godot_jolt", name=n, morphology=shape,
                    frames=[dict(ordered_commands=[row]*8)]*8,
                    target_bits=[[bits(-0.)]*8 for _ in range(8)]))
        expected.append(dict(body=n, commands=earlier))
    results = {}
    for name in ("decimal","exact"):
        rows = []
        for item,old in zip(packets,expected,strict=True):
            report = codec.tagged(item)
            caps = {}
            for r,pr in zip(report["morphology"]["morphology_spec"]["actuators"],
                            old["commands"],strict=True):
                if name=="decimal":
                    r["maximum_impulse_nms"]={codec.TAG:pr["actual"]["godot_jolt"]["parsed_hex"]}
                caps[r["actuator_id"]]=deepcopy(r["maximum_impulse_nms"])
            rows.append(dict(name=item["name"], imported=report,
                 resolver=dict(codec.tagged(codec.RESOLVER),maximum_impulse_by_actuator_id=caps),
                 target_bits=deepcopy(item["target_bits"])))
        results[name]=dict(rows=rows,arm=name,worlds=0,steps=0,engine="4.7.stable",
                           refusals=12,positive_words=4)
    return packets,expected,results


class Numbers(unittest.TestCase):
    def setUp(self):
        self.p,self.b,self.r=sample()
        self.a=self.r["exact"]["rows"][0]

    def grade(self):
        return codec.grade(self.p,self.b,self.r)

    def refuse(self):
        with self.assertRaises(ValueError):
            self.grade()

    def test_complete(self):
        q=self.grade()
        self.assertTrue(q["met_criterion"])
        self.assertEqual(sum(len(r["changes"]) for r in q["arms"]["decimal"]),6)
        self.assertFalse(q["physical_acceptance_authority"])

    def test_reserved(self):
        for v in ({codec.TAG:"0000000000000000"}, {4:True}, [], [2**53], (1,), math.inf, math.nan):
            if v==[]:
                self.assertEqual(codec.tagged(v),[])
                continue
            with self.assertRaises(ValueError):
                codec.tagged(v)

    def test_strict(self):
        for x in ("", "0"*15, "0"*17, "A"*16, "x"*16, word(math.nan), word(math.inf), True):
            with self.assertRaises(ValueError):
                codec.numeric({codec.TAG:x})

    def test_words(self):
        for x in (0., -0., 3.25, -1.25, 2**-1074, 2**53-1):
            self.assertEqual(codec.numeric(codec.tagged(x)),word(float(x)))

    def test_drift(self):
        self.a["imported"]["name"]="second"
        self.refuse()

    def test_missing(self):
        self.r["decimal"]["rows"].pop()
        self.refuse()

    def test_crossed(self):
        self.r["exact"]["rows"].reverse()
        self.refuse()

    def test_one_word(self):
        self.a["imported"]["frames"][3]["ordered_commands"][6]["host_target_velocity_rad_s"]=codec.tagged(0.)
        x=self.grade()
        self.assertFalse(x["met_criterion"])
        self.assertEqual(x["arms"]["exact"][0]["input_misses"],1)

    def test_projection(self):
        self.a["target_bits"][1][2]=bits(0.)
        self.assertFalse(self.grade()["met_criterion"])

    def test_resolver(self):
        self.a["resolver"]["maximum_impulse_by_actuator_id"]["0"]=codec.tagged(1.)
        self.assertFalse(self.grade()["met_criterion"])

    def test_prior(self):
        self.r["decimal"]["rows"] = self.r["exact"]["rows"]
        self.assertFalse(self.grade()["met_criterion"])

    def test_counts(self):
        self.r["exact"]["refusals"]=11
        self.refuse()

    def test_authority(self):
        self.a["resolver"]["physical_acceptance_authority"]=True
        self.refuse()

    def test_actuator_order(self):
        self.a["imported"]["morphology"]["ordered_actuator_ids"].reverse()
        self.refuse()

class Identity(unittest.TestCase):
    def setUp(self):
        self.p,self.b,self.r=sample()
        self.banners={"decimal":codec.BANNER,"exact":codec.BANNER}
        for r in self.r.values():
            r.update(engine="4.7-stable (official)",version=dict(codec.VERSION))

    def read(self):
        return codec.grade_release(self.p,self.b,self.r,self.banners)

    def test_new_pair(self):
        self.assertTrue(self.read()["met_criterion"])

    def test_old_refusal(self):
        with self.assertRaisesRegex(ValueError,"Ingestion controls or runtime"):
            codec.grade(self.p,self.b,self.r)

    def test_image_build(self):
        for key,bad in (("build","custom"),("status","rc"),("hash","5b4e0cb0f"),("minor",6),
                        ("patch",1),("major",3),("hex",0x0407),("string","4.7.stable")):
            self.r["decimal"]["version"]=dict(codec.VERSION,**{key:bad})
            with self.assertRaises(ValueError):self.read()

    def test_changed_display(self):
        self.r["exact"]["engine"]="4.7.stable"
        with self.assertRaises(ValueError):self.read()

    def test_integer_types(self):
        for value in (False,0.,None,"0"):
            self.r["exact"]["version"]["patch"]=value
            with self.assertRaises(ValueError):self.read()

    def test_unbound(self):
        for field in codec.VERSION:
            self.r["decimal"]["version"]={k:v for k,v in codec.VERSION.items() if field!=k}
            with self.assertRaises(ValueError):self.read()

    def test_banner_drift(self):
        self.banners["decimal"]=codec.BANNER.replace("official","custom")
        with self.assertRaises(ValueError):self.read()

    def test_missing_banner(self):
        self.banners.pop("decimal")
        with self.assertRaises(ValueError):self.read()

    def test_no_numerical_waiver(self):
        self.r["exact"]["rows"][1]["target_bits"][0][2]=bits(0.)
        self.assertFalse(self.read()["met_criterion"])
