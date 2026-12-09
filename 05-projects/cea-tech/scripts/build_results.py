#!/usr/bin/env python3
"""Compute every insight table and the yield-model comparison, and store them for the dashboard and the paper.

    OMP_NUM_THREADS=2 python scripts/build_results.py

Writes data/results/*.parquet and data/results/yield_models.json. Takes about two minutes.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agritwin import agronomy, data, models, twin  # noqa: E402
from agritwin.crops import CROPS  # noqa: E402
from agritwin.sites import SITES  # noqa: E402

OUT = data.RESULTS


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 5)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    # simple algorithms
    agronomy.yield_summary().to_parquet(OUT / "yield_summary.parquet", index=False)
    agronomy.production_per_person().to_parquet(OUT / "per_person.parquet", index=False)
    agronomy.warming_trends().to_parquet(OUT / "warming.parquet", index=False)
    water = agronomy.crop_water_table(range(1995, 2025))
    water.to_parquet(OUT / "crop_water.parquet", index=False)
    agronomy.water_per_kg(water[water["year"] >= 2015]).to_parquet(OUT / "water_per_kg.parquet", index=False)
    log(f"simple algorithms: {len(water)} crop-site seasons")

    # season twin: open field against the protected (CEA) potential, 1995-2024, main-season sowing at every site
    rows = []
    for crop in CROPS:
        for site, (_, country, *_rest) in SITES.items():
            for y in range(1995, 2025):
                sow = agronomy.sowing_date(country, y)
                for mode in twin.MODES:
                    try:
                        rows.append({"year": y, **twin.simulate(crop, site, sow, mode).summary()})
                    except ValueError:
                        pass
    seasons = pd.DataFrame(rows)
    seasons["country"] = seasons["site"].map(lambda s: SITES[s][1])
    seasons.to_parquet(OUT / "twin_seasons.parquet", index=False)
    log(f"twin: {len(seasons)} simulated seasons")

    # yield models
    f = models.features()
    pred = models.rolling_origin(f)
    pred.to_parquet(OUT / "yield_predictions.parquet", index=False)
    scores = models.score(pred)
    official = models.score(pred[pred["official"]])
    order = list(models.BASELINES) + list(models.ML_MODELS) + [models.HISTORY_ONLY]
    crop_mape = models.by_crop(pred, order)
    imp = models.importance(f)
    best = models.best_model(scores)
    result = {
        "test_years": [min(models.TEST_YEARS), max(models.TEST_YEARS)],
        "rows": {"features": len(f), "test": int(scores["n"][best]),
                 "series": int(f.groupby(["country", "crop"]).ngroups),
                 "official_test": int(official["n"][best])},
        "viable_mape": models.VIABLE_MAPE, "best": best,
        "best_official": str(official["mape"].idxmin()),
        "scores": {m: clean(scores.loc[m].to_dict()) for m in order},
        "scores_official": {m: clean(official.loc[m].to_dict()) for m in order},
        "by_crop": {c: clean(crop_mape.loc[c].to_dict()) for c in crop_mape.index},
        "best_by_crop": {c: str(crop_mape.loc[c].idxmin()) for c in crop_mape.index},
        "importance": clean(imp.to_dict()),
    }
    (OUT / "yield_models.json").write_text(json.dumps(result, indent=2))
    best_mape, base_mape = float(scores["mape"][best]), float(scores["mape"][models.BASELINES[0]])
    log(f"models: best {best} MAPE {best_mape:.1f} % (persistence {base_mape:.1f} %)")
    print(scores.round(3).to_string())
    print(official.round(3).to_string())
    print(crop_mape.round(1).to_string())
    print(imp.round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
