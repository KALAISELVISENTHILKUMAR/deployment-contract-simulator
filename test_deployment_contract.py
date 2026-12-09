import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class CliTest(unittest.TestCase):
    def invoke(self, fixture):
        run = subprocess.run([sys.executable, ROOT / "deployment_contract.py", fixture],
                             text=True, capture_output=True, check=False)
        return run, json.loads(run.stdout) if run.stdout else None

    def custom(self, transform):
        data = json.loads((ROOT / "fixtures/expand.json").read_text())
        transform(data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            path.write_text(json.dumps(data))
            return self.invoke(path)

    def test_safe_expand_first(self):
        run, report = self.invoke(ROOT / "fixtures/expand.json")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(report["status"], "safe")
        self.assertEqual(report["order"], ["reporter", "emitter"])
        self.assertEqual(report["steps"][0]["live_versions"], {"emitter": ["old"], "reporter": ["new", "old"]})
        self.assertTrue(all(not frame["issues"] for frame in report["steps"]))

    def test_producer_first_is_a_contract_blocker_with_matrix(self):
        run, report = self.invoke(ROOT / "fixtures/blocked.json")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(report["status"], "blocked")
        pairs = report["matrix"][0]["pairs"]
        self.assertEqual(len(pairs), 4)
        self.assertEqual([x for x in pairs if x["issues"]], [
            {"consumer_version": "old", "producer_version": "new",
             "issues": [{"field": "region", "reason": "unknown_field_rejected"}]}
        ])
        self.assertEqual(len(report["steps"][0]["issues"]), 1)
        self.assertFalse(report["final_issues"])

    def test_cycles_stop_before_simulation(self):
        run, report = self.invoke(ROOT / "fixtures/cycle.json")
        self.assertEqual(run.returncode, 1, run.stderr)
        cycle = report["preflight"][0]["cycle"]
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle), {"emitter", "reporter"})
        self.assertEqual(report["steps"], [])

    def test_declared_requirement_blocks_unsafe_explicit_order(self):
        run, report = self.custom(lambda raw: raw.update(rollout=["emitter", "reporter"]))
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(report["preflight"], [{"reason": "dependency_not_first",
                                                "requires": "reporter", "service": "emitter"}])

    def test_optional_field_does_not_guarantee_required_reader_value(self):
        def change(raw):
            raw["links"][0]["read"]["new"]["required"].append("region")
        run, report = self.custom(change)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(report["final_issues"][0]["issues"],
                         [{"field": "region", "reason": "required_field_not_guaranteed"}])

    def test_number_is_not_safely_an_integer(self):
        def change(raw):
            raw["links"][0]["emit"]["old"]["fields"]["id"] = "number"
        run, report = self.custom(change)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(report["baseline_issues"][0]["issues"],
                         [{"field": "id", "reason": "type_not_accepted", "emits": "number", "expects": "integer"}])

    def test_reader_can_explicitly_allow_unknown_fields(self):
        def change(raw):
            raw["requires"] = {}
            raw["rollout"] = ["emitter", "reporter"]
            raw["links"][0]["read"]["old"]["accepts_unknown"] = True
        run, report = self.custom(change)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse(any(pair["issues"] for pair in report["matrix"][0]["pairs"]))

    def test_invalid_input_has_separate_failure_code(self):
        run, report = self.custom(lambda raw: raw.update(rollout=["reporter"]))
        self.assertEqual(run.returncode, 2)
        self.assertIsNone(report)
        self.assertIn("permutation", run.stderr)


if __name__ == "__main__":
    unittest.main()
