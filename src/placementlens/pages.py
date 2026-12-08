"""All PlacementLens screens, connected to the selected dataset."""
from __future__ import annotations
from pathlib import Path
import hashlib
import pandas as pd
import plotly.express as px
import streamlit as st
from . import analysis as az
from . import database as db
from . import ingestion as ing
from . import reporting
from . import services
from .ui import COLORS, header, chart, kpis, empty_data, bar

def fmt(v, suffix=""):
    return "Unavailable" if v is None or pd.isna(v) else f"{v:.1f}{suffix}"

FILTER_FIELDS = [
    ("institution", "Institution"),
    ("year", "Year"),
    ("programme", "Programme"),
    ("branch", "Branch"),
    ("status", "Outcome"),
    ("company", "Company"),
    ("role", "Role"),
    ("city", "City"),
]


def filters(df, version_id=None):
    """Apply repeatable, version-scoped filters to analysis pages."""
    result = df.copy()
    version_key = version_id if version_id is not None else "workspace"
    with st.expander("Filters & search", expanded=False):
        search = st.text_input(
            "Find a company, role or skill",
            key=f"analysis-search-{version_key}",
        ).strip()
        columns = st.columns(4)
        for index, (field, label) in enumerate(FILTER_FIELDS):
            if field not in df:
                continue
            values = df[field].dropna().unique().tolist()
            values.sort(key=lambda value: str(value).casefold())
            chosen = columns[index % len(columns)].multiselect(
                label,
                values,
                key=f"analysis-filter-{version_key}-{field}",
            )
            if chosen:
                result = result[result[field].isin(chosen)]
        if search:
            searchable = [
                field for field in ("company", "role", "skills")
                if field in result
            ]
            if searchable:
                matches = pd.Series(False, index=result.index)
                for field in searchable:
                    matches |= result[field].astype("string").str.contains(
                        search, case=False, regex=False, na=False
                    )
                result = result.loc[matches]
    st.caption(f"Showing {len(result):,} of {len(df):,} records.")
    return result


def _outcome_donut(data, title="Placement outcome mix"):
    colors = {"Placed": COLORS[0], "Unplaced": COLORS[4]}
    fig = px.pie(
        data,
        names="Group",
        values="Students",
        hole=0.66,
        title=title,
        color="Group",
        color_discrete_map=colors,
    )
    placed = int(data.loc[data.Group.eq("Placed"), "Students"].sum())
    fig.update_traces(
        textposition="inside",
        textinfo="label+percent",
        textfont_size=13,
        sort=False,
        hovertemplate="%{label}: %{value:,} students (%{percent})<extra></extra>",
    )
    fig.add_annotation(
        x=0.5,
        y=0.5,
        text=f"<b>{placed:,}</b><br>placed",
        showarrow=False,
        font=dict(size=17, color="#E6EFF4"),
    )
    fig.update_layout(showlegend=True)
    return fig


def home(df, _version_id):
    header(
        "See beyond the placement headline",
        "A clear view of outcomes, pay and employers in the selected dataset.",
    )
    if df.empty:
        if st.button("Import data", use_container_width=True, type="primary"):
            st.session_state.nav = "Import Centre"
            st.rerun()
        st.subheader("Start with a placement dataset")
        st.write(
            "Import CSV or Excel records, review the column mapping, then inspect "
            "data quality before comparing outcomes."
        )
        empty_data()
        return
    actions = st.columns([1, 1, 3])
    if actions[0].button("Import data", use_container_width=True, type="primary"):
        st.session_state.nav = "Import Centre"
        st.rerun()
    if actions[1].button("Build report", use_container_width=True):
        st.session_state.nav = "Report Builder & History"
        st.rerun()
    metrics = az.metrics(df)
    source = (
        "Sample data"
        if df.source.notna().any()
        and df.source.dropna().astype(str).str.contains("Synthetic", case=False).any()
        else "Imported"
    )
    kpis([
        ("Records", metrics["records"], "Rows in the selected version"),
        ("Placed students", metrics["placed"], "Distinct IDs where available"),
        ("Median CTC", fmt(metrics["median"], " LPA"), "Individual CTC records"),
        ("Source", source, "Selected local dataset version"),
    ])
    outcomes = az.coverage(df).query("Group in ['Placed', 'Unplaced']")
    salary_data = az.ctc(df)
    left, right = st.columns([1.05, 1])
    with left:
        if outcomes.empty:
            st.info("No placed/unplaced outcomes are recorded.")
        else:
            chart(_outcome_donut(outcomes))
    with right:
        if salary_data.empty:
            st.info("No individual CTC records are available.")
        else:
            chart(_salary_histogram(
                salary_data,
                "CTC distribution by branch · LPA",
                group_by_branch=True,
            ))
    recruiter_col, trend_col = st.columns(2)
    with recruiter_col:
        chart(
            bar(
                az.grouped(df, "company").head(8),
                "company",
                "records",
                "Most-recorded recruiters",
            )
        )
    with trend_col:
        trend_data = az.trend(df)
        if not trend_data.empty and trend_data.placement_rate.notna().any():
            trend_data["year_label"] = trend_data.year.astype(int).astype(str)
            trend_fig = px.line(
                trend_data,
                x="year_label",
                y="placement_rate",
                markers=True,
                title="Eligible-student placement rate by year",
                labels={"year_label": "Placement year", "placement_rate": "Rate (%)"},
                color_discrete_sequence=COLORS,
            )
            trend_fig.update_xaxes(type="category")
            trend_fig.update_traces(
                mode="lines+markers+text",
                texttemplate="%{y:.0f}%",
                textposition="top center",
                line=dict(width=3),
                marker=dict(size=9),
            )
            chart(trend_fig)
        else:
            st.info("Year-over-year placement rates need year and eligibility data.")

