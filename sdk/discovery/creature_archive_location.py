"""Resolve this host's retained output root before creating any run directory."""

import hashlib
import json
from pathlib import Path
import stat

from creature_batch import require

ROOT = Path(__file__).resolve().parents[2]
RELOCATION = ROOT / "proof/receipts/evidence-storage-relocation-20261024.json"
RELOCATION_SHA = "210a494beeddf10ea64df0671f656cb002175e569944124d67815236ed275706"


def check_location(*, recorded, logical, target, resolved, direct, tag, attributes, devices):
    source_disk, link_disk, archive_disk = devices
    require(
        logical == recorded
        and logical != target
        and target.is_absolute()
        and target.drive != logical.drive
        and resolved == direct == target
        and tag == stat.IO_REPARSE_TAG_MOUNT_POINT
        and attributes & stat.FILE_ATTRIBUTE_DIRECTORY
        and not (attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        and link_disk == archive_disk
        and archive_disk != source_disk,
        "Evidence relocation is missing or changed. No local fallback.",
    )
    return target


def archive_location(logical):
    data = RELOCATION.read_bytes()
    require(hashlib.sha256(data).hexdigest() == RELOCATION_SHA, "Evidence relocation receipt changed")
    move = json.loads(data)
    target = Path(move["physical_root"])
    # Resolve only after checking that both names exist. Never create the root.
    require(logical.is_dir() and target.is_dir(), "Evidence volume unavailable")
    return check_location(
        recorded=Path(move["logical_root"]),
        logical=logical,
        target=target,
        resolved=logical.resolve(strict=True),
        direct=target.resolve(strict=True),
        tag=logical.lstat().st_reparse_tag,
        attributes=target.lstat().st_file_attributes,
        devices=(ROOT.stat().st_dev, logical.stat().st_dev, target.stat().st_dev),
    )
