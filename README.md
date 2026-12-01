# PlacementLens

**Local-first analysis for college placement data.** Import placement records, review data quality, explore outcomes and salary distributions, and create evidence-labelled reports from a dataset that stays on your device.

PlacementLens is an analytical workspace, not an official ranking, accreditation product, or forecasting service.

## What it does

- Imports CSV, XLSX, and legacy XLS spreadsheets with a preview, column mapping, and validation notes.
- Stores each import as a separate dataset version. Explicit corrections create a child version rather than overwriting the original.
- Compares placement outcomes, eligible-student rates, individual CTC records, branches, recruiters, roles, locations, and skills.
- Filters analyses by institution, year, programme, branch, outcome, company, role, and city.
- Exports selected records as CSV and creates local PDF reports.
- Includes a clearly labelled generated dataset for exploring the app without real placement data.

## Quick start

Requirements: Python 3.11 or newer.

Clone the repository and enter its root directory:

```bash
git clone https://github.com/chandan-tarush/PlacementLens-.git
cd PlacementLens-
```

### Windows (PowerShell)

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### macOS or Linux

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501). To use another port:

```bash
python -m streamlit run app.py --server.port 8502
```

The first launch creates the local SQLite database. Select **Load demonstration data** in **Import Centre** to try the screens with generated records; they are not real student outcomes.

## Importing data

In **Import Centre**, select a CSV or Excel file, review the preview, map source columns to PlacementLens fields, then save the validated version. Supported canonical fields are:

| Category | Fields |
| --- | --- |
| Student and programme | `student_id`, `institution`, `year`, `branch`, `programme` |
| Participation and outcome | `status`, `eligible`, `registered`, `opted_out`, `offers` |
| Job and compensation | `company`, `role`, `salary_lpa`, `salary_type`, `city`, `country` |
| Evidence | `skills`, `source` |

Column names are mapped explicitly; suggestions are provided for common headers. Salary values mapped to `salary_lpa` are interpreted as LPA. The app does not infer currency conversions or combine CTC with other compensation types.

## How to read the metrics

- **Placement rate** is placed eligible students divided by eligible students. It is unavailable when eligibility is missing or the eligible population is zero.
- **Placed students** and **offers** are separate measures.
- Salary summaries use individual records labelled as CTC. Outliers remain visible.
- Missing and unrecognised values remain missing and are reported for review; they are not silently converted to zero.
- Historical charts describe the selected records. They do not forecast future outcomes.

See [docs/methodology.md](docs/methodology.md) for calculation details and [docs/limitations.md](docs/limitations.md) for unsupported claims and known constraints.

## Local storage and privacy

PlacementLens has no hosted backend. Uploaded data and generated reports are written to the local workspace:

- `data/database/placementlens.db` - dataset versions, validation notes, and workspace history.
- `data/imports/` - copies of imported source files.
- `data/reports/` - generated PDF reports.

These local data files are excluded from Git. Back up or remove them using your normal local data-management process. The generated demonstration dataset is stored locally in the same way and remains labelled as sample data.

## Project layout

```text
app.py                      Streamlit startup, navigation, and dataset selection
src/placementlens/
  analysis.py               Evidence-aware metrics and grouped summaries
  database.py               SQLite persistence and version history
  ingestion.py              File reading, column mapping, normalization, validation
  services.py               Import and correction workflows
  pages.py                  Streamlit screens and analysis views
  reporting.py              Local PDF report generation
  ui.py                     Shared theme and chart components
tests/                      Unit and workflow regression tests
docs/                       Architecture, data model, methodology, and limitations
assets/                     PlacementLens app mark
data/                       Local database, imports, and report output
```

The application is organized as a small Python package under `src/placementlens`. `app.py` provides the Streamlit entry point; reusable calculations, persistence, workflows, reporting, and presentation live in separate modules.

## Development

Install the project in editable mode as shown above, then run the test suite:

```bash
python -m unittest discover -s tests -v
```

The tests cover analysis, data ingestion and validation, persistence, app workflows, reporting, and chart behavior. Project metadata and dependencies are defined in `pyproject.toml`; `requirements.txt` is provided for environments that prefer a requirements file.

## Documentation

- [Architecture](docs/architecture.md)
- [Data dictionary](docs/data_dictionary.md)
- [Database design](docs/database_design.md)
- [Methodology](docs/methodology.md)
- [Limitations](docs/limitations.md)

## License

No license file is currently included. Contact the repository owner before redistributing or reusing this project.
