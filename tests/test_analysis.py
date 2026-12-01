"""Focused tests for evidence-aware grouped placement summaries."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from placementlens.analysis import grouped


class GroupedAnalysisTests(unittest.TestCase):
    def test_counts_all_placed_rows_but_summarises_ctc_only(self) -> None:
        records = pd.DataFrame(
            [
                {"company": "A", "status": "Placed", "salary_type": "CTC", "salary_lpa": 10, "offers": 1},
                {"company": "A", "status": "Placed", "salary_type": "Stipend", "salary_lpa": 99, "offers": 2},
                {"company": "A", "status": "Placed", "salary_type": "CTC", "salary_lpa": None, "offers": None},
                {"company": "A", "status": "Unplaced", "salary_type": "CTC", "salary_lpa": 100, "offers": 7},
                {"company": "B", "status": "Placed", "salary_type": "CTC", "salary_lpa": 20, "offers": None},
            ]
        )

        result = grouped(records, "company").set_index("company")

        self.assertEqual(result.loc["A", "records"], 3)
        self.assertEqual(result.loc["A", "offers"], 3)
        self.assertEqual(result.loc["A", "median"], 10)
        self.assertEqual(result.loc["A", "average"], 10)
        self.assertEqual(result.loc["B", "records"], 1)
        self.assertTrue(pd.isna(result.loc["B", "offers"]))
        self.assertEqual(result.loc["B", "median"], 20)


if __name__ == "__main__":
    unittest.main()
