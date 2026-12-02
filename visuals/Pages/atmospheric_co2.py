"""Atmospheric CO2 dashboard page.

Reads the supplied NOAA Mauna Loa monthly CO2 dataset and calculates all
KPIs, charts and findings directly from the processed Parquet file.
"""
from pathlib import Path
import calendar

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html, register_page
from datetime import datetime



# =========================================================
# LAST UPDATED DATE
# =========================================================

import json

ROOT_DIR = Path(__file__).resolve().parents[2]
 
RAW_DIR = ROOT_DIR / "data" / "raw"

# RAW_DIR = PROJECT_ROOT / "data" / "raw"
METADATA_PATH = RAW_DIR / "metadata.json"


def get_last_updated():

    try:
        with open(METADATA_PATH, "r", encoding="utf-8") as file:
            metadata = json.load(file)

        update_date = metadata.get("last_updated")

        if update_date:
            parsed_date = datetime.strptime(
                update_date,
                "%d %B %Y, %I:%M %p"
            )

            return parsed_date.strftime("%d %b %Y, %I:%M %p")

    except Exception as e:
        print(f"Metadata Error: {e}")

    return "Not available"


LAST_UPDATED = get_last_updated()

# print("Metadata path:", METADATA_PATH)
# print("File exists:", METADATA_PATH.exists())

# with open(METADATA_PATH, "r", encoding="utf-8") as f:
#     print("Metadata content:", json.load(f))

# print("LAST_UPDATED:", LAST_UPDATED)
 


# ---------------------------------------------------------------------------
# DATA LOADING
# ---------------------------------------------------------------------------
def _processed_dir() -> Path:
    here = Path(__file__).resolve()
    for root in [here.parent, *here.parents, Path.cwd().resolve()]:
        candidate = root / "data" / "processed"
        if candidate.is_dir():
            return candidate
    return Path.cwd().resolve() / "data" / "processed"


DATA_DIR = _processed_dir()
CO2_CANDIDATES = (
    "Atmos_CO₂_clean.parquet",
    "Atmos_CO#U2082_clean.parquet",
    "Atmos_CO2_clean.parquet",
)
CO2_PATH = next((DATA_DIR / name for name in CO2_CANDIDATES if (DATA_DIR / name).is_file()), None)
if CO2_PATH is None:
    raise FileNotFoundError(
        "Atmospheric CO₂ data was not found. Place Atmos_CO₂_clean.parquet "
        f"(or the supplied filename variant) in {DATA_DIR}."
    )
try:
    _source = pd.read_parquet(CO2_PATH)
except ImportError as exc:
    raise RuntimeError("Parquet support is missing. Install pyarrow or fastparquet.") from exc

VALUE_COL = "Deseasonalized_CO2_ppm" if "Deseasonalized_CO2_ppm" in _source.columns else "Monthly_CO2_ppm"
REQUIRED = {"year", "month", "Monthly_CO2_ppm", VALUE_COL}
missing = REQUIRED.difference(_source.columns)
if missing:
    raise ValueError(f"Atmospheric CO₂ dataset is missing columns: {sorted(missing)}")

_data = _source.copy()
for col in ["year", "month", "Monthly_CO2_ppm", VALUE_COL]:
    _data[col] = pd.to_numeric(_data[col], errors="coerce")
_data = _data.dropna(subset=["year", "month", "Monthly_CO2_ppm", VALUE_COL]).copy()
_data = _data.loc[_data["month"].between(1, 12)].copy()
_data["year"] = _data["year"].astype(int)
_data["month"] = _data["month"].astype(int)
_data = _data.replace([np.inf, -np.inf], np.nan).dropna(subset=["Monthly_CO2_ppm", VALUE_COL])
_data = (
    _data.groupby(["year", "month"], as_index=False)
    .agg(monthly_co2=("Monthly_CO2_ppm", "mean"), deseasonalized_co2=(VALUE_COL, "mean"))
    .sort_values(["year", "month"])
)
_data["date"] = pd.to_datetime(dict(year=_data["year"], month=_data["month"], day=1))
_data["period"] = _data["date"].dt.to_period("M")

if _data.empty:
    raise ValueError("Atmospheric CO₂ dataset has no valid monthly observations.")

# Only full calendar years are used for annual period comparisons.
ANNUAL = (
    _data.groupby("year")
    .agg(annual_mean=("deseasonalized_co2", "mean"), months=("month", "nunique"))
    .query("months == 12")["annual_mean"]
    .sort_index()
)
if ANNUAL.empty:
    raise ValueError("No complete calendar years are available in the atmospheric CO₂ dataset.")

