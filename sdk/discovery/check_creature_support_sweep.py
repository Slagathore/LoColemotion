"""Independent replay of the support sweep and its per-body ranking.

Reconstruct factor assignments, delivery, control eligibility and first
breaches from the frozen contract and captured measurements. No simulation.
"""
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
 full=c["mode"]=="route_ghost" or c.get("study") in ("stride_repeat_v1","stride_breadth_v1","stride_duration_v1","stride_duration_v2")
 assert c["capture_mode"]==("full" if full else "compact_v1")
 assert w["controller_rows"]==rows and w["native_rows"]==5*rows
 assert a["controller_rows_replayed"]==(rows if full else 0) and a["native_rows_verified"]==(5*rows if full else 0)
 assert a["capture"]==native.capture.report(rows,full)
 assert a["readback"]["reference_observations_checked"]==(rows if c["mode"]=="route_ghost" else 0)
 width=2 if full and c.get("study") in ("stride_sweep_v1","stride_repeat_v1","stride_breadth_v1","stride_duration_v1","stride_duration_v2") else 4
 assert c["maximum_worlds_per_batch"]==width
 assert all(v["batch_id"]==f"batch_{k:03d}" and v["cell_indices"]==list(range(k*width,k*width+width)) for k,v in enumerate(a["batches"]))
 assert [i for batch in a["batches"] for i in batch["cell_indices"]] and sorted(i for batch in a['batches'] for i in batch['cell_indices'])==list(range(n))
 assert all(x['cell_indices']==y['cell_indices'] and x['batch_id']==y['batch_id'] for x,y in zip(w["groups"],a["batches"],strict=True))
 return r,arc,dict(archive_relative_path=d.name,owner_receipt=pin(d/'receipt.json',d),
    gate_receipt=pin(d/'gate-receipt.json',d),consumed=pin(d/'consumed.json',d),declaration=pin(d/'declaration.json',d),
    independent_audit=pin(d/'independent-audit.json',d),worker_result=pin(d/'native/worker-result.json',d),
    controls_passed=control_count,worlds=n,controller_rows_replayed=a["controller_rows_replayed"],native_samples_verified=a["native_rows_verified"],
    projected_rows=rows,projected_samples=rows*5,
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
  if c["study"] in ("stride_repeat_v1","stride_breadth_v1","stride_duration_v1","stride_duration_v2"):
   assert c["capture_mode"]=="full" and "capture_prerequisite" not in r and "capture_reference" not in c
  else:
   trial.same_pilot(r)
   assert native.capture.canary_receipt(p,c,commit,r["bindings"],E)==r["capture_prerequisite"]
 return r,arc,out

import struct,itertools
import creature_support_sweep as trial
import creature_support_rank as primary

def exact(a,b):
 return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)
def narrow(v):
 return struct.unpack("<f",struct.pack("<f",v))[0]
def finite(x):
 return type(x) in (int,float) and math.isfinite(x)
def vector(x,n):
 assert type(x)==list and len(x)==n and all(finite(v) for v in x)
def episode(binding,xml,side):
 q0=xml["spec"]["initial_qpos"]
 return dict(binding=binding,start=q0,q=[narrow(v) for v in q0],v=[0.,narrow(side)]+[0.]*12,t=0.,
  caps=[[narrow(v)for v in lim]for lim in xml["spec"]["force_ranges"]],
  speed=[narrow(q["maximum_target_speed_rad_s"]) for q in xml["compiled"]["morphology"]["morphology_spec"]["actuators"]],
  diagnostics={},metrics=dict(minimum_height_m=math.inf,maximum_tilt_rad=0.,torso_contact_steps=0,
    safe_no_actuation_steps=0,ground_contact_steps=0,nonzero_force_steps=0,forward_displacement_m=0.,lateral_displacement_m=0.))
def block(raw,track,tick,dt):
 """The original compact sweep and short opening comparisons have four slots."""
 assert len(raw)==len(track)==4
 _samples(raw,track,tick,dt,4)


def block_pair(raw,track,tick,dt):
 """Full-length opening comparisons bind each signed pair to its own batch."""
 assert len(raw)==len(track)==2
 _samples(raw,track,tick,dt,2)


