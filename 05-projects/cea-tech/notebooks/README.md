# Notebooks

Read them in order: each builds on the one before, from raw data to the twin.

| # | Notebook | What it does | SDG |
|---|---|---|---|
| 01 | `01_data_and_eda.ipynb` | Loads FAOSTAT yields, World Bank population and NASA POWER daily weather; checks coverage and data quality; computes FAO-56 Penman-Monteith ET0 | 2, 12, 13 |
| 02 | `02_simple_algorithms.ipynb` | Degree days, FAO-56 crop water need and irrigation gap, heat days, warming and yield trends, yield gaps, food per person | 2, 12, 13 |
| 03 | `03_yield_models.ipynb` | Builds and compares eight yield models (three baselines, five learned) on 2015-2024; asks which gives viable accuracy and how to improve them | 2 |
| 04 | `04_sdg_insights.ipynb` | Pulls the findings together by SDG with every number traced to its source | 2, 12, 13 |
| 05 | `05_season_twin.ipynb` | Walks through the season twin: one season, thirty seasons, sowing dates, heat, and the protected (CEA) potential | 12, 13 |

## Running them

From the project folder, once:

```bash
python scripts/fetch_data.py
```

```bash
OMP_NUM_THREADS=2 python scripts/build_results.py
```

Then open the notebooks with the "Python 3.12 (cea-tech)" kernel. Each one starts with a setup cell that finds the
project folder, so they run from `notebooks/` or from the project root.
