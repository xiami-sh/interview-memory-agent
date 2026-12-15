import unittest

from interview_memory_agent.models import MemoryCard


class TestModels(unittest.TestCase):
    def test_defaults_and_lists(self):
        card = MemoryCard(company=" 示例公司 ", topics="Agent", questions=[" Q1 ", ""], weak_points=None)
        self.assertTrue(card.id.startswith("mem_"))
        self.assertEqual(card.company, "示例公司")
        self.assertEqual(card.topics, ["Agent"])
        self.assertEqual(card.questions, ["Q1"])
        self.assertEqual(card.weak_points, [])

    def test_invalid_type(self):
        with self.assertRaises(ValueError):
            MemoryCard(type="unknown")

    def test_invalid_source(self):
        with self.assertRaises(ValueError):
            MemoryCard(source="weird")

    def test_roundtrip_dict(self):
        card = MemoryCard(company="A", role="B", topics=["x"], weak_points=["y"])
        clone = MemoryCard.from_dict(card.to_dict())
        self.assertEqual(clone.to_dict(), card.to_dict())
        self.assertEqual(card.title(), "A · B")


if __name__ == "__main__":
    unittest.main()
