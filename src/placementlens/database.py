"""SQLite repository for immutable dataset versions and local workspace history."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime
import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Generator

import numpy as np
import pandas as pd

from .ingestion import CANONICAL

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "database" / "placementlens.db"


@contextmanager
def connect() -> Generator[sqlite3.Connection, None, None]:
    """Open one transaction and always close its SQLite connection."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialise() -> None:
    """Create the local schema and indexes required by version-scoped reads."""
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS workspace_preferences (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS source_files (
            id INTEGER PRIMARY KEY,
            name TEXT,
            path TEXT,
            file_type TEXT,
            imported_at TEXT,
            is_synthetic INTEGER DEFAULT 0,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS dataset_versions (
            id INTEGER PRIMARY KEY,
            source_id INTEGER,
            label TEXT,
            created_at TEXT,
            record_count INTEGER,
            mapping_json TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS placement_records (
            id INTEGER PRIMARY KEY,
            version_id INTEGER,
            record_json TEXT
        );
        CREATE TABLE IF NOT EXISTS validation_issues (
            id INTEGER PRIMARY KEY,
            version_id INTEGER,
            severity TEXT,
            field TEXT,
            message TEXT,
            row_number INTEGER
        );
        CREATE TABLE IF NOT EXISTS source_claims (
            id INTEGER PRIMARY KEY,
            version_id INTEGER,
            field TEXT,
            source_note TEXT,
            reliability TEXT
        );
        CREATE TABLE IF NOT EXISTS aggregate_metrics (
            id INTEGER PRIMARY KEY,
            version_id INTEGER,
            metric TEXT,
            value TEXT,
            calculated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS analysis_history (
            id INTEGER PRIMARY KEY,
            page TEXT,
            version_id INTEGER,
            viewed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS report_history (
            id INTEGER PRIMARY KEY,
            version_id INTEGER,
            name TEXT,
            path TEXT,
            created_at TEXT,
            format TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_dataset_versions_created
            ON dataset_versions(id DESC);
        CREATE INDEX IF NOT EXISTS idx_placement_records_version
            ON placement_records(version_id, id);
        CREATE INDEX IF NOT EXISTS idx_validation_issues_version
            ON validation_issues(version_id, id);
        CREATE INDEX IF NOT EXISTS idx_source_claims_version
            ON source_claims(version_id, id);
        CREATE INDEX IF NOT EXISTS idx_report_history_version
            ON report_history(version_id, id);
        """)
        conn.execute(
            "INSERT OR IGNORE INTO workspaces(name, created_at) VALUES (?, ?)",
            ("College Analysis", now()),
        )
        conn.executemany(
            "INSERT OR IGNORE INTO workspace_preferences(key, value) VALUES (?, ?)",
            [("default_view", "Home")],
        )


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def preferences() -> dict[str, str]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT key, value FROM workspace_preferences"
        ).fetchall()
    return {row["key"]: row["value"] for row in rows}


def save_preferences(values: dict[str, str]) -> None:
    allowed = {"default_view"}
    unknown = set(values) - allowed
    if unknown:
        raise ValueError(f"Unsupported workspace preferences: {', '.join(sorted(unknown))}")
    if "default_view" in values and values["default_view"] not in {
        "Home", "Placement Overview", "Dataset Studio", "Evidence & Data Quality",
    }:
        raise ValueError("Choose a supported default workspace page.")
    with connect() as conn:
        conn.executemany(
            """INSERT INTO workspace_preferences(key, value) VALUES (?, ?)
               ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
            list(values.items()),
        )


def _json_value(value: Any) -> Any:
    """Convert pandas/numpy scalars to strict JSON values."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    missing = pd.isna(value)
    if isinstance(missing, (bool, np.bool_)) and bool(missing):
        return None
    return value


def save_dataset(
    df: pd.DataFrame,
    name: str,
    mapping: dict[str, str],
    issues: list[dict[str, Any]],
    *,
    synthetic: bool = False,
    notes: str = "",
    source_path: str | None = None,
) -> int:
    """Persist one complete, immutable dataset version in a single transaction."""
    records = [
        json.dumps(
            {key: _json_value(value) for key, value in record.items()},
            ensure_ascii=False,
            allow_nan=False,
        )
        for record in df.to_dict("records")
    ]
    issue_rows = [
        (
            issue["severity"],
            issue["field"],
            issue["message"],
            int(issue.get("row", 0)),
        )
        for issue in issues
    ]
    stored_path = (
        "Synthetic demonstration data"
        if synthetic
        else source_path or str(Path("data") / "imports" / Path(name).name)
    )
    created_at = now()
    with connect() as conn:
        source = conn.execute(
            """INSERT INTO source_files
               (name, path, file_type, imported_at, is_synthetic, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                Path(name).name,
                stored_path,
                Path(name).suffix.casefold(),
                created_at,
                int(synthetic),
                notes,
            ),
        )
        version = conn.execute(
            """INSERT INTO dataset_versions
               (source_id, label, created_at, record_count, mapping_json, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                source.lastrowid,
                Path(name).name,
                created_at,
                len(records),
                json.dumps(mapping, ensure_ascii=False),
                notes,
            ),
        )
        version_id = int(version.lastrowid)
        conn.executemany(
            "INSERT INTO placement_records(version_id, record_json) VALUES (?, ?)",
            [(version_id, record) for record in records],
        )
        conn.executemany(
            """INSERT INTO validation_issues
               (version_id, severity, field, message, row_number)
               VALUES (?, ?, ?, ?, ?)""",
            [(version_id, *issue) for issue in issue_rows],
        )
        return version_id


def versions() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(
            """SELECT v.id, v.label, v.created_at, v.record_count, v.notes,
                      s.is_synthetic
               FROM dataset_versions v
               JOIN source_files s ON s.id = v.source_id
               ORDER BY v.id DESC""",
            conn,
        )


def _restored_boolean(value: Any) -> Any:
    if value is None or value is pd.NA:
        return pd.NA
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().casefold()
        if text in {"true", "yes", "y", "1"}:
            return True
        if text in {"false", "no", "n", "0"}:
            return False
        if text in {"<na>", "nan", "none", "null", ""}:
            return pd.NA
    return pd.NA


def load_dataset(version_id: int | None = None) -> pd.DataFrame:
    """Read one version, restoring canonical nulls and numeric/boolean dtypes."""
    if version_id is None:
        values = versions()
        if values.empty:
            return pd.DataFrame()
        version_id = int(values.iloc[0].id)
    with connect() as conn:
        rows = conn.execute(
            """SELECT record_json FROM placement_records
               WHERE version_id = ? ORDER BY id""",
            (version_id,),
        ).fetchall()
    if not rows:
        return pd.DataFrame(columns=CANONICAL)

    records = [json.loads(row["record_json"]) for row in rows]
    df = pd.DataFrame.from_records(records)
    for field in CANONICAL:
        if field not in df:
            df[field] = pd.NA
    df = df[CANONICAL]
    for column in df:
        if df[column].dtype == object or isinstance(df[column].dtype, pd.StringDtype):
            df[column] = df[column].map(
                lambda value: pd.NA
                if isinstance(value, str) and value == "<NA>"
                else value
            )
    for column in ("year", "salary_lpa", "offers"):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    if df.year.notna().all():
        df["year"] = df.year.astype("Int64")
    for column in ("eligible", "registered", "opted_out"):
        df[column] = pd.Series(
            [_restored_boolean(value) for value in df[column]],
            index=df.index,
            dtype="boolean",
        )
    df["status"] = df["status"].astype("string")
    return df


def issues_for(version_id: int) -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(
            """SELECT severity, field, message, row_number
               FROM validation_issues WHERE version_id = ? ORDER BY id""",
            conn,
            params=(version_id,),
        )


def log_report(version_id: int, name: str, path: str, fmt: str) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO report_history(version_id, name, path, created_at, format)
               VALUES (?, ?, ?, ?, ?)""",
            (version_id, name, path, now(), fmt),
        )


def report_history() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(
            "SELECT name, created_at, format, path FROM report_history ORDER BY id DESC",
            conn,
        )


def add_source_claim(
    version_id: int, field: str, source_note: str, reliability: str
) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO source_claims(version_id, field, source_note, reliability)
               VALUES (?, ?, ?, ?)""",
            (version_id, field, source_note, reliability),
        )


def source_claims(version_id: int) -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql_query(
            """SELECT field, source_note, reliability FROM source_claims
               WHERE version_id = ? ORDER BY id DESC""",
            conn,
            params=(version_id,),
        )
