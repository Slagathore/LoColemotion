"""Independent CPU stopping distance reconstruction from the published contract and raw bytes."""

import json
import os

from check_creature_drive_delay import verify
from creature_cpu_readback import STOP


if __name__ == "__main__":
    result = verify(os.environ["LOCO_DRIVE_AUDIT"], STOP)
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))
