# Data dictionary

`status` is normalised to `Placed` or `Unplaced` only for recognised labels. Unknown values remain missing and are reported for review. `salary_lpa` is a numeric amount in lakhs per annum and `salary_type` identifies the compensation definition; the application does not convert other currencies or pay periods. `offers` counts offers rather than students. `eligible`, `registered`, and `opted_out` are nullable booleans. Unknown boolean text remains missing instead of becoming `False`. `source` preserves an evidence label.

The importer suggests exact header matches and requires one source column per canonical field. The original uploaded file is kept in `data/imports`; cleaned records and row-level validation notices belong to an immutable dataset version in SQLite.
