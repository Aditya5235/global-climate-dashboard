# 🌍 Global Climate & Sustainability Dashboard

An interactive, data-driven dashboard designed to explore global climate change, atmospheric CO₂ concentration, carbon emissions and renewable energy adoption.

The project uses Python, Plotly and Dash to transform multiple climate datasets into meaningful visual insights through interactive charts, key performance indicators (KPIs) and analytical findings.

The objective is to understand how the global climate and energy system has evolved over time and explore relationships between human activities, energy consumption and climate change.

Live dashboard : https://global-climate-dashboard.onrender.com/renewable-energy

---

## 🚀 Project Overview

Climate change is influenced by several interconnected environmental and economic factors. Understanding these relationships requires analysing multiple datasets rather than relying on a single indicator.

This dashboard brings together four major areas of climate research:

1. Global Temperature Anomalies
2. Atmospheric CO₂ Concentration
3. Global CO₂ Emissions
4. Renewable Energy Consumption

Each section provides dedicated KPIs, interactive visualizations and automatically generated findings based on the underlying datasets.

---

## 📊 Dashboard Modules

### 1. Overview Dashboard

Provides a consolidated overview of global climate and energy indicators.

**Key Features:**
- Global temperature anomaly.
- Latest atmospheric CO₂ concentration.
- Global CO₂ emissions.
- Average renewable energy share.
- Long-term climate and energy trends.
- Relationship analysis between climate indicators.

**Visualizations:**
- Global Climate & Energy Trends.
- Renewable Energy vs CO₂ Emissions.
- Atmospheric CO₂ vs Global Temperature.

### 2. Temperature Dashboard

Explores historical global temperature anomalies and seasonal warming patterns.

**Key Features:**
- Latest annual temperature anomaly.
- Warmest recorded year.
- Recent 10-year average anomaly.
- Long-term temperature change.

**Visualizations:**
- Historical Global Temperature Anomaly with a 10-year rolling average.
- Seasonal Warming Comparison.

**Objective:** Understand long-term global warming patterns and identify differences in seasonal temperature changes.

### 3. Atmospheric CO₂ Dashboard

Analyses historical atmospheric carbon dioxide concentration using monthly observations.

**Key Features:**
- Latest atmospheric CO₂ concentration.
- Year-over-year concentration change.
- Latest complete-year average.
- Long-term atmospheric CO₂ increase.

**Visualizations:**
- Monthly Atmospheric CO₂ Trend with a 12-month rolling average.
- Seasonal CO₂ Cycle Comparison.

**Objective:** Understand the long-term accumulation of atmospheric CO₂ and identify seasonal variations in concentration.

### 4. CO₂ Emissions Dashboard

Examines country-level carbon emissions and differences between major emitting countries.

**Key Features:**
- Latest high-coverage annual emissions.
- Year-over-year emissions change.
- Largest emitting country.
- Contribution of the top three emitters.

**Visualizations:**
- Global CO₂ Emissions Trend with a 5-year rolling average.
- Top 10 CO₂ Emitting Countries.

**Objective:** Identify major contributors to carbon emissions and understand the distribution of emissions across countries.

### 5. Renewable Energy Dashboard

Explores renewable energy adoption across countries and its development over time.

**Key Features:**
- Average renewable energy share.
- Median renewable energy share.
- Percentage of countries achieving at least 50% renewable energy share.
- Country with the highest renewable energy share.

**Visualizations:**
- Renewable Energy Share Trends (Mean and Median).
- Top 10 Countries by Renewable Energy Share.

**Objective:** Understand global renewable energy adoption and identify countries making significant progress towards renewable energy consumption.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming and data processing |
| Pandas | Data cleaning, aggregation and analysis |
| NumPy | Numerical computations |
| Plotly | Interactive data visualizations |
| Dash | Interactive web dashboard development |
| HTML & CSS | Dashboard layout and styling |
| PyArrow | Reading Parquet datasets |
| Git & GitHub | Version control and project management |

---

## Project Architecture Diagram

```mermaid
flowchart TD

    A["🌍 Data Sources"]

    A1["NASA GISTEMP<br/>Temperature Anomalies"]
    A2["NOAA<br/>Atmospheric CO₂"]
    A3["CO₂ Emissions Dataset"]
    A4["Renewable Energy Dataset"]

    A --> A1
    A --> A2
    A --> A3
    A --> A4

    B["Python Data Pipeline"]

    A1 --> B
    A2 --> B
    A3 --> B
    A4 --> B

    B --> C["Data Cleaning & Processing"]
    C --> D["Exploratory Data Analysis"]
    D --> E["Processed Data Storage<br/>Parquet Files"]

    F["GitHub Actions<br/>Scheduled Workflow"] -.-> B
    F --> G["Update Metadata<br/>Last Updated Timestamp"]

    E --> H["Dash Application"]
    G --> H

    subgraph Application["Dashboard Application"]
        H --> I["Overview"]
        H --> J["Temperature Analysis"]
        H --> K["Atmospheric CO₂ Analysis"]
        H --> L["CO₂ Emissions Analysis"]
        H --> M["Renewable Energy Analysis"]
    end

    I --> N["Plotly Interactive Visualizations"]
    J --> N
    K --> N
    L --> N
    M --> N

    N --> O["Render Deployment"]
    O --> P["End Users"]

 ```


