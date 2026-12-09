"""The six crops and the published or assumed parameters the simple algorithms and the twin use.

Every parameter states where it comes from:
* FAO-56: Allen et al. (1998), Crop evapotranspiration, FAO Irrigation and Drainage Paper 56 (Tables 11, 12, 22).
* FAO-33: Doorenbos and Kassam (1979), Yield response to water (the yield response factor Ky).
* WF: Mekonnen and Hoekstra (2011), global average total water footprint (green + blue + grey), litres per kg.
* Assumption: a stated value chosen for this project, not a measured fact (base and heat temperatures from the
  agronomy literature, thermal time to maturity, attainable yield under good management).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Crop:
    key: str
    name: str
    faostat_item: str          # item name in FAOSTAT QCL
    product: str               # what the yield measures
    kc: tuple[float, float, float]           # FAO-56 Kc initial, mid, end
    stages: tuple[int, int, int, int]        # FAO-56 stage lengths in days: initial, development, mid, late
    root_depth_m: float        # FAO-56 Table 22 (lower end of the range)
    depletion_p: float         # FAO-56 Table 22: share of available water used before stress starts
    ky: float                  # FAO-33 yield response factor (lettuce and spinach: assumption 1.0)
    t_base: float              # base temperature for growing-degree days, °C (assumption from literature)
    t_heat: float              # daily maximum above which the crop is heat stressed, °C (assumption)
    gdd_maturity: float        # thermal time from sowing or transplanting to harvest, °C·day (assumption)
    potential_t_ha: float      # attainable yield with good management and no stress, t/ha (assumption)
    water_footprint_l_kg: float  # WF, total
    colour: str


CROPS: dict[str, Crop] = {c.key: c for c in (
    Crop("maize", "Maize", "Maize (corn)", "dry grain", (0.30, 1.20, 0.35), (30, 50, 60, 40), 1.0, 0.55, 1.25,
         10.0, 35.0, 1500, 8.0, 1222, "#c98500"),
    Crop("beans", "Beans (dry)", "Beans, dry", "dry grain", (0.40, 1.15, 0.35), (20, 30, 40, 20), 0.6, 0.45, 1.15,
         10.0, 30.0, 1000, 2.5, 5053, "#8c4a2f"),
    Crop("potatoes", "Potatoes", "Potatoes", "fresh tubers", (0.50, 1.15, 0.75), (30, 35, 50, 30), 0.4, 0.35, 1.10,
         7.0, 28.0, 1100, 30.0, 287, "#7a6a3a"),
    Crop("tomatoes", "Tomatoes", "Tomatoes", "fresh fruit", (0.60, 1.15, 0.80), (30, 40, 40, 25), 0.7, 0.40, 1.05,
         10.0, 32.0, 1300, 50.0, 214, "#b03a2e"),
    Crop("lettuce", "Lettuce", "Lettuce and chicory", "fresh heads", (0.70, 1.00, 0.95), (20, 30, 15, 10), 0.3, 0.30,
         1.00, 4.0, 28.0, 900, 30.0, 237, "#2f7d4f"),
    Crop("spinach", "Spinach", "Spinach", "fresh leaves", (0.70, 1.00, 0.95), (20, 20, 15, 5), 0.3, 0.20, 1.00,
         3.0, 26.0, 800, 20.0, 292, "#1f5fa8"),
)}

STAPLES = ("maize", "beans", "potatoes")     # calorie and protein staples (SDG 2)
HORTICULTURE = ("tomatoes", "lettuce", "spinach")

SOURCES = {
    "kc": "FAO-56", "stages": "FAO-56", "root_depth_m": "FAO-56", "depletion_p": "FAO-56", "ky": "FAO-33",
    "t_base": "Assumption", "t_heat": "Assumption", "gdd_maturity": "Assumption", "potential_t_ha": "Assumption",
    "water_footprint_l_kg": "Mekonnen & Hoekstra (2011)",
}


def crop(key: str) -> Crop:
    return CROPS[key]


def kc_curve(c: Crop, fraction: float) -> float:
    """FAO-56 crop coefficient at a fraction (0-1) of the season, linear in the development and late stages."""
    total = sum(c.stages)
    ini, dev, mid, _ = (s / total for s in c.stages)
    k_ini, k_mid, k_end = c.kc
    if fraction <= ini:
        return k_ini
    if fraction <= ini + dev:
        return k_ini + (k_mid - k_ini) * (fraction - ini) / dev
    if fraction <= ini + dev + mid:
        return k_mid
    late = 1 - (ini + dev + mid)
    return k_mid + (k_end - k_mid) * min(1.0, (fraction - ini - dev - mid) / late)


def stage_of(c: Crop, fraction: float) -> str:
    total = sum(c.stages)
    edges = [sum(c.stages[: i + 1]) / total for i in range(4)]
    for name, edge in zip(("initial", "development", "mid-season", "late season"), edges, strict=True):
        if fraction <= edge:
            return name
    return "harvest"
