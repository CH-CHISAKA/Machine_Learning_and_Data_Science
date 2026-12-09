"""The five dashboard pages, in plain language. Numbers come from the stored results or live from the twin."""

from __future__ import annotations

import pandas as pd
from nicegui import ui

from .. import data, insights, models, twin
from ..crops import CROPS
from ..provenance import Kind
from ..sites import COUNTRIES, DEFAULT_SITE, SITES
from . import charts as ch
from .layout import COUNTRY_COLORS, MODE_COLORS, SDG, card, chart, dot, frame, num, pct, sdg_tag, stat, table

CROP_OPTIONS = {k: c.name.replace(" (dry)", "") for k, c in CROPS.items()}
SITE_OPTIONS = {k: f"{v[0]}, {v[1]}" for k, v in SITES.items()}
MODE_NAMES = {"rainfed": "Rain only", "irrigated": "Rain + watering", "protected": "Greenhouse"}
MODE_SUBS = {"rainfed": "Open field, no watering", "irrigated": "Open field, watered when the soil dries",
             "protected": "Covered: water given, warmer, less evaporation"}
GOOD, BAD, GREY, GREEN = "#1f5f3f", "#eb6834", "#b9bdb8", "#1baf7a"
MODEL_NAMES = {"Persistence (last year)": "persistent naive forecast", "Three-year mean": "Average of last 3 years",
               "Linear trend (10 years)": "Straight-line trend", "Ridge regression": "Ridge regression",
               "Random forest": "Random forest", "Gradient boosting": "Gradient boosting",
               "Random forest, history only": "Random forest, no weather",
               "Ensemble (ridge + forest + boosting)": "Team of three AI models"}
BASELINE_NAMES = ("Persistence (last year)", "Three-year mean", "Linear trend (10 years)")
MONTHS = {i: pd.Timestamp(2000, i, 1).strftime("%b") for i in range(1, 13)}


def hint(text: str) -> None:
    ui.html(f'<div class="hint"><span class="i">i</span><span>{text}</span></div>').classes("w-full")


def why(text: str) -> None:
    ui.html(f'<div class="why">{text}</div>').classes("w-full")


def _missing() -> bool:
    if data.result("yield_summary").empty:
        with card("Results not built yet"):
            ui.label("Run the data fetch and the results build first (see the README).").classes("small")
        return True
    return False


def _toggle(options: dict, value: str) -> ui.toggle:
    return ui.toggle(options, value=value).props("no-caps unelevated rounded toggle-color=primary dense")


def register() -> None:
    ui.page("/", title="Overview · AgriTwin")(overview)
    ui.page("/crops", title="Crops · AgriTwin")(crops_page)
    ui.page("/climate", title="Climate & water · AgriTwin")(climate_page)
    ui.page("/models", title="Forecasts · AgriTwin")(models_page)
    ui.page("/twin", title="Season twin · AgriTwin", response_timeout=30)(twin_page)


# ------------------------------------------------------------------------------------------------ overview
def overview() -> None:
    with frame("/", "More food, less water, a warmer climate", "Six crops in six East African countries."):
        if _missing():
            return
        h = insights.headline()
        lpk = h["litres_per_kg"].get("maize", 0) / max(h["litres_per_kg_attainable"].get("maize", 1), 1)
        with ui.element("div").classes("g3 w-full"):
            for goal, value, caption in (
                (2, pct(100 * (1 - h["staple_gap_attainable"])), "of the possible maize, bean and potato harvest is "
                                                                 "reached today"),
                (12, f"{lpk:.0f}×", "less water per kg of maize if harvests reached their potential"),
                (13, f"{h['warming_sites_significant']} of {h['sites']}", "farming places are clearly warmer than in "
                                                                          "1981"),
            ):
                with ui.column().classes("gap-1"):
                    ui.html(sdg_tag(goal) + f' <span class="muted" style="font-size:.78rem">{SDG[goal][0]}</span>')
                    ui.label(value).classes("hero-num")
                    ui.label(caption).classes("hero-cap")
        ys = data.result("yield_summary")
        mz = ys[ys["crop"] == "maize"].sort_values("recent_yield", ascending=False)
        possible = CROPS["maize"].potential_t_ha
        with card("Maize: harvest today and what is possible", "tonnes per hectare, 2020-2024", Kind.DATA):
            chart(ch.bars(mz["country"].tolist(), mz["recent_yield"].tolist(),
                          [COUNTRY_COLORS[c] for c in mz["country"]], "t/ha", horizontal=True, digits=1,
                          ref=possible, ref_label=f"possible: {possible:.0f}"), "270px")
        with ui.element("div").classes("g4 w-full"):
            for href, title, sub in (("/crops", "Crops", "harvests by country"),
                                     ("/climate", "Climate & water", "warming and water needs"),
                                     ("/models", "Forecasts", "can AI predict harvests?"),
                                     ("/twin", "Season twin", "try a season yourself")):
                ui.html(f'<a class="tile" href="{href}">{title} →<span>{sub}</span></a>').classes("w-full")


