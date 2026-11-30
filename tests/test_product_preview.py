"""Public preview source isolation, wire compatibility, and fixture semantics."""
import json
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_product_preview as preview


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(preview.FIXTURE.read_text())
        cls.recording = preview.fictional_recording(cls.fixture)
        cls.artifacts = preview.generate(check=True)
        cls.payload = json.loads(cls.artifacts["product-preview-data.js"].split("=", 1)[1].strip().removesuffix(";"))

    def test_builder_reads_only_public_fixture_and_shared_implementation(self):
        permitted = {preview.FIXTURE, ROOT / "web/assets/sentinel-elements.js", ROOT / "web/assets/sentinel.css",
                     ROOT / "web/assets/simulation-model.js"}
        read_text = Path.read_text
        seen = set()
        def checked(path, *args, **kwargs):
            self.assertIn(path, permitted, "Preview must not read application recordings or consumer rosters")
            seen.add(path)
            return read_text(path, *args, **kwargs)
        with mock.patch.object(Path, "read_text", checked):
            self.assertEqual(preview.generate(check=True), self.artifacts)
        self.assertEqual(seen, permitted)

    def test_fictional_roster_and_milestones_have_public_allowlisted_content(self):
        self.assertEqual(self.payload["provenance"]["origin"], "authored-fictional-software-team")
        self.assertEqual([team["name"] for team in self.payload["teams"]], ["Platform", "Experience", "Delivery", "Quality"])
        self.assertEqual(len(self.payload["roster"]), 128)
        scopes = {f"Fictional {team['name'].lower()} workstream" for team in self.fixture["teams"]}
        identifiers = set()
        for seat in self.payload["roster"]:
            self.assertRegex(seat["seat"], r"^(lead|(?:engineer|reviewer|tester|writer)-[0-9]{2})$")
            self.assertIn(seat["scope"], scopes)
            self.assertTrue(seat["role"].startswith("Example "))
            self.assertTrue(seat["role"].endswith("for the public software-team demonstration."))
            identifiers.add((seat["team"], seat["seat"]))
        self.assertEqual(len(identifiers), 128)
        self.assertEqual(self.payload["missions"], self.fixture["milestones"])
        for team in self.fixture["teams"]:
            self.assertEqual(sum(row["team"] == team["id"] for row in self.payload["roster"]), 32)

    def test_authored_events_still_satisfy_unchanged_legacy_contract(self):
        validator = jsonschema.Draft202012Validator(json.loads((ROOT / "contracts/telemetry-event.schema.json").read_text()))
        scenario = self.recording["scenarios"][0]
        offsets = []
        for index, event in enumerate(scenario["events"], 1):
            validator.validate(event)
            self.assertEqual(event["atlasseq"], index)
            self.assertEqual(event["atlasorigin"], "simulated")
            self.assertEqual(event["source"], "urn:sentinel:public-preview")
            offsets.append(event["atlasoffset"])
        self.assertEqual(offsets, sorted(offsets))
        self.assertLessEqual(max(offsets), scenario["duration_ms"])

    def test_exact_shared_reducer_agreement_and_frozen_progression(self):
        snapshots = [preview.project(self.recording, moment) for moment in preview.MOMENTS]
        preview.verify_projection(self.recording, snapshots)
        self.assertEqual(snapshots, self.payload["snapshots"])
        self.assertEqual([snapshot["summary"]["accepted"] for snapshot in snapshots], [2, 4, 6])
        self.assertTrue(all(len(snapshot["agents"]) == 128 for snapshot in snapshots))
        self.assertTrue(all(len(snapshot["sent"]) == 4 for snapshot in snapshots))

    def test_fresh_and_stale_observed_examples_keep_unknown_boundaries(self):
        fresh, stale = self.payload["observed"]
        for fixture in (fresh, stale):
            self.assertFalse(fixture["communication_available"])
            self.assertEqual(fixture["history_completeness"], "unknown")
            self.assertEqual(fixture["origin"], "synthetic-preview-fixture")
            self.assertEqual(len(fixture["seats"]), 16)
            self.assertTrue(all(seat["needs_input"] == "unknown" for seat in fixture["seats"]))
        self.assertTrue(all(seat["presence"] == "running" and seat["sample_age_seconds"] < fresh["ttl_seconds"] for seat in fresh["seats"]))
        self.assertTrue(all(seat["presence"] == seat["activity"] == "unknown" and seat["sample_age_seconds"] > stale["ttl_seconds"] for seat in stale["seats"]))

    def test_generated_mirrors_and_wrapper_stay_static(self):
        for name, contents in self.artifacts.items():
            self.assertEqual((preview.ASSETS / name).read_text(), contents)
        self.assertEqual(self.artifacts["product-preview-elements.js"], (ROOT / "web/assets/sentinel-elements.js").read_text())
        wrapper = (preview.ASSETS / "product-preview.js").read_text()
        self.assertIsNone(re.search(r"\b(?:fetch|WebSocket|setInterval|setTimeout)\s*\(|sendBeacon", wrapper))
        self.assertNotIn("simulation-adapter.js", wrapper)
        self.assertNotIn("live-adapter.js", wrapper)


if __name__ == "__main__":
    unittest.main()
