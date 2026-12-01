# PlacementLens

PlacementLens is a local-first Streamlit workspace for importing, cleaning, analysing and reporting on college placement data. It is an analytical aid, not an official ranking or accreditation product.

## Run locally

1. Use Python 3.11 or later.
2. Create and activate a virtual environment (recommended).
3. Run `pip install -r requirements.txt`.
4. Run `streamlit run app.py`.

Use **Import Centre** to load CSV/XLS/XLSX data, or load the clearly labelled synthetic demonstration dataset to explore every screen. Imported data is saved as a new persistent SQLite dataset version; it is never silently overwritten.

CSV, XLSX, and legacy XLS imports retain the original file under `data/imports`. Review row-level validation notices in **Dataset Studio** before interpreting unfamiliar values. Workspace preferences let you choose the landing page for new sessions.

## Expected fields

Column mapping accepts flexible labels. The canonical fields include student ID, institution, year, branch, programme, status, eligible, registered, opted out, company, role, salary (LPA), salary type, offers, city, country, skills and source.

## Data interpretation

- Missing values remain missing, not zero.
- Placement rate counts placed students within the eligible population and is unavailable when that population is missing or empty.
- Offers and placed students are different measures.
- Salary displays use individual records marked as CTC and retain outliers.
- Results depend on the evidence in the selected dataset version.

Analysis pages include filters for institution, year, programme, branch, outcome, company, role and city, plus text search across company, role and skills. These controls narrow the selected version only; they do not merge datasets or infer missing values.

See [docs/methodology.md](docs/methodology.md) and [docs/limitations.md](docs/limitations.md) for detail.
