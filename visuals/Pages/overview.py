"""Overview page for the Global Climate & Sustainability Dashboard.

The page reads the four cleaned Parquet datasets from data/processed and
computes all KPIs, charts, and findings from those files at application start.
"""

from pathlib import Path
import math
from datetime import datetime

import dash
from dash import Input, Output, callback, dcc, html, register_page
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import json


 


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
    """Find the project's data/processed folder without relying on CWD."""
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

    # Keep the usual project-relative location as the explicit failure path.
    return Path.cwd().resolve() / "data" / "processed"


PROCESSED_DATA_DIR = _find_processed_data_dir()

_DATA_FILE_CANDIDATES = {
    "Atmos_CO₂_clean": (
        "Atmos_CO₂_clean.parquet",
        "Atmos_CO#U2082_clean.parquet",
        "Atmos_CO2_clean.parquet",
    ),
    "renewable_energy_clean": ("renewable_energy_clean.parquet",),
    "clean_tempAnomaly": ("clean_tempAnomaly.parquet",),
    "co2_emission_clean": ("co2_emission_clean.parquet",),
}


def load_processed(name: str) -> pd.DataFrame:
    """Load a processed Parquet file, accepting common CO₂ filename variants."""
    candidates = _DATA_FILE_CANDIDATES.get(name, (f"{name}.parquet",))
    for filename in candidates:
        path = PROCESSED_DATA_DIR / filename
        if path.is_file():
            try:
                return pd.read_parquet(path)
            except ImportError as exc:
                raise RuntimeError(
                    "Parquet support is missing. Install 'pyarrow' (recommended) "
                    "or 'fastparquet' in the environment running the Dash app."
                ) from exc

    available = sorted(p.name for p in PROCESSED_DATA_DIR.glob("*.parquet"))
    raise FileNotFoundError(
        f"Could not find {name}.parquet in {PROCESSED_DATA_DIR}. "
        f"Available Parquet files: {available or 'none'}"
    )


co2 = load_processed("Atmos_CO₂_clean")
renewables = load_processed("renewable_energy_clean")
temp = load_processed("clean_tempAnomaly")
co2_emission = load_processed("co2_emission_clean")


# Validate the source columns once, with a useful error instead of a later
# Plotly traceback if a different file version is accidentally supplied.
_REQUIRED_COLUMNS = {
    "atmospheric CO₂": {"year", "month", "Monthly_CO2_ppm", "Deseasonalized_CO2_ppm"},
    "renewable energy": {"year", "Country_code", "country", "total_renewable_energy(%)"},
    "temperature": {"Year", "Annual_anomaly"},
    "CO₂ emissions": {"date", "Country_code", "Country_name", "T_CO₂_emi(in mt)", "Co2_per_capita(in ton)"},
}

for _label, _required in _REQUIRED_COLUMNS.items():
    _frame = {
        "atmospheric CO₂": co2,
        "renewable energy": renewables,
        "temperature": temp,
        "CO₂ emissions": co2_emission,
    }[_label]
    _missing = _required.difference(_frame.columns)
    if _missing:
        raise ValueError(f"The {_label} dataset is missing required columns: {sorted(_missing)}")


# ============================================================================
# CLEAN ANNUAL SERIES AND COVERAGE RULES
# ============================================================================