## 📁 Project Structure

```text
```text
Global-Climate-Dashboard/
│
├── .github/
│   └── workflows/
│       └── weekly_update.yml
│
├── app.py
│
├── assets/
│
├── data/
│   ├── raw/
│   ├── processed/
│   │   ├── Atmos_CO₂_clean.parquet
│   │   ├── clean_tempAnomaly.parquet
│   │   ├── co2_emission_clean.parquet
│   │   └── renewable_energy_clean.parquet
│   │
│   └── reference/
│
├── docs/
│
├── notebooks/
│   └── eda/
│
├── src/
│   └── api/
│       ├── __init__.py
│       ├── CO2_emission.py
│       ├── Country_classification.py
│       ├── NOAA_atmos_co2.py
│       ├── Renew_eng_consumption.py
│       ├── gistemp_fetch.py
│       └── world_bank_Precipitation.py
│
├── visuals/
│
├── test.ipynb
│
├── requirements.txt
│
├── README.md
│
├── LICENSE
│
└── .gitignore
```
---

## 📂 Datasets

The dashboard uses four processed Parquet datasets.

| Dataset | Description |
|---|---|
| `clean_tempAnomaly.parquet` | Annual and seasonal global temperature anomalies |
| `Atmos_CO₂_clean.parquet` | Monthly atmospheric CO₂ concentration |
| `co2_emission_clean.parquet` | Country-level CO₂ emissions and per-capita emissions |
| `renewable_energy_clean.parquet` | Country-level renewable energy consumption share |

All dashboard KPIs, charts and findings are calculated dynamically from these datasets.

The datasets are stored locally in Parquet format for efficient data loading and processing.

---

## 📈 Data Analysis & Methodology

The dashboard incorporates several analytical techniques:

- Time-series analysis to understand long-term environmental trends.
- Rolling averages to identify underlying trends while reducing short-term fluctuations.
- Country-level aggregation to compare emissions and renewable energy adoption.
- Correlation analysis to examine relationships between environmental indicators.
- Seasonal comparison to identify variations in temperature and atmospheric CO₂.
- Statistical summaries, including mean, median and percentage changes.
- Data coverage checks to avoid misleading comparisons caused by incomplete observations.

**Important methodological considerations:**

- Atmospheric CO₂ observations represent the Mauna Loa measurement record, not a spatially weighted global average.
- Renewable energy statistics use unweighted country-level averages rather than global energy-consumption-weighted shares.
- CO₂ emissions and CO₂ emissions per capita are treated as separate indicators.
- Correlation indicates statistical association and does not establish causation.
- Incomplete years and insufficient country coverage are handled separately when calculating comparable trends.

---

## ⚙️ Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/Aditya5235/global-climate-dashboard.git
```

### 2. Navigate to the project directory

```bash
cd Global-Climate-Dashboard
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
python app.py
```

### 7. Open the dashboard

Navigate to:

```text
http://127.0.0.1:8050/
```

---

## 🌐 Available Dashboard Pages

| Dashboard | Route |
|---|---|
| Overview | `/` |
| Temperature | `/temperature` |
| Atmospheric CO₂ | `/co2` |
| CO₂ Emissions | `/emissions` |
| Renewable Energy | `/renewable-energy` |

---

## 🎯 Project Objectives

- Convert complex climate datasets into understandable visual insights.
- Identify long-term patterns in global temperature and atmospheric CO₂.
- Examine country-level carbon emission differences.
- Understand renewable energy adoption across countries.
- Investigate relationships between climate and energy indicators.
- Demonstrate practical skills in Python, data analysis and interactive dashboard development.

---

## 🔮 Future Improvements

- Integrate automated data updates from reliable climate and environmental APIs.
- Introduce interactive country-level filtering.
- Add geographical visualizations for emissions and renewable energy.
- Include predictive analytics for selected climate indicators.
- Add advanced statistical modelling to investigate relationships between environmental variables.

---

## 👨‍💻 Author

**Aditya Kumar**

Engineering Student | Aspiring Data Scientist

GitHub: https://github.com/Aditya5235

LinkedIn: https://www.linkedin.com/in/aditya-kumar-6425b2364/

---

## 📌 Disclaimer

This dashboard is developed for educational, analytical and portfolio purposes.

The insights presented are based on the supplied datasets and their available observations. Differences in data coverage, measurement methods and reporting periods should be considered when interpreting comparisons.

The dashboard is an analytical visualization tool and does not independently establish causal relationships between climate and energy indicators.
