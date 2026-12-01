"""Persistence regressions for canonical nulls, metrics, and import artifacts."""
from __future__ import annotations

import sys
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from placementlens import analysis, database, services


class PersistenceTests(unittest.TestCase):
    def test_import_versions_have_distinct_timezone_aware_timestamps(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "ROOT", root),
                patch.object(database, "DB_PATH", root / "placementlens.db"),
            ):
                database.initialise()
                for name in ("first.csv", "second.csv"):
                    database.save_dataset(
                        pd.DataFrame({"status": ["Placed"]}),
                        name,
                        {},
                        [],
                    )

                with database.connect() as conn:
                    rows = conn.execute(
                        """SELECT s.imported_at, v.created_at
                           FROM dataset_versions v
                           JOIN source_files s ON s.id = v.source_id
                           ORDER BY v.id"""
                    ).fetchall()

            timestamps = [row["created_at"] for row in rows]
            self.assertEqual(len(timestamps), 2)
            self.assertEqual(len(set(timestamps)), 2)
            for row in rows:
                self.assertEqual(row["imported_at"], row["created_at"])
                self.assertIsNotNone(datetime.fromisoformat(row["created_at"]).utcoffset())
                self.assertRegex(row["created_at"], r"\.\d{6}[+-]\d{2}:\d{2}$")

    def test_import_round_trip_keeps_nulls_booleans_and_metrics(self) -> None:
        raw = pd.DataFrame({
            "Student ID": ["S-1", "S-2", "S-3"],
            "College Name": ["North College"] * 3,
            "Year": [2024] * 3,
            "Status": ["Unplaced", "Placed", "Placed"],
            "Eligible": ["Yes", "Yes", "No"],
            "Company": [None, "Acme", "Beta"],
            "Salary": [None, "₹ 12.5 LPA", "not shared"],
        })

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "ROOT", root),
                patch.object(database, "DB_PATH", root / "placementlens.db"),
            ):
                database.initialise()
                version_id = services.import_dataset(
                    raw,
                    "../unsafe.csv",
                    {
                        "Student ID": "student_id",
                        "College Name": "institution",
                        "Year": "year",
                        "Status": "status",
                        "Eligible": "eligible",
                        "Company": "company",
                        "Salary": "salary_lpa",
                    },
                    file_bytes=b"test source",
                )
                restored = database.load_dataset(version_id)
                summary = analysis.metrics(restored)
                source_path = root / "data" / "imports"

            self.assertEqual(restored.status.tolist(), ["Unplaced", "Placed", "Placed"])
            self.assertEqual(restored.eligible.tolist(), [True, True, False])
            self.assertTrue(pd.isna(restored.salary_lpa.iloc[0]))
            self.assertTrue(pd.isna(restored.salary_lpa.iloc[2]))
            self.assertEqual(summary["eligible"], 2)
            self.assertEqual(summary["placed"], 2)
            self.assertEqual(summary["placement_rate"], 50.0)
            self.assertEqual(len(list(source_path.iterdir())), 1)
            self.assertFalse(any(
                isinstance(value, str) and value == "<NA>"
                for value in restored.to_numpy().ravel()
            ))

    def test_known_zero_eligible_students_are_not_reported_as_missing(self) -> None:
        records = pd.DataFrame({
            "student_id": ["S-1", "S-2"],
            "status": ["Unplaced", "Placed"],
            "eligible": [False, False],
            "company": [None, "Acme"],
        })

        result = analysis.metrics(records)

        self.assertEqual(result["eligible"], 0)
        self.assertIsNone(result["placement_rate"])

    def test_workspace_default_view_is_persisted_and_validated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(database, "DB_PATH", Path(temporary) / "placementlens.db"):
                database.initialise()
                self.assertEqual(database.preferences()["default_view"], "Home")
                database.save_preferences({"default_view": "Dataset Studio"})
                self.assertEqual(database.preferences()["default_view"], "Dataset Studio")
                with self.assertRaisesRegex(ValueError, "supported default"):
                    database.save_preferences({"default_view": "Made-up page"})

    def test_version_write_rolls_back_all_rows_on_validation_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "ROOT", root),
                patch.object(database, "DB_PATH", root / "placementlens.db"),
            ):
                database.initialise()
                with database.connect() as conn:
                    conn.execute(
                        """CREATE TRIGGER reject_test_issue
                           BEFORE INSERT ON validation_issues
                           BEGIN SELECT RAISE(ABORT, 'test failure'); END"""
                    )

                with self.assertRaises(sqlite3.IntegrityError):
                    database.save_dataset(
                        pd.DataFrame({"status": ["Placed"]}),
                        "rollback.csv",
                        {},
                        [{
                            "severity": "Warning",
                            "field": "status",
                            "message": "test rollback",
                        }],
                    )

                self.assertTrue(database.versions().empty)
                with database.connect() as conn:
                    self.assertEqual(
                        conn.execute("SELECT COUNT(*) FROM source_files").fetchone()[0],
                        0,
                    )
                    self.assertEqual(
                        conn.execute("SELECT COUNT(*) FROM placement_records").fetchone()[0],
                        0,
                    )

    def test_failed_import_removes_copied_source_file(self) -> None:
        raw = pd.DataFrame({"College": ["North College"]})

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "ROOT", root),
                patch.object(database, "DB_PATH", root / "placementlens.db"),
                patch.object(database, "save_dataset", side_effect=RuntimeError("write failed")),
            ):
                with self.assertRaisesRegex(RuntimeError, "write failed"):
                    services.import_dataset(
                        raw,
                        "source.csv",
                        {"College": "institution"},
                        file_bytes=b"source",
                    )

            import_directory = root / "data" / "imports"
            self.assertFalse(
                import_directory.exists() and any(import_directory.iterdir())
            )

    def test_synthetic_import_and_corrected_child_version_are_functional(self) -> None:
        from placementlens import ingestion

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with (
                patch.object(database, "ROOT", root),
                patch.object(database, "DB_PATH", root / "placementlens.db"),
            ):
                database.initialise()
                demo = ingestion.demo_data()
                parent_id = services.import_dataset(
                    demo,
                    "synthetic_demo.csv",
                    {},
                    synthetic=True,
                )
                restored = database.load_dataset(parent_id)
                self.assertEqual(len(restored), len(demo))
                self.assertEqual(restored.status.eq("Placed").sum(), demo.status.eq("Placed").sum())
                child_id = services.save_corrected_dataset(
                    restored,
                    parent_id,
                    "Trim text whitespace",
                )
                versions = database.versions()
                self.assertEqual(len(versions), 2)
                self.assertEqual(int(versions.iloc[0].is_synthetic), 1)
                self.assertEqual(len(database.load_dataset(child_id)), len(restored))


if __name__ == "__main__":
    unittest.main()
