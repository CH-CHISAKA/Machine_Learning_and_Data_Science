"""The season twin: water balance, stress and the three modes."""

import pytest
from conftest import requires_data

from agritwin import twin
from agritwin.crops import CROPS


@requires_data
def test_modes_are_ordered_and_water_balance_holds():
    runs = {m: twin.simulate("maize", "kiambu", "2022-03-01", m) for m in twin.MODES}
    assert runs["rainfed"].yield_t_ha <= runs["irrigated"].yield_t_ha <= runs["protected"].yield_t_ha + 1e-9
    assert runs["protected"].yield_t_ha == pytest.approx(CROPS["maize"].potential_t_ha)
    for s in runs.values():
        assert s.eta_mm <= s.etc_mm + 1e-6
        d = s.daily
        assert (d["depletion_mm"] >= 0).all() and (d["depletion_mm"] <= d["taw_mm"] + 1e-9).all()
        assert d["ks"].between(0, 1).all()
    assert runs["rainfed"].irrigation_mm == 0 and runs["irrigated"].stress_days == 0


@requires_data
def test_drought_season_is_stressed():
    s = twin.simulate("maize", "kiambu", "2022-03-01", "rainfed")      # failed 2022 long rains
    assert s.matured and s.stress_days > 30 and s.water_factor < 0.6


@requires_data
def test_bad_inputs():
    with pytest.raises(ValueError):
        twin.simulate("maize", "kiambu", "2022-03-01", "greenhouse")
    with pytest.raises(ValueError):
        twin.simulate("maize", "kiambu", "2030-03-01")


@requires_data
def test_greenhouse_differs_from_irrigated_field():
    irr = twin.simulate("maize", "kiambu", "2022-03-01", "irrigated")
    gh = twin.simulate("maize", "kiambu", "2022-03-01", "protected")
    assert gh.yield_t_ha == pytest.approx(irr.yield_t_ha)          # both reach the ceiling here
    assert gh.litres_per_kg < 0.8 * irr.litres_per_kg               # less evaporation inside
    assert gh.days < irr.days                                       # warmer inside: ripens sooner
    hot = twin.compare_modes("potatoes", "lira", "2022-03-01")
    assert hot.loc["protected", "yield_t_ha"] > hot.loc["irrigated", "yield_t_ha"]   # heat is vented


@requires_data
def test_what_if_and_losses():
    base = twin.simulate("maize", "kiambu", "2022-03-01", "rainfed")
    wetter = twin.simulate("maize", "kiambu", "2022-03-01", "rainfed", rain_change=0.5)
    assert wetter.yield_t_ha >= base.yield_t_ha and wetter.rain_mm == pytest.approx(1.5 * base.rain_mm, rel=0.05)
    lost = base.losses()
    assert sum(lost.values()) + base.yield_t_ha == pytest.approx(CROPS["maize"].potential_t_ha)
    assert lost["Dry soil"] > 0
