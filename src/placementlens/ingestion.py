"""Import, map, normalise and validate placement tables."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

CANONICAL = [
    "student_id", "institution", "year", "branch", "programme", "status",
    "eligible", "registered", "opted_out", "company", "role", "salary_lpa",
    "salary_type", "offers", "city", "country", "skills", "source",
]
ALIASES = {
    "student_id": ["student id", "student", "roll no", "roll number", "roll", "id"],
    "institution": ["institution name", "institution", "college name", "college", "institute", "university"],
    "year": ["academic year", "year of placement", "year of passing", "placement year", "graduation year", "year", "batch", "session"],
    "branch": ["branch", "department", "specialisation", "specialization"],
    "programme": ["programme name", "program name", "course name", "programme", "program", "course", "degree"],
    "status": ["placement status", "placement result", "status", "outcome"],
    "eligible": ["eligibility status", "student eligibility", "eligible", "eligibility"],
    "registered": ["registered for placements", "registered", "registration"],
    "opted_out": ["opted out", "opt out", "optout"],
    "company": ["company name", "recruiter name", "employer name", "company", "recruiter", "employer"],
    "role": ["job title", "job role", "designation", "role", "position"],
    "salary_lpa": ["annual salary lpa", "salary lpa", "ctc lpa", "salary", "ctc", "package", "lpa"],
    "salary_type": ["salary type", "compensation type", "pay type"],
    "offers": ["offers received", "offer count", "offers", "offer"],
    "city": ["job location", "city", "location"],
    "country": ["country"],
    "skills": ["skill set", "skills", "skill"],
    "source": ["source", "evidence"],
}

_MISSING_TEXT = {"", "na", "n/a", "nan", "none", "null", "-"}
_TRUE_VALUES = {"true", "yes", "y", "1"}
_FALSE_VALUES = {"false", "no", "n", "0"}
_NULLABLE_FIELDS = {"eligible", "registered", "opted_out"}
_TEXT_FIELDS = {
    "student_id", "institution", "branch", "programme", "company", "role",
    "salary_type", "city", "country", "skills", "source",
}


def _is_missing(value: Any) -> bool:
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    missing = pd.isna(value)
    return isinstance(missing, (bool, np.bool_)) and bool(missing)


def _normalised_column_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def read_file(uploaded: Any) -> pd.DataFrame:
    """Read an uploaded CSV or Excel file without changing the source values."""
    suffix = Path(uploaded.name).suffix.casefold()
    if suffix == ".csv":
        return pd.read_csv(uploaded)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(uploaded)
    raise ValueError("Use a CSV or Excel (.xlsx/.xls) file.")


def suggest_mapping(columns: Any) -> dict[str, str]:
    """Suggest exact, one-to-one mappings without substring false positives."""
    aliases = {
        target: sorted(
            (_normalised_column_name(alias) for alias in names),
            key=len,
            reverse=True,
        )
        for target, names in ALIASES.items()
    }
    used_targets: set[str] = set()
    result: dict[str, str] = {}
    for column in columns:
        name = _normalised_column_name(column)
        for target, names in aliases.items():
            if target not in used_targets and name in names:
                result[str(column)] = target
                used_targets.add(target)
                break
    return result


def _mapping_for(raw: pd.DataFrame, mapping: dict[str, str]) -> dict[str, str]:
    if raw.columns.has_duplicates:
        raise ValueError("The file contains duplicate column names. Rename them before importing.")

    reverse: dict[str, str] = {}
    for source, target in mapping.items():
        if source not in raw.columns:
            raise ValueError(f"Mapped source column {source!r} is not in the uploaded file.")
        if target in {"", "Ignore", None}:
            continue
        if target not in CANONICAL:
            raise ValueError(f"{target!r} is not a supported PlacementLens field.")
        if target in reverse:
            raise ValueError(
                f"Map only one source column to {target.replace('_', ' ')}; "
                "choose which source is authoritative."
            )
        reverse[target] = source
    return reverse


def _status(value: Any) -> Any:
    if _is_missing(value):
        return pd.NA
    text = re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()
    if text in _MISSING_TEXT:
        return pd.NA
    negative = {
        "unplaced", "not placed", "not yet placed", "not selected",
        "unsuccessful", "no offer", "not offered", "not hired",
    }
    positive = {
        "placed", "selected", "offer", "offered", "offer received",
        "placement", "hired", "successful",
    }
    if text in negative:
        return "Unplaced"
    if text in positive:
        return "Placed"
    return pd.NA


def _boolean(value: Any, field: str) -> Any:
    if _is_missing(value):
        return pd.NA
    text = str(value).strip().casefold()
    if text in _MISSING_TEXT:
        return pd.NA
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    field_values = {
        "eligible": (
            {"eligible"},
            {"ineligible", "not eligible"},
        ),
        "registered": (
            {"registered"},
            {"not registered", "unregistered"},
        ),
        "opted_out": (
            {"opted out", "opted-out"},
            {"not opted out", "not opted-out"},
        ),
    }
    positive, negative = field_values[field]
    if text in positive:
        return True
    if text in negative:
        return False
    return pd.NA


def _salary(value: Any) -> float:
    if _is_missing(value):
        return np.nan
    if isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
        return float(value)
    text = str(value).strip()
    if text.casefold() in _MISSING_TEXT:
        return np.nan
    text = text.replace(",", "")
    match = re.fullmatch(
        r"(?:(?:₹|rs\.?|inr)\s*)?([+-]?(?:\d+(?:\.\d*)?|\.\d+))"
        r"\s*(?:lpa|lakhs?|lacs?)?",
        text,
        flags=re.IGNORECASE,
    )
    return float(match.group(1)) if match else np.nan


def _row_issue(field: str, row_number: int, value: Any, reason: str) -> dict[str, Any]:
    return {
        "severity": "Warning",
        "field": field,
        "message": f"Row {row_number}: {reason} {value!r} was left blank.",
        "row": row_number,
    }


def normalise(raw: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Return canonical records; uncertain values stay missing and are reported."""
    reverse = _mapping_for(raw, mapping)
    df = pd.DataFrame(index=raw.index)
    for field in CANONICAL:
        df[field] = raw[reverse[field]] if field in reverse else pd.NA

    issues: list[dict[str, Any]] = []
    for field in _TEXT_FIELDS:
        values = df[field].astype("string").str.strip()
        df[field] = values.mask(values.str.casefold().isin(_MISSING_TEXT), pd.NA)

    if "year" in reverse:
        years = df["year"].astype("string").str.extract(
            r"(?<!\d)((?:19|20)\d{2})(?!\d)", expand=False
        )
        parsed_years = pd.to_numeric(years, errors="coerce").astype("Int64")
        for position, (raw_value, parsed) in enumerate(
            zip(df["year"].tolist(), parsed_years.tolist()), start=1
        ):
            if not _is_missing(raw_value) and _is_missing(parsed):
                issues.append(_row_issue("year", position, raw_value, "Unrecognised year"))
        df["year"] = parsed_years
    else:
        df["year"] = pd.Series(pd.NA, index=df.index, dtype="Int64")

    raw_salaries = df["salary_lpa"].tolist()
    salaries = [_salary(value) for value in raw_salaries]
    for position, (raw_value, parsed) in enumerate(
        zip(raw_salaries, salaries), start=1
    ):
        if not _is_missing(raw_value) and np.isnan(parsed):
            issues.append(
                _row_issue("salary_lpa", position, raw_value, "Unrecognised salary")
            )
    df["salary_lpa"] = pd.Series(salaries, index=df.index, dtype="float64")

    raw_offers = df["offers"].copy()
    offers = pd.to_numeric(raw_offers, errors="coerce")
    for position, value in enumerate(raw_offers.tolist(), start=1):
        if not _is_missing(value) and pd.isna(offers.iloc[position - 1]):
            issues.append(_row_issue("offers", position, value, "Unrecognised offer count"))
    df["offers"] = offers.astype("Float64")

    for field in _NULLABLE_FIELDS:
        raw_values = df[field].tolist()
        parsed_values = [_boolean(value, field) for value in raw_values]
        for position, (raw_value, parsed) in enumerate(
            zip(raw_values, parsed_values), start=1
        ):
            if not _is_missing(raw_value) and _is_missing(parsed):
                issues.append(
                    _row_issue(field, position, raw_value, "Unrecognised boolean")
                )
        df[field] = pd.Series(parsed_values, index=df.index, dtype="boolean")

    raw_status = df["status"].tolist()
    statuses = [_status(value) for value in raw_status]
    for position, (raw_value, parsed) in enumerate(
        zip(raw_status, statuses), start=1
    ):
        if not _is_missing(raw_value) and _is_missing(parsed):
            issues.append(
                _row_issue("status", position, raw_value, "Unrecognised placement status")
            )
    df["status"] = pd.Series(statuses, index=df.index, dtype="string")

    missing_salary_type = df["salary_type"].isna() & df["salary_lpa"].notna()
    df.loc[missing_salary_type, "salary_type"] = "CTC"
    df.attrs["normalisation_issues"] = issues
    return df


