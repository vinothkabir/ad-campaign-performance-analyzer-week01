"""Pragzee Fit marketing dashboard. Run with streamlit run app.py."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from ad_campaign_analyzer.analysis import derive_campaigns, filter_campaigns
from ad_campaign_analyzer.data import PLATFORMS, load_campaigns
from ad_campaign_analyzer.views import HELP, LABELS, comparison, details, overview, trends

ROOT = Path(__file__).parent
SOURCE_NAME = "Ad Campaign Performance Dataset - Campaign Data.csv"
FILTER_KEYS = ("dates", "platforms", "audiences", "goals", "search", "page")

st.set_page_config(page_title="Pragzee Fit | Campaign performance", page_icon="🏋️", layout="wide")


def banner() -> None:
    photo = b64encode((ROOT / "assets/pragzee-fit.jpg").read_bytes()).decode("ascii")
    css = (ROOT / "assets/theme.css").read_text().replace("PHOTO_DATA", photo)
    st.html(f"<style>{css}</style>")
    st.html("""
        <div class="pf-hero">
          <div class="pf-brand">
            <svg aria-hidden="true" width="32" height="32" viewBox="0 0 32 32">
              <rect width="32" height="32" rx="10" fill="#006d57"/>
              <path d="M4 17h6l4-9 4 16 4-9h6" fill="none" stroke="#c8ffb1"
                    stroke-linecap="round" stroke-linejoin="round" stroke-width="2.8"/>
            </svg>
            <span>pragzee <em>fit</em></span>
          </div>
          <h1>Campaign performance</h1>
        </div>
    """)


def reset_filters() -> None:
    for key in FILTER_KEYS:
        st.session_state.pop(key, None)


def get_data() -> pd.DataFrame:
    path = ROOT / "data" / "raw" / SOURCE_NAME
    if not path.is_file():
        path = ROOT / SOURCE_NAME
    with st.sidebar.expander("Campaign data", expanded=not path.is_file()):
        uploaded = st.file_uploader("Upload CSV", type="csv")
        if uploaded is None and path.is_file():
            st.caption(f"Local file · {path.name}")
        st.caption("Acquisition cost is spend. ROI of 3.2 means 320% net return.")
    if uploaded is None and not path.is_file():
        st.info("Upload a campaign CSV in the sidebar to begin.")
        st.stop()
    try:
        contents = uploaded.getvalue() if uploaded is not None else path.read_bytes()
        file_id = sha256(contents).hexdigest()
        if st.session_state.get("source_hash") != file_id:
            issues = []
            raw = load_campaigns(contents, issues=issues)
            st.session_state.observations = derive_campaigns(raw)
            st.session_state.issues = issues
            st.session_state.source_hash = file_id
            reset_filters()
    except (ValueError, OSError, OverflowError) as exc:
        st.error(f"Could not load campaigns. {exc}")
        st.caption("Correct the CSV and upload it again, or remove the upload.")
        st.stop()
    frame = st.session_state.observations
    issues = st.session_state.issues
    if issues:
        st.warning(f"{len(issues)} invalid records found. {len(frame)} valid records remain.")
        with st.expander("Review excluded records"):
            st.text("\n".join(issues))
        if not st.checkbox("Use only valid records", key="partial_" + file_id):
            st.stop()
    return frame


def select_rows(frame: pd.DataFrame) -> pd.DataFrame:
    first, last = frame.date.min().date(), frame.date.max().date()
    with st.sidebar:
        st.subheader("Filters")
        dates = st.date_input(
            "Date range", value=(first, last), min_value=first, max_value=last,
            key="dates", format="YYYY-MM-DD",
        )
        platforms = st.multiselect(
            "Platform", [p for p in PLATFORMS if p in frame.platform.values],
            placeholder="All platforms", key="platforms",
        )
        audiences = st.multiselect(
            "Audience", sorted(frame.audience.unique()),
            placeholder="All audiences", key="audiences",
        )
        goals = st.multiselect(
            "Campaign goal", sorted(frame.goal.unique()),
            placeholder="All goals", key="goals",
        )
        st.button("Reset filters", icon=":material/restart_alt:", on_click=reset_filters,
                  width="stretch")
    if len(dates) != 2:
        st.info("Select both dates to finish setting the range.")
        st.stop()
    return filter_campaigns(frame, *dates, platforms, audiences, goals)


banner()
data = get_data()
selected = select_rows(data)
if selected.empty:
    st.info("No campaigns match these filters. Broaden the selection or reset filters.")
    st.stop()
st.caption(
    f"{selected.campaign.nunique()} of {data.campaign.nunique()} campaigns  ·  "
    f"{selected.date.min():%b %d, %Y} – {selected.date.max():%b %d, %Y}  ·  "
    "USD  ·  Conversions and revenue are estimated"
)
views = st.tabs(["Overview", "Platform Comparison", "Campaign Details", "Time Series"])
for tab, render in zip(views, (overview, comparison, details, trends)):
    with tab:
        render(selected)

with st.expander("How to read these metrics"):
    st.write(
        "Acquisition cost is campaign spend. A net ROI of 3.2 means a 320% return, "
        "so USD 420 in spend implies USD 1,764 in revenue. Conversions are rounded to "
        "the nearest whole number per dated record, with ties rounded to even. "
        "All ratios use filtered totals. A dash means the value is unavailable."
    )
    for key in ("ctr", "cpc", "cpa", "conversion_rate", "roi"):
        st.write(f"**{LABELS[key]}** — {HELP[key]}")
