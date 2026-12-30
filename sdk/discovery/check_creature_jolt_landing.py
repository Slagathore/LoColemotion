"""Reconstruct every prepared metered Jolt placement from original logs."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True, signed=True, landing=True, metered_drop=True),
                     allow_nan=False, separators=(",", ":")))