def _samples(raw,track,tick,dt,width):
 assert type(width)is int and width in (2,4) and len(raw)==len(track)==width
 for slot,(r,live) in enumerate(zip(raw,track,strict=True)):
  assert r["schema_version"]=="locolemotion_creature_compact_capture_v1"
  assert type(r["cell"])==type(r["outer_step"])==int and r["cell"]==slot and r["outer_step"]==tick
  assert exact(r["binding"],live["binding"]) and type(r["safe_no_actuation"])==bool
  vector(r["prepared_qpos"],15);vector(r["prepared_qvel"],14);vector(r["native_targets"],8)
  assert r["prepared_qpos"]==live["q"] and r["prepared_qvel"]==live["v"] and r["prepared_time_s"]==live["t"]
  assert len(r["samples"])==5 and len(live["speed"])==8
  for value,bound in zip(r["native_targets"],live["speed"],strict=True):
   assert value==narrow(value) and abs(value)<=bound
  if r["safe_no_actuation"]:
   live["metrics"]["safe_no_actuation_steps"]+=1
   live["diagnostics"].setdefault("safe_no_actuation",1+5*tick)
 for sub in range(5):
  solve=1+tick*5+sub
  hits=[]
  total=raw[0]["samples"][sub]["batch_contacts"]
  assert type(total)==int and 0<=total<=64*width
  for r,live in zip(raw,track,strict=True):
   s=r["samples"][sub]
   p,v,t=s["qpos"],s["qvel"],s["time_s"]
   vector(p,15);vector(v,14);vector(s["actuator_force_nm"],8);vector(s["joint_force_nm"],8)
   assert finite(t) and t>live["t"] and abs(t-solve*dt)<=4*2**-23*solve**2*dt
   assert abs(sum(x*x for x in p[3:7])-1)<=128*2**-23
   assert type(s["batch_contacts"])==type(s["overflow"])==type(s["nefc"])==int
   assert s["batch_contacts"]==total and s["overflow"]==0 and 0<=s["nefc"]<=128 and s["warnings"]==[]
   for value,readback,(low,high) in zip(s["actuator_force_nm"],s["joint_force_nm"],live["caps"],strict=True):
    assert low-abs(low)*2**-18<=value<=high+abs(high)*2**-18 and abs(value-readback)<=max(abs(low),abs(high))*2**-18
   torso=False
   for h0 in s["contacts"]:
    assert type(h0["native_index"])==int
    a,b=h0["geom"]
    assert type(a)==type(b)==int and min(a,b)==0 and 0<max(a,b)<10
    hits.append(h0["native_index"])
    torso|=1 in (a,b)
   tilt=math.acos(min(1.,max(-1.,1.-2.*(p[4]**2+p[5]**2))))
   m=live["metrics"]
   m["minimum_height_m"]=min(m["minimum_height_m"],p[2])
   m["maximum_tilt_rad"]=max(m["maximum_tilt_rad"],tilt)
   m["torso_contact_steps"]+=int(torso)
   m["ground_contact_steps"]+=int(bool(s["contacts"]))
   m["nonzero_force_steps"]+=int(any(v0!=0 for v0 in s["actuator_force_nm"]))
   m["forward_displacement_m"],m["lateral_displacement_m"]=p[0]-live["start"][0],p[1]-live["start"][1]
   for code,failed in (("height",p[2]<.25),("tilt",tilt>.6),("torso_contact",torso)):
    if failed:live["diagnostics"].setdefault(code,solve)
   live.update(q=p,v=v,t=t)
  assert sorted(hits)==list(range(total))
def recompute(m,seconds):
 checks=(("height",m["minimum_height_m"]<.25),("tilt",m["maximum_tilt_rad"]>.6),
  ("torso_contact",m["torso_contact_steps"]>0),("safe_no_actuation",m["safe_no_actuation_steps"]>0),
  ("no_ground_contact",m["ground_contact_steps"]==0),("no_actuator_force",m["nonzero_force_steps"]==0))
 failed=[reason for reason,x in checks if x]
 loss=None if failed else math.hypot(m["forward_displacement_m"]/seconds-.2,m["lateral_displacement_m"]/seconds)
 return dict(eligible=not failed,failure_codes=failed,velocity_error_m_s=loss)


def expected_digests(body):
 # Restricted to the positive scales of these two exposed descriptors.
 # The SDK serializes integral values as integers after the 14-digit projection.
 assert type(body)is int and body in (2,4)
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

def verify_bindings(pre,records):
 refs={b:expected_digests(b)for b in (2,4)}
 for binding,identity in zip(pre,records,strict=True):
  assert binding["cell_id"]==identity["cell_id"] and binding["candidate_id"]==identity["profile_id"]
  assert all(binding[k]==v for k,v in refs[identity["body"]].items())

