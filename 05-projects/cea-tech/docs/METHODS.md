# Methods

A short reference for every formula and model in the project, in the order the project builds up.

## 1. Data

| Data | Source | Details |
|---|---|---|
| Yield, area, production | FAOSTAT QCL (Africa bulk file) | 6 crops × 6 countries, 1961-2024, 1,404 country-crop-years; FAO flag per value (A official, X external, E estimated) |
| Population | World Bank WDI, SP.POP.TOTL | 6 countries, 1961-2024 |
| Daily weather | NASA POWER, community AG | 18 sites, 1981-2024: Tmax, Tmin, Tmean, bias-corrected rain, RH, wind at 2 m, solar radiation, grid-cell elevation |

Sites (three per country): Nakuru, Kitale, Kiambu · Mbale, Masaka, Lira · Mbeya, Arusha, Morogoro · Musanze, Huye,
Kayonza · Bahir Dar, Hawassa, Jimma · Gitega, Ngozi, Bujumbura.

Main seasons (for the climate features of yearly yields): Kenya Mar-Aug, Uganda Mar-Jul, Tanzania Nov-Apr, Rwanda and
Burundi Feb-Jun, Ethiopia Jun-Oct.

## 2. Simple algorithms

| Algorithm | Formula | Source |
|---|---|---|
| Reference evapotranspiration | FAO-56 Penman-Monteith (eq. 6); missing radiation from eq. 50 (Hargreaves, kRs = 0.16) | Allen et al. 1998 |
| Growing-degree days | GDD = Σ max(0, Tmean − Tbase) | |
| Crop coefficient | Kc ini/mid/end with linear development and late stages | FAO-56 Tables 11, 12 |
| Crop water need | ETc = Kc × ET0 | FAO-56 |
| Effective rain (monthly) | 0.6 P − 10 if P ≤ 70 mm, else 0.8 P − 24 | FAO/AGLW (CROPWAT) |
| Irrigation gap | max(0, ETc − effective rain) per season | |
| Heat days | days with Tmax above the crop's heat threshold | assumption per crop |
| Trend | least-squares slope; yields 1995-2024, climate 1981-2024 | |
| Yield gap | 1 − recent yield / attainable yield, and 1 − recent / regional best | van Ittersum et al. 2013 |
| Food per person | production / population (kg per person per year) | |
| Water per kg | ETc (mm) × 10,000 / yield (kg/ha) | compared with Mekonnen & Hoekstra 2011 |

Crop parameters are in `agritwin/crops.py`, each with its source (FAO-56, FAO-33, or an assumption).

## 3. Yield models

Target: the change from last year, log(y_t / y_t−1). A model predicting zero is persistence.

Features (all known before year t, plus that season's weather): last two years relative to the three-year mean, the
ten-year trend extrapolated to t, recent variability, whether last year's figure was an FAO estimate, crop and
country indicators, and main-season climate anomalies (rain, ET0, Tmax, Tmean, days above 30 °C, dry days, water
balance, radiation) relative to the previous ten seasons.

| Model | Notes |
|---|---|
| Persistence | y_t−1 |
| Three-year mean | mean of the last three years |
| Linear trend | ten-year least-squares trend extrapolated |
| Ridge regression | standardised features; penalty from {1, 10, 100, 1000} tuned on the last five training years |
| Random forest | 300 trees, min leaf 10, 33 % of features per split |
| Gradient boosting | histogram GBM, depth 3, 150 iterations, learning rate 0.03, min leaf 30 |
| Random forest, history only | same forest without climate features |
| Ensemble | mean of ridge, forest and boosting |

Evaluation: rolling origin 2015-2024 (each year refit on earlier years only); 260 test rows, 161 of them official
FAOSTAT figures. Scores: MAPE, MdAPE, share within 20 %, skill = 1 − MAPE/MAPE(persistence), wins, paired Wilcoxon p.
**Accurate enough** = MAPE ≤ 20 %. **Adds skill** = skill > 0 and p < 0.05.

## 4. Season twin

Daily loop for one crop, site and sowing date (`agritwin/twin.py`):

1. Thermal time: GDD added; development fraction = thermal time / GDD to maturity.
2. Kc from the stage curve; ETc = Kc × ET0.
3. Soil bucket: TAW = 140 mm/m × root depth; RAW = p × TAW. Rain refills it, and the excess drains. Ks = 1 while
   depletion ≤ RAW, then (TAW − D)/(TAW − RAW).
4. Heat: mid-season days with Tmax above the threshold.

Yield = Y_att × [1 − Ky (1 − ETa/ETc)] × (1 − 0.5 × hot mid-season share). Modes: rainfed (rain only), irrigated
(refill to field capacity when depletion + ETc would pass RAW), protected (a greenhouse: water supplied = ETc, ET0 × 0.7 inside, daily mean +3 °C but held 8 °C below the heat
threshold by venting, so no water or heat stress). A crop that has not matured within 300 days yields zero.

What-if inputs: `rain_change` scales daily rain; `warming` adds °C to every day and raises ET0 by 3 % per °C.

Explanations: the twin splits the lost harvest into dry soil, heat and not ripening in time (`Season.losses`). For
forecasts, ridge regression is linear, so `models.explain` splits each prediction exactly into the push of each input
group (coefficient × scaled input), shown as % change on last year's harvest.

Assumptions: soil 140 mm/m, heat penalty 0.5, attainable yields (maize 8, beans 2.5, potatoes 30, tomatoes 50,
lettuce 30, spinach 20 t/ha), thermal time to maturity, and the greenhouse factors above (0.7, +3 °C, 8 °C venting margin, 3 % ET0 per °C).

## 5. Reproduce

```bash
python scripts/fetch_data.py
```

```bash
OMP_NUM_THREADS=2 python scripts/build_results.py
```

Then run the notebooks in order, start `main.py`, or rebuild the paper (`paper/figures.py`, `paper/build_paper.py`).
