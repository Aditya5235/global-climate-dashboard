import dash
from dash import html, dcc, register_page, Input, Output, callback
import plotly.graph_objects as go
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime




# =========================================================
# DATA LOAD FUNCTION
# =========================================================
def load_processed(name):
     
    return pd.read_parquet(f'data/processed/{name}.parquet')

# =========================================================
# LOADING DATA
# =========================================================
 
co2 = load_processed('Atmos_CO₂_clean')
renewables = load_processed('renewable_energy_clean')
temp = load_processed('clean_tempAnomaly')
co2_emission = load_processed('co2_emission_clean')


# =========================================================
# PAGE REGISTRATION
# =========================================================

register_page(
    __name__,
    path="/",
    name="Overview",
    title="Global Climate & Sustainability Dashboard"
)


# =========================================================
# PLACEHOLDER CHART
# =========================================================

def placeholder_chart(title, description, height=450):

    fig = go.Figure()

    fig.update_layout(
        title={
            "text": title,
            "x": 0.03,
            "xanchor": "left"
        },

        annotations=[
            {
                "text": description,
                "xref": "paper",
                "yref": "paper",
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
                "font": {
                    "size": 16
                }
            }
        ],

        xaxis={
            "visible": False
        },

        yaxis={
            "visible": False
        },

        template="plotly_white",

        height=height,

        margin={
            "l": 30,
            "r": 30,
            "t": 70,
            "b": 30
        }
    )

    return fig


# =========================================================
# KPI CARD
# =========================================================

def kpi_card(title, value="—", subtitle="Data will appear here"):

    return html.Div(
        [
            html.Div(
                title,
                className="kpi-title"
            ),

            html.Div(
                value,
                className="kpi-value"
            ),

            html.Div(
                subtitle,
                className="kpi-subtitle"
            )
        ],

        className="kpi-card"
    )

# =========================================================
# KPI CARD VALUES
# =========================================================

# hightest temp anomaly
temp = temp.sort_values('Annual_anomaly' , ascending = False)
hi_temp = temp.iloc[1]
hi_temp_year = hi_temp['Year'].astype(int)
hi_temp_value = hi_temp['Annual_anomaly'].round(2)

# latest co2 concentration
year_co2 = co2.groupby('year')['Monthly_CO2_ppm'].mean().to_frame()
latest_year_co2= year_co2.loc[co2.year.max() ,'Monthly_CO2_ppm' ].round(2) 

# Global co2 emission
co2_em = co2_emission.groupby('date')['T_CO₂_emi(in mt)'].sum() 
latest_year = co2_emission.date.max()
current_co2_em = co2_em.loc[latest_year ].round(2)

# total renwable enrgy consumption in latest year (%)
# t_eng_cons = renewables.groupby('year')['total_renewable_energy(%)'].sum()
avg_r_energy = renewables[renewables['year'] == renewables.year.max()]['total_renewable_energy(%)'].mean().round(2)
# avg_r-energy = avg_r_energy
# latest_eng_cons = t_eng_cons[renewables.year.max()]

# =========================================================
# FINDING CARD
# =========================================================

def finding_card(number, title, text):

    return html.Div(
        [
            html.Div(
                number,
                className="finding-number"
            ),

            html.H3(
                title,
                className="finding-title"
            ),

            html.P(
                text,
                className="finding-text"
            )
        ],

        className="finding-card"
    )


# =========================================================
# TOPIC CARD
# =========================================================

def topic_card(title, description, link):

    return html.Div(
        [
            html.H3(
                title,
                className="topic-title"
            ),

            html.P(
                description,
                className="topic-description"
            ),

            dcc.Link(
                "Explore →",
                href=link,
                className="explore-link"
            )
        ],

        className="topic-card"
    )


# =========================================================
# OVERVIEW CHARTS
# =========================================================

COMPARISON_YEAR = 2021


def _numeric_series(frame, year_col, value_col, aggregation="mean"):
    """Return a clean annual numeric Series indexed by integer year."""
    data = frame[[year_col, value_col]].copy()
    data[year_col] = pd.to_numeric(data[year_col], errors="coerce")
    data[value_col] = pd.to_numeric(data[value_col], errors="coerce")
    data = data.dropna(subset=[year_col, value_col])
    data[year_col] = data[year_col].astype(int)

    grouped = data.groupby(year_col)[value_col]
    if aggregation == "sum":
        result = grouped.sum(min_count=1)
    else:
        result = grouped.mean()

    return result.sort_index()


