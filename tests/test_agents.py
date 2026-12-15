import tempfile
import unittest

from interview_memory_agent.agents import build_weekly_plan, generate_mock_interview, match_job, review_interview
from interview_memory_agent.agents.backend import create_backend
from interview_memory_agent.models import MemoryCard
from interview_memory_agent.privacy import PrivacyError
from interview_memory_agent.storage import MemoryStore


class TestAgents(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(home=self.tmp.name)
        self.card = MemoryCard(
            id="mem_001",
            company="示例公司",
            role="LLM Agent 算法实习生",
            round="一面",
            topics=["Agent", "工具调用"],
            questions=["介绍一下你的 Agent 项目", "工具调用失败怎么恢复？"],
            feedback=["结论不够前置"],
            weak_points=["失败恢复", "指标口径"],
        )
        self.store.add(self.card)
        self.store.add(MemoryCard(
            id="mem_002",
            company="另一家公司",
            role="LLM Agent 算法实习生",
            topics=["Agent", "RAG"],
            feedback=["项目背景讲太久"],
            weak_points=["失败恢复"],
        ))

    def tearDown(self):
        self.tmp.cleanup()

    def test_offline_mock(self):
        out = generate_mock_interview(self.store, role="LLM Agent 算法实习生", round_name="二面", focus="工具调用,失败恢复", count=5)
        self.assertIn("LLM Agent 算法实习生", out)
        self.assertIn("失败恢复", out)
        self.assertIn("mem_001", out)

    def test_review_and_save(self):
        out, new_card = review_interview(self.store, "mem_001", save=True)
        self.assertIn("mem_001", out)
        self.assertIn("失败恢复", out)
        self.assertIsNotNone(new_card)
        self.assertEqual(new_card.type, "review")
        self.assertEqual(self.store.get(new_card.id).type, "review")

    def test_plan(self):
        out = build_weekly_plan(self.store, days=7)
        self.assertIn("失败恢复", out)
        self.assertIn("Day 7", out)
        self.assertIn("mem_001", out)

    def test_match_job(self):
        jd = "岗位要求：熟悉 Python、Agent、工具调用与 RAG 检索，有评测经验优先。"
        out = match_job(self.store, jd, role="LLM Agent 算法实习生")
        self.assertIn("岗位匹配", out)
        self.assertIn("Agent", out)
        self.assertIn("待补齐", out)
        self.assertIn("RAG", out)
        self.assertIn("失败恢复", out)

    def test_backend_guard(self):
        self.assertIsNone(create_backend("offline"))
        with self.assertRaises(PrivacyError):
            create_backend("lazyllm", allow_cloud=False)


if __name__ == "__main__":
    unittest.main()
