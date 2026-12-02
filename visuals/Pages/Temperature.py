"""Temperature dashboard page for the Global Climate & Sustainability Dashboard.

All temperature KPIs, charts, and findings are calculated from
`data/processed/clean_tempAnomaly.parquet` at application start.

The page deliberately reuses the Overview page's layout classes so the
header, KPI band, two-column chart row, finding cards, Explore cards, and
footer retain the same visual structure.
"""

from pathlib import Path
from dash import dcc, html, register_page
import numpy as np
import pandas as pd
import plotly.graph_objects as go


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




# ============================================================================
# DATA LOCATION AND LOADING
# ============================================================================


def _find_processed_data_dir() -> Path:
    """Find the project's data/processed directory independently of CWD."""
    here = Path(__file__).resolve()
    search_roots = [here.parent, *here.parents, Path.cwd().resolve()]
    seen = set()

    for root in search_roots:
        root = root.resolve()
        if root in seen:
            continue
        seen.add(root)
        candidate = root / "data" / "processed"
        if candidate.is_dir():
            return candidate

    return Path.cwd().resolve() / "data" / "processed"


PROCESSED_DATA_DIR = _find_processed_data_dir()
TEMPERATURE_FILE = PROCESSED_DATA_DIR / "clean_tempAnomaly.parquet"

if not TEMPERATURE_FILE.is_file():
    raise FileNotFoundError(
        "Temperature dashboard could not find clean_tempAnomaly.parquet. "
        f"Expected it in: {PROCESSED_DATA_DIR}"
    )

try:
    _temperature_source = pd.read_parquet(TEMPERATURE_FILE)
except ImportError as exc:
    raise RuntimeError(
        "Parquet support is missing. Install 'pyarrow' (recommended) "
        "or 'fastparquet' in the environment running the Dash app."
    ) from exc

_REQUIRED_COLUMNS = {
    "Year",
    "Annual_anomaly",
    "Winter_anomaly",
    "Spring_anomaly",
    "Summer_anomaly",
    "Autumn_anomaly",
}
_missing_columns = _REQUIRED_COLUMNS.difference(_temperature_source.columns)
if _missing_columns:
    raise ValueError(
        "The temperature dataset is missing required columns: "
        f"{sorted(_missing_columns)}"
    )


# ============================================================================
# DATA PREPARATION
# ============================================================================


