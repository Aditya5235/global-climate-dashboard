"""CO2 emissions dashboard page.

Reads country-level CO2 emissions and per-capita values from the supplied
processed Parquet dataset. Country aggregates are calculated from rows in the
file; regional and world aggregate rows are excluded to avoid double-counting.
"""
from pathlib import Path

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
DATA_PATH = DATA_DIR / "co2_emission_clean.parquet"
if not DATA_PATH.is_file():
    raise FileNotFoundError(f"CO₂ emissions data not found: {DATA_PATH}")
try:
    _source = pd.read_parquet(DATA_PATH)
except ImportError as exc:
    raise RuntimeError("Parquet support is missing. Install pyarrow or fastparquet.") from exc

_REQUIRED = {"date", "Country_code", "Country_name", "T_CO₂_emi(in mt)", "Co2_per_capita(in ton)"}
_missing = _REQUIRED.difference(_source.columns)
if _missing:
    raise ValueError(f"CO₂ emissions dataset is missing columns: {sorted(_missing)}")

_data = _source.copy()
for col in ["date", "T_CO₂_emi(in mt)", "Co2_per_capita(in ton)"]:
    _data[col] = pd.to_numeric(_data[col], errors="coerce")
_data["Country_name"] = _data["Country_name"].astype("string").str.strip()
_data["Country_code"] = _data["Country_code"].astype("string").str.strip().str.upper()
_data = _data.dropna(subset=["date", "Country_name", "T_CO₂_emi(in mt)"]).copy()
_data = _data.loc[np.isfinite(_data["T_CO₂_emi(in mt)"])].copy()
_data["year"] = _data["date"].astype(int)
_data["Country_name"] = _data["Country_name"].astype(str)
_data["country_key"] = _data["Country_code"].fillna("").astype(str)
missing_codes = _data["country_key"].eq("") | _data["country_key"].str.lower().isin({"nan", "none", "<na>"})
_data.loc[missing_codes, "country_key"] = _data.loc[missing_codes, "Country_name"].str.upper()

# Exclude aggregate rows if the source happens to include them. Summing a World
# row together with country rows would double-count the emissions inventory.
_AGGREGATE_NAMES = {
    "world", "global", "africa", "asia", "europe", "north america", "south america",
    "oceania", "european union", "european union (27)", "european union (28)",
    "international aviation", "international shipping", "international transport",
    "high-income countries", "low-income countries", "lower-middle-income countries",
    "upper-middle-income countries", "middle-income countries", "oecd members", "non-oecd",
    "g7", "g20", "european union (27 countries)",
}
_data = _data.loc[~_data["Country_name"].str.casefold().isin(_AGGREGATE_NAMES)].copy()
_data = _data.replace([np.inf, -np.inf], np.nan)

# Collapse duplicate country/year rows before computing totals and rankings.
COUNTRY_YEAR = (
    _data.groupby(["year", "country_key"], as_index=False)
    .agg(
        country=("Country_name", "first"),
        emissions_mt=("T_CO₂_emi(in mt)", "sum"),
        emissions_per_capita=("Co2_per_capita(in ton)", "mean"),
    )
    .sort_values(["year", "emissions_mt"], ascending=[True, False])
)
COUNTRY_YEAR = COUNTRY_YEAR.loc[np.isfinite(COUNTRY_YEAR["emissions_mt"])].copy()
if COUNTRY_YEAR.empty:
    raise ValueError("No country-level CO₂ emissions observations remain after cleaning.")

# A year is treated as well-covered when it contains at least 90% of the
# maximum country count present in this source file. Trend/KPI comparisons
# use this consistent-coverage subset to reduce coverage-driven distortions.
_COVERAGE = COUNTRY_YEAR.groupby("year")["country_key"].nunique().sort_index()
MAX_COUNTRY_COVERAGE = int(_COVERAGE.max())
COVERAGE_THRESHOLD = max(1, int(np.ceil(MAX_COUNTRY_COVERAGE * 0.90)))
COVERED_YEARS = _COVERAGE.index[_COVERAGE >= COVERAGE_THRESHOLD]
if len(COVERED_YEARS) == 0:
    COVERED_YEARS = _COVERAGE.index

ANNUAL_TOTAL = (
    COUNTRY_YEAR.groupby("year")["emissions_mt"].sum(min_count=1).sort_index()
    .reindex(COVERED_YEARS)
    .dropna()
)
if ANNUAL_TOTAL.empty:
    raise ValueError("No usable high-coverage years were found in the emissions dataset.")

