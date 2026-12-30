"""Reconstruct ordinary-body reset geometry and the CPU landing transfer."""

import json
import os

from check_creature_drive_delay import verify
from creature_cpu_readback import LANDING


if __name__ == "__main__":
    print(json.dumps(verify(os.environ["LOCO_DRIVE_AUDIT"], LANDING), allow_nan=False, separators=(",", ":")))
