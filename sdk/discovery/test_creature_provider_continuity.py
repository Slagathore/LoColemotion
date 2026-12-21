"""Synthetic session comparisons. No native engine, core call or persistent memory."""

from copy import deepcopy
import unittest

from creature_provider_continuity import Episode


def request(tick=0):
    return dict(
        request_id="r" + str(tick), provider_id="p", expected_provider_version="v",
        expected_model_id="m", expected_model_sha256="model", expected_training_corpus_id="c",
        expected_training_corpus_sha256="corpus", descriptor={"body": 0}, state=dict(semantic_step=tick),
        provider_memory=dict(schema_version="fixture", provider_id="p", sequence=tick, reset_epoch=0,
                             opaque_state=({} if not tick else {"x": tick}), weights_mutated=False),
    )


def response(tick=0):
    return dict(
        request_id="r" + str(tick), request_sha256="request", provider_id="p",
        next_memory=request(tick + 1)["provider_memory"], provider_status="applied", adaptation_applied=True,
        fallback_reason="none", deterministic_baseline_fallback_used=False,
        physical_acceptance_authority=False, physics_state_modified=False, world_build_count=0,
    )


def verify(ok):
    def refuse(call, *args):
        try:
            call(*args)
        except ValueError:
            ok(True)
            return
        ok(False)

    prior = request()
    episode = Episode("a", prior)
    prior["descriptor"]["body"] = 2
    prior["provider_memory"]["opaque_state"]["mutable"] = 1
    ok(not episode.begin("a", prior, "request"))
    refuse(Episode, "", request())
    refuse(Episode, "a", request(2))
    refuse(episode.finish, response())
    refuse(episode.begin, "a", request(), "")
    for k in ("descriptor", "expected_model_id", "expected_model_sha256", "expected_training_corpus_id",
              "expected_training_corpus_sha256", "provider_id", "expected_provider_version", "provider_memory"):
        changed = request()
        changed[k] = "other"
        ok(not episode.begin("a", changed, "request"))
    ok(not episode.begin("b", request(), "request"))
    ok(not episode.begin("a", dict(request(), state={"semantic_step": False}), "request"))
    for step in range(3):
        ok(episode.begin("a", request(step), "request"))
        refuse(episode.begin, "a", request(step), "request")
        state = episode.snapshot()
        receipt = response(step)
        for k, v in (("request_id", "old"), ("request_sha256", "other"), ("physical_acceptance_authority", True),
                     ("physics_state_modified", True), ("world_build_count", 1), ("provider_id", "other"),
                     ("adaptation_applied", False), ("fallback_reason", "provider_reset")):
            refuse(episode.finish, dict(receipt, **{k: v}))
        for k, v in (("weights_mutated", True), ("provider_id", "other"), ("sequence", step),
                     ("reset_epoch", 1), ("sequence", step + 2), ("sequence", True)):
            refuse(episode.finish, dict(receipt, next_memory=dict(receipt["next_memory"], **{k: v})))
        ok(episode.snapshot() == state)
        ok(episode.finish(receipt) == "advance")
        refuse(episode.finish, receipt)
        receipt["next_memory"]["opaque_state"] = {}
        ok(not episode.begin("a", request(step), "request"))
    ok(not episode.begin("a", request(3), "request"))
    for reason in ("invalid_provider_response", "request_identity_mismatch", "provider_reset"):
        left = Episode("a", request(1))
        right = Episode("b", request(1))
        state = left.snapshot()
        ok(left.begin("a", request(1), "request"))
        nxt = request(1)["provider_memory"]
        reset = reason == "provider_reset"
        if reset:
            nxt.update(opaque_state={}, reset_epoch=1, sequence=0)
        out = dict(response(1), next_memory=nxt, fallback_reason=reason, provider_status="reset" if reset else None,
                   adaptation_applied=False, deterministic_baseline_fallback_used=True)
        bad = deepcopy(out)
        bad["next_memory"]["sequence"] += 1
        refuse(left.finish, bad)
        ok(left.finish(out) == ("reset" if reset else "fallback"))
        ok((left.snapshot() == state) != reset)
        ok(right.begin("b", request(1), "request"))
        if reset:
            ok(not left.begin("a", request(1), "request"))
            ok(left.begin("a", dict(request(1), provider_memory=nxt), "request"))
            refuse(left.finish, out)


class ContinuityChecks(unittest.TestCase):
    def test_finite_guard(self):
        verify(self.assertTrue)
