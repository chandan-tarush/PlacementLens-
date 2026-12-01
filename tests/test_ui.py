"""Regression tests for readable, ranked dashboard charts."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from placementlens.ui import COLORS, bar


class RankedBarTests(unittest.TestCase):
    def test_sorts_categories_and_uses_distinct_palette_colors(self) -> None:
        data = pd.DataFrame({
            "company": ["Smaller", "Largest", "Middle"],
            "records": [3, 12, 7],
        })

        figure = bar(data, "company", "records", "Placement records")

        trace = figure.to_dict()["data"][0]
        self.assertEqual(list(trace["y"]), ["Largest", "Middle", "Smaller"])
        self.assertEqual(list(trace["marker"]["color"]), [
            COLORS[0],
            COLORS[1],
            COLORS[2],
        ])
        category_order = figure.to_dict()["layout"]["yaxis"]["categoryarray"]
        self.assertEqual(list(category_order), ["Smaller", "Middle", "Largest"])
        self.assertFalse(figure.layout.showlegend)

    def test_formats_fractional_metrics_with_the_requested_unit(self) -> None:
        data = pd.DataFrame({"branch": ["A", "B"], "rate": [91.5, 82.0]})

        figure = bar(data, "branch", "rate", "Placement rate", value_suffix="%")

        trace = figure.to_dict()["data"][0]
        self.assertEqual(trace["texttemplate"], "%{x:,.1f}%")


if __name__ == "__main__":
    unittest.main()