# ------------------------------------------------------------------------------------------------ crops
def crops_page() -> None:
    with frame("/crops", "Crops", "How much each country harvests per hectare, and how much more is possible."):
        if _missing():
            return
        sel = _toggle(CROP_OPTIONS, "maize")
        body = ui.column().classes("w-full gap-4")

        def draw() -> None:
            body.clear()
            with body:
                _crop_view(sel.value)
        sel.on_value_change(lambda _: draw())
        draw()


def _crop_view(key: str) -> None:
    c = CROPS[key]
    y = data.yields()
    y = y[y["crop"] == key]
    ys = data.result("yield_summary")
    ys = ys[ys["crop"] == key].sort_values("recent_yield", ascending=False)
    per_person = data.result("per_person")
    pp = per_person[(per_person["crop"] == key) & per_person["year"].between(2020, 2024)].groupby("country")[
        "kg_per_person"].mean()
    best = ys.iloc[0]
    with ui.element("div").classes("g3 w-full"):
        stat("Best country today", f"{best['recent_yield']:.1f} t/ha", f"{best['country']}, 2020-2024", Kind.DATA)
        stat("Possible with good farming", f"{c.potential_t_ha:.0f} t/ha", "our assumption", Kind.ASSUMPTION)
        stat("Typical share reached", pct(100 * (1 - ys["gap_to_attainable"].median())), "of what is possible",
             Kind.COMPUTED)
    years = list(range(int(y["year"].min()), 2025))
    series = {}
    for country in ys["country"]:
        s = y[y["country"] == country].set_index("year")["yield_t_ha"]
        series[country] = [None if pd.isna(s.get(t)) else round(float(s.get(t)), 2) for t in years]
    with ui.element("div").classes("g2 w-full"):
        with card(f"{c.name}: harvest per hectare over time", "tonnes per hectare", Kind.DATA):
            chart(ch.lines(years, series, COUNTRY_COLORS, "t/ha", minv=0, end_labels=False), "320px")
            hint("Each line is one country. Higher is better. Flat lines mean harvests are not improving.")
        with card(f"{c.name}: today against what is possible", "tonnes per hectare, 2020-2024", Kind.COMPUTED):
            chart(ch.bars(ys["country"].tolist(), ys["recent_yield"].tolist(),
                          [COUNTRY_COLORS[x] for x in ys["country"]], "t/ha", horizontal=True, digits=1,
                          ref=c.potential_t_ha, ref_label=f"possible: {c.potential_t_ha:g}"), "320px")
            hint("The gap between a bar and the dashed line is food that better seed, soil and water could add.")
    rows = [{"country": f'{dot(COUNTRY_COLORS[r["country"]])} {r["country"]}', "now": num(r["recent_yield"], 1),
             "share": pct(100 * (1 - r["gap_to_attainable"])), "trend": pct(r["trend_pct_yr"], 1, signed=True),
             "pp": num(pp.get(r["country"]), 0)} for _, r in ys.iterrows()]
    with card("In numbers", "Growth per year since 1995; food per person in kg a year", Kind.DATA):
        table(rows, [("country", "Country"), ("now", "Harvest now (t/ha)"), ("share", "Share of possible"),
                     ("trend", "Growth per year"), ("pp", "kg per person")], {"now", "share", "trend", "pp"})


