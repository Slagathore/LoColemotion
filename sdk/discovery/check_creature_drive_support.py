"""Reconstruct the four-arm comparison from signed source roles and every retained solve."""

import json
import os

from check_creature_drive_delay import verify
import creature_support_readback


if __name__ == "__main__":
    proof = verify(os.environ["LOCO_DRIVE_AUDIT"], creature_support_readback)
    print(json.dumps(proof, allow_nan=False, separators=(",", ":")))
