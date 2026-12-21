"""CPU observations and the original prepared comparison, with full solver order retained."""

from creature_batch import require
import creature_prepared_turn as prepared
import creature_turn_outcomes as results


class PreparedScore:
    """Replayed controller values are already compared exactly, including the turn latch."""

    def __init__(self, spec, creature):
        self.height = creature["compiled"]["geometry"]["initial_torso_center_y_m"]
        self.index = spec["index"]
        self.release = self.reason = self.first_gap = self.first_torso = None
        self.brake = self.window = self.gaps = self.torsos = self.positive_loads = 0

    def command(self, t, action, observation):
        data = action["resolution"]
        if data.get("brief_brake"):
            self.brake += 1
        if data["spread_release"] and self.release is None:
            self.release = t
            if self.index < 2:
                self.reason = data["turn"]["reason"]
            else:
                height = action["request"]["state"]["base_pose_world"]["position_m"]["y"]
                self.reason = "upright" if data["observed_up_dot"] >= .9 and height >= .6*self.height else "deadline"
        require(data["spread_release"] is (self.release is not None), "Released leg resumed spread")

    def solve(self, row, info):
        self.positive_loads += bool(info["positive"])
        if 361 <= row["step"] <= 720:
            self.window += 1
            if not info["at_floor"] & {3, 5, 7, 9}:
                self.first_gap = self.first_gap or row["step"]
                self.gaps += 1
            if 1 in info["at_floor"]:
                self.first_torso = self.first_torso or row["step"]
                self.torsos += 1

    def finish(self):
        require(self.release is not None and 0 <= self.release <= 72, "Missing prepared release")
        return dict(release=self.release, reason=self.reason, brake=self.brake, window=self.window,
                    first_gap=self.first_gap, first_torso=self.first_torso, gaps=self.gaps, torsos=self.torsos,
                    positive_loads=self.positive_loads, candidate_index=self.index)


def validate_turn(r, spec):
    k = spec["index"]
    require(type(k) is int and 0 <= k < 4 and r["candidate_index"] == k
            and spec["arm"] == prepared.NAMES[k] and (r["sign"], r["inward"]) == (spec["sign"], spec["inward"])
            and 0 <= r["terminal"] <= r["longest"] <= r["steps"]
            and 0 <= r["violations"] <= r["steps"] and 0 <= r["positive_loads"] <= r["steps"]
            and r["eligible"] is (not r["violations"] and r["terminal"] >= 300)
            and r["window"] == min(r["steps"]-360, 360), "Wrong prepared role or outcome")
    for total, first in (("gaps", "first_gap"), ("torsos", "first_torso")):
        require(0 <= r[total] <= r["window"] and (r[total] == 0) == (r[first] is None)
                and (r[first] is None or 361 <= r[first] <= 360+r["window"]), "Prepared contact interval")
    t = r["release"]
    require(type(t) is int and 0 <= t <= 72 and r["brake"] == (0 if k == 2 else min(t, 12))
            and (r["reason"] == "turn" and k == 0 and 14 <= t < 72
                 or r["reason"] == "fixed" and k == 1 and t == 66
                 or r["reason"] == "deadline" and k != 1 and t == 72
                 or r["reason"] == "upright" and t <= (66 if k == 1 else 72)), "Impossible prepared clock")


def original_edge(edge, end):
    # Keep CPU-only warm starts and solver work in the raw table. Include the earliest
    # of each relevant channel when applying the same delivery veto to the original grade.
    raw = edge["first"]
    events = {}
    for label, fields in (("incoming", ("warm", "prepared")), ("observed", ("observation",)),
                          ("ctrl", ("numeric",)), ("target", ("numeric",)), ("command", ("command",)),
                          ("motor", ("force",)), ("state", ("state",)), ("feet", ("feet",)),
                          ("reaction", ("reaction",)), ("contact", ("geometry",)),
                          ("constraint", ("solver", "constraint")), ("ctrl_signed_zero", ("signed_zero",)),
                          ("target_signed_zero", ("signed_zero",))):
        at = [raw[k] for k in fields if k in raw]
        if at:
            events[label] = min(at)
    word = min((raw[k] for k in ("numeric", "signed_zero") if k in raw), default=None)
    require(raw.get("control") == raw.get("request") == word and bool(events) == bool(raw),
            "Control or target history mismatch")
    valid = results.delivery(events, end)
    require(valid == (not raw or edge["delivered"]), "Disputed CPU delivery")
    return dict(first=events, delivered=valid)


def packet(group, rows):
    cells = []
    for k, name in enumerate(group["ids"][:4]):
        z = rows[name]
        rec = dict(z, roll=1.45*z["sign"], arm=k, toward=z["inward"], samples=z["steps"], active=z["nonzero"] > 0)
        cells.append(rec)
    return dict(cells=cells, edges={f"{a}:{b}": original_edge(group["edges"][f"{a}:{b}"], cells[a]["steps"])
                                  for a in range(4) for b in range(a+1, 4)})


def decision(route, rows, groups, pairs):
    panels = [packet(group, rows) for group in groups]
    if route:
        require(len(pairs) == 2 and all(not p["first"] and p["grade_equal"] for p in pairs),
                "Nonidentical prepared hold copies")
        result = prepared.rehearsal(panels)
        require(all(e["delivered"] for panel in panels for e in panel["edges"].values()),
                "A different history preceded a prepared command")
        # The production rehearsal describes the original eight arms. The two new
        # controls are additional worlds and are counted explicitly in this report.
        return dict(complete=True, worlds=10, repeat_pairs=2, decisions=740, samples=3700,
                    releases=result["releases"], reasons=result["reasons"],
                    endpoint_authority=False, release_authority=False), None
    require(len(panels) == 12 and not pairs, "Prepared main denominator")
    return None, results.grade(dict(prepared_inward=panels[:6], prepared_outward=panels[6:]))
