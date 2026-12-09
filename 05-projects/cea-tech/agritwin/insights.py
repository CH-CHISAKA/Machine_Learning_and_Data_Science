"""Headline findings for SDGs 2, 12 and 13, computed from the stored results (shared by the dashboard and paper)."""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

from . import data
from .crops import CROPS, STAPLES

FAIL_SHARE = 0.5     # a season "fails" below half of the attainable yield


@lru_cache(maxsize=1)
def headline() -> dict:
    ys = data.result("yield_summary")
    pp = data.result("per_person")
    warm = data.result("warming")
    wpk = data.result("water_per_kg")
    tw = data.result("twin_seasons")
    m = data.model_results()
    out: dict = {}
    if not ys.empty:
        st = ys[ys["crop"].isin(STAPLES)]
        out["staple_gap_attainable"] = float(st["gap_to_attainable"].mean())
        out["staple_gap_best"] = float(st["gap_to_best"].mean())
        mz = ys[ys["crop"] == "maize"].set_index("country")
        out["maize_recent"] = mz["recent_yield"].to_dict()
        out["maize_best_country"] = str(mz["recent_yield"].idxmax())
        out["staple_trend_pct"] = float(st["trend_pct_yr"].median())
        out["official_share"] = float(ys["official_share"].mean())
    if not pp.empty:
        recent = pp[pp["year"].between(2020, 2024)]
        early = pp[pp["year"].between(1991, 1995)]
        def staples(frame: pd.DataFrame) -> pd.Series:
            s = frame[frame["crop"].isin(STAPLES)].groupby(["country", "year"])["kg_per_person"].sum()
            return s.groupby("country").mean()
        r, e = staples(recent), staples(early)
        out["staples_per_person_recent"] = r.to_dict()
        out["staples_per_person_change"] = ((r / e) - 1).dropna().to_dict()
    if not warm.empty:
        out["warming_mean"] = float(warm["warming_c_decade"].mean())
        out["warming_min"] = float(warm["warming_c_decade"].min())
        out["warming_max"] = float(warm["warming_c_decade"].max())
        out["warming_sites_significant"] = int((warm["warming_p"] < 0.05).sum())
        out["sites"] = len(warm)
        out["hot_days_decade_mean"] = float(warm["hot_days_decade"].mean())
    if not wpk.empty:
        out["litres_per_kg"] = wpk.groupby("crop")["litres_per_kg"].median().to_dict()
        out["litres_per_kg_attainable"] = wpk.groupby("crop")["litres_per_kg_attainable"].median().to_dict()
    if not tw.empty:
        tw = tw.assign(potential=tw["crop"].map(lambda k: CROPS[k].potential_t_ha))
        tw["failed"] = tw["yield_t_ha"] < FAIL_SHARE * tw["potential"]
        by = tw.groupby(["crop", "mode"])
        out["twin_fail_share"] = by["failed"].mean().unstack().to_dict(orient="index")
        out["twin_litres_per_kg"] = by["litres_per_kg"].median().unstack().to_dict(orient="index")
        out["twin_yield"] = by["yield_t_ha"].mean().unstack().to_dict(orient="index")
        out["twin_irrigation_mm"] = by["irrigation_mm"].mean().unstack().to_dict(orient="index")
        out["twin_rainfed_fail_overall"] = float(tw[tw["mode"] == "rainfed"]["failed"].mean())
    if m:
        out["model_best"] = m["best"]
        out["model_best_mape"] = m["scores"][m["best"]]["mape"]
        out["persistence_mape"] = m["scores"]["Persistence (last year)"]["mape"]
        out["model_viable"] = m["scores"][m["best"]]["viable"]
        out["model_adds_skill"] = bool(m["scores"][m["best"]].get("adds_skill"))
    return out


def twin_table() -> pd.DataFrame:
    """Per crop and mode: mean yield, failure share, water per kg and irrigation (1995-2024, all sites)."""
    tw = data.result("twin_seasons")
    if tw.empty:
        return tw
    tw = tw.assign(potential=tw["crop"].map(lambda k: CROPS[k].potential_t_ha))
    tw["failed"] = tw["yield_t_ha"] < FAIL_SHARE * tw["potential"]
    return tw.groupby(["crop", "mode"]).agg(yield_t_ha=("yield_t_ha", "mean"), fail_share=("failed", "mean"),
                                            litres_per_kg=("litres_per_kg", "median"),
                                            irrigation_mm=("irrigation_mm", "mean"),
                                            heat_days=("heat_days", "mean")).reset_index()
