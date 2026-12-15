import tempfile
import unittest

from interview_memory_agent.models import MemoryCard
from interview_memory_agent.retrieval import HybridRetriever, card_text, tokenize
from interview_memory_agent.storage import MemoryStore


class TestRetrieval(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(home=self.tmp.name)
        self.store.add(MemoryCard(
            id="mem_agent",
            company="示例公司",
            role="LLM Agent 算法实习生",
            topics=["Agent", "工具调用", "故障恢复"],
            questions=["工具调用失败时怎么恢复？"],
            weak_points=["失败恢复"],
        ))
        self.store.add(MemoryCard(
            id="mem_db",
            company="示例公司",
            role="后端开发实习生",
            topics=["MySQL", "索引优化"],
            questions=["如何优化慢查询？"],
            weak_points=["索引设计"],
        ))

    def tearDown(self):
        self.tmp.cleanup()

    def test_tokenize_cjk_and_english(self):
        tokens = tokenize("工具调用 Agent 失败")
        self.assertIn("工具", tokens)
        self.assertIn("agent", tokens)
        self.assertIn("失败", tokens)

    def test_hybrid_ranking(self):
        retriever = HybridRetriever(self.store)
        results = retriever.search("工具调用失败恢复", k=2)
        self.assertEqual(results[0].card.id, "mem_agent")
        self.assertGreater(results[0].score, results[1].score)
        self.assertTrue(results[0].reasons)

    def test_search_excludes_self(self):
        retriever = HybridRetriever(self.store)
        card = self.store.get("mem_agent")
        results = retriever.search_card(card, k=5)
        self.assertTrue(all(r.card.id != "mem_agent" for r in results))
        self.assertIn("工具调用", card_text(card))


if __name__ == "__main__":
    unittest.main()
