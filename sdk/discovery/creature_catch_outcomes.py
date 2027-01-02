"""Measure the old two horizons, then test all 7,200 solves of the response."""

from contextlib import ExitStack, closing
from copy import deepcopy
import json
from pathlib import Path
import math

from creature_batch import require
from creature_catch_action import SEED
from creature_catch_clock import Timeline, compare
from creature_catch_roster import CANDIDATES, anchor
from creature_catch_standing import Standing
from creature_pitch_duration import metrics
from creature_point_history import quat_vector
from creature_tuck_motion import same
from creature_tuck_outcomes import LongHistory, NAMES, loaded, f32, verified_stream


def changes(old, new):
    require(len(old) == len(new) == 8 and all(math.isfinite(x) and abs(x) <= 3.5 for x in [*old,*new]),
            "Invalid same-input drive")
    return [k for k,(a,b) in enumerate(zip(old,new,strict=True)) if f32(a) != f32(b)]


class Record(LongHistory):
    commands = 1440
    contact_anchor = staticmethod(anchor)

    def __init__(self, cell, i, family, model):
        super().__init__(cell, i, family)
        require(self.seed == SEED and self.role["binding"] == model["binding"], "Changed response model")
        self.posture = Standing(model)
        self.timeline = Timeline()
        self.trigger = self.stop = self.first_effect = None
        self.latch = self.first_switch = self.duration = None
        self.switches = self.effects = self.stage = 0
        self.active = self.decl["code"] in (3001,3002)

    def command(self, cmd):
        t = self.controls
        super().command(cmd)
        self.timeline.observe(cmd)
        res = cmd["resolution"]
        target = cmd["native_targets"]
        code = self.decl["code"]
        if self.active:
            tick = res["catch"]
            expected = (1 if tick["condition"] else int(self.stage == 1)*2) if self.stage < 2 else 2
            diff = changes(tick["same_input"],target)
            require(tick["program"] == code and tick["raw_command"] == t and type(tick["condition"]) is bool
                    and tick["stage_before"] == self.stage and tick["stage"] == expected
                    and same(tick["changed"],diff) and set(diff) <= {0,2}
                    and (not diff or expected == 1), "Unidentified front hip response")
            if expected != self.stage:
                if expected == 1:
                    self.trigger = t
                else:
                    self.stop = t
            if diff:
                if self.effects == 0:
                    self.first_effect = t
                self.effects += 1
            self.stage = expected
            target = tick["same_input"]
        else:
            require("catch" not in res, "Changed response control")
        if code not in CANDIDATES:
            require("landing" not in res, "Unexpected landing")
            return
        if self.latch is None and res["observed_up_dot"] >= .16:
            self.latch = t
        ref = res["landing"]["original"]
        switch = changes(ref,target)
        require(same(res["landing"],dict(code=1131,opening=135,level=.16,latch=self.latch,
                     original=ref,changed=switch)) and (self.latch is not None or not switch),
                "Unidentified landing switch")
        if switch:
            if not self.switches:
                self.first_switch = t
            self.switches += 1

    def solve(self, row, reaction):
        super().solve(row,reaction)
        bearing, points = loaded(row,reaction)
        if self.role["limb"] == 2 and self.first and self.first["step"] == self.steps:
            # The historical rear contact uses the right anchor. Reflect it
            # before evaluating any window that includes this first hit.
            q = row["before_qpos"]
            pos = quat_vector(q[3:7],self.contact_anchor(self.role))+q[:3]
            self.first["error_m"] = round(max(math.dist(p[:2],pos[:2]) for p,_ in points),10)
            if self.steps == 240:
                self.prefix = deepcopy(self.measured(120))
        self.posture.accept(row,bearing)
        self.timeline.solve(row,bearing,points,reaction["center_of_mass"])
        if self.steps == 1320:
            self.duration = deepcopy(self.measured(240))
            self.duration["duration"] = metrics(self.initial,self.gains,self.stance,self.closest)

    def finish(self):
        require(len(self.gains) == self.steps == 7200 and self.controls == self.commands
                and self.prefix and self.duration, "Incomplete front hip response")
        note = self.measured(240)
        note.update(prefix=self.prefix, followup=self.duration, standing=self.posture.finish())
        if self.decl["code"] in CANDIDATES:
            timely = self.first_switch is not None and self.first_switch < 48
            note["landing"] = dict(latch=self.latch, first=self.first_switch, count=self.switches, delivered=timely)
            if not timely:
                note["vetoes"].append("late_or_missing_switch")
        if self.active:
            note["response"] = dict(trigger=self.trigger, stop=self.stop, first=self.first_effect,count=self.effects)
            if self.effects == 0:
                note["vetoes"].append("missing_response")
        note["admissible"] = not note["vetoes"]
        note["valid_stand"] = note["admissible"] and note["standing"]["stood"]
        return note


