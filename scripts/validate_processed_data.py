"""Standalone validator for CommerceIQ Phase 3 processed staging datasets.

Reloads raw and staging CSVs from disk and writes reports/phase_3/VALIDATION_RESULTS.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from src.preprocessing.config import VALIDATION_JSON_PATH
from src.preprocessing.validators import run_all_validations


def main() -> int:
    results = run_all_validations()
    VALIDATION_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    VALIDATION_JSON_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"overall_passed={results['overall_passed']}")
    print(f"tests_passed={results['tests_passed']}/{results['tests_total']} (failed={results['tests_failed']})")
    for t in results["tests"]:
        mark = "PASS" if t["passed"] else "FAIL"
        print(f"  [{mark}] {t['category']} :: {t['test']} -> {t['detail']}")
    return 0 if results["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
