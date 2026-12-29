"""High-speed PostgreSQL staging loader using Psycopg 3 COPY FROM STDIN."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql

from .config import STAGING_DIR, STAGING_LOAD_SPEC
from .extract import read_csv_header
from .logger import ETLLogger, utcnow


def _table_ident(qualified_name: str) -> sql.Identifier:
    schema, table = qualified_name.split(".", 1)
    return sql.Identifier(schema, table)


def verify_staging_table_headers(conn: psycopg.Connection, table_headers: dict[str, list[str]]) -> None:
    """Confirm every processed CSV header matches its PostgreSQL staging table columns 1-to-1."""
    with conn.cursor() as cur:
        for spec in STAGING_LOAD_SPEC:
            schema, table = spec["table"].split(".", 1)
            cur.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position;
                """,
                (schema, table),
            )
            db_cols = [r[0] for r in cur.fetchall()]
            csv_cols = table_headers[spec["table"]]
            if db_cols != csv_cols:
                raise RuntimeError(
                    f"Schema mismatch for {spec['table']}! "
                    f"CSV-only={set(csv_cols) - set(db_cols)}, DB-only={set(db_cols) - set(csv_cols)}, "
                    f"order_matches={db_cols == csv_cols}"
                )


def copy_csv_to_table(
    cur: psycopg.Cursor,
    csv_path: Path,
    target_ident: sql.Composed | sql.Identifier,
    columns: list[str],
    chunk_bytes: int = 1024 * 1024,
) -> int:
    """Stream a UTF-8 CSV file directly into PostgreSQL via COPY FROM STDIN.

    Does NOT require PostgreSQL server filesystem access to local CSV paths.
    """
    col_sql = sql.SQL(", ").join(sql.Identifier(c) for c in columns)
    copy_stmt = sql.SQL(
        "COPY {} ({}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')"
    ).format(target_ident, col_sql)

    with csv_path.open("rb") as fh, cur.copy(copy_stmt) as copy:
        while True:
            chunk = fh.read(chunk_bytes)
            if not chunk:
                break
            copy.write(chunk)

    return cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0


def load_all_staging_tables(conn: psycopg.Connection, logger: ETLLogger) -> dict[str, int]:
    """Bulk load all 10 processed staging CSVs inside the caller's transaction."""
    loaded_counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for spec in STAGING_LOAD_SPEC:
            t_start = utcnow()
            fpath = STAGING_DIR / spec["file"]
            columns = read_csv_header(fpath)
            target_ident = _table_ident(spec["table"])

            try:
                copied_rows = copy_csv_to_table(cur, fpath, target_ident, columns)
                cur.execute(sql.SQL("SELECT COUNT(*) FROM {};").format(target_ident))
                db_rows = int(cur.fetchone()[0])
                if db_rows != spec["expected_rows"]:
                    raise RuntimeError(
                        f"Row count mismatch after COPY into {spec['table']}: "
                        f"expected={spec['expected_rows']}, actual={db_rows}"
                    )
                loaded_counts[spec["table"]] = db_rows
                logger.record(
                    stage="staging_load",
                    task_name=f"copy_{spec['key']}",
                    source=str(Path("data/processed/staging") / spec["file"]),
                    target=spec["table"],
                    start_time=t_start,
                    end_time=utcnow(),
                    extracted_rows=copied_rows or db_rows,
                    loaded_rows=db_rows,
                    rejected_rows=0,
                    status="SUCCESS",
                )
            except Exception as exc:
                logger.record(
                    stage="staging_load",
                    task_name=f"copy_{spec['key']}",
                    source=str(Path("data/processed/staging") / spec["file"]),
                    target=spec["table"],
                    start_time=t_start,
                    end_time=utcnow(),
                    extracted_rows=0,
                    loaded_rows=0,
                    rejected_rows=0,
                    status="FAILED",
                    error_details=f"{type(exc).__name__}: {exc}",
                )
                raise
    return loaded_counts


def verify_staging_exact_equivalence(conn: psycopg.Connection, logger: ETLLogger) -> list[dict[str, Any]]:
    """Prove exact multiset equivalence between local CSVs and existing staging tables via TEMP + EXCEPT ALL.

    Zero modification of production staging tables! Handles duplicates (e.g., staging.geolocation)
    with full row-multiplicity fidelity.
    """
    results: list[dict[str, Any]] = []
    with conn.cursor() as cur:
        for spec in STAGING_LOAD_SPEC:
            t_start = utcnow()
            fpath = STAGING_DIR / spec["file"]
            columns = read_csv_header(fpath)
            target_ident = _table_ident(spec["table"])
            tmp_name = f"_etl_check_{spec['key']}"
            tmp_ident = sql.Identifier(tmp_name)

            # Create session-local TEMP table matching target structure (no constraints/indexes needed)
            cur.execute(
                sql.SQL("CREATE TEMP TABLE {} (LIKE {} INCLUDING DEFAULTS) ON COMMIT DROP;").format(
                    tmp_ident, target_ident
                )
            )
            copy_csv_to_table(cur, fpath, tmp_ident, columns)

            col_list = sql.SQL(", ").join(sql.Identifier(c) for c in columns)
            cur.execute(
                sql.SQL(
                    """
                    SELECT COUNT(*) FROM (
                        (SELECT {cols} FROM {tmp} EXCEPT ALL SELECT {cols} FROM {tgt})
                        UNION ALL
                        (SELECT {cols} FROM {tgt} EXCEPT ALL SELECT {cols} FROM {tmp})
                    ) AS diffs;
                    """
                ).format(cols=col_list, tmp=tmp_ident, tgt=target_ident)
            )
            diff_rows = int(cur.fetchone()[0])
            cur.execute(sql.SQL("SELECT COUNT(*) FROM {};").format(target_ident))
            db_rows = int(cur.fetchone()[0])
            cur.execute(sql.SQL("DROP TABLE IF EXISTS {};").format(tmp_ident))

            matched = (diff_rows == 0) and (db_rows == spec["expected_rows"])
            results.append({
                "table": spec["table"],
                "db_rows": db_rows,
                "expected_rows": spec["expected_rows"],
                "multiset_diff_rows": diff_rows,
                "equivalent": matched,
            })
            logger.record(
                stage="idempotency_check",
                task_name=f"equiv_{spec['key']}",
                source=str(Path("data/processed/staging") / spec["file"]),
                target=spec["table"],
                start_time=t_start,
                end_time=utcnow(),
                extracted_rows=db_rows,
                loaded_rows=0,
                rejected_rows=diff_rows,
                status="EQUIVALENT" if matched else "MISMATCH",
                error_details="" if matched else f"Multiset diff rows={diff_rows}",
            )
    return results
