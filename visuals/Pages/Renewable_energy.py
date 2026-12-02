"""Renewable-energy dashboard page.

Reads the supplied country/year renewable-energy share dataset and calculates
all KPIs, trend charts, rankings and findings from that processed file.
"""
from pathlib import Path
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html, register_page


# =========================================================
# LAST UPDATED DATE
# =========================================================

import json

ROOT_DIR = Path(__file__).resolve().parents[2]
 
RAW_DIR = ROOT_DIR / "data" / "raw"

# RAW_DIR = PROJECT_ROOT / "data" / "raw"
METADATA_PATH = RAW_DIR / "metadata.json"


def get_last_updated():

    # print("Project root:", ROOT_DIR)
    # print("Metadata location:", METADATA_PATH)
    # print("File exists:", METADATA_PATH.exists())

    if not METADATA_PATH.exists():
        return "Not available"

    try:
        with open(METADATA_PATH, "r", encoding="utf-8") as file:
            metadata = json.load(file)

        return metadata.get("last_updated", "Not available")

    except (json.JSONDecodeError, OSError):
        return "Not available"


LAST_UPDATED = get_last_updated()





# ---------------------------------------------------------------------------
# DATA LOADING AND VALIDATION
# ---------------------------------------------------------------------------
def _processed_dir() -> Path:
    here = Path(__file__).resolve()
    for root in [here.parent, *here.parents, Path.cwd().resolve()]:
        candidate = root / "data" / "processed"
        if candidate.is_dir():
            return candidate
    return Path.cwd().resolve() / "data" / "processed"


DATA_DIR = _processed_dir()
DATA_PATH = DATA_DIR / "renewable_energy_clean.parquet"
if not DATA_PATH.is_file():
    raise FileNotFoundError(f"Renewable-energy data not found: {DATA_PATH}")
try:
    _source = pd.read_parquet(DATA_PATH)
except ImportError as exc:
    raise RuntimeError("Parquet support is missing. Install pyarrow or fastparquet.") from exc

_REQUIRED = {"year", "Country_code", "country", "total_renewable_energy(%)"}
_missing = _REQUIRED.difference(_source.columns)
if _missing:
    raise ValueError(f"Renewable-energy dataset is missing columns: {sorted(_missing)}")

_data = _source.copy()
for col in ["year", "total_renewable_energy(%)"]:
    _data[col] = pd.to_numeric(_data[col], errors="coerce")
_data["country"] = _data["country"].astype("string").str.strip()
_data["Country_code"] = _data["Country_code"].astype("string").str.strip().str.upper()
_data = _data.dropna(subset=["year", "country", "total_renewable_energy(%)"]).copy()
_data["year"] = _data["year"].astype(int)
_data["country"] = _data["country"].astype(str)
_data["country_key"] = _data["Country_code"].fillna("").astype(str)
_missing_codes = _data["country_key"].eq("") | _data["country_key"].str.lower().isin({"nan", "none", "<na>"})
_data.loc[_missing_codes, "country_key"] = _data.loc[_missing_codes, "country"].str.upper()
_data["share"] = _data["total_renewable_energy(%)"]
_data = _data.replace([np.inf, -np.inf], np.nan).dropna(subset=["share"])
# The indicator is a percentage of total energy consumption. Values outside
# 0–100 are invalid for this measure and are excluded, not silently clipped.
_invalid_share_rows = int((~_data["share"].between(0, 100)).sum())
_data = _data.loc[_data["share"].between(0, 100)].copy()

COUNTRY_YEAR = (
    _data.groupby(["year", "country_key"], as_index=False)
    .agg(country=("country", "first"), share=("share", "mean"))
    .sort_values(["year", "share"], ascending=[True, False])
)
if COUNTRY_YEAR.empty:
    raise ValueError("No valid country/year renewable-energy observations remain after cleaning.")

# Use a consistent-coverage set for the headline year and trend. The 90%
# rule avoids selecting a partial final year that contains few countries.
_COVERAGE = COUNTRY_YEAR.groupby("year")["country_key"].nunique().sort_index()
MAX_COUNTRY_COVERAGE = int(_COVERAGE.max())
COVERAGE_THRESHOLD = max(1, int(math.ceil(MAX_COUNTRY_COVERAGE * 0.90)))
COVERED_YEARS = _COVERAGE.index[_COVERAGE >= COVERAGE_THRESHOLD]
if len(COVERED_YEARS) == 0:
    COVERED_YEARS = _COVERAGE.index

