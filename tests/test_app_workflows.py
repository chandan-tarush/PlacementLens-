"""Streamlit integration checks for upload, analysis, correction, and export."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from placementlens import analysis, database, reporting

APP_FILE = Path(__file__).resolve().parents[1] / "app.py"
PAGES = [
    "Home", "Import Centre", "Dataset Studio", "Placement Overview",
    "Salary Reality Check", "Placement Coverage", "Recruiter Intelligence",
    "Company Insights", "Role Explorer", "Location Insights",
    "Skill & Course Recommendations", "Institution Comparator",
    "Trends & Stability", "Evidence & Data Quality",
    "Report Builder & History", "Settings & Methodology",
]
PAGE_GROUP = {
    "Home": "Overview",
    "Placement Overview": "Overview",
    "Salary Reality Check": "Overview",
    "Placement Coverage": "Overview",
    "Trends & Stability": "Overview",
    "Recruiter Intelligence": "Explore",
    "Company Insights": "Explore",
    "Role Explorer": "Explore",
    "Location Insights": "Explore",
    "Skill & Course Recommendations": "Explore",
    "Institution Comparator": "Explore",
    "Import Centre": "Data",
    "Dataset Studio": "Data",
    "Evidence & Data Quality": "Data",
    "Report Builder & History": "Reports & settings",
    "Settings & Methodology": "Reports & settings",
}


class AppWorkflowTests(unittest.TestCase):
    def test_csv_import_all_pages_correction_report_and_preferences(self) -> None:
        csv = (
            b"Student ID,College Name,Year,Status,Eligible,CTC LPA,Salary Type,"
            b"Company,Role,Branch,Programme,Offers,City,Country,Skills,Source\n"
            b"S1,Example College,2024,Not Placed,Yes,,CTC,,,,BTech,,,India,Python,Report A\n"
            b"S2,Example College,2024,Placed,Yes,12.5,CTC,Acme,Analyst,CS,BTech,1,"
            b"Bengaluru,India,Python,Report A\n"
            b"S3,Example College,2024,Placed,No,18,CTC,Beta,Engineer,IT,BTech,1,"
            b"Chennai,India,SQL,Report B\n"
            b"S2,Example College,2024,Placed,Yes,12.5,CTC,Acme,Analyst,CS,BTech,1,"
            b"Bengaluru,India,Python,Report A\n"
        )

        with tempfile.TemporaryDirectory(prefix="placementlens-app-test-") as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "DB_PATH", root / "placementlens.db"),
                patch.object(database, "ROOT", root),
                patch.object(reporting, "ROOT", root),
            ):
                app = AppTest.from_file(str(APP_FILE)).run(timeout=30)
                import_button = next(
                    button for button in app.button if button.label == "Import data"
                )
                import_button.click().run(timeout=30)
                page_select = next(
                    selectbox for selectbox in app.sidebar.selectbox
                    if selectbox.label == "Page"
                )
                self.assertEqual(page_select.value, "Import Centre")
                app.file_uploader[0].set_value(
                    ("placement.csv", csv, "text/csv")
                ).run(timeout=30)
                self._assert_no_app_errors(app, "file preview")

                next(
                    button
                    for button in app.button
                    if button.label == "Normalise, validate and save version"
                ).click().run(timeout=30)
                self._assert_no_app_errors(app, "CSV import")

                versions = database.versions()
                self.assertEqual(len(versions), 1)
                version_id = int(versions.iloc[0].id)
                records = database.load_dataset(version_id)
                self.assertEqual(
                    records.status.tolist(),
                    ["Unplaced", "Placed", "Placed", "Placed"],
                )
                self.assertEqual(analysis.metrics(records)["placement_rate"], 50.0)
                imported_files = list((root / "data" / "imports").iterdir())
                self.assertEqual(len(imported_files), 1)

                for page in PAGES:
                    self._navigate(app, page)
                    self._assert_no_app_errors(app, page)

                self._navigate(app, "Dataset Studio")
                next(
                    button for button in app.button
                    if button.label == "Preview correction"
                ).click().run(timeout=30)
                self._assert_no_app_errors(app, "correction preview")
                next(
                    button for button in app.button
                    if button.label == "Save corrected version"
                ).click().run(timeout=30)
                self._assert_no_app_errors(app, "correction save")
                self.assertEqual(len(database.versions()), 2)
                self.assertEqual(len(database.load_dataset(version_id)), 4)

                self._navigate(app, "Report Builder & History")
                next(
                    button for button in app.button
                    if button.label == "Generate PDF report"
                ).click().run(timeout=30)
                self._assert_no_app_errors(app, "report generation")
                reports = database.report_history()
                self.assertEqual(len(reports), 1)
                self.assertTrue(Path(reports.iloc[0].path).is_file())

                self._navigate(app, "Settings & Methodology")
                app.selectbox[0].set_value("Placement Overview").run(timeout=30)
                next(
                    button for button in app.button
                    if button.label == "Save workspace preferences"
                ).click().run(timeout=30)
                self.assertEqual(
                    database.preferences()["default_view"],
                    "Placement Overview",
                )

    def _navigate(self, app: AppTest, page: str) -> None:
        group = PAGE_GROUP[page]
        section = app.sidebar.radio[0]
        if section.value != group:
            section.set_value(group).run(timeout=30)
        page_select = next(
            selectbox for selectbox in app.sidebar.selectbox
            if selectbox.label == "Page"
        )
        page_select.set_value(page).run(timeout=30)

    def _assert_no_app_errors(self, app: AppTest, step: str) -> None:
        errors = list(app.exception)
        self.assertFalse(
            errors,
            f"{step}: " + "; ".join(error.message for error in errors),
        )


if __name__ == "__main__":
    unittest.main()
