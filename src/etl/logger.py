"""Structured ETL execution logger (zero passwords or secret DSN strings)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


class ETLLogger:
    """Records step-level ETL timings, row counts, statuses, and error details."""

    def __init__(self, run_id: str | None = None) -> None:
        self.run_id = run_id or datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:6]
        self._records: list[dict[str, Any]] = []

    def record(
        self,
        stage: str,
        task_name: str,
        source: str,
        target: str,
        start_time: datetime,
        end_time: datetime,
        extracted_rows: int,
        loaded_rows: int,
        rejected_rows: int,
        status: str,
        error_details: str = "",
    ) -> None:
        duration_sec = round((end_time - start_time).total_seconds(), 4)
        self._records.append(
            {
                "run_id": self.run_id,
                "stage": stage,
                "task_name": task_name,
                "start_time_utc": start_time.isoformat(timespec="milliseconds"),
                "end_time_utc": end_time.isoformat(timespec="milliseconds"),
                "duration_seconds": duration_sec,
                "source": source,
                "target": target,
                "extracted_rows": int(extracted_rows),
                "loaded_rows": int(loaded_rows),
                "rejected_rows": int(rejected_rows),
                "status": status,
                "error_details": error_details,
            }
        )

    def stage_durations(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for rec in self._records:
            s = rec["stage"]
            totals[s] = round(totals.get(s, 0.0) + float(rec["duration_seconds"]), 4)
        totals["total_seconds"] = round(sum(r["duration_seconds"] for r in self._records), 4)
        return totals

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self._records)

    def write_csv(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.to_dataframe().to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
