"""Check the opening reversals against all retained starts, commands and solves."""

import json
import os

from check_creature_drive_delay import verify
import creature_reversal_readback


if __name__ == "__main__":
    proof = verify(os.environ["LOCO_DRIVE_AUDIT"], creature_reversal_readback)
    print(json.dumps(proof, allow_nan=False, separators=(",", ":")))