def find_duplicate_upload(file_bytes: bytes) -> list[str]:
    """Find previously imported files with identical content."""
    if not file_bytes:
        return []

    uploaded_hash = hashlib.sha256(file_bytes).hexdigest()
    duplicates = []

    with db.connect() as con:
        sources = con.execute(
            """
            SELECT name, path
            FROM source_files
            WHERE is_synthetic = 0 AND path IS NOT NULL
            """
        ).fetchall()

    for source in sources:
        existing_path = db.ROOT / source["path"]

        if existing_path.is_file():
            existing_hash = hashlib.sha256(
                existing_path.read_bytes()
            ).hexdigest()

            if existing_hash == uploaded_hash:
                duplicates.append(source["name"])

    return duplicates


def import_centre():
    header("Import Placement Data","Preview, map and validate CSV or Excel records before creating a new dataset version.","IMPORT CENTRE")
    up=st.file_uploader("Choose CSV or Excel",type=["csv","xlsx","xls"])
    if st.button("Load demonstration data",help="Creates a persistent, clearly labelled synthetic dataset."):
        demo=ing.demo_data(); vid=services.import_dataset(demo,"synthetic_demo_placement_data",{},synthetic=True,notes="Synthetic demonstration data - not real outcomes.");st.success(f"Demonstration version {vid} saved.");st.rerun()
    if not up:return
    file_bytes = up.getvalue()
    duplicates = find_duplicate_upload(file_bytes)
    if duplicates:
        st.warning(
            "This file appears to have been imported before: "
            + ", ".join(duplicates)
            + ". Saving it will create another dataset version."
        )
    try: raw=ing.read_file(up)
    except (ValueError, UnicodeDecodeError, pd.errors.ParserError, ImportError) as exc: st.error(f"Could not read the uploaded file: {exc}");return
    st.dataframe(raw.head(12),use_container_width=True);suggested=ing.suggest_mapping(raw.columns)
    mapping={}
    with st.expander("Map columns",expanded=True):
        for source in raw.columns:
            options=["Ignore"]+ing.CANONICAL; default=suggested.get(str(source),"Ignore")
            mapping[str(source)]=st.selectbox(str(source),options,index=options.index(default),key=f"map_{up.name}_{source}")
    if st.button("Normalise, validate and save version",type="primary"):
        try: vid=services.import_dataset(raw,up.name,mapping,file_bytes=file_bytes,notes="Imported through Import Centre")
        except ValueError as exc: st.error(str(exc));return
        st.success(f"Saved version {vid}: {len(raw)} records. Review its validation notices before interpreting results.")
        st.rerun()

def dataset_studio(df, version_id):
    header("Dataset Studio","Inspect raw records, cleaning outcomes, validation notes, and persistent version history.","DATA MANAGEMENT")
    if df.empty: empty_data();return
    issues=db.issues_for(version_id);kpis([("Records",len(df),"No records are silently removed"),("Columns",len(df.columns),"Canonical fields"),("Validation notices",len(issues),"Review before interpreting"),("Version",version_id,"Persistent SQLite version")])
    tabs=st.tabs(["Clean records","Missing values","Duplicates","Validation","Corrections","Version history"])
    with tabs[0]: st.dataframe(df,use_container_width=True,height=340);st.download_button("Download cleaned CSV",df.to_csv(index=False),"placementlens_cleaned.csv","text/csv")
    with tabs[1]: st.dataframe(pd.DataFrame({"field":df.columns,"missing":df.isna().sum(),"coverage %":(1-df.isna().mean()).mul(100).round(1)}),use_container_width=True)
    with tabs[2]:
        identified=df[df.student_id.notna()&df.year.notna()]
        st.dataframe(identified[identified.duplicated(["student_id","year"],keep=False)],use_container_width=True)
    with tabs[3]: st.dataframe(issues if not issues.empty else pd.DataFrame({"status":["No recorded validation notices"]}),use_container_width=True)
    with tabs[4]:
        st.markdown("<div class='panel'><b>Create a corrected child version</b><div class='muted'>Choose an explicit, reversible correction. The current version remains unchanged.</div></div>",unsafe_allow_html=True)
        action=st.selectbox("Correction",services.CORRECTIONS,key="correction_action")
        if st.button("Preview correction"):
            try: corrected=services.corrected_dataset(df,action)
            except ValueError as exc: st.error(str(exc));return
            st.session_state["corrected_preview"]={"version_id":version_id,"action":action,"data":corrected}
        preview=st.session_state.get("corrected_preview")
        if preview and (preview["version_id"]!=version_id or preview["action"]!=action):
            del st.session_state["corrected_preview"]
            preview=None
        if preview:
            corrected=preview["data"]
            st.info(f"Preview: {len(df)-len(corrected)} row difference. Nothing has been saved yet.")
            st.dataframe(corrected.head(20),use_container_width=True)
            if st.button("Save corrected version",type="primary"):
                try: new_id=services.save_corrected_dataset(df,version_id,action)
                except ValueError as exc: st.error(str(exc));return
                del st.session_state["corrected_preview"]
                st.success(f"Saved immutable corrected version {new_id}.")
                st.rerun()
    with tabs[5]: st.dataframe(db.versions(),use_container_width=True)

