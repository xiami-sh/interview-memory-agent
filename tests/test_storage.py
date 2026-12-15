import tempfile
import unittest
from pathlib import Path

from interview_memory_agent.models import MemoryCard
from interview_memory_agent.storage import MemoryStore


class TestStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(home=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_crud(self):
        card = MemoryCard(company="示例公司", role="Agent 实习", topics=["Agent"], questions=["Q1"])
        self.store.add(card)
        self.assertEqual(self.store.count(), 1)
        got = self.store.get(card.id)
        self.assertIsNotNone(got)
        self.assertEqual(got.company, "示例公司")
        got.feedback = ["改进结构"]
        self.store.update(got)
        self.assertEqual(self.store.get(card.id).feedback, ["改进结构"])
        self.assertTrue(self.store.delete(card.id))
        self.assertIsNone(self.store.get(card.id))
        self.assertFalse(self.store.delete(card.id))

    def test_duplicate_and_filters(self):
        a = MemoryCard(id="mem_a", company="公司A", type="interview_record")
        b = MemoryCard(id="mem_b", company="公司B", type="question_card")
        self.store.add(a)
        with self.assertRaises(ValueError):
            self.store.add(MemoryCard(id="mem_a"))
        self.store.add(b)
        self.assertEqual(len(self.store.list(type="question_card")), 1)
        self.assertEqual(len(self.store.list(company="公司A")), 1)
        self.assertEqual(self.store.list(limit=1)[0].id, "mem_b")


if __name__ == "__main__":
    unittest.main()
