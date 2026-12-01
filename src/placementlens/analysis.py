"""Evidence-aware calculations. Missing source values remain unavailable."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _column(df: pd.DataFrame, name: str, default: Any = pd.NA) -> pd.Series:
    if name in df:
        return df[name]
    return pd.Series(default, index=df.index, name=name)


def _person_count(records: pd.DataFrame) -> int:
    """Count identified people once and keep unidentified records visible."""
    identifiers = _column(records, "student_id")
    known = identifiers.dropna()
    anonymous_records = int(identifiers.isna().sum())
    return int(known.nunique()) + anonymous_records


def ctc(df: pd.DataFrame) -> pd.DataFrame:
    """Select placed records with an individual CTC salary."""
    required = {"status", "salary_type", "salary_lpa"}
    if not required.issubset(df.columns):
        return df.iloc[0:0].copy()
    salary_types = df.salary_type.fillna("CTC").astype("string").str.strip().str.upper()
    salaries = pd.to_numeric(df.salary_lpa, errors="coerce")
    return df.loc[
        df.status.eq("Placed") & salary_types.eq("CTC") & salaries.notna()
    ].copy()


def metrics(df: pd.DataFrame) -> dict[str, Any]:
    placed = df.loc[_column(df, "status").eq("Placed").fillna(False)]
    salary_values = pd.to_numeric(ctc(df).get("salary_lpa", pd.Series(dtype=float)), errors="coerce")
    eligible_values = _column(df, "eligible")
    has_eligibility = eligible_values.notna().any()
    eligible_records = df.loc[eligible_values.eq(True).fillna(False)]
    denominator = _person_count(eligible_records) if has_eligibility else None
    placed_students = _person_count(placed)
    if has_eligibility:
        rate_population = df.loc[
            eligible_values.eq(True).fillna(False)
            & _column(df, "status").eq("Placed").fillna(False)
        ]
        if "student_id" in df:
            eligible_ids = set(eligible_records.student_id.dropna())
            placed_ids = set(placed.student_id.dropna())
            known_rate_population = len(eligible_ids & placed_ids)
            anonymous_rate_population = int(
                rate_population.student_id.isna().sum()
            )
            rate_numerator = known_rate_population + anonymous_rate_population
        else:
            rate_numerator = len(rate_population)
    else:
        rate_numerator = 0
    offer_values = pd.to_numeric(_column(placed, "offers"), errors="coerce")
    offer_total = offer_values.sum(min_count=1)
    company_values = _column(placed, "company").dropna()
    has_placement_rate = denominator is not None and denominator > 0

    return {
        "records": len(df),
        "placed": placed_students,
        "eligible": denominator,
        "placement_rate": (
            rate_numerator / denominator * 100 if has_placement_rate else None
        ),
        "offers": float(offer_total) if pd.notna(offer_total) else None,
        "recruiters": int(company_values.nunique()),
        "median": float(salary_values.median()) if salary_values.notna().any() else None,
        "mean": float(salary_values.mean()) if salary_values.notna().any() else None,
        "salary_count": int(salary_values.notna().sum()),
    }


def grouped(
    df: pd.DataFrame, by: str, value: str = "salary_lpa"
) -> pd.DataFrame:
    """Count placed records by category and add CTC-only salary statistics."""
    columns = [by, "records", "offers", "median", "average"]
    if by not in df:
        return pd.DataFrame(columns=columns)

    placed = df.loc[_column(df, "status").eq("Placed").fillna(False)]
    placed = placed.loc[placed[by].notna()]
    counts = placed.groupby(by, dropna=True, observed=True).size().rename("records")
    offer_values = pd.to_numeric(_column(placed, "offers"), errors="coerce")
    offers = offer_values.groupby(
        placed[by], dropna=True, observed=True
    ).sum(min_count=1).rename("offers")
    result = counts.to_frame().join(offers).reset_index()

    ctc_records = ctc(placed)
    if value in ctc_records:
        salaries = pd.to_numeric(ctc_records[value], errors="coerce")
        salary_stats = (
            ctc_records.assign(_salary=salaries)
            .groupby(by, dropna=True, observed=True)["_salary"]
            .agg(median="median", average="mean")
            .reset_index()
        )
        result = result.merge(salary_stats, on=by, how="left")
    else:
        result["median"] = np.nan
        result["average"] = np.nan

    for column in columns[1:]:
        if column not in result:
            result[column] = np.nan
    return result[columns].sort_values(
        "records", ascending=False, kind="stable"
    ).reset_index(drop=True)


def outliers(df: pd.DataFrame) -> pd.DataFrame:
    salaries = ctc(df)
    values = pd.to_numeric(salaries.get("salary_lpa", pd.Series(dtype=float)), errors="coerce")
    if len(values) < 4:
        return salaries.iloc[0:0]
    first_quartile, third_quartile = values.quantile([0.25, 0.75])
    spread = third_quartile - first_quartile
    return salaries.loc[
        (values < first_quartile - 1.5 * spread)
        | (values > third_quartile + 1.5 * spread)
    ]


def coverage(df: pd.DataFrame) -> pd.DataFrame:
    statuses = _column(df, "status")
    eligible_values = _column(df, "eligible")
    registered_values = _column(df, "registered")
    opted_out_values = _column(df, "opted_out")

    labels: dict[str, Any] = {
        "Eligible": (
            _person_count(df.loc[eligible_values.eq(True).fillna(False)])
            if eligible_values.notna().any()
            else np.nan
        ),
        "Registered": (
            _person_count(df.loc[registered_values.eq(True).fillna(False)])
            if registered_values.notna().any()
            else np.nan
        ),
        "Placed": _person_count(df.loc[statuses.eq("Placed").fillna(False)]),
        "Unplaced": _person_count(df.loc[statuses.eq("Unplaced").fillna(False)]),
        "Opted out": (
            _person_count(df.loc[opted_out_values.eq(True).fillna(False)])
            if opted_out_values.notna().any()
            else np.nan
        ),
    }
    return pd.DataFrame(
        {"Group": labels.keys(), "Students": labels.values()}
    ).dropna()


def trend(df: pd.DataFrame) -> pd.DataFrame:
    if "year" not in df:
        return pd.DataFrame()
    rows = []
    for year, part in df.dropna(subset=["year"]).groupby("year", sort=True):
        summary = metrics(part)
        rows.append({
            "year": int(year),
            "placement_rate": summary["placement_rate"],
            "median": summary["median"],
            "recruiters": summary["recruiters"],
            "offers": summary["offers"],
        })
    return pd.DataFrame(rows)


def evidence(df: pd.DataFrame) -> pd.DataFrame:
    fields = [
        "institution", "year", "status", "company", "role",
        "salary_lpa", "city", "skills",
    ]
    return pd.DataFrame({
        "field": fields,
        "coverage": [
            round(df[field].notna().mean() * 100, 1)
            if field in df and len(df)
            else 0.0
            for field in fields
        ],
        "missing": [
            int(df[field].isna().sum()) if field in df else len(df)
            for field in fields
        ],
        "records": len(df),
    })
