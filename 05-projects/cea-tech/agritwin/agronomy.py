"""Simple, transparent algorithms on real data. Each one is a formula a reader can check by hand.

* Growing-degree days: max(0, Tmean - Tbase) summed over days (thermal time drives crop development).
* FAO-56 crop water requirement: ETc = Kc x ET0, with Kc following the crop's stage curve.
* Effective rain, FAO/AGLW formula (per month): 0.6 P - 10 when P <= 70 mm, else 0.8 P - 24 (never below 0).
* Irrigation need: ETc - effective rain, when positive.
* Heat-stress days: days with Tmax above the crop's heat threshold.
* Linear trend (least squares) for yields (SDG 2) and temperature or rain (SDG 13).
* Yield gap: the share of the regional best (or of the attainable yield) a country does not reach.
* Production per person: production / population (SDG 2 availability).
* Water per kg: ETc in mm x 10,000 L/ha per mm / yield in kg/ha (SDG 12).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from . import data
from .crops import CROPS, Crop, kc_curve
from .sites import MAIN_SEASON, SITES

RECENT = (2020, 2024)       # "recent" five-year window for yield levels and gaps
TREND = (1995, 2024)        # thirty-year window for yield trends


def gdd(tmean: np.ndarray | pd.Series, t_base: float) -> np.ndarray:
    return np.maximum(0.0, np.asarray(tmean, dtype=float) - t_base)


def effective_rain_monthly(p_mm: float) -> float:
    return max(0.0, 0.6 * p_mm - 10) if p_mm <= 70 else 0.8 * p_mm - 24


@dataclass
class Trend:
    slope: float           # units per year
    intercept: float
    r2: float
    p_value: float
    n: int


def linear_trend(x, y) -> Trend:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        return Trend(np.nan, np.nan, np.nan, np.nan, int(ok.sum()))
    r = stats.linregress(x[ok], y[ok])
    return Trend(float(r.slope), float(r.intercept), float(r.rvalue ** 2), float(r.pvalue), int(ok.sum()))


def sowing_date(country: str, year: int) -> pd.Timestamp:
    """First day of the country's main season for a crop harvested in `year`."""
    first = MAIN_SEASON[country][0]
    return pd.Timestamp(year - 1, -first, 1) if first < 0 else pd.Timestamp(year, first, 1)


def season_days(c: Crop) -> int:
    return sum(c.stages)


def crop_water(crop: str, site: str, year: int, sow: pd.Timestamp | None = None) -> dict:
    """FAO-56 water budget for one season of `crop` at `site`: ETc, effective rain, irrigation need, heat days."""
    c = CROPS[crop]
    w = data.site_weather(site)
    sow = sow or sowing_date(SITES[site][1], year)
    days = season_days(c)
    s = w.loc[sow: sow + pd.Timedelta(days=days - 1)]
    if len(s) < days:
        return {}
    frac = np.arange(len(s)) / (len(s) - 1)
    kc = np.array([kc_curve(c, f) for f in frac])
    etc = kc * s["et0_mm"].to_numpy()
    monthly_rain = s["rain_mm"].groupby(pd.DatetimeIndex(s.index).to_period("M")).sum()
    peff = sum(effective_rain_monthly(p) for p in monthly_rain)
    return {"crop": crop, "site": site, "year": year, "sow": sow.date().isoformat(), "days": days,
            "et0_mm": float(s["et0_mm"].sum()), "etc_mm": float(etc.sum()), "rain_mm": float(s["rain_mm"].sum()),
            "eff_rain_mm": float(peff), "irrigation_mm": float(max(0.0, etc.sum() - peff)),
            "heat_days": int((s["tmax"] > c.t_heat).sum()), "gdd": float(gdd(s["tmean"], c.t_base).sum()),
            "tmean": float(s["tmean"].mean())}


def crop_water_table(years: range = range(1995, 2025)) -> pd.DataFrame:
    """Season water budgets for every crop at every site and year (main-season sowing)."""
    rows = [crop_water(c, s, y) for c in CROPS for s in SITES for y in years]
    df = pd.DataFrame([r for r in rows if r])
    df["country"] = df["site"].map(lambda s: SITES[s][1])
    df["name"] = df["site"].map(lambda s: SITES[s][0])
    df["irrigation_share"] = df["irrigation_mm"] / df["etc_mm"]
    return df