def _numeric_copy(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a copy with requested fields converted to numeric values."""
    out = frame.copy()
    for column in columns:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    return out


def _annual_temperature(frame: pd.DataFrame) -> pd.Series:
    data = _numeric_copy(frame, ["Year", "Annual_anomaly"])
    data = data.dropna(subset=["Year", "Annual_anomaly"])
    data["Year"] = data["Year"].astype(int)
    data = data[np.isfinite(data["Annual_anomaly"])]
    return data.groupby("Year")["Annual_anomaly"].mean().sort_index()


def _annual_atmospheric_co2(frame: pd.DataFrame, require_full_year: bool = True) -> pd.Series:
    """Annual mean of deseasonalized monthly CO₂; optionally require 12 months."""
    value_col = (
        "Deseasonalized_CO2_ppm"
        if "Deseasonalized_CO2_ppm" in frame.columns
        else "Monthly_CO2_ppm"
    )
    data = _numeric_copy(frame, ["year", "month", value_col])
    data = data.dropna(subset=["year", "month", value_col])
    data = data[np.isfinite(data[value_col])]
    data["year"] = data["year"].astype(int)
    annual = data.groupby("year").agg(
        value=(value_col, "mean"),
        months=("month", "nunique"),
    )
    if require_full_year:
        annual = annual.loc[annual["months"] == 12]
    return annual["value"].sort_index()


def _annual_emissions(frame: pd.DataFrame) -> pd.Series:
    data = _numeric_copy(frame, ["date", "T_CO₂_emi(in mt)"])
    data = data.dropna(subset=["date", "T_CO₂_emi(in mt)"])
    data = data[np.isfinite(data["T_CO₂_emi(in mt)"])]
    data["date"] = data["date"].astype(int)
    return data.groupby("date")["T_CO₂_emi(in mt)"].sum(min_count=1).sort_index()


def _renewable_annual(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Annual country means plus counts; return the 90%-coverage threshold."""
    data = _numeric_copy(frame, ["year", "total_renewable_energy(%)"])
    data["Country_code"] = data["Country_code"].astype(str).str.strip().str.upper()
    data = data.dropna(subset=["year", "total_renewable_energy(%)", "Country_code"])
    data = data[np.isfinite(data["total_renewable_energy(%)"])]
    data["year"] = data["year"].astype(int)

    annual = data.groupby("year").agg(
        mean_share=("total_renewable_energy(%)", "mean"),
        median_share=("total_renewable_energy(%)", "median"),
        country_count=("Country_code", "nunique"),
    ).sort_index()

    max_coverage = int(annual["country_count"].max()) if not annual.empty else 0
    threshold = max(1, math.ceil(max_coverage * 0.90)) if max_coverage else 1
    return annual, threshold


def _yearly_coverage(frame: pd.DataFrame, year_col: str) -> pd.Series:
    data = frame[[year_col, "Country_code"]].copy()
    data[year_col] = pd.to_numeric(data[year_col], errors="coerce")
    data["Country_code"] = data["Country_code"].astype(str).str.strip().str.upper()
    data = data.dropna(subset=[year_col, "Country_code"])
    data[year_col] = data[year_col].astype(int)
    return data.groupby(year_col)["Country_code"].nunique().sort_index()


TEMP_ANNUAL = _annual_temperature(temp)
CO2_ANNUAL = _annual_atmospheric_co2(co2, require_full_year=True)
EMISSIONS_ANNUAL = _annual_emissions(co2_emission)
RENEWABLE_ANNUAL, RENEWABLE_COVERAGE_THRESHOLD = _renewable_annual(renewables)
RENEWABLE_VALID_YEARS = RENEWABLE_ANNUAL.index[
    RENEWABLE_ANNUAL["country_count"] >= RENEWABLE_COVERAGE_THRESHOLD
]


def _common_annual_data() -> tuple[pd.DataFrame, int, int]:
    """Create a common-year frame, excluding incomplete/low-coverage years."""
    common = set(TEMP_ANNUAL.index.astype(int))
    common &= set(CO2_ANNUAL.index.astype(int))
    common &= set(EMISSIONS_ANNUAL.index.astype(int))
    common &= set(RENEWABLE_VALID_YEARS.astype(int))

    years = sorted(common)
    if not years:
        return pd.DataFrame(), 0, 0

    annual = pd.DataFrame(
        {
            "Temperature anomaly": TEMP_ANNUAL,
            "Atmospheric CO₂": CO2_ANNUAL,
            "CO₂ emissions": EMISSIONS_ANNUAL,
            "Renewable energy share": RENEWABLE_ANNUAL["mean_share"],
        }
    ).loc[years]
    annual = annual.replace([np.inf, -np.inf], np.nan).dropna()
    if annual.empty:
        return annual, 0, 0
    return annual, int(annual.index.min()), int(annual.index.max())


COMMON_ANNUAL, COMMON_BASE_YEAR, COMMON_LATEST_YEAR = _common_annual_data()


def _percent_change(start: float, end: float) -> float:
    if not np.isfinite(start) or start == 0 or not np.isfinite(end):
        return np.nan
    return (end / start - 1) * 100


if not COMMON_ANNUAL.empty:
    _common_co2_change = _percent_change(
        COMMON_ANNUAL.iloc[0]["Atmospheric CO₂"], COMMON_ANNUAL.iloc[-1]["Atmospheric CO₂"]
    )
    _common_emissions_change = _percent_change(
        COMMON_ANNUAL.iloc[0]["CO₂ emissions"], COMMON_ANNUAL.iloc[-1]["CO₂ emissions"]
    )
    _common_renewables_change = _percent_change(
        COMMON_ANNUAL.iloc[0]["Renewable energy share"],
        COMMON_ANNUAL.iloc[-1]["Renewable energy share"],
    )
    _common_temperature_change = (
        COMMON_ANNUAL.iloc[-1]["Temperature anomaly"]
        - COMMON_ANNUAL.iloc[0]["Temperature anomaly"]
    )
else:
    _common_co2_change = _common_emissions_change = _common_renewables_change = np.nan
    _common_temperature_change = np.nan


def _latest_renewable_comparison_year() -> int:
    """Latest high-coverage year also represented in emissions data."""
    emission_coverage = _yearly_coverage(co2_emission, "date")
    max_emission_coverage = int(emission_coverage.max()) if not emission_coverage.empty else 0
    emission_valid = set(
        emission_coverage[emission_coverage >= math.ceil(max_emission_coverage * 0.90)].index.astype(int)
    )
    matches = sorted(set(RENEWABLE_VALID_YEARS.astype(int)) & emission_valid)
    return matches[-1] if matches else 2021


COMPARISON_YEAR = _latest_renewable_comparison_year()


# ============================================================================
# KPI VALUES AND DATA-DERIVED FINDINGS
# ============================================================================


def _format_number(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}"


def _safe_float(value, default=np.nan) -> float:
    try:
        result = float(value)
        return result if np.isfinite(result) else default
    except (TypeError, ValueError):
        return default


# Latest complete temperature annual value (2026 is intentionally excluded
# because the source file has no Annual_anomaly value for that year).
_temp_valid = TEMP_ANNUAL.dropna()
_latest_temp_year = int(_temp_valid.index.max())
_latest_temp_value = _safe_float(_temp_valid.loc[_latest_temp_year])
_warmest_temp_year = int(_temp_valid.idxmax())
_warmest_temp_value = _safe_float(_temp_valid.max())

# Latest available deseasonalized monthly atmospheric CO₂ observation.
_co2_value_column = (
    "Deseasonalized_CO2_ppm" if "Deseasonalized_CO2_ppm" in co2.columns else "Monthly_CO2_ppm"
)
_co2_monthly = _numeric_copy(co2, ["year", "month", _co2_value_column])
_co2_monthly = _co2_monthly.dropna(subset=["year", "month", _co2_value_column])
_co2_monthly = _co2_monthly.sort_values(["year", "month"])
_latest_co2_row = _co2_monthly.iloc[-1]
_latest_co2_year = int(_latest_co2_row["year"])
_latest_co2_month = int(_latest_co2_row["month"])
_latest_co2_value = _safe_float(_latest_co2_row[_co2_value_column])
_month_label = pd.Timestamp(year=_latest_co2_year, month=_latest_co2_month, day=1).strftime("%b %Y")

# Latest annual sum of country-level CO₂ emissions in the source file.
_emissions_numeric = _numeric_copy(
    co2_emission,
    ["date", "T_CO₂_emi(in mt)", "Co2_per_capita(in ton)"],
)
_emissions_numeric["Country_code"] = _emissions_numeric["Country_code"].astype(str).str.strip().str.upper()
_emissions_numeric["Country_name"] = _emissions_numeric["Country_name"].astype(str)
_emissions_numeric = _emissions_numeric.dropna(subset=["date", "T_CO₂_emi(in mt)"])
_emissions_numeric["date"] = _emissions_numeric["date"].astype(int)
_latest_emissions_year = int(EMISSIONS_ANNUAL.index.max())
_latest_emissions_total = _safe_float(EMISSIONS_ANNUAL.loc[_latest_emissions_year])
_latest_emissions_rows = _emissions_numeric.loc[
    _emissions_numeric["date"] == _latest_emissions_year
].copy()
_latest_emissions_country_count = int(_latest_emissions_rows["Country_code"].nunique())

# Latest renewable-energy year with at least 90% of the maximum country coverage.
_latest_renewable_year = int(RENEWABLE_VALID_YEARS.max())
_latest_renewable_stats = RENEWABLE_ANNUAL.loc[_latest_renewable_year]
_latest_renewable_mean = _safe_float(_latest_renewable_stats["mean_share"])
_latest_renewable_median = _safe_float(_latest_renewable_stats["median_share"])
_latest_renewable_count = int(_latest_renewable_stats["country_count"])
_latest_renewable_data_year = int(RENEWABLE_ANNUAL.index.max())
_latest_renewable_data_count = int(RENEWABLE_ANNUAL.loc[_latest_renewable_data_year, "country_count"])
if _latest_renewable_data_year > _latest_renewable_year:
    _renewable_coverage_note = (
        f" The {_latest_renewable_data_year} file year has only "
        f"{_latest_renewable_data_count} country records, so it is excluded from "
        "the high-coverage comparison."
    )
else:
    _renewable_coverage_note = ""

# Dataset-level long-run atmospheric CO₂ comparison uses complete calendar years.
_co2_full_year_start = int(CO2_ANNUAL.index.min())
_co2_full_year_end = int(CO2_ANNUAL.index.max())
_co2_first_full_year_value = _safe_float(CO2_ANNUAL.loc[_co2_full_year_start])
_co2_last_full_year_value = _safe_float(CO2_ANNUAL.loc[_co2_full_year_end])
_co2_long_run_pct = (
    (_co2_last_full_year_value / _co2_first_full_year_value - 1) * 100
    if _co2_first_full_year_value
    else np.nan
)

# Emissions change from 1990 to the latest reported year.
_emissions_baseline_year = 1990 if 1990 in EMISSIONS_ANNUAL.index else int(EMISSIONS_ANNUAL.index.min())
_emissions_baseline_value = _safe_float(EMISSIONS_ANNUAL.loc[_emissions_baseline_year])
_emissions_long_run_pct = (
    (_latest_emissions_total / _emissions_baseline_value - 1) * 100
    if _emissions_baseline_value
    else np.nan
)

# Top three country shares in the latest emissions year.
_top_emissions_countries = (
    _latest_emissions_rows.groupby("Country_name")["T_CO₂_emi(in mt)"]
    .sum()
    .sort_values(ascending=False)
)
_top_three_names = list(_top_emissions_countries.head(3).index)
_top_three_share = (
    float(_top_emissions_countries.head(3).sum() / _latest_emissions_total * 100)
    if _latest_emissions_total
    else np.nan
)

# Cross-country renewable share / CO₂-per-capita relationship for the most
# recent well-covered overlap year. These figures are also shown in the chart.
_ren_y = _numeric_copy(
    renewables.loc[pd.to_numeric(renewables["year"], errors="coerce") == COMPARISON_YEAR],
    ["total_renewable_energy(%)"],
)
_ren_y["Country_code"] = _ren_y["Country_code"].astype(str).str.strip().str.upper()
_em_y = _emissions_numeric.loc[_emissions_numeric["date"] == COMPARISON_YEAR].copy()
_renewable_country = _ren_y.groupby("Country_code", as_index=False).agg(
    country_from_renewables=("country", "first"),
    renewable_share=("total_renewable_energy(%)", "mean"),
)
_emissions_country = _em_y.groupby("Country_code", as_index=False).agg(
    country_from_emissions=("Country_name", "first"),
    co2_per_capita=("Co2_per_capita(in ton)", "mean"),
)
_RENEWABLE_EMISSIONS_COMPARISON = _renewable_country.merge(
    _emissions_country, on="Country_code", how="inner"
)
_RENEWABLE_EMISSIONS_COMPARISON = _RENEWABLE_EMISSIONS_COMPARISON.replace(
    [np.inf, -np.inf], np.nan
).dropna(subset=["renewable_share", "co2_per_capita"])
_RENEWABLE_EMISSIONS_COMPARISON = _RENEWABLE_EMISSIONS_COMPARISON.loc[
    _RENEWABLE_EMISSIONS_COMPARISON["co2_per_capita"] > 0
].copy()
_RENEWABLE_PEARSON = _safe_float(
    _RENEWABLE_EMISSIONS_COMPARISON["renewable_share"].corr(
        _RENEWABLE_EMISSIONS_COMPARISON["co2_per_capita"]
    )
)
_RENEWABLE_SPEARMAN = _safe_float(
    _RENEWABLE_EMISSIONS_COMPARISON["renewable_share"].corr(
        _RENEWABLE_EMISSIONS_COMPARISON["co2_per_capita"], method="spearman"
    )
)

# Atmospheric CO₂ / temperature relationship: complete NOAA calendar years
# only, matched to years with a valid annual temperature anomaly.
_CO2_TEMP_COMPARISON = pd.concat(
    [CO2_ANNUAL.rename("atmospheric_co2_ppm"), TEMP_ANNUAL.rename("temperature_anomaly")],
    axis=1,
    join="inner",
).dropna().sort_index()
_CO2_TEMP_YEARS = _CO2_TEMP_COMPARISON.index.to_numpy(dtype=float)
_CO2_TEMP_PEARSON = _safe_float(
    _CO2_TEMP_COMPARISON["atmospheric_co2_ppm"].corr(
        _CO2_TEMP_COMPARISON["temperature_anomaly"]
    )
)
_CO2_TEMP_SPEARMAN = _safe_float(
    _CO2_TEMP_COMPARISON["atmospheric_co2_ppm"].corr(
        _CO2_TEMP_COMPARISON["temperature_anomaly"], method="spearman"
    )
)
if len(_CO2_TEMP_COMPARISON) >= 3 and np.unique(_CO2_TEMP_YEARS).size >= 2:
    _co2_residuals = _CO2_TEMP_COMPARISON["atmospheric_co2_ppm"].to_numpy() - np.polyval(
        np.polyfit(_CO2_TEMP_YEARS, _CO2_TEMP_COMPARISON["atmospheric_co2_ppm"].to_numpy(), 1),
        _CO2_TEMP_YEARS,
    )
    _temp_residuals = _CO2_TEMP_COMPARISON["temperature_anomaly"].to_numpy() - np.polyval(
        np.polyfit(_CO2_TEMP_YEARS, _CO2_TEMP_COMPARISON["temperature_anomaly"].to_numpy(), 1),
        _CO2_TEMP_YEARS,
    )
    _CO2_TEMP_DETRENDED_PEARSON = _safe_float(np.corrcoef(_co2_residuals, _temp_residuals)[0, 1])
else:
    _CO2_TEMP_DETRENDED_PEARSON = np.nan

# Four finding cards are data-derived and update when the processed data changes.
FINDING_TEXTS = [
    (
        "Global temperature",
        f"The latest complete annual anomaly is {_latest_temp_value:+.2f} °C ({_latest_temp_year}). "
        f"The highest annual value in this dataset is {_warmest_temp_value:+.2f} °C "
        f"({_warmest_temp_year}); the 2026 annual value is incomplete."
    ),
    (
        "Atmospheric CO₂",
        f"The full-year deseasonalized mean rose from {_co2_first_full_year_value:.1f} ppm "
        f"({_co2_full_year_start}) to {_co2_last_full_year_value:.1f} ppm "
        f"({_co2_full_year_end}), a {_co2_long_run_pct:.1f}% increase. Across "
        f"{len(_CO2_TEMP_COMPARISON)} matched full years, its level correlation with "
        f"temperature is r={_CO2_TEMP_PEARSON:.2f} (linear-time-detrended r="
        f"{_CO2_TEMP_DETRENDED_PEARSON:.2f}). Latest monthly value: "
        f"{_latest_co2_value:.2f} ppm ({_month_label})."
    ),
    (
        "CO₂ emissions",
        f"Reported country totals summed to {_latest_emissions_total:,.1f} Mt in "
        f"{_latest_emissions_year}, across {_latest_emissions_country_count} countries "
        f"({_emissions_long_run_pct:+.1f}% vs {_emissions_baseline_year}). "
        f"{', '.join(_top_three_names)} accounted for {_top_three_share:.1f}% of that sum."
    ),
    (
        "Renewable energy",
        f"In {_latest_renewable_year}, the unweighted country mean was "
        f"{_latest_renewable_mean:.1f}% (median {_latest_renewable_median:.1f}%) "
        f"across {_latest_renewable_count} country records.{_renewable_coverage_note} "
        f"In {COMPARISON_YEAR}, renewable share vs CO₂ per capita has Pearson "
        f"r={_RENEWABLE_PEARSON:.2f} and Spearman ρ={_RENEWABLE_SPEARMAN:.2f} "
        f"(n={len(_RENEWABLE_EMISSIONS_COMPARISON)})."
    ),
]


# ============================================================================
# PAGE REGISTRATION AND CARD HELPERS
# ============================================================================

register_page(
    __name__,
    path="/",
    name="Overview",
    title="Global Climate & Sustainability Dashboard",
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
# PLOTLY CHART STYLE AND BUILDERS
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
        margin={"l": 70, "r": 70, "t": 66, "b": 100},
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
        uirevision="overview-climate-data",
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


def build_climate_trend_chart() -> go.Figure:
    """Compare indexed climate/energy indicators over their reliable overlap."""
    if COMMON_ANNUAL.empty:
        return _empty_chart(
            "The four datasets do not have a common year with valid observations."
        )

    annual = COMMON_ANNUAL.copy()
    base_year = COMMON_BASE_YEAR
    latest_year = COMMON_LATEST_YEAR
    base_temperature = float(annual.loc[base_year, "Temperature anomaly"])

    fig = _base_figure(CHART_HEIGHT)
    fig.update_layout(
        showlegend=True,
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.24,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 10, "color": "#EAF4F4"},
            "bgcolor": "rgba(0,0,0,0)",
        },
        margin={"l": 72, "r": 76, "t": 58, "b": 112},
        hovermode="x unified",
    )

    indexed_series = [
        ("Atmospheric CO₂", "Atmospheric CO₂", "#63C7F2"),
        ("CO₂ emissions", "CO₂ emissions", "#B69CFF"),
        ("Renewable energy share", "Renewable share", "#55D6A5"),
    ]

    for column, label, line_color in indexed_series:
        baseline = float(annual.loc[base_year, column])
        if not np.isfinite(baseline) or baseline == 0:
            continue
        indexed_values = annual[column] / baseline * 100
        fig.add_trace(
            go.Scatter(
                x=annual.index.astype(int),
                y=indexed_values,
                mode="lines+markers",
                name=label,
                line={"width": 2.8, "color": line_color},
                marker={"size": 4, "color": line_color},
                hovertemplate=(
                    "%{x}<br>Index: %{y:.1f}"
                    f"<br>Base year: {base_year} = 100"
                    "<extra>%{fullData.name}</extra>"
                ),
            )
        )

    temperature_change = annual["Temperature anomaly"] - base_temperature
    fig.add_trace(
        go.Scatter(
            x=annual.index.astype(int),
            y=temperature_change,
            mode="lines+markers",
            name="Temperature change",
            yaxis="y2",
            line={"width": 2.8, "color": "#FFB36B", "dash": "dot"},
            marker={"size": 4, "color": "#FFB36B"},
            hovertemplate=(
                "%{x}<br>Change from "
                f"{base_year}: %{{y:+.2f}} °C"
                "<extra>%{fullData.name}</extra>"
            ),
        )
    )

    fig.add_hline(
        y=100,
        line_dash="dash",
        line_width=1,
        line_color="rgba(235,245,245,0.38)",
        annotation_text=f"Index baseline ({base_year} = 100)",
        annotation_position="bottom right",
        annotation_font={"size": 9, "color": "rgba(235,245,245,0.70)"},
    )

    fig.update_layout(
        xaxis={
            "title": "Year",
            "dtick": 5,
            "range": [base_year - 0.5, latest_year + 0.5],
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "title": "Indexed value (base year = 100)",
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": False,
        },
        yaxis2={
            "title": {
                "text": "Temperature anomaly change (°C)",
                "font": {"color": "#FFB36B", "size": 11},
            },
            "overlaying": "y",
            "side": "right",
            "showgrid": False,
            "zeroline": True,
            "zerolinecolor": "rgba(255,179,107,0.36)",
            "tickfont": {"color": "#FFB36B", "size": 10},
        },
    )

    return fig


