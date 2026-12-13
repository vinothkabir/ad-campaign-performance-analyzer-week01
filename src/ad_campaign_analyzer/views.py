"""Streamlit views. Each receives the same filtered observations."""

from hashlib import sha256
from math import ceil

import pandas as pd
import streamlit as st

from . import charts
from .analysis import (
    PERIODS, campaign_totals, export_campaigns, search_campaigns, summarize, time_series,
)
from .charts import LABELS, PLATFORM_METRICS, display_value

DETAILS = {
    "name": "Campaign Name", "platform": "Platform", "audience": "Audience",
    "goal": "Goal", "spend": "Spend", "revenue": "Revenue", "roi": "ROI",
    "clicks": "Clicks", "conversions": "Conversions", "cta": "CTA", "cpa": "CPA",
}
KPI_ROWS = (("spend", "revenue", "clicks", "conversions"), ("ctr", "conversion_rate", "roi"))
HELP = {
    "spend": "Total acquisition cost in USD.",
    "clicks": "Total recorded clicks.",
    "conversions": "Estimated from clicks × conversion rate, rounded per record.",
    "revenue": "Estimated from spend × (1 + net ROI).",
    "ctr": "Click-through rate • clicks ÷ impressions",
    "cpc": "Cost per click • spend ÷ clicks",
    "cpa": "Cost per acquisition • spend ÷ estimated conversions",
    "conversion_rate": "Estimated conversions ÷ clicks",
    "roi": "Net return on investment • (revenue − spend) ÷ spend",
}


def kpis(stats: pd.Series) -> None:
    for row in KPI_ROWS:
        for col, key in zip(st.columns(len(row)), row):
            label = LABELS[key]
            if key in KPI_ROWS[0]:
                label = "Total " + label.lower()
            col.metric(label, display_value(key, stats[key]), help=HELP[key], border=True)


def table(frame: pd.DataFrame, columns: dict[str, str], selection_key: str = ""):
    visible = frame[list(columns)].copy()
    config = {}
    for key, title in columns.items():
        if key in charts.RATES:
            visible[key] *= 100
            config[key] = st.column_config.NumberColumn(title, format="%.2f%%")
        elif key in charts.CURRENCY:
            config[key] = st.column_config.NumberColumn(title, format="$%.2f")
        elif key == "date":
            config[key] = st.column_config.DateColumn(title, format="YYYY-MM-DD")
        elif key == "name":
            config[key] = st.column_config.TextColumn(title, width="medium", pinned=True)
        else:
            config[key] = title
    if "cta" in visible:
        visible["cta"] = visible["cta"].replace("", "—")
    return st.dataframe(
        visible, hide_index=True, width="stretch", column_config=config,
        on_select="rerun" if selection_key else "ignore", selection_mode="single-row",
        key=selection_key or None,
    )


def chart(figure, key: str) -> None:
    st.plotly_chart(
        figure, key=key, theme=None, width="stretch",
        config={"displaylogo": False, "displayModeBar": "hover"},
    )


def trend_panels(frame: pd.DataFrame, period: str, prefix: str) -> None:
    series = time_series(frame, period)
    left, right = st.columns(2)
    with left.container(border=True, key=f"panel_{prefix}_money"):
        st.subheader("Spend vs. revenue")
        chart(charts.money_trend(series), f"{prefix}_money")
    with right.container(border=True, key=f"panel_{prefix}_conversions"):
        st.subheader("Conversions over time")
        chart(charts.metric_trend(series, "conversions", False), f"{prefix}_conversions")


def overview(frame: pd.DataFrame) -> None:
    kpis(summarize(frame).iloc[0])
    campaigns = campaign_totals(frame)
    period = st.segmented_control(
        "Trend interval", list(PERIODS), default="Monthly", required=True,
        label_visibility="collapsed",
    )
    trend_panels(frame, period, "overview")
    left, right = st.columns(2)
    with left.container(border=True, key="panel_share"):
        st.subheader("Spend distribution")
        if frame.spend.sum() > 0:
            chart(charts.spend_distribution(summarize(frame, ("platform",))), "spend_share")
        else:
            st.info("There is no spend to distribute for this selection.")
    with right.container(border=True, key="panel_rank"):
        st.subheader("Top performing campaigns")
        metric = st.segmented_control(
            "Rank campaigns by", ["roi", "revenue", "conversions"], default="roi",
            format_func=LABELS.get, label_visibility="collapsed", required=True,
        )
        if campaigns[metric].notna().any():
            chart(charts.ranking(campaigns, metric, campaigns=True), "leaders")
        else:
            st.info("ROI requires positive spend.")
    ranked = campaigns.dropna(subset=["roi"])
    if ranked.empty:
        return
    top = ranked.loc[ranked.roi.idxmax()]
    peers = ranked[(ranked.goal == top.goal) & (ranked.campaign != top.campaign)]
    if not peers.empty:
        baseline = summarize(peers).iloc[0].roi
        st.info(
            f"**{top.campaign}** on {top.platform} returned **{top.roi:.1%} ROI**. "
            f"The other campaigns targeting {top.goal} returned {baseline:.1%} "
            "combined. Compare their audiences and acquisition costs in Campaign Details."
        )


