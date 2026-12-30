"""Recount the standing windows from full native movement and independently decoded load."""
import math
from check_creature_tuck_motion import decoded
from creature_batch import require


def streak(mask):
    first = last = longest_at = end = None
    total = best = tail = 0
    index = 0
    while index < len(mask):
        if not mask[index]:
            index += 1
            tail = 0
            continue
        begin = index
        while index < len(mask) and mask[index]:
            index += 1
        if first is None:
            first = begin+1
        last, tail = index, index-begin
        total += tail
        if tail > best:
            best = tail
            longest_at = begin+1
        if tail >= 300 and end is None:
            end = begin+300
    return dict(first=first, last=last, count=total, longest=best,
                first_longest_start=longest_at, terminal=tail, first_300_end=end)


class StandingReader:
    """Retain six booleans and a load flag per step. Discard raw rows as they pass."""

    def __init__(self, body):
        anatomy = body["compiled"]["morphology"]["morphology_spec"]
        height = body["compiled"]["geometry"]["initial_torso_center_y_m"]
        extremities = {z["body_id"]+"_geom" for z in anatomy["contact_sites"]}
        order = body["spec"]["geom_names"]
        require(len(order) == 10 and order[0:2] == ["ground", "torso_geom"]
                and {order.index(g) for g in extremities} == {3, 5, 7, 9} and len(anatomy["joints"]) == 8
                and math.isfinite(height) and height > 0., "Unbound standing body")
        self.geometry = anatomy, height, extremities, order
        self.expected = ("alignment", "height", "angular_speed", "joint_limits", "four_contacts", "torso_clear")
        self.flags, self.loads = [], []

    def observe(self, s, force):
        flags, loads = self.flags, self.loads
        anatomy, height, extremities, order = self.geometry
        i = len(flags)+1
        require(i <= 7200, "Extra catch sample")
        q, v = s["qpos"], s["qvel"]
        require(type(s["step"]) is type(force["step"]) is int and s["step"] == i == force["step"]
                and len(v) == 14 and len(q) == 15 and all(math.isfinite(x) for x in q+v)
                and abs(sum(x*x for x in q[3:7])-1.) <= 128*2**-23, "Inconsistent catch clocks")
        levels = 1.-(q[4]*q[4]+q[5]*q[5])*2.
        finite = [axis["lower_limit_rad"] <= angle <= axis["upper_limit_rad"]
                  for axis, angle in zip(anatomy["joints"], q[7:], strict=True)]
        contacts = set()
        for point in s["contacts"]:
            geom = point["geom"]
            require(len(geom) == 2 and all(type(g) is int and 0 <= g < 10 for g in geom)
                    and geom.count(0) == 1, "Invalid foot identity")
            contacts.add(order[max(geom)])
        bearing, _, _ = decoded(force, s)
        require(all(order[g] in contacts for g in bearing), "Unsupported solved load")
        loads.append({3, 5, 7, 9} <= set(bearing))
        flags.append((levels >= .95, q[2]/height >= .75,
                      math.sqrt(v[3]*v[3]+v[4]*v[4]+v[5]*v[5]) <= .5, all(finite),
                      extremities <= contacts, order[1] not in contacts))
        return bearing

    def finish(self):
        flags, loads, expected = self.flags, self.loads, self.expected
        require(len(flags) == len(loads) == 7200, "Incomplete catch reader")
        def failures(j):
            return [name for k, name in enumerate(expected) if not flags[j][k]]
        mask = [all(row) for row in flags]
        readings = {}
        for n in (240, 1320, 7200):
            joints = [j+1 for j in range(n) if not flags[j][3]]
            lost = next(([j+1, failures(j)] for j in range(1,n) if mask[j-1] and not mask[j]), None)
            readings[str(n)] = dict(supported=streak(mask[:n]), loaded=streak(loads[:n]),
                supported_loaded=streak([mask[j] and loads[j] for j in range(n)]),
                angular_speed_only_while_loaded=streak([loads[j] and failures(j) == ["angular_speed"] for j in range(n)]),
                joint_first=joints[0] if joints else None, joint_solves=len(joints), first_loss=lost)
        counts = {name: sum(not row[j] for row in flags[-300:]) for j, name in enumerate(expected)}
        first = next(([j+1, failures(j)] for j in range(6900,7200) if not mask[j]), None)
        complete = all(mask[-300:])
        return dict(windows=readings, terminal_missing=counts, first_terminal_failure=first,
                    last_300_supported=complete, stood=complete and not joints)


def standing_evidence(records, body):
    require(len(records["trace"]) == len(records["reactions"]) == 7200, "Incomplete ending")
    reader = StandingReader(body)
    for sample, force in zip(records["trace"], records["reactions"], strict=True):
        reader.observe(sample,force)
    return reader.finish()
