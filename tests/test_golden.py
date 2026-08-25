import unittest

from context_lattice.golden import evaluate_golden, load_suite


class GoldenEvaluationTest(unittest.TestCase):
    def test_suite_is_versioned_and_references_are_valid(self):
        suite = load_suite()
        references = {event["ref"] for event in suite["events"]}
        self.assertEqual(suite["schema"], "context-lattice/golden-v1")
        self.assertEqual(len(references), len(suite["events"]))
        for case in suite["cases"]:
            self.assertTrue(set(case["required"]) <= references)
            self.assertTrue(set(case.get("acceptable", [])) <= references)
            self.assertTrue(set(case.get("forbidden", [])) <= references)

    def test_release_gates_pass(self):
        report = evaluate_golden()
        self.assertTrue(report["passed"], report["gate_failures"])
        self.assertEqual(report["metrics"]["stale_fact_rate"], 0)
        self.assertEqual(report["metrics"]["citation_integrity"], 1)


if __name__ == "__main__":
    unittest.main()