def _add_log_trendline(fig: go.Figure, x_values: np.ndarray, y_values: np.ndarray) -> None:
    """Fit a straight trend in log10(y), matching the scatter's log y-axis."""
    x_values = np.asarray(x_values, dtype=float)
    y_values = np.asarray(y_values, dtype=float)
    valid = np.isfinite(x_values) & np.isfinite(y_values) & (y_values > 0)
    x_values, y_values = x_values[valid], y_values[valid]
    if len(x_values) < 2 or np.unique(x_values).size < 2:
        return
    slope, intercept = np.polyfit(x_values, np.log10(y_values), 1)
    x_line = np.linspace(float(x_values.min()), float(x_values.max()), 100)
    y_line = np.power(10.0, slope * x_line + intercept)
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=y_line,
            mode="lines",
            name="Log-linear trend",
            line={"color": "#FFB36B", "width": 2.2, "dash": "dash"},
            hoverinfo="skip",
        )
    )


def _add_linear_trendline(fig: go.Figure, x_values: np.ndarray, y_values: np.ndarray) -> None:
    x_values = np.asarray(x_values, dtype=float)
    y_values = np.asarray(y_values, dtype=float)
    valid = np.isfinite(x_values) & np.isfinite(y_values)
    x_values, y_values = x_values[valid], y_values[valid]
    if len(x_values) < 2 or np.unique(x_values).size < 2:
        return
    slope, intercept = np.polyfit(x_values, y_values, 1)
    x_line = np.linspace(float(x_values.min()), float(x_values.max()), 100)
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=slope * x_line + intercept,
            mode="lines",
            name="Linear trend",
            line={"color": "#FFB36B", "width": 2.2, "dash": "dash"},
            hoverinfo="skip",
        )
    )


