"""Regression tests for import normalization and data-quality validation."""
from __future__ import annotations

from io import BytesIO
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from placementlens import ingestion


class IngestionTests(unittest.TestCase):
    def test_csv_and_xlsx_uploads_are_read(self) -> None:
        class Upload(BytesIO):
            def __init__(self, content: bytes, name: str) -> None:
                super().__init__(content)
                self.name = name

        source = pd.DataFrame({"Student ID": ["S-1"], "Status": ["Placed"]})
        csv_upload = Upload(b"Student ID,Status\nS-1,Placed\n", "records.csv")
        xlsx_buffer = BytesIO()
        source.to_excel(xlsx_buffer, index=False)
        xlsx_upload = Upload(xlsx_buffer.getvalue(), "records.xlsx")

        self.assertEqual(ingestion.read_file(csv_upload).iloc[0]["Status"], "Placed")
        self.assertEqual(ingestion.read_file(xlsx_upload).iloc[0]["Status"], "Placed")

    def test_unplaced_and_unknown_values_are_not_converted_to_placed_or_false(self) -> None:
        raw = pd.DataFrame({
            "Student ID": ["S-1", "S-2", "S-3", "S-4"],
            "Institution": ["North College"] * 4,
            "Year": [2024] * 4,
            "Status": ["Unplaced", "Not Placed", "Placed", "In Review"],
            "Eligible": ["No", "Yes", "unknown", "Yes"],
            "Salary": ["₹ 12.5 LPA", "not disclosed", 18, None],
        })

        mapping = ingestion.suggest_mapping(raw.columns)
        clean = ingestion.normalise(raw, mapping)
        issues = ingestion.validate(clean)

        self.assertEqual(clean.status.tolist()[:3], ["Unplaced", "Unplaced", "Placed"])
        self.assertTrue(pd.isna(clean.status.iloc[3]))
        self.assertEqual(clean.eligible.tolist()[:2], [False, True])
        self.assertTrue(pd.isna(clean.eligible.iloc[2]))
        self.assertEqual(clean.salary_lpa.iloc[0], 12.5)
        self.assertTrue(pd.isna(clean.salary_lpa.iloc[1]))
        self.assertTrue(any("Unrecognised boolean" in issue["message"] for issue in issues))
        self.assertTrue(any("Unrecognised placement status" in issue["message"] for issue in issues))

    def test_mapping_suggestions_avoid_substring_false_positives(self) -> None:
        mapping = ingestion.suggest_mapping(["candidate", "Student ID", "College Name"])

        self.assertNotIn("candidate", mapping)
        self.assertEqual(mapping["Student ID"], "student_id")
        self.assertEqual(mapping["College Name"], "institution")

    def test_duplicate_mapping_is_rejected(self) -> None:
        raw = pd.DataFrame({"College": ["A"], "Institution": ["B"]})

        with self.assertRaisesRegex(ValueError, "only one source column"):
            ingestion.normalise(raw, {
                "College": "institution",
                "Institution": "institution",
            })

    def test_missing_ids_do_not_create_duplicate_warnings(self) -> None:
        records = pd.DataFrame({
            "student_id": [pd.NA, pd.NA, "S-1", "S-1"],
            "year": [2024, 2024, 2024, 2024],
            "institution": ["A"] * 4,
            "status": ["Placed"] * 4,
        })

        issues = ingestion.validate(records)

        duplicate_warnings = [
            issue for issue in issues
            if issue["field"] == "student_id"
            and "records share" in issue["message"]
        ]

        missing_id_warnings = [
            issue for issue in issues
            if issue["field"] == "student_id"
            and "no student_id" in issue["message"].lower()
        ]

        self.assertEqual(len(duplicate_warnings), 1)
        self.assertIn("2 records share", duplicate_warnings[0]["message"])
        self.assertEqual(len(missing_id_warnings), 1)


if __name__ == "__main__":
    unittest.main()
