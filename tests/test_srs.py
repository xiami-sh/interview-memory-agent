import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from interview_memory_agent.models import MemoryCard
from interview_memory_agent.srs import next_review, to_iso
from interview_memory_agent.storage import MemoryStore


class TestSRS(unittest.TestCase):
    def test_next_review_progression(self):
        now = datetime(2026, 12, 15, tzinfo=timezone.utc)
        reps, interval, ease, due = next_review(0, 1, 2.5, 5, now)
        self.assertEqual(reps, 1)
        self.assertEqual(interval, 1)
        self.assertAlmostEqual(ease, 2.6)
        self.assertEqual(due, to_iso(now + timedelta(days=1)))

        reps, interval, ease, due = next_review(1, 1, 2.6, 5, now)
        self.assertEqual(reps, 2)
        self.assertEqual(interval, 6)

        reps, interval, ease, due = next_review(2, 6, 2.6, 4, now)
        self.assertEqual(reps, 3)
        self.assertGreaterEqual(interval, 6)

    def test_next_review_forget_resets(self):
        reps, interval, ease, due = next_review(4, 30, 2.5, 1)
        self.assertEqual(reps, 0)
        self.assertEqual(interval, 1)
        self.assertLess(ease, 2.5)

    def test_invalid_quality(self):
        with self.assertRaises(ValueError):
            next_review(0, 1, 2.5, 9)

    def test_store_due_and_mark_reviewed(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = MemoryStore(home=tmp)
            card = MemoryCard(company="示例公司", topics=["Agent"], weak_points=["失败恢复"])
            store.add(card)
            due = store.due_memories()
            self.assertEqual(len(due), 1)
            self.assertEqual(due[0][0].id, card.id)
            sched = store.mark_reviewed(card.id, 5)
            self.assertEqual(sched["repetitions"], 1)
            self.assertEqual(sched["interval_days"], 1)
            self.assertTrue(store.due_memories() == [])
            self.assertTrue(store.delete(card.id))
            self.assertIsNone(store.get_schedule(card.id))


if __name__ == "__main__":
    unittest.main()
