import json
import tempfile
import unittest
from pathlib import Path

from pipeline import MedallionAssurancePipeline, redact_pii


class DataAssurancePipelineTests(unittest.TestCase):
    def test_pii_redaction_strips_email_and_au_mobile(self) -> None:
        clean, count = redact_pii("Contact alice@example.com or 0412 345 678 about sensor T4.")
        self.assertEqual(count, 2)
        self.assertNotIn("alice@example.com", clean)
        self.assertNotIn("0412 345 678", clean)
        self.assertIn("[REDACTED_EMAIL]", clean)
        self.assertIn("[REDACTED_PHONE]", clean)

    def test_medallion_sql_and_audit_log_pass_clean_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audit = Path(tmp) / "audit.jsonl"
            pipe = MedallionAssurancePipeline(audit_log_path=audit)
            rows = [
                {"ts": "2026-12-01T00:00Z", "channel": "T_AMB", "metric_value": 20.0, "note": "ok"},
                {"ts": "2026-12-01T00:15Z", "channel": "T_AMB", "metric_value": 22.0, "note": "tech@example.com"},
            ]
            rep = pipe.ingest_batch("b-001", rows, actor="ci-runner")
            self.assertTrue(rep.passed)
            self.assertEqual(rep.pii_redactions, 1)
            gold = pipe.gold_summary()
            self.assertEqual(len(gold), 1)
            self.assertAlmostEqual(gold[0]["mean_val"], 21.0, places=2)
            logged = json.loads(audit.read_text().strip())
            self.assertEqual(logged["batch_id"], "b-001")
            self.assertTrue(logged["passed"])

    def test_readiness_gate_flags_dead_channel_and_range_violation(self) -> None:
        pipe = MedallionAssurancePipeline()
        rows = [
            {"ts": "2026-12-01T00:00Z", "channel": "T_AMB", "metric_value": 21.5},
            {"ts": "2026-12-01T00:00Z", "channel": "CH_DEAD", "metric_value": None},
            {"ts": "2026-12-01T00:00Z", "channel": "T_SPIKE", "metric_value": 999.0},
        ]
        rep = pipe.ingest_batch("b-002", rows)
        self.assertFalse(rep.passed)
        self.assertIn("CH_DEAD", rep.dead_channels)
        self.assertTrue(any(f.startswith("out_of_range:T_SPIKE") for f in rep.failures))


if __name__ == "__main__":
    unittest.main()
