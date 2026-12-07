# Economic Intelligence Platform for Moroccan CPI

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-API-000000?logo=flask) ![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs) ![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black) ![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly) ![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)

An interactive platform for analysing and forecasting Morocco's **Consumer Price Index** (IPC, published by the
Haut-Commissariat au Plan). It covers inflation by city and by COICOP category, correlation and clustering
analyses, and a rigorous comparison of six forecasting models, from a naive baseline to an LSTM.

![Overview](docs/screenshots/home.png)

## Table of contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Key findings](#key-findings)
- [Model comparison](#model-comparison)
- [Policy analysis: energy, food and inflation](#policy-analysis-energy-food-and-inflation)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Data](#data)
- [Author](#author)

## Features

| Page | Contents |
|---|---|
| Overview | Headline inflation, 2008–2025 inflation chart, key figures |
| Cities & categories | Rankings and inflation or index series for 18 cities and 12 COICOP divisions |
| Correlations | Correlation matrix (YoY / MoM / levels for contrast), cross-correlation by lag, Granger causality, ADF tests |
| Clustering | KMeans on interpretable inflation features, k chosen by silhouette, PCA projection, cluster profiles |
| Forecasts | 12-month forecast with 80/95 % intervals for each model, backtest at 1/3/6/12 months |
| Model comparison | Protocol, metrics by horizon, DM significance matrix, interval calibration, conclusion |

## Screenshots

| Cities & categories | Correlations |
|---|---|
| ![Cities and categories](docs/screenshots/dashboard.png) | ![Correlations](docs/screenshots/correlations.png) |
| **Clustering** | **Forecasts** |
| ![Clustering](docs/screenshots/clustering.png) | ![Forecasts](docs/screenshots/forecast.png) |

## Key findings

- **Inflation**: 0.4 % year-over-year in May 2025, down from a peak of **10.1 % in February 2023**. Prices have risen
  19 % since 2017.
- **The 2022–2023 surge was driven by food, transport and tobacco.** Clustering on inflation behaviour separates
  these three volatile categories (mean inflation 3.7 %, peak 16.7 %) from the nine others (1.5 %, peak 4.9 %).
- **Correlation must be measured on inflation rates, not index levels.** Index levels correlate at 0.81 on average
  simply because every index trends upward. On year-over-year rates the average falls to 0.19.
- **The best model depends on the horizon.** Across 48 rolling forecast origins, Holt-Winters is the most accurate
  at 1–3 months (0.49 % MAPE at one month) and the LSTM at 6–12 months (3.18 % MAPE at 12 months, 19 % lower than
  the naive forecast).
- **Prediction intervals are well calibrated.** Outside the 2022–2023 shock, the 95 % intervals of SARIMA,
  Holt-Winters and the LSTM covered 96–100 % of actual values.

## Model comparison

RMSE in index points over the rolling-origin backtest (best per horizon in bold), and the empirical coverage of the
95 % prediction intervals:

| Model | h=1 | h=3 | h=6 | h=12 | 95% coverage (calm / shock) |
|---|---|---|---|---|---|
| Naive (baseline) | 0.74 | 1.68 | 2.90 | 5.63 | 100% / 36% |
| Seasonal naive (baseline) | 5.19 | 5.29 | 5.46 | 5.63 | 94% / 6% |
| SARIMA(2,1,2)(0,1,1)₁₂ | 0.75 | 1.66 | 2.58 | 4.77 | 96% / 38% |
| Holt-Winters (ETS A,Ad,A) | **0.69** | **1.50** | 2.66 | 5.28 | 96% / 52% |
| Prophet | 1.07 | 1.70 | 2.81 | 5.76 | 56% / 23% |
| LSTM (3-seed ensemble) | 0.74 | 1.62 | **2.55** | **4.75** | 100% / 53% |

![Model comparison](docs/screenshots/comparison.png)

### Evaluation protocol

- **Series**: national general CPI, base 2017=100, monthly from January 2007 to May 2025 (221 months). Before 2017 the
  series comes from the former base 2006 and is linked using the 2017 annual-average overlap.
- **Rolling origin, expanding window**: 48 monthly origins (May 2021 to April 2025). At each origin every model is
  **refit** on the data available at that date only, then forecasts 1–12 months ahead. All models are scored on the
  same targets.
- **Baselines**: naive (random walk) and seasonal naive. Without them, an error figure means little.
- **Metrics**: MAE, RMSE, MAPE, MASE (scaled by in-sample seasonal-naive MAE), bias, and the coverage and width of
  the 80 % and 95 % prediction intervals.
- **Significance**: pairwise Diebold-Mariano tests with the Harvey-Leybourne-Newbold small-sample correction. The
  long-run variance accounts for the overlap of h-step errors.
- **Diagnostics**: Ljung-Box on 1-step errors. Results are split between calm periods and the 2022–2023 shock.
- **No leakage**: the SARIMA order is chosen by AIC grid search on the data *before the first origin*. A test checks
  that no model ever sees data after its origin.
- **Future forecasts**: each model is refit on the full series to produce the next 12 months with intervals.

### Limitations

The models are univariate and do not include the drivers of the 2022 shock (energy prices, exchange rate, Bank
Al-Maghrib's policy rate). LSTM intervals are a Gaussian approximation. Natural next steps are exogenous regressors
(ARIMAX) and forecast combination.

## Policy analysis: energy, food and inflation

A consultant-style study (in French) of what drove the 2022–2023 surge and what it means for policy, combining the
HCP indices with world prices (IMF via FRED), exchange rates and Bank Al-Maghrib's policy rate.

- **Notebook**: [`notebooks/analyse_energie_inflation.ipynb`](notebooks/analyse_energie_inflation.ipynb), executed, with
  an executive summary, 8 findings, recommendations, early-warning indicators and limits.
- **Platform page**: "Énergie et inflation" (`/analyses`).
- **Code**: `backend/research/` (`analysis.py` holds the methods, `build.py` writes `artifacts/research.json`, and
  `external.py` downloads the external data).

Main findings: food accounted for 78 % of the February 2023 peak. Administered electricity and butane prices kept
inflation 2.8 points lower on average in 2022. Fuel passes through to pump prices within a quarter, but its link to
food prices is fragile outside 2022. Core inflation stayed near 3 %. Cities where food weighs more in the basket
suffered markedly higher inflation (Spearman ρ = 0.83).

```bash
cd backend
.venv/bin/python -m research.external   # refresh external data (optional, files are committed)
.venv/bin/python -m research.build      # recompute the platform artifact
```

## Tech stack

| Layer | Tools |
|---|---|
| Forecasting | statsmodels (SARIMA, Holt-Winters), Prophet, TensorFlow/Keras (LSTM) |
| Analysis | pandas, NumPy, scikit-learn (KMeans, PCA), SciPy |
| Backend | Flask REST API, precomputed JSON artifacts, pytest |
| Frontend | Next.js 15, React, Tailwind CSS 4, Plotly |

## Architecture

```
backend/                     Flask API + evaluation pipeline (Python)
├── app.py                   app factory, run with `python backend/app.py`
├── config.py                paths and evaluation settings
├── api/                     blueprints: eda, analysis (correlation, clustering), forecast
├── core/                    cached data loading, chaining, KPIs, correlation, clustering
├── forecasting/models.py    Naive, SeasonalNaive, SARIMA, HoltWinters, Prophet, LSTM, one shared fit/predict interface
├── evaluation/              metrics, DM and Ljung-Box tests, rolling backtest, report generation
├── artifacts/               precomputed backtest results and forecasts (served by the API)
├── data/                    HCP CPI files (base 2017 and base 2006)
└── tests/                   pytest: data integrity, no-leakage, metrics, API
my-app/                      Next.js 15 + Tailwind CSS 4 + Plotly (cartesian bundle)
notebooks/                   original exploratory notebooks
```

Forecasts are **precomputed**: the API serves `artifacts/*.json` instead of refitting models on every request.

## Getting started

Requirements: Python 3.12, Node 20+.

```bash
git clone https://github.com/Ayalem/Economic-Intelligence-Platform-for-Moroccan-CPI.git
cd Economic-Intelligence-Platform-for-Moroccan-CPI

# Backend
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
backend/.venv/bin/python backend/app.py            # http://127.0.0.1:8000

# Frontend (second terminal)
cd my-app
cp .env.example .env.local
npm install
npm run dev                                        # http://localhost:3000
```

The evaluation results are committed. To recompute them (about 10 minutes, mostly the LSTM):

```bash
cd backend
.venv/bin/python -m evaluation.run_backtest                 # all models + report
.venv/bin/python -m evaluation.run_backtest --models sarima  # one model, then rebuild the report
.venv/bin/python -m evaluation.run_backtest --report-only    # rebuild the report from saved runs
```

Tests:

```bash
cd backend && .venv/bin/python -m pytest tests
```

Configuration: `backend/.env` (`API_PORT`, `CORS_ORIGINS`, see `.env.example`) and `my-app/.env.local`
(`NEXT_PUBLIC_API_URL`).

## Data

Consumer price index, Haut-Commissariat au Plan (HCP), Morocco: base 2017=100 by city and COICOP level (2017–2025),
and the former base 2006=100 national series (2007–2017).

## Author

**Aya Lemzouri**, Data Science & AI engineering student, ENSA Agadir

[LinkedIn](https://www.linkedin.com/in/aya-lemzouri) · [GitHub](https://github.com/Ayalem)

Project carried out during a data science internship at the Haut-Commissariat au Plan (HCP), Agadir, 2025.