ANNUAL = (
    COUNTRY_YEAR.groupby("year").agg(
        mean_share=("share", "mean"),
        median_share=("share", "median"),
        country_count=("country_key", "nunique"),
    ).sort_index()
)
ANNUAL_COVERED = ANNUAL.loc[ANNUAL.index.isin(COVERED_YEARS)].copy()
LATEST_YEAR = int(ANNUAL_COVERED.index.max())
LATEST_ROWS = COUNTRY_YEAR.loc[COUNTRY_YEAR["year"] == LATEST_YEAR].copy()
LATEST_ROWS = LATEST_ROWS.sort_values("share", ascending=False)
LATEST_COUNT = int(LATEST_ROWS["country_key"].nunique())
LATEST_MEAN = float(LATEST_ROWS["share"].mean())
LATEST_MEDIAN = float(LATEST_ROWS["share"].median())

_HIGH_RENEWABLE = LATEST_ROWS.loc[LATEST_ROWS["share"] >= 50]
_HIGH_RENEWABLE_COUNT = int(len(_HIGH_RENEWABLE))
_HIGH_RENEWABLE_PCT = (_HIGH_RENEWABLE_COUNT / LATEST_COUNT * 100) if LATEST_COUNT else np.nan
_LEADER = LATEST_ROWS.iloc[0]
_LOWEST = LATEST_ROWS.iloc[-1]
LEADER_NAME = str(_LEADER["country"])
LEADER_SHARE = float(_LEADER["share"])
LOWEST_NAME = str(_LOWEST["country"])
LOWEST_SHARE = float(_LOWEST["share"])

FIRST_COVERED_YEAR = int(ANNUAL_COVERED.index.min())
FIRST_COVERED_MEDIAN = float(ANNUAL_COVERED.loc[FIRST_COVERED_YEAR, "median_share"])
MEDIAN_CHANGE = LATEST_MEDIAN - FIRST_COVERED_MEDIAN
MEAN_MEDIAN_GAP = LATEST_MEAN - LATEST_MEDIAN

_TOP_10 = LATEST_ROWS.head(10).sort_values("share", ascending=True)


def _fmt(value, digits=1, signed=False):
    if not np.isfinite(value):
        return "—"
    return f"{value:+,.{digits}f}" if signed else f"{value:,.{digits}f}"


KPI_VALUES = [
    ("AVERAGE COUNTRY SHARE", f"{LATEST_MEAN:.1f}%", f"Unweighted mean • {LATEST_YEAR} • {LATEST_COUNT} countries"),
    ("MEDIAN COUNTRY SHARE", f"{LATEST_MEDIAN:.1f}%", f"Middle country value • {LATEST_YEAR}"),
    ("COUNTRIES AT 50%+ SHARE", f"{_HIGH_RENEWABLE_PCT:.1f}%", f"{_HIGH_RENEWABLE_COUNT} of {LATEST_COUNT} countries • {LATEST_YEAR}"),
    ("HIGHEST COUNTRY SHARE", f"{LEADER_SHARE:.1f}%", f"{LEADER_NAME} • {LATEST_YEAR}"),
]

FINDING_TEXTS = [
    ("Average versus median", f"The unweighted country mean was {LATEST_MEAN:.1f}% while the median was {LATEST_MEDIAN:.1f}% in {LATEST_YEAR} (mean–median gap: {MEAN_MEDIAN_GAP:+.1f} percentage points). This reflects the distribution across reporting countries, not the global energy mix."),
    ("Countries above 50%", f"{_HIGH_RENEWABLE_COUNT} of {LATEST_COUNT} countries ({_HIGH_RENEWABLE_PCT:.1f}%) recorded a renewable-energy share of at least 50% in {LATEST_YEAR}."),
    ("Country-level spread", f"{LEADER_NAME} had the highest reported share ({LEADER_SHARE:.1f}%), while {LOWEST_NAME} had the lowest ({LOWEST_SHARE:.1f}%) among countries in the {LATEST_YEAR} high-coverage sample."),
    ("Change in the median", f"The median country share changed by {MEDIAN_CHANGE:+.1f} percentage points between the first high-coverage year ({FIRST_COVERED_YEAR}: {FIRST_COVERED_MEDIAN:.1f}%) and {LATEST_YEAR} ({LATEST_MEDIAN:.1f}%). The trend chart uses only years meeting the 90% coverage rule."),
]

