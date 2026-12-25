"""Reconstruct the Rapier cycle warning and all four motor programs from original logs."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True, signed=True, stride=True,
                                      lean=True, plant=True, reach=True, cycle=True),
                     allow_nan=False, separators=(",", ":")))
