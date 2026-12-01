"""Run with: streamlit run app.py."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from placementlens import database as db
from placementlens import pages
from placementlens.ui import style

NAV_GROUPS = {
    "Overview": [
        "Home",
        "Placement Overview",
        "Salary Reality Check",
        "Placement Coverage",
        "Trends & Stability",
    ],
    "Explore": [
        "Recruiter Intelligence",
        "Company Insights",
        "Role Explorer",
        "Location Insights",
        "Skill & Course Recommendations",
        "Institution Comparator",
    ],
    "Data": [
        "Import Centre",
        "Dataset Studio",
        "Evidence & Data Quality",
    ],
    "Reports & settings": [
        "Report Builder & History",
        "Settings & Methodology",
    ],
}
NAV = [page for group_pages in NAV_GROUPS.values() for page in group_pages]
PAGE_GROUP = {
    page: group
    for group, group_pages in NAV_GROUPS.items()
    for page in group_pages
}

PAGE_ROUTES = {
    "Home": pages.home,
    "Import Centre": lambda _data, _version_id: pages.import_centre(),
    "Dataset Studio": pages.dataset_studio,
    "Placement Overview": pages.overview,
    "Salary Reality Check": pages.salary,
    "Placement Coverage": pages.coverage_page,
    "Recruiter Intelligence": pages.recruiter,
    "Company Insights": pages.company,
    "Role Explorer": pages.role,
    "Location Insights": pages.locations,
    "Skill & Course Recommendations": pages.skills,
    "Institution Comparator": pages.comparator,
    "Trends & Stability": pages.trends,
    "Evidence & Data Quality": pages.evidence_page,
    "Report Builder & History": pages.reports,
    "Settings & Methodology": pages.settings,
}


def select_group_page() -> None:
    """Restore the last page used in the newly selected navigation section."""
    group = st.session_state.nav_group
    saved_page = st.session_state.get(f"nav_page_{group}")
    st.session_state.nav = (
        saved_page if saved_page in NAV_GROUPS[group] else NAV_GROUPS[group][0]
    )


style()
db.initialise()
preferences = db.preferences()

with st.sidebar:
    st.image("assets/placementlens-mark.png", width=58)
    st.markdown("**PlacementLens**")
    st.caption("PLACEMENT INSIGHTS")

    if "nav" not in st.session_state:
        default_view = preferences.get("default_view", "Home")
        st.session_state.nav = default_view if default_view in NAV else "Home"

    selected_group = PAGE_GROUP.get(st.session_state.nav, "Overview")
    if "nav_group" not in st.session_state:
        st.session_state.nav_group = selected_group
        st.session_state[f"nav_page_{selected_group}"] = st.session_state.nav
    elif st.session_state.nav_group != selected_group:
        st.session_state.nav_group = selected_group
        st.session_state[f"nav_page_{selected_group}"] = st.session_state.nav

    group = st.radio(
        "Section",
        list(NAV_GROUPS),
        key="nav_group",
        on_change=select_group_page,
    )
    pages_in_group = NAV_GROUPS[group]
    page_key = f"nav_page_{group}"
    if st.session_state.get(page_key) not in pages_in_group:
        st.session_state[page_key] = pages_in_group[0]

    choice = st.selectbox("Page", pages_in_group, key=page_key)
    st.session_state.nav = choice

    versions = db.versions()
    if not versions.empty:
        version_ids = versions.id.astype(int).tolist()
        labels = [
            f"Sample · {int(row.record_count):,} records"
            if bool(row.is_synthetic)
            else f"v{row.id} · {row.label}"
            for _, row in versions.iterrows()
        ]
        selected_index = st.selectbox(
            "Current dataset",
            range(len(version_ids)),
            format_func=lambda index: labels[index],
        )
        version_id = version_ids[selected_index]
        is_synthetic = bool(versions.iloc[selected_index].is_synthetic)
        if is_synthetic:
            st.markdown(
                "<div class='sidebar-demo'><strong>Sample dataset</strong>"
                "<span>Generated records, not real outcomes</span></div>",
                unsafe_allow_html=True,
            )
    else:
        version_id = None
        st.info("No dataset selected")

    st.caption("Local-first. Your data stays on this device.")

data = db.load_dataset(version_id) if version_id else pd.DataFrame()
PAGE_ROUTES[choice](data, version_id)
