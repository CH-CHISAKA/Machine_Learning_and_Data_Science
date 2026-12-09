"""ECharts option builders: one value axis per chart, thin marks, recessive grid, hover on every mark."""

from __future__ import annotations

INK, MUTED, GRID, AXIS = "#1b1f1d", "#6f7772", "#eeece7", "#d8d4ca"


def base(legend: bool = True, trigger: str = "axis") -> dict:
    return {
        "backgroundColor": "transparent", "animationDuration": 300,
        "textStyle": {"fontFamily": "Inter, system-ui, sans-serif", "color": INK},
        "grid": {"left": 8, "right": 16, "top": 36 if legend else 14, "bottom": 8, "containLabel": True},
        "tooltip": {"trigger": trigger, "backgroundColor": "#fff", "borderColor": AXIS, "confine": True,
                    "textStyle": {"color": INK, "fontSize": 12}},
        "legend": {"show": legend, "top": 0, "left": 0, "icon": "roundRect", "itemWidth": 12, "itemHeight": 8,
                   "textStyle": {"color": MUTED, "fontSize": 12}},
    }


def value_axis(name: str = "", minv=None, maxv=None) -> dict:
    ax = {"type": "value", "name": name, "nameTextStyle": {"color": MUTED, "fontSize": 11, "align": "left"},
          "axisLabel": {"color": MUTED}, "splitLine": {"lineStyle": {"color": GRID}}, "axisLine": {"show": False}}
    if minv is not None:
        ax["min"] = minv
    if maxv is not None:
        ax["max"] = maxv
    return ax


def cat_axis(cats: list, every: bool = False, rotate: int = 0) -> dict:
    label = {"color": MUTED, "fontSize": 11, "rotate": rotate, "hideOverlap": not every}
    if every:
        label["interval"] = 0
    return {"type": "category", "data": cats, "axisLabel": label, "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": AXIS}}}


def lines(x: list, series: dict[str, list], colours: dict[str, str], y_name: str = "", minv=None,
          end_labels: bool = True, markarea: tuple | None = None) -> dict:
    o = base()
    o["xAxis"] = cat_axis(x)
    o["xAxis"]["boundaryGap"] = False
    o["yAxis"] = value_axis(y_name, minv)
    o["series"] = []
    for name, ys in series.items():
        s = {"type": "line", "name": name, "data": ys, "showSymbol": False, "connectNulls": False,
             "lineStyle": {"width": 2}, "itemStyle": {"color": colours.get(name, MUTED)}, "emphasis": {"focus": "series"}}
        if end_labels and len(series) <= 6:
            s["endLabel"] = {"show": True, "formatter": "{a}", "color": MUTED, "fontSize": 11}
        o["series"].append(s)
    if end_labels and len(series) <= 6:
        o["grid"]["right"] = 80
    if markarea and o["series"]:
        o["series"][0]["markArea"] = {"silent": True, "itemStyle": {"color": "rgba(31,95,63,0.06)"},
                                      "label": {"color": MUTED, "fontSize": 11, "position": "insideTop"},
                                      "data": [[{"name": markarea[2], "xAxis": markarea[0]}, {"xAxis": markarea[1]}]]}
    return o


def bars(cats: list, values: list, colours: list[str] | str, name: str = "", horizontal: bool = False,
         digits: int = 1, ref: float | None = None, ref_label: str = "", suffix: str = "") -> dict:
    o = base(legend=False, trigger="item")
    cols = colours if isinstance(colours, list) else [colours] * len(values)
    data = [{"value": None if v is None else round(float(v), digits), "itemStyle": {"color": c}}
            for v, c in zip(values, cols, strict=True)]
    label = {"show": True, "position": "right" if horizontal else "top", "color": INK, "fontSize": 11,
             "formatter": f"{{c}}{suffix}"}
    series = {"type": "bar", "name": name, "data": data, "barMaxWidth": 26, "label": label,
              "itemStyle": {"borderRadius": [0, 4, 4, 0] if horizontal else [4, 4, 0, 0]}}
    if ref is not None:
        series["markLine"] = {"silent": True, "symbol": "none", "lineStyle": {"color": MUTED, "type": "dashed"},
                              "label": {"formatter": ref_label, "color": MUTED, "fontSize": 11, "position": "end"},
                              "data": [{"xAxis" if horizontal else "yAxis": ref}]}
    if horizontal:
        o["yAxis"] = cat_axis(cats, every=True)
        o["yAxis"]["inverse"] = True
        o["xAxis"] = value_axis(name)
        o["grid"]["right"] = 48
    else:
        o["xAxis"] = cat_axis(cats, every=True)
        o["yAxis"] = value_axis(name)
    o["series"] = [series]
    if ref is not None:      # keep the reference line on the chart even when every bar is far below it
        top = max([float(v) for v in values if v is not None] + [ref]) * 1.08
        axis = o["xAxis" if horizontal else "yAxis"]
        axis["max"] = round(top, 1)
        axis["axisLabel"]["showMaxLabel"] = False
    return o


def grouped_bars(cats: list, groups: dict[str, list], colours: dict[str, str], y_name: str = "",
                 digits: int = 1, labels: bool = False, rotate: int = 0) -> dict:
    o = base(trigger="axis")
    o["tooltip"]["axisPointer"] = {"type": "shadow"}
    o["xAxis"] = cat_axis(cats, every=True, rotate=rotate)
    o["yAxis"] = value_axis(y_name)
    o["series"] = [{"type": "bar", "name": k, "barMaxWidth": 18, "barGap": "15%",
                    "data": [None if v is None else round(float(v), digits) for v in vals],
                    "itemStyle": {"color": colours.get(k, MUTED), "borderRadius": [3, 3, 0, 0]},
                    "label": {"show": labels, "position": "top", "fontSize": 10, "color": MUTED}}
                   for k, vals in groups.items()]
    return o


def scatter_fit(points: list[tuple[float, float, str]], colours: dict[str, str], x_name: str, y_name: str) -> dict:
    """Predicted against actual, one colour per group, with the 1:1 line."""
    o = base(trigger="item")
    hi = max(max(p[0], p[1]) for p in points) * 1.05 if points else 1
    groups: dict[str, list] = {}
    for a, p, g in points:
        groups.setdefault(g, []).append([round(a, 3), round(p, 3)])
    o["xAxis"] = value_axis(x_name, 0, round(hi, 1))
    o["yAxis"] = value_axis(y_name, 0, round(hi, 1))
    o["series"] = [{"type": "scatter", "name": g, "data": d, "symbolSize": 8,
                    "itemStyle": {"color": colours.get(g, MUTED), "borderColor": "#fff", "borderWidth": 1}}
                   for g, d in groups.items()]
    o["series"].append({"type": "line", "name": "Perfect", "data": [[0, 0], [hi, hi]], "showSymbol": False,
                        "lineStyle": {"color": MUTED, "type": "dashed", "width": 1}, "silent": True,
                        "tooltip": {"show": False}})
    return o
