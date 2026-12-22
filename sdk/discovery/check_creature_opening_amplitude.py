"""Independent reconstruction of the opening amplitudes from the two full native streams."""
import pathlib, json, hashlib, os, subprocess, collections
P=pathlib.Path
D=P("sdk/discovery")
E=P("../SporeSpore_Evidence")
j=lambda f:json.loads(P(f).read_bytes())

h=lambda p:hashlib.sha256(P(p).read_bytes()).hexdigest()

from creature_native import ROOT, gates, declaration
from run_creature_native import source_paths
from run_residual_native import verify_tests
from run_contact_sequence_native_v2 import validate_cleanup
from creature_trajectory_diagnosis import Archive
import math, time
started=time.perf_counter()
def pin(p,base):
 return dict(path=p.relative_to(base).as_posix(),sha256=h(p),byte_length=p.stat().st_size)
def check(d,path,commit,control_count):
 r=j(d/'receipt.json');g=j(d/'gate-receipt.json');u=j(d/'consumed.json');dec=j(d/'declaration.json')
 c=declaration(ROOT/path)
 assert r['ok'] and r['physical_launch_requested'] and r['physical_started'] and not r['synthetic'] and r['source_runtime_unchanged'] and r['zero_world_gate_passed']
 assert r["source_commit"]==u["source_commit"]==dec["source_commit"]==g["source_commit"]==commit
 assert r["source_status"]==dec["source_status"]==[] and r['contract']==dec['contract']==c and r['bindings']==dec["bindings"]
 assert g['ok'] and g['declaration_sha256']==h(d/'declaration.json') and g['preflight']==r['preflight']
 assert u['attempt_id']==d.name and u['gate_receipt_sha256']==h(d/'gate-receipt.json') and u['contract_sha256']==h(ROOT/path)
 assert r["safety_controls"]==g["safety_controls"]=={n:q for n,_,q in gates(c)} and sum(r["safety_controls"].values())==control_count
 arc=Archive(d,r)
 assert len(arc.inventory)==len(r["artifacts"])
 for name,module,count in gates(c):verify_tests(d/(name+"-gate"),count)
 for name in [*(n+"-gate" for n in r["safety_controls"]),"runtime-gate","native","reader"]:
  validate_cleanup(arc.document(name+"/cleanup.json"))
 for group in ("source","runtime"):
  for f,digest in r["bindings"][group].items():assert h(ROOT/P(f))==digest,f
 files=source_paths(ROOT/path,c)
 for f in files:
  assert f.read_bytes()==(d/"source"/f.relative_to(ROOT)).read_bytes(),f
 a=arc.document('independent-audit.json')
 w=arc.document('native/worker-result.json')
 n=len(c['cells']);rows=n*c['outer_steps']
 assert a==r['audit'] and w==r['worker'] and a['ok'] and w['ok'] and not a['synthetic'] and not w['synthetic']
 assert a['reader_world_build_count']==0 and a['gpu_worlds']==w['constructed_gpu_worlds']==n
 assert c["capture_mode"]=="full" and "capture" not in a and "compact_capture" not in c
 assert w["controller_rows"]==a["controller_rows_replayed"]==rows
 assert w["native_rows"]==a["native_rows_verified"]==rows*5
 assert a["readback"]["reference_observations_checked"]==(rows if c["mode"]=="route_ghost"else 0)
 width=2 if c["study"]=="amplitude_repeat_v2" else 4
 if c["study"]=="pair_clock_v1":
  from check_creature_pair_clock import expected_width
  width=expected_width(c)
 assert c["maximum_worlds_per_batch"]==width
 assert all(v["batch_id"]==f"batch_{k:03d}" and v["cell_indices"]==list(range(k*width,k*width+width)) for k,v in enumerate(a["batches"]))
 assert [i for batch in a["batches"] for i in batch["cell_indices"]] and sorted(i for batch in a['batches'] for i in batch['cell_indices'])==list(range(n))
 assert all(x['cell_indices']==y['cell_indices'] and x['batch_id']==y['batch_id'] for x,y in zip(w["groups"],a["batches"],strict=True))
 return r,arc,dict(archive_relative_path=d.name,owner_receipt=pin(d/'receipt.json',d),
    gate_receipt=pin(d/'gate-receipt.json',d),consumed=pin(d/'consumed.json',d),declaration=pin(d/'declaration.json',d),
    independent_audit=pin(d/'independent-audit.json',d),worker_result=pin(d/'native/worker-result.json',d),
    controls_passed=control_count,worlds=n,controller_rows_replayed=a["controller_rows_replayed"],native_samples_verified=a["native_rows_verified"],
    full_rows=rows,full_samples=rows*5,
    artifacts_verified=len(arc.inventory),artifact_bytes=sum(e['bytes'] for e in arc.inventory.values()),
    source_snapshots_verified=len(files),source_bindings_verified=len(r['bindings']['source']),
    runtime_bindings_verified=len(r['bindings']['runtime']),cleanup_reports_verified=len(r['safety_controls'])+3,
    owner_wall_s=r['wall_s'],worker_wall_s=w['wall_s'],sections=a['timing_seconds'])