def comparison(frame: pd.DataFrame) -> None:
    grouped = summarize(frame, ("platform",)).sort_values("roi", ascending=False)
    columns = {"platform": "Platform", **{k: LABELS[k] for k in PLATFORM_METRICS}}
    table(grouped, columns)
    left, right = st.columns(2)
    with left.container(border=True, key="panel_roi"):
        st.subheader("ROI by platform")
        if grouped.roi.notna().any():
            chart(charts.ranking(grouped, "roi"), "platform_roi")
        else:
            st.info("ROI requires positive spend.")
    with right.container(border=True, key="panel_bars"):
        st.subheader("Spend vs. revenue")
        chart(charts.money_bars(grouped), "platform_money")
    with st.container(border=True, key="panel_funnel"):
        st.subheader("Conversion funnel by platform")
        st.caption("Each funnel starts at its own impression count. Labels show totals.")
        if grouped.impressions.sum():
            chart(charts.funnels(grouped), "funnels")
        else:
            st.info("No impressions were recorded in this selection.")
    with st.container(border=True, key="panel_heatmap"):
        st.subheader("Platform performance matrix")
        st.caption(
            "Darker cells show higher values within each column, except for CPC and "
            "CPA where lower costs are darker. A dash means the ratio is undefined."
        )
        chart(charts.heatmap(grouped), "matrix")


def drill_down(frame: pd.DataFrame, selected: pd.Series) -> None:
    history = frame.loc[frame.campaign == selected.campaign].sort_values("date")
    st.divider()
    st.subheader(selected["name"])
    st.caption(
        f"{selected.campaign} · {selected.platform} · {selected.audience} · "
        f"{selected.goal} · CTA  {selected.cta or 'Unavailable'}"
    )
    kpis(selected)
    with st.container(border=True, key="panel_detail_totals"):
        st.subheader("Revenue vs. spend")
        chart(charts.money_bars(pd.DataFrame([selected])), "campaign_money")
    if len(history) == 1:
        st.info(
            "This campaign has one recorded date in the selection. Trends require "
            "at least two dates for the same campaign ID."
        )
    else:
        trend_panels(history, "Daily", "detail")
    st.subheader("Performance history")
    table(history, {
        "date": "Date", "impressions": "Impressions", **LABELS, "cta": "CTA",
    })


def details(frame: pd.DataFrame) -> None:
    search, sort, direction = st.columns([2, 1, 1])
    query = search.text_input(
        "Search campaigns", placeholder="Name, ID, company, platform, audience or goal",
        key="search",
    )
    field = sort.selectbox(
        "Sort by", list(DETAILS), format_func=DETAILS.get, index=list(DETAILS).index("roi"),
    )
    ascending = direction.selectbox("Order", ["Descending", "Ascending"]) == "Ascending"
    results = search_campaigns(campaign_totals(frame), query)
    if results.empty:
        st.info("No campaigns match this search. Try another name or ID.")
        return
    results = results.sort_values(
        [field, "campaign"], ascending=[ascending, True], kind="stable",
    )
    per_page, navigate, count, download = st.columns([1, 1, 1.5, 1.5], vertical_alignment="bottom")
    size = per_page.selectbox("Rows per page", [10, 20, 50, 100])
    pages = ceil(len(results) / size)
    if st.session_state.get("page", 1) > pages:
        st.session_state.page = 1
    page = navigate.number_input(f"Page of {pages}", 1, pages, key="page", step=1)
    offset = (page - 1) * size
    current = results.iloc[offset:offset + size]
    count.caption(f"Showing {offset + 1}–{offset + len(current)} of {len(results)} campaigns")
    download.download_button(
        "Export filtered CSV", export_campaigns(results, DETAILS),
        file_name="pragzee-fit-campaigns.csv", mime="text/csv",
        icon=":material/download:", on_click="ignore", width="stretch",
    )
    st.caption(
        "Select a row to explore its performance. Sort by and Order apply across all pages. "
        "Export includes every matching campaign."
    )
    # Invalidate positional selections whenever the displayed IDs change.
    row_ids = tuple(current.campaign)
    digest = sha256(repr(row_ids).encode()).hexdigest()[:16]
    event = table(current, DETAILS, f"campaign_rows_{digest}")
    if event.selection.rows:
        drill_down(frame, current.iloc[event.selection.rows[0]])


def trends(frame: pd.DataFrame) -> None:
    left, middle, right = st.columns(3, vertical_alignment="bottom")
    metric = left.selectbox(
        "Metric", list(LABELS), index=list(LABELS).index("roi"), format_func=LABELS.get
    )
    period = middle.selectbox("Interval", list(PERIODS), index=2)
    split = right.toggle("Split by platform")
    series = time_series(frame, period, split)
    if series[metric].notna().any():
        with st.container(border=True, key="panel_series"):
            chart(charts.metric_trend(series, metric, split), "time_series")
    else:
        st.info("This metric is undefined for the selection.")
    st.caption(
        "Dates mark the start of each period. Lines connect periods with recorded data."
    )
