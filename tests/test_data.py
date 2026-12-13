import unittest
from pathlib import Path

from ad_campaign_analyzer.data import load_campaigns

CSV = (Path(__file__).parent / "fixtures/campaigns.csv").read_bytes()


class ImportTests(unittest.TestCase):
    def test_parse_formatted_values_and_normalize_platform(self):
        rows = load_campaigns(CSV)
        self.assertEqual(rows.platform.tolist(), ["Facebook", "X", "Pinterest", "Instagram"])
        self.assertEqual(rows.iloc[0].clicks, 4200)
        self.assertEqual(rows.iloc[0].conversion_rate, 0.12)
        self.assertEqual(rows.iloc[1].spend, 1000)
        self.assertEqual(rows.iloc[1].roi, 0.5)

    def test_missing_field(self):
        with self.assertRaisesRegex(ValueError, "Missing columns: Clicks"):
            load_campaigns(CSV.replace(b"Clicks", b"Missing"))

    def test_blank_field(self):
        with self.assertRaisesRegex(ValueError, "Row 2, Campaign_ID"):
            load_campaigns(CSV.replace(b"A1,", b","))

    def test_duplicate_campaign_id(self):
        with self.assertRaisesRegex(ValueError, "duplicate Campaign_ID"):
            load_campaigns(CSV.replace(b"A2,", b"A1,"))

    def test_invalid_fields_report_row(self):
        for original, invalid in [
            (b"12.00%", b"101%"), (b"$420.00", b"-1"),
            (b"2024-01-05", b"2024-01-99"), (b"Facebook", b"Unknown"),
            (b"3.2", b"NaN"),
        ]:
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Row 2"):
                load_campaigns(CSV.replace(original, invalid))

    def test_header_only(self):
        with self.assertRaisesRegex(ValueError, "no campaigns"):
            load_campaigns(CSV.splitlines()[0])

    def test_duplicate_campaign_date_and_inconsistent_funnel(self):
        with self.assertRaisesRegex(ValueError, "duplicate Campaign_ID and Date"):
            load_campaigns(CSV + CSV.splitlines()[1] + b"\n")
        with self.assertRaisesRegex(ValueError, "Clicks exceed"):
            load_campaigns(CSV.replace(b"85,000", b"400"))

    def test_invalid_counts_and_missing_rates_are_excluded_only_when_requested(self):
        bad = CSV.replace(b"4,200", b"4,2").replace(b"50%", b"")
        issues = []
        valid = load_campaigns(bad, issues=issues)
        self.assertEqual(len(issues), 2)
        self.assertEqual(valid.campaign.tolist(), ["A3", "A4"])

    def test_no_valid_records(self):
        with self.assertRaisesRegex(ValueError, "No valid records"):
            load_campaigns(CSV.replace(b"2024-", b"bad-"), issues=[])