def build_renewable_emissions_scatter() -> go.Figure:
    """Country-level renewable share vs CO₂ emissions per capita."""
    comparison = _RENEWABLE_EMISSIONS_COMPARISON.copy()
    if len(comparison) < 2:
        return _empty_chart(
            f"Not enough matched country observations for {title_year}."
        )

    x = comparison["renewable_share"].to_numpy(dtype=float)
    y = comparison["co2_per_capita"].to_numpy(dtype=float)
    country_names = comparison["country_from_emissions"].fillna(
        comparison["country_from_renewables"]
    ).astype(str).to_numpy()

    fig = _base_figure(CHART_HEIGHT)
    fig.update_layout(
        margin={"l": 76, "r": 52, "t": 68, "b": 90},
        hovermode="closest",
        showlegend=False,
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Countries",
            customdata=np.column_stack([country_names]),
            marker={
                "size": 8,
                "color": "#55D6A5",
                "opacity": 0.78,
                "line": {"width": 0.65, "color": "rgba(235,250,250,0.65)"},
            },
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Renewable energy share: %{x:.1f}%<br>"
                "CO₂ emissions per capita: %{y:.3f} tonnes/person"
                "<extra></extra>"
            ),
        )
    )
    _add_log_trendline(fig, x, y)

    fig.add_annotation(
        text=(
            f"Pearson r: {_RENEWABLE_PEARSON:.2f}"
            f" &nbsp;|&nbsp; Spearman ρ: {_RENEWABLE_SPEARMAN:.2f}"
            f" &nbsp;|&nbsp; Countries: {len(comparison)}"
        ),
        xref="paper",
        yref="paper",
        x=0.02,
        y=1.08,
        showarrow=False,
        xanchor="left",
        yanchor="top",
        bgcolor="rgba(5,35,42,0.78)",
        bordercolor="rgba(220,240,240,0.20)",
        borderwidth=1,
        borderpad=5,
        font={"size": 10, "color": "#EAF4F4"},
    )
    fig.update_layout(
        xaxis={
            "title": "Renewable energy share (%)",
            "range": [0, 100],
            "dtick": 20,
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "title": "CO₂ emissions per capita (tonnes/person, log scale)",
            "type": "log",
            "dtick": 1,
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": False,
            "exponentformat": "none",
            "showexponent": "none",
        },
    )
    return fig


