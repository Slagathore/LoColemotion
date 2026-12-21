"""Offline, finite caller-continuity check for a trusted resolver.

The owner supplies a separate episode identity and the current expected
step. Only a previously verified resolution can advance the stored state.
There is no training, durable store or host integration in this experiment.
"""

import json


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def identity(request):
    return encoded([
        request["descriptor"], request["provider_id"], request["expected_provider_version"],
        request["expected_model_id"], request["expected_model_sha256"],
        request["expected_training_corpus_id"], request["expected_training_corpus_sha256"],
    ])


class Episode:
    """An owner holds one of these per episode, discarding it on termination."""

    def __init__(self, name, trusted_request):
        self._name = name
        self._identity = identity(trusted_request)
        self._state = encoded(trusted_request["provider_memory"])
        self._step = trusted_request["state"]["semantic_step"]
        state = trusted_request["provider_memory"]
        if (type(name) is not str or not name or state["reset_epoch"] != 0
                or type(self._step) is not int or self._step not in (0, 1)
                or state["sequence"] != self._step or state["weights_mutated"] is not False
                or state["provider_id"] != trusted_request["provider_id"]):
            raise ValueError("Missing registered origin")
        self._used = self._step
        self._pending = None

    def snapshot(self):
        return (self._name, self._identity, self._state, self._step, self._used)

    def begin(self, name, request, digest):
        # This check is in addition to normal typed input and digest validation.
        if self._pending is not None:
            raise ValueError("Resolution pending")
        if self._used >= 3:
            return False
        if (type(name) is not str or name != self._name or identity(request) != self._identity
                or type(request["state"]["semantic_step"]) is not int
                or request["state"]["semantic_step"] != self._step
                or encoded(request["provider_memory"]) != self._state):
            return False
        if type(digest) is not str or not digest or not request["request_id"]:
            raise ValueError("Missing request binding")
        self._pending = (request["request_id"], digest)
        return True

    def finish(self, result):
        """Called with the independent resolver receipt for the pending request."""
        if self._pending is None or self._pending != (result["request_id"], result["request_sha256"]):
            raise ValueError("Stale resolution")
        prior = json.loads(self._state)
        state = result["next_memory"]
        if (result["provider_id"] != prior["provider_id"] or state["provider_id"] != prior["provider_id"]
                or state["weights_mutated"] is not False or state["schema_version"] != prior["schema_version"]
                or type(state["sequence"]) is not int or type(state["reset_epoch"]) is not int
                or result["physical_acceptance_authority"] or result["physics_state_modified"]
                or result["world_build_count"] != 0):
            raise ValueError("Untrusted state or authority")
        status = result["provider_status"]
        fallback = result["fallback_reason"]
        if (fallback in ("invalid_provider_response", "request_identity_mismatch")
                and status is None and result["adaptation_applied"] is False
                and result["deterministic_baseline_fallback_used"] is True and encoded(state) == self._state):
            self._pending = None
            return "fallback"
        if (fallback == "provider_reset" and status == "reset" and result["adaptation_applied"] is False
                and result["deterministic_baseline_fallback_used"] is True
                and state["reset_epoch"] == 1 and prior["reset_epoch"] == 0
                and state["sequence"] == 0 and state["opaque_state"] == {}):
            next_step, used, action = self._step, 0, "reset"
        elif (fallback == "none" and status == "applied" and result["adaptation_applied"] is True
              and result["deterministic_baseline_fallback_used"] is False
              and state["sequence"] == prior["sequence"] + 1
              and state["reset_epoch"] == prior["reset_epoch"]):
            next_step, used, action = self._step + 1, self._used + 1, "advance"
        else:
            raise ValueError("Unexpected memory transition")
        self._state = encoded(state)
        self._step, self._used = next_step, used
        self._pending = None
        return action
