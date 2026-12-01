<p align="center">
  <img src="assets/placementlens-mark.png" alt="PlacementLens mark" width="112">
</p>

<h1 align="center">PlacementLens</h1>

<p align="center">
  <strong>Placement outcomes, with the evidence in view.</strong><br>
  A local-first workspace for importing, validating, analysing and reporting on college placement data.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11 or newer">
  <img src="https://img.shields.io/badge/UI-Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white" alt="Streamlit">
  <img src="https://img.shields.io/badge/Storage-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Workflow-Local--first-2B6D66?style=flat-square" alt="Local-first workflow">
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#capabilities">Capabilities</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#data-contract">Data contract</a> ·
  <a href="#metrics-and-limitations">Metrics</a> ·
  <a href="#project-structure">Project structure</a> ·
  <a href="#development">Development</a>
</p>

---

## Overview

PlacementLens turns placement spreadsheets into a consistent, inspectable workspace. Import a dataset, review how its columns are interpreted, check validation findings, and explore outcomes across cohorts, employers, roles, locations and skills. Each import is kept as a version so analysis can be traced back to its source.

The application runs locally and stores its database, imported files and reports on your machine. It is an analytical aid—not an official ranking, accreditation system or forecasting service.

## Capabilities

| Area | What you can do |
| --- | --- |
| **Import and validate** | Load CSV or Excel files, preview records, map source columns and review row-level validation notes before analysis. |
| **Preserve versions** | Keep imports as separate dataset versions; explicit corrections create a child version rather than replacing the original. |
| **Explore outcomes** | Review placement coverage, cohort trends and stability, recruiter activity, companies, roles, locations, skills and institution comparisons. |
| **Inspect compensation** | Explore individual CTC records in LPA, compare distributions and review potential outliers without silently removing them. |
| **Export and report** | Download cleaned records as CSV and generate PDF reports saved to local report history. |
| **Try sample data** | Load a clearly identified generated dataset to explore the interface without using real placement records. |

### Data flow

```mermaid
flowchart LR
    A["01 · Import<br/>CSV / XLS / XLSX"] --> B["02 · Map<br/>Review columns"]
    B --> C["03 · Validate<br/>Keep findings visible"]
    C --> D["04 · Version<br/>Local SQLite"]
    D --> E["05 · Explore<br/>Outcomes · CTC · trends"]
    E --> F["06 · Report<br/>CSV / PDF"]

    classDef intake fill:#E2F0FF,stroke:#4389C7,color:#15314A,stroke-width:2px
    classDef mapping fill:#EEE8FF,stroke:#8266CC,color:#30254D,stroke-width:2px
    classDef quality fill:#FFF0D7,stroke:#D49332,color:#493518,stroke-width:2px
    classDef storage fill:#DDF7EF,stroke:#36A783,color:#153F34,stroke-width:2px
    classDef analysis fill:#FFE5E9,stroke:#D66C80,color:#4B2730,stroke-width:2px
    classDef output fill:#E6EAFE,stroke:#6375D0,color:#252E59,stroke-width:2px

    class A intake
    class B mapping
    class C quality
    class D storage
    class E analysis
    class F output
```

## Quick start

**Requirements:** Python 3.11 or newer.

Clone the repository and change into its root directory:

```bash
git clone https://github.com/chandan-tarush/PlacementLens-.git
cd PlacementLens-
```

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501). To use a different port, append `--server.port 8502` to the `streamlit run app.py` command.

On first launch, PlacementLens initializes its local SQLite database. To explore the app before importing your own data, open **Import Centre** and choose **Load demonstration data**. Demonstration records are generated; they are not real student outcomes.

## Data contract

The importer suggests mappings for common headers. Review the mapping and validation results before saving an import.

| Category | Canonical fields |
| --- | --- |
| Student and programme | `student_id`, `institution`, `year`, `branch`, `programme` |
| Participation and outcome | `status`, `eligible`, `registered`, `opted_out`, `offers` |
| Job and compensation | `company`, `role`, `salary_lpa`, `salary_type`, `city`, `country` |
| Evidence | `skills`, `source` |

`salary_lpa` means lakhs per annum. PlacementLens does not convert currencies, pay periods or compensation definitions. `offers` counts offers, not students. Unrecognised statuses and boolean values remain missing and are reported for review rather than silently treated as a valid value.

See the [data dictionary](docs/data_dictionary.md) for field semantics and import behavior.

## Metrics and limitations

- **Placement rate** is the number of placed eligible students divided by the eligible population. It is unavailable when eligibility is missing or the eligible population is zero.
- **Student counts and offers are distinct measures.** Known student IDs are counted once; records without an ID remain separate, unverified records.
- **Salary summaries** use individual records labelled as CTC. Potential outliers are flagged for review and remain in the data.
- **Comparisons** show unavailable values when the selected data cannot support a compatible calculation; missing values are not manufactured as zero.
- **Trends** describe the selected records. They do not predict future outcomes.

PlacementLens does not verify whether a source is complete or official, estimate missing salaries, calculate take-home pay or return on tuition, rank institutions, or forecast job demand. Read the full [methodology](docs/methodology.md) and [limitations](docs/limitations.md) before interpreting results.

## Local data and privacy

PlacementLens has no hosted backend. Uploaded data and generated reports are stored in the local workspace:

| Path | Contents |
| --- | --- |
| `data/database/placementlens.db` | Dataset versions, validation findings, preferences and workspace history |
| `data/imports/` | Copies of imported source files |
| `data/reports/` | Generated PDF reports |

These files remain on the machine running the app. Manage, back up or remove them using your normal local data-handling process. Do not import records unless you are authorized to use them.

## Project structure

```text
app.py                      Streamlit startup, navigation and dataset selection
src/placementlens/
  analysis.py               Shared metrics and grouped summaries
  database.py               SQLite persistence and dataset versioning
  ingestion.py              File reading, mapping, normalisation and validation
  services.py               Import and correction workflows
  pages.py                  Screens and analysis views
  reporting.py              Local PDF report generation
  ui.py                     Shared theme and chart components
tests/                      Unit and workflow regression tests
docs/                       Architecture, data model, methodology and limitations
assets/                     PlacementLens brand mark
data/                       Local database, imports and report output
```

The [architecture guide](docs/architecture.md) describes how imports, persistence, analysis and presentation fit together.

## Development

Install the project in editable mode using the steps above, then run the test suite from the repository root:

```bash
python -m unittest discover -s tests -v
```

Runtime dependencies and package metadata are defined in [`pyproject.toml`](pyproject.toml). A [`requirements.txt`](requirements.txt) file is also provided for environments that use pip requirements files.

## Documentation

- [Architecture](docs/architecture.md)
- [Data dictionary](docs/data_dictionary.md)
- [Database design](docs/database_design.md)
- [Methodology](docs/methodology.md)
- [Limitations](docs/limitations.md)

## License

This repository does not currently include a license file. Contact the repository owner before redistributing or reusing the project.
