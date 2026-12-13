"""Plotly visualizations for the Pragzee Fit dashboard."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

TEAL = "#007E69"
BLUE = "#4668CF"
COLORS = {
    "Facebook": BLUE, "Instagram": "#AD5ABC", "Pinterest": "#DA6243", "X": "#254354"
}
LABELS = {
    "spend": "Spend", "revenue": "Revenue", "roi": "ROI", "clicks": "Clicks",
    "conversions": "Conversions", "ctr": "CTR", "cpc": "CPC", "cpa": "CPA",
    "conversion_rate": "Conversion rate",
}
PLATFORM_METRICS = ("spend", "revenue", "roi", "clicks", "conversions", "ctr", "cpc", "cpa")
CURRENCY = ("spend", "revenue", "cpc", "cpa")
RATES = ("ctr", "conversion_rate", "roi")


def display_value(metric: str, value: float) -> str:
    if pd.isna(value):
        return "—"
    if metric in CURRENCY:
        return f"${value:,.2f}"
    if metric in RATES:
        return f"{value:,.2%}"
    return f"{value:,.0f}"


def tick_format(metric: str) -> str:
    if metric in CURRENCY:
        return "$,.2f" if metric in ("cpc", "cpa") else "$,.0f"
    return ".1%" if metric in RATES else ",.0f"


def _style(fig: go.Figure, height: int = 275) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(t=14, b=8, l=6, r=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", size=12, color="#35544F"),
        legend=dict(orientation="h", y=1.03, yanchor="bottom", x=0),
        hoverlabel=dict(bgcolor="white", font_size=14),
    )
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="#E4EEEA", zerolinecolor="#CCDAD6", automargin=True)
    return fig


def money_trend(series: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for metric, color, right in (("spend", BLUE, False), ("revenue", TEAL, True)):
        fig.add_trace(go.Scatter(
            x=series.period, y=series[metric], mode="lines+markers",
            line=dict(color=color, width=3), marker_size=7,
            name=f"{LABELS[metric]} ({'right' if right else 'left'})",
            hovertemplate="$%{y:,.2f}<extra>%{fullData.name}</extra>",
        ), secondary_y=right)
        fig.update_yaxes(
            tickformat="$,.0f", tickfont_color=color, rangemode="tozero",
            showgrid=not right, secondary_y=right,
        )
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(type="date", hoverformat="%b %d, %Y", nticks=6)
    return _style(fig)


def metric_trend(series: pd.DataFrame, metric: str, split: bool) -> go.Figure:
    fig = go.Figure()
    groups = series.groupby("platform") if split else [(LABELS[metric], series)]
    for name, rows in groups:
        values = rows[metric]
        fig.add_scatter(
            x=rows.period, y=values, name=name, mode="lines+markers",
            line=dict(color=COLORS.get(name, TEAL), width=3), marker_size=7,
            fill=None if split else "tozeroy", fillcolor="rgba(0,126,105,0.08)",
            text=[display_value(metric, v) for v in values],
            hovertemplate="%{text}<extra>%{fullData.name}</extra>",
        )
    fig.update_layout(hovermode="x unified", showlegend=split)
    fig.update_xaxes(hoverformat="%d %b %Y", type="date", nticks=7)
    fig.update_yaxes(tickformat=tick_format(metric), title=LABELS[metric],
                     rangemode="tozero")
    return _style(fig, height=360 if split else 275)


def spend_distribution(grouped: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Pie(
        labels=grouped.platform, values=grouped.spend, hole=0.66, sort=False,
        marker=dict(colors=grouped.platform.map(COLORS), line=dict(width=3, color="white")),
        textinfo="percent", textposition="inside", textfont_color="white",
        hovertemplate="%{label}<br>$%{value:,.2f} · %{percent}<extra></extra>",
    ))
    fig.add_annotation(x=0.5, y=0.5, text=f"<b>${grouped.spend.sum():,.2f}</b><br>Spend",
                       font_size=15, showarrow=False)
    return _style(fig, 300)


def ranking(frame: pd.DataFrame, metric: str, campaigns: bool = False) -> go.Figure:
    ordered = frame.dropna(subset=[metric]).sort_values(metric, ascending=False)
    if campaigns:
        ordered = ordered.head(5)
        labels = ordered.campaign.map(escape) + " · " + ordered.platform
        colors = [TEAL] + ["#68BBA3"] * (len(ordered) - 1)
        hover = ordered["name"].map(escape)
    else:
        labels = ordered.platform
        colors = labels.map(COLORS).tolist()
        hover = labels
    fig = go.Figure(go.Bar(
        x=ordered[metric], y=labels, orientation="h", marker_color=colors,
        customdata=hover, text=[display_value(metric, v) for v in ordered[metric]],
        textposition="outside", textfont_color="#143933", cliponaxis=False,
        hovertemplate="%{customdata}<br>" + LABELS[metric] + "  %{text}<extra></extra>",
    ))
    _style(fig, height=240 if campaigns else 275)
    fig.update_layout(bargap=0.4, margin_r=84, margin_l=12)
    fig.update_xaxes(visible=False, rangemode="tozero")
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    if ordered[metric].min() < 0:
        fig.update_xaxes(range=[ordered[metric].min() * 1.8, max(0, ordered[metric].max())])
    return fig


def money_bars(grouped: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for key, color in (("spend", BLUE), ("revenue", TEAL)):
        fig.add_bar(
            x=grouped.platform, y=grouped[key], marker_color=color, name=LABELS[key],
            hovertemplate="$%{y:,.2f}<extra>%{fullData.name}</extra>",
        )
    fig.update_layout(barmode="group", bargap=0.32, hovermode="x unified")
    fig.update_yaxes(tickformat="$,.0f")
    return _style(fig)


def funnels(grouped: pd.DataFrame) -> go.Figure:
    """One independently scaled funnel per platform with exact stage labels."""
    fig = make_subplots(rows=1, cols=len(grouped), shared_yaxes=True,
                        subplot_titles=grouped.platform.tolist(), horizontal_spacing=0.04)
    stages = ["Impressions", "Clicks", "Conversions"]
    for col, row in enumerate(grouped.itertuples(), start=1):
        counts = [row.impressions, row.clicks, row.conversions]
        fig.add_trace(go.Funnel(
            name=row.platform, y=stages, x=counts, textinfo="none",
            marker=dict(color=COLORS[row.platform]), opacity=0.42,
            connector=dict(fillcolor="#ECF2EF"),
            hovertemplate="%{y} · %{x:,}<extra>%{fullData.name}</extra>",
        ), row=1, col=col)
        for stage, value in zip(stages, counts):
            fig.add_annotation(
                x=0.5, xref="x domain", y=stage, text=f"<b>{value:,}</b>",
                font=dict(size=13, color="#0C332E"), showarrow=False, row=1, col=col,
            )
    _style(fig, height=245)
    fig.update_layout(showlegend=False, margin_t=38)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False, autorange="reversed", type="category")
    return fig


def heatmap(grouped: pd.DataFrame) -> go.Figure:
    values = grouped.set_index("platform")[list(PLATFORM_METRICS)]
    # A per-column scale keeps dollars and percentages comparable in color.
    span = values.max() - values.min()
    scores = (values - values.min()).div(span.replace(0, 1))
    scores.loc[:, span.eq(0)] = 0.5
    scores[["cpc", "cpa"]] = 1 - scores[["cpc", "cpa"]]
    scores = scores.where(values.notna())
    labels = [LABELS[k] for k in values]
    fig = go.Figure(go.Heatmap(
        z=scores.to_numpy(), x=labels, y=values.index, zmin=0, zmax=1,
        colorscale=["#EFF6F3", "#A5E4CF", "#00715E"],
        showscale=False, xgap=3, ygap=3, hoverongaps=False,
        text=[[display_value(k, row[k]) for k in values] for _, row in values.iterrows()],
        hovertemplate="%{y} · %{x}<br>%{text}<extra></extra>",
    ))
    for platform in values.index:
        for key in values:
            score = scores.at[platform, key]
            fig.add_annotation(
                x=LABELS[key], y=platform, text=display_value(key, values.at[platform, key]),
                showarrow=False, font_color="white" if score > 0.78 else "#143B35",
            )
    _style(fig, 64 + 50 * len(grouped))
    fig.update_xaxes(side="top")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig
