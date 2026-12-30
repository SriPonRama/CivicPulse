"""Data loading, filtering, ranking, and daily trend preparation for CivicPulse dashboard.

All five core service KPIs (ticket volume, provisional median and P90 time-to-close,
open backlog, and SLA compliance) are delegated strictly to
:mod:`civicpulse.analytics.measures` so no metric definitions are duplicated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, Sequence

import duckdb
import pandas as pd

from civicpulse.analytics.measures import (
    CONFIRMED_NON_TICKET_CATEGORIES,
    PROVISIONAL_EXCLUDED_CATEGORIES,
    ServiceMeasures,
    compute_service_measures,
)
from civicpulse.ingestion.loader import DEFAULT_DB_PATH, DEFAULT_PROCESSED_DIR
from civicpulse.validation.rules import PII_COLUMNS

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FACT_PARQUET = DEFAULT_PROCESSED_DIR / "fact_tickets.parquet"
DEFAULT_CLEAN_PARQUET = DEFAULT_PROCESSED_DIR / "tickets_clean.parquet"

AREA_RANKING_LABEL = "Areas ranked by ticket volume"

FAULT_GROUP_MAP: dict[str, str] = {
    "NO INTERNET": "Group 1: Connectivity & Hardware",
    "LINK DOWN": "Group 1: Connectivity & Hardware",
    "ONT FAULT": "Group 1: Connectivity & Hardware",
    "FREQUENT DISCONNECTION": "Group 1: Connectivity & Hardware",
    "SLOW SPEED": "Group 2: Speed & Wi-Fi",
    "WIFI ISSUE": "Group 2: Speed & Wi-Fi",
}

_SAFE_LOAD_COLUMNS: tuple[str, ...] = (
    "ticket_id",
    "created_at",
    "closed_at",
    "issue_category",
    "issue_raw",
    "area",
    "state",
    "channel",
    "customer_id",
    "plan_group",
    "ticket_month",
    "source_file",
    "loaded_at",
)


@dataclass(frozen=True)
class DashboardDataset:
    """Normalized, PII-free dataset container with provenance metadata."""

    df: pd.DataFrame
    source_mode: str  # "duckdb" | "parquet" | "synthetic" | "empty"
    source_label: str
    is_synthetic: bool
    last_refreshed_at: datetime | None


_MISSING_AREA_TOKENS: frozenset[str] = frozenset({"", "NONE", "NAN", "NULL", "UNALLOCATED"})


def _coerce_filter_date(
    value: date | datetime | str | None,
    *,
    param_name: str,
) -> date | None:
    """Parse date/datetime/ISO string filter bounds safely to a calendar date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f"{param_name} must not be blank.")
        try:
            return date.fromisoformat(text)
        except ValueError:
            try:
                return datetime.fromisoformat(text).date()
            except ValueError as exc:
                raise ValueError(f"Invalid {param_name} value: {value!r}") from exc
    raise TypeError(f"{param_name} must be date, datetime, str, or None; got {type(value).__name__}")


def _resolve_existing_path(candidate: Path) -> Path | None:
    if candidate.exists():
        return candidate
    if not candidate.is_absolute():
        rooted = REPO_ROOT / candidate
        if rooted.exists():
            return rooted
    return None