LATEST_YEAR = int(ANNUAL_TOTAL.index.max())
LATEST_TOTAL_MT = float(ANNUAL_TOTAL.loc[LATEST_YEAR])
LATEST_ROWS = COUNTRY_YEAR.loc[COUNTRY_YEAR["year"] == LATEST_YEAR].copy()
LATEST_COUNTRY_COUNT = int(LATEST_ROWS["country_key"].nunique())
_PREVIOUS_YEARS = [int(year) for year in ANNUAL_TOTAL.index if int(year) < LATEST_YEAR]
PREVIOUS_YEAR = _PREVIOUS_YEARS[-1] if _PREVIOUS_YEARS else None
PREVIOUS_TOTAL_MT = float(ANNUAL_TOTAL.loc[PREVIOUS_YEAR]) if PREVIOUS_YEAR is not None else np.nan
YOY_CHANGE_MT = LATEST_TOTAL_MT - PREVIOUS_TOTAL_MT if np.isfinite(PREVIOUS_TOTAL_MT) else np.nan
YOY_CHANGE_PCT = (YOY_CHANGE_MT / PREVIOUS_TOTAL_MT * 100) if np.isfinite(YOY_CHANGE_MT) and PREVIOUS_TOTAL_MT else np.nan

LATEST_RANKING = LATEST_ROWS.sort_values("emissions_mt", ascending=False).copy()
TOP_3 = LATEST_RANKING.head(3)
TOP_10 = LATEST_RANKING.head(10)
TOP_EMITTER = LATEST_RANKING.iloc[0]
TOP_3_SHARE = float(TOP_3["emissions_mt"].sum() / LATEST_TOTAL_MT * 100) if LATEST_TOTAL_MT else np.nan
TOP_10_SHARE = float(TOP_10["emissions_mt"].sum() / LATEST_TOTAL_MT * 100) if LATEST_TOTAL_MT else np.nan
TOP_EMITTER_SHARE = float(TOP_EMITTER["emissions_mt"] / LATEST_TOTAL_MT * 100) if LATEST_TOTAL_MT else np.nan

BASELINE_YEAR = 1990 if 1990 in ANNUAL_TOTAL.index else int(ANNUAL_TOTAL.index.min())
BASELINE_TOTAL_MT = float(ANNUAL_TOTAL.loc[BASELINE_YEAR])
LONG_RUN_CHANGE_PCT = (LATEST_TOTAL_MT / BASELINE_TOTAL_MT - 1) * 100 if BASELINE_TOTAL_MT else np.nan
LONG_RUN_CHANGE_MT = LATEST_TOTAL_MT - BASELINE_TOTAL_MT

# Per-capita values are a distinct intensity measure and are never added to
# total emissions. The file's largest per-capita value is surfaced separately.
_PER_CAPITA = LATEST_ROWS.dropna(subset=["emissions_per_capita"]).copy()
_PER_CAPITA = _PER_CAPITA.loc[np.isfinite(_PER_CAPITA["emissions_per_capita"]) & (_PER_CAPITA["emissions_per_capita"] > 0)]
if _PER_CAPITA.empty:
    PER_CAPITA_LEADER_NAME = "Not available"
    PER_CAPITA_LEADER_VALUE = np.nan
    MEDIAN_PER_CAPITA = np.nan
else:
    _percap_leader = _PER_CAPITA.loc[_PER_CAPITA["emissions_per_capita"].idxmax()]
    PER_CAPITA_LEADER_NAME = str(_percap_leader["country"])
    PER_CAPITA_LEADER_VALUE = float(_percap_leader["emissions_per_capita"])
    MEDIAN_PER_CAPITA = float(_PER_CAPITA["emissions_per_capita"].median())

# Largest year-on-year movement is calculated only for adjacent well-covered years.
_adjacent = ANNUAL_TOTAL.diff()
_adjacent.index = ANNUAL_TOTAL.index
_adjacent = _adjacent.loc[[year for year in _adjacent.index if int(year) - 1 in ANNUAL_TOTAL.index]]
if _adjacent.empty:
    LARGEST_JUMP_YEAR, LARGEST_JUMP_MT = LATEST_YEAR, np.nan
else:
    LARGEST_JUMP_YEAR = int(_adjacent.idxmax())
    LARGEST_JUMP_MT = float(_adjacent.max())


def _fmt(value, digits=1, signed=False):
    if not np.isfinite(value):
        return "—"
    return f"{value:+,.{digits}f}" if signed else f"{value:,.{digits}f}"


