"""The simple algorithms against hand calculations and FAO-56 worked examples."""

import numpy as np
import pytest
from conftest import requires_data

from agritwin import agronomy
from agritwin.crops import CROPS, kc_curve, stage_of
from agritwin.et0 import extraterrestrial_radiation, penman_monteith


def test_kc_curve_follows_fao56_stages():
    c = CROPS["maize"]
    assert kc_curve(c, 0.0) == pytest.approx(0.30)
    assert kc_curve(c, 0.5) == pytest.approx(1.20)          # mid-season
    assert kc_curve(c, 1.0) == pytest.approx(0.35)
    assert stage_of(c, 0.05) == "initial" and stage_of(c, 0.99) == "late season"


def test_extraterrestrial_radiation_fao56_example_8():
    # FAO-56 example 8: 20 °S on 3 September (day 246): Ra = 32.2 MJ m-2 day-1
    assert float(extraterrestrial_radiation(-20.0, 246)) == pytest.approx(32.2, abs=0.1)


def test_penman_monteith_fao56_example_18():
    # FAO-56 example 18 (Brussels, 6 July): ET0 = 3.9 mm/day. The example uses RHmax/RHmin (84/63 %); with their
    # mean the vapour pressure is slightly higher, so allow 0.2 mm.
    et0, _ = penman_monteith([21.5], [12.3], [73.5], [2.078], [22.07], 50.8, 100.0, [187])
    assert float(et0[0]) == pytest.approx(3.9, abs=0.2)


def test_missing_radiation_is_estimated():
    et0, rs = penman_monteith([30.0], [18.0], [60.0], [2.0], [np.nan], -1.0, 1600.0, [100])
    assert np.isfinite(rs[0]) and 10 < rs[0] < 30 and 3 < et0[0] < 7


def test_effective_rain_fao_aglw():
    assert agronomy.effective_rain_monthly(0) == 0
    assert agronomy.effective_rain_monthly(50) == pytest.approx(20.0)      # 0.6 * 50 - 10
    assert agronomy.effective_rain_monthly(100) == pytest.approx(56.0)     # 0.8 * 100 - 24


def test_gdd_and_trend():
    assert agronomy.gdd([5, 10, 25], 10).tolist() == [0, 0, 15]
    t = agronomy.linear_trend([2000, 2001, 2002, 2003], [1.0, 1.5, 2.0, 2.5])
    assert t.slope == pytest.approx(0.5) and t.r2 == pytest.approx(1.0)


@requires_data
def test_crop_water_budget_is_consistent():
    r = agronomy.crop_water("maize", "kiambu", 2022)
    assert r["days"] == sum(CROPS["maize"].stages)
    assert r["irrigation_mm"] == pytest.approx(max(0.0, r["etc_mm"] - r["eff_rain_mm"]))
    assert 0 < r["etc_mm"] < r["et0_mm"] * 1.2


@requires_data
def test_yield_summary_and_per_person():
    ys = agronomy.yield_summary()
    assert set(ys["crop"]) == set(CROPS)
    assert (ys["gap_to_best"] >= -1e-9).all() and (ys["gap_to_best"] < 1).all()
    pp = agronomy.production_per_person()
    assert (pp["kg_per_person"] > 0).all()
