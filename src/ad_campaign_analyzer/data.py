"""Validate campaign observations before including them in a report."""

import csv
import io
import math
import re
from datetime import date

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

PLATFORMS = ("Facebook", "Instagram", "Pinterest", "X")
NUMBER = r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)"


class Campaign(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)

    campaign: str = Field(alias="Campaign_ID", min_length=1)
    name: str = Field("", alias="Campaign_Name")
    cta: str = Field("", alias="CTA")
    company: str = Field("", alias="Company")
    date_recorded: date = Field(alias="Date")
    platform: str = Field(alias="Channel_Used")
    audience: str = Field(alias="Target_Audience", min_length=1)
    goal: str = Field(alias="Campaign_Goal", min_length=1)
    clicks: int = Field(alias="Clicks", ge=0, le=2**53 - 1)
    impressions: int = Field(alias="Impressions", ge=0, le=2**53 - 1)
    spend: float = Field(alias="Acquisition_Cost", ge=0)
    conversion_rate: float = Field(alias="Conversion_Rate", ge=0, le=1)
    roi: float = Field(alias="ROI", ge=-1)

    @field_validator("platform")
    @classmethod
    def normalize_platform(cls, value: str) -> str:
        choices = {name.lower(): name for name in PLATFORMS}
        choices["twitter"] = "X"
        if value.lower() not in choices:
            raise ValueError("Expected Facebook, Instagram, Pinterest, X or Twitter")
        return choices[value.lower()]

    @field_validator("date_recorded", mode="before")
    @classmethod
    def parse_date(cls, value: str) -> date:
        parsed = date.fromisoformat(value)
        # Leave room for calendar buckets within Pandas' timestamp range.
        if not 1678 <= parsed.year <= 2261:
            raise ValueError("Date is outside the supported calendar range")
        return parsed

    @field_validator("clicks", "impressions", mode="before")
    @classmethod
    def parse_count(cls, value: str) -> int:
        if not re.fullmatch(NUMBER, value):
            raise ValueError("Expected a nonnegative whole count")
        return int(value.replace(",", ""))

    @field_validator("spend", mode="before")
    @classmethod
    def parse_spend(cls, value: str) -> float:
        value = value.removeprefix("$").strip()
        if not re.fullmatch(NUMBER + r"(?:\.[0-9]+)?", value):
            raise ValueError("Expected a nonnegative amount in USD")
        return float(value.replace(",", ""))

    @field_validator("conversion_rate", "roi", mode="before")
    @classmethod
    def parse_rate(cls, value: str) -> float:
        if value.endswith("%"):
            return float(value[:-1]) / 100
        return float(value)


def load_campaigns(contents: bytes, *, issues: list[str] | None = None) -> pd.DataFrame:
    """Strict by default. A caller collecting issues can preview the valid subset."""
    try:
        source = contents.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Save the CSV as UTF-8 and upload it again.") from exc

    reader = csv.DictReader(io.StringIO(source, newline=""), strict=True)
    rows = []
    seen = set()
    identities = {}
    try:
        headers = [field.strip() for field in reader.fieldnames or []]
        if not headers:
            raise ValueError("The CSV is empty. Include a header and campaign records.")
        if len(set(headers)) != len(headers):
            raise ValueError("Duplicate column names in CSV header.")
        reader.fieldnames = headers
        required = {f.alias for f in Campaign.model_fields.values() if f.is_required()}
        missing = sorted(required.difference(headers))
        if missing:
            raise ValueError("Missing columns: " + ", ".join(missing))
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("Wrong number of fields. Quote counts with commas.")
                values = {k: v.strip() for k, v in row.items()}
                for key in ("Campaign_Name", "CTA", "Company"):
                    if values.get(key, "").lower() in {"n/a", "null", "nan"}:
                        values[key] = ""
                item = Campaign.model_validate(values)
                if item.clicks > item.impressions:
                    raise ValueError("Clicks exceed impressions. Check the funnel counts.")
                if not math.isfinite(item.spend * (1 + item.roi) * 100):
                    raise ValueError("Revenue is outside the supported numeric range.")
                identity = (item.platform, item.audience, item.goal)
                key = (item.campaign, item.date_recorded)
                if key in seen:
                    raise ValueError("duplicate Campaign_ID and Date")
                if identities.get(item.campaign, identity) != identity:
                    raise ValueError("duplicate Campaign_ID with a different platform, audience or goal")
            except (ValidationError, ValueError) as exc:
                if isinstance(exc, ValidationError):
                    error = exc.errors()[0]
                    reason = f"{error['loc'][0]} — {error['msg']}"
                else:
                    reason = str(exc)
                message = f"Row {reader.line_num}, {reason}"
                if issues is None:
                    raise ValueError(message) from exc
                issues.append(message)
                continue
            seen.add(key)
            identities[item.campaign] = identity
            rows.append(item.model_dump())
    except csv.Error as exc:
        raise ValueError(f"Invalid CSV near row {reader.line_num}: {exc}") from exc

    if not rows:
        if issues:
            raise ValueError(f"No valid records. {issues[0]}")
        raise ValueError("The CSV contains no campaigns.")
    frame = pd.DataFrame(rows).rename(columns={"date_recorded": "date"})
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.sort_values("date", kind="stable").reset_index(drop=True)
    return frame