def _short_country_names(frame):
    return ", ".join(frame["country"].astype(str).tolist())


KPI_VALUES = [
    ("REPORTED ANNUAL EMISSIONS", f"{LATEST_TOTAL_MT / 1000:.2f} Gt", f"{LATEST_TOTAL_MT:,.0f} Mt CO₂ • {LATEST_YEAR} • {LATEST_COUNTRY_COUNT} countries"),
    ("CHANGE VS PRIOR COVERED YEAR", f"{_fmt(YOY_CHANGE_PCT, 1, True)}%", f"{_fmt(YOY_CHANGE_MT, 0, True)} Mt vs {PREVIOUS_YEAR}" if PREVIOUS_YEAR is not None else "No prior high-coverage year available"),
    ("LARGEST EMITTER", str(TOP_EMITTER["country"]), f"{float(TOP_EMITTER['emissions_mt']):,.0f} Mt • {TOP_EMITTER_SHARE:.1f}% of reported total"),
    ("TOP 3 COUNTRIES' SHARE", f"{TOP_3_SHARE:.1f}%", f"{_short_country_names(TOP_3)} • {LATEST_YEAR}"),
]

FINDING_TEXTS = [
    ("Long-run emissions change", f"The reported country-level total changed by {LONG_RUN_CHANGE_PCT:+.1f}% ({LONG_RUN_CHANGE_MT:+,.0f} Mt) between {BASELINE_YEAR} and {LATEST_YEAR}. Only years meeting the 90% country-coverage threshold are used for this comparison."),
    ("Emissions concentration", f"The three largest emitters ({_short_country_names(TOP_3)}) contributed {TOP_3_SHARE:.1f}% of reported country-level CO₂ emissions in {LATEST_YEAR}. The top ten accounted for {TOP_10_SHARE:.1f}%."),
    ("Per-person intensity", f"{PER_CAPITA_LEADER_NAME} had the highest reported per-capita value in {LATEST_YEAR} at {_fmt(PER_CAPITA_LEADER_VALUE, 2)} tonnes per person. The country median was {_fmt(MEDIAN_PER_CAPITA, 2)} tonnes per person; this intensity measure differs from total emissions."),
    ("Largest annual increase", f"The largest positive one-year increase in the well-covered annual series was {_fmt(LARGEST_JUMP_MT, 0)} Mt, ending in {LARGEST_JUMP_YEAR}. A reported-country sum can still reflect changes in data coverage, so the chart restricts the time series to high-coverage years."),
]

register_page(__name__, path="/emissions", name="CO₂ Emissions", title="CO₂ Emissions | Global Climate & Sustainability Dashboard")