def yield_summary() -> pd.DataFrame:
    """Per country and crop: recent yield, thirty-year trend, gap to the regional best, share of official data."""
    y = data.yields()
    rows = []
    for (country, crop), g in y.groupby(["country", "crop"]):
        recent = g[g["year"].between(*RECENT)]
        win = g[g["year"].between(*TREND)]
        t = linear_trend(win["year"], win["yield_t_ha"])
        mean_win = win["yield_t_ha"].mean()
        resid = win["yield_t_ha"] - (t.intercept + t.slope * win["year"])
        rows.append({"country": country, "crop": crop, "years": len(g), "first_year": int(g["year"].min()),
                     "recent_yield": recent["yield_t_ha"].mean() if len(recent) else np.nan,
                     "trend_t_ha_yr": t.slope, "trend_pct_yr": 100 * t.slope / mean_win if mean_win else np.nan,
                     "trend_p": t.p_value, "cv_detrended": float(resid.std() / mean_win) if len(win) > 3 else np.nan,
                     "official_share": float(g["official"].mean()),
                     "recent_area_ha": recent["area_ha"].mean() if len(recent) else np.nan,
                     "recent_production_t": recent["production_t"].mean() if len(recent) else np.nan})
    df = pd.DataFrame(rows)
    best = df.groupby("crop")["recent_yield"].transform("max")
    df["regional_best"] = best
    df["gap_to_best"] = 1 - df["recent_yield"] / best
    df["attainable"] = df["crop"].map(lambda k: CROPS[k].potential_t_ha)
    df["gap_to_attainable"] = (1 - df["recent_yield"] / df["attainable"]).clip(lower=0)
    return df


def production_per_person() -> pd.DataFrame:
    """kg per person per year of each crop by country and year (production / population)."""
    y = data.yields().merge(data.population(), on=["country", "year"], how="inner")
    y["kg_per_person"] = y["production_t"] * 1000 / y["population"]
    return y[["country", "crop", "year", "production_t", "population", "kg_per_person"]]


def warming_trends(first: int = 1981, last: int = 2024) -> pd.DataFrame:
    """Per site: warming in °C per decade, rain change in % per decade and hot days (Tmax > 30 °C) per decade."""
    a = data.climate_annual()
    a = a[a["year"].between(first, last)]
    rows = []
    for site_key, g in a.groupby("site"):
        site = str(site_key)
        t = linear_trend(g["year"], g["tmean"])
        tx = linear_trend(g["year"], g["tmax"])
        r = linear_trend(g["year"], g["rain_mm"])
        h = linear_trend(g["year"], g["hot_days_30"])
        rows.append({"site": site, "name": SITES[site][0], "country": SITES[site][1],
                     "tmean": g["tmean"].mean(), "rain_mm": g["rain_mm"].mean(),
                     "warming_c_decade": 10 * t.slope, "warming_p": t.p_value, "tmax_c_decade": 10 * tx.slope,
                     "rain_pct_decade": 1000 * r.slope / g["rain_mm"].mean(), "rain_p": r.p_value,
                     "rain_cv": g["rain_mm"].std() / g["rain_mm"].mean(), "hot_days_decade": 10 * h.slope})
    return pd.DataFrame(rows)


def water_per_kg(water_table: pd.DataFrame | None = None) -> pd.DataFrame:
    """Crop water requirement per kg at today's yields, by country and crop, next to the published footprint."""
    w = water_table if water_table is not None else crop_water_table(range(2015, 2025))
    w = w.groupby(["country", "crop"], as_index=False)[["etc_mm", "irrigation_mm", "eff_rain_mm", "heat_days"]].mean()
    ys = yield_summary()[["country", "crop", "recent_yield", "attainable"]]
    df = w.merge(ys, on=["country", "crop"], how="inner")
    df["litres_per_kg"] = df["etc_mm"] * 10_000 / (df["recent_yield"] * 1000)
    df["litres_per_kg_attainable"] = df["etc_mm"] * 10_000 / (df["attainable"] * 1000)
    df["published_footprint"] = df["crop"].map(lambda k: CROPS[k].water_footprint_l_kg)
    return df
