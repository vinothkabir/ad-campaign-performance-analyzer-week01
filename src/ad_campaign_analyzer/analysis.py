"""All views share these calculations. Rates are fractions until display."""

from datetime import date

import numpy as np
import pandas as pd

TOTALS = ["spend", "clicks", "conversions", "revenue", "impressions"]
PERIODS = {"Daily": "D", "Weekly": "W-SUN", "Monthly": "M"}


def _ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator.div(denominator.where(denominator.ne(0)))


def _metrics(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.assign(
        ctr=_ratio(frame.clicks, frame.impressions),
        cpc=_ratio(frame.spend, frame.clicks),
        cpa=_ratio(frame.spend, frame.conversions),
        conversion_rate=_ratio(frame.conversions, frame.clicks),
        roi=_ratio(frame.revenue - frame.spend, frame.spend),
    )


def derive_campaigns(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw.assign(
        conversions=np.rint(raw.clicks * raw.conversion_rate).astype("int64"),
        revenue=(raw.spend * (1 + raw.roi)).round(2),
    )
    return _metrics(frame)


def filter_campaigns(
    frame: pd.DataFrame,
    start: date,
    end: date,
    platforms: list[str],
    audiences: list[str],
    goals: list[str],
) -> pd.DataFrame:
    mask = frame.date.between(pd.Timestamp(start), pd.Timestamp(end))
    for column, values in (
        ("platform", platforms), ("audience", audiences), ("goal", goals)
    ):
        if values:
            mask &= frame[column].isin(values)
    return frame.loc[mask]


def summarize(frame: pd.DataFrame, groups: tuple[str, ...] = ()) -> pd.DataFrame:
    if groups:
        totals = frame.groupby(list(groups), as_index=False)[TOTALS].sum()
    else:
        totals = frame[TOTALS].sum().to_frame().T
    return _metrics(totals)


def time_series(
    frame: pd.DataFrame, period: str, by_platform: bool = False
) -> pd.DataFrame:
    buckets = frame.date.dt.to_period(PERIODS[period]).dt.start_time
    groups = ("period", "platform") if by_platform else ("period",)
    return summarize(frame.assign(period=buckets), groups)


def search_campaigns(frame: pd.DataFrame, query: str) -> pd.DataFrame:
    columns = ["campaign", "name", "company", "platform", "audience", "goal"]
    matches = frame[columns].apply(
        lambda col: col.str.contains(query.strip(), case=False, regex=False)
    )
    return frame[matches.any(axis=1)].sort_values(
        ["roi", "campaign"], ascending=[False, True]
    )


def campaign_totals(frame: pd.DataFrame) -> pd.DataFrame:
    """Combine dated observations, keeping the latest available descriptive values."""
    dimensions = ["name", "company", "cta", "goal", "audience", "platform"]
    labels = (
        frame.sort_values("date")[["campaign", *dimensions]]
        .replace("", pd.NA)
        .groupby("campaign")[dimensions].last().fillna("")
    )
    missing = labels.name.eq("")
    labels.loc[missing, "name"] = labels.loc[missing, "goal"] + " · " + labels.index[missing]
    return summarize(frame, ("campaign",)).join(labels, on="campaign")


def export_campaigns(results: pd.DataFrame, columns: dict[str, str]) -> bytes:
    """Export all filtered rows in display order with explicit units."""
    out = results[list(columns)].copy()
    for key in out.select_dtypes(include=["object", "string"]):
        unsafe = out[key].str.lstrip().str.startswith(("=", "+", "-", "@"), na=False)
        out.loc[unsafe, key] = "'" + out.loc[unsafe, key]
    out["roi"] = out["roi"].map(lambda v: f"{v:.2%}" if pd.notna(v) else "")
    return out.rename(columns=columns).to_csv(
        index=False, float_format="%.2f"
    ).encode("utf-8-sig")
