"""Golden Horizon Altair visualizations for the CivicPulse Streamlit dashboard."""

from __future__ import annotations

import altair as alt
import pandas as pd

from civicpulse.dashboard.styles import GOLDEN_HORIZON_PALETTE


def build_daily_trend_chart(daily_df: pd.DataFrame) -> alt.Chart:
    """Create a Golden Horizon Altair area+line chart of daily ticket volume by CREATED date."""
    p = GOLDEN_HORIZON_PALETTE
    chart_df = daily_df.copy()
    chart_df["ticket_date_dt"] = pd.to_datetime(chart_df["ticket_date"])

    base = alt.Chart(chart_df).encode(
        x=alt.X(
            "ticket_date_dt:T",
            title="Created Date",
            axis=alt.Axis(
                format="%d %b",
                labelColor=p["warm_grey"],
                titleColor=p["dark_charcoal"],
                gridColor=p["border"],
                tickColor=p["border"],
                domainColor=p["border"],
            ),
        ),
        y=alt.Y(
            "ticket_volume:Q",
            title="Daily Ticket Volume",
            scale=alt.Scale(zero=True),
            axis=alt.Axis(
                format="d",
                labelColor=p["warm_grey"],
                titleColor=p["dark_charcoal"],
                gridColor=p["border"],
                tickColor=p["border"],
                domainColor=p["border"],
            ),
        ),
        tooltip=[
            alt.Tooltip("ticket_date_dt:T", title="Created Date", format="%Y-%m-%d"),
            alt.Tooltip("ticket_volume:Q", title="Tickets Created", format=","),
            alt.Tooltip(
                "closed_tickets_created_day:Q",
                title="Closed (of Created Day)",
                format=",",
            ),
        ],
    )

    area = base.mark_area(
        color=p["pale_sunshine"],
        opacity=0.36,
        line={"color": p["deep_gold"], "width": 2.5},
    )
    points = base.mark_circle(
        color=p["gold"],
        stroke=p["dark_charcoal"],
        strokeWidth=1.1,
        size=54,
        opacity=0.95,
    )

    return (
        (area + points)
        .properties(height=330, background=p["card_surface"])
        .configure_view(stroke=p["border"], strokeWidth=1)
        .interactive(bind_y=False)
    )


def build_area_volume_chart(ranked_df: pd.DataFrame) -> alt.Chart:
    """Create a horizontal bar chart of ranked areas in the Golden Horizon palette."""
    p = GOLDEN_HORIZON_PALETTE
    top_df = ranked_df.head(12).copy()

    bars = (
        alt.Chart(top_df)
        .mark_bar(
            color=p["gold"],
            stroke=p["deep_gold"],
            strokeWidth=1,
            cornerRadiusTopRight=5,
            cornerRadiusBottomRight=5,
        )
        .encode(
            x=alt.X(
                "Ticket Volume:Q",
                title="Ticket Volume",
                axis=alt.Axis(
                    format="d",
                    labelColor=p["warm_grey"],
                    titleColor=p["dark_charcoal"],
                    gridColor=p["border"],
                ),
            ),
            y=alt.Y(
                "Area:N",
                sort="-x",
                title="Service Area",
                axis=alt.Axis(
                    labelColor=p["dark_charcoal"],
                    titleColor=p["dark_charcoal"],
                ),
            ),
            tooltip=[
                alt.Tooltip("Rank:Q", title="Rank"),
                alt.Tooltip("Area:N", title="Area"),
                alt.Tooltip("Ticket Volume:Q", title="Ticket Volume", format=","),
                alt.Tooltip("Closed Tickets:Q", title="Closed Tickets", format=","),
                alt.Tooltip("Open Backlog:Q", title="Open Backlog", format=","),
            ],
        )
        .properties(
            height=max(240, min(420, 32 * max(len(top_df), 1))),
            background=p["card_surface"],
        )
        .configure_view(stroke=p["border"], strokeWidth=1)
    )
    return bars
