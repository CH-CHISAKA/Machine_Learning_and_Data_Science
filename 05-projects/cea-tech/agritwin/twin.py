"""A slim season twin: one crop, one site, one season, driven by real daily weather (NASA POWER).

Each day the twin:
1. adds thermal time, GDD = max(0, Tmean - Tbase), and moves the crop through its FAO-56 stages;
2. computes crop water demand, ETc = Kc x ET0;
3. updates a one-layer soil water bucket (FAO-56 chapter 8): rain fills it, ETc x Ks empties it, the excess drains;
   the water stress coefficient Ks falls below 1 once depletion passes the readily available water;
4. counts heat-stress days (Tmax above the crop's threshold) in the mid season.

At harvest, yield = attainable yield x water factor x heat factor, where the water factor is FAO-33's
1 - Ky (1 - ETa / ETc) and the heat factor is 1 - 0.5 x (share of mid-season days that were too hot).

Three modes make the twin a bridge to controlled-environment agriculture (CEA):
* "rainfed": the open field as most East African farms run it;
* "irrigated": the open field with the bucket refilled whenever the crop would start to stress;
* "protected": a CEA potential. Inside a greenhouse the crop gets exactly the water it needs, evaporation is lower
  (less wind and sun: ET0 inside = 0.7 x outside) and the air is warmer on cool days (+3 °C) but vented below the
  heat threshold, so there is no water or heat stress and cool highland crops ripen sooner. It is the ceiling a
  later CEA design would aim for, not a design itself.

What-if inputs change the weather before the season runs: `rain_change` scales daily rain (−0.5 = half the rain)
and `warming` adds °C to every day, raising ET0 by 3 % per °C (assumption).

Outputs are SIMULATED: estimates from published crop parameters and stated assumptions, not field measurements.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import data
from .crops import CROPS, kc_curve, stage_of
from .sites import SITES

MODES = ("rainfed", "irrigated", "protected")
SOIL_AWC_MM_PER_M = 140.0    # available water per metre of root zone, a medium loam (assumption)
HEAT_PENALTY = 0.5           # yield lost if every mid-season day were too hot (assumption)
MAX_DAYS = 300
INSIDE_ET0 = 0.7             # greenhouse evaporative demand relative to outside (assumption)
INSIDE_WARMING = 3.0         # passive greenhouse warming of the daily mean, °C (assumption)
INSIDE_VENT_BELOW_HEAT = 8.0 # vents hold the daily mean this far below the crop's heat threshold, °C (assumption)
ET0_PER_DEGREE = 0.03        # rise in ET0 per °C of warming in what-if runs (assumption)


@dataclass
class Season:
    crop: str
    site: str
    sow: str
    mode: str
    daily: pd.DataFrame = field(repr=False)
    days: int
    matured: bool
    yield_t_ha: float
    water_factor: float
    heat_factor: float
    etc_mm: float
    eta_mm: float
    rain_mm: float
    irrigation_mm: float
    heat_days: int
    stress_days: int
    potential_t_ha: float = 0.0

    def losses(self) -> dict[str, float]:
        """Where the attainable harvest was lost, t/ha: dry soil, heat, or the crop not ripening in time."""
        if not self.matured:
            return {"Dry soil": 0.0, "Heat": 0.0, "Did not ripen in time": self.potential_t_ha}
        dry = self.potential_t_ha * (1 - self.water_factor)
        heat = self.potential_t_ha * self.water_factor * (1 - self.heat_factor)
        return {"Dry soil": dry, "Heat": heat, "Did not ripen in time": 0.0}

    @property
    def litres_per_kg(self) -> float:
        """Water the crop used per kg harvested: ETa (mm) x 10,000 L per ha-mm / yield (kg/ha)."""
        return self.eta_mm * 10_000 / (self.yield_t_ha * 1000) if self.yield_t_ha > 0 else float("nan")

    @property
    def water_productivity(self) -> float:
        """kg of harvest per cubic metre of water used."""
        return self.yield_t_ha * 1000 / (self.eta_mm * 10) if self.eta_mm > 0 else float("nan")

    def summary(self) -> dict:
        return {"crop": self.crop, "site": self.site, "sow": self.sow, "mode": self.mode, "days": self.days,
                "matured": self.matured, "yield_t_ha": self.yield_t_ha, "water_factor": self.water_factor,
                "heat_factor": self.heat_factor, "etc_mm": self.etc_mm, "eta_mm": self.eta_mm, "rain_mm": self.rain_mm,
                "irrigation_mm": self.irrigation_mm, "heat_days": self.heat_days, "stress_days": self.stress_days,
                "litres_per_kg": self.litres_per_kg, "kg_per_m3": self.water_productivity}


def simulate(crop: str, site: str, sow: str | pd.Timestamp, mode: str = "rainfed", rain_change: float = 0.0,
             warming: float = 0.0) -> Season:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    c = CROPS[crop]
    sow = pd.Timestamp(sow)
    w = data.site_weather(site).loc[sow: sow + pd.Timedelta(days=MAX_DAYS)]
    if w.empty:
        raise ValueError(f"no weather for {site} from {sow.date()}")
    taw = SOIL_AWC_MM_PER_M * c.root_depth_m      # total available water in the root zone, mm
    raw = c.depletion_p * taw                      # readily available water, mm
    depletion = 0.0                                # start at field capacity
    thermal = 0.0
    tmean = w["tmean"].to_numpy() + warming
    tmax = w["tmax"].to_numpy() + warming
    rain = w["rain_mm"].to_numpy() * max(0.0, 1 + rain_change)
    et0 = w["et0_mm"].to_numpy() * (1 + ET0_PER_DEGREE * warming)
    if mode == "protected":
        tmean = np.minimum(tmean + INSIDE_WARMING, c.t_heat - INSIDE_VENT_BELOW_HEAT)
        et0 = et0 * INSIDE_ET0
    rows = []
    for i in range(len(w)):
        g = max(0.0, tmean[i] - c.t_base)
        thermal += g
        frac = min(1.0, thermal / c.gdd_maturity)
        kc = kc_curve(c, frac)
        etc = kc * et0[i]
        irrigation = 0.0
        if mode == "protected":
            ks, rain_in = 1.0, 0.0
            irrigation = etc
        else:
            rain_in = rain[i]
            depletion = max(0.0, depletion - rain_in)          # rain refills, the excess drains
            if mode == "irrigated" and depletion + etc > raw:
                irrigation = depletion                         # refill to field capacity
                depletion = 0.0
            ks = 1.0 if depletion <= raw else max(0.0, (taw - depletion) / (taw - raw))
            depletion = min(taw, depletion + ks * etc)
        stage = stage_of(c, frac)
        hot = mode != "protected" and stage == "mid-season" and tmax[i] > c.t_heat
        rows.append((w.index[i], tmax[i], tmean[i], rain_in, et0[i], g, thermal, frac, stage, kc, etc, ks * etc, ks,
                     irrigation, depletion, hot))
        if frac >= 1.0:
            break
    cols = ["date", "tmax", "tmean", "rain_mm", "et0_mm", "gdd", "thermal", "fraction", "stage", "kc", "etc_mm",
            "eta_mm", "ks", "irrigation_mm", "depletion_mm", "hot"]
    d = pd.DataFrame(rows, columns=cols).set_index("date")
    d["taw_mm"], d["raw_mm"] = taw, raw
    etc_sum, eta_sum = float(d["etc_mm"].sum()), float(d["eta_mm"].sum())
    water_factor = max(0.0, 1 - c.ky * (1 - eta_sum / etc_sum)) if etc_sum > 0 else 1.0
    mid = d[d["stage"] == "mid-season"]
    heat_days = int(d["hot"].sum())
    heat_factor = 1 - HEAT_PENALTY * (heat_days / len(mid)) if len(mid) else 1.0
    matured = bool(d["fraction"].iloc[-1] >= 1.0)
    potential = c.potential_t_ha if matured else 0.0
    # relative biomass curve for display: logistic in thermal time, scaled by the stress so far
    stress_so_far = (d["eta_mm"].cumsum() / d["etc_mm"].cumsum().replace(0, np.nan)).fillna(1.0)
    d["relative_yield"] = 1 / (1 + np.exp(-10 * (d["fraction"] - 0.55))) * (1 - c.ky * (1 - stress_so_far)).clip(0, 1)
    return Season(crop=crop, site=site, sow=sow.date().isoformat(), mode=mode, daily=d, days=len(d), matured=matured,
                  yield_t_ha=potential * water_factor * heat_factor, water_factor=water_factor, heat_factor=heat_factor,
                  etc_mm=etc_sum, eta_mm=eta_sum, rain_mm=float(d["rain_mm"].sum()),
                  irrigation_mm=float(d["irrigation_mm"].sum()), heat_days=heat_days,
                  stress_days=int((d["ks"] < 0.999).sum()), potential_t_ha=c.potential_t_ha)


def compare_modes(crop: str, site: str, sow: str | pd.Timestamp, rain_change: float = 0.0,
                  warming: float = 0.0) -> pd.DataFrame:
    """The same season in all three modes, side by side."""
    return pd.DataFrame([simulate(crop, site, sow, m, rain_change, warming).summary() for m in MODES]).set_index("mode")


def seasons_over_years(crop: str, site: str, month: int, years: range, mode: str = "rainfed", rain_change: float = 0.0,
                       warming: float = 0.0) -> pd.DataFrame:
    """The same sowing month over many years: how often the open field fails (SDG 13 resilience)."""
    rows = []
    for y in years:
        try:
            s = simulate(crop, site, pd.Timestamp(y, month, 1), mode, rain_change, warming)
        except ValueError:
            continue
        rows.append({"year": y, **s.summary()})
    return pd.DataFrame(rows)


def site_label(site: str) -> str:
    name, country, *_ = SITES[site]
    return f"{name}, {country}"