def complete(arc):
 for name in arc.inventory:
  if name not in arc.verified:
   for _ in arc.lines(name):pass
 assert set(arc.inventory)==set(arc.verified)


import creature_comparison as comparison
import creature_native as native
def study_base(folder,contract,commit):
 path=D/contract
 c=native.declaration(path)
 r,arc,out=check(folder,path,commit,sum(k for _,_,k in native.gates(c)))
 assert r["contract"]==c and c["study"] and all(not c[k] for k in native.FLAGS)
 if c['mode']=='route_ghost':
  coverage=comparison.verify_route(folder,r)
  assert coverage==r["comparison_route_coverage"] and coverage["complete"]
  out["coverage"]=coverage
 else:
  p=E/r['comparison_route_prerequisite']['archive_relative_path']/'receipt.json'
  assert comparison.route_receipt(p,c,commit,r["bindings"],E)==r["comparison_route_prerequisite"]
  out['route_prerequisite']=r['comparison_route_prerequisite']
  assert "capture_prerequisite" not in r
 return r,arc,out

import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack
from run_contact_sequence_native_v2 import jobs
import creature_batch as base
import creature_opening_amplitude as trial
import creature_amplitude_repeat as repeat
import creature_amplitude_reconstruction as screen
from creature_support_delivery import project as resolved_fields
from check_creature_support_sweep import exact,narrow,vector,episode,block,block_pair,recompute,verify_delivery

def expected_digests(body):
 # Restricted to the positive scales of these three exposed descriptors.
 # The SDK serializes integral values as integers after the 14-digit projection.
 assert type(body)is int and body in (2,4,19)
 desc=j(D/"creature_breadth_v1.json")["population_spec"]["descriptors"][body]
 def scalar(x):
  assert type(x)is float and .4<x<1.2
  y=float(format(x,".14g"))
  return int(y) if y.is_integer() else y
 def sha(obj):
  raw=json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
  return "sha256:"+hashlib.sha256(raw).hexdigest()
 scales={k:scalar(v)for k,v in desc.items() if k not in ("schema_version","morphology_id")}
 assert len(scales)==6
 return {"descriptor_sha256":sha(dict(desc,**scales)), "body_shape_sha256":sha(scales)}

