"""Audit-ready Bronze -> Silver -> Gold SQL data pipeline with PII redaction and JSONL audit trail.

Designed for regulated AI and data engineering deployments:
- Bronze: raw immutable batch ingestion with SHA-256 batch digest.
- Silver: schema validation, data-readiness gates (null ratio, dead channels, range bounds), and PII redaction.
- Gold: SQL-aggregated analytical views ready for deterministic tool-calling LLMs.
- Audit: append-only JSONL log recording actor, batch hash, checks, redactions, and gate outcome.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
import re
import sqlite3
import time
from typing import Any

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
AU_PHONE_RE = re.compile(r"\b(?:\+61\s?|0)4\d{2}[\s-]?\d{3}[\s-]?\d{3}\b")
CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")


@dataclasses.dataclass(frozen=True)
class DataReadinessReport:
    batch_id: str
    total_rows: int
    valid_rows: int
    null_ratio: float
    dead_channels: list[str]
    pii_redactions: int
    passed: bool
    failures: list[str]


def redact_pii(text: str) -> tuple[str, int]:
    """Redact emails, AU mobile numbers, and card-like digit sequences before storage or LLM calls."""
    count = 0
    for pat, token in (
        (EMAIL_RE, "[REDACTED_EMAIL]"),
        (AU_PHONE_RE, "[REDACTED_PHONE]"),
        (CARD_RE, "[REDACTED_NUMBER]"),
    ):
        text, n = pat.subn(token, text)
        count += n
    return text, count


class MedallionAssurancePipeline:
    def __init__(self, db_path: str = ":memory:", audit_log_path: pathlib.Path | None = None) -> None:
        self.conn = sqlite3.connect(db_path)
        self.audit_log_path = audit_log_path
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS bronze_events (
                batch_id TEXT NOT NULL,
                ts TEXT NOT NULL,
                channel TEXT NOT NULL,
                metric_value REAL,
                note TEXT
            );
            CREATE TABLE IF NOT EXISTS silver_events (
                batch_id TEXT NOT NULL,
                ts TEXT NOT NULL,
                channel TEXT NOT NULL,
                metric_value REAL NOT NULL,
                note_redacted TEXT NOT NULL
            );
            CREATE VIEW IF NOT EXISTS gold_channel_summary AS
            SELECT
                channel,
                COUNT(*) AS valid_samples,
                ROUND(MIN(metric_value), 3) AS min_val,
                ROUND(MAX(metric_value), 3) AS max_val,
                ROUND(AVG(metric_value), 3) AS mean_val
            FROM silver_events
            GROUP BY channel;
            """
        )

    def _write_audit(self, entry: dict[str, Any]) -> None:
        if self.audit_log_path is None:
            return
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")

    def ingest_batch(
        self,
        batch_id: str,
        rows: list[dict[str, Any]],
        actor: str = "pipeline",
        max_null_ratio: float = 0.25,
        min_value: float = -50.0,
        max_value: float = 120.0,
    ) -> DataReadinessReport:
        t0 = time.monotonic()
        digest = hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode("utf-8")).hexdigest()

        pii_total = 0
        valid_rows = 0
        channel_total: dict[str, int] = {}
        channel_valid: dict[str, int] = {}
        failures: list[str] = []

        with self.conn:
            for r in rows:
                ch = str(r["channel"])
                ts = str(r["ts"])
                val = r.get("metric_value")
                raw_note = str(r.get("note") or "")
                channel_total[ch] = channel_total.get(ch, 0) + 1
                self.conn.execute(
                    "INSERT INTO bronze_events(batch_id, ts, channel, metric_value, note) VALUES (?, ?, ?, ?, ?)",
                    (batch_id, ts, ch, val, raw_note),
                )
                if val is None:
                    continue
                fval = float(val)
                if not (min_value <= fval <= max_value):
                    failures.append(f"out_of_range:{ch}={fval}")
                    continue
                clean_note, n_redacted = redact_pii(raw_note)
                pii_total += n_redacted
                valid_rows += 1
                channel_valid[ch] = channel_valid.get(ch, 0) + 1
                self.conn.execute(
                    "INSERT INTO silver_events(batch_id, ts, channel, metric_value, note_redacted) VALUES (?, ?, ?, ?, ?)",
                    (batch_id, ts, ch, fval, clean_note),
                )

        total = len(rows)
        null_ratio = round((total - valid_rows) / total, 4) if total else 1.0
        dead_channels = sorted(ch for ch in channel_total if channel_valid.get(ch, 0) == 0)
        if null_ratio > max_null_ratio:
            failures.append(f"null_ratio_exceeded:{null_ratio}>{max_null_ratio}")
        if dead_channels:
            failures.append(f"dead_channels:{','.join(dead_channels)}")

        report = DataReadinessReport(
            batch_id=batch_id,
            total_rows=total,
            valid_rows=valid_rows,
            null_ratio=null_ratio,
            dead_channels=dead_channels,
            pii_redactions=pii_total,
            passed=len(failures) == 0,
            failures=failures,
        )
        self._write_audit(
            {
                "ts": int(time.time()),
                "actor": actor,
                "batch_id": batch_id,
                "batch_sha256": digest,
                "total_rows": total,
                "valid_rows": valid_rows,
                "pii_redactions": pii_total,
                "passed": report.passed,
                "failures": failures,
                "latency_ms": int((time.monotonic() - t0) * 1000),
            }
        )
        return report

    def gold_summary(self) -> list[dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT channel, valid_samples, min_val, max_val, mean_val FROM gold_channel_summary ORDER BY channel"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
