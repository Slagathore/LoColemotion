"""Reconstruct ordinary-body reset geometry and the recorded impact and rotation."""

import json
import os

from check_creature_drive_delay import verify
from creature_cpu_readback import IMPACT


if __name__ == "__main__":
    print(json.dumps(verify(os.environ["LOCO_DRIVE_AUDIT"], IMPACT), allow_nan=False, separators=(",", ":")))
