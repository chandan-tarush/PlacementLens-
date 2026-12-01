"""Use cases that coordinate import, correction, validation, and persistence."""
from __future__ import annotations

from pathlib import Path
import re
import uuid
import pandas as pd

from . import database as db
from . import ingestion as ing

CORRECTIONS = (
    "Trim text whitespace",
    "Standardise company capitalization",
    "Remove exact duplicate rows",
)


def import_dataset(
    raw: pd.DataFrame,
    name: str,
    mapping: dict[str, str],
    *,
    file_bytes: bytes | None = None,
    synthetic: bool = False,
    notes: str = "",
) -> int:
    """Validate an import and atomically persist its source metadata and records."""
    if raw.empty:
        raise ValueError("The uploaded file contains no records.")
    if not synthetic and not any(
        target not in {"", "Ignore", None} for target in mapping.values()
    ):
        raise ValueError("Map at least one source column before importing.")

    effective_mapping = mapping
    if synthetic and not mapping:
        effective_mapping = {
            column: column for column in ing.CANONICAL if column in raw.columns
        }
    clean = ing.normalise(raw, effective_mapping)
    issues = ing.validate(clean)
    source_path = None
    written_path: Path | None = None
    saved = False
    if file_bytes is not None and not synthetic:
        safe_name = Path(name).name
        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("The uploaded file name is not valid.")
        stored_name = f"{uuid.uuid4().hex}_{safe_name}"
        relative_path = Path("data") / "imports" / stored_name
        written_path = db.ROOT / relative_path
        source_path = relative_path.as_posix()

    try:
        if written_path is not None:
            written_path.parent.mkdir(parents=True, exist_ok=True)
            written_path.write_bytes(file_bytes)
        version_id = db.save_dataset(
            clean,
            name,
            effective_mapping,
            issues,
            synthetic=synthetic,
            notes=notes,
            source_path=source_path,
        )
        saved = True
        return version_id
    finally:
        if written_path is not None and not saved:
            written_path.unlink(missing_ok=True)


def corrected_dataset(df: pd.DataFrame, action: str) -> pd.DataFrame:
    """Apply one named, deterministic correction to a copy of the input."""
    if action not in CORRECTIONS:
        raise ValueError(f"Unsupported correction: {action}")
    corrected = df.copy()
    if action == "Trim text whitespace":
        for column in corrected.select_dtypes(include=["object", "string"]).columns:
            corrected[column] = corrected[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
    elif action == "Standardise company capitalization":
        if "company" not in corrected:
            raise ValueError("The selected dataset has no company field.")
        corrected["company"] = corrected["company"].map(
            lambda value: value.strip().title()
            if isinstance(value, str)
            else value
        )
    else:
        corrected = corrected.drop_duplicates().reset_index(drop=True)
    return corrected


def save_corrected_dataset(
    df: pd.DataFrame,
    version_id: int,
    action: str,
) -> int:
    """Save a corrected child version without modifying its selected parent."""
    corrected = corrected_dataset(df, action)
    versions = db.versions()
    parent = versions.loc[versions.id == version_id]
    if parent.empty:
        raise ValueError(f"Dataset version {version_id} does not exist.")
    synthetic = bool(parent.iloc[0].is_synthetic)
    slug = re.sub(r"[^a-z0-9]+", "_", action.casefold()).strip("_")
    return db.save_dataset(
        corrected,
        f"corrected_v{version_id}_{slug}",
        {},
        ing.validate(corrected),
        synthetic=synthetic,
        notes=f"Explicit correction from version {version_id}: {action}",
    )
