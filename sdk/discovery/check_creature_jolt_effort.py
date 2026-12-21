"""Reconstruct the two Jolt builds, CPU and Rapier without launching a world."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True),
                     allow_nan=False, separators=(",", ":")))