def _strip_pii_and_normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Drop any direct PII columns and normalize fields for consistent dashboard filtering."""
    if df is None or df.empty:
        return pd.DataFrame(
            columns=[
                "ticket_id",
                "created_at",
                "closed_at",
                "issue_category",
                "issue_raw",
                "area",
                "state",
                "channel",
                "customer_id",
                "plan_group",
                "ticket_month",
                "source_file",
                "loaded_at",
            ]
        )

    cleaned = df.copy()
    drop_cols = [
        c for c in cleaned.columns if str(c).strip().upper() in set(PII_COLUMNS) | {"CUSTOMER_NAME", "PHONE_NUMBER"}
    ]
    if drop_cols:
        cleaned = cleaned.drop(columns=drop_cols)

    cleaned["ticket_id"] = cleaned["ticket_id"].fillna("").astype(str).str.strip()
    cleaned = cleaned[
        cleaned["ticket_id"].ne("")
        & ~cleaned["ticket_id"].str.lower().isin({"none", "nan", "null"})
    ].copy()

    cleaned["created_at"] = pd.to_datetime(cleaned["created_at"], errors="coerce")
    if getattr(cleaned["created_at"].dt, "tz", None) is not None:
        cleaned["created_at"] = cleaned["created_at"].dt.tz_localize(None)

    cleaned["closed_at"] = pd.to_datetime(cleaned["closed_at"], errors="coerce")
    if getattr(cleaned["closed_at"].dt, "tz", None) is not None:
        cleaned["closed_at"] = cleaned["closed_at"].dt.tz_localize(None)

    if "issue_category" in cleaned.columns:
        cleaned["issue_category"] = (
            cleaned["issue_category"].fillna("").astype(str).str.strip().str.upper()
        )
    else:
        cleaned["issue_category"] = ""

    if "issue_raw" in cleaned.columns:
        cleaned["issue_raw"] = cleaned["issue_raw"].fillna("").astype(str).str.strip().str.upper()
    else:
        cleaned["issue_raw"] = cleaned["issue_category"]

    if "area" in cleaned.columns:
        raw_area = cleaned["area"].fillna("").astype(str).str.strip().str.upper()
        cleaned["area"] = raw_area.where(~raw_area.isin(_MISSING_AREA_TOKENS), "Unallocated")
    else:
        cleaned["area"] = "Unallocated"

    if "state" in cleaned.columns:
        cleaned["state"] = cleaned["state"].fillna("").astype(str).str.strip().str.upper()
    else:
        cleaned["state"] = ""

    if "plan_group" in cleaned.columns:
        cleaned["plan_group"] = (
            cleaned["plan_group"].fillna("UNKNOWN").astype(str).str.strip().str.upper()
        )
        cleaned.loc[cleaned["plan_group"] == "", "plan_group"] = "UNKNOWN"
    else:
        cleaned["plan_group"] = "UNKNOWN"

    for optional_col, default_val in (
        ("channel", "UNKNOWN"),
        ("customer_id", ""),
        ("source_file", "unknown"),
    ):
        if optional_col not in cleaned.columns:
            cleaned[optional_col] = default_val
        else:
            cleaned[optional_col] = cleaned[optional_col].fillna(default_val).astype(str).str.strip()

    if "ticket_month" not in cleaned.columns:
        cleaned["ticket_month"] = cleaned["created_at"].dt.strftime("%Y-%m").fillna("")
    else:
        cleaned["ticket_month"] = cleaned["ticket_month"].fillna("").astype(str).str.strip()

    if "loaded_at" not in cleaned.columns:
        cleaned["loaded_at"] = pd.NaT
    else:
        cleaned["loaded_at"] = pd.to_datetime(cleaned["loaded_at"], errors="coerce")

    # Deduplicate by ticket_id keeping earliest created_at, matching measures.py semantics.
    cleaned = cleaned.sort_values(by=["created_at", "ticket_id"], na_position="last")
    cleaned = cleaned.drop_duplicates(subset=["ticket_id"], keep="first").reset_index(drop=True)
    return cleaned


def build_synthetic_preview_dataframe() -> pd.DataFrame:
    """Build a deterministic, non-confidential synthetic preview dataset.

    Clearly flagged as synthetic when real Tarang Broadband files are unavailable
    (such as fresh repository clones or public cloud deployments).
    """
    areas = [
        "KAKKANAD",
        "EDAPPALLY",
        "ALUVA",
        "KALOOR",
        "THRISSUR CENTRAL",
        "ALAPPUZHA NORTH",
        "VYTTILA",
        "Unallocated",
    ]
    categories = [
        "NO INTERNET",
        "LINK DOWN",
        "ONT FAULT",
        "FREQUENT DISCONNECTION",
        "SLOW SPEED",
        "WIFI ISSUE",
    ]
    channels = ("APP", "PHONE", "WHATSAPP")

    base_day = datetime(2026, 10, 1, 8, 30)
    records: list[dict[str, object]] = []
    ticket_seq = 1

    for day_offset in range(31):
        day_dt = base_day + timedelta(days=day_offset)
        # Vary daily volume realistically across days and areas.
        daily_count = 4 + (day_offset % 5) + (2 if day_offset in (5, 12, 19, 25) else 0)
        for item_idx in range(daily_count):
            area = areas[(day_offset * 3 + item_idx) % len(areas)]
            # Give top areas higher volume for a clear ranked distribution.
            if item_idx == 0:
                area = "KAKKANAD"
            elif item_idx == 1 and day_offset % 2 == 0:
                area = "EDAPPALLY"

            category = categories[(day_offset + item_idx * 2) % len(categories)]
            plan_group = (
                "BUSINESS"
                if (ticket_seq % 5 == 0)
                else ("UNKNOWN" if ticket_seq % 17 == 0 else "HOME")
            )
            created_at = day_dt + timedelta(hours=(item_idx * 2) % 10, minutes=(ticket_seq * 7) % 60)

            if day_offset >= 27 and item_idx % 2 == 0:
                state = "AWAITING CUSTOMER" if item_idx % 4 == 0 else "OPEN"
                closed_at = None
            else:
                state = "CLOSED"
                if plan_group == "BUSINESS":
                    duration_hrs = 2.5 if ticket_seq % 3 != 0 else 6.0
                else:
                    duration_hrs = 8.0 + ((ticket_seq * 3) % 24)
                    if ticket_seq % 9 == 0:
                        duration_hrs = 52.0  # Reflects ~48h auto-closure tail
                closed_at = created_at + timedelta(hours=duration_hrs)

            records.append(
                {
                    "ticket_id": f"SYN-PREVIEW-{ticket_seq:04d}",
                    "created_at": created_at,
                    "closed_at": closed_at,
                    "issue_category": category,
                    "issue_raw": category,
                    "area": area,
                    "state": state,
                    "channel": channels[ticket_seq % len(channels)],
                    "customer_id": f"SYN-C{1000 + (ticket_seq % 45)}",
                    "plan_group": plan_group,
                    "ticket_month": created_at.strftime("%Y-%m"),
                    "source_file": "synthetic_preview_2026_10.csv",
                    "loaded_at": datetime(2026, 11, 1, 9, 0),
                }
            )
            ticket_seq += 1

    # Add 2 provisional installation/billing rows and 1 TEST row to verify exclusion behavior.
    records.append(
        {
            "ticket_id": "SYN-PREVIEW-TEST-1",
            "created_at": datetime(2026, 10, 10, 10, 0),
            "closed_at": datetime(2026, 10, 10, 11, 0),
            "issue_category": "TEST",
            "issue_raw": "TEST",
            "area": "KAKKANAD",
            "state": "CLOSED",
            "channel": "APP",
            "customer_id": "SYN-C9999",
            "plan_group": "HOME",
            "ticket_month": "2026-10",
            "source_file": "synthetic_preview_2026_10.csv",
            "loaded_at": datetime(2026, 11, 1, 9, 0),
        }
    )
    records.append(
        {
            "ticket_id": "SYN-PREVIEW-INST-1",
            "created_at": datetime(2026, 10, 11, 11, 0),
            "closed_at": datetime(2026, 10, 11, 15, 0),
            "issue_category": "INSTALLATION",
            "issue_raw": "INSTALLATION",
            "area": "ALUVA",
            "state": "CLOSED",
            "channel": "PHONE",
            "customer_id": "SYN-C9998",
            "plan_group": "HOME",
            "ticket_month": "2026-10",
            "source_file": "synthetic_preview_2026_10.csv",
            "loaded_at": datetime(2026, 11, 1, 9, 0),
        }
    )
    return _strip_pii_and_normalize(pd.DataFrame(records))


def load_dashboard_dataset(
    db_path: Path = DEFAULT_DB_PATH,
    *,
    parquet_candidates: Sequence[Path] = (DEFAULT_FACT_PARQUET, DEFAULT_CLEAN_PARQUET),
    allow_synthetic_fallback: bool = True,
) -> DashboardDataset:
    """Load ticket records from DuckDB, Parquet fallback, or synthetic preview."""
    resolved_db = _resolve_existing_path(Path(db_path))
    if resolved_db is not None:
        with duckdb.connect(str(resolved_db), read_only=True) as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT table_name FROM information_schema.tables"
                ).fetchall()
            }
            target_table = (
                "fact_tickets"
                if "fact_tickets" in tables
                else ("tickets_clean" if "tickets_clean" in tables else None)
            )
            if target_table is not None:
                cols = [
                    str(row[0])
                    for row in conn.execute(f"DESCRIBE {target_table}").fetchall()
                ]
                selected = [c for c in _SAFE_LOAD_COLUMNS if c in cols]
                raw_df = conn.execute(
                    f"SELECT {', '.join(selected)} FROM {target_table}"
                ).df()
                last_refresh: datetime | None = None
                if "run_log" in tables:
                    res = conn.execute("SELECT MAX(loaded_at) FROM run_log").fetchone()
                    if res and res[0] is not None:
                        last_refresh = pd.Timestamp(res[0]).to_pydatetime()
                if last_refresh is None and "loaded_at" in raw_df.columns and not raw_df.empty:
                    max_loaded = pd.to_datetime(raw_df["loaded_at"], errors="coerce").max()
                    if pd.notna(max_loaded):
                        last_refresh = max_loaded.to_pydatetime()
                if last_refresh is None:
                    last_refresh = datetime.fromtimestamp(resolved_db.stat().st_mtime)

                return DashboardDataset(
                    df=_strip_pii_and_normalize(raw_df),
                    source_mode="duckdb",
                    source_label=f"DuckDB ({resolved_db.name} · {target_table})",
                    is_synthetic=False,
                    last_refreshed_at=last_refresh,
                )

    for pq_candidate in parquet_candidates:
        resolved_pq = _resolve_existing_path(Path(pq_candidate))
        if resolved_pq is not None:
            raw_df = pd.read_parquet(resolved_pq)
            last_refresh = datetime.fromtimestamp(resolved_pq.stat().st_mtime)
            return DashboardDataset(
                df=_strip_pii_and_normalize(raw_df),
                source_mode="parquet",
                source_label=f"Parquet ({resolved_pq.name})",
                is_synthetic=False,
                last_refreshed_at=last_refresh,
            )

    if allow_synthetic_fallback:
        synth_df = build_synthetic_preview_dataframe()
        return DashboardDataset(
            df=synth_df,
            source_mode="synthetic",
            source_label="Synthetic Preview Dataset (Demo Mode — Client Data Not Bundled)",
            is_synthetic=True,
            last_refreshed_at=datetime(2026, 11, 1, 9, 0),
        )

    return DashboardDataset(
        df=_strip_pii_and_normalize(pd.DataFrame()),
        source_mode="empty",
        source_label="No dataset available",
        is_synthetic=False,
        last_refreshed_at=None,
    )


def get_qualifying_scope_dataframe(
    df: pd.DataFrame,
    *,
    exclude_provisional_categories: bool = True,
) -> pd.DataFrame:
    """Apply confirmed TEST exclusion and provisional INSTALLATION/BILLING exclusions."""
    norm = _strip_pii_and_normalize(df)
    if norm.empty:
        return norm
    excluded = set(CONFIRMED_NON_TICKET_CATEGORIES)
    if exclude_provisional_categories:
        excluded |= set(PROVISIONAL_EXCLUDED_CATEGORIES)
    mask = ~norm["issue_category"].isin(excluded) & ~norm["issue_raw"].isin(excluded)
    return norm.loc[mask].reset_index(drop=True)


def get_filter_options(
    df: pd.DataFrame,
    *,
    exclude_provisional_categories: bool = True,
) -> tuple[date | None, date | None, list[str], list[str]]:
    """Extract min/max CREATED dates, sorted categories, and sorted areas."""
    scoped = get_qualifying_scope_dataframe(
        df, exclude_provisional_categories=exclude_provisional_categories
    )
    if scoped.empty:
        return None, None, [], []

    valid_dates = scoped["created_at"].dropna()
    min_d = valid_dates.min().date() if not valid_dates.empty else None
    max_d = valid_dates.max().date() if not valid_dates.empty else None

    categories = sorted(c for c in scoped["issue_category"].dropna().unique() if c)
    areas_raw = sorted(a for a in scoped["area"].dropna().unique() if a and a != "Unallocated")
    if "Unallocated" in set(scoped["area"].dropna()):
        areas_raw.append("Unallocated")
    return min_d, max_d, categories, areas_raw


def apply_dashboard_filters(
    df: pd.DataFrame,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    categories: Sequence[str] | None = None,
    areas: Sequence[str] | None = None,
    exclude_provisional_categories: bool = True,
) -> pd.DataFrame:
    """Filter tickets strictly by CREATED date range, category list, and area list."""
    scoped = get_qualifying_scope_dataframe(
        df, exclude_provisional_categories=exclude_provisional_categories
    )
    if scoped.empty:
        return scoped

    parsed_start = _coerce_filter_date(start_date, param_name="start_date")
    parsed_end = _coerce_filter_date(end_date, param_name="end_date")

    if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
        raise ValueError("start_date must not be later than end_date.")

    mask = scoped["created_at"].notna()
    if parsed_start is not None:
        mask &= scoped["created_at"].dt.date >= parsed_start
    if parsed_end is not None:
        mask &= scoped["created_at"].dt.date <= parsed_end

    if categories is not None:
        norm_cats = {str(c).strip().upper() for c in categories if str(c).strip()}
        if not norm_cats:
            return scoped.iloc[0:0].copy()
        mask &= scoped["issue_category"].isin(norm_cats)

    if areas is not None:
        norm_areas = {str(a).strip().upper() for a in areas if str(a).strip()}
        if not norm_areas:
            return scoped.iloc[0:0].copy()
        mask &= scoped["area"].str.upper().isin(norm_areas)

    return scoped.loc[mask].reset_index(drop=True)


def build_ranked_area_table(
    filtered_df: pd.DataFrame,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    exclude_provisional_categories: bool = True,
) -> pd.DataFrame:
    """Build ranked area table ('Areas ranked by ticket volume') using central measures.

    Every area row obtains its volume, closed count, open backlog, provisional median
    time to close, and SLA compliance directly from :func:`compute_service_measures`.
    """
    columns = [
        "Rank",
        "Area",
        "Ticket Volume",
        "Closed Tickets",
        "Open Backlog",
        "Median Time to Close (Provisional hrs)",
        "SLA Compliance (%)",
        "SLA Eligible Closed",
    ]
    scoped = get_qualifying_scope_dataframe(
        filtered_df, exclude_provisional_categories=exclude_provisional_categories
    )
    if scoped.empty:
        return pd.DataFrame(columns=columns)

    area_rows: list[dict[str, object]] = []
    for area_name, group_df in scoped.groupby("area", dropna=False):
        area_measures: ServiceMeasures = compute_service_measures(
            group_df,
            start_date=start_date,
            end_date=end_date,
            exclude_provisional_categories=exclude_provisional_categories,
        )
        if area_measures.ticket_volume == 0:
            continue
        area_rows.append(
            {
                "Area": str(area_name) if str(area_name).strip() else "Unallocated",
                "Ticket Volume": area_measures.ticket_volume,
                "Closed Tickets": area_measures.closed_ticket_count,
                "Open Backlog": area_measures.open_backlog,
                "Median Time to Close (Provisional hrs)": (
                    round(area_measures.median_time_to_close_hours, 2)
                    if area_measures.median_time_to_close_hours is not None
                    else None
                ),
                "SLA Compliance (%)": (
                    round(area_measures.share_closed_within_sla, 2)
                    if area_measures.sla_eligible_closed_count > 0
                    and area_measures.share_closed_within_sla is not None
                    else None
                ),
                "SLA Eligible Closed": area_measures.sla_eligible_closed_count,
            }
        )

    if not area_rows:
        return pd.DataFrame(columns=columns)

    ranked = pd.DataFrame(area_rows).sort_values(
        by=["Ticket Volume", "Area"],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    ranked.insert(0, "Rank", range(1, len(ranked) + 1))
    return ranked


def build_category_breakdown_table(
    filtered_df: pd.DataFrame,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    exclude_provisional_categories: bool = True,
) -> pd.DataFrame:
    """Build fault-category summary table using centralized service measures."""
    columns = [
        "Fault Category",
        "Fault Group",
        "Ticket Volume",
        "Closed Tickets",
        "Open Backlog",
        "Median Time to Close (Provisional hrs)",
        "SLA Compliance (%)",
    ]
    scoped = get_qualifying_scope_dataframe(
        filtered_df, exclude_provisional_categories=exclude_provisional_categories
    )
    if scoped.empty:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, object]] = []
    for cat_name, group_df in scoped.groupby("issue_category", dropna=False):
        cat_str = str(cat_name).strip().upper()
        cat_measures = compute_service_measures(
            group_df,
            start_date=start_date,
            end_date=end_date,
            exclude_provisional_categories=exclude_provisional_categories,
        )
        if cat_measures.ticket_volume == 0:
            continue
        rows.append(
            {
                "Fault Category": cat_str,
                "Fault Group": FAULT_GROUP_MAP.get(cat_str, "Provisional / Other Scope"),
                "Ticket Volume": cat_measures.ticket_volume,
                "Closed Tickets": cat_measures.closed_ticket_count,
                "Open Backlog": cat_measures.open_backlog,
                "Median Time to Close (Provisional hrs)": (
                    round(cat_measures.median_time_to_close_hours, 2)
                    if cat_measures.median_time_to_close_hours is not None
                    else None
                ),
                "SLA Compliance (%)": (
                    round(cat_measures.share_closed_within_sla, 2)
                    if cat_measures.sla_eligible_closed_count > 0
                    and cat_measures.share_closed_within_sla is not None
                    else None
                ),
            }
        )
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame(rows).sort_values(
        by=["Ticket Volume", "Fault Category"], ascending=[False, True]
    ).reset_index(drop=True)


def build_daily_trend(
    filtered_df: pd.DataFrame,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    exclude_provisional_categories: bool = True,
) -> pd.DataFrame:
    """Aggregate filtered ticket volume by CREATED date, filling missing dates with 0."""
    columns = ["ticket_date", "ticket_volume", "closed_tickets_created_day"]
    parsed_start = _coerce_filter_date(start_date, param_name="start_date")
    parsed_end = _coerce_filter_date(end_date, param_name="end_date")
    if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
        raise ValueError("start_date must not be later than end_date.")

    scoped = get_qualifying_scope_dataframe(
        filtered_df, exclude_provisional_categories=exclude_provisional_categories
    )
    scoped = scoped[scoped["created_at"].notna()].copy()
    if scoped.empty:
        return pd.DataFrame(columns=columns)

    scoped["ticket_date"] = scoped["created_at"].dt.date
    scoped["is_closed_ticket"] = (
        scoped["closed_at"].notna()
        & (scoped["closed_at"] >= scoped["created_at"])
        & (~scoped["state"].isin(["OPEN", "AWAITING CUSTOMER"]))
    )

    agg = (
        scoped.groupby("ticket_date", as_index=False)
        .agg(
            ticket_volume=("ticket_id", "count"),
            closed_tickets_created_day=("is_closed_ticket", "sum"),
        )
        .sort_values("ticket_date")
    )

    min_d = parsed_start if parsed_start is not None else agg["ticket_date"].min()
    max_d = parsed_end if parsed_end is not None else agg["ticket_date"].max()
    if min_d > max_d:
        min_d, max_d = agg["ticket_date"].min(), agg["ticket_date"].max()

    full_dates = pd.DataFrame(
        {"ticket_date": [d.date() for d in pd.date_range(min_d, max_d, freq="D")]}
    )
    merged = full_dates.merge(agg, on="ticket_date", how="left")
    merged["ticket_volume"] = merged["ticket_volume"].fillna(0).astype(int)
    merged["closed_tickets_created_day"] = (
        merged["closed_tickets_created_day"].fillna(0).astype(int)
    )
    return merged.sort_values("ticket_date").reset_index(drop=True)