# ------------------------------------------------------------------------------------------------ climate & water
def climate_page() -> None:
    with frame("/climate", "Climate & water", "How much warmer each farming place has become since 1981, and how "
               "much water each crop needs."):
        if _missing():
            return
        warm = data.result("warming").sort_values("warming_c_decade", ascending=False)
        clear = warm["warming_p"] < 0.05
        with ui.element("div").classes("g2 w-full"):
            with card("How much warmer?", "°C per 10 years, 1981-2024", Kind.COMPUTED):
                chart(ch.bars(warm["name"].tolist(), warm["warming_c_decade"].tolist(),
                              [GOOD if c else GREY for c in clear], "°C", horizontal=True, digits=2), "470px")
                hint("Green: clearly warmer. Grey: no clear change yet.")
            rain = warm.sort_values("rain_pct_decade", ascending=False)
            with card("Wetter or drier?", "% change in yearly rain per 10 years", Kind.COMPUTED):
                chart(ch.bars(rain["name"].tolist(), rain["rain_pct_decade"].tolist(),
                              ["#2a78d6" if v >= 0 else BAD for v in rain["rain_pct_decade"]], "%", horizontal=True,
                              digits=0, suffix="%"), "470px")
                hint("Blue: more rain. Orange: less rain. Kiambu, Jimma and Lira are both warming fastest and "
                     "drying.")
        sel = _toggle(CROP_OPTIONS, "maize")
        body = ui.column().classes("w-full gap-4")

        def draw() -> None:
            body.clear()
            with body:
                _water_view(sel.value)
        sel.on_value_change(lambda _: draw())
        draw()


def _water_view(key: str) -> None:
    c = CROPS[key]
    w = data.result("crop_water")
    w = w[(w["crop"] == key) & (w["year"] >= 2015)].groupby(["name"], as_index=False)[
        ["etc_mm", "eff_rain_mm"]].mean()
    w["short"] = (w["etc_mm"] - w["eff_rain_mm"]).clip(lower=0)
    w = w.sort_values("short", ascending=False)
    wpk = data.result("water_per_kg")
    wpk = wpk[wpk["crop"] == key].sort_values("litres_per_kg")
    with ui.element("div").classes("g2 w-full"):
        with card(f"{c.name}: water needed and useful rain", "mm per growing season, 2015-2024 average",
                  Kind.COMPUTED):
            chart(ch.grouped_bars(w["name"].tolist(), {"Water the crop needs": w["etc_mm"].tolist(),
                                                       "Rain that helps": w["eff_rain_mm"].tolist()},
                                  {"Water the crop needs": "#2a78d6", "Rain that helps": GREEN}, "mm", digits=0,
                                  rotate=45), "360px")
            hint("Where the blue bar is taller than the green one, farmers must add water. Places are sorted from "
                 "the biggest shortfall.")
        with card(f"{c.name}: litres of water per kg of food", "at today's harvests, by country", Kind.COMPUTED):
            cats = wpk["country"].tolist() + ["At the possible harvest"]
            vals = wpk["litres_per_kg"].tolist() + [float(wpk["litres_per_kg_attainable"].median())]
            cols = [COUNTRY_COLORS[x] for x in wpk["country"]] + [GOOD]
            chart(ch.bars(cats, vals, cols, "litres", horizontal=True, digits=0), "360px")
            hint("A field uses about the same water whatever it yields, so a bigger harvest means less water per kg.")


# ------------------------------------------------------------------------------------------------ forecasts
def _best_learned(scores: dict) -> str:
    return min((k for k in scores if k not in BASELINE_NAMES), key=lambda k: scores[k]["mape"])


