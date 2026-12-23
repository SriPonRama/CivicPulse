"""Twelve-month ingestion orchestration layered on top of civicpulse.ingestion.loader."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

import duckdb
import pandas as pd

from civicpulse.ingestion.loader import (
    DEFAULT_DB_PATH,
    DEFAULT_PROCESSED_DIR,
    DEFAULT_QUARANTINE_DIR,
    IngestSummary,
    get_table_row_counts,
    ingest_month_file,
)
from civicpulse.validation.rules import parse_timestamp, validate_tickets_dataframe

REQUIRED_RAW_COLUMNS = frozenset({"TICKET_ID", "CREATED", "ISSUE", "STATE", "CUST_ID"})
DEFAULT_FILE_GLOB = "TB_tickets_20*.csv"
EXPECTED_REPORTING_MONTHS: tuple[str, ...] = (
    "2025-11",
    "2025-12",
    "2026-01",
    "2026-02",
    "2026-03",
    "2026-04",
    "2026-05",
    "2026-06",
    "2026-07",
    "2026-08",
    "2026-09",
    "2026-10",
)

_BUSINESS_COMPARE_COLUMNS: tuple[str, ...] = (
    "created_at",
    "closed_at",
    "issue_category",
    "issue_raw",
    "area",
    "state",
    "channel",
    "customer_id",
    "plan_group",
    "plan_raw",
    "ticket_month",
)

_MONTH_FORMAT_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_FILENAME_MONTH_RE = re.compile(r"^TB_tickets_(\d{4})_(0[1-9]|1[0-2])\.csv$", re.IGNORECASE)

_ORCHESTRATION_DDL = """
CREATE TABLE IF NOT EXISTS orchestration_run_log (
    attempt_id VARCHAR PRIMARY KEY,
    batch_id VARCHAR NOT NULL,
    run_id VARCHAR,
    reporting_month VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    file_sha256 VARCHAR,
    status VARCHAR NOT NULL,
    rows_read INTEGER NOT NULL,
    rows_loaded INTEGER NOT NULL,
    rows_set_aside INTEGER NOT NULL,
    duration_sec DOUBLE NOT NULL,
    error_message VARCHAR,
    recorded_at TIMESTAMP NOT NULL
);
"""


@dataclass(frozen=True)
class MonthlyFileSpec:
    """Explicit monthly input specification with optional reporting_month metadata (YYYY-MM)."""

    path: Path
    reporting_month: str | None = None


@dataclass(frozen=True)
class MonthExecutionResult:
    """Outcome for a single monthly file processed or evaluated by the orchestrator."""

    attempt_id: str
    source_file: str
    reporting_month: str
    status: str  # SUCCESS | RELOADED | FAILED | SKIPPED_ALREADY_LOADED | SKIPPED_DUPLICATE_MONTH
    run_id: str | None
    rows_read: int
    rows_loaded: int
    rows_set_aside: int
    duration_sec: float
    error_message: str | None = None
    exact_duplicate_keys: tuple[str, ...] = ()
    conflicting_duplicate_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class BatchIngestSummary:
    """Aggregated summary across an orchestrated multi-month ingestion run."""

    batch_id: str
    started_at: datetime
    completed_at: datetime
    duration_sec: float
    files_received: int
    months_succeeded: tuple[str, ...]
    months_reloaded: tuple[str, ...]
    months_skipped_already_loaded: tuple[str, ...]
    months_skipped_duplicate: tuple[str, ...]
    months_failed: tuple[str, ...]
    missing_reporting_months: tuple[str, ...]
    total_rows_read: int
    total_rows_loaded: int
    total_rows_set_aside: int
    total_clean_rows_in_db: int
    total_quarantine_rows_in_db: int
    total_exact_duplicate_keys_blocked: int
    total_conflicting_duplicate_keys_blocked: int
    results: tuple[MonthExecutionResult, ...]

    def format_summary(self) -> str:
        """Render a concise, human-readable summary of the batch execution."""
        completeness = "COMPLETE (12/12)" if not self.missing_reporting_months else (
            f"INCOMPLETE (missing: {', '.join(self.missing_reporting_months)})"
        )
        lines = [
            f"Batch ID: {self.batch_id}",
            f"Files received: {self.files_received} | Duration: {self.duration_sec:.4f}s | Coverage: {completeness}",
            (
                f"Succeeded: {len(self.months_succeeded)} | "
                f"Reloaded: {len(self.months_reloaded)} | "
                f"Skipped (already loaded): {len(self.months_skipped_already_loaded)} | "
                f"Skipped (duplicate month): {len(self.months_skipped_duplicate)} | "
                f"Failed: {len(self.months_failed)}"
            ),
            (
                f"Row accounting (processed files): read={self.total_rows_read}, "
                f"loaded={self.total_rows_loaded}, set_aside={self.total_rows_set_aside}"
            ),
            (
                f"DuckDB totals: tickets_clean={self.total_clean_rows_in_db}, "
                f"tickets_quarantine={self.total_quarantine_rows_in_db}, "
                f"blocked_exact_duplicates={self.total_exact_duplicate_keys_blocked}, "
                f"blocked_conflicts={self.total_conflicting_duplicate_keys_blocked}"
            ),
            (
                "Missing expected reporting months: "
                + (", ".join(self.missing_reporting_months) if self.missing_reporting_months else "None")
            ),
        ]
        for item in self.results:
            msg = f" | reason={item.error_message}" if item.error_message else ""
            lines.append(
                f"  - [{item.reporting_month}] {item.source_file}: {item.status} "
                f"(read={item.rows_read}, loaded={item.rows_loaded}, set_aside={item.rows_set_aside}){msg}"
            )
        return "\n".join(lines)


@dataclass(frozen=True)
class _InspectedInput:
    spec: MonthlyFileSpec
    source_file: str
    file_sha256: str | None
    reporting_month: str
    error_message: str | None = None


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _extract_filename_month(source_file: str) -> str | None:
    match = _FILENAME_MONTH_RE.match(source_file)
    if not match:
        return None
    return f"{match.group(1)}-{match.group(2)}"


def _normalize_inputs(
    files: Iterable[Path | str | MonthlyFileSpec],
) -> list[MonthlyFileSpec]:
    specs: list[MonthlyFileSpec] = []
    for item in files:
        if isinstance(item, MonthlyFileSpec):
            specs.append(MonthlyFileSpec(path=Path(item.path), reporting_month=item.reporting_month))
        else:
            specs.append(MonthlyFileSpec(path=Path(item), reporting_month=None))
    return specs


def _inspect_monthly_input(spec: MonthlyFileSpec) -> _InspectedInput:
    csv_path = spec.path
    source_file = csv_path.name
    filename_month = _extract_filename_month(source_file)

    if spec.reporting_month is not None and not _MONTH_FORMAT_RE.match(spec.reporting_month):
        return _InspectedInput(
            spec=spec,
            source_file=source_file,
            file_sha256=None,
            reporting_month=spec.reporting_month or "UNKNOWN",
            error_message=f"Invalid explicit reporting_month '{spec.reporting_month}'; expected YYYY-MM.",
        )

    if not csv_path.exists() or not csv_path.is_file():
        return _InspectedInput(
            spec=spec,
            source_file=source_file,
            file_sha256=None,
            reporting_month=spec.reporting_month or filename_month or "UNKNOWN",
            error_message=f"Monthly raw CSV not found: {csv_path}",
        )

    try:
        file_sha256 = _compute_sha256(csv_path)
        raw_df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    except Exception as exc:
        return _InspectedInput(
            spec=spec,
            source_file=source_file,
            file_sha256=None,
            reporting_month=spec.reporting_month or filename_month or "UNKNOWN",
            error_message=f"Failed to read CSV '{source_file}': {type(exc).__name__}: {exc}",
        )

    missing_cols = sorted(REQUIRED_RAW_COLUMNS - set(raw_df.columns))
    if missing_cols:
        return _InspectedInput(
            spec=spec,
            source_file=source_file,
            file_sha256=file_sha256,
            reporting_month=spec.reporting_month or filename_month or "UNKNOWN",
            error_message=f"Missing required raw columns in '{source_file}': {', '.join(missing_cols)}",
        )

    month_counts: Counter[str] = Counter()
    for raw_created in raw_df["CREATED"]:
        parsed = parse_timestamp(raw_created)
        if parsed is not None:
            month_counts[parsed.strftime("%Y-%m")] += 1

    if spec.reporting_month is not None:
        if len(month_counts) == 1:
            only_data_month = next(iter(month_counts))
            if only_data_month != spec.reporting_month:
                return _InspectedInput(
                    spec=spec,
                    source_file=source_file,
                    file_sha256=file_sha256,
                    reporting_month=spec.reporting_month,
                    error_message=(
                        f"Reporting month mismatch for '{source_file}': explicit metadata is "
                        f"'{spec.reporting_month}' but CREATED timestamps belong to '{only_data_month}'."
                    ),
                )
        resolved_month = spec.reporting_month
    elif len(month_counts) == 1:
        only_data_month = next(iter(month_counts))
        if filename_month is not None and filename_month != only_data_month:
            return _InspectedInput(
                spec=spec,
                source_file=source_file,
                file_sha256=file_sha256,
                reporting_month=only_data_month,
                error_message=(
                    f"Reporting month mismatch for '{source_file}': filename indicates "
                    f"'{filename_month}' but CREATED timestamps belong to '{only_data_month}'."
                ),
            )
        resolved_month = only_data_month
    elif len(month_counts) > 1:
        if filename_month is not None and filename_month in month_counts:
            resolved_month = filename_month
        else:
            observed = ", ".join(sorted(month_counts))
            return _InspectedInput(
                spec=spec,
                source_file=source_file,
                file_sha256=file_sha256,
                reporting_month=filename_month or "UNKNOWN",
                error_message=(
                    f"Ambiguous reporting month in '{source_file}': CREATED timestamps span "
                    f"multiple months ({observed}) without matching TB_tickets_YYYY_MM.csv filename "
                    "or explicit reporting_month metadata."
                ),
            )
    else:
        if filename_month is not None:
            resolved_month = filename_month
        else:
            return _InspectedInput(
                spec=spec,
                source_file=source_file,
                file_sha256=file_sha256,
                reporting_month="UNKNOWN",
                error_message=(
                    f"Unable to determine reporting month for '{source_file}': no valid CREATED "
                    "timestamps and no TB_tickets_YYYY_MM.csv filename or explicit metadata."
                ),
            )

    return _InspectedInput(
        spec=spec,
        source_file=source_file,
        file_sha256=file_sha256,
        reporting_month=resolved_month,
    )


def _ensure_orchestration_table(conn: duckdb.DuckDBPyConnection) -> None:
    conn.execute(_ORCHESTRATION_DDL)


def _table_exists(conn: duckdb.DuckDBPyConnection, table_name: str) -> bool:
    rows = conn.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?",
        [table_name],
    ).fetchall()
    return bool(rows and rows[0][0] > 0)


def _fetch_loaded_state(
    db_path: Path,
) -> tuple[dict[str, str], dict[str, str]]:
    """Return (loaded_month_to_source_file, loaded_source_file_to_month) from DuckDB."""
    if not db_path.exists():
        return {}, {}

    month_to_file: dict[str, str] = {}
    file_to_month: dict[str, str] = {}
    with duckdb.connect(str(db_path), read_only=True) as conn:
        has_orch = _table_exists(conn, "orchestration_run_log")
        has_clean = _table_exists(conn, "tickets_clean")
        has_run_log = _table_exists(conn, "run_log")

        if has_orch:
            rows = conn.execute(
                """
                SELECT reporting_month, source_file
                FROM orchestration_run_log
                WHERE status IN ('SUCCESS', 'RELOADED')
                ORDER BY recorded_at ASC
                """
            ).fetchall()
            for r_month, s_file in rows:
                month_to_file[str(r_month)] = str(s_file)
                file_to_month[str(s_file)] = str(r_month)

        if has_clean and has_run_log:
            # Also detect months loaded directly via loader.ingest_month_file().
            direct_rows = conn.execute(
                """
                SELECT DISTINCT ticket_month, source_file
                FROM tickets_clean
                """
            ).fetchall()
            for t_month, s_file in direct_rows:
                month_to_file.setdefault(str(t_month), str(s_file))
                file_to_month.setdefault(str(s_file), str(t_month))

    return month_to_file, file_to_month


def _normalize_compare_value(value: object) -> object:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    if isinstance(value, pd.Timestamp):
        return value.tz_localize(None).to_pydatetime() if value.tzinfo else value.to_pydatetime()
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    return value


def _detect_cross_file_collisions(
    db_path: Path,
    csv_path: Path,
    source_file: str,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """
    Validate incoming CSV in-memory (read-only) and check for ticket_id collisions
    against existing records from other source_files in tickets_clean.

    Returns (exact_duplicate_ticket_ids, conflicting_duplicate_ticket_ids).
    """
    if not db_path.exists():
        return (), ()

    raw_df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    validation = validate_tickets_dataframe(raw_df, source_file=source_file)
    if validation.clean_df.empty:
        return (), ()

    incoming_df = validation.clean_df[["ticket_id", *_BUSINESS_COMPARE_COLUMNS]].copy()

    with duckdb.connect(str(db_path), read_only=True) as conn:
        if not _table_exists(conn, "tickets_clean"):
            return (), ()
        probe_df = pd.DataFrame({"ticket_id": sorted(incoming_df["ticket_id"].astype(str).unique())})
        conn.register("_probe_incoming_ids", probe_df)
        try:
            existing_rows = conn.execute(
                f"""
                SELECT tc.ticket_id, {", ".join(f"tc.{col}" for col in _BUSINESS_COMPARE_COLUMNS)}
                FROM tickets_clean AS tc
                INNER JOIN _probe_incoming_ids AS p
                    ON tc.ticket_id = p.ticket_id
                WHERE tc.source_file <> ?
                ORDER BY tc.ticket_id
                """,
                [source_file],
            ).fetchall()
        finally:
            conn.unregister("_probe_incoming_ids")

    if not existing_rows:
        return (), ()

    incoming_by_id: dict[str, tuple[object, ...]] = {}
    for _, row in incoming_df.iterrows():
        tid = str(row["ticket_id"])
        incoming_by_id[tid] = tuple(_normalize_compare_value(row[col]) for col in _BUSINESS_COMPARE_COLUMNS)

    exact_duplicates: list[str] = []
    conflicting_duplicates: list[str] = []
    for db_row in existing_rows:
        tid = str(db_row[0])
        existing_sig = tuple(_normalize_compare_value(val) for val in db_row[1:])
        incoming_sig = incoming_by_id.get(tid)
        if incoming_sig == existing_sig:
            exact_duplicates.append(tid)
        else:
            conflicting_duplicates.append(tid)

    return tuple(exact_duplicates), tuple(conflicting_duplicates)


def _format_collision_error(
    source_file: str,
    reporting_month: str,
    exact_duplicates: tuple[str, ...],
    conflicting_duplicates: tuple[str, ...],
) -> str:
    parts: list[str] = []
    if exact_duplicates:
        preview = ", ".join(exact_duplicates[:10])
        suffix = "..." if len(exact_duplicates) > 10 else ""
        parts.append(f"exact_duplicates={len(exact_duplicates)} [{preview}{suffix}]")
    if conflicting_duplicates:
        preview = ", ".join(conflicting_duplicates[:10])
        suffix = "..." if len(conflicting_duplicates) > 10 else ""
        parts.append(f"conflicting_duplicates={len(conflicting_duplicates)} [{preview}{suffix}]")
    return (
        f"Cross-month/cross-file ticket_id collision detected for '{source_file}' ({reporting_month}); "
        f"blocked before loader to preserve existing business records ({'; '.join(parts)})."
    )


def _record_orchestration_attempt(
    db_path: Path,
    batch_id: str,
    result: MonthExecutionResult,
    file_sha256: str | None,
) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(db_path)) as conn:
        _ensure_orchestration_table(conn)
        conn.execute(
            """
            INSERT INTO orchestration_run_log (
                attempt_id, batch_id, run_id, reporting_month, source_file,
                file_sha256, status, rows_read, rows_loaded, rows_set_aside,
                duration_sec, error_message, recorded_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                result.attempt_id,
                batch_id,
                result.run_id,
                result.reporting_month,
                result.source_file,
                file_sha256,
                result.status,
                result.rows_read,
                result.rows_loaded,
                result.rows_set_aside,
                result.duration_sec,
                result.error_message,
                _utc_now_naive(),
            ],
        )


