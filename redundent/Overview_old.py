import dash
from dash import html, dcc, register_page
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
# test FUNCTION
# =========================================================

datasets = {
    "Temperature": temp,
    "Atmospheric CO2": co2,
    "CO2 Emissions": co2_emission,
    "Renewable Energy": renewables
}

for name, data in datasets.items():

    print(f"\n{'='*50}")
    print(name)
    print(f"{'='*50}")

    print("Shape:", data.shape)
    print("\nColumns:")
    print(data.columns.tolist())

    print("\nData types:")
    print(data.dtypes)

    print("\nFirst 3 records:")
    print(data.head(3).to_string(index=False))

    for col in ["year", "Year", "date"]:
        if col in data.columns:
            print(f"\n{col} range:",
                  data[col].min(), "to", data[col].max())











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
# PLACEHOLDER FIGURES
# =========================================================

hero_chart = placeholder_chart(
    "Long-Term Change in Climate and Energy Indicators",
    "Hero chart placeholder — normalized multi-dataset trend",
    height=520
)


renewable_emissions_chart = placeholder_chart(
    "Renewable Energy Adoption vs CO₂ Emissions",
    "Scatter plot placeholder — country-level relationship",
    height=500
)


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
                            "Renewable Energy Adoption vs CO₂ Emissions",
                            className="section-heading"
                        ),

                        html.P(
                            "Country-level relationship between renewable-energy "
                            "adoption and CO₂ emissions per capita.",
                            className="section-description"
                        ),

                        dcc.Graph(
                            figure=renewable_emissions_chart,
                            config={
                                "displayModeBar": False,
                                "responsive": True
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