def batch_report(states):
    """Do not choose a favorable copy of 1131. Report both, including any drift."""
    require(len(states)==4 and [z.index for z in states]==list(range(4))
            and len({(z.decl["pose"],z.decl["slot"]//4,z.decl["role"])for z in states})==1, "Crossed response group")
    reports = [s.finish() for s in states]
    reference = [j for j,s in enumerate(states) if s.decl["code"] == 1131]
    active = [j for j,s in enumerate(states) if s.active]
    if not active:
        require(not reference and {s.decl["code"] for s in states} == {None,141,135,222},
                "Missing earlier controls")
        return reports
    require(len(reference)==len(active)==2 and {states[j].decl["code"] for j in active}=={3001,3002},
            "Missing paired treatment")
    def drift(i,j,t):
        return dict(control=reports[i]["cell_id"], **compare(states[i].timeline,states[j].timeline,t))
    reports[reference[1]]["replicate"] = drift(*reference,None)
    for j in active:
        pairs = [drift(i,j,states[j].first_effect) for i in reference]
        reports[j]["pairs"] = pairs
        reports[j]["both_identified"] = all(x["identified"] for x in pairs)
    a,b = sorted(active,key=lambda j:states[j].decl["code"])
    first = min((states[j].first_effect for j in active if states[j].effects),default=None)
    reports[b]["reversal"] = drift(a,b,first)
    return reports


def open_batch(path, group, family, record=Record):
    names = ("controller_01","controller_23","trace","reactions","readback","timing")
    meta = json.loads((path/"worker-result.json").read_bytes())
    require(meta["ok"] is True and meta["synthetic"] is False and meta["model_unchanged"] is True
            and len(group)==meta["constructed_gpu_worlds"]==4 and meta["stepped_cpu_worlds"]==0
            and meta["controller_rows"]==5760 and meta["native_rows"]==28800
            and set(meta["stream_sha256"])==set(names)=={p.stem for p in path.glob("*.jsonl")}
            and all(0 < (path/(k+".jsonl")).stat().st_size <= 2**28 for k in names), "Changed catch capture")
    states = []
    for i,cell in enumerate(group):
        folder = path/f"cell_{i}"
        model = json.loads((folder/"creature.json").read_bytes())
        stamp = json.loads((folder/"native-model.json").read_bytes())
        require(stamp["binding"]==model["binding"] and tuple(stamp["ordered_geoms"]) == NAMES,
                "Changed catch model")
        states.append(record(cell,i,family,model))
    with ExitStack() as stack:
        def read(key,n):
            lines = verified_stream(path/(key+".jsonl"),meta["stream_sha256"][key],n)
            return stack.enter_context(closing(lines))
        pairs = [read(k,2880) for k in names[:2]]
        trace,forces = read("trace",28800),read("reactions",28800)
        readback,clock = read("readback",1440),read("timing",1440)
        for t in range(1440):
            require(next(readback)["outer_step"]==next(clock)["outer_step"]==t, "Catch auxiliary clock")
            for i,state in enumerate(states):
                state.command(next(pairs[i//2]))
            for _ in range(5):
                for state in states:
                    state.solve(next(trace),next(forces))
        for s in [*pairs,trace,forces,readback,clock]:
            marker = object()
            require(next(s,marker) is marker, "Extra catch stream data")
    return batch_report(states)


def inspect_role(folder,c,audit,*,family=None,record=Record):
    if family is None:
        import creature_front_response as family
    role = c["tuck_role"]
    order = family.assignments(role)
    count = len(order)
    require(family.validates_capture(c) and len(c["cells"])==count==audit["gpu_worlds"]
            and audit["ok"] is True and audit["synthetic"] is False and audit["reader_world_build_count"]==0
            and audit["controller_rows_replayed"]==1440*count
            and audit["native_rows_verified"]==audit["contact_reactions"]["samples_verified"]==7200*count
            and audit["readback"]["reference_observations_checked"]==(1440*count if role=="route" else 0)
            and audit["gpu_batches"]==len(audit["batches"])==count//4
            and not audit["physical_acceptance_authority"] and not audit["release_authority"],
            "Incomplete catch replay")
    rows = []
    for i,block in enumerate(audit["batches"]):
        group = c["cells"][4*i:4*i+4]
        require(block["batch_id"]==f"batch_{i:03d}" and block["cell_indices"]==list(range(4*i,4*i+4))
                and block["audit"]["ok"] is True and block["audit"]["contact_reactions"]["samples_verified"]==28800
                and all(same(family.declaration_for(role,*order[j]),cell)for j,cell in enumerate(group,4*i)),
                "Incomplete catch group")
        rows.extend(open_batch(Path(folder)/"native"/block["batch_id"],group,family,record))
    return dict(coverage=family.coverage_metrics(rows,role),observations=rows)
