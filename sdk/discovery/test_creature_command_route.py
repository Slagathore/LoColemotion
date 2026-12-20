"""Synthetic route packets with explicit response mutations. No model construction."""
from copy import deepcopy
import math
import unittest
from unittest.mock import patch

import creature_command_observation as score
from creature_host_numbers import VERSION


def fixture(packet):
    """Data-format control only. Values are deliberately artificial."""
    key=packet["host"]
    cpu=key=="mujoco";rap=key=="rapier_parry"
    sm=packet["morphology"]["morphology_spec"]
    hips=sm["joints"];motors=sm["actuators"]
    rest=score.reference(packet);names=list(rest)
    observations=[];dt=score.rounded(1/120)
    data=dict(name=packet["name"],engine=key,cell_id=packet["cell_id"],native_steps=40 if cpu else 8,
              worlds=1,samples=observations,contact_stage=score.STAGES[score.HOSTS.index(key)])
    ranges=[[v["lower_limit_rad"],v["upper_limit_rad"]] for v in hips]
    if cpu:
        caps=[v["maximum_impulse_nms"]/(5*(1/600)) for v in motors]
        data.update(dt=1/600,bodies=["world",*names],geom_body=list(range(10)),version="3.11.0",
            gravity=[0,0,-9.8],integrator=3,ranges=[[-x,x] for x in caps],joint_ranges=ranges,
            gain=[10.]*8,forcelimited=[True]*8,ctrllimited=[False]*8,updates=[])
    elif rap:
        data.update(descriptor_sha256=packet["descriptor_sha256"],clock_bits=score.bits(dt),
            gravity=[0,-9.8,0],iterations=16,updates=[dict(applications=8,impulse_violations=0) for i in range(8)])
    else:
        data.update(backend="test_fixture",version=VERSION.copy(),gravity=9.8)
    for t in range(9):
        f=dict(tick=t)
        observations.append(f)
        targets=packet["target_bits"][t-1] if t else [0]*8
        joints=[.001*t]+[0.]*7
        vel=[0.,.001]+[0.]*12
        bodies=[dict(id=n,p=pos.copy(),q=[0,0,0,1],v=[0,0,-.001],w=[0,0,0]) for n,pos in rest.items()]
        if cpu:
            for row in bodies:
                x,y,z=row["p"]
                row.update(p=[x,-z,y],v=vel[:3],q=[1,0,0,0])
            q=[0,0,packet["height"],1,0,0,0]+joints
            f.update(segments=bodies,time_s=t/120,qpos=q,qvel=vel,contacts=[],ncon=0,warnings=[0]*8)
            if t==8:
                break
            for i in range(1,6):
                s=5*t+i
                after=q.copy()
                if i==5:
                    after[7]=.001*(t+1)
                data["updates"].append(dict(step=s,time_s=s/600,before_qpos=q,before_qvel=vel,
                    qpos=after,qvel=vel,contacts=[],ncon=0,warnings=[0]*8,ctrl=packet["targets"][t][:],
                    actuator_force_nm=[0.]*8,generalized=[0.]*14,sensors=[0.]*16))
                q=after
        elif rap:
            def axes(v):
                return dict(zip("xyzw" if len(v)==4 else "xyz",v,strict=True))
            items=[dict(body_id=p["id"],position_m=axes(p["p"]),orientation_xyzw=axes(p["q"]),
                    linear_velocity_m_s=axes(p["v"]),angular_velocity_rad_s=axes(p["w"])) for p in bodies]
            reported=[dict(body_id=p["id"],present=False) for p in bodies]
            joint_obs=[dict(joint_id=j["joint_id"],position_rad=v,velocity_rad_s=0.,
                    validity=dict(position=True,velocity=True)) for j,v in zip(hips,joints,strict=True)]
            actuators=[]
            for w,m in zip(targets,motors,strict=True):
                force=score.rounded(m["maximum_impulse_nms"]/dt)
                actuators.append(dict(id=m["actuator_id"],bits=w,force_bits=score.bits(force),
                       small_step_limit=score.rounded(force*dt)/16,impulse=0.))
            f.update(snapshot=dict(ordered_bodies=items,ordered_body_ground_contacts=reported),motors=actuators,
                     state=dict(semantic_step=t,ordered_joint_observations=joint_obs))
        else:
            for b in bodies:
                b.update(ground=False,count=0)
            hinges=[dict(id=m["joint_id"],angle=joints[i],rate=0.,enabled=True,velocity=targets[i],
                 cap=packet["godot_caps"][i],limits=[score.permitted_limit(-ranges[i][1],False),
                                                  score.permitted_limit(-ranges[i][0],True)])
                 for i,m in enumerate(motors)]
            f.update(segments=bodies,hinges=hinges,frame=7+t,delta=1/120)
    return data