# def _base_figure(title, height=500):
    """Shared transparent/dark styling for the overview Plotly charts."""
    fig = go.Figure()
    fig.update_layout(
        title={"text": title, "x": 0.02, "xanchor": "left"},
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(5,35,42,0.22)",
        font={"color": "#EAF4F4", "family": "Arial, sans-serif"},
        height=height,
        margin={"l": 58, "r": 58, "t": 75, "b": 75},
        hovermode="closest",
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.22,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 11}
        },
        xaxis={
            "showgrid": False,
            "zeroline": False,
            "title": "Year",
            "linecolor": "rgba(220,240,240,0.25)"
        },
        yaxis={
            "gridcolor": "rgba(220,240,240,0.12)",
            "zeroline": False
        },
        uirevision="overview-charts"
    )
    return fig
def _base_figure(title, height=620):

    fig = go.Figure()

    fig.update_layout(

        title={
            "text": title,
            "x": 0.02,
            "xanchor": "left",
            "font": {"size": 18}
        },

        template="plotly_dark",

        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(5,35,42,0.22)",

        font={
            "color": "#EAF4F4",
            "family": "Arial, sans-serif",
            "size": 13
        },

        height=height,

        # More space for axes and legend
        margin={
            "l": 95,
            "r": 95,
            "t": 85,
            "b": 155
        },

        hovermode="x unified",

        # Legend below the chart
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.25,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 12},
            "bgcolor": "rgba(0,0,0,0)"
        },

        xaxis={
            "showgrid": False,
            "zeroline": False,
            "title": {
                "text": "Year",
                "font": {"size": 15}
            },
            "tickfont": {"size": 12},
            "automargin": True
        },

        yaxis={
            "gridcolor": "rgba(220,240,240,0.15)",
            "zeroline": False,
            "tickfont": {"size": 12},
            "automargin": True
        },

        uirevision="overview-charts"
    )

    return fig

