"""Yield models: no look-ahead in features, and the scores behave."""

import numpy as np
import pandas as pd
import pytest
from conftest import requires_data, requires_results

from agritwin import data, models


def test_score_against_persistence():
    rows = []
    for i in range(20):
        y = 10.0 + i % 3
        rows.append({"country": "Kenya", "crop": "maize", "year": 2000 + i, "yield_t_ha": y, "official": True,
                     "model": "Persistence (last year)", "predicted": y * 1.2})
        rows.append({"country": "Kenya", "crop": "maize", "year": 2000 + i, "yield_t_ha": y, "official": True,
                     "model": "Better", "predicted": y * 1.05})
    pred = pd.DataFrame(rows)
    pred["ape"] = 100 * (pred["predicted"] - pred["yield_t_ha"]).abs() / pred["yield_t_ha"]
    s = models.score(pred)
    assert s.loc["Persistence (last year)", "skill"] == 0
    assert s.loc["Better", "mape"] == pytest.approx(5.0)
    assert s.loc["Better", "wins"] == 1.0 and s.loc["Better", "adds_skill"]


@requires_data
def test_features_use_only_the_past():
    f = models.features()
    y = data.yields()
    row = f[(f["country"] == "Kenya") & (f["crop"] == "maize") & (f["year"] == 2015)].iloc[0]
    past = y[(y["country"] == "Kenya") & (y["crop"] == "maize") & (y["year"] < 2015)].set_index("year")["yield_t_ha"]
    assert row["lag1"] == pytest.approx(past[2014])
    assert row["mean3"] == pytest.approx(np.exp(np.log(past.loc[2012:2014]).mean()))
    assert row["target"] == pytest.approx(np.log(row["yield_t_ha"] / past[2014]))


@requires_results
def test_stored_results_are_complete():
    m = data.model_results()
    assert m["best"] in m["scores"]
    assert len(m["scores"]) == 8
    assert all(0 < v["mape"] < 100 for v in m["scores"].values())


@requires_data
def test_explanation_adds_up():
    e = models.explain("Kenya", "maize", 2022)
    total = np.prod([1 + v / 100 for v in e["pct"].values()])
    assert e["predicted"] == pytest.approx(e["last_year"] * total)
    assert e["total_pct"] == pytest.approx(100 * (total - 1))