def assignment(file,pos):
 # Derive each factor from the slot index rather than the generated candidate table.
 order=[(2,0),(4,1),(4,0),(2,1)]
 if file=="creature_support_sweep_route_v3.json":
  assert 0<=pos<24
  body=(2,4)[pos//12];start=pos%2
  slot=pos%12;g=0
  name=["fixed27","baseline","repeat","scheduler"][slot//2] if slot<8 else "candidate"
  index=([0,67,86,141,172,215,49,158][4*(pos//12)+slot-8]if slot>=8 else None)
 else:
  assert 0<=pos<252
  body,phase=next((b,p) for b,p in order if file==f"creature_support_sweep_b{b}_p{p}_v3.json")
  g=(pos//28,8-pos//28)[phase]
  start=phase ^ (pos//28 & 1)
  shift=order.index((body,start))
  j=(pos//4%7)*4+(pos+shift)%4
  controls={0:"fixed27",4:"repeat",10:"baseline",19:"scheduler"}
  name=controls.get(j,"candidate")
  offset=sum(k not in controls for k in range(j))
  index=(19+24*g+73*offset)%216 if j not in controls else None
 # 24*73 and 24 differ by 8*216. The independently expressed permutation
 # must also exercise every factor exactly once in each role.
 if name=="candidate":
  i=index
  layout=("fore","side","diagonal")
  fields=dict(hips=layout[i//72],hip_sign=1 if i//36%2 else -1,
              knees=layout[i//12%3],knee_sign=1 if i//6%2 else -1,
              reverse=("hips","knees","both")[i//2%3],boundary=54 if i%2 else 24)
  profile=f"stroke_{i:03d}"
 else:
  fields=None
  profile=dict(fixed27="joint_population_27",repeat="joint_population_27",baseline="baseline",scheduler="wave_0")[name]
 key=f"support3_b{body}_s{start}_g{g}_{pos:03d}"
 return dict(cell_id=key,body=body,start=start,condition=1,arm=name,group=g,index=index,seed=1062259,profile_id=profile),fields
def verify_grid(file,c):
 source=j(D/"creature_breadth_v1.json")["population_spec"]
 coeff,=[r for r in source["profiles"]if r["id"]=="joint_population_27"]
 absent,=[r for r in source["profiles"]if r["id"]=="baseline"]
 clock=dict(coeff,id="wave_0",schedule=dict(period_steps=348,swing_steps=72,front_lag_steps=90,knee_peak_mrad=1835))
 records=[]
 for t,(cell,velocity) in enumerate(zip(c["cells"],c["initial_lateral_velocities_m_s"],strict=True)):
  row,factors=assignment(file,t)
  if factors is None:
   value={"baseline":absent,"joint_population_27":coeff,"wave_0":clock}[row["profile_id"]]
  else:
   value=dict(id=row["profile_id"],factor=0,ordered_coefficients=[0.]*8,index=row["index"],stroke=factors)
  expected=dict(cell_id=row["cell_id"],descriptor=source["descriptors"][row["body"]],
                profile=value,motor_effectiveness=source["conditions"][1]["motor_effectiveness"])
  assert exact(expected,cell)and velocity==(-.0045 if row["start"]==0 else .0045)
  records.append(row)
 assert len(records)==(24 if file=="creature_support_sweep_route_v3.json"else 252)
 raw=json.dumps([c["cells"],c["initial_lateral_velocities_m_s"],records],sort_keys=True,separators=(",",":"),allow_nan=False).encode()
 assert c["support_inputs"]==dict(cells=len(records),sha256=hashlib.sha256(raw).hexdigest())
 return records


def retain_request(c,tick,qpos,data):
 # Derive the signed stroke from the clock and independently decoded axes.
 p=c["profile"]
 if p["factor"] is None:return None,None,None
 gains=p["ordered_coefficients"]
 scale=[gains[n]*data["baseline"][n] for n in range(8)]
 if "stroke" not in p and "schedule" not in p:return ["bounded_creature_search",p["id"]],scale,None
 def gait(period,slide,delay,peak):
  rows=[]
  for n in range(4):
   u=(tick-((delay if n<2 else 0)+(period//2 if n%2 else 0)))%period
   if u<slide:
    r=u/slide
    rows.extend([.60*r*r*(3.-2.*r)-.30,(peak/1000.)*math.sin(math.pi*r)])
   else:
    r=(u-slide)/(period-slide)
    rows.extend([-(.60*r*r*(3.-2.*r)-.30),0.])
  return rows
 def clamp(value):return -.25 if value<-.25 else .25 if value>.25 else value
 nominal=gait(360,72,90,1835)
 if "schedule" in p:
  target=gait(348,72,90,1835)
  proposal=[scale[i]+clamp(8.*(target[i]-nominal[i]))for i in range(8)]
  return ["creature_clocked_gait",p["id"]],proposal,None
 spec=p["stroke"]
 # Enumerate each limb independently in the native motor order. The host,
 # not the request generator, carries applied history across the boundary.
 word=[]
 quarter=tick-90*(tick//90)
 for n in range(8):
  limb=n//2
  joint="knees" if n%2 else "hips"
  split=spec[joint]
  positive={"fore":limb<2,"side":limb in (0,2),"diagonal":limb in (0,3)}[split]
  sign=spec["knee_sign" if n%2 else "hip_sign"]
  flip=(spec["reverse"]in ("both",joint) and quarter>=spec["boundary"])
  word.append((1 if bool(positive)!=flip else -1)*sign/4)
 return ["creature_preventive_stroke",p["id"]],word,[0.]*8

def witness(profile,t,delivery,targets):
 cfg=profile["stroke"]
 cut=cfg["boundary"]
 stage="opening" if t<cut else "reversal" if t<90 else "return" if t<90+cut else None
 if stage is None:return set()
 def hit(k):
  delta=targets[k]-narrow(delivery["baseline"][k])
  return (delta>0 and delivery["proposed"][k]>0)or(delta<0 and delivery["proposed"][k]<0)
 return {(stage,joint) for i,joint in enumerate(("hips","knees"))
         if cfg["reverse"]in ("both",joint)and any(hit(k)for k in range(i,8,2))}

def verify_delivery(c,row,prior,maximum,control=None):
 t=row["outer_step"]
 v=row["delivery"]
 assert set(v)==set("orientation contacts rate source reason proposed applied limit baseline".split())
 for k,n in [("orientation",4),("rate",2),("applied",8),("baseline",8),("limit",8)]:vector(v[k],n)
 assert abs(sum(x*x for x in v["orientation"])-1.)<=.00002
 assert type(v["contacts"])is list and len(v["contacts"])==4 and all(type(e)is bool for e in v["contacts"])
 vector(prior,8);vector(maximum,8)
 if control is not None:
  s=control["request"]["state"];r=control["resolution"]
  assert s["semantic_step"]==t and v["reason"]==r["fallback_reason"]
  assert exact([j["position_rad"]for j in s["ordered_joint_observations"]],row["prepared_qpos"][7:])
  assert exact(v["contacts"],[obs["presence"]for obs in s["ordered_contact_observations"]])
  assert exact(v["rate"],[s["base_twist_world"]["angular_velocity_rad_s"][d]for d in "xz"])
  assert exact(v["orientation"],[s["base_pose_world"]["orientation_xyzw"][d]for d in "xyzw"])
  answer=control["resolution_request"]["provider_response"]
  assert exact(v["source"],None if answer is None else [answer["provenance"][k]for k in ["provider_id","model_id"]])
  assert exact(v["proposed"],None if answer is None else [a["canonical_velocity_delta_rad_s"]for a in answer["ordered_corrections"]])
  for k,ref in [("applied","applied_correction_rad_s"),("limit","maximum_target_speed_rad_s"),("baseline","baseline_canonical_target_velocity_rad_s")]:
   assert exact(v[k],[a[ref]for a in r["ordered_commands"]])
 ident,ask,clock=retain_request(c,t,row["prepared_qpos"],v)
 assert v["source"]==ident and exact(ask,v["proposed"])
 reason="provider_absent" if ident is None else "safe_no_actuation" if row["safe_no_actuation"]else"none"
 assert reason==v["reason"]
 def mapped(raw):
  applied=[];targets=[]
  for i,(base,bound) in enumerate(zip(v["baseline"],v["limit"],strict=True)):
   assert 0<bound<=maximum[i] and abs(base)<=bound
   if reason!="none":actual=0.;command=base
   else:
    delta=min(.25,max(-.25,raw[i]))
    actual=min(.25,max(-.25,min(prior[i]+.02,max(prior[i]-.02,delta))))
    command=base+actual
   applied.append(actual)
   targets.append(narrow(min(bound,max(-bound,command))))
  return applied,targets
 applied,targets=mapped(ask)
 assert exact(applied,v["applied"])and exact(row["native_targets"],targets)
 return applied,[1,int(reason=="none"),int(any(applied)),int(clock is not None and not exact(targets,mapped(clock)[1]))]
def study_sweep(folder,file,commit):
 r,arc,out=study_base(folder,file,commit)
 c,a=r["contract"],r["audit"]
 pre=r["preflight"]["bindings"]
 identities=verify_grid(file,c)
 verify_bindings(pre,identities)
 assert c["study"]=="support_sweep_v3" and c["seed"]==1062259 and c["timestep_s"]==1/600
 n=len(c["cells"]);length=c["outer_steps"]
 full=file==trial.ROUTE
 assert (n,length)==((24,120) if full else (252,288))
 assert all(not r[k] for k in native.FLAGS)
 metrics=[];events=[];stroke_hits=collections.defaultdict(set)
 deliveries=[[0]*4 for _ in range(n)];corrections=[[0.]*8 for _ in range(n)]
 for ix,g in enumerate(a["batches"]):
  base="native/"+g["batch_id"]+"/"
  ids=list(range(4*ix,4*ix+4))
  assert ids==g["cell_indices"]
  tracks=[]
  for slot,i in enumerate(ids):
   world=arc.document(base+f"cell_{slot}/creature.json")
   cell=c["cells"][i]
   assert exact(world["descriptor"],cell["descriptor"])
   b=dict(world["binding"],cell_id=cell["cell_id"],candidate_id=cell["profile"]["id"])
   assert exact(b,pre[i])
   tracks.append(episode(b,world,c["initial_lateral_velocities_m_s"][i]))
  stream=map(json.loads,arc.lines(base+"compact.jsonl"))
  ctl=map(json.loads,arc.lines(base+"controller.jsonl")) if full else None
  trace=map(json.loads,arc.lines(base+"trace.jsonl")) if full else None
  if not full:assert base+"controller.jsonl" not in arc.inventory and base+"trace.jsonl" not in arc.inventory
  for tick in range(length):
   rows=[next(stream) for _ in ids]
   public=[None]*4
   if full:
    for i,x in enumerate(rows):
     ctrl=next(ctl);public[i]=ctrl
     assert ctrl["cell"]==i and ctrl["binding"]==x["binding"] and ctrl["outer_step"]==tick
     assert x["prepared_qpos"]==ctrl["native_observation"]["qpos"] and x["prepared_qvel"]==ctrl["native_observation"]["qvel"]
     assert x["native_targets"]==[narrow(v)for v in ctrl["native_targets"]]
     assert x["safe_no_actuation"] is ctrl["resolution"]["safe_no_actuation"]
    for k in range(5):
     for i,x in enumerate(rows):
      raw=next(trace);reduced=x["samples"][k]
      assert raw["step"]==tick*5+k+1 and raw["cell"]==i
      assert exact({f:raw[f] for f in reduced if f!="contacts"},{f:v for f,v in reduced.items()if f!="contacts"})
      assert reduced["contacts"]==[{f:q[f] for f in ("native_index","geom")}for q in raw["contacts"]]
   block(rows,tracks,tick,c["timestep_s"])
   for slot,(i,x) in enumerate(zip(ids,rows,strict=True)):
    assert set(x)==set("schema_version cell outer_step binding prepared_time_s prepared_qpos prepared_qvel native_targets safe_no_actuation delivery samples".split())
    corrections[i],seen=verify_delivery(c["cells"][i],x,corrections[i],tracks[slot]["speed"],public[slot])
    if full and "stroke" in c["cells"][i]["profile"]:
     stroke_hits[i].update(witness(c["cells"][i]["profile"],tick,x["delivery"],x["native_targets"]))
    deliveries[i]=[a+b for a,b in zip(deliveries[i],seen,strict=True)]
  for stream0 in (stream,ctl,trace):
   if stream0 is not None:assert next(stream0,None)is None
  part=[q["metrics"] for q in tracks]
  assert exact(part,g["audit"]["metrics"]) and exact(part,r["worker"]["groups"][ix]["result"]["metrics"])
  metrics.extend(part);events.extend(v["diagnostics"] for v in tracks)
 assert len(metrics)==len(pre)==len(events)==n and exact(metrics,a["metrics"])
 complete(arc)
 assert all(row[0]==length for row in deliveries)
 out["delivery"]=dict(ordered_counts=deliveries,fields=["decisions","provider_applied","nonzero","changed_from_same_history_clock"])
 if full:
  assert out["coverage"]["complete"] and out["coverage"]["worlds"]==24 and out["coverage"]["matched_repeats"]==4
  assert out["coverage"]["reference_checked"]==out["coverage"]["compact_checked"]==2880
  assert out["coverage"]["identities_checked"]==24
  assert set(stroke_hits)=={8,9,10,11,20,21,22,23}
  for ix,seen in stroke_hits.items():
   swap=c["cells"][ix]["profile"]["stroke"]["reverse"]
   assert {k for k,j in seen}=={"opening","reversal","return"}
   assert all({j for k,j in seen if k==name}==({"hips","knees"}if swap=="both"else{swap})
              for name in ("opening","reversal","return"))
  assert {str(k):sorted(map(list,u))for k,u in stroke_hits.items()}==out["coverage"]["stroke_delivery"]
 else:
  episodes=primary.episodes(file,metrics,pre)
  for i,row in enumerate(episodes):
   assert exact(identities[i],{k:row[k]for k in identities[i]})
   score=recompute(row["metrics"],length*5*c["timestep_s"])
   assert exact(score,{k:row[k]for k in score})
   assert set(row["failure_codes"])-{"no_actuator_force","no_ground_contact"}==set(events[i])
  out.update(episodes=episodes,first_breach=events)
 assert h(folder/"receipt.json")==out["owner_receipt"]["sha256"]
 return dict(out,file=file,validation_agreement=True,source_commit=commit,confirmed_gain=False,
             physical_acceptance_authority=False,release_authority=False,training_data_authority=False)

def outcome(items):
 assert len(items)==4
 all_starts={};hits={};losses=collections.Counter();agree=[]
 references={b:expected_digests(b) for b in (2,4)}
 for item,(b,phase) in zip(items,((2,0),(4,1),(4,0),(2,1)),strict=True):
  assert item["file"]==f"creature_support_sweep_b{b}_p{phase}_v3.json" and len(item["episodes"])==252
  assert item["validation_agreement"] and not item["confirmed_gain"]
  for pos,row in enumerate(item["episodes"]):
   t=phase if (pos//28)%2==0 else 1-phase
   assert (row["body"],row["start"],row["condition"],row["seed"])==(b,t,1,1062259)
   assert all(row[k]==v for k,v in references[b].items())
   identity,_=assignment(item["file"],pos)
   assert exact(identity,{q:row[q]for q in identity})
   arm=row["arm"];i=row["index"] if arm=="candidate"else row["group"]
   assert type(i)==int and 0<=i<(216 if arm=="candidate" else 9)
   key=b,arm,i
   assert t not in all_starts.setdefault(key,{})
   r=recompute(row["metrics"],1440*(1/600))
   assert exact(r,{k:row[k]for k in r})
   losses.update(r["failure_codes"])
   all_starts[key][t]=(row["cell_id"],r["velocity_error_m_s"])
 for b,t in ((2,0),(4,1),(4,0),(2,1)):
  agree.append(dict(body=b,start=t,comparisons=9,matching_eligibility=sum(
      (all_starts[b,"fixed27",i][t][1] is None)==(all_starts[b,"repeat",i][t][1] is None)for i in range(9))))
 assert len(all_starts)==504
 bodies={};selected=set()
 for b in (2,4):
  def pair(arm,i):
   p=all_starts[b,arm,i]
   assert set(p)=={0,1} and p[0][0]!=p[1][0]
   a,x=p[0];z,y=p[1]
   ok=x is not None and y is not None
   return dict(index=i,arm=arm,starts=[a,z],eligible=ok,mean_error_m_s=(x+y)/2 if ok else None)
  ref=[pair(a,i)for a in ("fixed27","repeat","baseline","scheduler")for i in range(9)]
  pairs=[pair("candidate",i)for i in range(216)]
  ordering=[i for _,i in sorted((p["mean_error_m_s"],p["index"])for p in pairs if p["eligible"])]
  count=sum(r["eligible"]for r in ref);best=ordering[:2]if count==0 else []
  bodies[str(b)]=dict(ordered_eligible=ordering,references=ref,candidates=pairs,eligible_controls=count,shortlist=best)
  selected.update(best)
 return dict(screened=1008,variants=216,control_agreement=agree,bodies=bodies,failure_counts=dict(losses),
  leads=sorted(selected),confirmed_gain=False,physical_acceptance_authority=False,training_data_authority=False,
  automatic_adoption=False,release_authority=False,equivalence_authority=False)

def fixtures():
 import copy
 from test_creature_support_rank import table,both
 checks=0
 def bad(func,*args):
  try:func(*args)
  except (ValueError,TypeError,AssertionError,IndexError,KeyError,OverflowError):return 1
  raise AssertionError("control did not refuse")
 xml=dict(spec=dict(initial_qpos=[0.,0.,.38,1.]+[0.]*11,force_ranges=[[-2.,2.]]*8),
  compiled=dict(morphology=dict(morphology_spec=dict(actuators=[dict(maximum_target_speed_rad_s=1.)]*8))))
 def initial():return [episode(dict(id=i),xml,0.)for i in range(4)]
 tracks=initial();start=copy.deepcopy(tracks)
 data=[dict(schema_version="locolemotion_creature_compact_capture_v1",cell=i,outer_step=0,
  prepared_time_s=0.,binding=v["binding"],prepared_qpos=v["q"],prepared_qvel=v["v"],safe_no_actuation=False,
  native_targets=[0.]*8,samples=[dict(qpos=v["q"][:],qvel=v["v"][:],time_s=(k+1)/600,
  batch_contacts=4,overflow=0,nefc=1,warnings=[],contacts=[dict(native_index=i,geom=[0,3])],
  actuator_force_nm=[1.]*8,joint_force_nm=[1.]*8) for k in range(5)]) for i,v in enumerate(start)]
 block(data,tracks,0,1/600);checks+=1
 assert all(recompute(x["metrics"],5/600)==dict(eligible=True,failure_codes=[],velocity_error_m_s=.2) for x in tracks)
 for k,x in (("cell",1),("schema_version","wrong"),("outer_step",1),("prepared_time_s",.1),("prepared_qpos",[]),
   ("prepared_qvel",[.1]*14),("binding",dict(id=1)),("safe_no_actuation",1),("samples",[]),
   ("native_targets",[1.1]*8),("native_targets",[math.nan]*8)):
  changed=copy.deepcopy(data);changed[0][k]=x;checks+=bad(block,changed,initial(),0,1/600)
 for k,x in (("batch_contacts",3),("batch_contacts",True),("nefc",129),("nefc",-1),("overflow",1),
   ("warnings",[1]),("qpos",[0.]*15),("qpos",[math.nan]*15),("qvel",[math.inf]*14),("time_s",0.),
   ("actuator_force_nm",[3.]*8),("joint_force_nm",[0.]*8),("contacts",[]),
   ("contacts",[dict(native_index=2,geom=[0,3])]),("contacts",[dict(native_index=0,geom=[3,1])])):
  changed=copy.deepcopy(data);changed[0]["samples"][2][k]=x;checks+=bad(block,changed,initial(),0,1/600)
 edits=copy.deepcopy(data);edits[0]["samples"][3]["contacts"][0]["geom"]=[0,1]
 edits[1]["samples"][2]["qpos"][2]=.24
 edits[2]["samples"][0]["qpos"][3:7]=[0.,1.,0.,0.]
 edits[3]["safe_no_actuation"]=True
 tracks=initial();block(edits,tracks,0,1/600)
 for i,(key,t) in enumerate((("torso_contact",4),("height",3),("tilt",1),("safe_no_actuation",1))):
  assert tracks[i]["diagnostics"]=={key:t} and recompute(tracks[i]["metrics"],5/600)["failure_codes"]==[key];checks+=1
 for good in (set(),both(2,0,7,20),both(4,6,2,"baseline"),both(2,9,3)|both(4,3,67)):
  groups=table(good)
  test=[dict(file=file,episodes=rows,validation_agreement=True,confirmed_gain=False) for file,rows in groups.items()]
  assert exact(primary.summarize(groups),outcome(test));checks+=1
 checks+=bad(outcome,test[:-1]);checks+=bad(outcome,test[::-1])
 for k,x in (("condition",0),("start",1),("seed",9),("body",3),("descriptor_sha256","a"*64),("body_shape_sha256","sha256:"+"0"*64),("velocity_error_m_s",1.),("failure_codes",["bad"])):
  z=copy.deepcopy(test);z[0]["episodes"][0][k]=x;checks+=bad(outcome,z)

 for file in [trial.ROUTE,*trial.FILES]:
  c=trial.expanded(file)
  assert verify_grid(file,c)==trial.panel(file)[2];checks+=1
  cells=c["cells"]
  pos=next(i for i,x in enumerate(cells) if "stroke"in x["profile"])
  for k,v in [("hips","leg"),("knees","never"),("hip_sign",0),("knee_sign",True),("reverse","ankle"),("boundary",90)]:
   e=copy.deepcopy(c);e["cells"][pos]["profile"]["stroke"][k]=v
   checks+=bad(verify_grid,file,e)
  e=copy.deepcopy(c);e["initial_lateral_velocities_m_s"][pos]*=-1
  checks+=bad(verify_grid,file,e)
  e=copy.deepcopy(c);e["cells"][pos]["motor_effectiveness"]=None
  checks+=bad(verify_grid,file,e)
  e=copy.deepcopy(c);e["cells"][pos],e["cells"][pos+1]=e["cells"][pos+1],e["cells"][pos]
  checks+=bad(verify_grid,file,e)
  e=copy.deepcopy(c);e["support_inputs"]["sha256"]="a"*64
  checks+=bad(verify_grid,file,e)


 # Exercise the replay independently on every geometry, every profile, every local slot,
 # two opposite rotation signs, a forced fallback and a nonzero previous correction.
 import creature_support_delivery as delivery
 acceptance=0;offsets=0
 for f in [trial.ROUTE,*trial.FILES]:
  spec=trial.expanded(f)
  for index,cell in enumerate(spec["cells"]):
   state=([.0625,-.5,.25,-.0625,.125,-.5,.046875,-.125] if index%2 else [-.1,.23]*4)
   u=.12 if (index//2)%2 else -.12
   item=dict(baseline=[.1,-.25,.33,-.43,-.12,.2,.02,-.06],limit=[3.5]*8,
    orientation=[0.,0.,math.sin(u),math.cos(u)],rate=[.4,-.24],
    contacts=[bool(index%2),True,False,bool(index//6%2)])
   testrow=dict(outer_step=(17*index+5)%288,prepared_qpos=[0.,0.,.38,1.,0.,0.,0.]+state,
    safe_no_actuation=bool(index%7==0))
   who,inputs,clock=retain_request(cell,testrow["outer_step"],testrow["prepared_qpos"],item)
   reason="provider_absent" if who is None else "safe_no_actuation" if testrow["safe_no_actuation"] else "none"
   previous=[.04,-.06,.03,-.2,-.12,.18,-.08,.1]
   applied=([min(old+.02,max(old-.02,min(.25,max(-.25,now))))for old,now in zip(previous,inputs,strict=True)] if reason=="none"else [0.]*8)
   item.update(applied=applied,proposed=inputs,source=who,reason=reason)
   testrow.update(delivery=item,native_targets=[narrow(a+b)for a,b in zip(item["baseline"],applied,strict=True)])
   args=[cell,testrow,previous,[3.5]*8]
   assert exact(delivery.replay(testrow,cell,[dict(maximum_target_speed_rad_s=3.5)]*8,previous),applied)
   found,stats=verify_delivery(*args)
   assert exact(found,applied)
   checks+=1;acceptance+=1;offsets+=stats[3]
   if index in (0,2,8,13,23):
    for k,v in [("applied",[99.]*8),("reason","foreign"),("proposed",[2.]*8),("source",["crossed"]),
                ("baseline",[5.]*8),("orientation",[0.]*4),("rate",[True,0.]),("contacts",[1]*4),("limit",[4.]*8)]:
     checks+=bad(verify_delivery,cell,dict(testrow,delivery=dict(item,**{k:v})),previous,[3.5]*8)
    checks+=bad(verify_delivery,cell,dict(testrow,native_targets=[0.]*8),previous,[3.5]*8)
 assert acceptance==1032 and offsets>0

 return checks

def verified_role(name,contract,commit):
 if not __debug__:
  raise RuntimeError("The support audit requires active assertions")
 assert contract in (trial.ROUTE,*trial.FILES)
 assert name.startswith("sdk2-"+contract[:-5].replace("_","-")+"-")
 suffix=name[-32:]
 assert name=="sdk2-"+contract[:-5].replace("_","-")+"-"+suffix and set(suffix)<=set("0123456789abcdef")
 folder=E/name
 assert folder.resolve(strict=True)==E.resolve(strict=True)/name
 assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==commit
 assert not subprocess.check_output(["git","status","--short"])
 result=study_sweep(folder,contract,commit)
 assert subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()==commit
 assert not subprocess.check_output(["git","status","--short"])
 return result

def verified_ranking(items):
 if not __debug__:
  raise RuntimeError("The support audit requires active assertions")
 original=primary.summarize({x["file"]:x["episodes"] for x in items})
 independent=outcome(items)
 assert exact(original,independent)
 return independent


if __name__=="__main__":
 print(json.dumps(verified_role(os.environ["LOCO_SUPPORT_ARCHIVE"],os.environ["LOCO_SUPPORT_FILE"],
                  os.environ["LOCO_SUPPORT_COMMIT"]),allow_nan=False))