def build_climate_trend_chart(temp_df, co2_df, emissions_df, renewables_df):
    """
    Compare three indexed indicators (common base year = 100) and show
    temperature anomaly change from that same year on a secondary axis.
    """
    temperature = _numeric_series(
        temp_df, "Year", "Annual_anomaly", aggregation="mean"
    )

    # Deseasonalized NOAA values give a cleaner annual atmospheric CO2 trend.
    co2_value_col = (
        "Deseasonalized_CO2_ppm"
        if "Deseasonalized_CO2_ppm" in co2_df.columns
        else "Monthly_CO2_ppm"
    )
    atmospheric_co2 = _numeric_series(
        co2_df, "year", co2_value_col, aggregation="mean"
    )

    global_emissions = _numeric_series(
        emissions_df, "date", "T_CO₂_emi(in mt)", aggregation="sum"
    )

    renewable_share = _numeric_series(
        renewables_df, "year", "total_renewable_energy(%)", aggregation="mean"
    )

    series_by_name = {
        "Atmospheric CO₂": atmospheric_co2,
        "CO₂ emissions": global_emissions,
        "Renewable energy share": renewable_share,
        "Temperature anomaly": temperature
    }

    common_years = set.intersection(
        *[set(series.dropna().index.astype(int)) for series in series_by_name.values()]
    )
    if not common_years:
        return _empty_chart(
            "Global Climate & Energy Trends",
            "The four datasets do not have a shared year with valid observations.",
            height=520
        )

    base_year = min(common_years)
    latest_common_year = max(common_years)
    annual = pd.concat(series_by_name, axis=1).sort_index()
    # Keep only the period in which all four datasets overlap. This avoids
    # visually comparing series over different end dates.
    annual = annual.loc[
        (annual.index >= base_year) & (annual.index <= latest_common_year)
    ]

    fig = _base_figure(
        "Global Climate & Energy Trends",
        height=620
    )

    indexed_indicators = [
        ("Atmospheric CO₂", "Atmospheric CO₂ (Mauna Loa)", "#63C7F2"),
        ("CO₂ emissions", "Global CO₂ emissions", "#B69CFF"),
        ("Renewable energy share", "Average renewable energy share", "#55D6A5")
    ]

    for column, label, line_color in indexed_indicators:
        base_value = annual.loc[base_year, column]
        if pd.isna(base_value) or base_value == 0:
            continue

        index_values = (annual[column] / base_value) * 100
        valid = index_values.dropna()
        fig.add_trace(go.Scatter(
            x=valid.index.astype(int),
            y=valid.values,
            mode="lines",
            name=label,
            line={"width": 2.7, "color": line_color},
            hovertemplate=(
                "%{x}<br>Index: %{y:.1f} (" + str(base_year) + " = 100)"
                "<extra>%{fullData.name}</extra>"
            )
        ))

    # Temperature anomaly can be negative or close to zero, so indexing it
    # to 100 would be misleading. Show its absolute change from the base year.
    temperature_change = annual["Temperature anomaly"] - annual.loc[base_year, "Temperature anomaly"]
    valid_temperature = temperature_change.dropna()
    fig.add_trace(go.Scatter(
        x=valid_temperature.index.astype(int),
        y=valid_temperature.values,
        mode="lines",
        name="Temperature anomaly change",
        yaxis="y2",
        line={"width": 2.7, "color": "#FFB36B", "dash": "dot"},
        hovertemplate=(
            "%{x}<br>Change from " + str(base_year) + ": %{y:+.2f} °C"
            "<extra>%{fullData.name}</extra>"
        )
    ))

    fig.add_hline(
        y=100,
        line_dash="dash",
        line_width=1,
        line_color="rgba(235,245,245,0.35)",
        annotation_text=f"Index baseline ({base_year} = 100)",
        annotation_position="bottom right"
    )

    fig.update_layout(
        yaxis={
            "title": "Indexed change (base year = 100)",
            "gridcolor": "rgba(220,240,240,0.12)",
            "zeroline": False
        },
        yaxis2={
            "title": "Temperature anomaly change (°C)",
            "overlaying": "y",
            "side": "right",
            "showgrid": False,
            "zeroline": True,
            "zerolinecolor": "rgba(255,179,107,0.35)"
        },
        hovermode="x unified",
        annotations=[
            {
                "text": f"Shared period: {base_year}–{latest_common_year}. Indexed series use {base_year} = 100; temperature is shown as °C change from {base_year}.",
                "xref": "paper", "yref": "paper",
                "x": 0, "y": 1.08,
                "showarrow": False,
                "xanchor": "left",
                "font": {"size": 10, "color": "#C8DCDD"}
            }
        ]
    )
    return fig


def _empty_chart(title, message, height=500):
    fig = _base_figure(title, height=height)
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5,
        showarrow=False,
        font={"size": 13, "color": "#D7E7E8"},
        align="center"
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def _add_linear_trendline(fig, x_values, y_values, line_name="Linear trend"):
    """Add a simple least-squares line without requiring statsmodels."""
    x_values = np.asarray(x_values, dtype=float)
    y_values = np.asarray(y_values, dtype=float)

    if len(x_values) < 2 or np.unique(x_values).size < 2:
        return

    slope, intercept = np.polyfit(x_values, y_values, 1)
    x_line = np.linspace(float(x_values.min()), float(x_values.max()), 100)
    y_line = slope * x_line + intercept
    fig.add_trace(go.Scatter(
        x=x_line,
        y=y_line,
        mode="lines",
        name=line_name,
        line={"color": "#F4C36A", "width": 2, "dash": "dash"},
        hoverinfo="skip"
    ))


