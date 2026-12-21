"""Validate every exchange filename and keep bounded read diagnostics separate."""

import json
import re

from creature_batch import require


def audit_names(names, read, steps, host):
    require(type(steps) is int and 0 < steps < 10000, "Invalid exchange length")
    require(host in ("mujoco", "rapier_parry", "godot_jolt"), "Unknown observer")
    require(len(names) == len(set(names)), "Duplicate exchange name")
    expected = {f"ask_{t:04d}.json" for t in range(steps + 1)}
    expected.update(f"reply_{t:04d}.json" for t in range(steps))
    metadata = {"stdout.log", "stderr.log", "contained.permit", "leaf.json", "cleanup.json",
                "world-claimed.txt", "control.jsonl"}
    if host == "mujoco":
        metadata.add("samples.jsonl")
    access = {}
    for filename in names:
        require(
            not filename.lower().endswith(".writing") and filename.lower() != "abort.txt",
            "Incomplete feedback publication",
        )
        if filename in expected:
            expected.remove(filename)
            continue
        if filename in metadata:
            continue
        parts = re.fullmatch(r"(ask|reply)_([0-9]{4})\.access\.json", filename)
        require(parts is not None, "Unrecognized exchange file")
        message = filename.removesuffix(".access.json") + ".json"
        require(message in names and message not in access, "Orphan read diagnostic")
        raw = read(filename)
        witness = json.loads(raw)
        require(
            type(witness) is dict and set(witness) == {"file", "failures"}
            and witness["file"] == message
            and json.dumps(witness, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n" == raw,
            "Wrong read diagnostic",
        )
        faults = witness["failures"]
        require(type(faults) is list and 1 <= len(faults) <= 6, "Read retry budget")
        for i, refusal in enumerate(faults):
            require(
                type(refusal) is dict and type(refusal.get("attempt")) is int and refusal["attempt"] == i,
                "Read retry order",
            )
            if parts[1] == "reply" and host != "mujoco":
                if host == "rapier_parry":
                    valid = (set(refusal) == {"attempt", "os_error"} and type(refusal["os_error"]) is int
                             and refusal["os_error"] in (5, 32, 33))
                else:
                    valid = (set(refusal) == {"attempt", "open_error"}
                             and refusal["open_error"] in ("file_no_permission", "file_in_use", "open_refused"))
                require(valid, "Unverified native reply access")
                continue
            require(
                set(refusal) == {"attempt", "errno", "winerror"}
                and type(refusal["errno"]) is int
                and (type(refusal["winerror"]) is int and refusal["winerror"] in (5, 32, 33)
                     or refusal["winerror"] is None and refusal["errno"] == 13),
                "Unrecognized access refusal",
            )
        access[message] = len(faults)
    require(not expected, "Missing exchange")
    return access