LATEST = _data.iloc[-1]
LATEST_MONTH = pd.Period(year=int(LATEST["year"]), month=int(LATEST["month"]), freq="M")
LATEST_READING = float(LATEST["deseasonalized_co2"])
_LATEST_RAW = float(LATEST["monthly_co2"])
_latest_period_lookup = _data.set_index("period")["deseasonalized_co2"]
_PRIOR_PERIOD = LATEST_MONTH - 12
YOY_CHANGE = float(LATEST_READING - _latest_period_lookup.loc[_PRIOR_PERIOD]) if _PRIOR_PERIOD in _latest_period_lookup.index else np.nan

FIRST_FULL_YEAR = int(ANNUAL.index.min())
LAST_FULL_YEAR = int(ANNUAL.index.max())
FIRST_ANNUAL = float(ANNUAL.iloc[0])
LATEST_ANNUAL = float(ANNUAL.iloc[-1])
LONG_RUN_RISE = LATEST_ANNUAL - FIRST_ANNUAL
LONG_RUN_PCT = (LONG_RUN_RISE / FIRST_ANNUAL * 100) if FIRST_ANNUAL else np.nan

ANNUAL_GROWTH = ANNUAL.diff().dropna()
if ANNUAL_GROWTH.empty:
    FASTEST_GROWTH_YEAR = LAST_FULL_YEAR
    FASTEST_GROWTH = np.nan
else:
    FASTEST_GROWTH_YEAR = int(ANNUAL_GROWTH.idxmax())
    FASTEST_GROWTH = float(ANNUAL_GROWTH.max())

EARLY_GROWTH = ANNUAL_GROWTH.loc[ANNUAL_GROWTH.index <= FIRST_FULL_YEAR + 10]
RECENT_GROWTH = ANNUAL_GROWTH.loc[ANNUAL_GROWTH.index >= LAST_FULL_YEAR - 9]
EARLY_GROWTH_MEAN = float(EARLY_GROWTH.mean()) if not EARLY_GROWTH.empty else np.nan
RECENT_GROWTH_MEAN = float(RECENT_GROWTH.mean()) if not RECENT_GROWTH.empty else np.nan

# The raw-minus-deseasonalized residual expresses the recurring within-year cycle.
_seasonal = _data.loc[_data["year"].between(FIRST_FULL_YEAR, LAST_FULL_YEAR)].copy()
_seasonal["seasonal_component"] = _seasonal["monthly_co2"] - _seasonal["deseasonalized_co2"]
EARLY_START, EARLY_END = FIRST_FULL_YEAR, min(FIRST_FULL_YEAR + 9, LAST_FULL_YEAR)
RECENT_START, RECENT_END = max(FIRST_FULL_YEAR, LAST_FULL_YEAR - 9), LAST_FULL_YEAR
EARLY_CYCLE = _seasonal.loc[_seasonal["year"].between(EARLY_START, EARLY_END)].groupby("month")["seasonal_component"].mean()
RECENT_CYCLE = _seasonal.loc[_seasonal["year"].between(RECENT_START, RECENT_END)].groupby("month")["seasonal_component"].mean()
# Center each monthly profile around zero to compare the shape, not its small mean offset.
if len(EARLY_CYCLE) == 12:
    EARLY_CYCLE = EARLY_CYCLE - EARLY_CYCLE.mean()
if len(RECENT_CYCLE) == 12:
    RECENT_CYCLE = RECENT_CYCLE - RECENT_CYCLE.mean()
if len(RECENT_CYCLE) == 12:
    _high_month = int(RECENT_CYCLE.idxmax())
    _low_month = int(RECENT_CYCLE.idxmin())
    SEASONAL_AMPLITUDE = float(RECENT_CYCLE.max() - RECENT_CYCLE.min())
else:
    _high_month, _low_month, SEASONAL_AMPLITUDE = 0, 0, np.nan


def _fmt(value: float, digits: int = 2, signed: bool = False) -> str:
    if not np.isfinite(value):
        return "—"
    return f"{value:+,.{digits}f}" if signed else f"{value:,.{digits}f}"


LATEST_LABEL = LATEST_MONTH.strftime("%b %Y")
KPI_VALUES = [
    ("LATEST CO₂ READING", f"{LATEST_READING:.2f} ppm", f"Deseasonalized Mauna Loa value • {LATEST_LABEL}"),
    ("YEAR-ON-YEAR CHANGE", f"{_fmt(YOY_CHANGE, 2, True)} ppm", f"Compared with {(_PRIOR_PERIOD).strftime('%b %Y')}" if np.isfinite(YOY_CHANGE) else "Same-month prior-year comparison unavailable"),
    ("LATEST FULL-YEAR MEAN", f"{LATEST_ANNUAL:.2f} ppm", f"Complete calendar year • {LAST_FULL_YEAR}"),
    ("RISE SINCE FIRST FULL YEAR", f"+{LONG_RUN_RISE:.2f} ppm", f"{FIRST_FULL_YEAR}–{LAST_FULL_YEAR} • {LONG_RUN_PCT:.1f}% increase"),
]