def build_renewable_emissions_scatter(renewables_df, emissions_df):
    """Country-level renewable share vs CO2 emissions per capita for 2021."""
    renewable_year = renewables_df.loc[
        pd.to_numeric(renewables_df["year"], errors="coerce") == COMPARISON_YEAR
    ].copy()
    emission_year = emissions_df.loc[
        pd.to_numeric(emissions_df["date"], errors="coerce") == COMPARISON_YEAR
    ].copy()

    if renewable_year.empty or emission_year.empty:
        return _empty_chart(
            "Renewable Energy vs CO₂ Emissions",
            f"No overlapping country data found for {COMPARISON_YEAR}.",
            height=500
        )

    renewable_year["Country_code"] = renewable_year["Country_code"].astype(str).str.strip().str.upper()
    emission_year["Country_code"] = emission_year["Country_code"].astype(str).str.strip().str.upper()
    renewable_year["renewable_share"] = pd.to_numeric(
        renewable_year["total_renewable_energy(%)"], errors="coerce"
    )
    emission_year["co2_per_capita"] = pd.to_numeric(
        emission_year["Co2_per_capita(in ton)"], errors="coerce"
    )

    renewable_country = renewable_year.groupby("Country_code", as_index=False).agg(
        country_from_renewables=("country", "first"),
        renewable_share=("renewable_share", "mean")
    )
    emissions_country = emission_year.groupby("Country_code", as_index=False).agg(
        country_from_emissions=("Country_name", "first"),
        co2_per_capita=("co2_per_capita", "mean")
    )

    comparison = renewable_country.merge(
        emissions_country, on="Country_code", how="inner"
    )
    comparison["country_label"] = comparison["country_from_emissions"].fillna(
        comparison["country_from_renewables"]
    )
    comparison = comparison.dropna(
        subset=["renewable_share", "co2_per_capita"]
    ).replace([np.inf, -np.inf], np.nan).dropna(
        subset=["renewable_share", "co2_per_capita"]
    )

    if len(comparison) < 2:
        return _empty_chart(
            "Renewable Energy vs CO₂ Emissions",
            f"Fewer than two countries have matching data for {COMPARISON_YEAR}.",
            height=500
        )

    x = comparison["renewable_share"].to_numpy(dtype=float)
    y = comparison["co2_per_capita"].to_numpy(dtype=float)
    correlation = comparison["renewable_share"].corr(comparison["co2_per_capita"])

    fig = _base_figure(
        f"Renewable Energy vs CO₂ Emissions ({COMPARISON_YEAR})",
        height=500
    )
    fig.add_trace(go.Scatter(
        x=x,
        y=y,
        mode="markers",
        name="Countries",
        customdata=np.column_stack([comparison["country_label"].astype(str)]),
        marker={
            "size": 9,
            "color": "#55D6A5",
            "opacity": 0.78,
            "line": {"width": 0.7, "color": "rgba(235,250,250,0.65)"}
        },
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Renewable energy share: %{x:.1f}%<br>"
            "CO₂ emissions per capita: %{y:.2f} tonnes/person"
            "<extra></extra>"
        )
    ))
    _add_linear_trendline(fig, x, y)
    correlation_text = "n/a" if pd.isna(correlation) else f"{correlation:.2f}"
    fig.add_annotation(
        text=f"Pearson correlation: {correlation_text}  |  Countries: {len(comparison)}",
        xref="paper", yref="paper", x=0.02, y=0.98,
        showarrow=False, xanchor="left", yanchor="top",
        bgcolor="rgba(5,35,42,0.72)",
        bordercolor="rgba(220,240,240,0.18)", borderwidth=1,
        font={"size": 11, "color": "#EAF4F4"}
    )
    fig.update_layout(
        xaxis_title="Renewable energy share (%)",
        yaxis_title="CO₂ emissions per capita (tonnes/person)",
        showlegend=True
    )
    return fig