def models_page() -> None:
    with frame("/models", "Forecasts", "Can a computer predict next year's harvest? We tested 8 methods on 2015-2024, "
               "each trained only on earlier years."):
        m = data.model_results()
        if not m:
            with card("Forecasts not built yet"):
                ui.label("Run the results build first (see the README).").classes("small")
            return
        p = m["scores"]["Persistence (last year)"]
        learned = _best_learned(m["scores"])
        with ui.element("div").classes("answer w-full"):
            ui.label("Short answer: not much better than guessing “same as last year”.").classes("card-title")
            ui.label(f"Same as last year is {p['mape']:.1f} % off on average. The best AI method "
                     f"({MODEL_NAMES[learned].replace(' (AI)', '').lower()}) is {m['scores'][learned]['mape']:.1f} % off. "
                     "Country totals change slowly, so farm-level data is needed for better forecasts.").classes("small")
        official = ui.switch("Use only official numbers (leave out FAO estimates)").props("dense")
        body = ui.column().classes("w-full gap-4")

        def draw() -> None:
            body.clear()
            with body:
                _models_view(m, official.value)
        official.on_value_change(lambda _: draw())
        draw()


def _models_view(m: dict, official: bool) -> None:
    sc = m["scores_official"] if official else m["scores"]
    learned = _best_learned(sc)
    order = sorted(sc, key=lambda k: sc[k]["mape"])
    pred = data.result("yield_predictions")
    if official:
        pred = pred[pred["official"]]
    with ui.element("div").classes("g2 w-full"):
        with card("How far off is each method?", "average error, % (lower is better)", Kind.PREDICTED):
            chart(ch.bars([MODEL_NAMES[k] for k in order], [sc[k]["mape"] for k in order],
                          [GREY if k in BASELINE_NAMES else GOOD for k in order], "%", horizontal=True, digits=1,
                          suffix="%"), "330px")
            hint("Grey: simple rules. Green: AI models. Under 20 % counts as accurate enough; none of the AI models "
                 "is clearly better than the simplest rule.")
        bc = pred[pred["model"].isin([learned, "Persistence (last year)"])].groupby(["crop", "model"])["ape"].mean().unstack()
        crops_ = [k for k in CROPS if k in bc.index]
        with card("Where AI helps", "average error by crop, %", Kind.PREDICTED):
            chart(ch.grouped_bars([CROP_OPTIONS[k] for k in crops_],
                                  {"Best AI": [bc.loc[k, learned] for k in crops_],
                                   "Same as last year": [bc.loc[k, "Persistence (last year)"] for k in crops_]},
                                  {"Best AI": GOOD, "Same as last year": GREY}, "%", labels=True), "330px")
            hint("AI does a little better for lettuce and spinach, where few years of data exist. For staples, "
                 "last year's harvest is hard to beat.")
    _importance_view(m)
    _explain_view(pred, learned)
    with ui.expansion("All numbers", icon="table_rows").classes("w-full muted").props("dense"):
        rows = [{"model": MODEL_NAMES[k], "mape": pct(v["mape"], 1), "mdape": pct(v["mdape"], 1),
                 "w20": pct(100 * v["within_20pct"]), "skill": pct(100 * v["skill"], 1, signed=True),
                 "p": "–" if v["p_vs_persistence"] is None else f"{v['p_vs_persistence']:.3f}"}
                for k, v in sorted(sc.items(), key=lambda kv: kv[1]["mape"])]
        table(rows, [("model", "Method"), ("mape", "Average error"), ("mdape", "Typical error"),
                     ("w20", "Within 20 %"), ("skill", "vs same as last year"), ("p", "p-value")],
              {"mape", "mdape", "w20", "skill", "p"})


def _importance_view(m: dict) -> None:
    imp = pd.Series(m["importance"]).clip(lower=0)
    imp = (100 * imp / imp.sum()).sort_values(ascending=False)
    names = {"d_lag1": "Last year vs 3-year average", "d_lag2": "The year before",
             "d_trend": "Ten-year trend", "cv_recent": "Ups and downs",
             "imputed_lag1": "Last year was an estimate", "year_c": "Calendar year",
             "Crop and country": "Which crop and country", "Season climate": "This season's weather"}
    with card("What the AI looks at", "share of the random forest's accuracy that depends on each input",
              Kind.PREDICTED):
        chart(ch.bars([names.get(k, k) for k in imp.index], imp.tolist(), GOOD, "%", horizontal=True, digits=0,
                      suffix="%"), "300px")
        hint("We hide one input at a time and see how much worse the forecasts get. The AI mostly looks at recent "
             "harvests; this season's weather barely matters at country scale.")