def build_atmospheric_temperature_scatter() -> go.Figure:
    """Annual full-year atmospheric CO₂ vs NASA annual temperature anomaly."""
    comparison = _CO2_TEMP_COMPARISON.copy()
    if len(comparison) < 2:
        return _empty_chart(
            "Not enough complete calendar years to compare atmospheric CO₂ and temperature."
        )

    x = comparison["atmospheric_co2_ppm"].to_numpy(dtype=float)
    y = comparison["temperature_anomaly"].to_numpy(dtype=float)
    years = comparison.index.to_numpy(dtype=int)

    fig = _base_figure(CHART_HEIGHT)
    fig.update_layout(
        margin={"l": 76, "r": 96, "t": 68, "b": 90},
        hovermode="closest",
        showlegend=False,
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Annual observations",
            customdata=years.reshape(-1, 1),
            marker={
                "size": 8,
                "color": years,
                "colorscale": "Viridis",
                "showscale": True,
                "opacity": 0.88,
                "line": {"width": 0.55, "color": "rgba(235,250,250,0.60)"},
                "colorbar": {
                    "title": {"text": "Year", "font": {"size": 10}},
                    "thickness": 9,
                    "len": 0.76,
                    "tickfont": {"size": 9},
                    "outlinewidth": 0,
                },
            },
            hovertemplate=(
                "Year: %{customdata[0]}<br>"
                "Annual atmospheric CO₂: %{x:.1f} ppm<br>"
                "Global temperature anomaly: %{y:+.2f} °C"
                "<extra></extra>"
            ),
        )
    )
    _add_linear_trendline(fig, x, y)

    fig.add_annotation(
        text=(
            f"Level correlation r: {_CO2_TEMP_PEARSON:.2f}"
            f" &nbsp;|&nbsp; Detrended r: {_CO2_TEMP_DETRENDED_PEARSON:.2f}"
            f" &nbsp;|&nbsp; Complete years: {len(comparison)}"
        ),
        xref="paper",
        yref="paper",
        x=0.02,
        y=1.08,
        showarrow=False,
        xanchor="left",
        yanchor="top",
        bgcolor="rgba(5,35,42,0.78)",
        bordercolor="rgba(220,240,240,0.20)",
        borderwidth=1,
        borderpad=5,
        font={"size": 10, "color": "#EAF4F4"},
    )
    fig.update_layout(
        xaxis={
            "title": "Annual mean deseasonalized atmospheric CO₂ (ppm)",
            "showgrid": False,
            "zeroline": False,
        },
        yaxis={
            "title": "Global temperature anomaly (°C)",
            "gridcolor": "rgba(220,240,240,0.13)",
            "zeroline": True,
            "zerolinecolor": "rgba(220,240,240,0.28)",
        },
    )
    return fig