class Response(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from creature_command_contract import PLAN, load, fresh_packets
        cls.packets=fresh_packets(load(PLAN),"1"*40)
        cls.base={p["cell_id"]:fixture(p) for p in cls.packets}

    def setUp(self):
        self.output=deepcopy(self.base)
        self.cpu=self.output["mujoco_0"]
        self.rap=self.output["rapier_parry_2"]
        self.gd=self.output["godot_jolt_0"]

    def read(self):
        return score.compare(self.packets,self.output)

    def test_complete(self):
        s=self.read()
        self.assertEqual((s["all_routes"],s["matches"],s["steps"],len(s["compared"])),(True,6,112,6))
        self.assertEqual(s["cases"]["godot_jolt_0"]["load"]["observed"],0)
        self.assertEqual(s["cases"]["rapier_parry_2"]["load"]["observed"],64)
        self.assertEqual(s["cases"]["mujoco_0"]["load"]["observed"],320)

    def test_population(self):
        self.output.pop("godot_jolt_2")
        with self.assertRaises(ValueError):
            self.read()

    def test_contact_stage(self):
        self.cpu["contact_stage"]=self.gd["contact_stage"]
        with self.assertRaises(ValueError):
            self.read()

    def test_cpu_state_join(self):
        self.cpu["updates"][7]["before_qpos"]=[0.]*15
        with self.assertRaises(ValueError):
            self.read()

    def test_cpu_interior(self):
        v=self.cpu["updates"]
        v[15]["qpos"]=[0.]*15
        v[15]["qpos"][7]=4.
        v[16]["before_qpos"]=v[15]["qpos"]
        self.assertIn("angle",self.read()["cases"]["mujoco_0"]["failed"])

    def test_cpu_force(self):
        v=self.cpu["updates"][9]
        v["actuator_force_nm"][3]=v["generalized"][9]=v["sensors"][6]=v["sensors"][7]=10.
        self.assertEqual(self.read()["cases"]["mujoco_0"]["failed"],{"force":[[10,3]]})

    def test_sensor(self):
        self.cpu["updates"][9]["sensors"][2]=1.
        with self.assertRaises(ValueError):
            self.read()

    def test_controls_readback(self):
        self.cpu["updates"][0]["ctrl"][0]+=.001
        self.gd["samples"][5]["hinges"][4]["velocity"]^=1
        self.rap["samples"][8]["motors"][1]["bits"]^=1
        r=self.read()
        self.assertEqual((r["matches"],len(r["shared_bodies"])),(3,0))
        self.assertEqual([v["failed"]["control"][0][0] for v in r["cases"].values() if not v["eligible"]],[1,8,5])

    def test_cpu_signed_zero(self):
        self.assertFalse(score.match64([-0.],[0.]))

    def test_jolt_no_impulse(self):
        self.gd["samples"][8]["hinges"][1]["cap"]+=1
        r=self.read()["cases"]["godot_jolt_0"]
        self.assertIn("motor_configuration",r["failed"])
        self.assertFalse(r["load"]["measured_impulse_available"])

    def test_jolt_frame(self):
        self.gd["samples"][5]["frame"]+=1
        with self.assertRaises(ValueError):
            self.read()

    def test_jolt_clipped(self):
        self.gd["samples"][0]["segments"][0]["count"]=64
        with self.assertRaises(ValueError):
            self.read()

    def test_limits_inward(self):
        for x in (-.99,-.72,.72,1.10,1.60):
            self.assertLessEqual(score.permitted_limit(x,True),x)
            self.assertGreaterEqual(score.permitted_limit(x,False),x)

    def test_rapier_impulse(self):
        v=self.rap["samples"][3]["motors"][0]
        v["impulse"]=math.nextafter(v["small_step_limit"],math.inf)
        self.assertIn("motor_impulse",self.read()["cases"]["rapier_parry_2"]["failed"])

    def test_rapier_named_joint(self):
        self.rap["samples"][8]["state"]["ordered_joint_observations"].reverse()
        with self.assertRaises(ValueError):
            self.read()

    def test_rapier_missing_late_update(self):
        self.rap["updates"].pop()
        with self.assertRaises(ValueError):
            self.read()

    def test_nonfinite(self):
        self.rap["samples"][4]["motors"][0]["impulse"]=math.nan
        with self.assertRaises(ValueError):
            self.read()

    def test_initial_lateral(self):
        self.gd["samples"][0]["segments"][-1]["v"][2]=.001
        self.assertIn("initial_v",self.read()["cases"]["godot_jolt_0"]["failed"])

    def test_no_response(self):
        for row in self.gd["samples"]:
            for j in row["hinges"]:
                j["angle"]=0.
        self.assertIn("no_joint_response",self.read()["cases"]["godot_jolt_0"]["failed"])

    def test_ground(self):
        self.gd["samples"][4]["segments"][0].update(ground=True,count=1)
        s=self.read()
        self.assertEqual(s["cases"]["godot_jolt_0"]["first_ground_tick"],4)
        self.assertEqual([q["first"]["ground"] for q in s["compared"] if "godot_jolt_0"==q["right"]],[4,4])

class RouteControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import creature_command_contract as route
        cls.route=route
        cls.plan=route.load(route.PLAN)
        cls.packets=route.fresh_packets(cls.plan,"2"*40)

    def test_gate_population(self):
        self.route.validate_plan(self.plan)
        self.assertEqual(sum(n for _,_,n in self.route.GATES),177)
        self.assertEqual([(p["host"],p["name"]) for p in self.packets],
                         [(k,n) for k in self.plan["hosts"] for n in self.plan["body_ids"]])

    def test_incomplete_launch(self):
        for k,v in (("id","another"),("control_hz",60),("steps",7),("gate_only_controls",{}),
                   ("world_limit",7),("seed",1050),("gravity_m_s2",9.81),("gates",[]),
                   ("bodies",[2,0]),("hosts",list(reversed(self.plan["hosts"])))):
            with self.assertRaises(ValueError):
                self.route.validate_plan(dict(self.plan,**{k:v}))

    def test_no_promotion(self):
        for k in ("physical_acceptance_authority","training_data_authority","equivalence_authority","release_authority"):
            with self.assertRaises(ValueError):
                self.route.validate_plan(dict(self.plan,**{k:True}))

    def test_predecessor_failed(self):
        prior=self.route.load(self.route.ROOT/self.plan["numeric_result"]["path"])
        with patch.object(self.route,"verification",return_value=dict(prior["report"],met_criterion=False)):
            with self.assertRaises(ValueError):
                self.route.fresh_packets(self.plan,"3"*40)

    def test_missing_host(self):
        with patch.object(self.route,"bound_inputs",return_value=(self.packets[1:],[])):
            with self.assertRaises(ValueError):
                self.route.fresh_packets(self.plan,"2"*40)

    def test_crossed_numbers(self):
        p=deepcopy(self.packets)
        p[-1]["frames"][2]["ordered_commands"][0]["host_target_velocity_rad_s"]=.123
        with patch.object(self.route,"bound_inputs",return_value=(p,[])):
            with self.assertRaises(ValueError):
                self.route.fresh_packets(self.plan,"2"*40)

    def test_godot_projection(self):
        from creature_command_packet import encode
        for p in self.packets:
            self.assertEqual(self.route.projection(p)!=encode(p),p["host"]=="godot_jolt")
            self.assertNotEqual(self.route.projection(p),self.route.projection(dict(p,validate_only=True)))

    def untouched(self):
        return dict(safety_controls={k:n for k,_,n in self.route.GATES},zero_world_gate_passed=True,
              adapter_controls={p["cell_id"]:self.plan["gate_only_controls"][p["host"]] for p in self.packets},
              packets={p["cell_id"]:"c"*64 for p in self.packets},physical_started=False,
              started_cells=[],observations={})

    def test_gate_before_step(self):
        self.route.matches_gate(self.untouched())
        for k,v in (("physical_started",True),("started_cells",["mujoco_0"]),("observations",{"a":{}}),
                    ("safety_controls",{}),("zero_world_gate_passed",False),("adapter_controls",{})):
            with self.assertRaises(ValueError):
                self.route.matches_gate(dict(self.untouched(),**{k:v}))

    def test_packet_binding(self):
        for v in ("o"*64,"1"*63,0,False):
            g=self.untouched()
            g["packets"]["godot_jolt_0"]=v
            with self.assertRaises(ValueError):
                self.route.matches_gate(g)

    def test_motion_scope(self):
        for p in self.packets:
            self.assertEqual(p["seed"],1061249)
            self.assertEqual(p["attempt_id"],self.plan["id"])
            self.assertIs(p["validate_only"],False)
            self.assertEqual(p["lateral_velocity_m_s"],.001)