def _explain_view(pred: pd.DataFrame, learned: str) -> None:
    with card("Why this forecast?", "pick a crop, country and year; the explanation is for the ridge regression "
              "model", Kind.PREDICTED):
        with ui.row().classes("gap-3 items-end"):
            crop_sel = ui.select(CROP_OPTIONS, value="maize", label="Crop").classes("min-w-[9rem]")
            country_sel = ui.select(list(COUNTRIES), value="Kenya", label="Country").classes("min-w-[9rem]")
            year_sel = ui.select(list(range(2024, 2014, -1)), value=2022, label="Year").classes("min-w-[7rem]")
        holder = ui.column().classes("w-full gap-3")

        def draw() -> None:
            holder.clear()
            with holder:
                p = pred[(pred["crop"] == crop_sel.value) & (pred["country"] == country_sel.value)]
                if p.empty:
                    ui.label("No harvest records for this crop and country.").classes("small muted")
                    return
                e = models.explain(country_sel.value, crop_sel.value, int(year_sel.value))
                with ui.element("div").classes("g2 w-full"):
                    with ui.column().classes("gap-2 w-full"):
                        if e:
                            pushes = {k: v for k, v in e["pct"].items()}
                            names = list(pushes)
                            chart(ch.bars(names, list(pushes.values()), [GOOD if v >= 0 else BAD for v in pushes.values()],
                                          "", horizontal=True, digits=1, suffix="%"), "260px")
                            why(f"Start from last year's harvest, <b>{e['last_year']:.2f} t/ha</b>. Each bar pushes the "
                                f"forecast up (green) or down (orange). Together they give "
                                f"<b>{e['predicted']:.2f} t/ha</b> ({e['total_pct']:+.1f} %). The real harvest was "
                                f"<b>{e['actual']:.2f} t/ha</b>.")
                        else:
                            ui.label("No forecast for this year.").classes("small muted")
                    actual = p[p["model"] == learned].set_index("year")["yield_t_ha"]
                    yrs = sorted(actual.index)
                    series = {"Real harvest": [round(float(actual[t]), 2) for t in yrs]}
                    for name in (learned, "Persistence (last year)"):
                        s = p[p["model"] == name].set_index("year")["predicted"]
                        series[MODEL_NAMES[name]] = [round(float(s[t]), 2) for t in yrs]
                    with ui.column().classes("gap-2 w-full"):
                        chart(ch.lines(yrs, series, {"Real harvest": "#1b1f1d", MODEL_NAMES[learned]: GOOD,
                                                     "Same as last year": GREY}, "t/ha", minv=0, end_labels=False),
                              "260px")
                        hint("Forecasts made each year from earlier years only, against the real harvest.")
        for s in (crop_sel, country_sel, year_sel):
            s.on_value_change(lambda _: draw())
        draw()


