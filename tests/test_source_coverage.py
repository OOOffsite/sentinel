"""Information-loss boundaries for the pinned scope-v1 metadata subset.

These are constructed legal OTLP fixtures matching exporter commit
1beecce96befec880a93f60b11d83b44d7347620, not live-source qualification.
Distinct source facts can yield the same retained observation, so consumers
cannot recover full histograms, category totals or item identity from history.
An intentional additive contract change should revisit these expectations.

Trace/scope rejection already has HTTP coverage in
test_receiver_transport.IntakeDiagnostics (test_each_existing_failure...).
"""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_module import CFG, NAMESPACE, envelope, kv, s, validate


START = "1796000000000000000"
OBSERVED = "1796000060000000000"
RECEIVED = int(OBSERVED) + 1
BOUNDS = [1, 5, 15, 60, 300, 900, 3600, 14400, 86400, 604800]


def histogram_payload(total, bucket_counts):
    """Three recorded intervals, using the pinned exporter's fixed seconds bins."""
    return envelope("metrics", [{
        "name": "openrig.queue.state.duration",
        "unit": "s",
        "description": "Recorded queue-state interval between observed transitions",
        "histogram": {
            "aggregationTemporality": 2,
            "dataPoints": [{
                "attributes": [kv("openrig.queue.state", "pending"),
                               kv("openrig.queue.departure_state", "in-progress")],
                "startTimeUnixNano": START,
                "timeUnixNano": OBSERVED,
                "count": "3",
                "sum": total,
                "bucketCounts": [str(value) for value in bucket_counts],
                "explicitBounds": BOUNDS,
            }],
        },
    }])


class SourceCoverageLimitsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "synthetic.sqlite"
        self.store = s.Store(self.path, CFG)

    def normalize(self, signal, payload):
        rows = s.norm(signal, payload, NAMESPACE)
        for row in rows:
            validate("observation", row)
        return rows

    def ingest(self, rows):
        with patch.object(s.time, "time_ns", return_value=RECEIVED):
            self.store.ingest(rows)

    def retained(self):
        # Inspect the public history after reopening, not the normalization buffer.
        reopened = s.Store(self.path, CFG)
        history = reopened.history(0, 100)
        validate("history", history)
        return history["rows"]

    def test_different_duration_distributions_cannot_be_recovered_from_history(self):
        # [2s, 3s, 4s] and [60s, 60s, 60s] have different means/percentiles,
        # but the retained subset carries only the common interval count.
        fast = histogram_payload(9, [0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0])
        slow = histogram_payload(180, [0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0])
        self.assertNotEqual(fast, slow)
        fast_rows = self.normalize("metrics", fast)
        slow_rows = self.normalize("metrics", slow)
        self.assertEqual(len(fast_rows), 1)
        self.assertEqual(fast_rows, slow_rows)
        self.ingest(fast_rows)
        self.ingest(slow_rows)

        retained = self.retained()
        self.assertEqual(len(retained), 1)
        row = retained[0]
        self.assertEqual(row["value"], "3")  # Intervals, not seconds.
        self.assertEqual(row["observed_ns"], OBSERVED)
        self.assertEqual(row["data"], {
            "label": "pending", "departure_state": "in-progress", "start_ns": START,
        })
        for source_only in ("sum", "bucketCounts", "explicitBounds", "unit",
                            "aggregationTemporality", "description"):
            with self.subTest(source_only=source_only):
                self.assertNotIn(source_only, s.canon(retained))

    def test_failure_categories_collapse_so_retained_counts_are_not_category_totals(self):
        # Two legitimate source series each count two failures. The category
        # dimension is omitted, so identical normalized rows deduplicate.
        points = [{
            "attributes": [kv("openrig.failure.stage", "source"),
                           kv("openrig.failure.category", category)],
            "startTimeUnixNano": START, "timeUnixNano": OBSERVED, "asInt": "2",
        } for category in ("source_request_failed", "source_invalid_json")]
        payload = envelope("metrics", [{
            "name": "openrig.telemetry.failure", "unit": "{failure}",
            "sum": {"aggregationTemporality": 2, "isMonotonic": True,
                    "dataPoints": points},
        }])
        rows = self.normalize("metrics", payload)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], rows[1])
        self.ingest(rows)

        retained = self.retained()
        self.assertEqual(len(retained), 1)
        self.assertEqual(retained[0]["data"], {"label": "source", "start_ns": START})
        self.assertEqual(retained[0]["value"], "2")
        self.assertEqual(sum(int(point["asInt"]) for point in points), 4)
        self.assertNotEqual(sum(int(row["value"]) for row in retained), 4)
        for category in ("source_request_failed", "source_invalid_json"):
            self.assertNotIn(category, s.canon(retained))
        self.assertNotIn("category", s.canon(retained))

    def test_optional_queue_id_is_removed_without_losing_transition_identity(self):
        private_item = "synthetic-private-qitem-73"
        transition = {
            "body": {"stringValue": "openrig.queue.transition"},
            "timeUnixNano": START, "observedTimeUnixNano": OBSERVED,
            "severityNumber": 9, "severityText": "INFO",
            "attributes": [
                kv("openrig.transition.id", "41"),
                kv("openrig.queue.state", "pending"),
                kv("openrig.source.boot_epoch", "synthetic-boot"),
                kv("openrig.coverage.status", "retained_window"),
                kv("openrig.coverage.history_completeness", "unknown"),
                kv("openrig.qitem.id", private_item),
            ],
        }
        without_item = deepcopy(transition)
        without_item["attributes"] = [
            item for item in without_item["attributes"]
            if item["key"] != "openrig.qitem.id"
        ]
        with_rows = self.normalize("logs", envelope("logs", [transition]))
        without_rows = self.normalize("logs", envelope("logs", [without_item]))
        self.assertEqual(len(with_rows), 1)
        self.assertEqual(with_rows, without_rows)
        self.ingest(with_rows + without_rows)

        # Another transition for the same item remains independently retained.
        following = deepcopy(transition)
        following["attributes"][0] = kv("openrig.transition.id", "42")
        following["attributes"][1] = kv("openrig.queue.state", "in-progress")
        self.ingest(self.normalize("logs", envelope("logs", [following])))
        retained = self.retained()
        self.assertEqual([row["data"]["transition_id"] for row in retained], ["41", "42"])
        self.assertEqual([row["data"]["label"] for row in retained], ["pending", "in-progress"])
        self.assertEqual(retained[0]["data"]["occurred_ns"], START)
        self.assertEqual(retained[0]["data"]["coverage"], "retained_window")
        self.assertNotIn(private_item, s.canon(retained))
        self.assertNotIn("qitem", s.canon(retained))


if __name__ == "__main__":
    unittest.main()