def _group_metrics(data, field):
    rows = []
    if field not in data:
        return pd.DataFrame()
    for label, group in data.dropna(subset=[field]).groupby(field, sort=False):
        summary = az.metrics(group)
        rows.append({
            field: label,
            "records": len(group),
            "placed": summary["placed"],
            "eligible": summary["eligible"],
            "placement_rate": summary["placement_rate"],
            "median_ctc": summary["median"],
            "offers": summary["offers"],
            "recruiters": summary["recruiters"],
        })
    return pd.DataFrame(rows).sort_values(
        "records", ascending=False, kind="stable"
    ).reset_index(drop=True)


def _salary_histogram(data, title="CTC distribution · LPA", group_by_branch=False):
    fig = px.histogram(
        data,
        x="salary_lpa",
        color=(
            "branch"
            if group_by_branch and "branch" in data and data.branch.notna().any()
            else None
        ),
        barmode="group",
        opacity=0.9,
        nbins=min(14, max(6, int(len(data) ** 0.5))),
        title=title,
        labels={
            "salary_lpa": "Annual CTC (LPA)",
            "count": "CTC records",
            "branch": "Branch",
        },
        color_discrete_sequence=COLORS,
    )
    fig.update_layout(bargap=0.12)
    if not data.empty:
        median = float(data.salary_lpa.median())
        fig.add_vline(
            x=median,
            line_dash="dash",
            line_color=COLORS[3],
            annotation_text=f"Median {median:.1f}",
            annotation_position="top right",
        )
    return fig