# ------------------------------------------------------------------------------------------------ season twin
def twin_page() -> None:
    with frame("/twin", "Season twin", "Grow one crop, in one place, through one season of real weather. Compare an "
               "open field with and without watering, and a greenhouse. Results are a simulation."):
        if _missing():
            return
        with card():
            with ui.column().classes("gap-3 w-full"):
                crop_t = _toggle(CROP_OPTIONS, "maize")
                with ui.row().classes("gap-4 items-end w-full"):
                    site_s = ui.select(SITE_OPTIONS, value=DEFAULT_SITE, label="Place").classes("min-w-[13rem]")
                    month_t = ui.toggle(MONTHS, value=3).props("no-caps unelevated rounded toggle-color=primary dense").tooltip("Month of sowing")
                with ui.element("div").classes("g3 w-full"):
                    with ui.column().classes("gap-0"):
                        year_l = ui.label().classes("label")
                        year_s = ui.slider(min=1982, max=2024, step=1, value=2022)
                    with ui.column().classes("gap-0"):
                        rain_l = ui.label().classes("label")
                        rain_s = ui.slider(min=-50, max=50, step=10, value=0)
                    with ui.column().classes("gap-0"):
                        warm_l = ui.label().classes("label")
                        warm_s = ui.slider(min=0, max=3, step=0.5, value=0.0)
                hint("Rain and warmer are what-if settings: they change the real weather of that year before the "
                     "season runs.")
        body = ui.column().classes("w-full gap-4")

        def labels() -> None:
            year_l.set_text(f"Year: {int(year_s.value)}")
            r = int(rain_s.value)
            rain_l.set_text("Rain: as it fell" if r == 0 else f"Rain: {r:+d} %")
            w = float(warm_s.value)
            warm_l.set_text("Warmer: no change" if w == 0 else f"Warmer: +{w:g} °C")

        def draw() -> None:
            labels()
            body.clear()
            with body:
                _twin_view(crop_t.value, site_s.value, int(year_s.value), int(month_t.value),
                           float(rain_s.value) / 100, float(warm_s.value))
        for el in (crop_t, site_s, month_t):
            el.on_value_change(lambda _: draw())
        for sl in (year_s, rain_s, warm_s):
            sl.on_value_change(lambda _: labels())
            sl.on("change", lambda _: draw())
        draw()


def _twin_view(crop: str, site: str, year: int, month: int, rain_change: float, warming: float) -> None:
    c = CROPS[crop]
    sow = pd.Timestamp(year, month, 1)
    try:
        runs = {mode: twin.simulate(crop, site, sow, mode, rain_change, warming) for mode in twin.MODES}
    except ValueError:
        ui.label("No weather for this season yet. Pick an earlier year.").classes("small muted")
        return
    with ui.element("div").classes("g3 w-full"):
        for mode, s in runs.items():
            with card(MODE_NAMES[mode], MODE_SUBS[mode], Kind.SIMULATED, classes="option"):
                ui.html(f'<div class="big">{dot(MODE_COLORS[mode])} {s.yield_t_ha:.1f} t/ha</div>')
                ui.label(f"{pct(100 * s.yield_t_ha / c.potential_t_ha)} of the possible harvest").classes("small")
                ready = f"Ready in {s.days} days" if s.matured else f"Not ripe after {s.days} days"
                ui.label(f"{ready} · {num(s.litres_per_kg, 0)} litres per kg").classes("small")
                extra = f"{num(s.irrigation_mm, 0)} mm water added" if mode != "rainfed" else "no water added"
                ui.label(f"{extra} · {s.stress_days} thirsty days · {s.heat_days} too-hot days").classes("small muted")
    with ui.element("div").classes("g2 w-full"):
        with card("Where the harvest went", "t/ha: each bar is the full possible harvest", Kind.SIMULATED):
            cats = [MODE_NAMES[m] for m in runs]
            parts = {"Harvested": [round(s.yield_t_ha, 2) for s in runs.values()]}
            for reason in ("Dry soil", "Heat", "Did not ripen in time"):
                parts[f"Lost: {reason.lower()}"] = [round(s.losses()[reason], 2) for s in runs.values()]
            colours = {"Harvested": GOOD, "Lost: dry soil": BAD, "Lost: heat": "#e87ba4",
                       "Lost: did not ripen in time": "#2a78d6"}
            o = ch.base(trigger="axis")
            o["tooltip"]["axisPointer"] = {"type": "shadow"}
            o["yAxis"] = ch.cat_axis(cats, every=True)
            o["yAxis"]["inverse"] = True
            o["xAxis"] = ch.value_axis("t/ha", 0, round(c.potential_t_ha, 2))
            o["series"] = [{"type": "bar", "stack": "all", "name": k, "data": v, "barMaxWidth": 30,
                            "itemStyle": {"color": colours[k]}} for k, v in parts.items() if any(x > 0.005 for x in v)]
            chart(o, "240px")
            rf = runs["rainfed"].losses()
            main = max(rf, key=lambda k: rf[k])
            if rf[main] > 0.05 * c.potential_t_ha:
                why(f"<b>Why less with rain only?</b> Most of the loss came from "
                    f"<b>{main.lower()}</b> ({rf[main]:.1f} t/ha). "
                    + {"Dry soil": "Watering or a greenhouse fixes it.",
                       "Heat": "Only shade and cooling, as in a greenhouse, fix it.",
                       "Did not ripen in time": "It is too cool here for this crop; a greenhouse's warmth helps."}[main])
            else:
                why("<b>A good season:</b> rain alone gave almost the full harvest. The greenhouse still uses less "
                    "water per kg and finishes sooner.")
        rf_d = runs["rainfed"].daily
        taw = float(rf_d["taw_mm"].iloc[0])
        full = (100 * (taw - rf_d["depletion_mm"]) / taw).round(0)
        thirsty = round(100 * (taw - float(rf_d["raw_mm"].iloc[0])) / taw)
        days = list(range(1, len(rf_d) + 1))
        with card("Soil water in the rain-only field", "how full the soil is, day by day", Kind.SIMULATED):
            o = ch.lines(days, {"Soil water (% full)": full.tolist(), "Rain (mm)": rf_d["rain_mm"].round(1).tolist()},
                         {"Soil water (% full)": BAD, "Rain (mm)": "#2a78d6"}, "", minv=0, end_labels=False)
            o["series"][1]["type"] = "bar"
            o["series"][1]["barMaxWidth"] = 3
            o["series"][0]["areaStyle"] = {"opacity": 0.12}
            o["series"][0]["markLine"] = {"silent": True, "symbol": "none", "data": [{"yAxis": thirsty}],
                                          "lineStyle": {"color": "#6f7772", "type": "dashed"},
                                          "label": {"formatter": "thirsty below", "color": "#6f7772", "fontSize": 11,
                                                    "position": "insideStartTop"}}
            o["xAxis"]["name"] = "days after sowing"
            o["xAxis"]["nameLocation"] = "middle"
            o["xAxis"]["nameGap"] = 26
            o["yAxis"]["max"] = 100
            chart(o, "240px")
            hint("Rain refills the soil; the crop empties it. Below the dashed line the crop is short of water.")
    _twin_history(crop, site, month, rain_change, warming)


