"""Load the processed real data (written by scripts/fetch_data.py) and build the yearly climate tables."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from .sites import MAIN_SEASON, SITES

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "data" / "results"
OFFICIAL_FLAGS = ("A", "X", "")   # FAOSTAT: official figure, external organisation (blank = official in older years)
FLAG_NAMES = {"A": "Official", "X": "External organisation", "E": "Estimated", "I": "Imputed", "M": "Missing",
              "": "Official"}


@lru_cache(maxsize=1)
def yields() -> pd.DataFrame:
    """FAOSTAT country-crop-year area (ha), production (t), yield (t/ha) and the FAO flag of the yield."""
    df = pd.read_parquet(PROCESSED / "yields.parquet")
    df["official"] = df["flag"].isin(OFFICIAL_FLAGS)
    return df


@lru_cache(maxsize=1)
def population() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / "population.parquet")


@lru_cache(maxsize=1)
def climate_daily() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "climate_daily.parquet")
    df["site"] = df["site"].astype(str)
    df["country"] = df["country"].astype(str)
    return df


@lru_cache(maxsize=32)
def site_weather(site: str) -> pd.DataFrame:
    d = climate_daily()
    return d[d["site"] == site].set_index("date").sort_index()


@lru_cache(maxsize=1)
def climate_annual() -> pd.DataFrame:
    """Site-year means and totals: mean, max and min temperature, rain, reference evapotranspiration."""
    d = climate_daily().assign(year=lambda x: x["date"].dt.year)
    out = d.groupby(["site", "country", "year"], observed=True).agg(
        tmean=("tmean", "mean"), tmax=("tmax", "mean"), tmin=("tmin", "mean"), rain_mm=("rain_mm", "sum"),
        et0_mm=("et0_mm", "sum"), hot_days_30=("tmax", lambda s: int((s > 30).sum()))).reset_index()
    out["name"] = out["site"].map(lambda s: SITES[s][0])
    return out


def season_year(dates: pd.Series, country: str) -> pd.Series:
    """Harvest year each date counts towards, or -1 when it is outside the country's main season."""
    months = MAIN_SEASON[country]
    m, y = dates.dt.month, dates.dt.year
    out = pd.Series(-1, index=dates.index)
    for mm in months:
        if mm < 0:
            out[m == -mm] = y[m == -mm] + 1
        else:
            out[m == mm] = y[m == mm]
    return out


@lru_cache(maxsize=1)
def climate_season() -> pd.DataFrame:
    """Country-year main-season climate, averaged over the country's three sites (features for the yield models)."""
    d = climate_daily()
    parts = []
    for country, g in d.groupby("country", observed=True):
        g = g.assign(season=season_year(g["date"], str(country)).to_numpy())
        g = g[g["season"] > 0]
        per_site = g.groupby(["site", "season"], observed=True).agg(
            rain_mm=("rain_mm", "sum"), et0_mm=("et0_mm", "sum"), tmean=("tmean", "mean"), tmax=("tmax", "mean"),
            radiation_mj=("radiation_mj", "mean"),
            hot_days_30=("tmax", lambda s: int((s > 30).sum())), dry_days=("rain_mm", lambda s: int((s < 1).sum())),
            days=("tmean", "size"))
        mean = per_site.groupby("season").mean()
        mean = mean[mean["days"] >= 0.95 * mean["days"].max()]     # drop half-covered first and last seasons
        parts.append(mean.drop(columns="days").reset_index().rename(columns={"season": "year"}).assign(country=str(country)))
    out = pd.concat(parts, ignore_index=True)
    out["water_balance_mm"] = out["rain_mm"] - out["et0_mm"]
    return out


def result(name: str) -> pd.DataFrame:
    """A stored results table written by scripts/build_results.py (empty if it has not been run)."""
    f = RESULTS / f"{name}.parquet"
    return pd.read_parquet(f) if f.exists() else pd.DataFrame()


def model_results() -> dict:
    """Stored yield-model comparison written by scripts/build_results.py (empty if it has not been run)."""
    f = RESULTS / "yield_models.json"
    return json.loads(f.read_text()) if f.exists() else {}


def manifest() -> dict:
    f = ROOT / "data" / "manifest.json"
    return json.loads(f.read_text()) if f.exists() else {}
