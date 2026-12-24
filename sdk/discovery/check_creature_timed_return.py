"""Reconstruct the Rapier return times and four matched histories from original logs."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True, signed=True, stride=True, lean=True, timed=True),
                     allow_nan=False, separators=(",", ":")))