FINDING_TEXTS = [
    ("Long-term concentration rise", f"The complete-year mean increased from {FIRST_ANNUAL:.2f} ppm in {FIRST_FULL_YEAR} to {LATEST_ANNUAL:.2f} ppm in {LAST_FULL_YEAR}: a rise of {LONG_RUN_RISE:.2f} ppm ({LONG_RUN_PCT:.1f}%)."),
    ("Recent growth rate", f"Mean annual growth was {RECENT_GROWTH_MEAN:.2f} ppm/year in {RECENT_START}–{RECENT_END}, compared with {EARLY_GROWTH_MEAN:.2f} ppm/year in the early record ({FIRST_FULL_YEAR + 1}–{min(FIRST_FULL_YEAR + 10, LAST_FULL_YEAR)})."),
    ("Fastest annual increase", f"The largest one-year increase in complete-year mean concentration was {FASTEST_GROWTH:.2f} ppm, ending in {FASTEST_GROWTH_YEAR}. This is the largest observed annual step in this dataset, not a forecast."),
    ("Seasonal CO₂ cycle", f"In {RECENT_START}–{RECENT_END}, the raw-minus-deseasonalized seasonal component peaked in {calendar.month_name[_high_month] if _high_month else '—'} and reached its minimum in {calendar.month_name[_low_month] if _low_month else '—'}; the average peak-to-trough range was {_fmt(SEASONAL_AMPLITUDE, 2)} ppm."),
]

register_page(__name__, path="/co2", name="Atmospheric CO₂", title="Atmospheric CO₂ | Global Climate & Sustainability Dashboard")


def _card(title, value, subtitle, cls):
    return html.Div([html.Div(title, className="kpi-title"), html.Div(value, className="kpi-value"), html.Div(subtitle, className="kpi-subtitle")], className=cls)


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
        uirevision="atmospheric-co2-dashboard",
    )
    return fig


def _empty_chart(message):
    fig = _base_figure()
    fig.add_annotation(text=message, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False, font={"size": 13, "color": "#D7E7E8"})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def build_concentration_chart():
    """Monthly deseasonalized concentration and 12-month rolling mean."""
    observed = _data.sort_values("date").set_index("date")["deseasonalized_co2"]
    # Reindex to every calendar month so missing months break the line and the
    # rolling mean always represents twelve consecutive calendar months.
    all_months = pd.date_range(observed.index.min(), observed.index.max(), freq="MS")
    monthly = observed.reindex(all_months)
    rolling_12m = monthly.rolling(12, min_periods=12).mean()
    fig = _base_figure()
    fig.add_trace(go.Scatter(
        x=monthly.index, y=monthly.values, mode="lines", name="Monthly deseasonalized CO₂",
        line={"color": "#63C7F2", "width": 1.35}, opacity=0.78, connectgaps=False,
        hovertemplate="%{x|%b %Y}<br>CO₂: %{y:.2f} ppm<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=rolling_12m.index, y=rolling_12m.values, mode="lines", name="12-month rolling mean",
        line={"color": "#FFB36B", "width": 3}, connectgaps=False,
        hovertemplate="%{x|%b %Y}<br>12-month mean: %{y:.2f} ppm<extra></extra>"))
    fig.update_layout(
        xaxis_title="Year", yaxis_title="Atmospheric CO₂ concentration (ppm)",
        margin={"l": 68, "r": 28, "t": 60, "b": 100},
    )
    return fig


