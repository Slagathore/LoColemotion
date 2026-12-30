"""Recover every occurrence independently with bounded decoded-row storage."""

import hashlib
import json
import math
from types import SimpleNamespace

import numpy as np

from creature_batch import compile_creature, require
from check_creature_catch_action import ControlReader
from check_creature_catch_clock import clocks
from check_creature_catch_roster import originals, crosscheck, reset_evidence
from check_creature_catch_standing import StandingReader
from check_creature_pitch_duration import followup
from check_creature_tuck_motion import agree_impact, decoded, EFFECTORS, first_impact, strict


def packed(*fields):
    return np.asarray([x for f in fields for x in f], dtype="<f4").tobytes()


def state_key(state):
    sites = [[r[name] for name in ("contact_site_id","presence","bears_support")]
             for r in state["ordered_contact_observations"]]
    watch = [state["base_pose_world"],state["base_twist_world"],state["ordered_joint_observations"],sites]
    payload = json.dumps(watch,sort_keys=True,allow_nan=False,separators=(",",":"))
    return hashlib.sha256(payload.encode("utf-8")).digest()


def load_center(raw, force, expected):
    """Use the stored sensor after checking the load set with the constraint rows."""
    vertical, positive = {}, []
    for c,r in zip(raw["contacts"],force["contacts"],strict=True):
        i,j = c["geom"]
        level = r["force_world"][2] if j else -r["force_world"][2]
        vertical.setdefault(i or j,[]).append(level)
        if level > 0.:
            positive.append((level,c["position_m"]))
    require(expected == sorted(k for k in vertical if math.fsum(vertical[k]) > 0.),
            "Loaded set differs between constraint and sensor")
    if not positive:
        return None
    total = math.fsum(z for z,_ in positive)
    cm = force["center_of_mass"]
    return tuple(math.fsum(z*(point[j]-cm[j]) for z,point in positive)/total for j in range(2))


def up(q):
    return 1.-(q[4]*q[4]+q[5]*q[5])*2.


def gain_at_solve(gains, number):
    """One entry per completed solve. The initial pose is outside this list."""
    require(type(number) is int and 1 <= number <= len(gains), "Outside completed solve history")
    return gains[number - 1]


class Reader:
    def __init__(self, cell, i, body, initial, claimed):
        self.slot = i
        self.motor = ControlReader(cell)
        self.history = StandingReader(body)
        self.body, self.cell, self.grade = body, cell, claimed
        self.joints = body["compiled"]["morphology"]["morphology_spec"]["joints"]
        self.case = originals()[cell["pose"]]
        self.timeline = SimpleNamespace(start=packed(*initial),commands=[],states=[])
        self.prior = initial
        self.initial = up(initial[0])
        self.loading, self.angles, self.breaches = [], [], []
        self.calls, self.samples = [], []
        self.first = self.distal = self.prefix = self.followup = self.drive = None

    def command(self, cmd):
        obs = cmd["native_observation"]
        require(cmd["cell"] == self.slot and len(self.angles)==5*self.motor.t
                and packed(obs["qpos"],obs["qvel"])==packed(*self.prior)
                and (obs["qpos"],obs["qvel"]) == self.prior, "Different catch observation")
        self.drive = self.motor.accept(cmd,self.body)
        self.timeline.commands.append((state_key(cmd["request"]["state"]),packed(self.drive)))
        if self.motor.t <= 264:
            self.calls.append(dict(resolution=dict(phase=cmd["resolution"]["phase"])))

    def solve(self, raw, force):
        n = len(self.angles)+1
        require(raw["cell"] == force["cell"] == self.slot and force["binding"] == self.case["binding"]
                and raw["time_s"] == force["time_s"] and self.motor.t == 1+(n-1)//5
                and (raw["before_qpos"],raw["before_qvel"]) == self.prior
                and packed(raw["before_qpos"],raw["before_qvel"]) == packed(*self.prior)
                and raw["ctrl"]==self.drive and packed(raw["ctrl"])==packed(self.drive)
                and raw["backend"]=="gpu" and not raw["overflow"] and not raw["warnings"], "Catch solve join")
        feet = self.history.observe(raw,force)
        q = raw["qpos"]
        self.prior = q,raw["qvel"]
        self.timeline.states.append((packed(*self.prior),up(q),tuple(feet),load_center(raw,force,feet)))
        self.angles.append(up(q)-self.initial)
        if feet and self.first is None:
            self.first = first_impact(self.case,self.body,n,raw,force,*decoded(force,raw))
        if not self.loading or feet != self.loading[-1][1]:
            self.loading.append([n,feet])
        if self.distal is None and self.body["spec"]["geom_names"].index(
                EFFECTORS[self.case["limb"]]+"_distal_geom") in feet:
            self.distal = n
        out = [k for k,(j,x) in enumerate(zip(self.joints,q[7:],strict=True))
               if not j["lower_limit_rad"] <= x <= j["upper_limit_rad"]]
        if out:
            self.breaches.append(dict(step=n,slots=out,radians=[q[k+7] for k in out]))
        if n <= 1320:
            self.samples.append(dict(step=n,qpos=q))
        if n == 240:
            self.prefix = self.score(120,self.grade["prefix"])
        if n == 1320:
            self.followup = self.score(240,self.grade["followup"])
            self.followup["duration"] = followup(self.angles,self.initial,self.samples,self.calls,self.joints)
            self.calls.clear()
            self.samples.clear()

    def score(self, start, claimed):
        first = self.first
        require(agree_impact(first, claimed["first"]), "Changed first supported contact")
        torso = self.case["body"] == 19
        site = "torso_geom" if torso else EFFECTORS[self.case["limb"]]+"_upper_geom"
        target = bool(first and first["bodies"] == [self.body["spec"]["geom_names"].index(site)]
                      and first["signed_arm_m"] > 1e-8 and first["error_m"] <= 5e-5)
        a, m = self.angles, self.motor
        low, step = min((x,k) for k,x in enumerate(a,1) if k>=start)
        failures = []
        if not target:
            failures.append("initial_load")
        if self.breaches:
            failures.append("joint")
        if m.fallback:
            failures.append("safe_no_actuation")
        if m.arm is not None and m.first_motion is None:
            failures.append("unchanged")
        return dict(slot=self.cell["slot"],pose=m.p,cell_id=self.cell["cell_id"],code=m.arm,seed=1062602,
                    target_contact=target,pitch_degrees=80,torso_contact=torso and target,hip_contact=not torso and target,
                    first=claimed["first"],first_distal=self.distal,initial_up=self.initial,gain_79=gain_at_solve(a,79),
                    gain_120=gain_at_solve(a,120),final_gain=a[-1],minimum=low,minimum_step=step,load_changes=list(self.loading),
                    safe_commands=list(m.fallback),first_command_change=m.first_motion,joint_guard_applications=m.guards,
                    joint_limit_steps=len(self.breaches),first_joint_veto=next(iter(self.breaches),None),
                    vetoes=failures,admissible=not failures)

    def conclude(self):
        m = self.motor
        require(len(self.angles)==7200 and m.t==1440 and self.prefix and self.followup, "Truncated catch read")
        r = self.score(240,self.grade)
        r.update(prefix=self.prefix,followup=self.followup,standing=self.history.finish())
        if m.arm in (3001,3002,1131):
            timely = m.first_switch is not None and 0 <= m.first_switch <= 47
            r["landing"] = dict(latch=m.latch,first=m.first_switch,delivered=timely,count=m.switches)
            if not timely:
                r["vetoes"].append("late_or_missing_switch")
        if m.arm in (3001,3002):
            r["response"] = dict(trigger=m.status[0],stop=m.status[1],first=m.first_effect,count=m.effects)
            if m.first_effect is None:
                r["vetoes"].append("missing_response")
        r["admissible"] = not r["vetoes"]
        r["valid_stand"] = not r["vetoes"] and r["standing"]["stood"]
        return r