def identify(c,pilot):
 assert type(pilot)is bool
 source=j(D/"creature_breadth_v1.json")["population_spec"]
 coeff,=[r for r in source["profiles"]if r["id"]=="joint_population_27"]
 absent,=[r for r in source["profiles"]if r["id"]=="baseline"]
 clock=dict(coeff,id="wave_0",schedule=dict(period_steps=348,swing_steps=72,front_lag_steps=90,knee_peak_mrad=1835))
 programs=["fixed27","repeat","baseline","scheduler","hold_low","rise_low","hold_mid","rise_mid"]
 rows=[]
 for i,(cell,v)in enumerate(zip(c["cells"],c["initial_lateral_velocities_m_s"],strict=True)):
  body,condition=(2,1)if pilot else ((2,4,19)[i//32],(i//16)%2)
  flip=1-(body+condition)%2
  start=(i%2)^flip
  arm=(i//8%2)*4+i//4%2+2*(i//2%2)
  arm^=flip
  profile=absent if arm==2 else clock if arm==3 else coeff
  key=f"amplitude_{body}_{condition}_{arm}_{start}"
  spec=dict(cell_id=key,descriptor=source["descriptors"][body],profile=profile,
            motor_effectiveness=source["conditions"][condition]["motor_effectiveness"])
  assert exact(cell,spec)and v==(.0045 if start else -.0045)
  rows.append(dict(cell_id=key,profile_id=profile["id"],index=arm,arm=programs[arm],
                   condition=condition,body=body,start=start))
 assert len(rows)==len({x["cell_id"]for x in rows})==(16 if pilot else 96)
 return rows

def amplitude(i,t,*,full=False):
 assert type(full)is bool and type(i)is type(t)is int and 0<=i<=7 and 0<=t<(1440 if full else 288)
 if i<4:return 1.
 offset=(2 if i<=5 else 5)
 n=min(64,max(0,t-72))if i%2 else 0
 return (offset*64**3+(8-offset)*n**2*(192-2*n))/(8*64**3)

class Held(base.CreatureController):
 def check_observation(self,o):
  data=super().check_observation(o)
  return dict(data,command=dict(data["command"],gait_amplitude=self.input_level))

def observe(ctrl,packet):
 return dict(cell_id=ctrl.cell_id,descriptor_sha256=packet["binding"]["descriptor_sha256"],
             model_xml_sha256=packet["binding"]["model_xml_sha256"],state=packet["request"]["state"],
             stability=packet["stability"],kinematics=packet["kinematics"])

def native_event(a,b,t):
 before,after=([narrow(x)for x in q["native_targets"]]for q in (a,b))
 vector(before,8);vector(after,8)
 signs=[]
 for u,v in zip(before,after,strict=True):
  assert u!=v or math.copysign(1.,u)==math.copysign(1.,v)
  signs.append(0 if u==v else 1 if u<v else -1)
 return dict(tick=t,directions=signs)if any(signs)else None

def make_shadow(stack,core,cell,role):
 # Both comparisons use the original unmodified provider. The alternate
 # session receives precisely the recorded poses, contacts and velocities.
 i=role["index"]
 def session(fraction):
  alt=Held(core,cell,seed=1062259)
  stack.callback(alt.close)
  alt.input_level=fraction
  return alt
 return dict(plain=session(1.)if i>=4 else None,constant=session(.25 if i==5 else .625)if i in(5,7)else None,
             opening=None,restore=None)

def replay_motion(ctrl,row,sh,t,*,full=False):
 i=row["index"]
 want=dict(schema_version="sporespore_motion_command_v2",command_id=f"mujoco_development_step_{t}",
           desired_planar_velocity_task_m_s=dict(x=.2,y=0.,z=0.),desired_heading_rad=0.,desired_yaw_rate_rad_s=None,
           gait_family_id="lateral_wave",speed_class="walk",gait_amplitude=amplitude(i,t,full=full),phase_progression_mode="clocked",
           valid_from_step=t,valid_through_step=t,authority="test_fixture")
 assert exact(ctrl["request"]["command"],want) and exact(ctrl["resolution_request"]["provider_request"]["command"],want)
 assert ctrl["binding"]["cell_id"]==row["cell_id"] and ctrl["binding"]["candidate_id"]==row["profile_id"]
 if t==0 and i>=4:
  alt=sh["plain"]
  sh["opening"]=native_event(alt.step(observe(alt,ctrl)),ctrl,0)
  assert sh["opening"] is not None
 if sh["constant"] is not None and sh["restore"] is None:
  alt=sh["constant"]
  sh["restore"]=native_event(alt.step(observe(alt,ctrl)),ctrl,t)
  assert (t<135 if sh["restore"] is None else 72<t<136)

def verify_transfer(core,world,ctrl,t):
 state=ctrl["stability"]
 m=world["compiled"]["morphology"]
 assert state["semantic_step"]==t
 present=any(x["bears_support"]for x in state["ordered_support_contacts"])
 weight=m["total_mass_kg"]*math.sqrt(sum(state["gravity_world_m_s2"][k]**2 for k in "xyz"))
 payload=dict(schema_version="sporespore_scheduled_load_transfer_request_v3",policy_id=base.bridge.STABILITY_POLICY_ID,
  semantic_step=t,observation_available=present,
  observation_unavailable_reason=None if present else base.bridge.NO_QUALIFIED_SUPPORT_CONTACT_REASON,
  gait_amplitude=ctrl["request"]["command"]["gait_amplitude"],cycle_steps=360,swing_steps=72,
  characterized_friction_coefficient=.94,maximum_normal_force_n=weight,feasibility_tolerance=1.e-5,
  ordered_limb_gait_steps=base.bridge._ordered_limb_steps(ctrl["request"]["memory"],m["ordered_limb_ids"]),
  stability_state=state)
 check=core.plan_scheduled_load_transfer_v3(dict(schema_version="sporespore_plan_scheduled_load_transfer_request_v3",
  descriptor=world["descriptor"],request=payload))
 assert exact(check,ctrl["composition"]["scheduled_load_transfer"])

def window(ctrl,samples,t,slot):
 assert type(ctrl["cell"])is int and ctrl["cell"]==slot
 assert type(ctrl["outer_step"])is int and ctrl["outer_step"]==t and len(samples)==5
 v=ctrl["native_observation"]
 position,rate=v["qpos"],v["qvel"]
 vector(ctrl["native_targets"],8)
 words=[narrow(x)for x in ctrl["native_targets"]]
 for j,row in enumerate(samples):
  assert row["backend"]=="gpu"and type(row["cell"])is type(row["step"])is int
  assert row["cell"]==slot and row["step"]==5*t+j+1
  assert row["before_qpos"]==position and row["before_qvel"]==rate
  assert exact(row["ctrl"],words)
  position,rate=row["qpos"],row["qvel"]
 # Feed the existing geometric and force checks from full samples. No projected stream is read.
 return dict(schema_version="locolemotion_creature_compact_capture_v1",cell=slot,outer_step=t,
             binding=ctrl["binding"],prepared_time_s=v["time_s"],prepared_qpos=v["qpos"],prepared_qvel=v["qvel"],
             safe_no_actuation=ctrl["resolution"]["safe_no_actuation"],native_targets=words,samples=samples,
             delivery=resolved_fields(ctrl))

def check_samples(packets,tracks,t,dt,*,full):
 assert type(full)is bool
 if full:block_pair(packets,tracks,t,dt)
 else:block(packets,tracks,t,dt)


def replay_streams(arc,receipt,roles,core,*,full,pilot,timing=False,witness=None):
 """Rebuild delivery and motion from the captured streams. Authorization stays with reconstruct."""
 c=receipt["contract"];audit=receipt["audit"]
 n=len(roles);width=2 if full else 4;length=c["outer_steps"]
 assert type(full)is type(pilot)is type(timing)is bool and timing==(witness is not None)
 if timing:
  from check_creature_pair_clock import expected_width, independent_requests
  assert witness is not None and full and (c["mode"]=="route_ghost") is pilot and exact(roles,identify(c,True))
  width=expected_width(c)
 assert c["maximum_worlds_per_batch"]==width and c["naconmax_per_world"]==64
 assert n==(16 if pilot or timing else 96)and len(audit["batches"])*width==n
 assert length==((289 if pilot else 1440)if full else(144 if pilot else 288))
 pre=receipt["preflight"]["bindings"]
 all_metrics=[];episodes=[];effects=[];initial={}
 for number,report in enumerate(audit["batches"]):
  indices=report["cell_indices"]
  place="native/"+report["batch_id"]+"/"
  assert place+"compact.jsonl"not in arc.inventory
  assert indices==list(range(width*number,width*number+width))
  worlds=[];tracks=[];begins=[];arms=[]
  for slot,i in enumerate(indices):
   world=arc.document(place+f"cell_{slot}/creature.json")
   arm=roles[i]
   expected=dict(world["binding"],cell_id=arm["cell_id"],candidate_id=arm["profile_id"])
   assert exact(world["descriptor"],c["cells"][i]["descriptor"])and exact(expected,pre[i])
   assert all(expected[k]==v for k,v in expected_digests(arm["body"]).items())
   tracks.append(episode(expected,world,c["initial_lateral_velocities_m_s"][i]))
   worlds.append(world);arms.append(arm)
  requests=(independent_requests(arc,place,width,length) if timing
            else map(json.loads,arc.lines(place+"controller.jsonl")))
  ticks=map(json.loads,arc.lines(place+"trace.jsonl"))
  old=[[0.]*8 for _ in indices]
  with ExitStack()as stack:
   alt=[make_shadow(stack,core,c["cells"][i],roles[i])for i in indices]
   for t in range(length):
    public=[next(requests)for _ in indices]
    trace=[[next(ticks)for _ in indices]for _ in range(5)]
    packets=[]
    for slot,i in enumerate(indices):
     ctrl=public[slot];arm=arms[slot]
     frame=window(ctrl,[q[slot]for q in trace],t,slot)
     packets.append(frame)
     replay_motion(ctrl,arm,alt[slot],t,full=full)
     verify_transfer(core,worlds[slot],ctrl,t)
     old[slot],_=verify_delivery(c["cells"][i],frame,old[slot],tracks[slot]["speed"],ctrl)
     if t==0:
      ident=arm["body"],arm["condition"],arm["start"],arm["index"]
      assert ident not in initial
      initial[ident]=[frame["prepared_qpos"],frame["prepared_qvel"],slot,frame["native_targets"]]
    if timing:
     witness.record(indices,t,public,trace)
    check_samples(packets,tracks,t,c["timestep_s"],full=width==2)
    if t==135:
     begins=[[a["metrics"][k+"_displacement_m"]for k in ("forward","lateral")]for a in tracks]
   assert next(requests,None)is None and next(ticks,None)is None
   observed=[dict(cell_id=b["cell_id"],plans=length,opening=x["opening"],restore=x["restore"])
             for b,x in zip(arms,alt,strict=True)]
   assert exact(observed,report["audit"]["amplitude_delivery"])
   effects.extend(observed)
  m=[x["metrics"]for x in tracks]
  assert exact(m,report["audit"]["metrics"])and exact(m,receipt["worker"]["groups"][number]["result"]["metrics"])
  all_metrics.extend(m)
  if not pilot:
   for arm,entry,at in zip(arms,tracks,begins,strict=True):
    score=screen.full_episode if full else screen.episode
    episodes.append(score(arm,entry["metrics"],entry["diagnostics"],at))
 complete(arc)
 assert len(pre)==len(all_metrics)==len(initial)==n and exact(all_metrics,audit["metrics"])
 for key,values in initial.items():
  b,p,s,k=key
  assert exact(values[:2],initial[b,p,s,0][:2])
  if k in (1,5,7):assert exact(values,initial[b,p,s,k-1])
  if k==4:
   assert native_event(dict(native_targets=values[3]),dict(native_targets=initial[b,p,s,6][3]),0)
 return episodes,effects


def reconstruct(folder,file,commit):
 receipt,arc,out=study_base(folder,file,commit)
 c=receipt["contract"]
 full=file in (repeat.ROUTE,*repeat.MAINS)
 study=repeat if full else trial
 pilot=file==study.ROUTE
 roles=identify(c,pilot);length=c["outer_steps"]
 assert c["study"]==study.STUDY and c["seed"]==1062259 and c["timestep_s"]==1/600
 assert all(not receipt[k]for k in native.FLAGS)
 n=len(roles)
 assert n==(16 if pilot else 96) and length==((289 if pilot else 1440) if full else (144 if pilot else 288))
 if full:assert c["repetition"]==(0 if pilot else 1+repeat.MAINS.index(file))
 path=P(os.environ["SPORESPORE_LOCOMOTION_LIBRARY"]).resolve(strict=True)
 assert h(path)==c["core_sha256"]
 core=base.bridge.LocomotionCore(path)
 episodes,effects=replay_streams(arc,receipt,roles,core,full=full,pilot=pilot)
 assert h(path)==c["core_sha256"] and h(folder/"receipt.json")==out["owner_receipt"]["sha256"]
 if pilot:
  proof=out["coverage"]
  assert exact(proof["delivery"],effects)and proof["matched_repeats"]==2 and proof["matched_return_starts"]==4
  assert proof["reference_checked"]==proof["controller_rows"]==16*length
 else:
  decision=screen.compare(episodes)
  verify_shortlist(episodes,decision,full=full)
  out.update(episodes=episodes,comparison=decision)
 return dict(out,file=file,planner_checks=n*length,delivery=effects,validation_agreement=True,source_commit=commit,
             confirmed_gain=False,physical_acceptance_authority=False,release_authority=False,
             training_data_authority=False,equivalence_authority=False,automatic_adoption=False)

def verify_shortlist(rows,decision,*,full=False):
 assert type(full)is bool
 length=1440 if full else 288
 tail=length-136
 assert len(rows)==decision["screened"]==96
 entries={};errors=collections.Counter()
 for row in rows:
  m=row["metrics"];dx=m["forward_displacement_m"];dy=m["lateral_displacement_m"]
  score=recompute(m,length/120)
  assert exact(score,{k:row[k]for k in score})
  assert set(row["first_steps"])==set(score["failure_codes"])
  errors.update(score["failure_codes"])
  first=min(row["first_steps"].values(),default=None)
  assert row["first_veto"]==first
  assert [k for k in score["failure_codes"]if row["first_steps"][k]==first]==row["first_ties"]
  x,y=row["through_136"]
  assert row["after_136"]==[dx-x,dy-y] and row["progress"]==(dx>0 and dx>x)
  assert row["post_velocity_error_m_s"]==(math.hypot((dx-x)*120/tail-.2,(dy-y)*120/tail)if score["eligible"]else None)
  key=row["body"],row["condition"],row["start"]
  entries[key,row["index"]]=(score["eligible"],dx>0 and dx>x)
 assert len(entries)==96 and dict(errors)==decision["failure_counts"]
 ok=[[]for _ in range(8)];both=[[]for _ in range(8)];lacking=[[]for _ in range(8)]
 required=[]
 for b in (2,4,19):
  for p in (0,1):
   for i in range(8):
    for s in (0,1):
     if entries[(b,p,s),i][0]:ok[i].append([b,p,s])
    if [b,p,0]in ok[i]and [b,p,1]in ok[i]:
     both[i].append([b,p])
     if not(entries[(b,p,0),i][1]and entries[(b,p,1),i][1]):lacking[i].append([b,p])
   if any([b,p]in group for group in both[:4]):required.append([b,p])
 assert decision["served"]==required
 def difference(a,b):return [v for v in a if v not in b]
 def discord(a):return sorted(difference(a[0],a[1])+difference(a[1],a[0]))
 assert decision["repeat_disagreement"]==discord(ok) and decision["pair_disagreement"]==discord(both)
 leads=[]
 for i,arm in enumerate(decision["arms"]):
  assert arm["index"]==i and arm["starts"]==ok[i]and arm["pairs"]==both[i]
  new=[q for q in ([2,1],[4,1])if q in both[i]and q not in required]
  missing=difference(required,both[i]);bad=[q for q in new if q in lacking[i]]
  assert new==arm["impaired_additions"] and missing==arm["lost"] and bad==arm["without_progress"]
  admit=i>=4 and len(new)>0 and missing==bad==[]
  assert arm["shortlisted"]is admit
  if admit:leads.append(i)
  assert len(arm["contrasts"])==4
  for j,t in enumerate(arm["contrasts"]):
   assert t==dict(reference=j,gain=difference(ok[i],ok[j]),loss=difference(ok[j],ok[i]),
                  gain_pairs=difference(both[i],both[j]),loss_pairs=difference(both[j],both[i]))
 assert len(decision["arms"])==8 and decision["leads"]==leads and decision["confirmation_required"]
 assert not any(decision[k]for k in ("confirmed_gain","physical_acceptance_authority","training_data_authority",
         "automatic_adoption","release_authority","equivalence_authority"))

def verify_repeats(responses,summary):
 """Rebuild each decision from the per-start stream reconstructions, including control overlap."""
 if not __debug__:raise RuntimeError("The repeat audit requires active assertions")
 assert len(responses)==4 and summary["repetitions"]==3 and summary["compared_worlds"]==288 and summary["roles"]==4
 pilot,*panels=responses
 assert pilot["file"]==repeat.ROUTE and pilot["coverage"]["complete"] and pilot["worlds"]==16
 assert len({r["source_commit"]for r in responses})==1
 assert len({r["owner_receipt"]["sha256"]for r in responses})==len({r["archive_relative_path"]for r in responses})==4
 assert len(summary["arms"])==8
 keys=[(b,p,s)for b in (2,4,19)for p in (0,1)for s in (0,1)]
 runs=[];qualifying=[];discord=[];pair_discord=[]
 for pos,panel in enumerate(panels):
  assert panel["file"]==repeat.MAINS[pos] and panel["worlds"]==96 and panel["full_samples"]==691200
  assert panel["validation_agreement"] and panel["planner_checks"]==138240
  route=panel["route_prerequisite"]
  assert route["archive_relative_path"]==pilot["archive_relative_path"]and route["receipt_sha256"]==pilot["owner_receipt"]["sha256"]
  verify_shortlist(panel["episodes"],panel["comparison"],full=True)
  data={(e["index"],e["body"],e["condition"],e["start"]):e for e in panel["episodes"]}
  assert len(data)==96
  runs.append(data)
  served=[];new=[];inert=[]
  for i in range(8):
   pairs=[];no_motion=[]
   for b,p,s in keys[::2]:
    a,c=[data[i,b,p,start]for start in (0,1)]
    if not(a["eligible"]and c["eligible"]):continue
    pairs.append([b,p])
    if any(e["metrics"]["forward_displacement_m"]<=max(0,e["through_136"][0])for e in (a,c)):
     no_motion.append([b,p])
   served.append(pairs)
   inert.append(no_motion)
  discord.append([list(k)for k in keys if data[0,*k]["eligible"]!=data[1,*k]["eligible"]])
  pair_discord.append([[b,p]for b,p,_ in keys[::2]if ([b,p]in served[0])!=([b,p]in served[1])])
  preserve=[k for k in ([b,p]for b,p,_ in keys[::2])if any(k in e for e in served[:4])]
  for i,arm in enumerate(summary["arms"]):
   assert arm["index"]==i and arm["arm"]==data[i,2,0,0]["arm"]
   gained=[q for q in [[2,1],[4,1]]if q in served[i]and q not in preserve]
   lost=[q for q in preserve if q not in served[i]]
   stopped=[q for q in gained if q in inert[i]]
   ok=i>3 and len(gained)>0 and not lost and not stopped
   if ok:new.append(i)
   assert arm["met_rule"][pos]is ok and arm["lost"][pos]==lost
   assert arm["additions"][pos]==gained and arm["missed_progress"][pos]==stopped
   assert arm["eligible"][pos]==sum(data[i,*k]["eligible"]for k in keys)
   assert len(arm["matched_tracking"][pos])==4
   for j,m in enumerate(arm["matched_tracking"][pos]):
    common=[k for k in keys if data[i,*k]["eligible"]and data[j,*k]["eligible"]]
    assert m["reference"]==j and m["starts"]==[list(k)for k in common]
    for field in ("velocity_error_m_s","post_velocity_error_m_s"):
     diff=[data[i,*k][field]-data[j,*k][field]for k in common]
     assert exact(m[field]["differences"],diff)
     assert exact(m[field]["mean"],math.fsum(diff)/len(diff)if diff else None)
  qualifying.append(new)
 assert summary["control_disagreement"]==discord and summary["control_pair_disagreement"]==pair_discord
 assert summary["leads_by_repeat"]==qualifying
 survivors=[i for i in range(4,8)if all(i in group for group in qualifying)]
 assert survivors==summary["survivors"]
 for i,arm in enumerate(summary["arms"]):
  assert all(len(arm[k])==3 for k in ("met_rule","lost","additions","missed_progress","eligible","matched_tracking"))
  assert arm["sustained"]is(i in survivors)
  assert [q for q in [[2,1],[4,1]]if all(q in t for t in arm["additions"])]==arm["common_additions"]
  expected=[]
  for k in keys:
   n=sum(bool(table[i,*k]["eligible"])for table in runs)
   expected.append(dict(start=list(k),eligible_runs=n,agreement=n%3==0))
  assert exact(expected,arm["cases"])and arm["agreement"]==sum(r["agreement"]for r in expected)
 assert summary["next_engines"]==(["mujoco_cpu","rapier","jolt"]if survivors else [])
 assert summary["evidence_scope"]=="exposed_development_repeats"
 assert all(summary[k]is False for k in ("physical_acceptance_authority","training_data_authority",
               "equivalence_authority","automatic_adoption","release_authority"))


def verified_role(name,contract,commit):
 if not __debug__:
  raise RuntimeError("The amplitude audit requires active assertions")
 handler=reconstruct
 if contract.startswith("creature_pair_clock_"):
  from check_creature_pair_clock import reconstruct as handler
 else:
  assert contract in (trial.ROUTE,trial.MAIN,repeat.ROUTE,*repeat.MAINS)
 assert name.startswith("sdk2-"+contract[:-5].replace("_","-")+"-")
 suffix=name[-32:]
 assert name=="sdk2-"+contract[:-5].replace("_","-")+"-"+suffix and set(suffix)<=set("0123456789abcdef")
 folder=E/name
 assert folder.resolve(strict=True)==E.resolve(strict=True)/name
 assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==commit
 assert not subprocess.check_output(["git","status","--short"])
 create=jobs.api("CreateMutexW",[C.c_void_p,W.BOOL,W.LPCWSTR],W.HANDLE)
 release=jobs.api("ReleaseMutex",[W.HANDLE])
 lock=jobs.checked(create(None,False,r"Global\SporeSpore.Locomotion.PhysicalConformance.Serial.v1"))
 try:
  assert jobs.wait(lock,0)==0
  try:result=handler(folder,contract,commit)
  finally:assert release(lock)
 finally:jobs.close(lock)
 assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==commit
 assert not subprocess.check_output(["git","status","--short"])
 return result

if __name__=="__main__":
 print(json.dumps(verified_role(os.environ["LOCO_AMPLITUDE_ARCHIVE"],os.environ["LOCO_AMPLITUDE_FILE"],
                  os.environ["LOCO_AMPLITUDE_COMMIT"]),allow_nan=False))