def build_seasonal_cycle_chart():
    if len(RECENT_CYCLE) != 12 or len(EARLY_CYCLE) != 12:
        return _empty_chart("Not enough complete monthly coverage to compare the seasonal CO₂ cycle.")
    months = [calendar.month_abbr[i] for i in range(1, 13)]
    fig = _base_figure()
    fig.add_trace(go.Scatter(x=months, y=[float(EARLY_CYCLE.loc[i]) for i in range(1, 13)], mode="lines+markers", name=f"Early period ({EARLY_START}–{EARLY_END})", line={"color": "#63C7F2", "width": 2.5}, marker={"size": 7}, hovertemplate="%{x}<br>Seasonal component: %{y:+.2f} ppm<extra></extra>"))
    fig.add_trace(go.Scatter(x=months, y=[float(RECENT_CYCLE.loc[i]) for i in range(1, 13)], mode="lines+markers", name=f"Recent period ({RECENT_START}–{RECENT_END})", line={"color": "#55D6A5", "width": 2.8}, marker={"size": 7}, hovertemplate="%{x}<br>Seasonal component: %{y:+.2f} ppm<extra></extra>"))
    fig.add_hline(y=0, line_dash="dash", line_color="rgba(235,245,245,0.35)", line_width=1)
    fig.update_layout(xaxis_title="Calendar month", yaxis_title="Raw − deseasonalized CO₂ (ppm)", margin={"l": 68, "r": 24, "t": 60, "b": 80})
    return fig


concentration_chart = build_concentration_chart()
seasonal_cycle_chart = build_seasonal_cycle_chart()


def finding_card(number, title, text):
    return html.Div([html.Div(number, className="finding-number"), html.H3(title, className="finding-title"), html.P(text, className="finding-text")], className="finding-card")


def topic_card(title, description, link):
    return html.Div([html.H3(title, className="topic-title"), html.P(description, className="topic-description"), dcc.Link("Explore →", href=link, className="explore-link")], className="topic-card")


layout = html.Div([
    html.Header([
        html.H1("GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD", className="main-title"),
        html.P("Understanding climate change, emissions and the global energy transition", className="main-subtitle"),
                # LAST UPDATED BADGE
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
            dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link active"),
            dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
            dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
        ], className="navigation"),
    ], className="header"),
    html.Section([
        html.H2("How is atmospheric CO₂ changing over time?", className="section-heading"),
        html.P("Explore the long-term Mauna Loa concentration record, the pace of annual accumulation and the recurring within-year cycle.", className="intro-text"),
    ], className="intro-section"),
    html.Section([_card(*item, "kpi-card") for item in KPI_VALUES], className="kpi-container"),
    html.Div([
        html.Section([
            html.H2("How has atmospheric CO₂ concentration evolved?", className="section-heading"),
            html.P(f"Monthly deseasonalized Mauna Loa observations from {int(_data['year'].min())} through {LATEST_LABEL}; the orange line smooths short-term variation with a 12-month rolling mean.", className="section-description"),
            dcc.Graph(id="co2-concentration-chart", figure=concentration_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot hero-plot"),
        ], className="chart-section hero-section"),
        html.Section([
            html.H2("How does the seasonal CO₂ cycle differ?", className="section-heading"),
            html.P(f"Monthly raw-minus-deseasonalized values compare the early period ({EARLY_START}–{EARLY_END}) with the recent period ({RECENT_START}–{RECENT_END}). This shows the seasonal pattern at Mauna Loa, not a global average.", className="section-description"),
            dcc.Graph(id="co2-seasonal-cycle-chart", figure=seasonal_cycle_chart, config={"displayModeBar": False, "responsive": True}, className="overview-plot relationship-plot"),
        ], className="chart-section scatter-section seasonal-section"),
    ], className="top-analytics-grid"),
    html.Section([
        html.H2("Key Findings", className="section-heading"),
        html.Div([finding_card(f"{i:02d}", title, text) for i, (title, text) in enumerate(FINDING_TEXTS, 1)], className="findings-grid"),
    ], className="findings-section"),
    html.Section([
        html.H2("Explore the Data", className="section-heading"),
        html.Div([
            topic_card("Temperature", "Explore global warming patterns and annual temperature variability.", "/temperature"),
            topic_card("Global climate","Explore global warming patterns " "and temperature variability.", "/" ),
            topic_card("CO₂ Emissions", "Explore global and country-level emissions.", "/emissions"),
            topic_card("Renewable Energy", "Explore renewable-energy adoption across countries.", "/renewable-energy"),
        ], className="topics-grid"),
    ], className="explore-section"),
    html.Footer([
        html.Div([
            html.H2("Data & Methodology", className="footer-heading"),
            html.P("NOAA Global Monitoring Laboratory • Mauna Loa monthly atmospheric CO₂", className="footer-text"),
            html.P(f"Monthly observations: {int(_data['year'].min())}–{int(_data['year'].max())}; annual metrics use only complete calendar years ({FIRST_FULL_YEAR}–{LAST_FULL_YEAR}). Concentration trend uses deseasonalized monthly values; seasonal cycle is raw monthly mean minus deseasonalized value. Mauna Loa is a station record, not a spatially weighted global mean.", className="footer-text"),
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
], className="dashboard atmospheric-co2-dashboard")
