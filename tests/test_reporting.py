"""Functional tests for the evidence-labelled PDF report."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pypdf import PdfReader

from placementlens import ingestion, reporting


class ReportingTests(unittest.TestCase):
    def test_pdf_contains_selected_version_summary_and_multiple_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(reporting, "ROOT", Path(temporary)):
                path = reporting.report_pdf(
                    ingestion.demo_data(),
                    17,
                    "Test placement report",
                )
                reader = PdfReader(str(path))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                self.assertTrue(path.is_file())

            self.assertIn("Test placement report", text)
            self.assertIn("Dataset version 17", text)
            self.assertIn("CTC distribution", text)
            self.assertIn("Top recorded recruiters", text)
            self.assertIn("Data completeness", text)
            self.assertFalse(any(Path(temporary).rglob("*.tmp")))

    def test_report_builder_can_limit_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(reporting, "ROOT", Path(temporary)):
                path = reporting.report_pdf(
                    ingestion.demo_data(),
                    18,
                    sections=["Data completeness"],
                )
                text = "\n".join(
                    page.extract_text() or ""
                    for page in PdfReader(str(path)).pages
                )

        self.assertIn("Data completeness", text)
        self.assertNotIn("CTC distribution", text)
        self.assertNotIn("Top recorded recruiters", text)


if __name__ == "__main__":
    unittest.main()
