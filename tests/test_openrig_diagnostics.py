import unittest
from tools.openrig_diagnostics import inspect, summarize, target_origin


class DiagnosticTests(unittest.TestCase):
    def test_one_target_precedence_and_no_default(self):
        self.assertEqual(target_origin("http://127.0.0.1:7010", {"OPENRIG_URL": "http://127.0.0.1:7020"}), "http://127.0.0.1:7010")
        self.assertEqual(target_origin(environment={"OPENRIG_URL": "https://rig.example/"}), "https://rig.example")
        for target in ("http://remote.example", "https://token:secret@rig.example", "https://rig.example/other", "https://rig.example/?key=x"):
            with self.assertRaises(ValueError): target_origin(target)
        with self.assertRaises(ValueError): target_origin(environment={})

    def test_warn_skip_never_become_pass(self):
        self.assertEqual(summarize([{"status": "pass"}, {"status": "warn"}]), "incomplete")
        self.assertEqual(summarize([{"status": "skipped"}]), "incomplete")
        self.assertEqual(summarize([{"status": "fail"}]), "failed")

    def test_bounded_contract_and_independent_evidence(self):
        seen = []
        def fetch(path):
            seen.append(path)
            if path == "/healthz": return {"status": "ok"}
            if path.endswith("version"): return {"version": "0.7.21"}
            return {"schemaVersion": 1, "stream": "queue-transitions", "source": {"bootEpoch": "fixture"}}
        result = inspect("http://127.0.0.1:7001", fetch=fetch)
        self.assertEqual(result["result"], "passed")
        self.assertEqual(result["fleet_activity"], "not_assessed")
        self.assertEqual(len(seen), 3)
        failed = inspect("http://127.0.0.1:7001", fetch=lambda _: {"version": "0.7.99"})
        self.assertEqual(failed["result"], "failed")
        self.assertEqual(failed["checks"][1]["status"], "warn")


if __name__ == "__main__": unittest.main()
