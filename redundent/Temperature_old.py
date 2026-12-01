from dash import html, dcc, register_page
import plotly.graph_objects as go


# Register this page with Dash
register_page(
    __name__,
    path="/temperature",
    name="Temperature",
    title="Temperature | Global Climate & Sustainability Dashboard"
)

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


# Page layout
layout = html.Div([

# ====================================================
# HEADER
# ====================================================


html.Header(
            [

                html.H1(
                    "GLOBAL CLIMATE & SUSTAINABILITY DASHBOARD",
                    className="main-title"
                ),

                html.P(
                    "NASA GISTEMP v4 • GLOBAL SURFACE TEMPERATURE",
                     className="main-subtitle"
                ),

                html.P(                      
                    "A long-term view of global temperature anomalies, "
                    "recent extremes and seasonal change.",
                    className="main-subtitle"
                ),
                

                html.Nav(
                    [

                        dcc.Link(
                            "Overview",
                            href="/",
                            className="nav-link"
                        ),

                        dcc.Link(
                            "Temperature",
                            href="/temperature",
                            className="nav-link active "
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


        # ====================================================
        # FILTERS
        # ====================================================

        html.Div(
            [

                html.Div(
                    [
                        html.Label("Year range", className="filter-label"),

                        dcc.RangeSlider(
                            id="year-slider",

                            min=int(0),
                            max=int(10),

                            value=[
                                int(0),
                                int(10)
                            ],

                            marks=None,

                            tooltip={
                                "placement": "bottom",
                                "always_visible": False
                            }
                        ),
                    ],
                    className="filter-item"
                ),

                html.Div(
                    [
                        html.Label(
                            "Trend smoothing",
                            className="filter-label"
                        ),

                        dcc.Dropdown(
                            id="smoothing-dropdown",

                            options=[
                                {
                                    "label": "None",
                                    "value": "none"
                                },
                                {
                                    "label": "5-Year",
                                    "value": "5"
                                },
                                {
                                    "label": "10-Year",
                                    "value": "10"
                                },
                            ],

                            value="10",
                            clearable=False,
                            className="filter-dropdown"
                        )
                    ],
                    className="filter-small"
                ),

            ],
            className="filter-bar"
        ),


        # =================================================
        # 3. KPI CARDS
        # =================================================

        html.Section(
            [

                kpi_card(
                    "LATEST ANNUAL ANOMALY",
                    "latest-value",
                    "latest-subtitle"
                ),

                kpi_card(
                    "10-YEAR AVERAGE",
                    "average-value",
                    "average-subtitle"
                ),

                kpi_card(
                    "LONG-TERM CHANGE",
                    "change-value",
                    "change-subtitle"
                ),

                kpi_card(
                    "WARMEST YEAR",
                    "warmest-value",
                    "warmest-subtitle"
                ),

            ],

            className="kpi-container"
        ),


        # ====================================================
        # MAIN CHART
        # ====================================================

        html.Div(
            [

                html.Div(
                    [


                        html.H2(
                            "Global temperature anomaly, 1880–present",
                            className="chart-title"
                        ),

                        html.P(
                            "Is the long-term temperature signal increasing "
                            "despite year-to-year variability?",
                            className="chart-description"
                        ),
                    ]
                ),

                dcc.Graph(
                    id="main-temperature-chart",
                    config={
                        "displayModeBar": False,
                        "responsive": True
                    }
                ),

            ],
            className="chart-section hero-section"
        ),



        # ====================================================
        # SECONDARY CHARTS
        # ====================================================

        html.Div(
            [

                # --------------------------------------------
                # DECADE CHART
                # --------------------------------------------

                html.Div(
                    [

                        html.Div(
                            "02 • RECENT CHANGE",
                            className="section-label"
                        ),

                        html.H2(
                            "How unusual are recent decades?",
                            className="chart-title"
                        ),

                        html.P(
                            "Compare average temperature anomalies "
                            "across decades.",
                            className="chart-description"
                        ),

                        dcc.Graph(
                            id="decade-chart",
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            }
                        ),

                    ],
                    className="secondary-panel"
                ),


                # --------------------------------------------
                # SEASONAL CHART
                # --------------------------------------------

                html.Div(
                    [

                        html.Div(
                            "03 • SEASONAL PATTERN",
                            className="section-label"
                        ),

                        html.H2(
                            "Which seasons show the strongest change?",
                            className="chart-title"
                        ),

                        html.P(
                            "Compare seasonal temperature anomaly "
                            "trends.",
                            className="chart-description"
                        ),

                        dcc.Graph(
                            id="seasonal-chart",
                            config={
                                "displayModeBar": False,
                                "responsive": True
                            }
                        ),

                    ],
                    className="secondary-panel"
                ),

            ],
            className="secondary-grid"
        ),


        # ====================================================
        # DECISION CONTEXT
        # ====================================================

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



        # ====================================================
        # SOURCE
        # ====================================================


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
                            "Global climate",
                            "Explore global warming patterns "
                            "and temperature variability.",
                            "/"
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