def finish_batch(readers):
    require(len(readers)==4 and [r.slot for r in readers]==list(range(4))
            and len({(r.cell["role"],r.cell["slot"]//4,r.motor.p) for r in readers})==1,
            "Wrong streaming batch")
    rows = [r.conclude()for r in readers]
    codes = [v["code"]for v in rows]
    if 1131 in codes:
        a,b = [k for k,m in enumerate(codes) if m==1131]
        forward, opposite = codes.index(3001), codes.index(3002)
        def difference(u,v,at):
            summary = clocks(readers[u].timeline,readers[v].timeline,at)
            summary.update(control=readers[u].cell["cell_id"])
            return summary
        rows[b]["replicate"] = difference(a,b,None)
        arrivals = []
        for i in (opposite,forward):
            t = readers[i].motor.first_effect
            if t is not None:
                arrivals.append(t)
            pairs = [difference(k,i,t)for k in (a,b)]
            rows[i].update(pairs=pairs,both_identified=pairs[0]["identified"] and pairs[1]["identified"])
        rows[opposite]["reversal"] = difference(forward,opposite,min(arrivals,default=None))
    else:
        require(set(codes)=={None,141,135,222},"Unpaired catch action")
    for rebuilt, reader in zip(rows,readers,strict=True):
        require(strict(rebuilt,reader.grade), "Rebuilt response differs from the measured record")
    return rows


def confirm_rows(archive,c,bindings,core,observed):
    from creature_catch_roster import starting_state
    from creature_pair_capture import STREAMS, controller_rows
    crosscheck(c,bindings)
    require(len(observed)==len(bindings)==len(c["cells"]), "Missing catch score")
    models = {}
    for p,case in originals().items():
        body = compile_creature(core,case["declaration"]["descriptor"],[1]*8)
        q,v = starting_state(body,case)
        reset_evidence(body,case,q,v)
        initial = tuple(np.asarray(a,dtype=np.float32).tolist()for a in (q,v))
        models[p] = body, initial
    rows = []
    for begin in range(0,len(bindings),4):
        folder = "native/batch_%03d/"%(begin//4)
        workers = []
        for i,cell in enumerate(c["cells"][begin:begin+4]):
            model,state = models[cell["pose"]]
            require(strict(archive.document(folder+f"cell_{i}/creature.json"), model), "Wrong catch compilation")
            workers.append(Reader(cell,i,model,state,observed[begin+i]))
        meta = archive.document(folder+"worker-result.json")
        require(set(meta["stream_sha256"])=={*STREAMS,"trace","reactions","timing","readback"},
                "Unexpected response streams")
        for k,digest in meta["stream_sha256"].items():
            ref = archive.inventory[folder+k+".jsonl"]
            require(ref["sha256"]==digest and 0<ref["bytes"]<=268435456, "Crossed response capture")
        channels = {k:archive.lines(folder+k+".jsonl") for k in STREAMS}
        commands = controller_rows(channels,1440)
        solves = zip(archive.lines(folder+"trace.jsonl"),archive.lines(folder+"reactions.jsonl"),strict=True)
        for j, (raw,force) in enumerate(solves):
            if j%20==0:
                for b in workers:
                    b.command(next(commands))
            workers[j%4].solve(json.loads(raw),json.loads(force))
        require(next(commands,None) is None, "Trailing response command")
        rows.extend(finish_batch(workers))
    return rows
