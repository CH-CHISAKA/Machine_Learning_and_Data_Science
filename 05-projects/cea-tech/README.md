# AgriTwin East Africa

**Growing more food, with less water, in a warming East Africa.** A simple, transparent build-up from public data
to agronomic formulas, machine learning and a slim season twin, for six crops in six countries, focused on three
Sustainable Development Goals:

| SDG | What the project measures |
|---|---|
| **2 Zero hunger** | Yield gaps, yield trends, staple production per person |
| **12 Responsible consumption and production** | Crop water need per season and per kilogram, irrigation gaps |
| **13 Climate action** | Warming and rain trends at 18 farming sites, how often rainfed seasons fail |

Crops: **maize, dry beans, potatoes, tomatoes, lettuce, spinach**. Countries: **Kenya, Uganda, Tanzania, Rwanda,
Ethiopia, Burundi**.

## Key findings

* **SDG 2.** Staple yields (2020-2024) reach about 31 % of what good management could give. Staple production per
  person has risen since the early 1990s in five countries (Ethiopia +264 %) but fell 19 % in Kenya.
* **SDG 12.** At today's yields a kilogram of maize needs about 3,100 litres of crop water; at the attainable yield it
  would need about 640. Closing yield gaps is the biggest water saving.
* **SDG 13.** 11 of 18 sites warmed significantly since 1981 (up to 0.29 °C per decade). The three fastest-warming
  sites (Kiambu, Jimma, Lira) also became drier. In the twin, 7-29 % of rainfed seasons fail; irrigation or
  protection removes almost all of these failures.
* **Machine learning.** Persistence ("same as last year") predicts national yields with 14.2 % error; the best
  learned model reaches 14.4 %. Every learned model is accurate enough (≤ 20 %), but none adds significant skill
  except for short, noisy series (lettuce, spinach). Better forecasts need farm-level data.
* **Management, not rain, is the main gap.** The twin's water-limited rainfed maize yield (about 6.7 t/ha on
  average) is far above national yields (1.2-3.5 t/ha).

## How the project builds up

```
Real data ──▶ Simple algorithms ──▶ Machine learning ──▶ Season twin ──▶ SDG insights
FAOSTAT        FAO-56 ET0 and ETc     8 yield models       rainfed /         dashboard,
World Bank     degree days, heat      rolling origin       irrigated /       notebooks,
NASA POWER     trends, yield gaps     2015-2024            protected (CEA)   paper
```

| Step | Code | Notebook |
|---|---|---|
| Real data | `scripts/fetch_data.py`, `agritwin/data.py`, `agritwin/et0.py` | 01 |
| Simple algorithms | `agritwin/agronomy.py`, `agritwin/crops.py` | 02 |
| Machine learning | `agritwin/models.py` | 03 |
| SDG insights | `agritwin/insights.py` | 04 |
| Season twin | `agritwin/twin.py` | 05 |
| Dashboard | `agritwin/ui/`, `main.py` | |
| Paper | `paper/` | |

## Run it

Python 3.11-3.13. Install the requirements into a virtual environment, then from this folder:

```bash
pip install -r requirements-dev.txt
```

```bash
python scripts/fetch_data.py
```

```bash
OMP_NUM_THREADS=2 python scripts/build_results.py
```

```bash
python main.py
```

The dashboard opens at http://127.0.0.1:8090 with five pages in plain language: Overview, Crops, Climate & water,
Forecasts (with short explanations of what the AI looks at and why it made each forecast), and Season twin (pick a
crop, place, year and sowing month, and try what-if rain and warming).

Tests, lint and types:

```bash
python -m pytest
```

```bash
ruff check . && mypy agritwin main.py scripts --ignore-missing-imports
```

The paper (IEEE conference format, four pages):

```bash
python paper/figures.py && python paper/build_paper.py
```

## Data and honesty

Every number carries a label: **real data** (FAOSTAT, World Bank, NASA POWER), **published reference** (FAO-56,
FAO-33, water footprints), **assumption** (attainable yields, heat thresholds), **computed** (a formula on real data),
**model prediction**, or **simulated** (the twin). Limits: FAOSTAT mixes official figures with FAO estimates (models
are scored on both), three gridded weather points stand for each country, and the twin rests on published parameters
and stated assumptions. See `docs/METHODS.md` and `understanding.md`.

## Towards controlled-environment agriculture

The twin's **protected** (greenhouse) mode supplies the crop's water, lowers evaporation by 30 % and warms cool days
by 3 °C while venting heat (stated assumptions): the ceiling a greenhouse or indoor farm would aim for. It gives the
full harvest with about half the water per kg of an irrigated field, and ripens cool-site crops sooner.
It shows where protection pays most (heat-sensitive crops at hot, low sites such as Lira and Morogoro). A later CEA
model can replace that ceiling with greenhouse climate, light and energy. The earlier CEA platform (energy, lighting,
finance, anomaly detection) is kept in `archive/cea-twin-v1/` for that step.
