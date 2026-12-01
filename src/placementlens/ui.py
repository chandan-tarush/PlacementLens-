"""Shared PlacementLens styling and chart presentation."""
from __future__ import annotations

from html import escape

import plotly.express as px
import pandas as pd
import streamlit as st

COLORS = ["#35D3C4", "#59A9FF", "#B394FF", "#FFB454", "#FF7D8B", "#83D693"]
BACKGROUND = "#08131D"
SURFACE = "#0E1D29"
BORDER = "#203746"
TEXT = "#E6EFF4"
MUTED = "#98ADBA"
ACCENT = COLORS[0]
SIDEBAR = "#07111A"


def style() -> None:
    """Configure the app-wide theme and reusable dashboard components."""
    st.set_page_config(
        page_title="PlacementLens",
        page_icon="assets/placementlens-mark.png",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        f"""<style>
        :root {{
            color-scheme: dark;
            --pl-bg: {BACKGROUND};
            --pl-surface: {SURFACE};
            --pl-border: {BORDER};
            --pl-text: {TEXT};
            --pl-muted: {MUTED};
            --pl-accent: {ACCENT};
            --pl-sidebar: {SIDEBAR};
        }}
        .stApp {{
            background: var(--pl-bg);
            color: var(--pl-text);
            font-family: "Aptos", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
        }}
        section[data-testid="stSidebar"] {{
            background: var(--pl-sidebar);
            border-right: 1px solid var(--pl-border);
        }}
        section[data-testid="stSidebar"] {{
            width: 260px !important;
            min-width: 260px !important;
            max-width: 260px !important;
        }}
        section[data-testid="stSidebar"] > div {{ padding-top: 1.25rem; }}
        header[data-testid="stHeader"] {{ background: transparent; }}
        .stAppDeployButton {{ display: none !important; }}
        .block-container {{
            max-width: 1500px;
            padding: 1.15rem 2.2rem 3rem;
        }}
        div[data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap;
            column-gap: 1rem;
            row-gap: .85rem;
        }}
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
            flex: 1 1 180px !important;
            min-width: min(100%, 180px) !important;
        }}
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:has(.stMultiSelect) {{
            flex: 1 1 130px !important;
            min-width: min(100%, 130px) !important;
        }}
        .eyebrow {{
            color: var(--pl-accent);
            font-size: .69rem;
            letter-spacing: .13em;
            font-weight: 750;
            margin-bottom: 8px;
        }}
        .page-heading {{ margin: 0 0 1.35rem; }}
        .title {{
            color: var(--pl-text);
            font-size: clamp(1.6rem, 2.6vw, 2.15rem);
            font-weight: 720;
            letter-spacing: -.04em;
            line-height: 1.16;
            margin: 0 0 8px;
        }}
        div[data-testid="stColumn"] .title {{
            font-size: clamp(1.25rem, 1.8vw, 1.6rem);
            letter-spacing: -.03em;
        }}
        .muted {{ color: var(--pl-muted); font-size: .91rem; line-height: 1.6; }}
        .micro {{ color: var(--pl-muted); font-size: .75rem; }}
        .panel {{
            background: var(--pl-surface);
            border: 1px solid var(--pl-border);
            border-radius: 14px;
            padding: 20px;
            margin: 0 0 16px;
            box-shadow: 0 5px 18px rgba(0, 0, 0, .14);
        }}
        .stMetric {{
            min-height: 105px;
            background: var(--pl-surface);
            border: 1px solid var(--pl-border);
            border-radius: 13px;
            padding: 15px 17px;
            box-shadow: 0 5px 18px rgba(0, 0, 0, .14);
            transition: border-color .18s ease, box-shadow .18s ease;
        }}
        .stMetric:hover {{
            border-color: #2A615D;
            box-shadow: 0 7px 20px rgba(0, 0, 0, .22);
        }}
        .stMetric label {{
            color: var(--pl-muted) !important;
            font-size: .76rem !important;
            font-weight: 650 !important;
            line-height: 1.35 !important;
        }}
        .stMetric [data-testid="stMetricLabel"],
        .stMetric [data-testid="stMetricLabel"] p {{
            min-height: 1.3rem;
            overflow: visible;
            text-overflow: clip;
            white-space: normal;
            overflow-wrap: anywhere;
        }}
        .stMetric [data-testid="stMetricValue"] {{
            color: var(--pl-text);
            font-size: clamp(1.15rem, 1.85vw, 1.6rem);
            font-weight: 720;
            letter-spacing: -.025em;
        }}
        .stMetric [data-testid="stMetricDelta"] {{ font-size: .73rem; }}
        .stPlotlyChart {{
            background: var(--pl-surface);
            border: 1px solid var(--pl-border);
            border-radius: 14px;
            padding: 6px;
            margin-bottom: 16px;
            overflow: hidden;
            box-shadow: 0 2px 8px rgba(20, 45, 59, .035);
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 5px;
            background: #0A1823;
            border: 1px solid var(--pl-border);
            border-radius: 11px;
            padding: 5px;
        }}
        .stTabs [data-baseweb="tab"] {{
            color: var(--pl-muted);
            border-radius: 8px;
            padding: 9px 14px;
            transition: color .18s ease, background .18s ease;
        }}
        .stTabs [aria-selected="true"] {{
            color: #8FE0D5 !important;
            background: #17352F !important;
            box-shadow: 0 1px 5px rgba(0, 0, 0, .25);
        }}
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
            min-height: 42px;
            background: var(--pl-surface);
            color: var(--pl-text);
            border: 1px solid #2A4352;
            border-radius: 9px;
            font-weight: 650;
            box-shadow: 0 1px 3px rgba(0, 0, 0, .16);
            transition: background .18s ease, border-color .18s ease, box-shadow .18s ease;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
            color: var(--pl-text);
            background: #183240;
            border-color: #456372;
            box-shadow: 0 4px 12px rgba(0, 0, 0, .24);
        }}
        .stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
            background: var(--pl-accent);
            color: #061712;
            border-color: var(--pl-accent);
            box-shadow: 0 2px 7px rgba(36, 201, 178, .2);
        }}
        .stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {{
            background: #3DDBC5;
            color: #061712;
            border-color: #3DDBC5;
        }}
        .stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
        .stSelectbox [role="combobox"]:focus-visible, .stTextInput input:focus-visible {{
            outline: 3px solid #48D5C2;
            outline-offset: 2px;
        }}
        .stSelectbox label, .stMultiSelect label, .stTextInput label,
        .stFileUploader label, .stRadio > label {{
            color: var(--pl-muted) !important;
            font-size: .79rem !important;
            font-weight: 600 !important;
        }}
        .stApp [data-baseweb="select"] > div,
        .stApp .stTextInput input, .stApp .stTextArea textarea {{
            background: var(--pl-surface) !important;
            color: var(--pl-text) !important;
            border: 1px solid #2A4352 !important;
            border-radius: 9px !important;
        }}
        .stApp [data-testid="stSelectbox"] [role="group"] {{
            background: var(--pl-surface) !important;
            color: var(--pl-text) !important;
            border: 1px solid #2A4352 !important;
            border-radius: 9px !important;
        }}
        .stApp [data-testid="stSelectbox"] [role="combobox"] {{
            color: var(--pl-text) !important;
        }}
        .stApp [data-testid="stMultiSelectTagsContainer"] {{
            background: var(--pl-surface) !important;
            border: 1px solid #2A4352 !important;
            border-radius: 9px !important;
        }}
        .stApp [data-testid="stMultiSelectTagsContainer"] input {{
            color: var(--pl-text) !important;
        }}
        .stCaptionContainer, .stMarkdown p, .stMarkdown li {{
            color: var(--pl-text);
        }}
        .stCaptionContainer p {{
            color: var(--pl-muted);
            line-height: 1.55;
        }}
        .stDataFrame {{
            border: 1px solid var(--pl-border);
            border-radius: 11px;
            overflow: hidden;
            background: #0E1D29;
        }}
        .stExpander {{
            background: #0E1D29;
            border: 1px solid var(--pl-border);
            border-radius: 11px;
        }}
        .stAlert {{ border-radius: 11px; }}
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        section[data-testid="stSidebar"] label {{
            color: #D6E3EA !important;
        }}
        section[data-testid="stSidebar"] strong {{
            color: #F1F6F8 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
            color: #98ADBA !important;
        }}
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {{
            background: #102330 !important;
            border-color: #2A4352 !important;
            color: #F1F6F8 !important;
        }}
        section[data-testid="stSidebar"] input[type="radio"] {{ accent-color: #35D3C4; }}
        section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {{
            padding: 6px 8px;
            border-radius: 8px;
            color: #C2D0D8 !important;
            font-size: .84rem;
        }}
        section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) {{
            background: #17352F !important;
            color: #8FE0D5 !important;
            font-weight: 700;
        }}
        section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked)
        > div > div:first-child {{
            background: #35D3C4 !important;
            border-color: #35D3C4 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="group"] {{
            background: #102330 !important;
            border-color: #2A4352 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSelectbox"] [role="combobox"] {{
            color: #F3F7F9 !important;
        }}
        .sidebar-demo {{
            display: grid;
            gap: 2px;
            background: #102330;
            border: 1px solid #2A4352;
            border-radius: 9px;
            padding: 10px 12px;
            margin: 8px 0;
            color: #D6E3EA;
            font-size: .75rem;
        }}
        .sidebar-demo strong {{ color: #8FE0D5; font-size: .78rem; }}
        .sidebar-demo span {{ color: #B5C6CE; }}
        @media (max-width: 1100px) {{
            .block-container {{ padding-left: 1.4rem; padding-right: 1.4rem; }}
        }}
        #MainMenu, footer {{ visibility: hidden; }}
        @media (max-width: 700px) {{
            .block-container {{ padding: .85rem 1rem 2rem; }}
        }}
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{ scroll-behavior: auto !important; transition-duration: .01ms !important; }}
        }}
        </style>""",
        unsafe_allow_html=True,
    )