def validate(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Return actionable data quality warnings without discarding source rows."""
    issues = list(df.attrs.get("normalisation_issues", []))
    for field in ("institution", "year", "status", "student_id"):
        if field in df:
            missing = df[field].isna()
            if missing.any():
                issues.append({
                    "severity": "Warning",
                    "field": field,
                    "message": f"{int(missing.sum())} records have no {field}.",
                    "row": 0,
                })

    if {"student_id", "year"}.issubset(df.columns):
        identified = df.loc[df.student_id.notna() & df.year.notna()]
        duplicates = identified.duplicated(subset=["student_id", "year"], keep=False)
        if duplicates.any():
            issues.append({
                "severity": "Warning",
                "field": "student_id",
                "message": (
                    f"{int(duplicates.sum())} records share a student/year key; "
                    "possible duplicates are retained for review."
                ),
                "row": 0,
            })

    if "salary_lpa" in df:
        salary = pd.to_numeric(df.salary_lpa, errors="coerce")
        bad = salary.notna() & ((salary <= 0) | (salary > 500))
        if bad.any():
            issues.append({
                "severity": "Warning",
                "field": "salary_lpa",
                "message": (
                    f"{int(bad.sum())} salary values outside 0-500 LPA "
                    "were retained and flagged."
                ),
                "row": 0,
            })

    if "offers" in df:
        offers = pd.to_numeric(df.offers, errors="coerce")
        bad_offers = offers.notna() & ((offers < 0) | (offers % 1 != 0))
        if bad_offers.any():
            issues.append({
                "severity": "Warning",
                "field": "offers",
                "message": (
                    f"{int(bad_offers.sum())} offer counts are negative or fractional; "
                    "values were retained for review."
                ),
                "row": 0,
            })

    if "salary_type" in df and df.salary_type.dropna().nunique() > 1:
        issues.append({
            "severity": "Info",
            "field": "salary_type",
            "message": "More than one compensation type exists; salary views only use CTC.",
            "row": 0,
        })
    return issues


def demo_data() -> pd.DataFrame:
    """Generate a deterministic, explicitly synthetic placement dataset."""
    rng = np.random.default_rng(42)
    n = 180
    companies = np.array([
        "Aster Labs", "Vertex Systems", "Northstar Analytics",
        "Bluewave Cloud", "Cedar Financial", "Nexus Health",
    ])
    roles = np.array([
        "Software Engineer", "Data Analyst", "Data Scientist",
        "Cloud Engineer", "Product Analyst", "Core Engineer",
    ])
    branches = np.array([
        "Computer Science", "Information Technology", "Electronics", "Mechanical",
    ])
    institutions = np.array([
        "Northbridge Institute", "Harbor Technical University",
        "Summit College of Engineering", "Lakeside University",
    ])
    years = rng.choice([2021, 2022, 2023, 2024], n)
    placed = rng.random(n) < 0.78
    salary = np.where(
        placed,
        np.clip(rng.lognormal(2.75, 0.42, n), 4, 45),
        np.nan,
    )
    return pd.DataFrame({
        "student_id": [f"DEMO-{i:03d}" for i in range(n)],
        "institution": rng.choice(institutions, n),
        "year": years,
        "branch": rng.choice(branches, n),
        "programme": "B.Tech",
        "status": np.where(placed, "Placed", "Unplaced"),
        "eligible": True,
        "registered": rng.random(n) < 0.92,
        "opted_out": rng.random(n) < 0.06,
        "company": np.where(placed, rng.choice(companies, n), pd.NA),
        "role": np.where(placed, rng.choice(roles, n), pd.NA),
        "salary_lpa": salary,
        "salary_type": np.where(placed, "CTC", pd.NA),
        "offers": np.where(placed, rng.integers(1, 3, n), pd.NA),
        "city": np.where(
            placed,
            rng.choice(["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Chennai"], n),
            pd.NA,
        ),
        "country": np.where(placed, "India", pd.NA),
        "skills": rng.choice([
            "Python, SQL, Git", "Python, Statistics, SQL",
            "Java, DSA, Git", "Cloud, Linux, Python",
        ], n),
        "source": "Synthetic demonstration dataset",
    })