register_page(__name__, path="/renewable-energy", name="Renewable Energy", title="Renewable Energy | Global Climate & Sustainability Dashboard")


def _base_figure():
    fig = go.Figure()
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(5,35,42,0.24)",
        font={"color": "#EAF4F4", "family": "Inter, Arial, sans-serif", "size": 11},
        height=480, autosize=True, margin={"l": 68, "r": 28, "t": 60, "b": 86},
        hovermode="x unified", showlegend=True,
        legend={"orientation": "h", "yanchor": "top", "y": -0.20, "x": 0, "font": {"size": 10}, "bgcolor": "rgba(0,0,0,0)"},
        xaxis={"showgrid": False, "zeroline": False, "linecolor": "rgba(220,240,240,0.30)", "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10}},
        yaxis={"gridcolor": "rgba(220,240,240,0.13)", "zeroline": False, "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10}},
        uirevision="renewable-energy-dashboard",
    )
    return fig


def _empty_chart(message):
    fig = _base_figure()
    fig.add_annotation(text=message, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False, font={"size": 13, "color": "#D7E7E8"})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def build_renewable_trend_chart():
    chart = ANNUAL_COVERED.copy()
    if len(chart) < 2:
        return _empty_chart("At least two high-coverage years are needed to show a country-level trend.")
    fig = _base_figure()
    fig.add_trace(go.Scatter(
        x=chart.index.astype(int), y=chart["mean_share"], mode="lines+markers", name="Mean country share",
        line={"color": "#55D6A5", "width": 2.8}, marker={"size": 5},
        hovertemplate="Year: %{x}<br>Mean country share: %{y:.1f}%<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=chart.index.astype(int), y=chart["median_share"], mode="lines+markers", name="Median country share",
        line={"color": "#63C7F2", "width": 2.5}, marker={"size": 5},
        hovertemplate="Year: %{x}<br>Median country share: %{y:.1f}%<extra></extra>"))
    fig.update_layout(
        xaxis_title="Year", yaxis_title="Country renewable-energy share (%)",
        yaxis={"title": "Country renewable-energy share (%)", "range": [0, 100], "gridcolor": "rgba(220,240,240,0.13)", "ticksuffix": "%"},
        margin={"l": 68, "r": 28, "t": 60, "b": 100},
    )
    return fig


def build_country_ranking_chart():
    ranked = _TOP_10.copy()
    if ranked.empty:
        return _empty_chart("Country-level renewable-energy rankings are unavailable for the selected year.")
    fig = _base_figure()
    fig.update_layout(
        showlegend=False, hovermode="closest", margin={"l": 118, "r": 30, "t": 48, "b": 70},
        xaxis_title="Renewable energy share (%)", yaxis={"title": "Country", "gridcolor": "rgba(220,240,240,0.08)", "tickfont": {"size": 10}, "autorange": True},
    )
    fig.add_trace(go.Bar(
        x=ranked["share"], y=ranked["country"], orientation="h", name="Renewable share",
        marker={"color": "#55D6A5", "line": {"width": 0.7, "color": "rgba(235,250,250,0.45)"}},
        text=[f"{value:.1f}%" for value in ranked["share"]], textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Renewable energy share: %{x:.1f}%<extra></extra>"))
    fig.update_xaxes(range=[0, min(105, max(100, float(ranked["share"].max()) * 1.15))], ticksuffix="%")
    fig.update_yaxes(categoryorder="array", categoryarray=ranked["country"].tolist(), autorange=True)
    return fig


renewable_trend_chart = build_renewable_trend_chart()
renewable_ranking_chart = build_country_ranking_chart()


def finding_card(number, title, text):
    return html.Div([html.Div(number, className="finding-number"), html.H3(title, className="finding-title"), html.P(text, className="finding-text")], className="finding-card")


def topic_card(title, description, link):
    return html.Div([html.H3(title, className="topic-title"), html.P(description, className="topic-description"), dcc.Link("Explore →", href=link, className="explore-link")], className="topic-card")


layout = html.Div([
    html.Header([
        html.H1("GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD", className="main-title"),
        html.P("Understanding climate change, emissions and the global energy transition", className="main-subtitle"),
                html.Div(
            [
                html.Span("LAST UPDATED", className="update-label"),
                html.Span(LAST_UPDATED, className="update-date"),
            ],
            className="last-update-badge",
        ),
        html.Nav([
            dcc.Link("Overview", href="/", className="nav-link"),
            dcc.Link("Temperature", href="/temperature", className="nav-link"),
            dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link"),
            dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
            dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link active"),
        ], className="navigation"),
    ], className="header"),
    html.Section([
        html.H2("How widely is renewable energy being adopted across countries?", className="section-heading"),
        html.P("Compare country-level renewable-energy shares over time and examine the differences between leading and lower-adoption countries.", className="intro-text"),
    ], className="intro-section"),
    html.Section([html.Div([html.Div(title, className="kpi-title"), html.Div(value, className="kpi-value"), html.Div(subtitle, className="kpi-subtitle")], className="kpi-card") for title, value, subtitle in KPI_VALUES], className="kpi-container"),
    html.Div([
        html.Section([
            html.H2("Is renewable-energy adoption increasing across countries?", className="section-heading"),
            html.P(f"The chart tracks the unweighted country mean and median for years with at least {COVERAGE_THRESHOLD} reporting countries (90% of the maximum coverage of {MAX_COUNTRY_COVERAGE}). Each country counts once, regardless of population or energy consumption.", className="section-description"),
            dcc.Graph(id="renewable-trend-chart", figure=renewable_trend_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot hero-plot"),
        ], className="chart-section hero-section"),
        html.Section([
            html.H2(f"Which countries have the highest renewable share in {LATEST_YEAR}?", className="section-heading"),
            html.P("The ten highest country-level shares in the latest high-coverage year are shown. This ranking compares percentages, not the total amount of renewable energy produced or consumed.", className="section-description"),
            dcc.Graph(id="renewable-country-ranking-chart", figure=renewable_ranking_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot relationship-plot"),
        ], className="chart-section scatter-section ranking-section"),
    ], className="top-analytics-grid"),
    html.Section([
        html.H2("Key Findings", className="section-heading"),
        html.Div([finding_card(f"{i:02d}", title, text) for i, (title, text) in enumerate(FINDING_TEXTS, 1)], className="findings-grid"),
    ], className="findings-section"),
    html.Section([
        html.H2("Explore the Data", className="section-heading"),
        html.Div([
            topic_card("Temperature", "Explore global warming patterns and annual temperature variability.", "/temperature"),
            topic_card("Atmospheric CO₂", "Explore the long-term atmospheric CO₂ record.", "/co2"),
            topic_card("CO₂ Emissions", "Explore global and country-level emissions.", "/emissions"),
            topic_card("Global climate","Explore global warming patterns " "and temperature variability.", "/" ),
        ], className="topics-grid"),
    ], className="explore-section"),
    html.Footer([
        html.Div([
            html.H2("Data & Methodology", className="footer-heading"),
            html.P("Processed country/year dataset • total_renewable_energy(%)", className="footer-text"),
            html.P(f"The latest year shown is {LATEST_YEAR}, with {LATEST_COUNT} country records. The year qualifies because it meets the 90% reporting-coverage threshold ({COVERAGE_THRESHOLD} of {MAX_COUNTRY_COVERAGE} maximum records). Trend calculations use only years meeting that threshold. Country mean and median are unweighted: they are not a population-weighted or consumption-weighted global renewable-energy share. {_invalid_share_rows} rows outside the 0–100% range were excluded.", className="footer-text"),
        ], className="footer-section"),
        html.Div([
            html.H2("Let's Work Together", className="footer-heading"),
            html.P("I'm open to Data Analyst and Data Science internship and entry-level opportunities.", className="footer-text"),
            html.Div([
                html.A("LinkedIn", href="https://www.linkedin.com/in/aditya-kumar-6425b2364/", target="_blank", className="footer-link"),
                html.A("GitHub", href="https://github.com/Aditya5235", target="_blank", className="footer-link"),
                html.A("Resume", href="/assets/resume.pdf", target="_blank", className="footer-link"),
                html.A("Email Me", href="mailto:adityaanalytics01@gmail.com", className="footer-link"),
            ], className="footer-links"),
        ], className="footer-section"),
    ], className="dashboard-footer"),
], className="dashboard renewable-dashboard")