def header(title: str, subtitle: str, kicker: str = "ANALYSIS") -> None:
    """Render a compact, product-styled page heading."""
    del kicker
    st.markdown(
        "<div class='page-heading'>"
        f"<div class='title'>{escape(title)}</div>"
        f"<div class='muted'>{escape(subtitle)}</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def chart(fig, height: int = 360) -> None:
    """Apply the shared Plotly theme so every analysis chart reads consistently."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family='"Aptos", "Segoe UI", Arial, sans-serif', color=TEXT, size=12),
        margin=dict(l=18, r=28, t=52, b=64),
        height=height,
        colorway=COLORS,
        hovermode="closest",
        legend=dict(
            orientation="h",
            y=-0.24,
            x=0,
            xanchor="left",
            font=dict(size=12, color=MUTED),
            bgcolor="rgba(14, 29, 41, 0.9)",
        ),
        title=dict(font=dict(size=17, color=TEXT), x=0.02, xanchor="left"),
        hoverlabel=dict(bgcolor="#152B39", bordercolor="#385363", font_color=TEXT),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#1D3341",
        zeroline=False,
        automargin=True,
        tickfont=dict(size=12, color=MUTED),
        title_font=dict(size=12, color=MUTED),
        linecolor=BORDER,
    )
    fig.update_yaxes(
        gridcolor="#1D3341",
        zeroline=False,
        automargin=True,
        tickfont=dict(size=12, color=MUTED),
        title_font=dict(size=12, color=MUTED),
        linecolor=BORDER,
    )
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False, "displaylogo": False, "responsive": True},
    )


def empty_data() -> None:
    st.info("Import a CSV or Excel file, or load the labelled demonstration dataset to unlock this analysis.")


def kpis(items: list[tuple[str, str | int | float, str]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, help_text) in zip(cols, items):
        col.metric(label, value, help=help_text)


def bar(data, x: str, y: str, title: str = "", value_suffix: str = ""):
    """Build a ranked, labeled chart with useful hover details."""
    if x not in data or y not in data:
        return px.bar(title=title)
    ranked = data.copy()
    ranked[y] = pd.to_numeric(ranked[y], errors="coerce")
    ranked = ranked.dropna(subset=[y]).sort_values(
        y, ascending=False, kind="stable"
    )
    categories = ranked[x].astype(str).tolist()
    values = ranked[y].dropna()
    value_format = ",.0f" if values.mod(1).eq(0).all() else ",.1f"
    details = [column for column in ranked.columns if column not in {x, y}]
    hover = [f"%{{y}}<br>%{{x:{value_format}}}{value_suffix}"]
    for index, column in enumerate(details):
        label = column.replace("_", " ").title()
        hover.append(f"{label}: %{{customdata[{index}]}}")
    hover.append("<extra></extra>")
    fig = px.bar(
        ranked,
        x=y,
        y=x,
        orientation="h",
        title=title,
        custom_data=details,
        color_discrete_sequence=COLORS,
        labels={x: "", y: y.replace("_", " ").title()},
    )
    fig.update_traces(
        marker_color=[COLORS[index % len(COLORS)] for index in range(len(ranked))],
        marker_line_width=0,
        texttemplate=f"%{{x:{value_format}}}{value_suffix}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate="<br>".join(hover),
        textfont=dict(size=12, color=TEXT),
    )
    fig.update_layout(showlegend=False, bargap=0.28, margin=dict(l=18, r=52, t=52, b=42))
    if categories:
        fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(categories)))
    fig.update_xaxes(rangemode="tozero")
    return fig
