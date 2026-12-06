"""Pending comparison lifecycle checks; no owner provider is mocked as trusted."""
import copy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import pickle
import sys
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import owner_witness_context as context

EXAMPLES = json.loads((ROOT / "docs/design/owner-witness-proposal.examples.json").read_text())
T = 1_800_000_000_000_000_000


def pins():
    c = EXAMPLES["candidate"]
    r = c["receiver"]
    return context.ComparisonPins(
        c["scope"]["project_id"], c["scope"]["namespace"],
        c["acquisition"]["owner_id"], c["acquisition"]["manager_incarnation"],
        r["selection"]["current"]["service_id"], "http://127.0.0.1:8766", r["mode"],
        r["selection"]["current"]["run_id"], r["receiver_epoch"],
        r["configuration"]["generation"], r["configuration"]["digest"]["sha256"],
        c["producer"]["instance_id"], r["implementation"]["source_commit"])


class PendingContextTests(unittest.TestCase):
    def setUp(self):
        self.wall = T
        self.monotonic = 100_000_000_000
        wall = patch.object(context.time, "time_ns", side_effect=lambda: self.wall)
        mono = patch.object(context.time, "monotonic_ns", side_effect=lambda: self.monotonic)
        wall.start(); mono.start()
        self.addCleanup(wall.stop); self.addCleanup(mono.stop)
        with context._LOCK:
            context._ATTEMPTS.clear()
        self.addCleanup(context._ATTEMPTS.clear)
        self.reference = copy.deepcopy(EXAMPLES["request"]["declaration_manifest"])
        self.response = json.dumps(EXAMPLES["candidate"]).encode()

    def begin(self, selected=None):
        return context.begin_comparison(selected or pins(), self.reference, ["core.operator"])

    def error(self, code, call):
        with self.assertRaises(context.ComparisonError) as caught:
            call()
        self.assertEqual(caught.exception.code, code)

    def test_request_nonce_and_inputs_are_independent_immutable_comparison_data(self):
        selected = pins()
        first, second = self.begin(selected), self.begin()
        a, b = json.loads(first.request_bytes), json.loads(second.request_bytes)
        self.assertNotEqual(a["nonce"], b["nonce"])
        self.assertNotEqual(a["request_id"], b["request_id"])
        self.assertEqual(a["purpose"], "binding_witness_read")
        self.assertEqual(int(a["deadline_ns"]), T + context.BUDGET_NS)
        self.reference["digest"]["sha256"] = "0" * 64
        object.__setattr__(selected, "receiver_origin", "http://127.0.0.1:9999")
        self.assertEqual(json.loads(first.request_bytes), a)
        with patch.object(context.validation, "validate_content", return_value="comparison"):
            result = context.compare_response(first, self.response, {})
        self.assertEqual(result.receiver_origin, "http://127.0.0.1:8766")
        self.assertEqual(result.owner_authority, "unavailable")
        self.assertEqual(result.native_record_lineage, "unavailable")
        with self.assertRaises(FrozenInstanceError):
            result.mode = "legacy"

    def test_context_cannot_be_constructed_copied_pickled_or_restored(self):
        self.error("invalid_context", context.PendingWitnessContext)
        ctx = self.begin()
        for operation in (copy.copy, copy.deepcopy, pickle.dumps, json.dumps):
            with self.subTest(operation=operation.__name__), self.assertRaises(TypeError):
                operation(ctx)
        forged = object.__new__(context.PendingWitnessContext)
        self.error("invalid_context", lambda: context.compare_response(forged, self.response, {}))
        self.error("invalid_context", lambda: context.compare_response(json.loads(ctx.request_bytes), self.response, {}))

    def test_every_context_is_unqualified_including_forged_and_completed(self):
        ctx = self.begin()
        for candidate in (ctx, {}, None):
            self.error("owner_interface_unavailable", lambda: context.require_qualified_owner(candidate))
        with patch.object(context.validation, "validate_content", return_value="content-only"):
            context.compare_response(ctx, self.response, {})
        self.error("owner_interface_unavailable", lambda: context.require_qualified_owner(ctx))
        self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))

    def test_failure_consumes_before_any_retry(self):
        ctx = self.begin()
        with patch.object(context.validation, "validate_content", side_effect=ValueError("invalid content")) as validate:
            with self.assertRaises(ValueError):
                context.compare_response(ctx, b"invalid", {})
            self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))
        self.assertEqual(validate.call_count, 1)

    def test_wall_or_monotonic_deadline_and_clock_regression_refuse_before_parse(self):
        for advance_wall, advance_mono, code in ((context.BUDGET_NS, 0, "deadline_exceeded"),
                                                (0, context.BUDGET_NS, "deadline_exceeded"),
                                                (-1, 0, "clock_regression")):
            with self.subTest(code=code, advance_wall=advance_wall):
                self.wall, self.monotonic = T, 100_000_000_000
                ctx = self.begin()
                self.wall += advance_wall; self.monotonic += advance_mono
                with patch.object(context.validation, "validate_content") as validate:
                    self.error(code, lambda: context.compare_response(ctx, self.response, {}))
                    validate.assert_not_called()
                self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))

    def test_validation_time_is_included_in_total_budget(self):
        ctx = self.begin()
        def slow(*args, **kwargs):
            self.monotonic += context.BUDGET_NS
            return "content-only"
        with patch.object(context.validation, "validate_content", side_effect=slow):
            self.error("deadline_exceeded", lambda: context.compare_response(ctx, self.response, {}))

    def test_candidate_expiring_during_validation_is_not_returned(self):
        ctx = self.begin()
        response = copy.deepcopy(EXAMPLES["candidate"])
        response["acquisition"]["valid_until_ns"] = str(T + 100)
        def elapsed(*args, **kwargs):
            self.wall += 101
            self.monotonic += 101
            return "content-only"
        with patch.object(context.validation, "validate_content", side_effect=elapsed):
            self.error("candidate_expired", lambda: context.compare_response(ctx, json.dumps(response).encode(), {}))
        self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))

    def test_monotonic_regression_and_invalid_clock_refuse(self):
        for clock in (-1, 1.5, True, 99_999_999_999):
            with self.subTest(clock=clock):
                self.monotonic = 100_000_000_000
                ctx = self.begin()
                self.monotonic = clock
                self.error("clock_regression", lambda: context.compare_response(ctx, self.response, {}))

    def test_local_cancellation_and_concurrent_replay_cannot_return_success(self):
        ctx = self.begin()
        entered, resume = threading.Event(), threading.Event()
        result = []
        def validate(*args, **kwargs):
            entered.set()
            if not resume.wait(2):
                raise AssertionError("fixture coordination timed out")
            return "content-only"
        def run():
            try:
                result.append(context.compare_response(ctx, self.response, {}))
            except Exception as error:
                result.append(error)
        with patch.object(context.validation, "validate_content", side_effect=validate):
            worker = threading.Thread(target=run)
            worker.start()
            try:
                self.assertTrue(entered.wait(2))
                self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))
                context.cancel(ctx)
            finally:
                resume.set(); worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(result), 1)
        self.assertIsInstance(result[0], context.ComparisonError)
        self.assertEqual(result[0].code, "context_cancelled")

    def test_cancel_before_parse_is_terminal(self):
        ctx = self.begin()
        context.cancel(ctx)
        with patch.object(context.validation, "validate_content") as validate:
            self.error("context_consumed", lambda: context.compare_response(ctx, self.response, {}))
            validate.assert_not_called()

    def test_changed_pinned_selection_refuses_even_with_valid_content(self):
        for name, value in (("mode", "legacy"), ("receiver_run_id", "another-run"),
                            ("receiver_epoch", "another-epoch"), ("configuration_generation", 1),
                            ("configuration_digest", "f" * 64), ("exporter_instance_id", "77777777-7777-4777-8777-777777777777"),
                            ("receiver_source_commit", "e" * 40)):
            with self.subTest(pin=name):
                ctx = self.begin(replace(pins(), **{name: value}))
                with patch.object(context.validation, "validate_content", return_value="valid-content"):
                    self.error("selection_mismatch", lambda: context.compare_response(ctx, self.response, {}))

    def test_invalid_origins_cannot_become_fetch_targets_or_comparison_pins(self):
        for origin in ("https://127.0.0.1:8766", "http://localhost:8766", "http://127.0.0.1:8766/",
                       "http://127.0.0.1:8766?x=1", "http://127.0.0.1:65536", "http://127.0.0.1:080"):
            with self.subTest(origin=origin):
                self.error("invalid_comparison_pins", lambda: replace(pins(), receiver_origin=origin))

    def test_active_contexts_are_bounded(self):
        contexts = [self.begin() for _ in range(context.MAX_CONTEXTS)]
        self.error("comparison_capacity", self.begin)
        context.cancel(contexts[0])
        replacement = self.begin()
        self.assertIsInstance(replacement, context.PendingWitnessContext)
        self.error("invalid_context", lambda: context.compare_response(contexts[0], self.response, {}))


if __name__ == "__main__":
    unittest.main()
