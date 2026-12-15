import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from interview_memory_agent.cli import main
from interview_memory_agent.evaluation import compute_metrics, evaluate_retrieval


class TestEvaluation(unittest.TestCase):
    def test_compute_metrics_known_values(self):
        rankings = [["a", "b"], ["c", "d"], ["x", "y"]]
        relevants = [["a", "b"], ["d"], ["z"]]
        metrics = compute_metrics(rankings, relevants, k_values=(1, 2))
        self.assertAlmostEqual(metrics["recall_at"]["1"], (0.5 + 0 + 0) / 3, places=4)
        self.assertAlmostEqual(metrics["recall_at"]["2"], (1.0 + 1.0 + 0) / 3, places=4)
        self.assertAlmostEqual(metrics["mrr"], (1.0 + 0.5 + 0) / 3, places=4)
        self.assertEqual(metrics["queries"], 3)

    def test_default_dataset(self):
        result = evaluate_retrieval()
        self.assertEqual(result["num_cards"], 10)
        self.assertEqual(result["num_queries"], 15)
        metrics = result["metrics"]
        self.assertGreaterEqual(metrics["recall_at"]["5"], 0.9)
        self.assertGreaterEqual(metrics["mrr"], 0.8)
        self.assertEqual(len(result["per_query"]), 15)

    def test_cli_eval_json_and_threshold(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["eval", "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertIn("metrics", data)

        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = main(["eval", "--min-mrr", "0.99"])
        self.assertEqual(code, 1)
        self.assertIn("MRR", err.getvalue())


if __name__ == "__main__":
    unittest.main()
