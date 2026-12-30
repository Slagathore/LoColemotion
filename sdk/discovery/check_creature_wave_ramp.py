"""Reconstruct the Rapier speed cue and two restoration ramps from original logs."""

import json
import os

from check_creature_feedback import inspect_feedback


if __name__ == "__main__":
    print(json.dumps(inspect_feedback(os.environ["LOCO_FEEDBACK_AUDIT"], effort=True, signed=True, stride=True,
                                      lean=True, tail=True, ramp=True),
                     allow_nan=False, separators=(",", ":")))
