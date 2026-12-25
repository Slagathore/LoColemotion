"""Check immutable files and archived zero-world receipts before an offline read."""

import hashlib
import json
import math

DENIED = ("automatic_adoption", "physical_acceptance_authority", "training_data_authority",
          "model_trained", "qualification_authority", "equivalence_authority",
          "challenge_execution_authority", "release_authority")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def finite(values, size):
    require(len(values) == size and all(type(x) in (int, float) and math.isfinite(x) for x in values),
            "Expected a complete finite vector")
    return values


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bytes_for(root, item):
    file = root / item["path"]
    require(file.resolve(strict=True) == file and file.is_relative_to(root), "Evidence outside its directory")
    raw = file.read_bytes()
    require(len(raw) == item.get("byte_length", item.get("bytes")) and sha(raw) == item["sha256"],
            "Changed input " + item["path"])
    return raw


def retained(archive, record):
    path = archive / record["archive_relative_path"]
    require(path.resolve(strict=True) == path and path.parent == archive, "Wrong receipt root")
    return path, json.loads(bytes_for(path, record["receipt"]))


def analysis(archive, record):
    folder, receipt = retained(archive, record)
    require(receipt["ok"] and receipt["exit_code"] == 0 and receipt["source_and_input_receipts_unchanged"]
            and receipt["world_build_count"] == receipt["solver_steps"] == 0
            and not any(receipt[k] for k in ("physical_acceptance_authority", "release_authority",
                                            "training_data_authority")), "Unverified input reader")
    require(all(receipt[key] == record[key] for key in ("invocation", "stdout", "stderr"))
            and not bytes_for(folder, receipt["stderr"]), "Input reader streams")
    invocation = json.loads(bytes_for(folder, receipt["invocation"]))
    require(invocation["input_receipts"] == receipt["input_receipts"], "Input reader bindings")
    return json.loads(bytes_for(folder, receipt["stdout"]))