def _twin_history(crop: str, site: str, month: int, rain_change: float, warming: float) -> None:
    c = CROPS[crop]
    years = range(1995, 2025)
    rf = twin.seasons_over_years(crop, site, month, years, "rainfed", rain_change, warming)
    ir = twin.seasons_over_years(crop, site, month, years, "irrigated", rain_change, warming)
    if rf.empty:
        return
    half = 0.5 * c.potential_t_ha
    poor = int((rf["yield_t_ha"] < half).sum())
    with card(f"30 seasons in {SITES[site][0]}, sown in {MONTHS[month]}", "rain-only harvest each year, t/ha",
              Kind.SIMULATED):
        o = ch.bars([str(y) for y in rf["year"]], rf["yield_t_ha"].tolist(),
                    [BAD if v < half else GOOD for v in rf["yield_t_ha"]], "t/ha", digits=1)
        o["series"][0]["label"]["show"] = False
        o["series"][0]["markLine"] = {"silent": True, "symbol": "none", "lineStyle": {"color": "#6f7772", "type": "dashed"},
                                      "label": {"formatter": "possible", "color": "#6f7772", "fontSize": 11},
                                      "data": [{"yAxis": c.potential_t_ha}]}
        o["xAxis"]["axisLabel"]["rotate"] = 45
        o["yAxis"]["max"] = round(c.potential_t_ha * 1.08, 1)
        chart(o, "260px")
        why(f"<b>{poor} of {len(rf)}</b> seasons gave less than half the possible harvest (orange). Watering would "
            f"have needed about <b>{num(ir['irrigation_mm'].mean(), 0)} mm</b> a season on average.")