def build_atmospheric_temperature_scatter(co2_df, temp_df):
    """Annual atmospheric CO2 concentration vs global temperature anomaly."""
    co2_data = co2_df.copy()
    co2_data["year"] = pd.to_numeric(co2_data["year"], errors="coerce")
    co2_data["month"] = pd.to_numeric(co2_data["month"], errors="coerce")
    co2_value_col = (
        "Deseasonalized_CO2_ppm"
        if "Deseasonalized_CO2_ppm" in co2_data.columns
        else "Monthly_CO2_ppm"
    )
    co2_data[co2_value_col] = pd.to_numeric(
        co2_data[co2_value_col], errors="coerce"
    )

    # Exclude incomplete calendar years so a partial current year does not
    # distort its annual average. The first partial NOAA year (1958) is also
    # excluded by this rule.
    co2_annual = co2_data.dropna(subset=["year", "month", co2_value_col]).groupby("year").agg(
        atmospheric_co2_ppm=(co2_value_col, "mean"),
        months_recorded=("month", "nunique")
    ).reset_index()
    co2_annual = co2_annual.loc[co2_annual["months_recorded"] == 12].copy()
    co2_annual["year"] = co2_annual["year"].astype(int)

    temperature = temp_df[["Year", "Annual_anomaly"]].copy()
    temperature["Year"] = pd.to_numeric(temperature["Year"], errors="coerce")
    temperature["Annual_anomaly"] = pd.to_numeric(
        temperature["Annual_anomaly"], errors="coerce"
    )
    temperature = temperature.dropna(subset=["Year", "Annual_anomaly"])
    temperature["Year"] = temperature["Year"].astype(int)
    temperature = temperature.groupby("Year", as_index=False)["Annual_anomaly"].mean()

    comparison = co2_annual.merge(
        temperature,
        left_on="year",
        right_on="Year",
        how="inner"
    ).dropna(subset=["atmospheric_co2_ppm", "Annual_anomaly"])
    comparison = comparison.sort_values("year")

    if len(comparison) < 2:
        return _empty_chart(
            "Atmospheric CO₂ vs Global Temperature",
            "Not enough overlapping complete-year observations to calculate this relationship.",
            height=500
        )

    x = comparison["atmospheric_co2_ppm"].to_numpy(dtype=float)
    y = comparison["Annual_anomaly"].to_numpy(dtype=float)
    correlation = comparison["atmospheric_co2_ppm"].corr(comparison["Annual_anomaly"])

    fig = _base_figure(
        "Atmospheric CO₂ vs Global Temperature",
        height=500
    )
    fig.add_trace(go.Scatter(
        x=x,
        y=y,
        mode="markers",
        name="Annual observations",
        customdata=comparison[["year"]].to_numpy(),
        marker={
            "size": 8,
            "color": "#63C7F2",
            "opacity": 0.78,
            "line": {"width": 0.6, "color": "rgba(235,250,250,0.6)"}
        },
        hovertemplate=(
            "Year: %{customdata[0]}<br>"
            "Atmospheric CO₂: %{x:.2f} ppm<br>"
            "Global temperature anomaly: %{y:.2f} °C"
            "<extra></extra>"
        )
    ))
    _add_linear_trendline(fig, x, y)
    correlation_text = "n/a" if pd.isna(correlation) else f"{correlation:.2f}"
    fig.add_annotation(
        text=f"Pearson correlation: {correlation_text}  |  Complete years: {len(comparison)}",
        xref="paper", yref="paper", x=0.02, y=0.98,
        showarrow=False, xanchor="left", yanchor="top",
        bgcolor="rgba(5,35,42,0.72)",
        bordercolor="rgba(220,240,240,0.18)", borderwidth=1,
        font={"size": 11, "color": "#EAF4F4"}
    )
    fig.update_layout(
        xaxis_title="Annual atmospheric CO₂ concentration (ppm)",
        yaxis_title="Global temperature anomaly (°C)",
        showlegend=True
    )
    return fig


def build_relationship_chart(selected_chart):
    if selected_chart == "atmospheric_temperature":
        return build_atmospheric_temperature_scatter(co2, temp)
    return build_renewable_emissions_scatter(renewables, co2_emission)



# =========================================================
# OVERVIEW FIGURES
# =========================================================

hero_chart = build_climate_trend_chart(temp, co2, co2_emission, renewables)

relationship_chart = build_relationship_chart("renewable_emissions")


@callback(
    Output("overview-relationship-chart", "figure"),
    Input("overview-relationship-selector", "value")
)
def update_overview_relationship_chart(selected_chart):
    return build_relationship_chart(selected_chart)


emissions_chart = placeholder_chart(
    "CO₂ Emissions",
    "Trend chart placeholder",
    height=280
)


atmospheric_co2_chart = placeholder_chart(
    "Atmospheric CO₂",
    "Trend chart placeholder",
    height=280
)


temperature_chart = placeholder_chart(
    "Global Temperature",
    "Trend chart placeholder",
    height=280
)


# =========================================================
# PAGE LAYOUT
# =========================================================

# app = dash.Dash(__name__)

