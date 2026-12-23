"""Centralized service-quality measures for CivicPulse Phase 1.

This module is the single source of truth for the five Week 3 service measures:
1. Ticket volume
2. Median time to close (provisional: CREATED to CLOSED)
3. 90th percentile (P90) time to close (provisional: CREATED to CLOSED)
4. Open backlog
5. Share closed within allowed SLA time

Important business-rule limitations:
- Tarang Broadband's confirmed resolution-duration rule is CREATED to RESOLVED,
  but current monthly exports only expose a single closing timestamp (CLOSED)
  and approximately 60% of tickets auto-close 48 hours after resolution.
  Until Ms. Pillai confirms the closing-timestamp rule, all elapsed durations
  are explicitly labelled as provisional time-to-close (CREATED to CLOSED).
- Customer waiting time (AWAITING CUSTOMER transitions) is unavailable in the
  supplied monthly exports and must not be estimated or fabricated.
- Installation and billing ticket exclusions are still awaiting formal
  confirmation from Anoop Menon; ``TEST`` rows are always excluded, while
  provisional ``INSTALLATION`` and ``BILLING`` exclusions are controlled by
  ``exclude_provisional_categories`` (default ``True`` to match the provisional
  BRD baseline and ``civicpulse.validation.rules.EXCLUDED_ISSUE_REASONS``).
- Records missing both ``state`` (NULL/blank/unrecognized) and ``closed_at``
  cannot be verified as open or closed. To avoid SQL NULL traps without
  automatically classifying every missing-state record as open,
  ``compute_open_backlog()`` counts confirmed open states
  (``OPEN``, ``AWAITING CUSTOMER``) when ``closed_at`` is NULL (plus tickets
  closed after an explicit cutoff) by default, and surfaces unclosed
  missing-state records separately in ``missing_state_unclosed_count``
  (with ``include_missing_state=True`` available for sensitivity checks).
- Area-wide outage dual-view filtering (including vs. excluding outages)
  remains blocked until the NOC outage log and matching rule are supplied.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Sequence, Union

import duckdb
import pandas as pd

from civicpulse.ingestion.loader import DEFAULT_DB_PATH
from civicpulse.validation.rules import EXCLUDED_ISSUE_REASONS, parse_timestamp

HOME_SLA_HOURS: float = 24.0
BUSINESS_SLA_HOURS: float = 4.0
PROVISIONAL_TIME_TO_CLOSE_LABEL: str = "provisional time-to-close (CREATED to CLOSED)"
PERCENTILE_METHOD_LABEL: str = "DuckDB QUANTILE_CONT (continuous linear interpolation)"

CONFIRMED_NON_TICKET_CATEGORIES: frozenset[str] = frozenset({"TEST"})
PROVISIONAL_EXCLUDED_CATEGORIES: frozenset[str] = frozenset({"INSTALLATION", "BILLING"})
EXCLUDED_NON_TICKET_CATEGORIES: frozenset[str] = frozenset(EXCLUDED_ISSUE_REASONS.keys())
CONFIRMED_OPEN_STATES: frozenset[str] = frozenset({"OPEN", "AWAITING CUSTOMER"})
CONFIRMED_CLOSED_STATES: frozenset[str] = frozenset({"CLOSED", "RESOLVED"})

_TABLE_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_REQUIRED_DATAFRAME_COLUMNS: frozenset[str] = frozenset(
    {"ticket_id", "created_at", "closed_at", "plan_group"}
)

DataSource = Union[duckdb.DuckDBPyConnection, Path, str, pd.DataFrame]


@dataclass(frozen=True)
class ServiceMeasures:
    """Consolidated result returned by :func:`compute_service_measures`."""

    ticket_volume: int
    median_time_to_close_hours: float | None
    p90_time_to_close_hours: float | None
    open_backlog: int
    share_closed_within_sla: float | None
    closed_ticket_count: int
    sla_eligible_closed_count: int
    sla_met_count: int
    unknown_plan_closed_count: int
    awaiting_customer_count: int
    missing_state_unclosed_count: int = 0
    provisional_exclusions_applied: bool = True
    time_to_close_basis: str = PROVISIONAL_TIME_TO_CLOSE_LABEL
    percentile_method: str = PERCENTILE_METHOD_LABEL


@dataclass(frozen=True)
class _BoundSpec:
    timestamp: datetime
    inclusive: bool


def _parse_bound(
    value: date | datetime | str | None,
    *,
    is_end: bool,
    param_name: str,
) -> _BoundSpec | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _BoundSpec(timestamp=value.replace(tzinfo=None), inclusive=True)
    if isinstance(value, date):
        if is_end:
            next_day = datetime.combine(value + timedelta(days=1), time.min)
            return _BoundSpec(timestamp=next_day, inclusive=False)
        return _BoundSpec(timestamp=datetime.combine(value, time.min), inclusive=True)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f"{param_name} must not be blank.")
        # Date-only string YYYY-MM-DD
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            parsed_date = date.fromisoformat(text)
            return _parse_bound(parsed_date, is_end=is_end, param_name=param_name)
        parsed_dt = parse_timestamp(text)
        if parsed_dt is None:
            try:
                parsed_dt = datetime.fromisoformat(text).replace(tzinfo=None)
            except ValueError as exc:
                raise ValueError(f"Invalid {param_name} value: {value!r}") from exc
        return _BoundSpec(timestamp=parsed_dt, inclusive=True)
    raise TypeError(f"{param_name} must be date, datetime, str, or None; got {type(value).__name__}")


def _normalize_filter_values(values: Sequence[str] | None, *, param_name: str) -> tuple[str, ...] | None:
    if values is None:
        return None
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{param_name} must be a sequence of strings, not {type(values).__name__}")
    cleaned = tuple(str(v).strip().upper() for v in values if str(v).strip())
    return cleaned


def _coerce_timestamp_series(series: pd.Series) -> pd.Series:
    """Parse mixed datetime/string series into naive pandas datetimes, invalid -> NaT."""
    if pd.api.types.is_datetime64_any_dtype(series):
        ts = pd.to_datetime(series, errors="coerce")
        if getattr(ts.dt, "tz", None) is not None:
            return ts.dt.tz_localize(None)
        return ts

    parsed_values: list[datetime | None] = []
    for raw in series:
        if raw is None or (isinstance(raw, float) and pd.isna(raw)) or pd.isna(raw):
            parsed_values.append(None)
            continue
        if isinstance(raw, pd.Timestamp):
            parsed_values.append(raw.tz_localize(None).to_pydatetime() if raw.tzinfo else raw.to_pydatetime())
            continue
        if isinstance(raw, datetime):
            parsed_values.append(raw.replace(tzinfo=None))
            continue
        dt_val = parse_timestamp(raw)
        if dt_val is None:
            try:
                ts_val = pd.to_datetime(str(raw).strip(), errors="raise")
                dt_val = ts_val.tz_localize(None).to_pydatetime() if ts_val.tzinfo else ts_val.to_pydatetime()
            except Exception:
                dt_val = None
        parsed_values.append(dt_val)
    return pd.to_datetime(parsed_values, errors="coerce")


def _table_exists(conn: duckdb.DuckDBPyConnection, table_name: str) -> bool:
    rows = conn.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?",
        [table_name],
    ).fetchall()
    return bool(rows and rows[0][0] > 0)


def _resolve_table_name(conn: duckdb.DuckDBPyConnection, table_name: str | None) -> str:
    if table_name is not None:
        if not _TABLE_NAME_RE.match(table_name):
            raise ValueError(f"Invalid table_name: {table_name!r}")
        if not _table_exists(conn, table_name):
            raise LookupError(f"Table {table_name!r} does not exist in DuckDB connection.")
        return table_name
    for candidate in ("fact_tickets", "tickets_clean"):
        if _table_exists(conn, candidate):
            return candidate
    raise LookupError("Neither 'fact_tickets' nor 'tickets_clean' exists in DuckDB database.")


def _describe_columns(conn: duckdb.DuckDBPyConnection, relation_name: str) -> set[str]:
    return {str(row[0]) for row in conn.execute(f"DESCRIBE {relation_name}").fetchall()}


def _build_base_projection(cols: set[str], relation_name: str) -> str:
    missing_req = _REQUIRED_DATAFRAME_COLUMNS - cols
    if missing_req:
        raise ValueError(
            f"Source relation '{relation_name}' is missing required columns: {sorted(missing_req)}"
        )

    issue_cat_expr = (
        "UPPER(TRIM(COALESCE(CAST(issue_category AS VARCHAR), '')))"
        if "issue_category" in cols
        else "''"
    )
    issue_raw_expr = (
        "UPPER(TRIM(COALESCE(CAST(issue_raw AS VARCHAR), '')))"
        if "issue_raw" in cols
        else "''"
    )
    area_expr = (
        "COALESCE(NULLIF(UPPER(TRIM(CAST(area AS VARCHAR))), ''), 'UNALLOCATED')"
        if "area" in cols
        else "'UNALLOCATED'"
    )
    state_expr = (
        "UPPER(TRIM(COALESCE(CAST(state AS VARCHAR), '')))"
        if "state" in cols
        else "''"
    )

    return f"""
        SELECT
            NULLIF(TRIM(CAST(ticket_id AS VARCHAR)), '') AS ticket_id,
            TRY_CAST(created_at AS TIMESTAMP) AS created_at,
            TRY_CAST(closed_at AS TIMESTAMP) AS closed_at,
            {issue_cat_expr} AS issue_category,
            {issue_raw_expr} AS issue_raw,
            {area_expr} AS area,
            {state_expr} AS state,
            UPPER(TRIM(COALESCE(CAST(plan_group AS VARCHAR), ''))) AS plan_group
        FROM {relation_name}
    """


def _execute_measures_query(
    conn: duckdb.DuckDBPyConnection,
    relation_name: str,
    *,
    start_bound: _BoundSpec | None,
    end_bound: _BoundSpec | None,
    cutoff_bound: _BoundSpec | None,
    areas: tuple[str, ...] | None,
    issue_categories: tuple[str, ...] | None,
    plan_groups: tuple[str, ...] | None,
    home_sla_hours: float,
    business_sla_hours: float,
    exclude_provisional_categories: bool,
    include_missing_state: bool,
) -> ServiceMeasures:
    cols = _describe_columns(conn, relation_name)
    base_projection = _build_base_projection(cols, relation_name)

    excluded_categories = (
        EXCLUDED_NON_TICKET_CATEGORIES
        if exclude_provisional_categories
        else CONFIRMED_NON_TICKET_CATEGORIES
    )
    excluded_list_sql = ", ".join(f"'{cat}'" for cat in sorted(excluded_categories))
    open_states_sql = ", ".join(f"'{st}'" for st in sorted(CONFIRMED_OPEN_STATES))
    known_states_sql = ", ".join(
        f"'{st}'" for st in sorted(CONFIRMED_OPEN_STATES | CONFIRMED_CLOSED_STATES)
    )

    filter_clauses: list[str] = []
    filter_params: list[object] = []

    if areas is not None:
        if not areas:
            filter_clauses.append("1 = 0")
        else:
            placeholders = ", ".join("?" for _ in areas)
            filter_clauses.append(f"area IN ({placeholders})")
            filter_params.extend(areas)

    if issue_categories is not None:
        if not issue_categories:
            filter_clauses.append("1 = 0")
        else:
            placeholders = ", ".join("?" for _ in issue_categories)
            filter_clauses.append(f"issue_category IN ({placeholders})")
            filter_params.extend(issue_categories)

    if plan_groups is not None:
        if not plan_groups:
            filter_clauses.append("1 = 0")
        else:
            placeholders = ", ".join("?" for _ in plan_groups)
            filter_clauses.append(f"plan_group IN ({placeholders})")
            filter_params.extend(plan_groups)

    filter_sql = " AND ".join(filter_clauses) if filter_clauses else "TRUE"

    period_clauses: list[str] = ["created_at IS NOT NULL"]
    period_params: list[object] = []
    if start_bound is not None:
        op = ">=" if start_bound.inclusive else ">"
        period_clauses.append(f"created_at {op} ?")
        period_params.append(start_bound.timestamp)
    if end_bound is not None:
        op = "<=" if end_bound.inclusive else "<"
        period_clauses.append(f"created_at {op} ?")
        period_params.append(end_bound.timestamp)
    period_sql = " AND ".join(period_clauses)

    backlog_params: list[object] = []
    missing_state_params: list[object] = []
    if include_missing_state:
        unclosed_null_state_pred = f"state NOT IN ({', '.join(repr(s) for s in sorted(CONFIRMED_CLOSED_STATES))})"
    else:
        unclosed_null_state_pred = f"state IN ({open_states_sql})"

    if cutoff_bound is not None:
        le_op = "<=" if cutoff_bound.inclusive else "<"
        gt_op = ">" if cutoff_bound.inclusive else ">="
        backlog_sql = f"""
            created_at IS NOT NULL
            AND created_at {le_op} ?
            AND (
                (closed_at IS NULL AND {unclosed_null_state_pred})
                OR (closed_at IS NOT NULL AND closed_at >= created_at AND closed_at {gt_op} ?)
            )
        """
        backlog_params.extend([cutoff_bound.timestamp, cutoff_bound.timestamp])
        missing_state_sql = f"""
            created_at IS NOT NULL
            AND created_at {le_op} ?
            AND closed_at IS NULL
            AND state NOT IN ({known_states_sql})
        """
        missing_state_params.append(cutoff_bound.timestamp)
    else:
        backlog_sql = f"""
            created_at IS NOT NULL
            AND closed_at IS NULL
            AND {unclosed_null_state_pred}
        """
        missing_state_sql = f"""
            created_at IS NOT NULL
            AND closed_at IS NULL
            AND state NOT IN ({known_states_sql})
        """

    sql = f"""
    WITH raw_typed AS (
        {base_projection}
    ),
    qualifying_dedup AS (
        SELECT
            ticket_id,
            created_at,
            closed_at,
            issue_category,
            issue_raw,
            area,
            state,
            plan_group
        FROM raw_typed
        WHERE ticket_id IS NOT NULL
          AND issue_category NOT IN ({excluded_list_sql})
          AND issue_raw NOT IN ({excluded_list_sql})
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY ticket_id
            ORDER BY created_at ASC NULLS LAST
        ) = 1
    ),
    filtered AS (
        SELECT *
        FROM qualifying_dedup
        WHERE {filter_sql}
    ),
    period_tickets AS (
        SELECT *
        FROM filtered
        WHERE {period_sql}
    ),
    eligible_closed AS (
        SELECT
            ticket_id,
            plan_group,
            EPOCH(closed_at - created_at) / 3600.0 AS elapsed_hours,
            CASE
                WHEN plan_group = 'HOME' THEN CAST(? AS DOUBLE)
                WHEN plan_group = 'BUSINESS' THEN CAST(? AS DOUBLE)
                ELSE NULL
            END AS sla_target_hours
        FROM period_tickets
        WHERE closed_at IS NOT NULL
          AND closed_at >= created_at
          AND state NOT IN ('OPEN', 'AWAITING CUSTOMER')
    ),
    sla_evaluated AS (
        SELECT
            elapsed_hours,
            sla_target_hours,
            CASE
                WHEN sla_target_hours IS NULL THEN NULL
                ELSE elapsed_hours <= sla_target_hours
            END AS within_sla
        FROM eligible_closed
    ),
    backlog_tickets AS (
        SELECT ticket_id
        FROM filtered
        WHERE {backlog_sql}
    ),
    missing_state_unclosed AS (
        SELECT ticket_id
        FROM filtered
        WHERE {missing_state_sql}
    ),
    period_agg AS (
        SELECT
            COUNT(*)::BIGINT AS ticket_volume,
            COUNT(*) FILTER (WHERE state = 'AWAITING CUSTOMER')::BIGINT AS awaiting_customer_count
        FROM period_tickets
    ),
    closed_agg AS (
        SELECT
            COUNT(*)::BIGINT AS closed_ticket_count,
            MEDIAN(elapsed_hours)::DOUBLE AS median_time_to_close_hours,
            QUANTILE_CONT(elapsed_hours, 0.90)::DOUBLE AS p90_time_to_close_hours,
            COUNT(*) FILTER (WHERE within_sla IS NOT NULL)::BIGINT AS sla_eligible_closed_count,
            COUNT(*) FILTER (WHERE within_sla IS TRUE)::BIGINT AS sla_met_count,
            COUNT(*) FILTER (WHERE within_sla IS NULL)::BIGINT AS unknown_plan_closed_count
        FROM sla_evaluated
    ),
    backlog_agg AS (
        SELECT COUNT(*)::BIGINT AS open_backlog
        FROM backlog_tickets
    ),
    missing_state_agg AS (
        SELECT COUNT(*)::BIGINT AS missing_state_unclosed_count
        FROM missing_state_unclosed
    )
    SELECT
        p.ticket_volume,
        c.median_time_to_close_hours,
        c.p90_time_to_close_hours,
        b.open_backlog,
        CASE
            WHEN c.sla_eligible_closed_count > 0
            THEN (c.sla_met_count * 100.0) / c.sla_eligible_closed_count
            ELSE NULL
        END AS share_closed_within_sla,
        c.closed_ticket_count,
        c.sla_eligible_closed_count,
        c.sla_met_count,
        c.unknown_plan_closed_count,
        p.awaiting_customer_count,
        m.missing_state_unclosed_count
    FROM period_agg AS p
    CROSS JOIN closed_agg AS c
    CROSS JOIN backlog_agg AS b
    CROSS JOIN missing_state_agg AS m
    """

    all_params: list[object] = [
        *filter_params,
        *period_params,
        home_sla_hours,
        business_sla_hours,
        *backlog_params,
        *missing_state_params,
    ]
    rows = conn.execute(sql, all_params).fetchall()
    assert rows
    row = rows[0]

    return ServiceMeasures(
        ticket_volume=int(row[0]),
        median_time_to_close_hours=float(row[1]) if row[1] is not None else None,
        p90_time_to_close_hours=float(row[2]) if row[2] is not None else None,
        open_backlog=int(row[3]),
        share_closed_within_sla=float(row[4]) if row[4] is not None else None,
        closed_ticket_count=int(row[5]),
        sla_eligible_closed_count=int(row[6]),
        sla_met_count=int(row[7]),
        unknown_plan_closed_count=int(row[8]),
        awaiting_customer_count=int(row[9]),
        missing_state_unclosed_count=int(row[10]),
        provisional_exclusions_applied=exclude_provisional_categories,
    )


def _compute_measures_impl(
    source: DataSource,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    home_sla_hours: float = HOME_SLA_HOURS,
    business_sla_hours: float = BUSINESS_SLA_HOURS,
    exclude_provisional_categories: bool = True,
    include_missing_state: bool = False,
) -> ServiceMeasures:
    if home_sla_hours <= 0 or business_sla_hours <= 0:
        raise ValueError("SLA thresholds must be strictly positive numbers of hours.")

    start_bound = _parse_bound(start_date, is_end=False, param_name="start_date")
    end_bound = _parse_bound(end_date, is_end=True, param_name="end_date")
    if start_bound is not None and end_bound is not None:
        start_cmp = start_bound.timestamp
        end_cmp = end_bound.timestamp
        if (end_bound.inclusive and start_cmp > end_cmp) or (not end_bound.inclusive and start_cmp >= end_cmp):
            raise ValueError("start_date must not be later than end_date.")

    cutoff_bound = (
        _parse_bound(as_of, is_end=True, param_name="as_of")
        if as_of is not None
        else end_bound
    )

    norm_areas = _normalize_filter_values(areas, param_name="areas")
    norm_categories = _normalize_filter_values(issue_categories, param_name="issue_categories")
    norm_plans = _normalize_filter_values(plan_groups, param_name="plan_groups")

    if isinstance(source, duckdb.DuckDBPyConnection):
        resolved_table = _resolve_table_name(source, table_name)
        return _execute_measures_query(
            source,
            resolved_table,
            start_bound=start_bound,
            end_bound=end_bound,
            cutoff_bound=cutoff_bound,
            areas=norm_areas,
            issue_categories=norm_categories,
            plan_groups=norm_plans,
            home_sla_hours=home_sla_hours,
            business_sla_hours=business_sla_hours,
            exclude_provisional_categories=exclude_provisional_categories,
            include_missing_state=include_missing_state,
        )

    if isinstance(source, (Path, str)):
        db_path = Path(source)
        if not db_path.exists():
            raise FileNotFoundError(f"DuckDB database not found: {db_path}")
        with duckdb.connect(str(db_path), read_only=True) as conn:
            resolved_table = _resolve_table_name(conn, table_name)
            return _execute_measures_query(
                conn,
                resolved_table,
                start_bound=start_bound,
                end_bound=end_bound,
                cutoff_bound=cutoff_bound,
                areas=norm_areas,
                issue_categories=norm_categories,
                plan_groups=norm_plans,
                home_sla_hours=home_sla_hours,
                business_sla_hours=business_sla_hours,
                exclude_provisional_categories=exclude_provisional_categories,
                include_missing_state=include_missing_state,
            )

    if isinstance(source, pd.DataFrame):
        missing_cols = _REQUIRED_DATAFRAME_COLUMNS - set(source.columns)
        if missing_cols:
            raise ValueError(f"DataFrame missing required columns: {sorted(missing_cols)}")

        staged = source.copy()
        staged["created_at"] = _coerce_timestamp_series(staged["created_at"])
        staged["closed_at"] = _coerce_timestamp_series(staged["closed_at"])

        with duckdb.connect(":memory:") as mem_conn:
            mem_conn.register("_measures_df_stage", staged)
            try:
                return _execute_measures_query(
                    mem_conn,
                    "_measures_df_stage",
                    start_bound=start_bound,
                    end_bound=end_bound,
                    cutoff_bound=cutoff_bound,
                    areas=norm_areas,
                    issue_categories=norm_categories,
                    plan_groups=norm_plans,
                    home_sla_hours=home_sla_hours,
                    business_sla_hours=business_sla_hours,
                    exclude_provisional_categories=exclude_provisional_categories,
                    include_missing_state=include_missing_state,
                )
            finally:
                mem_conn.unregister("_measures_df_stage")

    raise TypeError(
        "source must be a duckdb.DuckDBPyConnection, Path/str to a DuckDB file, "
        f"or pandas.DataFrame; got {type(source).__name__}"
    )


def compute_ticket_volume(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    exclude_provisional_categories: bool = True,
) -> int:
    """Count distinct qualifying tickets created within the requested reporting period.

    Always excludes confirmed ``TEST`` non-ticket rows, drops rows missing
    ``ticket_id`` or ``created_at``, and deduplicates duplicate ``ticket_id``s.
    Provisional ``INSTALLATION`` and ``BILLING`` exclusions (pending Anoop Menon
    confirmation) apply when ``exclude_provisional_categories=True``.
    """
    return _compute_measures_impl(
        source,
        start_date=start_date,
        end_date=end_date,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        exclude_provisional_categories=exclude_provisional_categories,
    ).ticket_volume


def compute_median_time_to_close(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    exclude_provisional_categories: bool = True,
) -> float | None:
    """Compute provisional median time-to-close in hours (CREATED to CLOSED).

    Includes only deduplicated qualifying closed tickets with valid non-negative
    durations (``closed_at >= created_at`` and state not ``OPEN`` or
    ``AWAITING CUSTOMER``). Returns ``None`` when no eligible closed tickets exist.
    """
    return _compute_measures_impl(
        source,
        start_date=start_date,
        end_date=end_date,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        exclude_provisional_categories=exclude_provisional_categories,
    ).median_time_to_close_hours


def compute_p90_time_to_close(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    exclude_provisional_categories: bool = True,
) -> float | None:
    """Compute provisional 90th-percentile time-to-close in hours (CREATED to CLOSED).

    Uses the exact same eligible closed-ticket population as
    :func:`compute_median_time_to_close` and DuckDB's ``QUANTILE_CONT(..., 0.90)``
    continuous linear-interpolation convention. Returns ``None`` if empty.
    """
    return _compute_measures_impl(
        source,
        start_date=start_date,
        end_date=end_date,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        exclude_provisional_categories=exclude_provisional_categories,
    ).p90_time_to_close_hours


def compute_open_backlog(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    as_of: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    exclude_provisional_categories: bool = True,
    include_missing_state: bool = False,
) -> int:
    """Count qualifying tickets created on/before cutoff that remain unresolved/open.

    Uses ``as_of`` (or ``end_date`` when ``as_of`` is omitted) as the cutoff.
    By default (``include_missing_state=False``), unclosed records count only
    when ``state`` is explicitly open (``OPEN`` or ``AWAITING CUSTOMER``), plus
    records with a valid ``closed_at > cutoff``. Records missing both ``state``
    and ``closed_at`` are not automatically classified as open and are surfaced
    via ``ServiceMeasures.missing_state_unclosed_count`` (set
    ``include_missing_state=True`` to include them in sensitivity checks).
    """
    return _compute_measures_impl(
        source,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        exclude_provisional_categories=exclude_provisional_categories,
        include_missing_state=include_missing_state,
    ).open_backlog


def compute_share_closed_within_sla(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    home_sla_hours: float = HOME_SLA_HOURS,
    business_sla_hours: float = BUSINESS_SLA_HOURS,
    exclude_provisional_categories: bool = True,
) -> float | None:
    """Compute percentage (0.0-100.0) of eligible tickets closed within applicable SLA.

    Applies a 24-hour SLA for ``HOME`` and a 4-hour SLA for ``BUSINESS`` on
    provisional CREATED-to-CLOSED elapsed hours. ``UNKNOWN`` or missing plans are
    excluded from the SLA denominator (never defaulted to ``HOME``). Returns
    ``None`` when the eligible denominator is zero.
    """
    return _compute_measures_impl(
        source,
        start_date=start_date,
        end_date=end_date,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        home_sla_hours=home_sla_hours,
        business_sla_hours=business_sla_hours,
        exclude_provisional_categories=exclude_provisional_categories,
    ).share_closed_within_sla


def compute_service_measures(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    plan_groups: Sequence[str] | None = None,
    table_name: str | None = None,
    home_sla_hours: float = HOME_SLA_HOURS,
    business_sla_hours: float = BUSINESS_SLA_HOURS,
    exclude_provisional_categories: bool = True,
    include_missing_state: bool = False,
) -> ServiceMeasures:
    """Compute all five centralized CivicPulse service measures in one pass.

    Returns a :class:`ServiceMeasures` instance containing ticket volume,
    provisional median and P90 time-to-close (hours), open backlog, and SLA
    compliance percentage along with diagnostic denominator and data-quality
    counts (including ``missing_state_unclosed_count`` and
    ``provisional_exclusions_applied``).
    """
    return _compute_measures_impl(
        source,
        start_date=start_date,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
        plan_groups=plan_groups,
        table_name=table_name,
        home_sla_hours=home_sla_hours,
        business_sla_hours=business_sla_hours,
        exclude_provisional_categories=exclude_provisional_categories,
        include_missing_state=include_missing_state,
    )