def overview(df, version_id):
    header(
        "Placement Overview",
        "Explore outcomes, salary distribution and hiring by branch, company and role.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    metrics = az.metrics(data)
    kpis([
        ("Placed students", metrics["placed"], "Distinct IDs where available"),
        ("Placement rate", fmt(metrics["placement_rate"], "%"), "Eligible population only"),
        ("Median CTC", fmt(metrics["median"], " LPA"), "Individual CTC records"),
        ("Recruiters", metrics["recruiters"], "Unique company labels"),
    ])
    tabs = st.tabs(["Overview", "Branches", "Recruiters", "Roles"])
    with tabs[0]:
        outcomes = az.coverage(data)
        outcomes = outcomes.loc[outcomes.Group.isin(["Placed", "Unplaced"])]
        salaries = az.ctc(data)
        outcome_col, salary_col = st.columns([1, 1.15])
        with outcome_col:
            if outcomes.empty:
                st.info("No placed or unplaced outcomes are recorded.")
            else:
                chart(_outcome_donut(outcomes))
        with salary_col:
            if salaries.empty:
                st.info("No individual CTC records are available.")
            else:
                chart(_salary_histogram(salaries, group_by_branch=True))
        yearly = az.trend(data)
        if not yearly.empty and yearly["median"].notna().any():
            yearly["year_label"] = yearly.year.astype(int).astype(str)
            trend_fig = px.line(
                yearly,
                x="year_label",
                y="median",
                markers=True,
                title="Median CTC by placement year",
                labels={"year_label": "Placement year", "median": "Median CTC (LPA)"},
                color_discrete_sequence=[COLORS[1]],
            )
            trend_fig.update_xaxes(type="category")
            chart(trend_fig)
    with tabs[1]:
        branches = _group_metrics(data, "branch")
        if branches.empty:
            st.info("No branch labels are recorded.")
        else:
            left, right = st.columns(2)
            with left:
                population = branches[["branch", "eligible", "placed"]].rename(
                    columns={
                        "eligible": "Eligible students",
                        "placed": "Placed students",
                    }
                ).melt(
                    id_vars="branch",
                    var_name="Population",
                    value_name="Students",
                ).dropna(subset=["Students"])
                if population.Population.nunique() > 1:
                    population_fig = px.bar(
                        population,
                        x="branch",
                        y="Students",
                        color="Population",
                        barmode="group",
                        title="Eligible and placed students by branch",
                        labels={"branch": "Branch"},
                        color_discrete_map={
                            "Eligible students": COLORS[1],
                            "Placed students": COLORS[0],
                        },
                        category_orders={"branch": branches.branch.tolist()},
                    )
                    population_fig.update_traces(
                        texttemplate="%{y:,.0f}",
                        textposition="outside",
                        cliponaxis=False,
                    )
                    chart(population_fig)
                else:
                    chart(bar(
                        branches,
                        "branch",
                        "placed",
                        "Placed students by branch",
                    ))
            with right:
                available_rates = branches.dropna(subset=["placement_rate"])
                if available_rates.empty:
                    st.info("Branch placement rates need known eligible-student counts.")
                else:
                    chart(bar(
                        available_rates,
                        "branch",
                        "placement_rate",
                        "Placement rate by branch",
                        value_suffix="%",
                    ))
            st.dataframe(
                branches.rename(columns={
                    "branch": "Branch",
                    "placed": "Placed students",
                    "eligible": "Eligible students",
                    "placement_rate": "Placement rate (%)",
                    "median_ctc": "Median CTC (LPA)",
                    "offers": "Offers",
                    "recruiters": "Recruiters",
                }),
                use_container_width=True,
                hide_index=True,
            )
    with tabs[2]:
        recruiters = az.grouped(data, "company")
        if recruiters.empty:
            st.info("No placed records include a company name.")
        else:
            metric_labels = {
                "Placement records": "records",
                "Reported offers": "offers",
                "Median CTC (LPA)": "median",
            }
            metric_label = st.selectbox(
                "Rank recruiters by",
                list(metric_labels),
                key=f"overview-recruiter-rank-{version_id}",
            )
            metric_column = metric_labels[metric_label]
            ranked = recruiters.dropna(subset=[metric_column]).sort_values(
                metric_column, ascending=False, kind="stable"
            )
            chart(bar(
                ranked.head(12),
                "company",
                metric_column,
                f"Top recruiters · {metric_label.lower()}",
            ))
            st.dataframe(
                ranked.head(20).rename(columns={
                    "company": "Company",
                    "records": "Placement records",
                    "offers": "Reported offers",
                    "median": "Median CTC (LPA)",
                    "average": "Average CTC (LPA)",
                }),
                use_container_width=True,
                hide_index=True,
            )
    with tabs[3]:
        roles = az.grouped(data, "role")
        if roles.empty:
            st.info("No placed records include a role label.")
        else:
            chart(bar(roles.head(12), "role", "records", "Most-recorded roles"))
            st.dataframe(
                roles.head(25).rename(columns={
                    "role": "Role",
                    "records": "Placement records",
                    "offers": "Reported offers",
                    "median": "Median CTC (LPA)",
                    "average": "Average CTC (LPA)",
                }),
                use_container_width=True,
                hide_index=True,
            )

def salary(df, version_id):
    header(
        "Salary Reality Check",
        "See the full spread of individual CTC records, with branch comparisons and flagged outliers.",
    )
    if df.empty:
        empty_data()
        return
    data = az.ctc(filters(df, version_id))
    if data.empty:
        st.info("No placed individual records with CTC salary are available for this selection.")
        return
    salaries = pd.to_numeric(data.salary_lpa, errors="coerce").dropna()
    median = salaries.median()
    lower, upper = salaries.quantile([0.25, 0.75])
    outlier_rows = az.outliers(data)
    kpis([
        ("CTC records", len(salaries), "Individual placed records"),
        ("Median CTC", fmt(median, " LPA"), "50th percentile"),
        ("Middle 50%", f"{lower:.1f}–{upper:.1f} LPA", "25th to 75th percentile"),
        ("Flagged outliers", len(outlier_rows), "IQR rule; retained in charts"),
    ])
    tabs = st.tabs(["Distribution", "Branch comparison", "Outliers"])
    with tabs[0]:
        compare_branches = st.checkbox(
            "Separate salary distributions by branch",
            value=True,
            key=f"salary-branch-breakdown-{version_id}",
        )
        chart(_salary_histogram(
            data,
            group_by_branch=compare_branches,
        ))
        st.caption("Salary values are in LPA. Outliers remain visible in every view.")
    with tabs[1]:
        branch_data = az.grouped(data, "branch")
        if branch_data.empty:
            st.info("No branch labels are recorded for these CTC rows.")
        else:
            left, right = st.columns(2)
            with left:
                chart(bar(
                    branch_data,
                    "branch",
                    "median",
                    "Median CTC by branch",
                    value_suffix=" LPA",
                ))
            with right:
                box_fig = px.box(
                    data.dropna(subset=["branch"]),
                    x="branch",
                    y="salary_lpa",
                    color="branch",
                    color_discrete_sequence=COLORS,
                    points="outliers",
                    title="Salary spread by branch",
                    labels={
                        "branch": "Branch",
                        "salary_lpa": "Annual CTC (LPA)",
                    },
                )
                box_fig.update_layout(showlegend=False)
                chart(box_fig)
            st.dataframe(
                branch_data.rename(columns={
                    "branch": "Branch",
                    "records": "CTC records",
                    "median": "Median CTC (LPA)",
                    "average": "Average CTC (LPA)",
                })[["Branch", "CTC records", "Median CTC (LPA)", "Average CTC (LPA)"]],
                use_container_width=True,
                hide_index=True,
            )
    with tabs[2]:
        if outlier_rows.empty:
            st.success("No records fall outside the 1.5×IQR review range.")
        else:
            st.dataframe(
                outlier_rows[["student_id", "company", "role", "salary_lpa", "salary_type"]],
                use_container_width=True,
                hide_index=True,
            )
            st.caption("Flagged for review only; values are not removed or altered.")


def coverage_page(df, version_id):
    header(
        "Placement Coverage",
        "Separate student outcomes from eligibility, registration and offer counts.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    metrics = az.metrics(data)
    population = az.coverage(data).set_index("Group")["Students"]
    eligible = population.get("Eligible", None)
    kpis([
        ("Eligible students", "Unavailable" if eligible is None else int(eligible), "Distinct students where identified"),
        ("Placed students", metrics["placed"], "Not the same as offers"),
        ("Placement rate", fmt(metrics["placement_rate"], "%"), "Placed / eligible only"),
        ("Offers", fmt(metrics["offers"]), "Reported offer count"),
    ])
    tabs = st.tabs(["Outcomes", "Participation"])
    with tabs[0]:
        outcomes = az.coverage(data)
        outcomes = outcomes.loc[outcomes.Group.isin(["Placed", "Unplaced"])]
        left, right = st.columns(2)
        with left:
            if outcomes.empty:
                st.info("No placement outcomes are recorded.")
            else:
                chart(_outcome_donut(outcomes))
        with right:
            branch_status = data.loc[
                data.status.isin(["Placed", "Unplaced"]) & data.branch.notna()
            ]
            branch_status = (
                branch_status.groupby(["branch", "status"], observed=True)
                .size()
                .reset_index(name="records")
            )
            if branch_status.empty:
                st.info("Branch outcome details are unavailable.")
            else:
                branch_status["share"] = (
                    branch_status["records"]
                    / branch_status.groupby("branch")["records"].transform("sum")
                    * 100
                )
                status_fig = px.bar(
                    branch_status,
                    x="branch",
                    y="share",
                    color="status",
                    custom_data=["records"],
                    barmode="stack",
                    title="Outcome mix within each branch",
                    labels={
                        "branch": "Branch",
                        "share": "Share of records (%)",
                        "status": "Outcome",
                    },
                    color_discrete_map={
                        "Placed": COLORS[0],
                        "Unplaced": COLORS[4],
                    },
                )
                status_fig.update_traces(
                    texttemplate="%{y:.0f}%",
                    textposition="inside",
                    hovertemplate=(
                        "%{x}<br>%{fullData.name}: %{y:.1f}%"
                        "<br>Records: %{customdata[0]}<extra></extra>"
                    ),
                )
                status_fig.update_yaxes(range=[0, 100], ticksuffix="%")
                chart(status_fig)
    with tabs[1]:
        participation = az.coverage(data)
        st.dataframe(
            participation.rename(columns={
                "Group": "Population",
                "Students": "Distinct students",
            }),
            use_container_width=True,
            hide_index=True,
        )
        st.caption(
            "Eligibility, registration and opted-out groups can overlap; they are "
            "not stacked into a single funnel."
        )

def recruiter(df, version_id):
    header(
        "Recruiter Intelligence",
        "Rank hiring companies and inspect repeat activity without mixing offers with students.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    recruiters = az.grouped(data, "company")
    metrics = az.metrics(data)
    top = recruiters.iloc[0].company if not recruiters.empty else "Unavailable"
    kpis([
        ("Companies", len(recruiters), "Unique recorded company names"),
        ("Placement records", int(recruiters.records.sum()) if not recruiters.empty else 0, "Placed rows with a company"),
        ("Reported offers", fmt(metrics["offers"]), "Can exceed placed students"),
        ("Top recruiter", top, "Ranked by placement records"),
    ])
    if recruiters.empty:
        st.info("No placed records include a company name.")
        return
    metric_columns = {
        "Placement records": "records",
        "Reported offers": "offers",
        "Median CTC (LPA)": "median",
    }
    metric_label = st.selectbox(
        "Rank companies by",
        list(metric_columns),
        key=f"recruiter-rank-{version_id}",
    )
    metric = metric_columns[metric_label]
    ranked = recruiters.dropna(subset=[metric]).sort_values(
        metric, ascending=False, kind="stable"
    )
    left, right = st.columns([1.1, 1])
    with left:
        chart(bar(
            ranked.head(12),
            "company",
            metric,
            f"Leading recruiters · {metric_label.lower()}",
        ))
    with right:
        st.dataframe(
            ranked.head(20).rename(columns={
                "company": "Company",
                "records": "Placement records",
                "offers": "Reported offers",
                "median": "Median CTC (LPA)",
                "average": "Average CTC (LPA)",
            }),
            use_container_width=True,
            hide_index=True,
        )
    years = data.year.dropna().unique().tolist() if "year" in data else []
    if years:
        companies = recruiters.head(8).company.tolist()
        activity = data.loc[
            data.company.isin(companies) & data.year.notna()
            & data.status.eq("Placed")
        ]
        if not activity.empty:
            matrix = (
                activity.groupby(["company", "year"], observed=True)
                .size()
                .unstack("year", fill_value=0)
                .reindex(index=companies, columns=sorted(years), fill_value=0)
            )
            heatmap = px.imshow(
                matrix,
                aspect="auto",
                text_auto=True,
                color_continuous_scale=["#102330", COLORS[0]],
                title="Repeat hiring by year · top 8 recruiters",
                labels={"x": "Placement year", "y": "Company", "color": "Records"},
            )
            chart(heatmap, height=max(300, 30 * len(companies) + 115))
    else:
        st.caption("Add placement years to inspect recruiter activity over time.")

def company(df, version_id):
    header(
        "Company Insights",
        "Inspect role mix, branch coverage and CTC records for an employer in this dataset.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    choices = sorted(data.company.dropna().unique(), key=str.casefold)
    if not choices:
        st.info("No company names are available in the selected records.")
        return
    company_name = st.selectbox(
        "Company",
        choices,
        key=f"company-selection-{version_id}",
    )
    placed = data.loc[
        data.company.eq(company_name) & data.status.eq("Placed")
    ]
    metrics = az.metrics(placed)
    kpis([
        ("Placement records", len(placed), "Recorded placed rows"),
        ("Median CTC", fmt(metrics["median"], " LPA"), "Individual CTC records"),
        ("Roles", placed.role.nunique(), "Distinct role labels"),
        ("Branches", placed.branch.nunique(), "Distinct branch labels"),
    ])
    roles = az.grouped(placed, "role")
    salaries = az.ctc(placed)
    left, right = st.columns(2)
    with left:
        chart(bar(roles.head(12), "role", "records", "Roles recorded"))
    with right:
        if salaries.empty:
            st.info("No individual CTC records are available for this company.")
        else:
            box_fig = px.box(
                salaries.dropna(subset=["branch"]),
                x="branch",
                y="salary_lpa",
                color="branch",
                color_discrete_sequence=COLORS,
                points="outliers",
                title="CTC spread by branch",
                labels={"branch": "Branch", "salary_lpa": "Annual CTC (LPA)"},
            )
            box_fig.update_layout(showlegend=False)
            chart(box_fig)
    by_year = placed.dropna(subset=["year"])
    if not by_year.empty:
        yearly = (
            by_year.groupby("year", observed=True)
            .size()
            .reset_index(name="records")
        )
        yearly["year_label"] = yearly.year.astype(int).astype(str)
        yearly_fig = px.bar(
            yearly,
            x="year_label",
            y="records",
            title=f"{company_name} · placement records by year",
            labels={"year_label": "Placement year", "records": "Placement records"},
            color_discrete_sequence=[COLORS[1]],
        )
        yearly_fig.update_xaxes(type="category")
        chart(yearly_fig)

def role(df, version_id):
    header(
        "Role Explorer",
        "Compare recorded hiring companies, salary ranges and reported skills for a role.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    choices = sorted(data.role.dropna().unique(), key=str.casefold)
    if not choices:
        st.info("No role labels are available in the selected records.")
        return
    selected_role = st.selectbox(
        "Role",
        choices,
        key=f"role-selection-{version_id}",
    )
    placed = data.loc[
        data.role.eq(selected_role) & data.status.eq("Placed")
    ]
    metrics = az.metrics(placed)
    kpis([
        ("Placement records", len(placed), "Rows with this recorded role"),
        ("Median CTC", fmt(metrics["median"], " LPA"), "Individual CTC records"),
        ("Companies", placed.company.nunique(), "Recorded employers"),
        ("Cities", placed.city.nunique(), "Recorded locations"),
    ])
    left, right = st.columns(2)
    with left:
        chart(bar(
            az.grouped(placed, "company").head(12),
            "company",
            "records",
            "Companies recording this role",
        ))
    with right:
        salaries = az.ctc(placed)
        if salaries.empty:
            st.info("No individual CTC records are available for this role.")
        else:
            chart(_salary_histogram(salaries, f"{selected_role} · CTC distribution"))
    observed_skills = sorted({
        skill.strip()
        for value in placed.skills.dropna()
        for skill in str(value).split(",")
        if skill.strip()
    }, key=str.casefold)
    if observed_skills:
        st.subheader("Skills appearing in these records")
        st.write(" · ".join(observed_skills))
    else:
        st.info("No skills are attached to the selected role's records.")

def locations(df, version_id):
    header(
        "Location Insights",
        "Compare recorded hiring locations and salaries without inferring coordinates or missing countries.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    placed = data.loc[data.status.eq("Placed")]
    cities = az.grouped(placed, "city")
    countries = az.grouped(placed, "country")
    international = (
        placed.country.notna()
        & placed.country.astype("string").str.casefold().ne("india")
    ).sum()
    kpis([
        ("Cities", placed.city.nunique(), "Source-reported labels"),
        ("Countries", placed.country.nunique(), "Source-reported labels"),
        ("Non-India records", int(international), "Known country values only"),
        ("Top city", cities.iloc[0].city if not cities.empty else "Unavailable", "By placement records"),
    ])
    left, right = st.columns(2)
    with left:
        chart(bar(cities.head(12), "city", "records", "Placement records by city"))
    with right:
        top_cities = cities.head(8).city.tolist()
        city_salaries = az.ctc(placed)
        city_salaries = city_salaries.loc[
            city_salaries.city.isin(top_cities)
        ].dropna(subset=["city"])
        if city_salaries.empty:
            st.info("No individual CTC records are available by city.")
        else:
            city_fig = px.box(
                city_salaries,
                x="salary_lpa",
                y="city",
                color="city",
                points="outliers",
                title="CTC range across the eight largest cities",
                labels={
                    "salary_lpa": "Annual CTC (LPA)",
                    "city": "City",
                },
                color_discrete_sequence=COLORS,
                category_orders={"city": list(reversed(top_cities))},
            )
            city_fig.update_layout(showlegend=False)
            chart(city_fig, height=max(360, 32 * len(top_cities) + 115))
    if not countries.empty:
        st.dataframe(
            countries.rename(columns={
                "country": "Country",
                "records": "Placement records",
                "offers": "Reported offers",
                "median": "Median CTC (LPA)",
            }),
            use_container_width=True,
            hide_index=True,
        )


def skills(df, version_id):
    header(
        "Skill & Course Recommendations",
        "Review skills reported in placement records and inspect the roles and employers attached to them.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, version_id)
    placed = data.loc[data.status.eq("Placed") & data.skills.notna()]
    rows = []
    for record in placed.itertuples(index=False):
        skill_names = dict.fromkeys(
            skill.strip()
            for skill in str(record.skills).split(",")
            if skill.strip()
        )
        salary = (
            record.salary_lpa
            if str(record.salary_type).strip().casefold() == "ctc"
            else pd.NA
        )
        for skill in skill_names:
            rows.append({
                "skill": skill,
                "salary_lpa": salary,
                "role": record.role,
                "company": record.company,
            })
    skills_data = pd.DataFrame(rows)
    if skills_data.empty:
        st.info("No skills are attached to placed records in this selection.")
        return
    summary = (
        skills_data.groupby("skill", sort=False)
        .agg(
            mentions=("skill", "size"),
            ctc_records=("salary_lpa", "count"),
            median_ctc=("salary_lpa", "median"),
        )
        .reset_index()
        .sort_values("mentions", ascending=False, kind="stable")
    )
    paid = summary.dropna(subset=["median_ctc"])
    best_paid = (
        paid.sort_values("median_ctc", ascending=False).iloc[0].skill
        if not paid.empty
        else "Unavailable"
    )
    kpis([
        ("Observed skills", len(summary), "Distinct source labels"),
        ("Most mentioned", summary.iloc[0].skill, "Placement records"),
        ("Highest median CTC", best_paid, "CTC records only"),
        ("Records reviewed", len(placed), "Placed rows with skills"),
    ])
    left, right = st.columns([1.1, 1])
    with left:
        chart(bar(summary.head(12), "skill", "mentions", "Most-mentioned skills"))
    with right:
        known_roles = skills_data.role.dropna()
        if known_roles.empty:
            st.info("Role labels are needed to compare skill demand by role.")
        else:
            skill_order = summary.head(8).skill.tolist()
            role_order = known_roles.value_counts().head(8).index.tolist()
            matrix = pd.crosstab(skills_data.skill, skills_data.role)
            matrix = matrix.reindex(
                index=skill_order,
                columns=role_order,
                fill_value=0,
            )
            heatmap = px.imshow(
                matrix,
                aspect="auto",
                text_auto=True,
                color_continuous_scale=["#102330", COLORS[0]],
                title="Skill mentions across the most-recorded roles",
                labels={"x": "Role", "y": "Skill", "color": "Records"},
            )
            chart(heatmap, height=390)
    st.dataframe(
        summary.head(20).rename(columns={
            "skill": "Skill",
            "mentions": "Placement records",
            "ctc_records": "CTC records",
            "median_ctc": "Median CTC (LPA)",
        }),
        use_container_width=True,
        hide_index=True,
    )
    skill = st.selectbox(
        "Inspect a skill",
        summary.skill.tolist(),
        key=f"skill-selection-{version_id}",
    )
    if skill is None:
        return
    selected = skills_data.loc[skills_data.skill.eq(skill)]
    roles = (
        selected.dropna(subset=["role"])
        .groupby("role", sort=False)
        .size()
        .reset_index(name="records")
        .sort_values("records", ascending=False, kind="stable")
    )
    companies = (
        selected.dropna(subset=["company"])
        .groupby("company", sort=False)
        .size()
        .reset_index(name="records")
        .sort_values("records", ascending=False, kind="stable")
    )
    role_col, company_col = st.columns(2)
    with role_col:
        chart(bar(roles.head(8), "role", "records", f"Roles reporting {skill}"))
    with company_col:
        chart(bar(companies.head(8), "company", "records", f"Companies reporting {skill}"))
    st.caption(
        "Skill counts reflect records, not unique students. Associations are descriptive, "
        "not course recommendations or salary forecasts."
    )

def comparator(df, version_id):
    header(
        "Institution Comparator",
        "Compare compatible outcomes within the selected dataset version.",
    )
    if df.empty:
        empty_data()
        return
    options = sorted(df.institution.dropna().unique(), key=str.casefold)
    chosen = st.multiselect(
        "Institutions · up to four",
        options,
        default=options[:min(4, len(options))],
        max_selections=4,
        key=f"institution-compare-{version_id}",
    )
    records = []
    for name in chosen:
        metrics = az.metrics(df.loc[df.institution.eq(name)])
        records.append({
            "institution": name,
            "placement_rate": metrics["placement_rate"],
            "median_ctc": metrics["median"],
            "recruiters": metrics["recruiters"],
            "placed_students": metrics["placed"],
            "eligible_students": metrics["eligible"],
        })
    comparison = pd.DataFrame(records)
    if comparison.empty:
        st.info("Select at least one institution to compare.")
        return
    st.dataframe(
        comparison.rename(columns={
            "institution": "Institution",
            "placement_rate": "Placement rate (%)",
            "median_ctc": "Median CTC (LPA)",
            "recruiters": "Recruiters",
            "placed_students": "Placed students",
            "eligible_students": "Eligible students",
        }),
        use_container_width=True,
        hide_index=True,
    )
    median_col, rate_col = st.columns(2)
    with median_col:
        chart(bar(
            comparison,
            "institution",
            "median_ctc",
            "Median CTC · comparable individual records",
            value_suffix=" LPA",
        ))
    with rate_col:
        rates = comparison.dropna(subset=["placement_rate"])
        if rates.empty:
            st.info("Placement-rate comparison needs known eligible-student counts.")
        else:
            chart(bar(
                rates,
                "institution",
                "placement_rate",
                "Placement rate · eligible population only",
                value_suffix="%",
            ))
    if len(chosen) == 1:
        st.caption("Add more institutions to make a side-by-side comparison.")
    st.caption("Blank metrics mean the selected source does not support a compatible calculation.")

def trends(df, _version_id):
    header(
        "Trends & Stability",
        "Review recorded year-over-year movement. No unsupported forecasts are generated.",
    )
    if df.empty:
        empty_data()
        return
    data = filters(df, _version_id)
    trend_data = az.trend(data)
    if trend_data.empty:
        st.info("A placement year is needed to inspect historical trends.")
        return
    trend_data["year_label"] = trend_data.year.astype(int).astype(str)
    latest = trend_data.iloc[-1]
    kpis([
        ("Years recorded", len(trend_data), "Comparable year groups"),
        ("Latest placement rate", fmt(latest.placement_rate, "%"), "Eligible population only"),
        ("Latest median CTC", fmt(latest["median"], " LPA"), "Individual CTC records"),
        ("Latest recruiters", fmt(latest.recruiters), "Unique recorded companies"),
    ])
    tabs = st.tabs(["Placement rate", "Median CTC", "Hiring activity"])
    with tabs[0]:
        values = trend_data.dropna(subset=["placement_rate"])
        if values.empty:
            st.info("Placement rates need known eligible-student counts.")
        else:
            fig = px.line(
                values,
                x="year_label",
                y="placement_rate",
                markers=True,
                title="Placed students as a share of eligible students",
                labels={"year_label": "Placement year", "placement_rate": "Placement rate (%)"},
                color_discrete_sequence=[COLORS[0]],
            )
            fig.update_yaxes(ticksuffix="%")
            fig.update_xaxes(type="category")
            chart(fig)
    with tabs[1]:
        values = trend_data.dropna(subset=["median"])
        if values.empty:
            st.info("No individual CTC records are available by year.")
        else:
            fig = px.line(
                values,
                x="year_label",
                y="median",
                markers=True,
                title="Median individual CTC",
                labels={"year_label": "Placement year", "median": "Median CTC (LPA)"},
                color_discrete_sequence=[COLORS[1]],
            )
            fig.update_xaxes(type="category")
            chart(fig)
    with tabs[2]:
        activity = trend_data.melt(
            id_vars=["year_label"],
            value_vars=["recruiters", "offers"],
            var_name="measure",
            value_name="count",
        )
        activity["measure"] = activity["measure"].map({
            "recruiters": "Recruiters",
            "offers": "Reported offers",
        })
        fig = px.line(
            activity,
            x="year_label",
            y="count",
            color="measure",
            markers=True,
            title="Recruiters and reported offers",
            labels={
                "year_label": "Placement year",
                "count": "Count",
                "measure": "Measure",
            },
            color_discrete_map={
                "Recruiters": COLORS[2],
                "Reported offers": COLORS[3],
            },
        )
        fig.update_xaxes(type="category")
        chart(fig)

def evidence_page(df, version_id):
    header(
        "Evidence & Data Quality",
        "See which fields support an analysis, which are missing and what validation flagged.",
    )
    if df.empty:
        empty_data()
        return
    evidence = az.evidence(df)
    issues = db.issues_for(version_id)
    source = (
        str(df.source.dropna().iloc[0])
        if df.source.notna().any()
        else "Unavailable"
    )
    kpis([
        ("Records", len(df), "Selected dataset version"),
        ("Average coverage", f"{evidence.coverage.mean():.1f}%", "Analytical fields shown"),
        ("Validation notices", len(issues), "Not silently repaired"),
        ("Source label", source, "As recorded in the source"),
    ])
    chart(bar(
        evidence,
        "field",
        "coverage",
        "Field completeness",
        value_suffix="%",
    ))
    completeness_col, issues_col = st.columns(2)
    with completeness_col:
        st.dataframe(
            evidence.rename(columns={
                "field": "Field",
                "coverage": "Coverage (%)",
                "missing": "Missing records",
                "records": "Records",
            }),
            use_container_width=True,
            hide_index=True,
        )
    with issues_col:
        st.dataframe(
            issues if not issues.empty else pd.DataFrame({"status": ["No notices recorded"]}),
            use_container_width=True,
            hide_index=True,
        )
    claims=db.source_claims(version_id)
    with st.expander("Source register and verification notes",expanded=True):
        st.dataframe(claims if not claims.empty else pd.DataFrame({"status":["No source claims logged for this version yet."]}),use_container_width=True)
        x,y,z=st.columns([1,2,1]);field=x.selectbox("Field",list(df.columns));note=y.text_input("Evidence note",placeholder="e.g. Official placement report, page 12");reliability=z.selectbox("Reliability",["Unverified","Reported","Verified","Conflicting"])
        if field is None:
            st.info("No fields are available for a source claim.")
            return
        if st.button("Add source claim",type="primary"):
            if note.strip(): db.add_source_claim(version_id,field,note.strip(),reliability);st.success("Source claim added.");st.rerun()
            else: st.error("Add a short evidence note before saving.")
    st.markdown("**Methodology:** calculations use the selected persisted version. Missing values stay missing; CTC is not mixed with other compensation types; outliers are shown, not removed.")

def reports(df, version_id):
    header("Report Builder & History","Create a local evidence-labelled PDF or download the selected data as CSV.","REPORTS")
    if df.empty:empty_data();return
    title=st.text_input("Report title","PlacementLens evidence report")
    sections=st.multiselect("Include report sections",reporting.REPORT_SECTIONS,default=list(reporting.REPORT_SECTIONS))
    a,b=st.columns(2)
    if a.button("Generate PDF report",use_container_width=True,type="primary"):
        try:
            path=reporting.report_pdf(df,version_id,title,sections);db.log_report(version_id,title,str(path),"PDF");st.success("Evidence report created and saved to local history.");st.download_button("Download report",path.read_bytes(),path.name,"application/pdf")
        except (RuntimeError,ValueError,OSError) as exc: st.error(f"Could not create or save the PDF report: {exc}")
    b.download_button("Download selected CSV",df.to_csv(index=False),"placementlens_export.csv","text/csv",use_container_width=True)
    history=db.report_history()
    st.subheader("Report history")
    if history.empty:
        st.info("No saved reports yet.")
    else:
        st.dataframe(history.drop(columns=["path"]),use_container_width=True)
        options=list(range(len(history)))
        selected=st.selectbox("Saved report",options,format_func=lambda index: f"{history.iloc[index]['name']} · {history.iloc[index].created_at}")
        report_path=Path(history.iloc[selected].path)
        if report_path.is_file():
            st.download_button("Download saved report",report_path.read_bytes(),report_path.name,"application/pdf")
        else:
            st.warning("The report is in history, but its file is no longer available on this device.")

def settings(_df, _version_id):
    header("Settings & Methodology","Set the page opened for a new workspace session and review metric definitions.","SYSTEM")
    preferences=db.preferences()
    views=["Home","Placement Overview","Dataset Studio","Evidence & Data Quality"]
    current=preferences.get("default_view","Home")
    default_view=st.selectbox("Default landing page",views,index=views.index(current) if current in views else 0)
    if st.button("Save workspace preferences",type="primary"):
        db.save_preferences({"default_view":default_view})
        st.success(f"New workspace sessions will open {default_view}.")
    st.subheader("Metric definitions")
    st.markdown("- **Placement rate:** eligible students with a recorded placement divided by the eligible population.\n- **Median CTC:** midpoint of individual CTC records; no aggregate salary is converted into records.\n- **Offers:** a count of offers and never a substitute for placed students.\n- **Comparisons:** blank/unavailable values mean the source does not support a compatible calculation.")
    st.subheader("Limitations")
    st.write("This local analytical tool depends on imported evidence. It is not an official ranking, accreditation system, or forecasting service.")