def build_relationship_chart(selected_chart: str | None) -> go.Figure:
    if selected_chart == "atmospheric_temperature":
        return build_atmospheric_temperature_scatter()
    return build_renewable_emissions_scatter()


def _single_trend_chart(
    title: str,
    series: pd.Series,
    y_title: str,
    color: str,
    height: int = 280,
) -> go.Figure:
    """Real time-series figures for the existing (currently hidden) detail band."""
    clean = pd.to_numeric(series, errors="coerce").dropna().sort_index()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=clean.index.astype(int),
            y=clean.values,
            mode="lines",
            line={"width": 2.3, "color": color},
            name=title,
            hovertemplate=f"Year: %{{x}}<br>{y_title}: %{{y:,.2f}}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(5,35,42,0.18)",
        font={"color": "#EAF4F4", "size": 10},
        height=height,
        margin={"l": 50, "r": 20, "t": 35, "b": 45},
        showlegend=False,
        xaxis={"title": "Year", "showgrid": False},
        yaxis={"title": y_title, "gridcolor": "rgba(220,240,240,0.12)"},
    )
    return fig


# ============================================================================
# FIGURES AND CALLBACK
# ============================================================================

hero_chart = build_climate_trend_chart()
relationship_chart = build_relationship_chart("renewable_emissions")