def _numeric_copy(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a defensive copy with the requested columns converted to numeric."""
    result = frame.copy()
    for column in columns:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    return result


def _safe_float(value, default=float("nan")) -> float:
    try:
        result = float(value)
        return result if np.isfinite(result) else default
    except (TypeError, ValueError):
        return default


def _format_signed(value: float, digits: int = 2) -> str:
    return f"{value:+.{digits}f}"


SEASON_COLUMNS = {
    "Winter": "Winter_anomaly",
    "Spring": "Spring_anomaly",
    "Summer": "Summer_anomaly",
    "Autumn": "Autumn_anomaly",
}

_numeric_columns = [
    "Year",
    "Annual_anomaly",
    "Winter_anomaly",
    "Spring_anomaly",
    "Summer_anomaly",
    "Autumn_anomaly",
]
_temperature_data = _numeric_copy(_temperature_source, _numeric_columns)
_temperature_data = _temperature_data.dropna(subset=["Year"])
_temperature_data["Year"] = _temperature_data["Year"].astype(int)
_temperature_data = _temperature_data.replace([np.inf, -np.inf], np.nan)

# The source contains a 2026 row with seasonal values but no annual anomaly.
# Annual and seasonal period comparisons use valid annual years only, avoiding
# a partial year being compared with complete years.
_temperature_data = (
    _temperature_data.sort_values("Year")
    .groupby("Year", as_index=False)
    .mean(numeric_only=True)
)

ANNUAL = (
    _temperature_data.dropna(subset=["Annual_anomaly"])
    .set_index("Year")["Annual_anomaly"]
    .sort_index()
)

if ANNUAL.empty:
    raise ValueError("The temperature dataset contains no valid annual anomaly values.")

LATEST_YEAR = int(ANNUAL.index.max())
LATEST_SOURCE_YEAR = int(_temperature_data["Year"].max())
LATEST_ANOMALY = _safe_float(ANNUAL.loc[LATEST_YEAR])
WARMEST_YEAR = int(ANNUAL.idxmax())
WARMEST_ANOMALY = _safe_float(ANNUAL.max())
# Comparison windows are explicit and use complete annual observations:
# early reference period = 1880–1900; recent period = latest 10 complete years.
BASELINE_START = int(ANNUAL.index.min())
BASELINE_END = min(BASELINE_START + 20, LATEST_YEAR)
RECENT_END = LATEST_YEAR
RECENT_START = max(int(ANNUAL.index.min()), RECENT_END - 9)

_BASELINE_ANNUAL = ANNUAL.loc[BASELINE_START:BASELINE_END]
_RECENT_ANNUAL = ANNUAL.loc[RECENT_START:RECENT_END]
BASELINE_MEAN = _safe_float(_BASELINE_ANNUAL.mean())
RECENT_MEAN = _safe_float(_RECENT_ANNUAL.mean())
WARMING_SHIFT = RECENT_MEAN - BASELINE_MEAN

# Seasonal comparison uses the same annual-completeness filter.
_seasonal_data = _temperature_data.loc[
    _temperature_data["Year"].between(BASELINE_START, RECENT_END)
    & _temperature_data["Annual_anomaly"].notna()
].copy()

SEASONAL_BASELINE = {}
SEASONAL_RECENT = {}
SEASONAL_SHIFT = {}
for season, column in SEASON_COLUMNS.items():
    baseline_values = _seasonal_data.loc[
        _seasonal_data["Year"].between(BASELINE_START, BASELINE_END), column
    ].dropna()
    recent_values = _seasonal_data.loc[
        _seasonal_data["Year"].between(RECENT_START, RECENT_END), column
    ].dropna()
    SEASONAL_BASELINE[season] = _safe_float(baseline_values.mean())
    SEASONAL_RECENT[season] = _safe_float(recent_values.mean())
    SEASONAL_SHIFT[season] = (
        SEASONAL_RECENT[season] - SEASONAL_BASELINE[season]
        if np.isfinite(SEASONAL_RECENT[season]) and np.isfinite(SEASONAL_BASELINE[season])
        else float("nan")
    )

if not any(np.isfinite(value) for value in SEASONAL_SHIFT.values()):
    raise ValueError("The temperature dataset does not contain usable seasonal anomalies.")

MOST_WARMED_SEASON = max(
    (season for season, value in SEASONAL_SHIFT.items() if np.isfinite(value)),
    key=lambda season: SEASONAL_SHIFT[season],
)

# Year-to-year movement and decade means help distinguish annual variability
# from the longer-term pattern. The 2020s period is partial in this dataset.
if LATEST_YEAR - 1 in ANNUAL.index:
    LATEST_YOY_CHANGE = float(ANNUAL.loc[LATEST_YEAR] - ANNUAL.loc[LATEST_YEAR - 1])
else:
    LATEST_YOY_CHANGE = float("nan")

_DECADE_2010S = ANNUAL.loc[2010:2019]
_DECADE_2020S = ANNUAL.loc[2020:LATEST_YEAR]
_MEAN_2010S = _safe_float(_DECADE_2010S.mean())
_MEAN_2020S = _safe_float(_DECADE_2020S.mean())
_DECADE_2020S_COUNT = len(_DECADE_2020S)
_DECADE_SHIFT = _MEAN_2020S - _MEAN_2010S


# ============================================================================
# KPI AND FINDING TEXT
# ============================================================================

KPI_VALUES = [
    (
        "LATEST COMPLETE ANNUAL ANOMALY",
        f"{LATEST_ANOMALY:+.2f} °C",
        f"Latest valid annual observation • {LATEST_YEAR}",
    ),
    (
        "WARMEST YEAR IN THIS DATASET",
        f"{WARMEST_ANOMALY:+.2f} °C",
        f"Highest complete annual anomaly • {WARMEST_YEAR}",
    ),
    (
        "RECENT 10-YEAR AVERAGE",
        f"{RECENT_MEAN:+.2f} °C",
        f"Mean annual anomaly • {RECENT_START}–{RECENT_END}",
    ),
    (
        "SHIFT VS EARLY-RECORD AVERAGE",
        f"{WARMING_SHIFT:+.2f} °C",
        f"{RECENT_START}–{RECENT_END} vs {BASELINE_START}–{BASELINE_END}",
    ),
]

_season_order = ["Winter", "Spring", "Autumn", "Summer"]
_season_shift_text = ", ".join(
    f"{season.lower()} {_format_signed(SEASONAL_SHIFT[season])} °C"
    for season in _season_order
)

_TOP_ANNUAL_YEARS = ANNUAL.sort_values(ascending=False).head(3)
_TOP_ANNUAL_TEXT = ", ".join(
    f"{int(year)} ({value:+.2f} °C)" for year, value in _TOP_ANNUAL_YEARS.items()
)
_TOP_YEARS_ARE_RECENT = all(
    int(year) >= LATEST_YEAR - 9 for year in _TOP_ANNUAL_YEARS.index
)
_TOP_YEARS_NOTE = (
    "All three are in the latest 10 years of the record."
    if _TOP_YEARS_ARE_RECENT
    else "These are the three highest valid annual values in the record."
)

FINDING_TEXTS = [
    (
        "Long-term temperature shift",
        f"The average annual anomaly moved from {BASELINE_MEAN:+.2f} °C "
        f"({BASELINE_START}–{BASELINE_END}) to {RECENT_MEAN:+.2f} °C "
        f"({RECENT_START}–{RECENT_END}). That is a {WARMING_SHIFT:+.2f} °C "
        "difference between the two period averages.",
    ),
    (
        "Warmest recorded years",
        f"The three highest complete annual values are {_TOP_ANNUAL_TEXT}. "
        f"{_TOP_YEARS_NOTE}",
    ),
    (
        "Seasonal warming pattern",
        f"{MOST_WARMED_SEASON} has the largest shift between the two comparison periods "
        f"({SEASONAL_SHIFT[MOST_WARMED_SEASON]:+.2f} °C). Seasonal shifts are: "
        f"{_season_shift_text}.",
    ),
    (
        "Trend vs annual variation",
        (
            f"The {_DECADE_2020S_COUNT} available years from 2020–{LATEST_YEAR} average "
            f"{_MEAN_2020S:+.2f} °C, compared with {_MEAN_2010S:+.2f} °C "
            f"for 2010–2019 (a {_DECADE_SHIFT:+.2f} °C difference). "
            f"The latest annual value changed by {LATEST_YOY_CHANGE:+.2f} °C "
            f"from {LATEST_YEAR - 1} to {LATEST_YEAR}; one-year changes sit within "
            "the longer-term pattern."
        )
        if np.isfinite(_MEAN_2010S) and np.isfinite(_MEAN_2020S) and np.isfinite(LATEST_YOY_CHANGE)
        else (
            f"The latest 10-year average anomaly is {RECENT_MEAN:+.2f} °C. "
            "Short-term annual changes should be interpreted alongside the longer-term trend."
        ),
    ),
]


# ============================================================================
# PAGE REGISTRATION AND REUSABLE CARD HELPERS
# ============================================================================

register_page(
    __name__,
    path="/temperature",
    name="Temperature",
    title="Temperature | Global Climate & Sustainability Dashboard",
)


def kpi_card(title: str, value: str, subtitle: str) -> html.Div:
    return html.Div(
        [
            html.Div(title, className="kpi-title"),
            html.Div(value, className="kpi-value"),
            html.Div(subtitle, className="kpi-subtitle"),
        ],
        className="kpi-card",
    )


def finding_card(number: str, title: str, text: str) -> html.Div:
    return html.Div(
        [
            html.Div(number, className="finding-number"),
            html.H3(title, className="finding-title"),
            html.P(text, className="finding-text"),
        ],
        className="finding-card",
    )


def topic_card(title: str, description: str, link: str) -> html.Div:
    return html.Div(
        [
            html.H3(title, className="topic-title"),
            html.P(description, className="topic-description"),
            dcc.Link("Explore →", href=link, className="explore-link"),
        ],
        className="topic-card",
    )


# ============================================================================
# CHART BUILDERS
# ============================================================================

CHART_HEIGHT = 480


def _base_figure(height: int = CHART_HEIGHT) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(5,35,42,0.24)",
        font={"color": "#EAF4F4", "family": "Inter, Arial, sans-serif", "size": 11},
        height=height,
        autosize=True,
        margin={"l": 70, "r": 54, "t": 58, "b": 100},
        hovermode="closest",
        showlegend=False,
        xaxis={
            "showgrid": False,
            "zeroline": False,
            "linecolor": "rgba(220,240,240,0.30)",
            "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10},
            "title_font": {"size": 11},
        },
        yaxis={
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": False,
            "tickfont": {"color": "rgba(241,250,255,0.82)", "size": 10},
            "title_font": {"size": 11},
        },
        uirevision="temperature-dashboard",
    )
    return fig


def _empty_chart(message: str, height: int = CHART_HEIGHT) -> go.Figure:
    fig = _base_figure(height)
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        align="center",
        font={"size": 13, "color": "#D7E7E8"},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def build_annual_temperature_chart() -> go.Figure:
    """Annual anomaly history with a strict trailing 10-year rolling mean."""
    chart_data = _temperature_data.dropna(subset=["Annual_anomaly"]).copy()
    chart_data = chart_data.sort_values("Year")
    if chart_data.empty:
        return _empty_chart("No complete annual temperature observations are available.")

    annual_values = chart_data["Annual_anomaly"].to_numpy(dtype=float)
    years = chart_data["Year"].to_numpy(dtype=int)

    # Require all 10 annual observations before displaying a 10-year mean.
    # This avoids interpreting the source column's early partial-window values
    # as full 10-year averages.
    rolling_values = (
        pd.Series(annual_values)
        .rolling(window=10, min_periods=10)
        .mean()
        .to_numpy(dtype=float)
    )

    fig = _base_figure()
    fig.update_layout(
        showlegend=True,
        hovermode="x unified",
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.23,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 10, "color": "#EAF4F4"},
            "bgcolor": "rgba(0,0,0,0)",
        },
        margin={"l": 72, "r": 50, "t": 58, "b": 112},
    )

    fig.add_trace(
        go.Scatter(
            x=years,
            y=annual_values,
            mode="lines",
            name="Annual anomaly",
            line={"color": "#63C7F2", "width": 1.8},
            opacity=0.88,
            hovertemplate="Year: %{x}<br>Annual anomaly: %{y:+.2f} °C<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=years,
            y=rolling_values,
            mode="lines",
            name="10-year rolling mean",
            line={"color": "#FFB36B", "width": 3.2},
            connectgaps=False,
            hovertemplate="Year: %{x}<br>10-year mean: %{y:+.2f} °C<extra></extra>",
        )
    )

    peak_row = chart_data.loc[chart_data["Annual_anomaly"].idxmax()]
    peak_year = int(peak_row["Year"])
    peak_value = float(peak_row["Annual_anomaly"])
    fig.add_trace(
        go.Scatter(
            x=[peak_year],
            y=[peak_value],
            mode="markers",
            name="Highest annual value",
            marker={
                "size": 10,
                "color": "#FF8C8E",
                "line": {"width": 1.5, "color": "#FFF4F2"},
            },
            hovertemplate="Warmest year: %{x}<br>Anomaly: %{y:+.2f} °C<extra></extra>",
        )
    )



    fig.add_hline(
        y=0,
        line_dash="dash",
        line_width=1,
        line_color="rgba(235,245,245,0.42)",
        annotation_text="Zero anomaly",
        annotation_position="bottom right",
        annotation_font={"size": 9, "color": "rgba(235,245,245,0.70)"},
    )

    y_min = float(np.nanmin(annual_values))
    y_max = float(np.nanmax(annual_values))
    y_pad = max(0.08, (y_max - y_min) * 0.08)
    fig.update_layout(
        xaxis={
            "title": "Year",
            "dtick": 20,
            "range": [int(years.min()) - 1, int(years.max()) + 1],
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "title": "Global temperature anomaly (°C)",
            "range": [y_min - y_pad, y_max + y_pad],
            "tickformat": "+.1f",
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": False,
        },
    )
    return fig


def build_seasonal_comparison_chart() -> go.Figure:
    """Grouped bars comparing early-record and recent seasonal averages."""
    seasons = ["Winter", "Spring", "Summer", "Autumn"]
    baseline_values = [SEASONAL_BASELINE[season] for season in seasons]
    recent_values = [SEASONAL_RECENT[season] for season in seasons]

    if not all(np.isfinite(value) for value in baseline_values + recent_values):
        return _empty_chart("Seasonal observations are not available for both comparison periods.")

    fig = _base_figure()
    fig.update_layout(
        barmode="group",
        bargap=0.28,
        bargroupgap=0.12,
        showlegend=True,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 9, "color": "#EAF4F4"},
            "bgcolor": "rgba(0,0,0,0)",
        },
        margin={"l": 68, "r": 24, "t": 78, "b": 75},
        hovermode="x unified",
    )

    fig.add_trace(
        go.Bar(
            x=seasons,
            y=baseline_values,
            name=f"{BASELINE_START}–{BASELINE_END} average",
            marker={"color": "#63C7F2", "opacity": 0.82},
            text=[f"{value:+.2f}" for value in baseline_values],
            textposition="outside",
            textfont={"size": 9, "color": "#DDF4FF"},
            cliponaxis=False,
            hovertemplate="%{x}<br>Early-record mean: %{y:+.2f} °C<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=seasons,
            y=recent_values,
            name=f"{RECENT_START}–{RECENT_END} average",
            marker={"color": "#FFB36B", "opacity": 0.92},
            text=[f"{value:+.2f}" for value in recent_values],
            textposition="outside",
            textfont={"size": 9, "color": "#FFF0D9"},
            cliponaxis=False,
            hovertemplate="%{x}<br>Recent mean: %{y:+.2f} °C<extra></extra>",
        )
    )

    lower = min(0.0, min(baseline_values)) - 0.12
    upper = max(recent_values) + 0.28
    fig.update_layout(
        xaxis={
            "title": "Season",
            "categoryorder": "array",
            "categoryarray": seasons,
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "title": "Mean temperature anomaly (°C)",
            "range": [lower, upper],
            "tickformat": "+.1f",
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": True,
            "zerolinecolor": "rgba(235,245,245,0.52)",
        },
    )
    return fig


annual_temperature_chart = build_annual_temperature_chart()
seasonal_comparison_chart = build_seasonal_comparison_chart()

if LATEST_SOURCE_YEAR > LATEST_YEAR:
    _annual_coverage_note = (
        f"The latest source year ({LATEST_SOURCE_YEAR}) is excluded because its "
        "annual anomaly is incomplete. "
    )
else:
    _annual_coverage_note = (
        "Years without a valid annual anomaly are excluded from the annual trend. "
    )


# ============================================================================
# PAGE LAYOUT — SAME STRUCTURE AS THE OVERVIEW
# ============================================================================

layout = html.Div(
    [
        # 1. HEADER AND NAVIGATION
        html.Header(
            [
                html.H1(
                    "GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD",
                    className="main-title",
                ),
                html.P(
                    "Understanding climate change, emissions "
                    "and the global energy transition",
                    className="main-subtitle",
                ),
                html.Div(
                   [
                html.Span("LAST UPDATED", className="update-label"),
                html.Span(LAST_UPDATED, className="update-date"),
                    ],
                  className="last-update-badge",
                ),
                html.Nav(
                    [
                        dcc.Link("Overview", href="/", className="nav-link"),
                        dcc.Link("Temperature", href="/temperature", className="nav-link active"),
                        dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link"),
                        dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
                        dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
                    ],
                    className="navigation",
                ),
            ],
            className="header",
        ),

        # 2. MAIN QUESTION (retained for structural consistency; hidden by shared CSS)
        html.Section(
            [
                html.H2(
                    "How has global temperature changed, and how does warming vary by season?",
                    className="section-heading",
                ),
                html.P(
                    "The temperature page explores annual global temperature anomalies, "
                    "the smoothed long-term trend, and differences across the four seasons.",
                    className="intro-text",
                ),
            ],
            className="intro-section",
        ),

        # 3. TEMPERATURE KPI CARDS
        html.Section(
            [kpi_card(*item) for item in KPI_VALUES],
            className="kpi-container",
        ),

        # 4. TWO-CHART ANALYTICS ROW — same two-column layout as Overview
        html.Div(
            [
                html.Section(
                    [
                        html.H2(
                            f"How has global temperature changed since {int(ANNUAL.index.min())}?",
                            className="section-heading",
                        ),
                        html.P(
                            f"Annual anomalies from {int(ANNUAL.index.min())} to {LATEST_YEAR} "
                            "are shown with a trailing 10-year rolling mean. "
                            f"The highest annual value is {WARMEST_ANOMALY:+.2f} °C in {WARMEST_YEAR}. "
                            + _annual_coverage_note,
                            className="section-description",
                        ),
                        dcc.Graph(
                            id="temperature-annual-chart",
                            figure=annual_temperature_chart,
                            config={"displayModeBar": False, "responsive": True},
                            className="overview-plot hero-plot",
                        ),
                    ],
                    className="chart-section hero-section",
                ),
                html.Section(
                    [
                        html.H2(
                            "Which seasons show the strongest warming?",
                            className="section-heading",
                        ),
                        html.P(
                            f"The chart compares mean seasonal anomalies in {BASELINE_START}–{BASELINE_END} "
                            f"with {RECENT_START}–{RECENT_END}. "
                            f"{MOST_WARMED_SEASON} has the largest difference "
                            f"({SEASONAL_SHIFT[MOST_WARMED_SEASON]:+.2f} °C).",
                            className="section-description",
                        ),
                        dcc.Graph(
                            id="temperature-seasonal-chart",
                            figure=seasonal_comparison_chart,
                            config={"displayModeBar": False, "responsive": True},
                            className="overview-plot relationship-plot",
                        ),
                    ],
                    className="chart-section scatter-section seasonal-section",
                ),
            ],
            className="top-analytics-grid",
        ),

        # 5. KEY FINDINGS — four insights calculated from this temperature dataset
        html.Section(
            [
                html.H2("Key Findings", className="section-heading"),
                html.Div(
                    [
                        finding_card("01", FINDING_TEXTS[0][0], FINDING_TEXTS[0][1]),
                        finding_card("02", FINDING_TEXTS[1][0], FINDING_TEXTS[1][1]),
                        finding_card("03", FINDING_TEXTS[2][0], FINDING_TEXTS[2][1]),
                        finding_card("04", FINDING_TEXTS[3][0], FINDING_TEXTS[3][1]),
                    ],
                    className="findings-grid",
                ),
            ],
            className="findings-section",
        ),

        # 6. EXPLORE THE DATA — same cards and destinations as Overview
        html.Section(
            [
                html.H2("Explore the Data", className="section-heading"),
                html.Div(
                    [
                        topic_card(
                            "Global climate",
                            "Explore global warming patterns "
                            "and temperature variability.",
                            "/"
                        ),
                        topic_card(
                            "Atmospheric CO₂",
                            "Explore the long-term atmospheric CO₂ record.",
                            "/co2",
                        ),
                        topic_card(
                            "CO₂ Emissions",
                            "Explore global and country-level emissions.",
                            "/emissions",
                        ),
                        topic_card(
                            "Renewable Energy",
                            "Explore renewable-energy adoption across countries.",
                            "/renewable-energy",
                        ),
                    ],
                    className="topics-grid",
                ),
            ],
            className="explore-section",
        ),

        # 7. FOOTER — same structure and links as Overview, temperature-specific method note
        html.Footer(
            [
                html.Div(
                    [
                        html.H2("Data & Methodology", className="footer-heading"),
                        html.P(
                            "NASA GISTEMP • Global annual and seasonal temperature anomalies",
                            className="footer-text",
                        ),
                        html.P(
                            (
                                f"Annual chart covers {int(ANNUAL.index.min())}–{LATEST_YEAR}. "
                                + _annual_coverage_note
                                + f"Seasonal bars compare {BASELINE_START}–{BASELINE_END} with "
                                + f"{RECENT_START}–{RECENT_END}; differences are period-average anomalies, not forecasts."
                            ),
                            className="footer-text",
                        ),
                    ],
                    className="footer-section",
                ),
                html.Div(
                    [
                        html.H2("Let's Work Together", className="footer-heading"),
                        html.P(
                            "I'm open to Data Analyst and Data Science "
                            "internship and entry-level opportunities.",
                            className="footer-text",
                        ),
                        html.Div(
                            [
                                html.A(
                                    "LinkedIn",
                                    href="https://www.linkedin.com/in/aditya-kumar-6425b2364/",
                                    target="_blank",
                                    className="footer-link",
                                ),
                                html.A(
                                    "GitHub",
                                    href="https://github.com/Aditya5235",
                                    target="_blank",
                                    className="footer-link",
                                ),
                                html.A(
                                    "Resume",
                                    href="/assets/resume.pdf",
                                    target="_blank",
                                    className="footer-link",
                                ),
                                html.A(
                                    "Email Me",
                                    href="mailto:adityaanalytics01@gmail.com",
                                    className="footer-link",
                                ),
                            ],
                            className="footer-links",
                        ),
                    ],
                    className="footer-section",
                ),
            ],
            className="dashboard-footer",
        ),
    ],
    className="dashboard temperature-dashboard",
)

