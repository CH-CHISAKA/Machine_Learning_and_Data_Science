"""Yield models: predict a country's yield of a crop in year t from its past yields and that season's weather.

Evaluation is honest and time-ordered: a rolling origin over the test years 2015-2024. For each test year every
model is refitted on the years before it only, then predicts that year. Scores:
* MAPE: mean absolute percentage error, the headline (comparable across crops with very different yields);
* MdAPE: median absolute percentage error (robust to a few wild years);
* skill: 1 - MAPE(model) / MAPE(persistence), the gain over "same as last year";
* wins: share of test rows where the model is closer than persistence; p from a paired Wilcoxon test.
Scores are also given for official FAOSTAT figures only, since estimated or imputed values are often smoothed and
flatter the simple baselines.

Two bars are kept apart:
* accurate enough (viable): MAPE at most 20 %;
* adds skill: better than persistence, with p < 0.05 in the paired test.

Every learned model predicts the change from last year, log(y_t / y_t-1). A model that predicts no change is
persistence, so the models can only add to it, and regularisation pulls them back towards it.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data
from .crops import CROPS
from .sites import COUNTRIES

TEST_YEARS = range(2015, 2025)
VIABLE_MAPE = 20.0
CLIMATE = ["rain_mm", "et0_mm", "tmax", "tmean", "hot_days_30", "dry_days", "water_balance_mm", "radiation_mj"]
HISTORY = ["d_lag1", "d_lag2", "d_trend", "cv_recent", "imputed_lag1", "year_c"]
DUMMIES = [f"crop_{k}" for k in CROPS] + [f"country_{k}" for k in COUNTRIES]
BASELINES = ("Persistence (last year)", "Three-year mean", "Linear trend (10 years)")
ML_MODELS = ("Ridge regression", "Random forest", "Gradient boosting", "Ensemble (ridge + forest + boosting)")
HISTORY_ONLY = "Random forest, history only"
RIDGE_ALPHAS = (1.0, 10.0, 100.0, 1000.0)


def features() -> pd.DataFrame:
    """One row per country, crop and year with lagged yields, recent trend and season-climate anomalies."""
    y = data.yields().sort_values(["country", "crop", "year"])
    clim = data.climate_season()
    rows = []
    for (country, crop), g in y.groupby(["country", "crop"]):
        g = g.set_index("year")
        logy = np.log(g["yield_t_ha"])
        for t in g.index:
            past = logy[logy.index < t]
            if len(past) < 3 or (t - 1) not in past.index:
                continue
            last10 = past[past.index >= t - 10]
            mean3 = past.iloc[-3:].mean()
            if len(last10) >= 4:
                sl = stats.linregress(last10.index, last10.values)
                trend = sl.intercept + sl.slope * t
            else:
                trend = mean3
            rows.append({"country": country, "crop": crop, "year": t, "yield_t_ha": g.at[t, "yield_t_ha"],
                         "official": bool(g.at[t, "official"]), "log_mean3": mean3,
                         "d_lag1": past.iloc[-1] - mean3, "d_lag2": past.iloc[-2] - mean3, "d_trend": trend - mean3,
                         "cv_recent": float(np.exp(last10).std() / np.exp(last10).mean()) if len(last10) > 2 else 0.0,
                         "imputed_lag1": float(not g.at[t - 1, "official"]), "lag1": float(np.exp(past.iloc[-1])),
                         "mean3": float(np.exp(mean3)), "trend": float(np.exp(trend))})
    f = pd.DataFrame(rows)
    # season climate as anomalies from the country's previous ten seasons (known before the year being predicted)
    clim = clim.sort_values(["country", "year"])
    for col in CLIMATE:
        base = clim.groupby("country")[col].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
        clim[f"a_{col}"] = clim[col] - base
    f = f.merge(clim[["country", "year"] + [f"a_{c}" for c in CLIMATE]], on=["country", "year"], how="left")
    for k in CROPS:
        f[f"crop_{k}"] = (f["crop"] == k).astype(float)
    for k in COUNTRIES:
        f[f"country_{k}"] = (f["country"] == k).astype(float)
    f["year_c"] = (f["year"] - 2000) / 10
    f["log_lag1"] = np.log(f["lag1"])
    f["target"] = np.log(f["yield_t_ha"]) - f["log_lag1"]
    return f.dropna(subset=[f"a_{c}" for c in CLIMATE]).reset_index(drop=True)


def feature_columns(climate: bool = True) -> list[str]:
    return HISTORY + DUMMIES + ([f"a_{c}" for c in CLIMATE] if climate else [])


def make(name: str, alpha: float = 100.0):
    if name == "Ridge regression":
        return make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    if name in ("Random forest", HISTORY_ONLY):
        return RandomForestRegressor(n_estimators=300, min_samples_leaf=10, max_features=0.33, random_state=0, n_jobs=2)
    if name == "Gradient boosting":
        return HistGradientBoostingRegressor(max_iter=150, learning_rate=0.03, max_depth=3, min_samples_leaf=30,
                                             l2_regularization=5.0, random_state=0)
    raise KeyError(name)


def tune_ridge(train: pd.DataFrame, cols: list[str], holdout_years: int = 5) -> float:
    """Pick the ridge penalty on the last few training years (inner, time-ordered validation)."""
    cut = train["year"].max() - holdout_years + 1
    inner, val = train[train["year"] < cut], train[train["year"] >= cut]
    err = {a: np.abs(make("Ridge regression", a).fit(inner[cols], inner["target"]).predict(val[cols]) - val["target"]).mean()
           for a in RIDGE_ALPHAS}
    return min(err, key=lambda a: err[a])


def rolling_origin(f: pd.DataFrame | None = None, test_years=TEST_YEARS) -> pd.DataFrame:
    """Predictions of every model for every test row, each from models fitted on earlier years only."""
    f = features() if f is None else f
    out = []
    cols, hist = feature_columns(), feature_columns(False)
    for t in test_years:
        train, test = f[f["year"] < t], f[f["year"] == t]
        if test.empty:
            continue
        pred = {"Persistence (last year)": test["lag1"].to_numpy(), "Three-year mean": test["mean3"].to_numpy(),
                "Linear trend (10 years)": test["trend"].to_numpy()}
        change = {"Ridge regression": make("Ridge regression", tune_ridge(train, cols)).fit(
            train[cols], train["target"]).predict(test[cols])}
        for name in ("Random forest", "Gradient boosting"):
            change[name] = make(name).fit(train[cols], train["target"]).predict(test[cols])
        change[HISTORY_ONLY] = make(HISTORY_ONLY).fit(train[hist], train["target"]).predict(test[hist])
        change["Ensemble (ridge + forest + boosting)"] = np.mean(
            [change["Ridge regression"], change["Random forest"], change["Gradient boosting"]], axis=0)
        for name, d in change.items():
            pred[name] = np.exp(test["log_lag1"].to_numpy() + d)
        for name, p in pred.items():
            out.append(test[["country", "crop", "year", "yield_t_ha", "official"]].assign(model=name, predicted=p))
    df = pd.concat(out, ignore_index=True)
    df["ape"] = 100 * (df["predicted"] - df["yield_t_ha"]).abs() / df["yield_t_ha"]
    return df


def score(pred: pd.DataFrame) -> pd.DataFrame:
    """MAPE, MdAPE, skill and wins against persistence for every model (rows matched one to one)."""
    base = pred[pred["model"] == BASELINES[0]].set_index(["country", "crop", "year"])["ape"]
    rows = []
    for name, g in pred.groupby("model", sort=False):
        a = g.set_index(["country", "crop", "year"])["ape"]
        b = base.loc[a.index]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p = stats.wilcoxon(a, b).pvalue if name != BASELINES[0] and (a != b).any() else np.nan
        mape = a.mean()
        rows.append({"model": name, "n": len(a), "mape": mape, "mdape": a.median(),
                     "within_20pct": float((a <= 20).mean()), "skill": 1 - mape / b.mean(),
                     "wins": float((a < b).mean()) if name != BASELINES[0] else np.nan, "p_vs_persistence": p})
    s = pd.DataFrame(rows).set_index("model")
    s["viable"] = s["mape"] <= VIABLE_MAPE
    s["adds_skill"] = (s["skill"] > 0) & (s["p_vs_persistence"] < 0.05)
    return s


def by_crop(pred: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    """MAPE per crop for the chosen models."""
    g = pred[pred["model"].isin(models)].groupby(["crop", "model"])["ape"].mean().unstack()
    return g[models]


def best_model(scores: pd.DataFrame) -> str:
    return str(scores["mape"].idxmin())


def importance(f: pd.DataFrame | None = None, last_train_year: int = 2024) -> pd.Series:
    """Permutation importance of the random-forest features, fitted on all years up to 2014, scored on 2015+."""
    from sklearn.inspection import permutation_importance
    f = features() if f is None else f
    train, test = f[f["year"] < TEST_YEARS[0]], f[f["year"].between(TEST_YEARS[0], last_train_year)]
    cols = feature_columns()
    m = make("Random forest").fit(train[cols], train["target"])
    r = permutation_importance(m, test[cols], test["target"], n_repeats=10, random_state=0,
                               scoring="neg_mean_absolute_error")
    imp = pd.Series(r.importances_mean, index=cols)
    grouped = {"Crop and country": imp[DUMMIES].sum(), "Season climate": imp[[f"a_{c}" for c in CLIMATE]].sum()}
    return pd.concat([imp[HISTORY], pd.Series(grouped)]).sort_values(ascending=False)


EXPLAIN_GROUPS = {
    "Typical yearly change": [],
    "Last year vs 3-year average": ["d_lag1", "d_lag2"],
    "Ten-year trend": ["d_trend", "year_c"],
    "This season's weather": [f"a_{c}" for c in CLIMATE],
    "Crop and country": DUMMIES,
    "Data quality, ups and downs": ["imputed_lag1", "cv_recent"],
}


def explain(country: str, crop: str, year: int, f: pd.DataFrame | None = None) -> dict:
    """Why the ridge model predicts what it does for one country, crop and year.

    Ridge regression is linear, so its prediction splits exactly into one push per input: coefficient x (scaled
    input). The pushes are summed into a few plain groups and shown as a % change on last year's harvest.
    """
    f = features() if f is None else f
    row = f[(f["country"] == country) & (f["crop"] == crop) & (f["year"] == year)]
    if row.empty:
        return {}
    train = f[f["year"] < year]
    cols = feature_columns()
    model = make("Ridge regression", tune_ridge(train, cols)).fit(train[cols], train["target"])
    scaler, ridge = model.named_steps["standardscaler"], model.named_steps["ridge"]
    x = (row[cols].to_numpy()[0] - scaler.mean_) / scaler.scale_
    push = dict(zip(cols, ridge.coef_ * x, strict=True))
    groups = {"Typical yearly change": float(ridge.intercept_)}
    for name, members in EXPLAIN_GROUPS.items():
        if members:
            groups[name] = float(sum(push[m] for m in members))
    total = sum(groups.values())
    r = row.iloc[0]
    return {"last_year": float(r["lag1"]), "predicted": float(r["lag1"] * np.exp(total)),
            "actual": float(r["yield_t_ha"]), "pct": {k: float(100 * (np.exp(v) - 1)) for k, v in groups.items()},
            "total_pct": float(100 * (np.exp(total) - 1))}
