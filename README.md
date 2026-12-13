# Pragzee Fit campaign performance

Compare Facebook, Instagram, Pinterest and X campaigns in a local Streamlit dashboard. Use the sidebar to narrow the analysis by date, platform, audience and campaign goal. The initial date range covers every campaign. An empty multiselect includes every value.

## High-level architecture

[![Campaign analyzer architecture](docs/architecture.png)](docs/architecture.svg)

[Open the editable SVG](docs/architecture.svg) · [Open the PNG](docs/architecture.png)

One Python process handles the dashboard. The session keeps the validated campaign data in memory. Changing a filter recalculates the metrics for all views. Uploading a different CSV resets the filters.

| Component | Responsibility |
| --- | --- |
| `app.py` | Streamlit entry point, upload, session state, filters and brand banner |
| `src/ad_campaign_analyzer/data.py` | Python CSV reader and Pydantic validation |
| `src/ad_campaign_analyzer/analysis.py` | Pandas and NumPy calculations, filtering, aggregation and search |
| `src/ad_campaign_analyzer/views.py` | Streamlit views, pagination, campaign selection and export controls |
| `src/ad_campaign_analyzer/charts.py` | Plotly charts and currency, count and percentage formatting |

The [local fitness photo](assets/pragzee-fit.jpg) and [theme](assets/theme.css) are bundled with the app. See the [image prompt](assets/README.md) for its provenance.

## Run locally

Run the following from the project directory. The existing environment is ready to use.

```bash
.venv/bin/python -m streamlit run app.py
```

Open [the dashboard](http://127.0.0.1:8501). To set up a fresh environment, use Python 3.11 or newer. The project was tested with Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m streamlit run app.py
```

## Explore the data

- **Overview** displays seven KPIs. Pick a daily, weekly or monthly interval for the dual-axis spend and revenue chart and the conversions chart. The donut shows spend share. Rank the top five campaigns by ROI, revenue or conversions.
- **Platform Comparison** shows eight metrics, ROI rankings, grouped spend and revenue bars and a funnel from impressions to clicks to estimated conversions for each platform. Each heatmap column has its own scale. Darker color means higher values for volume and rates, and lower values for CPC and CPA. Ties share a color.
- **Campaign Details** lets you search by name, ID, company, platform, audience or goal. The sort controls apply across all pages. Selecting a column header sorts the current page. **Export filtered CSV** downloads all matching campaigns in the selected global order. Select a row to see its KPIs, revenue versus spend and recorded history. The global filters also apply to the drill-down.
- **Time Series** plots any metric by day, week or month. Split by platform to compare trends. Weeks start on Monday. Each record contributes to its own date. Lines connect observed periods, and gaps do not imply zero activity.

## Try a campaign with history

The supplied export contains one observation per campaign. The dashboard displays the recorded snapshot for each one. To test trends, upload [this synthetic fitness example](tests/fixtures/fitness_history.csv) and select **Studio Trial**. Its two dates combine to $400 spend, $1,100 revenue, 140 estimated conversions and 175% ROI. Remove the upload to return to your data.

## CSV input

The app looks for `Ad Campaign Performance Dataset - Campaign Data.csv` in `data/raw/` and then in the project root, where the supplied export remains. Alternatively, open **Campaign data** in the sidebar and upload a UTF-8 CSV. An upload takes precedence over the local file. A [small example](tests/fixtures/campaigns.csv) is included.

| Required fields | Expected values |
| --- | --- |
| `Campaign_ID`, `Date` | One row per campaign ID and date, such as 2024-01-05 |
| `Channel_Used` | Facebook, Instagram, Pinterest, X or Twitter. Twitter maps to X. |
| `Target_Audience`, `Campaign_Goal` | Nonempty labels |
| `Clicks`, `Impressions` | Nonnegative counts. Quote thousands separators as in `"4,200"`. |
| `Acquisition_Cost` | Campaign spend in USD, such as `$420.00` |
| `Conversion_Rate` | Fraction or percentage, such as `0.12` or `12%` |
| `ROI` | Net return as a fraction or percentage, such as `3.2` or `320%` |

Optional fields include `Campaign_Name`, `CTA` (call to action) and `Company`. The summary uses the latest nonempty value in the selected date range. If names are unavailable the dashboard combines the goal and ID. Missing CTAs display a dash and export as blank cells.

## Data quality

Use non-overlapping, per-date totals for campaigns with multiple dates. Cumulative snapshots would overstate the results. The platform, audience and goal must stay consistent within each campaign ID.

The importer checks required fields, valid dates, numeric ranges, duplicate campaign/date pairs, and clicks exceeding impressions. Missing headers, empty files and unreadable CSV files block analysis. For mixed-quality data, review the row numbers and reasons before choosing **Use only valid records**. The dashboard leaves the original CSV untouched.

## Metric definitions

The source omits conversion counts and revenue. The dashboard estimates each dated record's conversions as clicks × conversion rate, rounded to the nearest whole number with ties rounded to even. Revenue equals spend × (1 + net ROI), rounded to cents. For example, 4,200 clicks at 12% yield 504 estimated conversions. At $420 spend and 320% ROI, estimated revenue is $1,764.

All ratios use the corresponding sums for the selected campaigns, channel or time period. A zero denominator leaves a metric undefined and excludes it from that ranking.

| Metric | Calculation | Unit |
| --- | --- | --- |
| CTR | Clicks ÷ impressions | Percent |
| CPC | Spend ÷ clicks | USD per click |
| CPA | Spend ÷ estimated conversions | USD per acquisition |
| Conversion rate | Estimated conversions ÷ clicks | Percent |
| ROI | (Estimated revenue − spend) ÷ spend | Percent |

## Test and build

After activating the environment, run the unit and Streamlit interaction tests and optionally build a wheel for the analytics package. Run the dashboard itself from the project directory so Streamlit can find the entry point and theme.

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
python -m pip wheel --no-deps . --wheel-dir dist
```
