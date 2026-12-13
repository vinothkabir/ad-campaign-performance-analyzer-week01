import unittest
from datetime import date
from pathlib import Path

import pandas as pd

from ad_campaign_analyzer.analysis import (
    derive_campaigns, filter_campaigns, search_campaigns, summarize, time_series,
)
from ad_campaign_analyzer.data import load_campaigns


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = Path(__file__).parent / "fixtures/campaigns.csv"
        cls.frame = derive_campaigns(load_campaigns(fixture.read_bytes()))

    def test_campaign_spend_and_net_return(self):
        first = self.frame.iloc[0]
        self.assertEqual(first.revenue, 1764)
        self.assertEqual(first.conversions, 504)
        self.assertAlmostEqual(first.cpc, 0.1)
        self.assertAlmostEqual(first.cpa, 420 / 504)
        self.assertAlmostEqual(first.roi, 3.2)

    def test_round_half_to_even_per_campaign(self):
        raw = self.frame.iloc[:2].assign(clicks=[105, 107], conversion_rate=0.5)
        self.assertEqual(derive_campaigns(raw).conversions.tolist(), [52, 54])

    def test_ratios_use_totals(self):
        total = summarize(self.frame).iloc[0]
        self.assertAlmostEqual(total.ctr, 4500 / 90000)
        self.assertAlmostEqual(total.roi, (3314 - 1520) / 1520)
        self.assertAlmostEqual(total.conversion_rate, 579 / 4500)
        self.assertAlmostEqual(total.cpa, 1520 / 579)
        self.assertAlmostEqual(total.cpc, 1520 / 4500)

    def test_ctr_with_zero_impressions_and_other_undefined_ratios(self):
        group = summarize(self.frame.iloc[[2]]).iloc[0]
        for key in ("ctr", "cpa", "cpc", "roi", "conversion_rate"):
            self.assertTrue(pd.isna(group[key]))

    def test_intersect_filters_and_include_both_endpoints(self):
        result = filter_campaigns(
            self.frame, date(2024, 1, 5), date(2024, 1, 8),
            ["X", "Facebook"], ["18-25", "26-35"], ["Sales"],
        )
        self.assertEqual(result.campaign.tolist(), ["A1", "A2"])
        self.assertTrue(filter_campaigns(
            self.frame, date(2024, 1, 5), date(2024, 1, 8), [], [], ["Leads"]
        ).empty)

    def test_bucket_and_platform_aggregation(self):
        self.assertEqual(time_series(self.frame, "Monthly").spend.tolist(), [1420, 100])
        self.assertEqual(time_series(self.frame, "Weekly").period.iloc[0].day, 1)
        self.assertEqual(len(time_series(self.frame, "Daily", True)), 4)
        self.assertEqual(len(summarize(self.frame, ("platform",))), 4)

    def test_search_is_literal_and_sorted_by_roi(self):
        self.assertEqual(search_campaigns(self.frame, "ALPHA").campaign.tolist(), ["A1", "A4"])
        self.assertTrue(search_campaigns(self.frame, ".*").empty)
