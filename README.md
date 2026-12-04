# AgroDecision

**Agricultural Decision Support & Irrigation Optimization System**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white) ![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-storage-003B57?logo=sqlite&logoColor=white) ![SciPy](https://img.shields.io/badge/SciPy-optimization-8CAAE6?logo=scipy&logoColor=white)

AgroDecision is an academic decision support prototype that helps planners prioritize agricultural fields and allocate limited daily irrigation water under water availability and optional budget constraints.

The application combines multi-criteria decision analysis, linear programming, weather forecasts, and interactive scenario analysis in a Turkish-language dashboard.

## Application screenshots

Real screenshots of the Turkish-language application running locally with synthetic sample fields. Browser chrome and the desktop taskbar have been cropped out. Three highlights appear below; expand the sections to view the remaining 15 screenshots.

**Overview dashboard**

![Overview dashboard](docs/screenshots/dashboard.webp)

**Water optimization summary**

![Water optimization summary](docs/screenshots/optimization-summary.webp)

**Scenario water balance chart**

![Scenario water balance chart](docs/screenshots/scenario-analysis.webp)

<details>
<summary>Overview and field management</summary>

**Dashboard charts**

![Dashboard charts](docs/screenshots/dashboard-charts.webp)

**Field management**

![Field management](docs/screenshots/field-management.webp)

**Field editor**

![Field editor](docs/screenshots/field-editor.webp)

</details>

<details>
<summary>Decision criteria and TOPSIS</summary>

**Decision criteria**

![Decision criteria](docs/screenshots/decision-criteria.webp)

**Normalized criterion weights**

![Normalized criterion weights](docs/screenshots/criteria-weights.webp)

**TOPSIS priority ranking**

![TOPSIS priority ranking](docs/screenshots/topsis-ranking.webp)

**Field ranking table**

![Field ranking table](docs/screenshots/topsis-details.webp)

</details>

<details>
<summary>Water optimization</summary>

**Field-level water allocation**

![Field-level water allocation](docs/screenshots/water-allocation.webp)

</details>

<details>
<summary>Scenario analysis</summary>

**Scenario settings**

![Scenario settings](docs/screenshots/scenario-settings.webp)

**Scenario comparison table**

![Scenario comparison table](docs/screenshots/scenario-comparison.webp)

**Scenario allocation by field**

![Scenario allocation by field](docs/screenshots/scenario-field-allocation.webp)

</details>

<details>
<summary>Sensitivity analysis</summary>

**Sensitivity analysis parameters**

![Sensitivity analysis parameters](docs/screenshots/sensitivity-settings.webp)

**Sensitivity analysis results**

![Sensitivity analysis results](docs/screenshots/sensitivity-analysis.webp)

</details>

<details>
<summary>Decision history</summary>

**Decision history**

![Decision history](docs/screenshots/decision-history.webp)

**Saved allocation details**

![Saved allocation details](docs/screenshots/history-details.webp)

</details>

## Key features

- **Field management:** create, edit, filter and delete field records using local SQLite storage.
- **Irrigation prioritization:** TOPSIS ranking with configurable weights for soil moisture deficit, time since last irrigation, crop sensitivity and forecast precipitation.
- **Resource optimization:** SciPy linear programming allocates water subject to field demand, available water and optional daily budget.
- **Weather integration:** retrieve next-day temperature and precipitation from Open-Meteo for fields with coordinates.
- **Scenario and sensitivity analysis:** compare predefined and custom scenarios, explore individual parameter changes and inspect resulting allocations.
- **Explainable decisions:** intermediate TOPSIS calculations, allocation explanations, interactive Plotly charts and CSV exports.
- **Decision history:** save and revisit previous plans and their model parameters.

## Example results

The bundled dataset contains five synthetic fields. The following results are documented in the academic test report; they are not measured agricultural outcomes.

| Scenario | Demand (m³) | Allocation (m³) | Unmet demand (m³) | Cost (TRY) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 1,050 | 900 | 150 | 2,054.75 |
| TRY 1,000 budget | 1,050 | 434.76 | 615.24 | 1,000.00 |
| Drought | 1,260 | 630 | 630 | 1,459.80 |
| Rainy period | 840 | 840 | 0 | 1,848.20 |

## Decision pipeline

```mermaid
flowchart LR
    A[Field records and optional weather data] --> B[TOPSIS priority scores]
    C[Criteria weights] --> B
    B --> D[Linear programming]
    E[Water reserve and optional budget] --> D
    D --> F[Daily allocation and cost]
    F --> G[Dashboard, history and CSV export]
```

TOPSIS ranks the fields by relative closeness to the ideal criterion values. The optimization model maximizes the priority-weighted water allocation. For each field, the allocated quantity is bounded by its daily demand. The total allocation cannot exceed the available reserve; when enabled, the budget also constrains total irrigation costs. Scenario and sensitivity analysis reuse this decision engine.

## Technology stack

| Layer | Technology |
| --- | --- |
| Application | Python, Streamlit |
| Data processing | Pandas, NumPy |
| Optimization | SciPy (`linprog`, HiGHS) |
| Visualization | Plotly |
| Storage | SQLite |
| External data | Open-Meteo API, Requests |
| Testing | `unittest`, Streamlit AppTest |

## Project structure

```text
app.py                Main Streamlit application
arayuz.py             Shared interface components
models/               TOPSIS, optimization, scenarios and analysis
services/             Weather, field storage and decision history
utils/                Formatting and CSV export
assets/               Logo and shared styles
.streamlit/           Theme configuration
data/tarlalar.csv     Synthetic sample fields
tests/                Automated test suite
docs/                 Academic and technical documentation (Turkish)
```

## Getting started

The academic delivery was validated on Windows with Python 3.14.3. Use a compatible Python 3.14 installation and the pinned dependencies in `requirements.txt`.

From the extracted or cloned project directory, run in Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The sample CSV is imported into a local SQLite database on first launch. An internet connection is required for live weather requests. The application can use stored weather values when forecast data is unavailable.

## Testing and validation

The [academic test report](docs/TEST_RAPORU.md) records **70 successful tests, 0 failures, 0 errors and 0 skipped tests** in the original Windows environment on 4 December 2026. The report also documents independent mathematical checks of TOPSIS and linear programming. Weather error behavior was tested with mocked responses.

To rerun the automated tests locally:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

## Documentation

The original Turkish documentation is preserved:

- [Original project README (Turkish)](README.tr.md)
- [Project architecture](docs/PROJE_MIMARISI.md)
- [Code guide](docs/KOD_REHBERI.md)
- [Mathematical models](docs/MATEMATIKSEL_MODELLER.md)
- [Test report](docs/TEST_RAPORU.md)

## Limitations

This is an academic prototype, not a field-validated irrigation recommendation service. The included data and TOPSIS weights are illustrative. The model plans for one day and does not predict crop yield. Local SQLite storage does not provide application-level authentication or encryption. The most recent reported validation did not retest live weather requests or browser rendering and download interactions.

Real-world deployment would require domain-expert validation, production-grade security and further usability testing.
