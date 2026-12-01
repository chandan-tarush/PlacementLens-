# Database design

SQLite tables: `workspaces`, `source_files`, `dataset_versions`, `placement_records`, `validation_issues`, `source_claims`, `aggregate_metrics`, `analysis_history`, and `report_history`. Each `placement_records` row stores one canonical record as strict JSON (`NaN` and missing values are stored as JSON `null`) associated with an immutable dataset version. Reads restore canonical columns and nullable boolean/numeric values. Version-scoped record, validation, claim, and report queries have indexes.

Each repository operation opens and closes its own SQLite connection. Dataset version, source metadata, records, and validation notices are committed together; failures roll back the database transaction. Original uploaded files are stored under a generated safe filename in `data/imports`, with a workspace-relative path in `source_files`.
