"""Independent CPU placed support reconstruction from the published contract and raw bytes."""

import json
import os

from check_creature_drive_delay import verify
from creature_cpu_readback import FOLD


if __name__ == "__main__":
    result = verify(os.environ["LOCO_DRIVE_AUDIT"], FOLD)
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