def _base_figure():
    fig = go.Figure()
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(5,35,42,0.24)",
        font={"color": "#EAF4F4", "family": "Inter, Arial, sans-serif", "size": 11},
        height=480, autosize=True, margin={"l": 72, "r": 28, "t": 60, "b": 86},
        hovermode="x unified", showlegend=True,
        legend={"orientation": "h", "yanchor": "top", "y": -0.20, "x": 0, "font": {"size": 10}, "bgcolor": "rgba(0,0,0,0)"},
        xaxis={"showgrid": False, "zeroline": False, "linecolor": "rgba(220,240,240,0.30)", "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10}},
        yaxis={"gridcolor": "rgba(220,240,240,0.13)", "zeroline": False, "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10}},
        uirevision="co2-emissions-dashboard",
    )
    return fig


def _empty_chart(message):
    fig = _base_figure()
    fig.add_annotation(text=message, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False, font={"size": 13, "color": "#D7E7E8"})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def build_global_trend_chart():
    years = ANNUAL_TOTAL.index.astype(int)
    if len(years) < 2:
        return _empty_chart("At least two high-coverage annual observations are needed to show an emissions trend.")
    full_years = pd.Index(range(int(years.min()), int(years.max()) + 1), name="year")
    series = ANNUAL_TOTAL.copy()
    series.index = series.index.astype(int)
    continuous = series.reindex(full_years)
    rolling = continuous.rolling(window=5, min_periods=5).mean()

    fig = _base_figure()
    fig.add_trace(go.Scatter(
        x=years, y=ANNUAL_TOTAL.values / 1000, mode="lines+markers", name="Reported country total",
        line={"color": "#63C7F2", "width": 1.8}, marker={"size": 5},
        hovertemplate="Year: %{x}<br>Reported total: %{y:.2f} Gt CO₂<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=full_years, y=rolling.values / 1000, mode="lines", name="5-year rolling mean",
        line={"color": "#FFB36B", "width": 3}, connectgaps=False,
        hovertemplate="Year: %{x}<br>5-year mean: %{y:.2f} Gt CO₂<extra></extra>"))
    fig.update_layout(xaxis_title="Year", yaxis_title="Annual CO₂ emissions (Gt)", margin={"l": 70, "r": 28, "t": 60, "b": 100})
    return fig


def build_top_emitters_chart():
    ranked = TOP_10.sort_values("emissions_mt", ascending=True).copy()
    if ranked.empty:
        return _empty_chart("Country-level emissions rankings are not available for the selected year.")
    custom = np.column_stack([
        ranked["emissions_per_capita"].fillna(np.nan).to_numpy(dtype=float),
        (ranked["emissions_mt"] / LATEST_TOTAL_MT * 100).to_numpy(dtype=float),
    ])
    fig = _base_figure()
    fig.update_layout(
        showlegend=False, hovermode="closest", margin={"l": 115, "r": 26, "t": 48, "b": 70},
        xaxis_title="CO₂ emissions (Mt)", yaxis={"title": "Country", "gridcolor": "rgba(220,240,240,0.08)", "tickfont": {"size": 10}, "autorange": True},
    )
    fig.add_trace(go.Bar(
        x=ranked["emissions_mt"], y=ranked["country"], orientation="h", name="Total emissions",
        marker={"color": "#B69CFF", "line": {"width": 0.7, "color": "rgba(235,250,250,0.45)"}},
        customdata=custom,
        hovertemplate="<b>%{y}</b><br>Total emissions: %{x:,.0f} Mt<br>Per-capita emissions: %{customdata[0]:.2f} tonnes/person<br>Share of reported total: %{customdata[1]:.1f}%<extra></extra>"))
    fig.update_yaxes(categoryorder="array", categoryarray=ranked["country"].tolist(), autorange=True)
    return fig


global_emissions_chart = build_global_trend_chart()
top_emitters_chart = build_top_emitters_chart()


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
            dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link active"),
            dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
        ], className="navigation"),
    ], className="header"),
    html.Section([
        html.H2("Where are CO₂ emissions coming from, and how are they changing?", className="section-heading"),
        html.P("Track the reported annual emissions total, compare country contributions and distinguish total emissions from per-person intensity.", className="intro-text"),
    ], className="intro-section"),
    html.Section([html.Div([html.Div(title, className="kpi-title"), html.Div(value, className="kpi-value"), html.Div(subtitle, className="kpi-subtitle")], className="kpi-card") for title, value, subtitle in KPI_VALUES], className="kpi-container"),
    html.Div([
        html.Section([
            html.H2("How has reported CO₂ emissions changed over time?", className="section-heading"),
            html.P(f"Annual country totals are summed for years with at least {COVERAGE_THRESHOLD} reporting countries (90% of the maximum coverage of {MAX_COUNTRY_COVERAGE}). The orange line is a five-year rolling mean; values are shown in gigatonnes.", className="section-description"),
            dcc.Graph(id="emissions-global-trend-chart", figure=global_emissions_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot hero-plot"),
        ], className="chart-section hero-section"),
        html.Section([
            html.H2(f"Which countries contribute the most in {LATEST_YEAR}?", className="section-heading"),
            html.P("The ten largest country-level totals are ranked below. Hover to compare each country's total contribution and per-capita emissions; the two measures answer different questions.", className="section-description"),
            dcc.Graph(id="emissions-top-countries-chart", figure=top_emitters_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot relationship-plot"),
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
            topic_card("Global climate","Explore global warming patterns " "and temperature variability.", "/" ),
            topic_card("Renewable Energy", "Explore renewable-energy adoption across countries.", "/renewable-energy"),
        ], className="topics-grid"),
    ], className="explore-section"),
    html.Footer([
        html.Div([
            html.H2("Data & Methodology", className="footer-heading"),
            html.P("Processed country-level CO₂ emissions dataset • Total emissions and per-capita values", className="footer-text"),
            html.P(f"Rows are consolidated to one record per country/year; named world, regional and income-group aggregates are excluded to avoid double-counting. Annual totals and rankings use the latest year with at least 90% of the maximum country coverage ({LATEST_YEAR}, {LATEST_COUNTRY_COUNT} countries). Total emissions are in Mt CO₂; per-capita values are in tonnes/person. The reported country sum is not population-weighted per-capita data.", className="footer-text"),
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
], className="dashboard emissions-dashboard")
