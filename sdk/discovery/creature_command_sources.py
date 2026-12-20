"""Shared source and input checks. None of the helpers constructs a world."""
from pathlib import Path

from creature_batch import require
from creature_command_packet import compile_packets, encode
from run_creature_host_caps import ROOT, D, ARCHIVE, sha, load


def checked(root, ref):
    path = (root/ref["path"]).resolve(strict=True)
    require(path.is_relative_to(root.resolve()) and path.is_file() and
            path.stat().st_size == ref.get("byte_length", ref.get("bytes")) and
            sha(path) == ref["sha256"], "Changed archive or source input")
    return path


def verification(binding):
    folder = ARCHIVE / binding["archive_relative_path"]
    receipt = load(checked(folder,binding["receipt"]))
    require(receipt["ok"] is True and receipt["exit_code"] == 0 and
            receipt["source_and_input_receipts_unchanged"] is True and
            receipt["source_commit"] == binding["source_commit"], "Earlier verifier failed")
    for key in ("invocation","stdout","stderr"):
        require(binding[key]==receipt[key], "Verification stream binding")
        checked(folder,receipt[key])
    for path,digest in receipt["input_receipts"].items():
        require(sha(ARCHIVE/path/"receipt.json")==digest, "Changed receipt predecessor")
    return load(folder/"stdout.log")


def bound_inputs(plan, revision):
    """Read the two unmodified command sources and their disjoint checks."""
    caps = load(checked(ROOT,plan["caps"]))
    delivery = load(checked(ROOT,plan["delivery"]))
    require(caps["source_commit"] == delivery["source_commit"] == plan["source_parent_commit"]
            and delivery["report"]["predecessor_faults_exact"] and
            delivery["report"]["by_arm"]["after"] == dict(matched=96,expected_total=96,complete=True)
            and caps["review"]["matched"] == dict(mujoco=16,rapier_parry=16,godot_jolt=10),
            "Expected delivery or adapter results missing")
    require(verification(delivery["independent_reader"])==delivery["report"] and
            verification(delivery["primary"])["rows"]==delivery["observations"],
            "Host dispatch evidence changed")
    limits = verification(caps["reader"])
    require(limits.pop("plan")==caps["declaration"] and limits==caps["review"] and
            limits["scientific_result"] and all(v["host"]=="godot_jolt" and
            v["fields"]==["parse"] for v in limits["failures"]) and
            len(limits["failures"])==6, "Wrong adapter discrepancy")
    folder = ARCHIVE / limits["archive_relative_path"]
    old = load(checked(folder,limits["receipt"]))
    require(old["ok"] and old["source_runtime_unchanged"] and
            encode(old["result"])==encode(caps["projection"]), "Adapter comparison drift")
    for ref in old["artifacts"]:
        checked(folder,ref)
    prepared = load(folder/"prepared.json")
    record = caps["input_commands"]
    first = verification(record["command_reader"])
    second = verification(record["verification"])
    require(encode(record["reconstruction"]) == encode(second) and record["complete_signed_agreement"]
            and second["command_packets"]==48 and second["substeps"]==80, "Unverified mapping")
    basis = record["declaration"]
    directory = ARCHIVE/basis["archive"]
    require(sha(directory/"receipt.json")==basis["owner_sha256"] and
            sha(ROOT/basis["source"])==basis["record_sha256"] and
            basis["core_sha256"] == plan["runtime"]["core"], "Command provenance")
    sources = load(directory/"receipt.json")
    require(sources["ok"] and not sources["synthetic"], "Missing original commands")
    for check in second["streams"]:
        for field in ("controller","trace"):
            files = [ref for ref in sources["artifacts"] if ref["sha256"]==check[field] and
                     ref["path"].startswith("native/batch_") and ref["path"].endswith("/"+field+".jsonl")]
            require(len(files)==1, "Command stream not unique")
            checked(directory,files[0])
    return compile_packets(plan,prepared,first,second,revision), caps["projection"]["results"]
