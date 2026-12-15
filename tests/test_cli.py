import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from interview_memory_agent.cli import main


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = str(Path(self.tmp.name) / "home")
        self.sample = str(Path(__file__).resolve().parent.parent / "examples" / "sample_interview.md")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_end_to_end(self):
        code, out, err = self.run_cli("add", "--home", self.home, "--file", self.sample)
        self.assertEqual(code, 0, err)
        self.assertIn("Created mem_", out)
        memory_id = out.split()[1].rstrip(":")

        code, out, _ = self.run_cli("list", "--home", self.home)
        self.assertEqual(code, 0)
        self.assertIn(memory_id, out)

        code, out, _ = self.run_cli("show", "--home", self.home, memory_id)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["company"], "示例公司")

        code, out, _ = self.run_cli("search", "--home", self.home, "工具调用失败")
        self.assertEqual(code, 0)
        self.assertIn(memory_id, out)

        code, out, _ = self.run_cli("mock", "--home", self.home, "--role", "LLM Agent 实习", "--focus", "失败恢复")
        self.assertEqual(code, 0)
        self.assertIn("失败恢复", out)

        code, out, _ = self.run_cli("review", "--home", self.home, memory_id, "--save")
        self.assertEqual(code, 0)
        self.assertIn("Saved review as mem_", out)

        code, out, _ = self.run_cli("plan", "--home", self.home, "--days", "3")
        self.assertEqual(code, 0)
        self.assertIn("Day 3", out)

        code, out, _ = self.run_cli("match", "--home", self.home, "--jd-text", "熟悉 Agent、工具调用与 RAG。", "--role", "LLM Agent 实习")
        self.assertEqual(code, 0)
        self.assertIn("岗位匹配", out)
        self.assertIn("RAG", out)

        code, out, _ = self.run_cli("due", "--home", self.home)
        self.assertEqual(code, 0)
        self.assertIn(memory_id, out)

        code, out, _ = self.run_cli("done", "--home", self.home, memory_id, "--quality", "5")
        self.assertEqual(code, 0)
        self.assertIn("Reviewed", out)

        code, out, _ = self.run_cli("due", "--home", self.home)
        self.assertEqual(code, 0)
        self.assertIn("No memories due", out)

        code, out, _ = self.run_cli("audit", "--home", self.home)
        self.assertEqual(code, 0)
        self.assertIn("No audit entries", out)

        export_dir = str(Path(self.tmp.name) / "export")
        code, out, _ = self.run_cli("export", "--home", self.home, "--format", "markdown", "--output", export_dir)
        self.assertEqual(code, 0)
        self.assertTrue((Path(export_dir) / "index.md").exists())
        self.assertTrue((Path(export_dir) / f"{memory_id}.md").exists())

        json_dir = str(Path(self.tmp.name) / "export_json")
        code, out, _ = self.run_cli("export", "--home", self.home, "--format", "json", "--output", json_dir)
        self.assertEqual(code, 0)
        data = json.loads((Path(json_dir) / "memories.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data), 2)

        code, out, _ = self.run_cli("delete", "--home", self.home, memory_id, "--yes")
        self.assertEqual(code, 0)
        self.assertIn("Deleted", out)

        code, out, err = self.run_cli("show", "--home", self.home, memory_id)
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_demo(self):
        code, out, err = self.run_cli("demo")
        self.assertEqual(code, 0, err)
        self.assertIn("模拟面试", out)
        self.assertIn("复盘", out)
        self.assertIn("岗位匹配", out)
        self.assertIn("Demo complete", out)

    def test_lazyllm_requires_consent(self):
        code, out, err = self.run_cli("mock", "--home", self.home, "--backend", "lazyllm")
        self.assertEqual(code, 1)
        self.assertIn("External model call blocked", err)


if __name__ == "__main__":
    unittest.main()