# Populate the existing hidden indicator band with real series rather than
# leaving placeholder figures in the source file.
emissions_chart = _single_trend_chart(
    "Reported CO₂ emissions",
    EMISSIONS_ANNUAL,
    "Emissions (Mt)",
    "#B69CFF",
)
atmospheric_co2_chart = _single_trend_chart(
    "Atmospheric CO₂",
    CO2_ANNUAL,
    "Atmospheric CO₂ (ppm)",
    "#63C7F2",
)
temperature_chart = _single_trend_chart(
    "Global temperature anomaly",
    TEMP_ANNUAL,
    "Temperature anomaly (°C)",
    "#FFB36B",
)


@callback(
    Output("overview-relationship-chart", "figure"),
    Input("overview-relationship-selector", "value"),
)
def update_overview_relationship_chart(selected_chart: str) -> go.Figure:
    return build_relationship_chart(selected_chart)


# ============================================================================
# PAGE LAYOUT — SAME SECTIONS AND ORDER AS THE ORIGINAL OVERVIEW
# ============================================================================

layout = html.Div(
    [
        # 1. HEADER
        # html.Header(
        #     [
        #         html.H1(
        #             "GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD",
        #             className="main-title",
        #         ),
        #         html.P(
        #             "Understanding climate change, emissions "
        #             "and the global energy transition",
        #             className="main-subtitle",
        #         ),
        #         html.Nav(
        #             [
        #                 dcc.Link("Overview", href="/", className="nav-link active"),
        #                 dcc.Link("Temperature", href="/temperature", className="nav-link"),
        #                 dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link"),
        #                 dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
        #                 dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
        #             ],
        #             className="navigation",
        #         ),
        #     ],
        #     className="header",
        # ),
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

        # LAST UPDATED BADGE
        html.Div(
            [
                html.Span("LAST UPDATED", className="update-label"),
                html.Span(LAST_UPDATED, className="update-date"),
            ],
            className="last-update-badge",
        ),

        html.Nav(
            [
                dcc.Link("Overview", href="/", className="nav-link active"),
                dcc.Link("Temperature", href="/temperature", className="nav-link"),
                dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link"),
                dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
                dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
            ],
            className="navigation",
        ),
    ],
    className="header",
),
# layout = html.Div(
#     [
#         # 1. HEADER
#         html.Header(
#             [
#                 html.H1(
#                     "GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD",
#                     className="main-title",
#                 ),

#                 html.P(
#                     "Understanding climate change, emissions "
#                     "and the global energy transition",
#                     className="main-subtitle",
#                 ),

#                 # Last Updated
#                 html.Div(
#                     [
#                         html.Span("●", className="update-indicator"),
#                         html.Span("Last Updated", className="update-label"),
#                         html.Span(
#                             datetime.now().strftime("%d %b %Y"),
#                             className="update-date",
#                         ),
#                     ],
#                     className="last-updated",
#                 ),

