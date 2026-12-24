"""Reconstruct paired Rapier alarms and misses without launching a world."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True, signed=True, warning=True),
                     allow_nan=False, separators=(",", ":")))
