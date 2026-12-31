"""Check the frozen, refused pilot as a clock fixture without admitting its result."""

import hashlib
import json
from pathlib import Path

from check_creature_catch_motion import confirm_rows
from check_creature_catch_score import independently_count
from check_creature_tuck_motion import strict
from creature_archive_location import archive_location
from creature_batch import bridge, require
from creature_catch_outcomes import open_batch
import creature_front_response as study
from creature_trajectory_diagnosis import Archive


def digest(obj):
    data = json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
    return hashlib.sha256(data).hexdigest()


def retained(root, name, expected):
    folder = root / name
    path = folder / "receipt.json"
    require(folder.parent==root and path.resolve(strict=True)==path, "Invalid fixture path")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected, "Changed retained receipt")
    return folder,json.loads(raw)


def inventory_split(names, expected, count):
    """Separate the old owner's compiler cache from its signed capture."""
    require(len(expected)==count and expected<=names, "Missing or duplicate recorded artifact")
    extra = names-expected
    for name in extra:
        path = Path(name)
        require(path.parts[:2]==("native","warp-cache") and ".." not in path.parts
                and path.suffix in (".cu",".ptx",".meta",".lto"), "Unexpected file outside the recorded inventory")
    return extra


def test_inventory(names, expected, count):
    """Model omissions, replacements and extra files without touching the archive."""
    sample = "independent-audit.json"
    require(sample in expected, "Missing audit record")
    other = "native/batch_000/warp-cache/scratch.ptx"
    probes = (
        (names-{sample},expected,count),
        ((names-{sample})|{"native/warp-cache/replacement.ptx"},expected,count),
        (names|{other},expected,count),
        (names|{"native/warp-cache/capture.jsonl"},expected,count),
        (names|{"native/batch_000/control-new.jsonl"},expected,count),
        (names,expected,count+1),
    )
    for args in probes:
        try:
            inventory_split(*args)
        except ValueError:
            continue
        raise ValueError("Changed archive accepted")
    return len(probes)


def check(core_path):
    d = study.design()
    pins = d["restart"]["pins"]
    failure,repair = [json.loads((study.ROOT/pins[k]["path"]).read_bytes())for k in ("refusal","repair")]
    archive = archive_location(study.ROOT.parent/"SporeSpore_Evidence")
    sources = repair["receipt_digests"]
    for name,sha in sources.items():
        retained(archive,name,sha)
    name = failure["owner"]["archive_relative_path"]
    refused = failure["failed_review"]["archive_relative_path"]
    folder,owner = retained(archive,name,sources[name])
    _,review = retained(archive,refused,sources[refused])
    require(not Path(refused).match(study.REVIEW_GLOB) and not review["ok"]
            and review["source_commit"]==owner["source_commit"]==failure["source_commit"]
            and review["input_receipts"]=={name:sources[name]} and owner["ok"] and owner["physical_started"]
            and owner["source_runtime_unchanged"] and owner["zero_world_gate_passed"]
            and not owner["synthetic"] and not owner["source_status"], "Unrecognized refused pilot")

    # Read the old packet unchanged. Neither the production checker for a new
    # route nor its admission path can accept this earlier version.
    c = owner["contract"]
    require(c["study"]=="front_response_v1" and c["tuck_role"]=="route"
            and c["campaign_id"]=="creature_front_response_route_v1"
            and len(c["cells"])==40 and c["seed"]==study.SEED and c["outer_steps"]==1440
            and c["internal_steps_per_outer"]==5 and c["timestep_s"]==1/600
            and hashlib.sha256(core_path.read_bytes()).hexdigest()==c["core_sha256"],
            "Different original capture")
    try:
        study.validates_capture(c)
    except ValueError:
        pass
    else:
        raise ValueError("Earlier route passed successor admission")
    audit = owner["audit"]
    require(audit["ok"] and audit["controller_rows_replayed"]==57600 and audit["native_rows_verified"]==288000
            and audit["contact_reactions"]["samples_verified"]==288000
            and audit["readback"]["reference_observations_checked"]==57600,
            "Missing original timing observations")
    role = study.declaration("route")
    study.expand(role)
    require(strict(role["cells"],c["cells"]),"Different controller assignments")

    archive_data = Archive(folder,owner)
    names = set(archive_data.inventory)
    found = set()
    for path in folder.rglob("*"):
        if path==folder/"receipt.json":
            continue
        require(path.resolve(strict=True)==path, "Redirected fixture path")
        if path.is_file():
            found.add(path.relative_to(folder).as_posix())
    excluded = inventory_split(found,names,len(owner["artifacts"]))
    rejected = test_inventory(found,names,len(owner["artifacts"]))
    require(strict(audit,archive_data.document("independent-audit.json")), "Changed original audit")
    rows = []
    for group in range(10):
        cells = c["cells"][group*4:group*4+4]
        rows.extend(open_batch(folder/"native"/f"batch_{group:03d}",cells,study))
    expected = repair["record_hashes"]["original"]
    require(digest(rows)==expected==repair["record_hashes"]["diagnostic"],"Original records changed")
    core = bridge.LocomotionCore(core_path)
    rebuilt = confirm_rows(archive_data,c,owner["preflight"]["bindings"],core,rows)
    agreement = independently_count(rebuilt,"route")
    require(len(rows)==len(rebuilt)==40 and strict(rows,rebuilt) and digest(rebuilt)==expected
            and strict(agreement,owner["comparison_route_coverage"])
            and strict(study.coverage_metrics(rows,"route"),agreement), "Clock disagreement")
    for key in names:
        if key not in archive_data.verified:
            for _ in archive_data.lines(key):
                pass
    require(names==set(archive_data.verified), "Incomplete archive check")
    for key,sha in sources.items():
        retained(archive,key,sha)
    return dict(schema_version="locolemotion_front_response_fixture_v2",ledger_scope=d["ledger_scope"],
                source=owner["source_commit"],owner=name,failed_reader=refused,original=expected,rebuilt=digest(rebuilt),
                owner_files=len(names),excluded_cache_files=len(excluded),inventory_refusals=rejected,
                cells=len(rows),commands=57600,solves=288000,original_review_rejected=True,
                route_authority=False,comparison_authority=False,world_build_count=0,solver_steps=0,
                physical_acceptance_authority=False,training_data_authority=False,release_authority=False)