def ingest_twelve_months(
    files: Sequence[Path | str | MonthlyFileSpec],
    db_path: Path = DEFAULT_DB_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    quarantine_dir: Path = DEFAULT_QUARANTINE_DIR,
    allow_reprocess: bool = False,
    expected_months: Sequence[str] = EXPECTED_REPORTING_MONTHS,
) -> BatchIngestSummary:
    """Orchestrate idempotent, order-independent ingestion across monthly CSV inputs."""
    specs = _normalize_inputs(files)
    if not specs:
        raise ValueError("At least one monthly input file must be provided.")

    batch_id = f"batch_{uuid.uuid4().hex[:12]}"
    started_at = _utc_now_naive()
    batch_start = time.perf_counter()

    inspected = [_inspect_monthly_input(spec) for spec in specs]
    loaded_month_to_file, loaded_file_to_month = _fetch_loaded_state(db_path)

    results: list[MonthExecutionResult] = []
    ready_to_ingest: list[_InspectedInput] = []
    seen_batch_months: dict[str, str] = {}
    seen_batch_source_files: dict[str, str] = {}

    for item in inspected:
        if item.error_message is not None:
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=0.0,
                error_message=item.error_message,
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        # Guard against same filename colliding across different reporting months.
        existing_file_month = loaded_file_to_month.get(item.source_file)
        if existing_file_month is not None and existing_file_month != item.reporting_month:
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=0.0,
                error_message=(
                    f"Source filename '{item.source_file}' was previously loaded for month "
                    f"'{existing_file_month}' and cannot be reused for '{item.reporting_month}'."
                ),
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        batch_file_month = seen_batch_source_files.get(item.source_file)
        if batch_file_month is not None and batch_file_month != item.reporting_month:
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=0.0,
                error_message=(
                    f"Duplicate filename '{item.source_file}' within batch maps to conflicting "
                    f"months ('{batch_file_month}' vs '{item.reporting_month}')."
                ),
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        if item.reporting_month in seen_batch_months:
            first_file = seen_batch_months[item.reporting_month]
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="SKIPPED_DUPLICATE_MONTH",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=0.0,
                error_message=(
                    f"Duplicate reporting month '{item.reporting_month}' in batch; "
                    f"already represented by '{first_file}'."
                ),
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        seen_batch_months[item.reporting_month] = item.source_file
        seen_batch_source_files[item.source_file] = item.reporting_month

        if item.reporting_month in loaded_month_to_file and not allow_reprocess:
            prior_file = loaded_month_to_file[item.reporting_month]
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="SKIPPED_ALREADY_LOADED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=0.0,
                error_message=(
                    f"Reporting month '{item.reporting_month}' already loaded from '{prior_file}'. "
                    "Pass allow_reprocess=True to reload."
                ),
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        ready_to_ingest.append(item)

    # Canonical execution order makes batch outputs deterministic regardless of caller input order.
    ready_to_ingest.sort(key=lambda entry: (entry.reporting_month, entry.source_file))

    total_exact_blocked = 0
    total_conflicts_blocked = 0

    for item in ready_to_ingest:
        is_reload = item.reporting_month in loaded_month_to_file
        attempt_started = time.perf_counter()

        try:
            exact_dups, conflicts = _detect_cross_file_collisions(
                db_path=db_path,
                csv_path=item.spec.path,
                source_file=item.source_file,
            )
        except Exception as exc:
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=round(time.perf_counter() - attempt_started, 4),
                error_message=f"{type(exc).__name__}: {exc}",
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        if exact_dups or conflicts:
            total_exact_blocked += len(exact_dups)
            total_conflicts_blocked += len(conflicts)
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=round(time.perf_counter() - attempt_started, 4),
                error_message=_format_collision_error(
                    source_file=item.source_file,
                    reporting_month=item.reporting_month,
                    exact_duplicates=exact_dups,
                    conflicting_duplicates=conflicts,
                ),
                exact_duplicate_keys=exact_dups,
                conflicting_duplicate_keys=conflicts,
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        try:
            summary: IngestSummary = ingest_month_file(
                csv_path=item.spec.path,
                db_path=db_path,
                processed_dir=processed_dir,
                quarantine_dir=quarantine_dir,
            )
        except Exception as exc:
            res = MonthExecutionResult(
                attempt_id=f"att_{uuid.uuid4().hex[:12]}",
                source_file=item.source_file,
                reporting_month=item.reporting_month,
                status="FAILED",
                run_id=None,
                rows_read=0,
                rows_loaded=0,
                rows_set_aside=0,
                duration_sec=round(time.perf_counter() - attempt_started, 4),
                error_message=f"{type(exc).__name__}: {exc}",
            )
            _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
            results.append(res)
            continue

        status = "RELOADED" if is_reload else "SUCCESS"
        loaded_month_to_file[item.reporting_month] = item.source_file
        loaded_file_to_month[item.source_file] = item.reporting_month
        res = MonthExecutionResult(
            attempt_id=f"att_{uuid.uuid4().hex[:12]}",
            source_file=summary.source_file,
            reporting_month=item.reporting_month,
            status=status,
            run_id=summary.run_id,
            rows_read=summary.rows_read,
            rows_loaded=summary.rows_loaded,
            rows_set_aside=summary.rows_set_aside,
            duration_sec=summary.duration_sec,
            error_message=None,
        )
        _record_orchestration_attempt(db_path, batch_id, res, item.file_sha256)
        results.append(res)

    total_clean = 0
    total_quarantine = 0
    if db_path.exists():
        with duckdb.connect(str(db_path), read_only=True) as conn:
            if _table_exists(conn, "tickets_clean") and _table_exists(conn, "tickets_quarantine"):
                total_clean, total_quarantine = get_table_row_counts(db_path=db_path)

    completed_at = _utc_now_naive()
    months_succeeded = tuple(sorted(r.reporting_month for r in results if r.status == "SUCCESS"))
    months_reloaded = tuple(sorted(r.reporting_month for r in results if r.status == "RELOADED"))
    months_skipped_already_loaded = tuple(
        sorted(r.reporting_month for r in results if r.status == "SKIPPED_ALREADY_LOADED")
    )
    months_skipped_duplicate = tuple(
        sorted(r.reporting_month for r in results if r.status == "SKIPPED_DUPLICATE_MONTH")
    )
    months_failed = tuple(r.reporting_month for r in results if r.status == "FAILED")

    covered_months = set(loaded_month_to_file.keys())
    missing_months = tuple(m for m in expected_months if m not in covered_months)

    return BatchIngestSummary(
        batch_id=batch_id,
        started_at=started_at,
        completed_at=completed_at,
        duration_sec=round(time.perf_counter() - batch_start, 4),
        files_received=len(specs),
        months_succeeded=months_succeeded,
        months_reloaded=months_reloaded,
        months_skipped_already_loaded=months_skipped_already_loaded,
        months_skipped_duplicate=months_skipped_duplicate,
        months_failed=months_failed,
        missing_reporting_months=missing_months,
        total_rows_read=sum(r.rows_read for r in results),
        total_rows_loaded=sum(r.rows_loaded for r in results),
        total_rows_set_aside=sum(r.rows_set_aside for r in results),
        total_clean_rows_in_db=total_clean,
        total_quarantine_rows_in_db=total_quarantine,
        total_exact_duplicate_keys_blocked=total_exact_blocked,
        total_conflicting_duplicate_keys_blocked=total_conflicts_blocked,
        results=tuple(results),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="CivicPulse twelve-month idempotent ingestion orchestrator"
    )
    parser.add_argument(
        "--files",
        nargs="+",
        type=Path,
        help="Explicit list of monthly CSV file paths in any order",
    )
    parser.add_argument(
        "--all-dir",
        type=Path,
        help=f"Directory containing monthly CSV files matching {DEFAULT_FILE_GLOB}",
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--quarantine-dir", type=Path, default=DEFAULT_QUARANTINE_DIR)
    parser.add_argument(
        "--allow-reprocess",
        action="store_true",
        help="Allow reloading months already marked complete without duplicating business rows",
    )
    args = parser.parse_args(argv)

    input_files: list[Path] = []
    if args.files:
        input_files.extend(args.files)
    if args.all_dir:
        if not args.all_dir.exists() or not args.all_dir.is_dir():
            parser.error(f"--all-dir does not exist or is not a directory: {args.all_dir}")
        input_files.extend(sorted(args.all_dir.glob(DEFAULT_FILE_GLOB)))

    if not input_files:
        parser.error("Provide --files <path ...> and/or --all-dir <directory> containing monthly ticket CSVs")

    summary = ingest_twelve_months(
        files=input_files,
        db_path=args.db,
        processed_dir=args.processed_dir,
        quarantine_dir=args.quarantine_dir,
        allow_reprocess=args.allow_reprocess,
    )
    print(summary.format_summary())
    return 1 if (summary.months_failed or summary.missing_reporting_months) else 0


if __name__ == "__main__":
    sys.exit(main())