layout = html.Div(
    [

        # =================================================
        # 1. HEADER
        # =================================================

        html.Header(
            [

                html.H1(
                    "GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD",
                    className="main-title"
                ),

                html.P(
                    "Understanding climate change, emissions "
                    "and the global energy transition",
                    className="main-subtitle"
                ),

                html.Nav(
                    [

                        dcc.Link(
                            "Overview",
                            href="/",
                            className="nav-link active"
                        ),

                        dcc.Link(
                            "Temperature",
                            href="/temperature",
                            className="nav-link"
                        ),

                        dcc.Link(
                            "Atmospheric CO₂",
                            href="/co2",
                            className="nav-link"
                        ),

                        dcc.Link(
                            "CO₂ Emissions",
                            href="/emissions",
                            className="nav-link"
                        ),

                        dcc.Link(
                            "Renewable Energy",
                            href="/renewable-energy",
                            className="nav-link"
                        )

                    ],

                    className="navigation"
                )

            ],

            className="header"
        ),


        # =================================================
        # 2. MAIN QUESTION
        # =================================================

        html.Section(
            [

                html.H2(
                    "What is changing in the global climate "
                    "and energy system?",
                    className="section-heading"
                ),

                html.P(
                    "Global temperature, atmospheric CO₂, "
                    "CO₂ emissions and renewable-energy "
                    "adoption reveal different parts of the "
                    "climate and energy transition. This "
                    "dashboard brings these indicators together "
                    "to examine how they have evolved over time "
                    "and how they are associated.",
                    className="intro-text"
                )

            ],

            className="intro-section"
        ),


        # =================================================
        # 3. KPI CARDS
        # =================================================

        html.Section(
            [

                kpi_card(
                    "GLOBAL TEMPERATURE",
                    f"{hi_temp_value} °C",
                    f"Latest anomaly year is :{hi_temp_year}"
                ),

                kpi_card(
                    "GLOBAL ATMOSPHERIC CO₂",
                    f"{latest_year_co2} ppm",
                    f"Concentration for year : {datetime.now().year}"
                ),

                kpi_card(
                    "CO₂ EMISSIONS",
                    f"{current_co2_em} mt",
                    f"Global total for : {latest_year}"
                ),

                kpi_card(
                    "AVERAGE RENEWABLE ENERGY SHARE",
                    f"{avg_r_energy}%",
                    f"Total Renewable energy consumption in {renewables.year.max()}"
                )

            ],

            className="kpi-container"
        ),


        # =================================================
        # 4. HERO VISUALIZATION
        # =================================================

        html.Div(
            [

                # =================================================
                # 4A. HERO VISUALIZATION
                # =================================================

                html.Section(
                    [

                        html.H2(
                            "How have major climate and energy "
                            "indicators changed?",
                            className="section-heading"
                        ),

                        html.P(
                            "Indicators will be normalized to their "
                            "first common year so their relative "
                            "long-term changes can be compared.",
                            className="section-description"
                        ),

                        dcc.Graph(
                            figure=hero_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            },
                            style={
                                "height": "540px",
                                "width": "100%"
                            }
                        )

                    ],

                    className="chart-section hero-section"
                ),


                # =================================================
                # 4B. RENEWABLE ENERGY VS EMISSIONS
                # =================================================

                html.Section(
                    [

                        html.H2(
                            "Explore Relationships Between Climate & Energy Indicators",
                            className="section-heading"
                        ),

                        html.P(
                            "Choose a relationship to investigate. Correlation shows "
                            "association, not causation.",
                            className="section-description"
                        ),

                        dcc.Dropdown(
                            id="overview-relationship-selector",
                            options=[
                                {
                                    "label": "Renewable Energy vs CO₂ Emissions",
                                    "value": "renewable_emissions"
                                },
                                {
                                    "label": "Atmospheric CO₂ vs Temperature",
                                    "value": "atmospheric_temperature"
                                }
                            ],
                            value="renewable_emissions",
                            clearable=False,
                            searchable=False,
                            style={
                                "width": "100%",
                                "maxWidth": "360px",
                                "marginBottom": "10px"
                            }
                        ),

                        dcc.Graph(
                            id="overview-relationship-chart",
                            figure=relationship_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            },
                                style={
                                "height": "540px",
                                "width": "100%"
                                    }
                        )

                    ],

                    className="chart-section scatter-section"
                )

            ],
            className="top-analytics-grid"
        ),


        # =================================================
        # 6. CLIMATE INDICATOR STORY
        # =================================================

        html.Section(
            [

                html.H2(
                    "How are emissions, atmospheric CO₂ and "
                    "temperature evolving together?",
                    className="section-heading"
                ),

                html.P(
                    "These synchronized trends will provide "
                    "context for the long-term evolution of "
                    "three related climate indicators.",
                    className="section-description"
                ),

                html.Div(
                    [

                        dcc.Graph(
                            figure=emissions_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            }
                        ),

                        dcc.Graph(
                            figure=atmospheric_co2_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            }
                        ),

                        dcc.Graph(
                            figure=temperature_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            }
                        )

                    ],

                    className="indicator-grid"
                )

            ],

            className="chart-section"
        ),


        # =================================================
        # 7. KEY FINDINGS
        # =================================================

        html.Section(
            [

                html.H2(
                    "Key Findings",
                    className="section-heading"
                ),

                html.Div(
                    [

                        finding_card(
                            "01",
                            "Global warming",
                            "Key temperature finding will "
                            "appear here."
                        ),

                        finding_card(
                            "02",
                            "Atmospheric CO₂",
                            "Key atmospheric CO₂ finding "
                            "will appear here."
                        ),

                        finding_card(
                            "03",
                            "CO₂ emissions",
                            "Key emissions finding will "
                            "appear here."
                        ),

                        finding_card(
                            "04",
                            "Energy transition",
                            "Key renewable-energy finding "
                            "will appear here."
                        )

                    ],

                    className="findings-grid"
                )

            ],

            className="findings-section"
        ),


        # =================================================
        # 8. EXPLORE THE DATA
        # =================================================

        html.Section(
            [

                html.H2(
                    "Explore the Data",
                    className="section-heading"
                ),

                html.Div(
                    [

                        topic_card(
                            "Temperature",
                            "Explore global warming patterns "
                            "Explore global warming patterns "
                            "Explore global warming patterns "
                            "Explore global warming patterns "
                            "Explore global warming patterns "
                            "and temperature variability.",
                            "/temperature"
                        ),

                        topic_card(
                            "Atmospheric CO₂",
                            "Explore the long-term atmospheric "
                            "CO₂ record.",
                            "/co2"
                        ),

                        topic_card(
                            "CO₂ Emissions",
                            "Explore global and country-level "
                            "emissions.",
                            "/emissions"
                        ),

                        topic_card(
                            "Renewable Energy",
                            "Explore renewable-energy adoption "
                            "across countries.",
                            "/renewable-energy"
                        )

                    ],

                    className="topics-grid"
                )

            ],

            className="explore-section"
        ),


        # =================================================
        # 9. DATA & METHODOLOGY
        # =================================================


        html.Footer(
    [

        # Data & Methodology
        html.Div(
            [
                html.H2(
                    "Data & Methodology",
                    className="footer-heading"
                ),

                html.P(
                    "NASA GISTEMP • NOAA atmospheric CO₂ • "
                    "CO₂ emissions • Renewable energy",
                    className="footer-text"
                ),

                html.P(
                    "Detailed methodology, data processing and "
                    "source information are documented for transparency.",
                    className="footer-text"
                )
            ],
            className="footer-section"
        ),

        # Hire Me
        html.Div(
            [
                html.H2(
                    "Let's Work Together",
                    className="footer-heading"
                ),

                html.P(
                    "I'm open to Data Analyst and Data Science "
                    "internship and entry-level opportunities.",
                    className="footer-text"
                ),

                html.Div(
                    [
                        html.A(
                            "LinkedIn",
                            href="https://www.linkedin.com/in/aditya-kumar-6425b2364/",
                            target="_blank",
                            className="footer-link"
                        ),

                        html.A(
                            "GitHub",
                            href="https://github.com/Aditya5235",
                            target="_blank",
                            className="footer-link"
                        ),

                        html.A(
                            "Resume",
                            href="/assets/resume.pdf",
                            target="_blank",
                            className="footer-link"
                        ),

                        html.A(
                            "Email Me",
                            href="mailto:adityaanalytics01@gmail.com",
                            className="footer-link"
                        )
                    ],
                    className="footer-links"
                )
            ],
            className="footer-section"
        )

    ],
    className="dashboard-footer"
)

    ],

    className="dashboard"
)