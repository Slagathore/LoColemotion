"""Passive CPU solver telemetry. No inverse dynamics call or additional physics step."""

import math

from creature_batch import require
from creature_point_history import equal

FIELDS = ("improvement", "gradient", "lineslope", "nactive", "nchange", "neval", "nupdate")


def layout(model):
    import mujoco as mj
    return dict(rows=model.M_rownnz.tolist(), offsets=model.M_rowadr.tolist(), columns=model.M_colind.tolist(),
                statistics=[mj.mjNISLAND, mj.mjNSOLVER], solver=int(model.opt.solver),
                iterations=int(model.opt.iterations), tolerance=float(model.opt.tolerance),
                enabled=int(model.opt.enableflags), disabled=int(model.opt.disableflags))


def indices(spec):
    """Decode the lower triangular CSR representation in the pinned MuJoCo 3.11 runtime."""
    rows, offsets, columns = spec["rows"], spec["offsets"], spec["columns"]
    require(len(rows) == len(offsets) == 14 and spec["statistics"] == [20, 200]
            and 0 < spec["iterations"] <= 200 and math.isfinite(spec["tolerance"]) and spec["tolerance"] >= 0,
            "Missing mass matrix or solver layout")
    result = []
    for i, (n, start) in enumerate(zip(rows, offsets, strict=True)):
        cols = columns[start:start+n]
        require(start == len(result) and n > 0 and len(cols) == n
                and cols == sorted(set(cols)) and cols[0] >= 0 and cols[-1] == i, "Bad mass matrix row")
        result.extend((i, j) for j in cols)
    require(len(result) == len(columns), "Unaccounted inertia values")
    return result


def residual(positions, values, acceleration, smooth, forces):
    terms = [[-s, -c] for s, c in zip(smooth, forces, strict=True)]
    for (i, j), coefficient in zip(positions, values, strict=True):
        terms[i].append(coefficient * acceleration[j])
        if i != j:
            terms[j].append(coefficient * acceleration[i])
    return list(map(math.fsum, terms))


def snapshot(d, before, addresses):
    counts = d.solver_niter.tolist()
    records = []
    for island, n in enumerate(counts):
        require(0 <= n <= 200, "Solver history truncated")
        if n:
            block = []
            for i in range(n):
                stat = d.solver[island * 200 + i]
                block.append([getattr(stat, key) for key in FIELDS])
            records.append(dict(island=island, iterations=block))
    mass, qacc, smooth = d.M.tolist(), d.qacc.tolist(), d.qfrc_smooth.tolist()
    return dict(before=before, after=d.qacc_warmstart.tolist(), acceleration=qacc, smooth=smooth,
                mass=mass, residual=residual(addresses, mass, qacc, smooth, d.qfrc_constraint.tolist()),
                islands=int(d.nisland), counts=counts, iterations=records)


def verify(record, previous, positions, config, forces):
    """Use a dense product in the replay, independent of the worker's sparse accumulation."""
    require(equal(previous, record["before"]) and len(record["mass"]) == len(positions)
            and all(len(record[k]) == 14 for k in ("before", "after", "acceleration", "smooth", "residual"))
            and len(forces) == 14 and len(record["counts"]) == 20 and 0 <= record["islands"] <= 20
            and all(type(n) is int and 0 <= n <= config["iterations"] for n in record["counts"]),
            "Solver cold start, warm history, or dimensions")
    require([v["island"] for v in record["iterations"]] == [i for i, n in enumerate(record["counts"]) if n],
            "Missing island trace")
    for part in record["iterations"]:
        require(len(part["iterations"]) == record["counts"][part["island"]]
                and all(len(row) == len(FIELDS) and all(math.isfinite(x) for x in row)
                        and all(type(x) is int and x >= 0 for x in row[3:]) for row in part["iterations"]),
                "Invalid iteration trace")
    dense = [[0.] * 14 for _ in range(14)]
    for (i, j), m in zip(positions, record["mass"], strict=True):
        require(math.isfinite(m) and (i != j or m > 0), "Nonfinite or singular inertia")
        dense[i][j] = dense[j][i] = m
    for i, row in enumerate(dense):
        terms = [x*y for x, y in zip(row, record["acceleration"], strict=True)]
        result = math.fsum([*terms, -forces[i], -record["smooth"][i]])
        require(math.isfinite(result) and result == record["residual"][i], "Generalized force residual drift")
    return max(map(abs, record["residual"])), max(record["counts"])


def world_wrench(frame, local):
    require(len(frame) == 9 and len(local) == 6, "Contact wrench dimensions")
    return [math.fsum(frame[i*3 + j] * local[i+k] for i in range(3))
            for k in (0, 3) for j in range(3)]


def reactions(row):
    return [world_wrench(contact["frame"], response["wrench"])
            for contact, response in zip(row["contacts"], row["reactions"], strict=True)]
