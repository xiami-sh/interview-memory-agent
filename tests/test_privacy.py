import tempfile
import unittest
from pathlib import Path

from interview_memory_agent.models import MemoryCard
from interview_memory_agent.privacy import AuditLog, PrivacyError, redact_card, redact_text, require_cloud_consent


class TestPrivacy(unittest.TestCase):
    def test_redact_text(self):
        text = "电话 13800138000，邮箱 test@example.com，链接 https://example.com/a，身份证 110101199001011234"
        result = redact_text(text)
        self.assertIn("[PHONE]", result.text)
        self.assertIn("[EMAIL]", result.text)
        self.assertIn("[URL]", result.text)
        self.assertIn("[ID]", result.text)
        self.assertEqual(result.counts["phone"], 1)
        self.assertEqual(result.counts["email"], 1)

    def test_redact_card(self):
        card = MemoryCard(company="示例公司", role="算法", questions=["联系 me@example.com"],
                          feedback=["电话 13900139000"], weak_points=["表达"])
        redacted, counts = redact_card(card, anonymize_company=True)
        self.assertEqual(redacted.company, "[COMPANY]")
        self.assertEqual(redacted.questions, ["联系 [EMAIL]"])
        self.assertEqual(redacted.feedback, ["电话 [PHONE]"])
        self.assertEqual(counts.get("email"), 1)
        self.assertEqual(counts.get("phone"), 1)
        self.assertEqual(card.questions[0], "联系 me@example.com")  # original unchanged

    def test_cloud_consent(self):
        with self.assertRaises(PrivacyError):
            require_cloud_consent(False)

    def test_audit_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = AuditLog(tmp)
            log.append("external_model_call", backend="lazyllm", purpose="mock")
            entries = log.tail(5)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["event"], "external_model_call")
            self.assertTrue((Path(tmp) / "audit.log").exists())


if __name__ == "__main__":
    unittest.main()
