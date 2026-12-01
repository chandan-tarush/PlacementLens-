# Methodology

PlacementLens calculates metrics from the currently selected dataset version. It counts distinct non-missing student IDs once and retains rows with no ID as separate unverified records. Placement rate is the overlap between placed and eligible students divided by eligible students; it is unavailable when eligibility is missing or the eligible population is zero.

Grouped recruiter, role, branch, and location counts include all placed records with a known category. Offer totals use available offer values. Median and average salary columns use only individual CTC-labelled salaries and remain unavailable when no compatible salary records exist. Salary distributions and summary values follow the same CTC-only rule. Potential IQR outliers are flagged and retained. Comparisons show unavailable rather than manufactured values when fields are incompatible.

Import accepts explicit status and boolean values. Unplaced statuses are checked before positive placement statuses; unknown labels remain missing. Salary inputs are interpreted as LPA only when the mapped canonical field is `salary_lpa`; values are not automatically converted from yearly rupees or other compensation units.

Analysis filters operate on the selected dataset version. Skill mentions are counted by placement record, not by unique student, and their salary summaries include only CTC-labelled records. Yearly trends are descriptive summaries of the recorded data; PlacementLens does not extrapolate forecasts.