#                 html.Nav(
#                     [
#                         dcc.Link("Overview", href="/", className="nav-link active"),
#                         dcc.Link("Temperature", href="/temperature", className="nav-link"),
#                         dcc.Link("Atmospheric CO₂", href="/co2", className="nav-link"),
#                         dcc.Link("CO₂ Emissions", href="/emissions", className="nav-link"),
#                         dcc.Link("Renewable Energy", href="/renewable-energy", className="nav-link"),
#                     ],
#                     className="navigation",
#                 ),
#             ],
#             className="header",
#         ),

        # 2. MAIN QUESTION (retained; hidden by the existing CSS treatment)
        html.Section(
            [
                html.H2(
                    "What is changing in the global climate and energy system?",
                    className="section-heading",
                ),
                html.P(
                    "Global temperature, atmospheric CO₂, CO₂ emissions and "
                    "renewable-energy adoption reveal different parts of the "
                    "climate and energy transition. This dashboard brings these "
                    "indicators together to examine how they have evolved over "
                    "time and how they are associated.",
                    className="intro-text",
                ),
            ],
            className="intro-section",
        ),

        # 3. KPI CARDS
        html.Section(
            [
                kpi_card(
                    "LATEST GLOBAL TEMPERATURE ANOMALY",
                    f"{_latest_temp_value:+.2f} °C",
                    f"Latest complete annual value • {_latest_temp_year}",
                ),
                kpi_card(
                    "ATMOSPHERIC CO₂",
                    f"{_latest_co2_value:.2f} ppm",
                    f"Deseasonalized monthly value • {_month_label}",
                ),
                kpi_card(
                    "REPORTED CO₂ EMISSIONS",
                    f"{_latest_emissions_total:,.1f} Mt",
                    f"Sum across {_latest_emissions_country_count} countries • {_latest_emissions_year}",
                ),
                kpi_card(
                    "AVERAGE COUNTRY RENEWABLE SHARE",
                    f"{_latest_renewable_mean:.1f}%",
                    f"Unweighted mean • {_latest_renewable_count} countries • {_latest_renewable_year}",
                ),
            ],
            className="kpi-container",
        ),

        # 4. HERO VISUALIZATION — same two-column arrangement
        html.Div(
            [
                # 4A. HERO TREND GRAPH
                html.Section(
                    [
                        html.H2(
                            "How have major climate and energy indicators changed?",
                            className="section-heading",
                        ),
                        html.P(
                            f"From {COMMON_BASE_YEAR} to {COMMON_LATEST_YEAR}, atmospheric CO₂ "
                            f"rose {_common_co2_change:+.1f}% and reported emissions rose "
                            f"{_common_emissions_change:+.1f}%; the country-average renewable "
                            f"share changed {_common_renewables_change:+.1f}% and the temperature "
                            f"anomaly increased {_common_temperature_change:+.2f} °C. Indexed lines "
                            f"use {COMMON_BASE_YEAR} = 100; temperature uses °C change. "
                            f"Low-coverage years are excluded.",
                            className="section-description",
                        ),
                        dcc.Graph(
                            id="overview-hero-chart",
                            figure=hero_chart,
                            config={"displayModeBar": False, "responsive": True},
                            className="overview-plot hero-plot",
                        ),
                    ],
                    className="chart-section hero-section",
                ),

                # 4B. RELATIONSHIP GRAPH + EXISTING SELECTOR
                html.Section(
                    [
                        html.H2(
                            "Explore Relationships Between Climate & Energy Indicators",
                            className="section-heading",
                        ),
                        html.P(
                            "Choose a relationship to investigate. The CO₂–temperature "
                            "view reports both the raw and time-detrended correlation; "
                            "correlation does not establish causation.",
                            className="section-description",
                        ),
                        dcc.Dropdown(
                            id="overview-relationship-selector",
                            options=[
                                {
                                    "label": "Renewable Energy vs CO₂ Emissions per Capita",
                                    "value": "renewable_emissions",
                                },
                                {
                                    "label": "Atmospheric CO₂ vs Temperature",
                                    "value": "atmospheric_temperature",
                                },
                            ],
                            value="renewable_emissions",
                            clearable=False,
                            searchable=False,
                            className="relationship-dropdown",
                            style={
                                "width": "100%",
                                "maxWidth": "360px",
                                "marginBottom": "10px",
                            },
                        ),
                        dcc.Graph(
                            id="overview-relationship-chart",
                            figure=relationship_chart,
                            config={"displayModeBar": False, "responsive": True},
                            className="overview-plot relationship-plot",
                        ),
                    ],
                    className="chart-section scatter-section",
                ),
            ],
            className="top-analytics-grid",
        ),

        # 6. CLIMATE INDICATOR STORY (kept in place; CSS currently hides this band)
        html.Section(
            [
                html.H2(
                    "How are emissions, atmospheric CO₂ and temperature evolving together?",
                    className="section-heading",
                ),
                html.P(
                    "Annual series from the same four processed datasets provide "
                    "additional context for the long-term evolution of each indicator.",
                    className="section-description",
                ),
                html.Div(
                    [
                        dcc.Graph(figure=emissions_chart, config={"displayModeBar": False, "responsive": True}),
                        dcc.Graph(figure=atmospheric_co2_chart, config={"displayModeBar": False, "responsive": True}),
                        dcc.Graph(figure=temperature_chart, config={"displayModeBar": False, "responsive": True}),
                    ],
                    className="indicator-grid",
                ),
            ],
            className="chart-section",
        ),

        # 7. KEY FINDINGS — four cards, one for each dataset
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

        # 8. EXPLORE THE DATA
        html.Section(
            [
                html.H2("Explore the Data", className="section-heading"),
                html.Div(
                    [
                        topic_card(
                            "Temperature",
                            "Explore global warming patterns and annual temperature variability.",
                            "/temperature",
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

        # 9. DATA & METHODOLOGY / FOOTER
        html.Footer(
            [
                html.Div(
                    [
                        html.H2("Data & Methodology", className="footer-heading"),
                        html.P(
                            "NASA GISTEMP • NOAA atmospheric CO₂ • "
                            "CO₂ emissions • Renewable energy",
                            className="footer-text",
                        ),
                        html.P(
                            "Annual indicators use complete years where applicable. "
                            "The overview excludes low-coverage renewable-energy years "
                            "from cross-indicator comparisons.",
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
    className="dashboard",
)
