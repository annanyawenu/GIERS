# GIERS

## Galamsey Intelligence and Environmental Risk System

**Version:** 1.0.0  
**Country:** Ghana  
**Data Reference Date:** 4 December 2026  
**Project Type:** Environmental Intelligence and Data Analytics

## Project Overview

GIERS is an integrated environmental intelligence and
decision-support system developed to investigate detected
land disturbance associated with potential illegal mining
activities in Ghana.

The system combines descriptive, diagnostic, geospatial,
predictive and prescriptive analytics to support evidence-based
environmental monitoring and resource allocation.

## Dataset Overview

| Indicator | Value |
|---|---:|
| Disturbance patches | 7,803 |
| Total detected disturbed area | 22,071.60 hectares |
| Identified districts | 124 |
| Monitored rivers | 6 |
| Historical monthly observations | 35 |
| Registered application datasets | 38 |
| Monitoring window | 365 days |

## Project Objectives

- Quantify and characterize detected land disturbance.
- Identify geographical concentrations of disturbance.
- Assess environmental exposure and monitoring priorities.
- Examine regulatory screening indicators.
- Explore historical disturbance patterns.
- Develop experimental disturbance forecasts.
- Support budget-constrained monitoring decisions.

## Dashboard Modules

| Module | Function |
|---|---|
| Home | Project introduction and national indicators |
| National Overview | Descriptive analytics and historical trends |
| Geospatial Intelligence | Spatial distribution, clustering and priority areas |
| Environmental Exposure | River, settlement and open-water exposure |
| Regulatory Intelligence | Licence status and regulatory screening |
| Risk Assessment | Environmental Risk Index and uncertainty analysis |
| Predictive Analytics | Experimental forecasting and model evaluation |
| Decision Support | Monitoring strategies and resource allocation |

## Analytical Methodology

GIERS incorporates:

- Data cleaning, integration and feature engineering.
- Descriptive and diagnostic statistical analysis.
- Spatial aggregation using 5 km grids.
- DBSCAN spatial clustering.
- Administrative boundary reconciliation.
- Multi-dimensional Environmental Risk Index.
- Missing-information uncertainty bounds.
- Time-series forecasting and model evaluation.
- Budget-constrained resource allocation simulation.
- Interactive environmental intelligence dashboards.

## Technology Stack

- Python
- Pandas
- NumPy
- GeoPandas
- Plotly
- Folium
- Streamlit
- Google Colab
- GitHub

## Repository Structure

    GIERS/
    ├── dashboards/
    │   ├── app.py
    │   ├── pages/
    │   ├── utils/
    │   └── assets/
    ├── data/
    ├── outputs/
    ├── .streamlit/
    │   └── config.toml
    ├── README.md
    ├── requirements.txt
    ├── DATA_SOURCES.md
    ├── dataset_manifest.csv
    └── .gitignore

## Installation

Create and activate a Python virtual environment.

Install the required dependencies:

    pip install -r requirements.txt

Launch the application from the repository root:

    streamlit run dashboards/app.py

## Dashboard Functionality

- Interactive national and district-level visualizations.
- Shared analytical filters across applicable pages.
- Validated region and district selection.
- Multiple-selection geographical filters.
- Application-wide reset functionality.
- Interactive geospatial maps.
- Dynamic district rankings.
- Adjustable environmental risk weights.
- Experimental forecast comparisons.
- Budget and resource allocation simulations.
- Downloadable analytical datasets.

## Quality Assurance

The initial release passed:

- 174 geographical regression checks.
- Standalone runtime validation across all eight pages.
- Integrity verification of all 38 registered datasets.
- Preservation of all 35 original analytical datasets.
- Application compilation and archive integrity checks.

## Analytical Limitations

Detected land disturbance does not independently establish
illegal mining activity or confirmed environmental damage.

Environmental exposure indicators do not establish causation.

Environmental Risk Index scores represent relative monitoring
priorities rather than probabilities of environmental harm.

Risk uncertainty bounds represent uncertainty arising from
missing information rather than statistical confidence intervals.

Predictive results are experimental and require further
validation before operational use.

Resource allocation results are scenario-based and do not
represent approved government expenditure or actual field
deployment costs.

Historical disturbance trends are national-level observations
and are not disaggregated by administrative filters.

Administrative naming corrections preserve original spatial
boundary memberships and documented geographical disagreements.

## Data Sources and Attribution

See [DATA_SOURCES.md](DATA_SOURCES.md) for data provenance,
source attribution and applicable licensing conditions.

See [dataset_manifest.csv](dataset_manifest.csv) for the
registered analytical dataset inventory.

Redistribution remains subject to applicable source licences.

## Project Status

Version 1.0.0 is the initial validated application release.

Future versions may incorporate updated datasets, improved
analytical methodologies and additional dashboard functionality.

## Intended Use

Academic research, environmental intelligence, exploratory
analysis and evidence-based monitoring decision support.
